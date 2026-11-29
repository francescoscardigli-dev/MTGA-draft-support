"""Test della Fase 14: adattamento delle carte agli archetipi dai draft data e database scritto a mano."""

import numpy as np
import pandas as pd
import pytest
import yaml

from draftbot.config import ROOT
from draftbot.engine.book import PAIRS
from draftbot.engine.pick import recommend
from draftbot.synergy.connections import Connections, ConnectionsRuntime
from draftbot.synergy.draftfit import (centered, deck_pair, hand_ratings, hand_scale, shrunk,
                                       with_hand_fallback)
from test_engine import card, projector

COLORS = {"G1": "G", "G2": "G", "B1": "B", "R1": "R", "BG": "BG", "L": ""}


def test_deck_pair_from_maindeck_picks():
    picks = [("G1", 1.0)] * 9 + [("B1", 1.0)] * 6 + [("R1", 0.0)] * 8 + [("R1", 1.0)] * 1
    assert deck_pair(picks, COLORS, {"L"}) == "BG"
    # troppo poche carte in mazzo: colori non riconosciuti
    assert deck_pair(picks[:10], COLORS, {"L"}) is None
    # secondo colore troppo piccolo
    assert deck_pair([("G1", 1.0)] * 14 + [("B1", 1.0)] * 3, COLORS, {"L"}) is None


def test_centered_removes_card_and_pair_effects():
    rows = []
    rng = np.random.default_rng(0)
    eff = {("A", "BG"): 0.2, ("A", "RG"): -0.2, ("B", "BG"): 0.0, ("B", "RG"): 0.0}
    base = {"A": 0.6, "B": 0.4}
    for (c, p), e in eff.items():
        for _ in range(4000):
            rows.append((c, p, float(rng.random() < base[c] + e + (0.05 if p == "BG" else 0.0)), rng.integers(2)))
    df = pd.DataFrame(rows, columns=["card", "pair", "y", "half"])
    g = centered(df)
    # con 2 carte e 2 coppie resta solo il contrasto di interazione (A meglio in BG di B), non la forza di BG
    da = g.loc[("A", "BG"), "dev"] - g.loc[("A", "RG"), "dev"]
    db = g.loc[("B", "BG"), "dev"] - g.loc[("B", "RG"), "dev"]
    assert da - db == pytest.approx(0.4, abs=0.05)
    assert g["dev"].groupby(level="card").sum().abs().max() < 1e-6
    # varianza reale e restringimento: 20 carte con interazioni casuali, ripetute nelle due meta'
    rows = []
    true = {(f"C{i}", p): rng.normal(0, 0.1) for i in range(20) for p in ("BG", "RG", "WG")}
    for (c, p), e in true.items():
        for h in (0, 1):
            for _ in range(300):
                rows.append((c, p, float(rng.random() < 0.5 + e), h))
    s, tau, r = shrunk(pd.DataFrame(rows, columns=["card", "pair", "y", "half"]))
    assert tau > 0.03 and r > 0.5
    full = centered(pd.DataFrame(rows, columns=["card", "pair", "y", "half"]))
    assert (s.abs() <= full["dev"].abs() + 1e-12).all()      # restringimento verso 0


def test_hand_fallback_uses_scale_from_cards_with_data():
    d = {"cards": {"A": {"BG": 2, "RG": -1}, "B": {"WB": 2}, "C": {"BG": 1}}}
    pdv = {"A": {"BG": 0.009, "RG": -0.006, "WG": -0.002, "UG": -0.001}}
    # una sola carta con dati: scala non stimabile (troppe poche celle)
    assert hand_scale(pdv, d) == 0.0
    out, notes = with_hand_fallback(pdv, d, {"B": ["WB", "UB", "BR", "BG"]})
    assert "B" not in out and "non stimabile" in notes[0]
    many = {f"A{i}": dict(pdv["A"]) for i in range(10)}
    hd = {"cards": {**{f"A{i}": d["cards"]["A"] for i in range(10)}, "B": {"WB": 2}}}
    out, notes = with_hand_fallback(many, hd, {"B": ["WB", "UB", "BR", "BG"]})
    assert out["B"]["WB"] > 0 > out["B"]["UB"]
    assert sum(out["B"].values()) == pytest.approx(0.0)


