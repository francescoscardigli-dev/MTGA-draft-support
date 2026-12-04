"""Test della UI web (Fase 8) e della revisione post-draft, con un motore finto."""

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from draftbot.arenalog.synth import simulate  # noqa: E402
from draftbot.config import load_format  # noqa: E402
from draftbot.engine.review import format_review, review_draft  # noqa: E402
from draftbot.live import LiveSession  # noqa: E402
from draftbot.ui.server import create_app  # noqa: E402

from test_live import _fake_engine  # noqa: E402

IDS = list(range(1000, 1060))


def _session_with_draft(n_lines=None):
    sd = simulate(load_format("premier"), IDS, event_name="PremierDraft_TRK_20261113", seed=4,
                  with_personal_data=False)
    sess = LiveSession()
    sess.engines[("TRK", "premier")] = _fake_engine(IDS)
    return sess, sd, sd.lines if n_lines is None else sd.lines[:n_lines]


def test_review_counts_all_picks_and_loss_is_nonnegative():
    sess, sd, lines = _session_with_draft()
    sess.feed(lines)
    d = sess.parser.results()[0]
    rv = review_draft(sess.engines[("TRK", "premier")], d)
    assert rv["summary"]["n_picks"] == 42
    assert all(p["loss"] is None or p["loss"] >= -1e-12 for p in rv["picks"])
    assert rv["builds"]
    assert "Pick valutati: 42" in format_review(rv)


def test_api_state_drafts_review_and_websocket():
    sess, sd, lines = _session_with_draft()
    app = create_app(None, session=sess)
    with TestClient(app) as client:
        assert "draftbot" in client.get("/").text
        assert client.get("/api/state").json()["pick"] is None
        with client.websocket_connect("/ws") as ws:
            sess.feed(lines[:12])          # alcune buste: arrivano eventi "pick"
            ev = ws.receive_json()
            while ev["type"] == "status":       # prima i messaggi di stato ("draft trovato")
                ev = ws.receive_json()
            assert ev["type"] == "pick" and ev["pack"] == 1
        st = client.get("/api/state").json()
        assert st["pick"]["type"] == "pick"
        sess.feed(lines[12:])
        ds = client.get("/api/drafts").json()
        assert len(ds) == 1 and ds[0]["picks"] == 42
        rv = client.get(f"/api/review/{ds[0]['draft_id']}").json()
        assert rv["summary"]["n_picks"] == 42
        assert client.get("/api/review/sconosciuto").status_code == 404
        assert client.get("/api/state").json()["build"]["type"] == "build"


def test_tail_reports_missing_log_reads_prev_and_preloads(tmp_path, monkeypatch):
    import time as _time
    sess, sd, lines = _session_with_draft()
    loaded = []
    monkeypatch.setattr(LiveSession, "preload", lambda self: loaded.append(True))
    prev = tmp_path / "Player-prev.log"
    prev.write_text("\n".join(lines), encoding="utf-8")
    cur = tmp_path / "Player.log"                       # non esiste ancora: Arena non e' partito
    app = create_app(cur, session=sess, poll=0.05, before=[prev])
    with TestClient(app) as client:
        deadline = _time.time() + 20   # la build del draft puo' richiedere vari secondi su una macchina carica
        while _time.time() < deadline:      # build e messaggio "log non trovato" arrivano in ordine qualsiasi
            st = client.get("/api/state").json()
            if st["build"] and any("log non trovato" in m for m in st["messages"]):
                break
            _time.sleep(0.05)
        st = client.get("/api/state").json()
        assert loaded == [True]
        assert st["build"]["type"] == "build"           # il draft del log precedente e' stato letto
        assert any("log non trovato" in m for m in st["messages"]), st["messages"]
        assert any("draft trovato" in m for m in st["messages"])
        cur.write_text("", encoding="utf-8")
        deadline = _time.time() + 20   # la build del draft puo' richiedere vari secondi su una macchina carica
        while _time.time() < deadline and not any("seguo il log" in m for m in client.get("/api/state").json()["messages"]):
            _time.sleep(0.05)
        assert any("seguo il log" in m for m in client.get("/api/state").json()["messages"])


