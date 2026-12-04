"""Aggiornamento del tool da GitHub (ZIP del branch), senza rete."""

import io
import json
import threading
import time
import zipfile

import pytest

from draftbot import updater


def _manifest(v, branch="main"):
    return {"version": v, "date": "2026-12-03", "notes": [f"nota {v}"],
            "channel": {"owner": "o", "repo": "r", "branch": branch}}


def _install_dir(tmp_path):
    root = tmp_path / "MTGA-draft-support"
    (root / "draftbot").mkdir(parents=True)
    (root / "draftbot" / "__init__.py").write_text("V = 1\n")
    (root / "draftbot" / "old.py").write_text("tolto nella versione nuova\n")
    (root / "sets").mkdir()
    (root / "sets" / "USER.yaml").write_text("creato da add-set\n")
    (root / "sets" / "TRK.yaml").write_text("vecchio\n")
    (root / "data").mkdir()
    (root / "data" / "draftbot.sqlite").write_text("database\n")
    (root / ".venv").mkdir()
    (root / ".venv" / "marker").write_text("venv\n")
    (root / "pyproject.toml").write_text("[project]\nname='draftbot'\n")
    (root / "update.json").write_text(json.dumps(_manifest(1)))
    return root


def _zip(files, top="mtga-draft-support-main/"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in files.items():
            z.writestr(top + name, text)
    return buf.getvalue()


NEW = {
    "pyproject.toml": "[project]\nname='draftbot'\n",
    "update.json": json.dumps(_manifest(2)),
    "draftbot/__init__.py": "V = 2\n",
    "draftbot/new.py": "nuovo\n",
    "sets/TRK.yaml": "nuovo\n",
    "data/draftbot.sqlite": "NON deve sovrascrivere\n",
}


def test_check_available_and_not(tmp_path):
    root = _install_dir(tmp_path)
    info = updater.check(root, fetch=lambda m: _manifest(2))
    assert info.available and info.remote == 2 and info.local == 1 and info.notes == ["nota 2"]
    assert "aggiornamento consigliato" in info.message()
    assert not updater.check(root, fetch=lambda m: _manifest(1)).available


def test_check_network_error(tmp_path):
    root = _install_dir(tmp_path)

    def boom(m):
        raise updater.net.NetError("HTTP 404")
    info = updater.check(root, fetch=boom)
    assert not info.available and "404" in info.error


def test_urls():
    m = _manifest(1)
    assert updater.manifest_url(m) == "https://raw.githubusercontent.com/o/r/main/update.json"
    assert updater.zip_url(m) == "https://codeload.github.com/o/r/zip/refs/heads/main"


def test_install_preserves_data_and_user_files(tmp_path):
    root = _install_dir(tmp_path)
    logs = []
    v = updater.install(root, data=_zip(NEW), log=logs.append, pip=False)
    assert v == 2
    assert (root / "draftbot" / "__init__.py").read_text() == "V = 2\n"
    assert (root / "draftbot" / "new.py").is_file()
    assert not (root / "draftbot" / "old.py").exists()          # cartella del codice sostituita
    assert (root / "sets" / "TRK.yaml").read_text() == "nuovo\n"
    assert (root / "sets" / "USER.yaml").is_file()               # file dell'utente: restano
    assert (root / "data" / "draftbot.sqlite").read_text() == "database\n"
    assert (root / ".venv" / "marker").is_file()
    assert json.loads((root / "update.json").read_text())["version"] == 2
    backups = list((root / "data" / "updates").glob("backup-v1-*.zip"))
    assert len(backups) == 1
    with zipfile.ZipFile(backups[0]) as z:
        names = set(z.namelist())
    assert "draftbot/old.py" in names and not any(n.startswith(("data/", ".venv/")) for n in names)
    assert [p.name for p in (root / "data" / "updates").iterdir() if p.name.startswith("new-")] == []


def test_install_refuses_git_checkout(tmp_path):
    root = _install_dir(tmp_path)
    (root / ".git").mkdir()
    assert "git" in updater.check(root, fetch=lambda m: _manifest(2)).reason
    with pytest.raises(updater.UpdateError):
        updater.install(root, data=_zip(NEW), pip=False)


def test_install_rejects_bad_zip(tmp_path):
    root = _install_dir(tmp_path)
    with pytest.raises(updater.UpdateError):
        updater.install(root, data=_zip({"../evil.txt": "x"}, top=""), pip=False)
    with pytest.raises(updater.UpdateError):
        updater.install(root, data=_zip({"README.md": "x"}), pip=False)
    assert (root / "draftbot" / "old.py").is_file()               # nessuna modifica


def test_ui_update_button(monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from draftbot.ui import server

    info = updater.UpdateInfo(1, 2, True, notes=["nota"], date="2026-12-03")
    installed, restarted = threading.Event(), threading.Event()
    monkeypatch.setattr(server.updater, "check", lambda: info)

    def fake_install(log=print, progress=None):
        progress("download", "scaricati 1.0 MB", done=True, bytes=1000000)
        progress("copy", "codice aggiornato alla versione 2", done=True)
        installed.set()
        return 2
    monkeypatch.setattr(server.updater, "install", fake_install)
    monkeypatch.setattr(server.time, "sleep", lambda s: None)
    app = server.create_app(None, check_updates=True, restart=restarted.set)
    with TestClient(app) as c:
        for _ in range(50):
            if c.get("/api/update").json()["info"]:
                break
            time.sleep(0.02)
        st = c.get("/api/update").json()
        assert st["info"]["available"] and st["info"]["remote"] == 2
        assert c.post("/api/update").json() == {"started": True}
        assert installed.wait(2) and restarted.wait(2)
        log = c.get("/api/update").json()["log"]
        assert [e["step"] for e in log] == ["download", "copy", "restart"]
        assert log[-1]["message"].startswith("versione 2 installata")


def test_ui_update_none(monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from draftbot.ui import server

    calls = []
    monkeypatch.setattr(server.updater, "check", lambda: calls.append(1) or updater.UpdateInfo(2, 2, False))
    app = server.create_app(None)                                  # nessun controllo all'avvio
    with TestClient(app) as c:
        r = c.post("/api/update")
        assert r.status_code == 400 and "versione 2" in r.json()["detail"]
    assert calls == [1]                                            # il pulsante rifa' il controllo


def test_ui_update_rechecks_when_startup_check_is_old(monkeypatch):
    """Server avviato prima che l'aggiornamento uscisse: il pulsante lo trova lo stesso."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from draftbot.ui import server

    started = threading.Event()
    monkeypatch.setattr(server.updater, "check", lambda: updater.UpdateInfo(1, 2, True))
    monkeypatch.setattr(server.updater, "install", lambda log=print, progress=None: started.set() or 2)
    monkeypatch.setattr(server.time, "sleep", lambda s: None)
    app = server.create_app(None, restart=lambda: None)
    with TestClient(app) as c:
        assert c.post("/api/update").json() == {"started": True}
        assert started.wait(2)


def test_install_reports_progress_by_step(tmp_path):
    root = _install_dir(tmp_path)
    seen = []
    updater.install(root, data=_zip(NEW), log=lambda m: None, pip=False,
                    progress=lambda step, msg, **kw: seen.append((step, kw.get("done", False))))
    done = [s for s, d in seen if d]
    assert done == ["download", "check", "backup", "copy", "deps"]
    assert [s for s, _ in seen][0] == "download"
    assert {s for s, _ in seen} <= {k for k, _ in updater.STEPS}


def test_download_zip_reports_bytes(monkeypatch):
    payload = b"x" * (200 * 1024)

    class Resp(io.BytesIO):
        headers = {"Content-Length": str(len(payload))}
        def __enter__(self): return self
        def __exit__(self, *a): return False
    monkeypatch.setattr(updater.net, "request", lambda *a, **k: Resp(payload))
    seen = []
    assert updater._download_zip(_manifest(1), lambda b, t: seen.append((b, t))) == payload
    assert seen[-1] == (len(payload), len(payload))


def test_install_defers_changed_launchers(tmp_path):
    """Gli script di avvio cambiati non si sovrascrivono mentre girano: la versione nuova va in .nuovo."""
    root = _install_dir(tmp_path)
    (root / "Avvia draft.bat").write_bytes(b"vecchio\r\n")
    (root / "Avvia draft.command").write_text("uguale\n")
    files = dict(NEW, **{"Avvia draft.bat": "nuovo\r\n", "Avvia draft.command": "uguale\n", "README.md": "x"})
    updater.install(root, data=_zip(files), pip=False)
    assert (root / "Avvia draft.bat").read_bytes() == b"vecchio\r\n"
    assert (root / "Avvia draft.bat.nuovo").read_bytes() == b"nuovo\r\n"
    assert not (root / "Avvia draft.command.nuovo").exists()       # invariato: niente da fare
    assert (root / "README.md").is_file()


def test_restart_with_launcher_exits_with_code(monkeypatch):
    pytest.importorskip("fastapi")
    from draftbot.ui import server

    codes = []
    monkeypatch.setenv("DRAFTBOT_LAUNCHER", "1")
    monkeypatch.setattr(server.os, "_exit", codes.append)
    monkeypatch.setattr(server.os, "execv", lambda *a: codes.append("execv"))
    server.restart_process()
    assert codes == [updater.RESTART_EXIT_CODE]
    monkeypatch.delenv("DRAFTBOT_LAUNCHER")
    monkeypatch.setattr(server.sys, "argv", ["x", "ui", "--open", "--panel", "--port", "9"])
    seen = []
    monkeypatch.setattr(server.os, "execv", lambda exe, args: seen.append(args))
    if server.os.name != "nt":
        assert server.restart_process() is True
        assert seen[0][1:] == ["-m", "draftbot", "ui", "--port", "9"]


def test_install_failing_midway_restores_previous_code(tmp_path, monkeypatch):
    """Revisione: un errore a meta' copia (file bloccato, disco pieno) o durante pip non deve lasciare il tool
    mezzo nuovo e mezzo vecchio: si rimette il codice della copia di sicurezza, come dice la pagina."""
    import shutil
    import subprocess
    root = _install_dir(tmp_path)
    real_copy2 = shutil.copy2

    def copy2(src, dst, *a, **k):
        if str(dst).endswith("update.json"):          # dopo la cartella draftbot/ gia' sostituita
            raise PermissionError("file bloccato")
        return real_copy2(src, dst, *a, **k)

    monkeypatch.setattr(updater.shutil, "copy2", copy2)
    with pytest.raises(PermissionError):
        updater.install(root, data=_zip(NEW), log=lambda m: None, pip=False)
    assert (root / "draftbot" / "__init__.py").read_text() == "V = 1\n"
    assert (root / "draftbot" / "old.py").is_file() and not (root / "draftbot" / "new.py").exists()
    assert (root / "sets" / "TRK.yaml").read_text() == "vecchio\n" and (root / "sets" / "USER.yaml").is_file()
    assert json.loads((root / "update.json").read_text())["version"] == 1
    assert (root / "data" / "draftbot.sqlite").read_text() == "database\n"
    monkeypatch.setattr(updater.shutil, "copy2", real_copy2)

    # dipendenze cambiate e pip che non riesce: stesso ripristino
    def failing_run(*a, **k):
        raise subprocess.CalledProcessError(1, "pip")

    monkeypatch.setattr(updater.subprocess, "run", failing_run)
    new = dict(NEW, **{"pyproject.toml": "[project]\nname='draftbot'\ndependencies=['nuova']\n"})
    with pytest.raises(subprocess.CalledProcessError):
        updater.install(root, data=_zip(new), log=lambda m: None, pip=True)
    assert (root / "draftbot" / "__init__.py").read_text() == "V = 1\n"
    assert "nuova" not in (root / "pyproject.toml").read_text()


# --- file tolti dal repository (revisione, M5b) ------------------------------------------------------------

def _with_removed(root, removed):
    m = json.loads((root / "update.json").read_text())
    m["removed"] = removed
    (root / "update.json").write_text(json.dumps(m))


def test_removed_files_moved_not_deleted_and_idempotent(tmp_path):
    root = _install_dir(tmp_path)
    (root / "priors").mkdir()
    (root / "priors" / "pick_two_imitation_affinity.yaml").write_text("coefficienti\n")
    (root / "priors" / "keep.yaml").write_text("resta\n")
    _with_removed(root, ["priors/pick_two_imitation_affinity.yaml", "priors/non_esiste.yaml"])
    logs = []
    assert updater.apply_removed(root, log=logs.append) == ["priors/pick_two_imitation_affinity.yaml"]
    assert not (root / "priors" / "pick_two_imitation_affinity.yaml").exists()
    assert (root / "priors" / "keep.yaml").is_file()
    [moved] = list((root / "data" / "updates").glob("removed-*/priors/pick_two_imitation_affinity.yaml"))
    assert moved.read_text() == "coefficienti\n"                  # spostato, non cancellato
    assert updater.apply_removed(root, log=logs.append) == []      # ripetibile senza effetti
    assert len(list((root / "data" / "updates").rglob("pick_two_imitation_affinity.yaml*"))) == 1


def test_removed_rejects_absolute_and_dotdot(tmp_path):
    root = _install_dir(tmp_path)
    outside = tmp_path / "fuori.txt"
    outside.write_text("x")
    _with_removed(root, [str(outside), "/etc/passwd", "C:\\Windows\\win.ini", "../fuori.txt", "sets/../../fuori.txt"])
    logs = []
    assert updater.apply_removed(root, log=logs.append) == []
    assert outside.is_file()
    assert sum("assoluto" in m for m in logs) == 3 and sum(".." in m for m in logs) == 2


def test_removed_rejects_outside_data_and_protected(tmp_path):
    root = _install_dir(tmp_path)
    link = root / "sets" / "link"
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "f.txt").write_text("fuori\n")
    try:
        link.symlink_to(tmp_path / "x", target_is_directory=True)
    except OSError:
        link = None
    (root / ".venv" / "lib.py").write_text("venv\n")
    _with_removed(root, ["data/draftbot.sqlite", ".venv/marker", "venv/x.py", "sets/__pycache__/a.pyc",
                         "update.json"] + (["sets/link/f.txt"] if link else []))
    logs = []
    assert updater.apply_removed(root, log=logs.append) == []
    assert (root / "data" / "draftbot.sqlite").is_file() and (root / ".venv" / "marker").is_file()
    assert (root / "update.json").is_file()
    assert all("rifiutato" in m for m in logs) and len(logs) == 5 + bool(link)
    if link:
        assert (tmp_path / "x" / "f.txt").is_file() and any("fuori dalla cartella" in m for m in logs)


def test_removed_rejects_protected_names_in_any_case(tmp_path):
    """Su Windows e macOS "Data/draftbot.sqlite" e' il database dell'utente: va rifiutato come "data/..."."""
    root = _install_dir(tmp_path)
    _with_removed(root, ["Data/draftbot.sqlite", "DATA/draftbot.sqlite", "Update.json", "VENV/x.py"])
    logs = []
    assert updater.apply_removed(root, log=logs.append) == []
    assert (root / "data" / "draftbot.sqlite").is_file()
    assert len(logs) == 4 and all("rifiutato" in m for m in logs)


def test_removed_paths_are_not_in_the_repository():
    """Un file in "removed" si sposta a ogni avvio: se tornasse nel repository sparirebbe in silenzio
    dall'installazione dell'utente. Le voci devono essere file che il repository non ha piu'."""
    m = json.loads((updater.ROOT / "update.json").read_text(encoding="utf-8"))
    for rel in m.get("removed") or []:
        assert not (updater.ROOT / rel).exists(), f"{rel} e' in 'removed' ma c'e' ancora nel repository"


def test_removed_rejects_directories(tmp_path):
    root = _install_dir(tmp_path)
    _with_removed(root, ["sets", "sets/"])
    logs = []
    assert updater.apply_removed(root, log=logs.append) == []
    assert (root / "sets" / "USER.yaml").is_file() and all("cartella" in m for m in logs)


def test_removed_error_does_not_raise(tmp_path, monkeypatch):
    root = _install_dir(tmp_path)
    (root / "a.txt").write_text("a")
    (root / "b.txt").write_text("b")
    _with_removed(root, ["a.txt", "b.txt"])
    real = updater.shutil.move

    def flaky(src, dst):
        if src.endswith("a.txt"):
            raise PermissionError("file bloccato")
        return real(src, dst)
    monkeypatch.setattr(updater.shutil, "move", flaky)
    logs = []
    assert updater.apply_removed(root, log=logs.append) == ["b.txt"]
    assert (root / "a.txt").is_file() and any("bloccato" in m for m in logs)
    (root / "update.json").write_text("{non json")                   # manifest rotto: nessun errore
    assert updater.apply_removed(root, log=logs.append) == []


def test_install_applies_removed_of_new_version(tmp_path):
    root = _install_dir(tmp_path)
    (root / "priors").mkdir()
    (root / "priors" / "premier_imitation_affinity.yaml").write_text("coefficienti\n")
    new = dict(NEW)
    m = _manifest(2)
    m["removed"] = ["priors/premier_imitation_affinity.yaml"]
    new["update.json"] = json.dumps(m)
    assert updater.install(root, data=_zip(new), log=lambda s: None, pip=False) == 2
    assert not (root / "priors" / "premier_imitation_affinity.yaml").exists()
    assert list((root / "data" / "updates").glob("removed-*/priors/premier_imitation_affinity.yaml"))