def test_archetypes_files_are_valid():
    """I database scritti a mano usano solo coppie note e carte del set."""
    import sqlite3
    for path in (ROOT / "sets").glob("*.archetypes.yaml"):
        d = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert set(d["archetypes"]) == set(PAIRS)
        for name, v in d["cards"].items():
            for k, x in v.items():
                assert k == "note" or (k in PAIRS and x in (-2, -1, 1, 2)), (path.name, name, k)
        assert len(hand_ratings({"cards": d["cards"]})) > 0


def test_archetype_fit_flips_pick_with_commitment():
    """Esempio dell'utente: la carta che milla vale di piu' in BG, poco in RG. Con un pool RG si prende l'altra
    carta verde, con un pool BG la carta da cimitero."""
    mill, plain = card("Mill", 0.040, "G"), card("Plain", 0.037, "G")
    dev = {"Mill": {"BG": 0.012, "RG": -0.012, "WG": 0.0, "UG": 0.0}}
    for colors, expect in (("RG", "Plain"), ("BG", "Mill")):
        pool = [card(f"{colors}{i}", 0.02, colors[i % 2]) for i in range(12)]
        p = projector(pool + [mill, plain], lambdas=[800.0] * 10)
        p.connections = ConnectionsRuntime(Connections("XXX", None, None, dev, {}), p.book, True, False)
        opts, probs = recommend(p, pool, [mill, plain], k=2)
        assert max(probs, key=probs.get) == colors
        assert opts[0].names == (expect,), colors


def test_bomb_still_beats_archetype_fit():
    """Una bomba prevale sull'adattamento all'archetipo."""
    fit, bomb = card("Fit", 0.01, "G"), card("Bomb", 0.07, "G")
    dev = {"Fit": {"BG": 0.015}, "Bomb": {"BG": -0.015}}
    pool = [card(f"BG{i}", 0.02, "BG"[i % 2]) for i in range(16)]
    p = projector(pool + [fit, bomb], lambdas=[800.0] * 10)
    p.connections = ConnectionsRuntime(Connections("XXX", None, None, dev, {}), p.book, True, False)
    opts, _ = recommend(p, pool, [fit, bomb], k=2)
    assert opts[0].names == ("Bomb",)


def test_guard_puts_engine_best_first_when_committed():
    from draftbot.engine.pick import Option, guard_committed
    a = Option((card("Popular", 0.0, "W"),), 0.002, {})
    b = Option((card("OnColor", 0.0, "R"),), 0.006, {})
    ranked = [(a, 0.6), (b, 0.4)]
    assert guard_committed(ranked, {"RG": 0.8}, 0.5)[0][0] is b
    assert guard_committed(ranked, {"RG": 0.8}, 0.1)[0][0] is a      # inizio draft: niente rete
    assert guard_committed(ranked, {"RG": 0.4, "BR": 0.3}, 0.5)[0][0] is a   # colori non decisi
    c = Option((card("Close", 0.0, "R"),), 0.0025, {})
    assert guard_committed([(a, 0.6), (c, 0.4)], {"RG": 0.8}, 0.5)[0][0] is a   # scarto piccolo


def test_draft_plan_alerts_only_when_engine_sees_a_better_pair():
    from draftbot.engine.plan import draft_plan
    pool = [card(f"R{i}", 0.02, "R") for i in range(4)] + [card(f"G{i}", 0.02, "G") for i in range(3)] \
        + [card("U0", 0.02, "U")]
    p = projector(pool)
    probs = {a: 0.1 for a in PAIRS}
    pl = draft_plan(p, pool, probs, None, None)
    assert pl["building"] == "RG" and pl["usable"] == 7 and pl["alert"] is None
    # UR molto aperta: le carte future di UR valgono di piu' -> avviso con le carte utilizzabili in UR
    pl = draft_plan(p, pool, probs, {"UR": 0.05}, {"U": 0.03, "R": 0.0})
    assert pl["alert"] and "UR" in pl["alert"] and "5 carte" in pl["alert"]
    # UB aperta ma con una sola carta utilizzabile: nessun avviso, una riga spiega perche'
    pl = draft_plan(p, pool, probs, {"UB": 0.002}, {"U": 0.02, "B": 0.02})
    assert pl["alert"] is None and pl["note"] and pl["note"].startswith("UB")
    assert draft_plan(p, pool[:2], probs, None, None) is None