def test_setup_lists_sets_and_prepare_reaches_ready(monkeypatch):
    """Fase 12: schermata iniziale. La preparazione (carte, dati, motore) arriva a 'ready'."""
    import time

    import draftbot.ui.server as srv
    sess = LiveSession()
    sess.engines[("TRK", "pick_two")] = _fake_engine(IDS)
    calls = []
    monkeypatch.setattr(srv, "prepare_set", lambda code, fmt, publish, update=True: calls.append((code, fmt)) or True)
    monkeypatch.setattr(sess, "engine", lambda s, f: sess.engines.get((s, f)) or _fake_engine(IDS))
    app = create_app(None, session=sess)
    with TestClient(app) as client:
        s = client.get("/api/setup").json()
        codes = {x["code"]: x for x in s["sets"]}
        assert "TRK" in codes and set(codes["TRK"]["formats"]) == {"premier", "pick_two"}
        assert s["prep"]["state"] == "idle"
        assert client.post("/api/prepare", json={"set": "TRK", "format": "draft"}).status_code == 400
        assert client.post("/api/prepare", json={"set": "trk", "format": "pick_two"}).json()["ok"]
        for _ in range(100):
            if client.get("/api/setup").json()["prep"]["state"] == "ready":
                break
            time.sleep(0.05)
        assert client.get("/api/setup").json()["prep"] == {"state": "ready", "set": "TRK", "format": "pick_two"}
    assert calls == [("TRK", "pick_two")]
    assert sess.preferred == ("TRK", "pick_two")


def test_preferred_set_warns_when_log_draft_differs():
    sess, sd, lines = _session_with_draft()      # draft Premier TRK nel log
    sess.preferred = ("TRK", "pick_two")
    evs = []
    sess.on_event(evs.append)
    sess.feed(lines[:40])
    assert any(e["type"] == "error" and "scelto all'inizio" in e["message"] for e in evs)


def test_panel_page_and_shared_script():
    sess, sd, lines = _session_with_draft()
    app = create_app(None, session=sess)
    with TestClient(app) as client:
        page = client.get("/panel").text
        assert "<title>draftbot pannello</title>" in page          # il titolo serve a ritrovare la finestra
        for pane_id in ("options", "pack", "plan", "arch", "signals", "pool", "buildList"):
            assert f'id="{pane_id}"' in page
        js = client.get("/common.js")
        assert js.status_code == 200 and "javascript" in js.headers["content-type"]
        assert "function renderPick" in js.text and "function renderBuilds" in js.text
        assert '<script src="/common.js"></script>' in client.get("/").text


def test_panel_launcher_command_line(tmp_path):
    from pathlib import Path

    from draftbot.ui.panel import TITLE, browser_args, find_browser
    assert find_browser({}) is None
    edge = tmp_path / "x86" / "Microsoft" / "Edge" / "Application" / "msedge.exe"
    chrome = tmp_path / "local" / "Google" / "Chrome" / "Application" / "chrome.exe"
    chrome.parent.mkdir(parents=True)
    chrome.write_text("")
    env = {"PROGRAMFILES(X86)": str(tmp_path / "x86"), "LOCALAPPDATA": str(tmp_path / "local")}
    assert find_browser(env) == chrome
    edge.parent.mkdir(parents=True)
    edge.write_text("")
    assert find_browser(env) == edge                               # Edge prima di Chrome
    args = browser_args(edge, "http://127.0.0.1:8765/panel", Path("prof"), 1920)
    assert "--app=http://127.0.0.1:8765/panel" in args
    assert "--window-position=1476,24" in args                     # in alto a destra
    assert "--disable-features=CalculateNativeWinOcclusion" in args   # si ridisegna anche sopra lo schermo intero
    assert "--disable-backgrounding-occluded-windows" in args
    assert not any(a.startswith("--window-position") for a in browser_args(edge, "u", Path("p"), None))
    assert TITLE == "draftbot pannello"


def test_prepare_runs_pick_model_only_when_needed(monkeypatch):
    """Fase 22c: Prepara stima il modello dei pick del set solo se mancano o sono cambiati i draft data."""
    from draftbot.engine import affinity
    from draftbot.ui import server as srv

    for current in (True, False):
        steps, msgs = [], []
        monkeypatch.setattr(srv, "_run_step", lambda args, publish, label: steps.append(args[0]) or True)
        monkeypatch.setattr(affinity, "is_current", lambda code, fmt, c=current: c)
        assert srv.prepare_set("TRK", "pick_two", msgs.append)
        assert ("fit-affinity" in steps) is (not current)


