"""Aggiornamento del tool da GitHub, per chi l'ha installato dallo ZIP (senza git).

Il canale di aggiornamento e' scritto in ``update.json`` nella cartella del tool: repository, branch e un
numero di versione che si alza solo quando l'aggiornamento e' consigliato, con una nota che dice perche'.

- ``check()`` legge ``update.json`` dal branch su GitHub (raw.githubusercontent.com) e lo confronta con quello
  locale: e' l'avviso che compare nel Terminale, nella pagina della UI e con ``python -m draftbot update``.
- ``install()`` scarica lo ZIP del branch (codeload.github.com) e sostituisce il codice. Non tocca ``data/``
  (database e download), ``.venv/`` e gli altri ambienti Python; i file aggiunti dall'utente (per esempio le
  config create da ``add-set``) restano. Prima salva una copia del codice attuale in ``data/updates/`` e, se
  l'installazione si interrompe a meta' (copia o dipendenze), la rimette al suo posto.
  Se cambia ``pyproject.toml`` reinstalla le dipendenze con il Python in uso.

In una cartella con ``.git`` l'installazione si rifiuta: li' si aggiorna con git.

File tolti dal repository (M5b): la copia lascia al loro posto i file che non ci sono piu' nella versione nuova
(fuori da ``draftbot/``). ``update.json`` puo' elencarli in ``"removed"`` (percorsi relativi alla cartella del
tool); ``apply_removed`` li sposta in ``data/updates/removed-<data>/`` senza cancellarli. Gira all'avvio del
server (cioe' con il codice nuovo, anche se l'installazione l'ha fatta il codice vecchio) e alla fine di
``install``. Chi toglie un file dal repository lo aggiunge a ``"removed"``.
"""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Callable

from . import net
from .config import ROOT

MANIFEST = "update.json"
# mai toccati dall'aggiornamento (oltre a cio' che inizia con un punto, es. .venv, .git)
PROTECTED = {"data", "venv", "env", "__pycache__", "build", "dist"}
# cartelle sostituite per intero: i file tolti dal repository spariscono anche dall'installazione
REPLACED = {"draftbot"}
# script di avvio: la shell (bash, cmd) li legge un pezzo alla volta mentre girano, quindi non si sovrascrivono:
# la versione nuova va in "<nome>.nuovo" e lo script la mette al suo posto al lancio successivo
LAUNCHER_SUFFIXES = {".bat", ".cmd", ".command", ".sh"}
PENDING_SUFFIX = ".nuovo"
# codice d'uscita con cui il server chiede allo script di avvio di rilanciarlo (dopo un aggiornamento)
RESTART_EXIT_CODE = 75


class UpdateError(RuntimeError):
    pass


@dataclass
class UpdateInfo:
    local: int
    remote: int | None
    available: bool
    notes: list[str] = field(default_factory=list)
    date: str = ""
    branch: str = ""
    error: str = ""
    can_install: bool = True
    reason: str = ""

    def as_dict(self) -> dict:
        return self.__dict__.copy()

    def message(self) -> str:
        if self.error:
            return f"controllo aggiornamenti non riuscito: {self.error}"
        if not self.available:
            return f"tool aggiornato (versione {self.local})"
        head = f"aggiornamento consigliato: versione {self.remote} del {self.date} (installata: {self.local})"
        return head + "".join(f"\n  - {n}" for n in self.notes)


def read_manifest(root: Path = ROOT) -> dict:
    p = root / MANIFEST
    if not p.is_file():
        return {"version": 0}
    return json.loads(p.read_text(encoding="utf-8"))


def _channel(manifest: dict) -> tuple[str, str, str]:
    ch = manifest.get("channel") or {}
    try:
        return ch["owner"], ch["repo"], ch["branch"]
    except KeyError as e:
        raise UpdateError(f"{MANIFEST} senza canale di aggiornamento ({e})") from None


def manifest_url(manifest: dict) -> str:
    owner, repo, branch = _channel(manifest)
    return f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{MANIFEST}"


def zip_url(manifest: dict) -> str:
    owner, repo, branch = _channel(manifest)
    return f"https://codeload.github.com/{owner}/{repo}/zip/refs/heads/{branch}"


def fetch_remote_manifest(manifest: dict) -> dict:
    with net.request(manifest_url(manifest) + f"?t={int(time.time())}", timeout=15, retries=1) as r:
        return json.loads(r.read().decode("utf-8"))


def install_blocker(root: Path = ROOT) -> str:
    if (root / ".git").exists():
        return "cartella gestita con git: aggiorna con git pull"
    if not (root / "pyproject.toml").is_file() or not (root / "draftbot").is_dir():
        return f"{root} non sembra la cartella del tool"
    return ""


