"""Aggiornamento del tool da GitHub, per chi l'ha installato dallo ZIP (senza git).

Il canale di aggiornamento e' scritto in ``update.json`` nella cartella del tool: repository, branch e un
numero di versione che si alza solo quando l'aggiornamento e' consigliato, con una nota che dice perche'.

- ``check()`` legge ``update.json`` dal branch su GitHub (raw.githubusercontent.com) e lo confronta con quello
  locale: e' l'avviso che compare nel Terminale, nella pagina della UI e con ``python -m draftbot update``.
- ``install()`` scarica lo ZIP del branch (codeload.github.com) e sostituisce il codice. Non tocca ``data/``
  (database e download), ``.venv/`` e gli altri ambienti Python; i file aggiunti dall'utente (per esempio le
  config create da ``add-set``) restano. Prima salva una copia del codice attuale in ``data/updates/``.
  Se cambia ``pyproject.toml`` reinstalla le dipendenze con il Python in uso.

In una cartella con ``.git`` l'installazione si rifiuta: li' si aggiorna con git.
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
from pathlib import Path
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

def _download_zip(manifest: dict) -> bytes:
    with net.request(zip_url(manifest), timeout=300, retries=2) as r:
        return r.read()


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


def install(root: Path = ROOT, *, data: bytes | None = None, log: Callable[[str], None] = print,
            pip: bool = True) -> int:
    """Installa la versione del branch e restituisce il numero di versione installato."""
    blocker = install_blocker(root)
    if blocker:
        raise UpdateError(blocker)
    local = read_manifest(root)
    work = root / "data" / "updates"
    work.mkdir(parents=True, exist_ok=True)
    if data is None:
        log(f"scarico {zip_url(local)}")
        data = _download_zip(local)
    tmp = work / f"new-{int(time.time())}"
    tmp.mkdir()
    try:
        src = _extract(data, tmp)
        new = read_manifest(src)
        if not (src / "draftbot" / "__init__.py").is_file():
            raise UpdateError("lo ZIP scaricato non contiene il pacchetto draftbot")
        stamp = time.strftime("%Y%m%d-%H%M%S")
        bk = _backup(root, work / f"backup-v{local.get('version', 0)}-{stamp}.zip")
        log(f"copia del codice attuale: {bk}")
        old_pyproject = (root / "pyproject.toml").read_bytes()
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
        log(f"codice aggiornato alla versione {new.get('version', 0)}")
        if pip and (root / "pyproject.toml").read_bytes() != old_pyproject:
            log("dipendenze cambiate: pip install -e .[ui]")
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-e", ".[ui]"], cwd=root, check=True)
        return int(new.get("version", 0))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
