"""Lettura live di Player.log (Fase 7): consiglio a ogni nuova busta, build a fine draft.

- ``LogTailer`` segue il file e gestisce la rotazione (al riavvio Arena rinomina Player.log in
  Player-prev.log e ne crea uno nuovo: se il file si accorcia si riparte dall'inizio).
- ``LiveSession`` passa le righe al parser della Fase 2. Quando arriva una busta del draft in corso
  calcola il consiglio (pick, con wheel e segnali se disponibili) e produce un evento JSON; a draft
  completo produce le build. Gli eventi vanno ai callback registrati (console, UI web della Fase 8).

Gli eventi sono dizionari con ``type``: ``status`` | ``pick`` | ``build`` | ``error``.
"""

from __future__ import annotations

import codecs
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import db
from .arenalog import LogParser
from .config import format_for, load_format, load_set
from .engine import progress as _progress


class LogTailer:
    """Legge le righe nuove di un file che cresce. Legge byte e li decodifica con un decoder UTF-8 incrementale
    (B7): un carattere multibyte diviso tra due letture non diventa "\ufffd"."""

    def __init__(self, path: Path, from_start: bool = True):
        self.path = Path(path)
        self.pos = 0
        self.inode = None
        self.buf = ""
        self.dec = codecs.getincrementaldecoder("utf-8")(errors="replace")
        if not from_start and self.path.exists():
            self.pos = self.path.stat().st_size

    def read_new(self) -> list[str]:
        if not self.path.exists():
            return []
        st = self.path.stat()
        ino = getattr(st, "st_ino", None)
        if st.st_size < self.pos or (self.inode is not None and ino != self.inode):
            self.pos, self.buf = 0, ""          # file ruotato o troncato
            self.dec.reset()
        self.inode = ino
        if st.st_size == self.pos:
            return []
        with self.path.open("rb") as fh:
            fh.seek(self.pos)
            raw = fh.read()
            self.pos = fh.tell()
        data = self.buf + self.dec.decode(raw)
        lines = data.split("\n")
        self.buf = lines.pop()                  # ultima riga forse incompleta
        return [ln.rstrip("\r") for ln in lines]


@dataclass
class Engine:
    """Componenti del motore per un set e formato, caricati una volta."""
    set_code: str
    format: str
    projector: object
    builder: object
    names: dict[int, str]
    wheel: object = None
    pop: dict[str, float] = field(default_factory=dict)
    signal_base: object = None
    signal_model: object = None
    imitation: object = None
    hand_arch: dict | None = None     # Fase 14: database degli archetipi scritto a mano (spiegazioni)
    game_data: bool = False           # il set ha game data (altrimenti qualita' dal solo modello generico)
    q_sd: float = 0.0                 # incertezza tipica (mediana) della qualita' di una carta
    affinity: object = None           # Fase 22c: modello dei pick del set (preferenze e affinita' con il pool)

    def imitation_args(self):
        """Argomento ``imitation`` di ``recommend``: strato, popolarita', popolarita' per archetipo, modello dei pick."""
        if self.imitation is None:
            return None
        cx = getattr(self.projector, "connections", None)
        return (self.imitation, self.pop, cx.conn.pick_dev if cx is not None else None, self.affinity)


def load_engine(con, set_code: str, fmt: str) -> Engine:
    from .engine.build import Builder
    from .engine.dependency import load_dependency
    from .engine.copies import load_copies
    from .enginecli import _projector, builder_model
    from .engine.extras import load_extras, signal_baseline
    proj = _projector(con, set_code, fmt)
    eng = Engine(set_code, fmt, proj, Builder(proj.book, builder_model(proj, set_code, fmt), proj.synergy,
                                                     connections=proj.connections,
                                                     dependency=load_dependency(), copies=load_copies(fmt)),
                 db.arena_names(con, set_code))
    import statistics
    eng.game_data = bool(con.execute("SELECT COUNT(*) FROM stat_decks WHERE set_code=? AND format=?",
                                     (set_code, fmt)).fetchone()[0])
    sds = [c.q_sd for c in proj.book.cards.values() if not c.is_basic and c.q_sd > 0]
    eng.q_sd = float(statistics.median(sds)) if sds else 0.0
    ex = load_extras(fmt)
    from .engine.imitation import load as load_imitation
    eng.imitation = load_imitation(fmt)
    # Fase 22c: con il modello dei pick del set (stimato da Prepara sui draft data) lo strato con la variabile in piu'
    from .engine import affinity as aff
    am = aff.load(aff.model_path(set_code, fmt, aff.live_tag()))
    im_aff = load_imitation(fmt, affinity=True) if am is not None else None
    if am is not None and im_aff is not None:
        eng.affinity, eng.imitation = am, im_aff
    if eng.imitation is not None and not eng.pop:
        from .engine.phase7check import popularity
        eng.pop = popularity(con, set_code, fmt, None)
    if ex is not None:
        from .engine.phase7check import popularity
        eng.wheel = ex.wheel
        eng.pop = popularity(con, set_code, fmt, None)
        if ex.signal is not None:
            proj.arch.early_temp = ex.signal.early_temp
            if ex.signal.g_same or ex.signal.g_other or ex.signal.future_shift:
                eng.signal_model = ex.signal
                pdev = proj.connections.conn.pair_dev if (proj.connections is not None and
                                                          getattr(ex.signal, "future_shift_pair", 0.0)) else None
                eng.signal_base = signal_baseline(con, set_code, fmt, proj.book, pair_dev=pdev)
    return eng


