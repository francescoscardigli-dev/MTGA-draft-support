"""Test offline della Fase 7: wheel, segnali, lettura live del log."""

import numpy as np

from draftbot.arenalog.synth import simulate
from draftbot.config import load_format
from draftbot.engine.book import PAIRS, Card, CardBook
from draftbot.engine.build import Builder
from draftbot.engine.deckmodel import DECK_SLOTS, DeckModel
from draftbot.engine.projection import ArchetypeModel, Projector
from draftbot.engine.signals import SignalBaseline, SignalState, availability
from draftbot.engine.wheel import LogitWheel, fit_logit_wheel, survival
from draftbot.live import Engine, LiveSession, LogTailer


def card(name, q, colors):
    return Card(name, q, 0.0, colors, 2, False, False, True, "common", colors)


def test_survival_decreases_with_weight_and_passes():
    w = np.array([10.0, 1.0, 1.0, 1.0, 1.0])
    s = survival(w, passes=3, per_pick=1)
    assert s[0] < s[1]
    assert np.all(survival(w, 7, 1) <= s)


def test_logit_wheel_learns_popularity():
    fmt = load_format("premier")
    rng = np.random.default_rng(0)
    cards = [card(f"C{i}", 0.0, "W") for i in range(40)]
    pop = {c.name: float(i) / 40 for i, c in enumerate(cards)}
    samples = []
    for _ in range(300):
        rem = list(rng.choice(cards, 10, replace=False))
        # le 7 piu' popolari vengono prese, le altre tornano
        order = np.argsort([-pop[c.name] for c in rem])
        y = np.ones(10)
        y[order[:7]] = 0
        samples.append((rem, y))
    m = fit_logit_wheel(samples, fmt, pop)
    s = m.survival(samples[0][0], fmt, pop)
    y = samples[0][1]
    assert s[y == 1].min() > s[y == 0].max()


def test_signals_accumulate_by_direction():
    fmt = load_format("premier")
    base = SignalBaseline({(0, 1): dict.fromkeys("WUBRG", 0.0), (1, 1): dict.fromkeys("WUBRG", 0.0)})
    st = SignalState()
    st.observe(0, 0, [card("X", 0.05, "W")], fmt, base)          # primo pick: ignorato
    assert st.n["left"] == 0
    st.observe(0, 1, [card("A", 0.05, "W"), card("B", -0.03, "U")], fmt, base)
    st.observe(1, 1, [card("C", 0.04, "R")], fmt, base)
    # offerta = qualita' sopra la soglia di giocabilita' (-2 punti); la carta blu e' sotto soglia
    assert abs(st.by_dir["left"]["W"] - 0.07) < 1e-9 and st.by_dir["left"]["U"] == 0.0
    assert abs(st.by_dir["right"]["R"] - 0.06) < 1e-9
    same, other = st.pair_signal("left")
    assert abs(same["WU"] - 0.07) < 1e-9 and abs(other["BR"] - 0.06) < 1e-9
    av = availability([card("A", 0.05, "W"), card("B", 0.03, "W"), card("G", 0.0, "WG")])
    assert abs(av["W"] - (0.07 + 0.05 + 0.02)) < 1e-9 and abs(av["G"] - 0.02) < 1e-9


def test_future_shift_uses_direction_of_remaining_packs():
    from draftbot.engine.signals import future_shift
    fmt = load_format("premier")       # direzioni: sinistra, destra, sinistra
    st = SignalState()
    st.by_dir["left"]["W"], st.n["left"] = 0.10, 2      # bianco aperto da destra (buste 1 e 3)
    sh = future_shift(st, fmt, 0, 5, 1.0)
    # pick rimasti: 8 della busta 1 (sinistra), 14 della busta 2 (destra, nessun segnale), 14 della 3
    expected = 0.05 * (8 + 14) / (8 + 14 + 14)
    assert abs(sh["WU"] - expected) < 1e-9 and sh["UB"] == 0.0
    assert future_shift(st, fmt, 0, 5, 0.0) == {}


