"""UI web locale (Fase 8): FastAPI + WebSocket sopra la sessione live della Fase 7.

Avvio: ``python -m draftbot ui [--log Player.log] [--port 8765]``, poi aprire http://127.0.0.1:8765.
Il server ascolta solo su 127.0.0.1: non e' raggiungibile da altri computer.

- un thread segue Player.log e passa le righe a ``LiveSession``;
- gli eventi (pick, build, status, error) vanno a tutti i browser connessi via WebSocket ``/ws``;
- ``GET /panel``: pannello compatto a schede (Consigli, Busta, Piano) da tenere sopra Arena (vedi ``panel.py``);
- ``GET /api/state``: ultimo pick e ultima build (per chi si connette a draft iniziato);
- ``GET /api/update``: aggiornamento consigliato del tool (controllato all'avvio, in background);
  ``POST /api/update``: lo installa e riavvia il server con gli stessi argomenti;
- ``GET /api/drafts``: draft letti dal log; ``GET /api/review/{draft_id}``: revisione post-draft;
- ``GET /api/setup`` e ``POST /api/prepare`` (Fase 12): schermata iniziale. Si sceglie espansione e formato;
  il server importa le carte se mancano (``add-set``), aggiorna i dati 17Lands (``update-data``), prepara il
  motore e quando ha finito manda ``{"type": "ready"}``: a quel punto si apre Arena e si inizia il draft.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, Response

from .. import updater
from ..live import LiveSession, LogTailer
from ..sources.seventeenlands import ATTRIBUTION

STATIC = Path(__file__).resolve().parent / "static"


class Hub:
    """Collega il thread del log ai client WebSocket (asyncio)."""

    def __init__(self, echo: bool = False) -> None:
        self.echo = echo
        self.loop: asyncio.AbstractEventLoop | None = None
        self.queues: set[asyncio.Queue] = set()
        self.last: dict[str, dict] = {}
        self.messages: list[str] = []

    def publish(self, ev: dict) -> None:
        t = ev.get("type")
        if t in ("pick", "build"):
            self.last[t] = ev
            if t == "pick":
                self.last.pop("build", None) if ev.get("pack") == 1 and ev.get("pick") == 1 else None
        else:
            self.messages = (self.messages + [ev.get("message", "")])[-20:]
            if self.echo:
                print(time.strftime("%H:%M:%S"), ev.get("message", ""), flush=True)
        if self.loop is None:
            return
        for q in list(self.queues):
            self.loop.call_soon_threadsafe(q.put_nowait, ev)


def create_app(log_path: Path | None, set_code: str | None = None, fmt: str | None = None,
               poll: float = 0.5, from_start: bool = True, session: LiveSession | None = None,
               before: list[Path] | None = None, echo: bool = False, check_updates: bool = False,
               restart: "Callable[[], None] | None" = None) -> FastAPI:
    """``before``: log letti una volta prima di seguire ``log_path`` (``Player-prev.log``: dopo un riavvio di
    Arena il draft appena fatto e' li'). ``echo``: stampa nel terminale i messaggi di stato.
    ``check_updates``: controlla all'avvio se c'e' un aggiornamento del tool; ``restart``: cosa fare dopo
    averlo installato (default: riavviare il processo con gli stessi argomenti)."""
    hub = Hub(echo=echo)
    upd: dict = {"info": None, "busy": False, "log": [], "start": 0.0, "last": None}

    def update_check() -> None:
        info = updater.check()
        upd["info"] = info
        if info.available:
            hub.publish({"type": "update", "message": info.message(), "info": info.as_dict()})
        elif echo and info.error:
            print(time.strftime("%H:%M:%S"), info.message(), flush=True)

    def update_progress(step: str, message: str, **extra) -> None:
        ev = {"type": "update_progress", "step": step, "message": message, **extra}
        if message:  # i messaggi con il solo avanzamento del download non vanno nel registro
            upd["log"].append({"step": step, "message": message, "done": bool(extra.get("done")),
                               "error": bool(extra.get("error")), "t": round(time.time() - upd["start"], 1)})
            if echo:
                print(time.strftime("%H:%M:%S"), "aggiornamento:", message, flush=True)
        upd["last"] = ev
        hub.publish(ev)

    def update_install() -> None:
        upd.update(start=time.time(), log=[], last=None)
        try:
            v = updater.install(log=lambda m: None, progress=update_progress)
            update_progress("restart", f"versione {v} installata: riavvio del server...", version=v)
            time.sleep(1.0)
            if (restart or restart_process)() is False:
                update_progress("restart", f"versione {v} installata: chiudi draftbot e riavvialo", error=True,
                                manual=True)
        except Exception as e:
            upd["busy"] = False
            update_progress(upd["last"]["step"] if upd.get("last") else "download",
                            f"aggiornamento non riuscito: {e}", error=True)
            hub.publish({"type": "error", "message": f"aggiornamento non riuscito: {e}"})
    sess = session or LiveSession(set_code, fmt)
    sess.on_event(hub.publish)
    lock = threading.Lock()
    stop = threading.Event()

    def tail_loop() -> None:
        try:
            sess.preload()
        except Exception as e:
            hub.publish({"type": "error", "message": f"errore caricando il motore: {e}"})
        if from_start:
            for p in before or []:
                if p.is_file() and p != log_path:
                    hub.publish({"type": "status", "message": f"leggo il log precedente: {p}"})
                    try:
                        with lock:
                            sess.feed(p.read_text(encoding="utf-8", errors="replace").split("\n"))
                    except Exception as e:
                        hub.publish({"type": "error", "message": f"errore leggendo {p}: {e}"})
        tail = LogTailer(log_path, from_start=from_start)
        found = None
        while not stop.is_set():
            exists = log_path.is_file()
            if exists != found:
                found = exists
                hub.publish({"type": "status" if exists else "error",
                             "message": (f"seguo il log: {log_path}" if exists else
                                         f"log non trovato: {log_path} (in Arena: Opzioni > Account > "
                                         f"Detailed Logs; oppure usa --log)")})
            try:
                lines = tail.read_new()
                if lines:
                    with lock:
                        sess.feed(lines)
            except Exception as e:  # il server resta su anche se una riga manda in errore il motore
                hub.publish({"type": "error", "message": f"errore leggendo il log: {e}"})
            stop.wait(poll)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        hub.loop = asyncio.get_running_loop()
        th = None
        if check_updates:       # file tolti dal tool con l'ultimo aggiornamento (M5b): mai un errore all'avvio
            updater.apply_removed(log=lambda m: hub.publish({"type": "status", "message": m}))
        if check_updates:
            threading.Thread(target=update_check, daemon=True).start()
        if log_path is not None:
            th = threading.Thread(target=tail_loop, daemon=True)
            th.start()
        yield
        stop.set()

    app = FastAPI(title="draftbot", lifespan=lifespan)
    app.state.hub, app.state.session, app.state.lock = hub, sess, lock
    prep: dict = {"state": "ready" if sess.forced[0] and sess.forced[1] else "idle",
                  "set": sess.forced[0], "format": sess.forced[1]}
    app.state.prep = prep

    @app.get("/api/setup")
    def setup() -> dict:
        return {"sets": available_sets(), "prep": prep}

    @app.post("/api/prepare")
    def prepare(body: dict) -> dict:
        from ..config import load_set
        code, fmt = str(body.get("set") or "").strip().upper(), body.get("format")
        if not code or fmt not in ("premier", "pick_two"):
            raise HTTPException(400, "scegli espansione e formato")
        if prep["state"] == "running":
            raise HTTPException(409, "preparazione gia' in corso")
        prep.update(state="running", set=code, format=fmt)

        def job() -> None:
            ok = prepare_set(code, fmt, hub.publish, update=bool(body.get("update", True)))
            if not ok:
                prep["state"] = "error"
                return
            real = load_set(code).code
            with lock:
                sess.preferred = (real, fmt)
                sess.engines.pop((real, fmt), None)    # dati aggiornati: motore da ricaricare
                eng = sess.engine(real, fmt)
            if eng is None:
                prep["state"] = "error"
                return
            prep.update(state="ready", set=real)
            hub.publish({"type": "ready", "set": real, "format": fmt,
                         "message": f"Pronto per {real} {FORMAT_LABEL[fmt]}: apri Arena e inizia il draft"})

        threading.Thread(target=job, daemon=True).start()
        return {"ok": True}

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return (STATIC / "index.html").read_text(encoding="utf-8")

    @app.get("/panel", response_class=HTMLResponse)
    def panel() -> str:
        return (STATIC / "panel.html").read_text(encoding="utf-8")

    @app.get("/common.js")
    def common_js() -> Response:
        return Response((STATIC / "common.js").read_text(encoding="utf-8"), media_type="text/javascript")

    @app.get("/api/state")
    def state() -> JSONResponse:
        return JSONResponse({"log": str(log_path) if log_path else None, "pick": hub.last.get("pick"),
                             "build": hub.last.get("build"), "messages": hub.messages,
                             "version": updater.read_manifest().get("version", 0),
                             "attribution": ATTRIBUTION})

    @app.get("/api/history")
    def history_api() -> JSONResponse:
        from .. import db, history
        con = db.connect()
        return JSONResponse({"rows": history.rows(con), **history.summary(con)})

    @app.post("/api/history/{draft_id}")
    def history_result(draft_id: str, body: dict) -> JSONResponse:
        """Risultato scritto a mano (partite da iPhone o log perso); ``{"clear": true}`` lo toglie."""
        from .. import db, history
        con = db.connect()
        try:
            if body.get("clear"):
                row = history.set_manual(con, draft_id, None, None)
            else:
                w, l = body.get("wins"), body.get("losses")
                if not isinstance(w, int) or not isinstance(l, int):
                    raise ValueError("scrivi vittorie e sconfitte (numeri)")
                row = history.set_manual(con, draft_id, w, l, bool(body.get("finished")))
        except KeyError as e:
            raise HTTPException(404, str(e))
        except ValueError as e:
            raise HTTPException(400, str(e))
        return JSONResponse(row)

    @app.get("/api/update")
    def update_state() -> JSONResponse:
        info = upd["info"]
        return JSONResponse({"version": updater.read_manifest().get("version", 0), "busy": upd["busy"],
                             "info": info.as_dict() if info else None, "log": upd["log"],
                             "elapsed": round(time.time() - upd["start"], 1) if upd["busy"] else None,
                             "steps": [{"id": k, "label": v} for k, v in updater.STEPS]})

    @app.post("/api/update")
    def update_run() -> JSONResponse:
        info = upd["info"]
        if info is None or not info.available:  # il controllo dell'avvio puo' essere vecchio: si rifa' ora
            info = upd["info"] = updater.check()
        if info.error:
            raise HTTPException(502, info.message())
        if not info.available:
            raise HTTPException(400, f"nessun aggiornamento disponibile (installata la versione {info.local}, "
                                     f"su GitHub la {info.remote})")
        if not info.can_install:
            raise HTTPException(400, info.reason)
        if upd["busy"]:
            raise HTTPException(409, "aggiornamento gia' in corso")
        upd["busy"] = True
        threading.Thread(target=update_install, daemon=True).start()
        return JSONResponse({"started": True})

    @app.get("/api/drafts")
    def drafts() -> list[dict]:
        with lock:
            out = []
            for d in sess.parser.results():
                out.append({"draft_id": d.draft_id, "event": d.event_name, "set": d.set_code,
                            "format": d.fmt.name if d.fmt else None, "picks": len(d.picks)})
            return out

    @app.get("/api/review/{draft_id}")
    def review(draft_id: str) -> dict:
        from ..config import load_set
        from ..engine.review import review_draft
        with lock:
            d = next((x for x in sess.parser.results() if x.draft_id == draft_id), None)
            if d is None:
                raise HTTPException(404, "draft non trovato nel log")
            set_code = sess.forced[0] or d.set_code
            fmt_name = sess.forced[1] or (d.fmt.name if d.fmt else None)
            if not set_code or not fmt_name:
                raise HTTPException(400, "set o formato del draft non riconosciuti")
            eng = sess.engine(load_set(set_code).code, fmt_name)
            if eng is None:
                raise HTTPException(500, "motore non disponibile per questo set")
            return review_draft(eng, d)

    @app.websocket("/ws")
    async def ws(socket: WebSocket) -> None:
        await socket.accept()
        q: asyncio.Queue = asyncio.Queue()
        hub.queues.add(q)
        try:
            for t in ("pick", "build"):
                if t in hub.last:
                    await socket.send_json(hub.last[t])
            while True:
                ev = await q.get()
                await socket.send_json(ev)
        except WebSocketDisconnect:
            pass
        finally:
            hub.queues.discard(q)

    return app


def restart_process() -> bool:
    """Riavvia il server dopo un aggiornamento; False se va riavviato a mano.

    Con gli script di avvio (``Avvia draft.bat``/``.command``, variabile ``DRAFTBOT_LAUNCHER``) il server esce con
    ``RESTART_EXIT_CODE`` e lo script lo rilancia, senza riaprire pagina e pannello. Avviato a mano su macOS o
    Linux, il processo si sostituisce con uno nuovo con gli stessi argomenti (meno ``--open`` e ``--panel``: la
    pagina gia' aperta si riconnette da sola). Su Windows senza script non si puo' fare in modo pulito.
    """
    sys.stdout.flush()
    if os.environ.get("DRAFTBOT_LAUNCHER"):
        os._exit(updater.RESTART_EXIT_CODE)
        return True
    if os.name == "nt":
        return False
    args = [a for a in sys.argv[1:] if a not in ("--open", "--panel")]
    os.execv(sys.executable, [sys.executable, "-m", "draftbot", *args])
    return True


FORMAT_LABEL = {"premier": "Premier Draft", "pick_two": "Pick Two Draft"}


def available_sets() -> list[dict]:
    """Espansioni con una config in sets/: formati disponibili e stato dei dati locali."""
    from .. import db
    from ..config import available_sets as set_codes, load_set
    con = db.connect()
    out = []
    for code in set_codes():
        try:
            cfg = load_set(code)
        except Exception:
            continue
        fmts = [f for f in ("premier", "pick_two") if f in cfg.formats]
        n_cards = con.execute("SELECT COUNT(*) FROM cards WHERE set_code=?", (cfg.code,)).fetchone()[0]
        data = {}
        for f in fmts:
            r = con.execute("SELECT MAX(json_extract(info, '$.last_day')) FROM snapshots WHERE set_code=? AND "
                            "json_extract(info, '$.format')=?", (cfg.code, f)).fetchone()[0]
            data[f] = r
        out.append({"code": cfg.code, "name": getattr(cfg, "name", "") or cfg.code, "formats": fmts,
                    "cards": n_cards, "data_until": data})
    return out


def _run_step(args: list[str], publish, label: str) -> bool:
    """Esegue ``python -m draftbot <args>`` e passa le righe stampate alla pagina."""
    publish({"type": "setup", "message": label})
    try:
        proc = subprocess.Popen([sys.executable, "-m", "draftbot", *args], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, bufsize=1)
    except OSError as e:
        publish({"type": "error", "message": f"{label}: {e}"})
        return False
    for line in proc.stdout:
        line = line.rstrip()
        if line and not line.startswith("Dati: 17Lands"):
            publish({"type": "setup", "message": line})
    return proc.wait() == 0


def prepare_set(code: str, fmt: str, publish, update: bool = True) -> bool:
    """Carte (se mancano) e dati 17Lands del formato; False se manca qualcosa di indispensabile."""
    from .. import db
    from ..config import load_set
    con = db.connect()
    try:
        real = load_set(code).code
        n = con.execute("SELECT COUNT(*) FROM cards WHERE set_code=?", (real,)).fetchone()[0]
    except Exception:
        real, n = code, 0
    if not n and not _run_step(["add-set", code], publish, f"importo le carte di {code} (Scryfall e 17Lands)..."):
        publish({"type": "error", "message": f"impossibile importare le carte di {code}: controlla il codice "
                                             f"dell'espansione e la connessione"})
        return False
    real = load_set(code).code
    have = con.execute("SELECT COUNT(*) FROM snapshots WHERE set_code=? AND json_extract(info, '$.format')=?",
                       (real, fmt)).fetchone()[0]
    if update or not have:
        ok = _run_step(["update-data", real, "--format", fmt], publish,
                       f"aggiorno i dati 17Lands di {real} {FORMAT_LABEL[fmt]} (scarica solo i file cambiati)...")
        if not ok:
            if not have:
                publish({"type": "error", "message": f"dati 17Lands di {real} {FORMAT_LABEL[fmt]} non disponibili"})
                return False
            publish({"type": "setup", "message": "aggiornamento non riuscito: uso i dati gia' scaricati"})
    # Fase 22c: modello dei pick del set dai draft data (solo se mancano o sono cambiati; 1-3 minuti). Se non
    # riesce (pochi draft, niente draft data) lo strato di imitazione resta quello senza modello.
    try:
        from ..engine import affinity as aff
        current = aff.is_current(real, fmt)
    except Exception:
        current = True      # niente draft data: niente da stimare
    if not current and not _run_step(["fit-affinity", real, "--format", fmt], publish,
                                     f"stimo il modello dei pick di {real} {FORMAT_LABEL[fmt]} dai draft data "
                                     f"(1-3 minuti, solo quando i dati cambiano)..."):
        publish({"type": "setup", "message": "modello dei pick non stimato: uso lo strato di imitazione senza"})
    publish({"type": "setup", "message": "preparo il motore (al primo uso puo' volerci qualche minuto)..."})
    return True


def serve(log_path: Path | None, set_code: str | None, fmt: str | None, port: int = 8765,
          from_start: bool = True, before: list[Path] | None = None, open_browser: bool = False,
          panel: bool = False) -> int:
    import uvicorn
    app = create_app(log_path, set_code, fmt, from_start=from_start, before=before, echo=True,
                     check_updates=True)
    url = f"http://127.0.0.1:{port}"
    print(f"UI su {url}  (log: {log_path or 'nessuno'}; Control+C per uscire)")
    if open_browser:
        import webbrowser
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    if panel:
        from ..paths import data_dir
        from .panel import open_panel
        threading.Timer(2.0, lambda: open_panel(f"{url}/panel", data_dir() / "panel-browser")).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    return 0