class LiveSession:
    def __init__(self, set_code: str | None = None, fmt: str | None = None, k: int = 3):
        self.parser = LogParser()
        self.k = k
        self.forced = (set_code, fmt)
        self.preferred: tuple[str, str] | None = None   # scelto nella schermata iniziale (Fase 12)
        self.engines: dict[tuple[str, str], Engine] = {}
        self.callbacks: list[Callable[[dict], None]] = []
        self.done: set[tuple[str, int, int]] = set()
        self.built: set[str] = set()
        self.seen: set[str] = set()
        self.warned: set[str] = set()
        self.last_event: dict | None = None
        self.history_keys: dict[str, tuple] = {}         # draft -> stato gia' salvato nello storico
        self.history_on = True
        self.history_error: str | None = None            # ultimo errore dello storico (per non ripeterlo)
        # copia ripulita delle righe di draft (come log-clean), salvata in data/drafts/ per ogni draft: ogni riga
        # con i draft a cui appartiene (None = di nessun draft in particolare, es. l'iscrizione a un evento)
        self.archive_on = True
        self.archive_lines: list[tuple[str, frozenset[str] | None]] = []
        self._prev_line: str | None = None
        self._prev_kept = False
        self.archived: dict[str, tuple[Path, tuple]] = {}

    def on_event(self, cb: Callable[[dict], None]) -> None:
        self.callbacks.append(cb)

    def emit(self, ev: dict) -> None:
        self.last_event = ev if ev.get("type") in ("pick", "build") else self.last_event
        for cb in self.callbacks:
            cb(ev)

    def engine(self, set_code: str, fmt: str) -> Engine | None:
        key = (set_code, fmt)
        if key not in self.engines:
            import time
            # al primo uso di un formato il motore prepara delle cache: su un computer lento puo' volerci
            # piu' di un minuto, e senza un messaggio la pagina sembra bloccata
            self.emit({"type": "status", "message": f"carico il motore per {set_code} {fmt}: al primo avvio "
                                                    f"puo' volerci qualche minuto..."})
            t0 = time.time()
            try:
                # connessione nuova: la sessione puo' girare in un thread diverso da chi l'ha creata (UI)
                self.engines[key] = load_engine(db.connect(), set_code, fmt)
            except Exception as e:  # dati del set mancanti: lo si dice invece di fermarsi
                self.emit({"type": "error", "message": f"motore non disponibile per {set_code} {fmt}: {e}"})
                return None
            self.emit({"type": "status", "message": f"motore pronto per {set_code} {fmt} "
                                                    f"({time.time() - t0:.0f} s)"})
        return self.engines[key]

    def preload(self) -> None:
        """Carica subito il motore se set e formato sono stati indicati (prima che inizi il draft)."""
        set_code, fmt = self.forced
        if set_code and fmt:
            self.engine(load_set(set_code).code, fmt)

    def _draft_marks(self) -> dict[str, tuple]:
        """Stato di ogni draft letto finora: dice a quale draft appartiene una riga (log salvati per draft)."""
        return {k: (len(d.pack_obs), len(d.pick_obs), d.completed, d.pool_line,
                    d.course.line if d.course else None, d.event_name, len(d.parse_warnings))
                for k, d in self.parser.drafts.items()}

    def feed(self, lines: list[str]) -> None:
        changed = False
        for ln in lines:
            # solo le righe con JSON possono cambiare un draft
            before = self._draft_marks() if self.archive_on and "{" in ln else None
            kinds = self.parser.feed_line(ln)
            if kinds and self.archive_on:  # stesse righe di log-clean: messaggi riconosciuti e l'intestazione prima
                owners = None
                if before is not None:
                    after = self._draft_marks()
                    owners = (frozenset(k for k, v in after.items() if before.get(k) != v)
                              or frozenset(k for k in after if k in ln) or None)
                if self._prev_line is not None and not self._prev_kept and "{" not in self._prev_line:
                    self.archive_lines.append((self._prev_line, owners))
                self.archive_lines.append((ln, owners))
            self._prev_kept, self._prev_line = bool(kinds), ln
            if "pack" in kinds or "pool" in kinds or "pick" in kinds or "complete" in kinds:
                changed = True
        if changed:
            self.update()
            self.update_history()

    def update_history(self, builds: dict[str, list[dict]] | None = None) -> None:
        """Salva nello storico i draft con novita' (risultati, mazzo registrato, build proposte). Non deve mai
        fermare la lettura del log: gli errori diventano un messaggio."""
        if not self.history_on:
            return
        from . import history
        for d in self.parser.results():
            if not d.set_code or not d.fmt:
                continue
            c = d.course
            b = (builds or {}).get(d.draft_id)
            key = (c.line if c else None, c.wins if c else None, c.losses if c else None, len(d.picks))
            if b is None and self.history_keys.get(d.draft_id) == key:
                continue
            if b is not None or d.course is not None or d.completed:
                self.archive_draft(d, key)
            try:
                row = history.record(db.connect(), d, lambda s, f: self.engine(load_set(s).code, f), builds=b)
            except Exception as e:
                # stato non segnato come salvato: si riprova alla prossima riga del log (prima un errore, per
                # esempio il database occupato, faceva perdere l'ultimo risultato fino al riavvio)
                msg = f"storico dei draft non aggiornato: {e}"
                if self.history_error != msg:
                    self.emit({"type": "error", "message": msg})
                self.history_error = msg
                continue
            self.history_keys[d.draft_id] = key
            self.history_error = None
            if row is not None and c is not None:
                wr = f", attesa {row['deck_wr']:.0%}" if row.get("deck_wr") is not None else ""
                msg = (f"storico: draft {d.draft_id[:8]} {row.get('deck_label') or 'mazzo non ancora registrato'}{wr}, risultato "
                       f"{row.get('wins')}-{row.get('losses')}{' (finito)' if row.get('finished') else ''}")
                self.emit({"type": "history", "message": msg, "draft_id": d.draft_id, "wins": row.get("wins"),
                           "losses": row.get("losses"), "deck_label": row.get("deck_label"),
                           "deck_wr": row.get("deck_wr"), "finished": row.get("finished")})

    def archive_draft(self, d, key=None) -> Path | None:
        """Salva (o riscrive, se ci sono novita') la copia ripulita delle righe di draft lette finora in
        ``data/drafts/<data>_<SET>_<formato>_<draft>.log``: storico dei mazzi e dei risultati, da rileggere con
        ``review --log`` o ``history``. Nomi, ID e token tolti come in ``log-clean``, tranne l'ID del draft.
        Non ferma mai la lettura."""
        if not self.archive_on or not self.archive_lines:
            return None
        old = self.archived.get(d.draft_id)
        if old is not None and key is not None and old[1] == key:
            return old[0]
        try:
            from datetime import date
            from .arenalog.sanitize import sanitize_lines
            from .paths import data_dir
            path = old[0] if old else (data_dir() / "drafts" /
                                       f"{date.today().isoformat()}_{d.set_code}_{d.fmt.name}_{d.draft_id[:8]}.log")
            # solo le righe di questo draft (e quelle di nessun draft): in una sessione di Arena con piu' draft
            # ogni file deve contenere il suo; l'ID del draft resta (e' gia' nel nome del file), cosi' il log si
            # ricollega allo storico invece di creare un draft con un ID inventato
            mine = [ln for ln, owners in self.archive_lines if owners is None or d.draft_id in owners]
            out, _ = sanitize_lines(mine, keep_ids=[d.draft_id])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(out) + "\n", encoding="utf-8")
        except Exception as e:
            self.emit({"type": "error", "message": f"log del draft non salvato: {e}"})
            return None
        if old is None:
            self.emit({"type": "status", "message": f"log del draft salvato (ripulito) in {path}"})
        self.archived[d.draft_id] = (path, key)
        return path

    def update(self) -> None:
        drafts = self.parser.results()
        if not drafts:
            return
        d = drafts[-1]
        if d.draft_id not in self.seen:
            self.seen.add(d.draft_id)
            self.emit({"type": "status", "message": f"draft trovato: {d.event_name or d.draft_id}"})
        set_code = self.forced[0] or d.set_code
        fmt = self.forced[1] or (d.fmt.name if d.fmt else None)
        if self.preferred and d.draft_id not in self.warned:
            # scelta della schermata iniziale: vale il draft letto dal log, ma se e' diverso lo si dice
            ps, pf = self.preferred
            if (set_code and load_set(set_code).code != ps) or (fmt and fmt != pf):
                self.warned.add(d.draft_id)
                self.emit({"type": "error", "message": f"il draft nel log e' {set_code} {fmt}, non {ps} {pf} come "
                                                       f"scelto all'inizio: carico il motore per {set_code} {fmt}"})
            set_code, fmt = set_code or ps, fmt or pf
        if not set_code or not fmt:
            self.emit({"type": "status", "message": f"draft {d.draft_id}: set o formato non riconosciuti "
                                                      f"(evento: {d.event_name}); usa --set e --format"})
            return
        set_code = load_set(set_code).code
        eng = self.engine(set_code, fmt)
        if eng is None:
            return
        picks = d.picks
        fmt_cfg = format_for(fmt, set_code)
        last = next((p for p in reversed(picks) if p.pack_cards is not None and not p.picked), None)
        if last is not None and (d.draft_id, last.pack, last.pick) not in self.done:
            self.done.add((d.draft_id, last.pack, last.pick))
            self.emit(self.pick_event(eng, d, last, picks, fmt_cfg))
        total = sum(len(p.picked) for p in picks)
        full_pool = d.pool is not None and len(d.pool) >= fmt_cfg.pool_size
        if (total >= fmt_cfg.pool_size or d.completed or full_pool) and d.draft_id not in self.built:
            self.built.add(d.draft_id)
            ev = self.build_event(eng, d)
            self.emit(ev)
            self.update_history({d.draft_id: ev["builds"]})

    def _cards(self, eng: Engine, ids: list[int]):
        book = eng.projector.book
        out, missing = [], []
        for g in ids:
            n = eng.names.get(g)
            if n and n in book.cards:
                out.append(book.cards[n])
            else:
                missing.append(g)
        return out, missing

    @staticmethod
    def quality_info(eng: Engine) -> dict:
        """Da dove vengono le qualita' delle carte e quanto sono incerte (per l'avviso nella pagina)."""
        if eng.game_data:
            note = f"qualita' dalle partite del set (incertezza tipica ±{eng.q_sd * 100:.1f} punti per carta)"
        else:
            note = (f"{eng.set_code}: 17Lands non ha ancora pubblicato partite di questo set. Le qualita' vengono dal "
                    f"modello generico (pick dei giocatori e set precedenti): incertezza tipica ±{eng.q_sd * 100:.1f} "
                    f"punti per carta, e la win rate attesa dei mazzi non e' calibrata su questo set")
        return {"game_data": eng.game_data, "q_sd": eng.q_sd, "note": note}

    def pick_event(self, eng: Engine, d, last, picks, fmt_cfg) -> dict:
        from .engine.pick import recommend
        from .engine.signals import SignalState, extra_logits, future_shift
        pool, _ = self._cards(eng, pool_before(picks, last))
        pack, missing = self._cards(eng, last.pack_cards)
        xl, sig_summary, shift, pair_summary = None, None, None, None
        if eng.signal_model is not None:
            st = SignalState()
            for p in picks:
                if p.pack_cards is not None and (p.pack, p.pick) <= (last.pack, last.pick):
                    st.observe(p.pack, p.pick, self._cards(eng, p.pack_cards)[0], fmt_cfg, eng.signal_base)
            xl = extra_logits(eng.signal_model, st, fmt_cfg.pass_directions[last.pack])
            shift = future_shift(st, fmt_cfg, last.pack, last.pick, eng.signal_model.future_shift,
                                 getattr(eng.signal_model, "future_shift_pair", 0.0))
            sig_summary = st.colors_summary()
            pair_summary = st.pairs_summary()
        wheel_fn = (lambda rem: eng.wheel.survival(rem, fmt_cfg, eng.pop)) if eng.wheel is not None else None
        imit = eng.imitation_args()
        opts, probs = recommend(eng.projector, pool, pack, k=self.k, extra_logits=xl, wheel=wheel_fn, shift=shift,
                                imitation=imit)
        from .engine.plan import draft_plan
        plan = draft_plan(eng.projector, pool, probs, shift, sig_summary, pair_summary)   # Fase 16: piano del draft
        wheel_probs = wheel_display(eng, pack, opts, fmt_cfg)
        info = getattr(eng.projector, "synergy_info", None)
        cx = getattr(eng.projector, "connections", None)
        pool_names = [c.name for c in pool]
        if cx is not None:
            from .synergy.connections import card_notes
            if eng.hand_arch is None:
                from .synergy.draftfit import load_archetypes
                eng.hand_arch = load_archetypes(eng.set_code) or {}
            links = {c.name: card_notes(cx.conn, c.name, pool_names, probs, eng.hand_arch) for c in pack}
        else:
            links = {}
        for c in pack:   # Fase 13: interazione
            if c.interaction:
                links.setdefault(c.name, []).insert(0, "interazione (rimozione o contromagia)")
        pick_model = {}
        if eng.affinity is not None and getattr(eng.imitation, "uses_affinity", False):   # Fase 22c
            from .engine.affinity import explain as aff_explain
            prog = _progress.of_pool(fmt_cfg, len(pool))
            pnames = [c.name for c in pool]
            for o in opts:
                for n in o.names:
                    if n not in pick_model:
                        pick_model[n] = aff_explain(eng.affinity, n, pnames, prog)
        return {
            "type": "pick", "draft_id": d.draft_id, "set": eng.set_code, "format": eng.format,
            "pack": last.pack + 1, "pick": last.pick + 1, "pool_size": len(pool),
            "wheel_possible": last.pick + fmt_cfg.pod_size < fmt_cfg.picks_per_pack,
            "options": [{"cards": list(o.names), "value": o.value, "deck_gain": o.deck_gain,
                         "wheel_bonus": o.wheel_bonus, "explain": o.explain(), "p_strong": o.p_strong,
                         "engine_best": o.engine_best,
                         "pick_model": {n: pick_model.get(n) for n in o.names if pick_model.get(n)},
                         "themes": {n: info.roles(n) for n in o.names} if info else {}} for o in opts],
            "quality": self.quality_info(eng),
            "pack_cards": [{"name": c.name, "q": None if c.is_basic else c.q, "q_sd": None if c.is_basic else c.q_sd,
                            "colors": c.colors, "mv": c.mv,
                            "rarity": c.rarity, "wheel": wheel_probs.get(c.name), "links": links.get(c.name, [])}
                           for c in pack_order(pack)],
            "archetypes": dict(sorted(probs.items(), key=lambda kv: -kv[1])),
            "signals": sig_summary,
            "plan": plan,
            "pool": [c.name for c in pool],
            "pool_interaction": [c.name for c in pool if c.interaction],
            "unknown_ids": missing,
        }

    def build_event(self, eng: Engine, d) -> dict:
        ids = d.pool if d.pool else d.picked_cards()
        pool, missing = self._cards(eng, ids)
        from .history import build_uncertainty
        builds = eng.builder.best_builds(pool, k=3)
        return {"type": "build", "draft_id": d.draft_id, "set": eng.set_code, "format": eng.format,
                "quality": self.quality_info(eng),
                "builds": [{"label": b.label, "expected_wr": b.expected_wr, "score": b.score,
                            "wr_sd": build_uncertainty(eng.builder, b),
                            "lands": b.n_lands, "basics": b.basics, "nonbasic_lands": [l.name for l in b.lands],
                            "curve": b.curve(), "notes": b.notes,
                            "alternatives": [{"card": a, "instead_of": o, "delta": d} for a, o, d in b.alternatives],
                            "two_drops": sum(c.mv == 2 for c in b.spells),
                            "interaction": sum(c.interaction for c in b.spells),
                            "spells": [{"name": c.name, "q": c.q, "q_sd": c.q_sd, "mv": c.mv} for c in b.spells]}
                           for b in builds],
                "unknown_ids": missing}