def test_open_color_shift_changes_recommendation():
    # due carte uguali di colori diversi: con il bianco aperto il motore preferisce la bianca
    w, u = card("W1", 0.03, "W"), card("U1", 0.03, "U")
    from draftbot.engine.pick import recommend
    from test_engine import projector
    p = projector([w, u])
    shift = {a: (0.01 if "W" in a else 0.0) for a in PAIRS}
    opts, _ = recommend(p, [], [u, w], k=2, shift=shift)
    assert opts[0].names == ("W1",)
    opts, _ = recommend(p, [], [w, u], k=2, shift={a: (0.01 if "U" in a else 0.0) for a in PAIRS})
    assert opts[0].names == ("U1",)


def test_early_temp_flattens_archetypes_in_first_pack():
    from test_engine import projector
    pool = [card(f"W{i}", 0.05, "W") for i in range(3)] + [card("U0", 0.05, "U")]
    p = projector(pool, lambdas=[400.0] * 10)
    sharp = max(p.probs(pool).values())
    p.arch.early_temp = 0.3
    assert max(p.probs(pool).values()) < sharp


def test_tailer_handles_partial_lines_and_rotation(tmp_path):
    p = tmp_path / "Player.log"
    p.write_text("riga 1\nriga 2 incompl")
    t = LogTailer(p)
    assert t.read_new() == ["riga 1"]
    with p.open("a") as fh:
        fh.write("eta\nriga 3\n")
    assert t.read_new() == ["riga 2 incompleta", "riga 3"]
    p.write_text("nuova sessione\n")              # file ricreato e piu' corto
    assert t.read_new() == ["nuova sessione"]


def _fake_engine(ids):
    cards = {f"N{g}": card(f"N{g}", 0.01 * ((g * 7) % 9 - 4), "WUBRG"[g % 5]) for g in ids}
    for n in ("Plains", "Island", "Swamp", "Mountain", "Forest"):
        cards[n] = Card(n, 0.0, 0.0, "", 0, True, True, False, "common")
    book = CardBook("TRK", "premier", cards, 0.56, {p: 0.0 for p in PAIRS}, {p: 0.1 for p in PAIRS})
    model = DeckModel("premier", 0.2, {"mean_q": 1.5, "top3": 1.4, "arch": 0.0, "n_le2": 0, "n_ge5": 0,
                                       "lands": -0.009, "splash": -0.03, "extra_colors": -0.035},
                      0.95, list(np.linspace(0.06, -0.01, DECK_SLOTS)), 0.55, ["X"], 0, None, "x")
    proj = Projector(book, model, load_format("premier"), ArchetypeModel([200.0] * 10))
    eng = Engine("TRK", "premier", proj, Builder(book, model), {g: f"N{g}" for g in ids})
    eng.wheel = LogitWheel([-1.0, 1.0, 0.0, -1.0, 2.0])
    return eng


def test_live_session_emits_pick_and_build_events():
    ids = list(range(1000, 1060))
    sd = simulate(load_format("premier"), ids, event_name="PremierDraft_TRK_20261113", seed=3,
                  with_personal_data=False)
    sess = LiveSession()
    sess.engines[("TRK", "premier")] = _fake_engine(ids)
    events = []
    sess.on_event(events.append)
    # riga per riga, come in diretta: un evento per ogni busta prima del pick
    for ln in sd.lines:
        sess.feed([ln])
    picks = [e for e in events if e["type"] == "pick"]
    builds = [e for e in events if e["type"] == "build"]
    assert len(picks) == 42
    assert picks[0]["pack"] == 1 and picks[0]["pick"] == 1 and picks[0]["pool_size"] == 0
    assert picks[-1]["pool_size"] == 41
    assert all(len(e["options"]) >= 1 for e in picks)
    assert picks[0]["wheel_possible"] and not picks[10]["wheel_possible"]
    assert len(builds) == 1


def test_pack_order_puts_basic_lands_last():
    from types import SimpleNamespace as C
    from draftbot.live import pack_order
    pack = [C(name="debole", q=-0.04, is_basic=False), C(name="Island", q=0.0, is_basic=True),
            C(name="forte", q=0.03, is_basic=False)]
    assert [c.name for c in pack_order(pack)] == ["forte", "debole", "Island"]