def test_builds_of_previous_draft_hidden_on_new_pick(tmp_path):
    """Revisione: nella pagina completa i mazzi proposti di un draft restavano visibili durante il draft successivo.
    Si esegue common.js con node (se c'e') su un DOM minimo."""
    import shutil
    import subprocess
    from pathlib import Path
    node = shutil.which("node")
    if not node:
        pytest.skip("node non disponibile")
    js = (Path(__file__).parents[1] / "draftbot" / "ui" / "static" / "common.js").read_text(encoding="utf-8")
    shim = """
const els = {};
function el(id) {
  if (!els[id]) { const s = new Set(); els[id] = {id, innerHTML: "", textContent: "", title: "", dataset: {},
    classList: {add: (c) => s.add(c), remove: (c) => s.delete(c), contains: (c) => s.has(c),
      toggle: (c, f) => { if (f === undefined) f = !s.has(c); f ? s.add(c) : s.delete(c); }}}; }
  return els[id];
}
global.document = {getElementById: el};
"""
    run = """
const pick = (id) => ({type: "pick", draft_id: id, set: "TRK", format: "premier", pack: 1, pick: 1, options: [],
  pack_cards: [], archetypes: {}, pool: [], wheel_possible: false});
el("builds").classList.add("hidden");
renderPick(pick("aaaa1111"));
renderBuilds({type: "build", draft_id: "aaaa1111", set: "TRK", format: "premier", builds: []});
const shown = !el("builds").classList.contains("hidden");
renderPick(pick("aaaa1111"));
const sameDraft = !el("builds").classList.contains("hidden");
renderPick(pick("bbbb2222"));
console.log(JSON.stringify([shown, sameDraft, el("builds").classList.contains("hidden")]));
"""
    f = tmp_path / "t.js"
    f.write_text(shim + js + run, encoding="utf-8")
    out = subprocess.run([node, str(f)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "[true,true,true]"


@pytest.mark.parametrize("page", ["index.html", "panel.html"])
def test_reconnect_reloads_state(tmp_path, page):
    """Revisione, B12: alla riconnessione del WebSocket pagina e pannello chiedono di nuovo /api/state.
    Si esegue lo script della pagina con node su un DOM finto, con WebSocket e fetch finti."""
    import re
    import shutil
    import subprocess
    from pathlib import Path
    node = shutil.which("node")
    if not node:
        pytest.skip("node non disponibile")
    static = Path(__file__).parents[1] / "draftbot" / "ui" / "static"
    common = (static / "common.js").read_text(encoding="utf-8")
    html = (static / page).read_text(encoding="utf-8")
    inline = re.findall(r"<script>(.*?)</script>", html, re.S)[-1]
    shim = """
const els = {};
function el(id) {
  if (!els[id]) { const s = new Set(); els[id] = {id, innerHTML: "", textContent: "", title: "", value: "",
    dataset: {}, style: {}, options: [], disabled: false, appendChild: () => {}, addEventListener: () => {},
    querySelectorAll: () => [], focus: () => {},
    classList: {add: (c) => s.add(c), remove: (c) => s.delete(c), contains: (c) => s.has(c),
      toggle: (c, f) => { if (f === undefined) f = !s.has(c); f ? s.add(c) : s.delete(c); }}}; }
  return els[id];
}
global.document = {getElementById: el, querySelectorAll: () => [], querySelector: () => el("q"),
  addEventListener: () => {}, createElement: () => el("tmp" + Math.random()), body: el("body"), title: ""};
global.window = global; global.addEventListener = () => {};
global.location = {host: "x", reload: () => {}};
global.sessionStorage = {getItem: () => null, setItem: () => {}, removeItem: () => {}};
global.localStorage = global.sessionStorage;
const calls = [];
const resp = (u) => u.includes("/api/setup") ? {sets: [], prep: {}} : u.includes("/api/drafts") ? []
  : u.includes("/api/history") ? [] : {};
global.fetch = (u) => { calls.push(String(u)); return Promise.resolve({ok: true, json: () => Promise.resolve(resp(String(u)))}); };
const sockets = [];
global.WebSocket = function (url) { sockets.push(this); };
const timers = [];
global.setTimeout = (f) => { timers.push(f); return 0; };
global.setInterval = () => 0; global.clearTimeout = () => {}; global.clearInterval = () => {};
"""
    run = """
const nState = () => calls.filter((u) => u.includes("/api/state")).length;
(async () => {
  await new Promise((r) => setImmediate(r));
  sockets[0].onopen();
  const afterFirst = nState();
  sockets[0].onclose();
  timers.splice(0).forEach((f) => f());       // riconnessione
  sockets[sockets.length - 1].onopen();
  await new Promise((r) => setImmediate(r));
  console.log(JSON.stringify([sockets.length, nState() - afterFirst]));
})();
"""
    f = tmp_path / "t.js"
    f.write_text(shim + common + inline + run, encoding="utf-8")
    out = subprocess.run([node, str(f)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip().splitlines()[-1] == "[2,1]"