def check(root: Path = ROOT, fetch: Callable[[dict], dict] | None = None) -> UpdateInfo:
    fetch = fetch or fetch_remote_manifest
    local = read_manifest(root)
    lv = int(local.get("version", 0))
    blocker = install_blocker(root)
    try:
        remote = fetch(local)
    except (net.NetError, OSError, ValueError, UpdateError) as e:
        return UpdateInfo(lv, None, False, error=str(e), can_install=not blocker, reason=blocker)
    rv = int(remote.get("version", 0))
    return UpdateInfo(lv, rv, rv > lv, notes=list(remote.get("notes") or []), date=remote.get("date", ""),
                      branch=(remote.get("channel") or {}).get("branch", ""),
                      can_install=not blocker, reason=blocker)


# --------------------------------------------------------------------------- installazione

def _download_zip(manifest: dict, progress: Callable[[int, int | None], None] | None = None) -> bytes:
    """Scarica lo ZIP a pezzi, chiamando ``progress(byte scaricati, byte totali o None)``."""
    with net.request(zip_url(manifest), timeout=300, retries=2) as r:
        total = r.headers.get("Content-Length") if getattr(r, "headers", None) else None
        total = int(total) if total and str(total).isdigit() else None
        buf = io.BytesIO()
        last = 0.0
        while True:
            chunk = r.read(64 * 1024)
            if not chunk:
                break
            buf.write(chunk)
            now = time.monotonic()
            if progress and now - last >= 0.3:
                last = now
                progress(buf.tell(), total)
        if progress:
            progress(buf.tell(), total)
        return buf.getvalue()


def _is_protected(name: str) -> bool:
    return name.startswith(".") or name in PROTECTED


def _extract(data: bytes, dest: Path) -> Path:
    """Estrae lo ZIP in ``dest`` (controllando i percorsi) e restituisce la cartella con il codice."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for m in z.infolist():
            target = (dest / m.filename).resolve()
            if not target.is_relative_to(dest.resolve()):
                raise UpdateError(f"percorso non valido nello ZIP: {m.filename}")
        z.extractall(dest)
    tops = [p for p in dest.iterdir() if p.is_dir()]
    if len(tops) == 1 and (tops[0] / "pyproject.toml").is_file():
        return tops[0]
    if (dest / "pyproject.toml").is_file():
        return dest
    raise UpdateError("lo ZIP scaricato non contiene il tool")


def _backup(root: Path, dest: Path) -> Path:
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for top in root.iterdir():
            if _is_protected(top.name):
                continue
            for p in ([top] if top.is_file() else sorted(top.rglob("*"))):
                if p.is_file() and "__pycache__" not in p.parts:
                    z.write(p, p.relative_to(root))
    return dest


def _restore(root: Path, backup: Path) -> None:
    """Rimette il codice com'era nella copia di sicurezza: dopo un errore a meta' installazione (copia o
    dipendenze) il tool non deve restare mezzo nuovo e mezzo vecchio. Toglie i file arrivati con l'installazione
    interrotta (anche gli script ``.nuovo``) e riscrive quelli della copia; ``data/`` e gli ambienti non si toccano."""
    with zipfile.ZipFile(backup) as z:
        names = {n.replace("\\", "/") for n in z.namelist()}
        for top in root.iterdir():
            if _is_protected(top.name):
                continue
            for p in ([top] if top.is_file() else sorted(top.rglob("*"), reverse=True)):
                rel = p.relative_to(root).as_posix()
                if p.is_file() and "__pycache__" not in p.parts and rel not in names:
                    p.unlink()
        z.extractall(root)


def _removed_target(root: Path, rel) -> tuple[Path | None, str]:
    """Percorso da togliere per una voce di ``"removed"``, oppure ``None`` e il motivo del rifiuto."""
    if not isinstance(rel, str) or not rel.strip():
        return None, "voce non valida"
    if PurePosixPath(rel).is_absolute() or PureWindowsPath(rel).is_absolute() or PureWindowsPath(rel).drive:
        return None, "percorso assoluto"
    parts = PureWindowsPath(rel).parts         # accetta / e \ come separatori
    if any(x == ".." for x in parts):
        return None, "percorso con .."
    parts = [x for x in parts if x not in ("", ".")]
    if not parts:
        return None, "voce non valida"
    # confronto senza maiuscole: su Windows e macOS "Data/..." e' la cartella data/ dell'utente
    low = [x.lower() for x in parts]
    if _is_protected(low[0]) or any(x.startswith(".") or x == "__pycache__" for x in low):
        return None, "cartella protetta"
    if low[0] == MANIFEST.lower() and len(parts) == 1:
        return None, "file del canale di aggiornamento"
    target = root.joinpath(*parts)
    try:
        if not target.resolve().is_relative_to(root.resolve()):
            return None, "fuori dalla cartella del tool"
    except OSError:
        return None, "percorso non leggibile"
    if target.is_symlink():
        return None, "collegamento"
    if target.is_dir():
        return None, "cartella"
    return target, ""


def apply_removed(root: Path = ROOT, log: Callable[[str], None] = print) -> list[str]:
    """Sposta in ``data/updates/removed-<data>/`` i file elencati in ``"removed"`` di ``update.json`` che ci sono
    ancora. Si puo' ripetere senza effetti (un file gia' spostato non c'e' piu'); un errore non si propaga
    (all'avvio del server non deve fermare niente). Restituisce i percorsi spostati."""
    moved: list[str] = []
    try:
        removed = read_manifest(root).get("removed") or []
        if not isinstance(removed, list):
            log(f"{MANIFEST}: 'removed' non e' un elenco: ignorato")
            return moved
        dest_dir = root / "data" / "updates" / f"removed-{time.strftime('%Y-%m-%d')}"
        for rel in removed:
            try:
                target, why = _removed_target(root, rel)
                if target is None:
                    log(f"file da togliere rifiutato ({why}): {rel}")
                    continue
                if not target.is_file():
                    continue                    # gia' tolto: niente da fare
                relp = target.relative_to(root)
                dest = dest_dir / relp
                n = 1
                while dest.exists():
                    dest = dest_dir / relp.parent / f"{relp.name}.{n}"
                    n += 1
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(target), str(dest))
                moved.append(relp.as_posix())
                log(f"tolto {relp.as_posix()} (non e' piu' nel tool): copia in {dest}")
            except Exception as e:           # un file bloccato non ferma gli altri
                log(f"non riesco a togliere {rel}: {e}")
    except Exception as e:
        log(f"file da togliere: errore ({e})")
    return moved