def test_live_session_archives_clean_log_of_each_draft():
    """A fine draft il log ripulito (come log-clean) finisce in data/drafts/ e si rilegge con tutti i pick."""
    from draftbot.arenalog.parser import parse_files
    from draftbot.paths import data_dir
    ids = list(range(1000, 1060))
    sd = simulate(load_format("premier"), ids, event_name="PremierDraft_TRK_20261113", seed=3,
                  with_personal_data=True)
    sess = LiveSession()
    sess.engines[("TRK", "premier")] = _fake_engine(ids)
    events = []
    sess.on_event(events.append)
    for ln in sd.lines:
        sess.feed([ln])
    files = list((data_dir() / "drafts").glob("*_TRK_premier_*.log"))
    assert len(files) == 1
    text = files[0].read_text(encoding="utf-8")
    for secret in ("MarioRossi", "mario.rossi@example.com", "eyJhbGci", "ABCDEFGHJKLMNPQRSTUVWXYZ23"):
        assert secret not in text, secret
    drafts = parse_files([files[0]]).results()
    assert len(drafts) == 1 and sum(len(p.picked) for p in drafts[0].picks) == 42
    assert any(e["type"] == "status" and "log del draft salvato" in e["message"] for e in events)


def test_archive_keeps_each_draft_in_its_own_file():
    """Revisione: con due draft nella stessa sessione di Arena ogni file di data/drafts contiene solo il suo draft,
    con il suo ID (prima il file del secondo draft conteneva anche il primo, con ID inventati uguali tra file)."""
    from draftbot.arenalog.parser import parse_files
    from draftbot.paths import data_dir
    ids = list(range(1000, 1060))
    ida, idb = "aaaaaaaa-1111-4222-8333-444455556666", "bbbbbbbb-1111-4222-8333-444455556666"
    a = simulate(load_format("premier"), ids, event_name="PremierDraft_TRK_20261113", seed=3, draft_id=ida,
                 with_personal_data=True)
    b = simulate(load_format("premier"), ids, event_name="PremierDraft_TRK_20261113", seed=4, draft_id=idb,
                 with_personal_data=False)
    sess = LiveSession()
    sess.engines[("TRK", "premier")] = _fake_engine(ids)
    for ln in a.lines + b.lines:
        sess.feed([ln])
    files = sorted((data_dir() / "drafts").glob("*_TRK_premier_*.log"))
    assert len(files) == 2
    for f in files:
        ds = parse_files([f]).results()
        assert len(ds) == 1, f.name
        assert ds[0].draft_id[:8] in f.name                       # l'ID vero, quello del nome del file
        assert sum(len(p.picked) for p in ds[0].picks) == 42
        text = f.read_text(encoding="utf-8")
        other = idb if ds[0].draft_id == ida else ida
        assert other not in text and "MarioRossi" not in text


def test_history_retried_after_a_failed_save(monkeypatch):
    """Revisione: se il salvataggio nello storico fallisce (es. database occupato) lo stato del draft non risulta
    salvato e si riprova alla lettura successiva; prima si saltava finche' il draft non cambiava."""
    from draftbot import history
    ids = list(range(1000, 1060))
    sd = simulate(load_format("premier"), ids, event_name="PremierDraft_TRK_20261113", seed=3,
                  with_personal_data=False)
    sess = LiveSession()
    sess.archive_on = False
    sess.engines[("TRK", "premier")] = _fake_engine(ids)
    calls = []

    def flaky(con, d, engine_for, builds=None):
        calls.append(d.draft_id)
        if len(calls) == 1:
            raise RuntimeError("database is locked")
        return None

    sess.history_on = False
    sess.feed(sd.lines)                 # tutto il draft, senza storico
    sess.history_on = True
    monkeypatch.setattr(history, "record", flaky)
    events = []
    sess.on_event(events.append)
    sess.update_history()               # primo salvataggio: fallisce
    assert len(calls) == 1
    sess.update_history()               # nessuna novita' nel log: si riprova lo stesso
    assert len(calls) == 2
    sess.update_history()               # salvato: non si ripete
    assert len(calls) == 2
    assert sum(e["type"] == "error" for e in events) == 1


