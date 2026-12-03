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

    def fake_install(log=print):
        log("codice aggiornato alla versione 2")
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


def test_ui_update_none(monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from draftbot.ui import server

    app = server.create_app(None)                                  # nessun controllo: niente da installare
    with TestClient(app) as c:
        assert c.post("/api/update").status_code == 400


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