def pool_before(picks, last) -> list[int]:
    """ID delle carte prese prima del pick ``last``: il pool con cui si consiglia quel pick."""
    return [g for p in picks if (p.pack, p.pick) < (last.pack, last.pick) for g in p.picked]


def pick_progress(picks, last, fmt_cfg) -> float:
    """Progressione del draft usata dal vivo al pick ``last`` (dal pool, come ``pick.recommend``)."""
    return _progress.of_pool(fmt_cfg, len(pool_before(picks, last)))


def wheel_display(eng: Engine, pack, opts, fmt_cfg) -> dict[str, float]:
    """Probabilita' che ogni carta torni dopo un giro (colonna "Torna"), sulla busta DOPO il pick come nella stima
    del modello: si toglie la prima opzione (per le sue carte, la seconda). Calcolate sulla busta intera erano
    gonfiate: FRA Premier, media mostrata 41,7% contro 33,3% di ritorni reali (sulla busta dopo il pick 33,4%)."""
    if eng.wheel is None or not pack:
        return {}
    out: dict[str, float] = {}
    for opt in opts[:2] or [None]:
        rem = list(pack)
        for c in (opt.cards if opt is not None else ()):
            if c in rem:
                rem.remove(c)               # una copia sola: l'altra puo' tornare
        if not rem:
            continue
        for c, w in zip(rem, eng.wheel.survival(rem, fmt_cfg, eng.pop)):
            out.setdefault(c.name, float(w))
    return out