def test_wheel_display_uses_pack_after_the_pick():
    """Revisione: la colonna "Torna" si calcola sulla busta dopo il pick (come nella stima del modello di ritorno);
    sulla busta intera ogni carta aveva una carta popolare in piu' davanti e la probabilita' risultava gonfiata."""
    from types import SimpleNamespace as NS
    from draftbot.live import wheel_display
    fmt = load_format("premier")
    eng = _fake_engine([1000])
    eng.wheel = LogitWheel([-1.0, 1.0, 0.0, 0.0, 0.0])
    pack = [card(f"C{i}", 0.0, "W") for i in range(14)]
    eng.pop = {c.name: 1 - i / 14 for i, c in enumerate(pack)}    # C0 la piu' popolare
    opts = [NS(cards=(pack[0],)), NS(cards=(pack[1],))]
    shown = wheel_display(eng, pack, opts, fmt)
    after = dict(zip([c.name for c in pack[1:]], eng.wheel.survival(pack[1:], fmt, eng.pop)))
    assert all(abs(shown[n] - after[n]) < 1e-12 for n in after)
    full = dict(zip([c.name for c in pack], eng.wheel.survival(pack, fmt, eng.pop)))
    assert shown["C5"] < full["C5"]
    # la carta della prima opzione: dalla busta senza la seconda
    alt = [c for c in pack if c is not pack[1]]
    assert abs(shown["C0"] - dict(zip([c.name for c in alt], eng.wheel.survival(alt, fmt, eng.pop)))["C0"]) < 1e-12


def test_signal_baseline_cache_follows_card_qualities(monkeypatch):
    """Revisione: la baseline dei segnali in data/ si ricalcola se cambiano le qualita' delle carte (prima restava
    quella del primo avvio per sempre, anche dopo l'arrivo dei game data)."""
    from types import SimpleNamespace as NS
    from draftbot.engine import backtest, extras
    pack = ["A", "B", "C"]
    drafts = [NS(picks=[NS(pack_number=0, pick_number=1, pack=pack)])]
    calls = []

    def fake_read(*a, **k):
        calls.append(1)
        return drafts

    monkeypatch.setattr(backtest, "read_drafts", fake_read)

    def bk(q):
        cards = {"A": card("A", q, "W"), "B": card("B", 0.0, "U"), "C": card("C", 0.0, "U")}
        return CardBook("TRK", "premier", cards, 0.56, {p: 0.0 for p in PAIRS}, {p: 0.1 for p in PAIRS})

    b1 = extras.signal_baseline(None, "TRK", "premier", bk(0.05))
    b1b = extras.signal_baseline(None, "TRK", "premier", bk(0.05))     # stessa firma: dalla cache
    assert len(calls) == 1 and b1b.expected == b1.expected
    b2 = extras.signal_baseline(None, "TRK", "premier", bk(-0.05))     # qualita' cambiate: si ricalcola
    assert len(calls) == 2 and b2.expected[(0, 1)]["W"] != b1.expected[(0, 1)]["W"]


def test_progress_live_equals_estimate_on_real_logs():
    """Revisione, B13: progressione dal vivo (pool del pick) e della stima (busta e pick) coincidono a ogni pick."""
    from pathlib import Path
    from draftbot.arenalog import parse_files
    from draftbot.config import format_for
    from draftbot.engine import progress
    from draftbot.live import pick_progress
    fix = Path(__file__).parent / "fixtures" / "logs"
    for name, fmt_name, n in (("premier_trk_real.log", "premier", 42), ("pick_two_trk_real.log", "pick_two", 21)):
        [d] = parse_files([fix / name]).results()
        fmt = format_for(fmt_name, "TRK")
        picks = d.picks
        assert len(picks) == n
        seen = []
        for last in picks:
            live = pick_progress(picks, last, fmt)
            est = progress.of_pick(fmt, last.pack, last.pick)
            assert live == est, (name, last.pack, last.pick, live, est)
            assert progress.turn_in_pack(fmt, est) == last.pick
            seen.append(est)
        assert seen[0] == 0.0 and seen[-1] == 1.0


def test_tailer_multibyte_character_split_between_reads(tmp_path):
    """Revisione, B7: un carattere UTF-8 diviso tra due letture resta intero."""
    p = tmp_path / "Player.log"
    data = "prima riga\nCaffè è pronto\n".encode("utf-8")
    cut = data.index("è".encode("utf-8")) + 1        # a meta' del primo carattere multibyte
    p.write_bytes(data[:cut])
    t = LogTailer(p)
    assert t.read_new() == ["prima riga"]
    with p.open("ab") as fh:
        fh.write(data[cut:])
    assert t.read_new() == ["Caffè è pronto"]