# passi dell'installazione, nell'ordine (la UI li mostra in una finestra di avanzamento)
STEPS = [("download", "scarico la nuova versione da GitHub"),
         ("check", "controllo i file scaricati"),
         ("backup", "copia di sicurezza del codice attuale"),
         ("copy", "installo i file nuovi"),
         ("deps", "dipendenze Python"),
         ("restart", "riavvio del server")]

Progress = Callable[..., None]


def install(root: Path = ROOT, *, data: bytes | None = None, log: Callable[[str], None] = print,
            pip: bool = True, progress: Progress | None = None) -> int:
    """Installa la versione del branch e restituisce il numero di versione installato.

    ``progress(step, message, **extra)`` riceve l'avanzamento per passo (``STEPS``); ``extra`` puo' avere
    ``bytes``/``total`` (download) e ``done=True`` alla fine di un passo."""
    def step(name: str, message: str, **extra) -> None:
        log(message)
        if progress:
            progress(name, message, **extra)

    blocker = install_blocker(root)
    if blocker:
        raise UpdateError(blocker)
    local = read_manifest(root)
    work = root / "data" / "updates"
    work.mkdir(parents=True, exist_ok=True)
    if data is None:
        step("download", f"scarico {zip_url(local)}")
        data = _download_zip(local, (lambda b, t: progress("download", "", bytes=b, total=t)) if progress else None)
    step("download", f"scaricati {len(data) / 1e6:.1f} MB", done=True, bytes=len(data))
    tmp = work / f"new-{int(time.time())}"
    tmp.mkdir()
    try:
        step("check", "controllo i file scaricati")
        src = _extract(data, tmp)
        new = read_manifest(src)
        if not (src / "draftbot" / "__init__.py").is_file():
            raise UpdateError("lo ZIP scaricato non contiene il pacchetto draftbot")
        step("check", f"file scaricati corretti: versione {new.get('version', 0)}", done=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        step("backup", "copia di sicurezza del codice attuale")
        bk = _backup(root, work / f"backup-v{local.get('version', 0)}-{stamp}.zip")
        step("backup", f"copia del codice attuale: {bk}", done=True)
        step("copy", "installo i file nuovi")
        old_pyproject = (root / "pyproject.toml").read_bytes()
        try:
            for item in sorted(src.iterdir()):
                if _is_protected(item.name):
                    continue
                target = root / item.name
                if item.is_dir():
                    if item.name in REPLACED and target.exists():
                        shutil.rmtree(target)
                    shutil.copytree(item, target, dirs_exist_ok=True,
                                    ignore=shutil.ignore_patterns("__pycache__"))
                elif target.is_file() and target.read_bytes() == item.read_bytes():
                    continue
                elif item.suffix in LAUNCHER_SUFFIXES and target.exists():
                    shutil.copy2(item, target.with_name(target.name + PENDING_SUFFIX))
                    log(f"{item.name}: nuova versione pronta, attiva dal prossimo avvio")
                else:
                    shutil.copy2(item, target)
            step("copy", f"codice aggiornato alla versione {new.get('version', 0)}", done=True)
            if pip and (root / "pyproject.toml").read_bytes() != old_pyproject:
                step("deps", "dipendenze cambiate: pip install -e .[ui] (qualche minuto)")
                subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-e", ".[ui]"], cwd=root, check=True)
                step("deps", "dipendenze installate", done=True)
            else:
                step("deps", "dipendenze invariate", done=True)
            apply_removed(root, log=log)
        except BaseException as e:
            # errore a meta' (file bloccato, disco pieno, pip senza rete...): si rimette il codice di prima
            try:
                _restore(root, bk)
            except Exception as e2:
                raise UpdateError(f"{e}; ripristino non riuscito ({e2}): il codice di prima e' in {bk}") from e
            log(f"installazione interrotta ({e}): rimesso il codice di prima")
            raise
        return int(new.get("version", 0))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