def pack_order(pack):
    """Carte della busta per qualita' decrescente, terre base in fondo: la loro qualita' e' 0 (la media del set)
    solo per convenzione, e in una busta debole le metteva sopra carte vere."""
    return sorted(pack, key=lambda c: (c.is_basic, -c.q))


def run_console(path: Path, set_code: str | None, fmt: str | None, poll: float = 0.5,
                once: bool = False, from_start: bool = False) -> int:
    """Segue il log e stampa i consigli. ``once``: legge il file una volta ed esce (per prove)."""
    sess = LiveSession(set_code, fmt)
    sess.on_event(print_event)
    tail = LogTailer(path, from_start=from_start or once)
    print(f"In ascolto su {path} (Ctrl+C per uscire)" if not once else f"Lettura di {path}")
    try:
        while True:
            lines = tail.read_new()
            if lines:
                sess.feed(lines)
            if once:
                return 0
            time.sleep(poll)
    except KeyboardInterrupt:
        return 0


def print_event(ev: dict) -> None:
    t = ev.get("type")
    if t in ("status", "error"):
        print(f"[{t}] {ev['message']}")
    elif t == "pick":
        arch = ", ".join(f"{a} {p:.0%}" for a, p in list(ev["archetypes"].items())[:3])
        print(f"\n{ev['set']} {ev['format']} P{ev['pack']}p{ev['pick']} (pool {ev['pool_size']}; {arch})")
        for i, o in enumerate(ev["options"], 1):
            wb = f", wheel {o['wheel_bonus'] * 100:+.2f}" if o["wheel_bonus"] else ""
            ps = f", scelta dei forti {o['p_strong']:.0%}" if o.get("p_strong") is not None else ""
            eb = "  [prima del motore]" if o.get("engine_best") and o.get("p_strong") is not None else ""
            print(f"  {i}. {' + '.join(o['cards'])}  {o['value'] * 100:+.2f} punti{wb}{ps}{eb}")
        wh = [f"{c['name']} {c['wheel']:.0%}" for c in ev["pack_cards"] if c.get("wheel") is not None]
        if ev["wheel_possible"] and wh:
            print("  probabilita' di ritorno: " + ", ".join(wh[:6]))
        if ev.get("signals"):
            print("  colori aperti (offerta in piu' del previsto per pick, punti): " +
                  ", ".join(f"{c} {v * 100:+.1f}" for c, v in ev["signals"].items()))
    elif t == "build":
        print(f"\nDraft finito: build proposte")
        for b in ev["builds"]:
            sd = f" ±{b['wr_sd']:.1%}" if b.get("wr_sd") is not None else ""
            print(f"  {b['label']}: win rate attesa {b['expected_wr']:.1%}{sd}, terre {b['lands']} {b['basics']}")
        q = ev.get("quality") or {}
        if q and not q.get("game_data"):
            print(f"  nota: {q['note']}")
    elif t == "history":
        wr = f", win rate attesa {ev['deck_wr']:.1%}" if ev.get("deck_wr") is not None else ""
        print(f"[storico] draft {ev['draft_id'][:8]}: {ev.get('deck_label') or 'mazzo non ancora registrato'}{wr}, "
              f"risultato {ev.get('wins')}-{ev.get('losses')}{' (finito)' if ev.get('finished') else ''}")


def default_log() -> Path | None:
    from .arenalog import default_log_paths
    paths = default_log_paths()
    return paths[-1] if paths else None
