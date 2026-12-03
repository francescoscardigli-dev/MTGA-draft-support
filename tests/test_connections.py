"""Test della Fase 11: connessioni (qualita' per coppia, payoff ed enabler) e drop a due."""

import numpy as np
import pandas as pd
import pytest

from draftbot.engine.book import PAIRS, Card
from draftbot.engine.build import Builder
from draftbot.engine.deckmodel import SHORT2_MIN, CardArrays, deck_matrix_features
from draftbot.engine.pick import recommend
from draftbot.synergy.connections import (Connections, ConnectionsRuntime, Payoff, shrink_payoffs, theme_kind,
                                          _centered)
from test_engine import card, make_book, make_model, projector


def conn_with(payoffs=None, pair_dev=None):
    return Connections("XXX", "premier", None, pair_dev or {}, payoffs or {})


def test_theme_kind_uses_explicit_kind():
    assert theme_kind("type:Elf") == "type"
    assert theme_kind("kw:Federation", {"kind": "type"}) == "type"
    assert theme_kind("lifegain") == "lifegain"


def test_payoff_value_grows_with_enablers_and_is_capped():
    pay = card("Payoff", 0.02, "B")
    ens = [card(f"E{i}", 0.0, "B") for i in range(12)]
    book = make_book([pay] + ens)
    cx = ConnectionsRuntime(conn_with({"Payoff": [Payoff("kw:X", [e.name for e in ens], 0.002, 3.0, True)]}), book)
    v = [cx.payoff_value([pay] + ens[:k], "WB") for k in (0, 3, 6, 12)]
    assert v[0] == pytest.approx(-0.006)          # nessun enabler: -e0 x pendenza
    assert v[1] == pytest.approx(0.0)             # enabler medi: nessuna correzione
    assert v[2] > v[1]
    assert v[3] == pytest.approx(0.002 * 6.0)     # scarto troncato a +6
    # senza il payoff gli enabler non valgono nulla (a differenza della Fase 5)
    assert cx.payoff_value(ens, "WB") == 0.0
    # un payoff non giocabile nella coppia non conta
    assert cx.payoff_value([pay] + ens, "WU") == 0.0


def test_enabler_rises_after_taking_payoff():
    pay = card("Payoff", 0.02, "B")
    en, other = card("Enabler", 0.01, "B"), card("Other", 0.01, "B")
    pool = [pay] + [card(f"B{i}", 0.0, "B") for i in range(5)]
    cards = pool + [en, other]
    p = projector(cards, lambdas=[400.0] * 10)
    p.connections = ConnectionsRuntime(conn_with({"Payoff": [Payoff("kw:X", ["Enabler"], 0.01, 0.0, True)]}),
                                       p.book)
    opts, _ = recommend(p, pool, [other, en], k=2)
    assert opts[0].names == ("Enabler",)


def test_pair_deviation_changes_archetype_value():
    red = card("Red", 0.02, "R")
    p = projector([red])
    base = p.arch_values([red])
    p.connections = ConnectionsRuntime(conn_with(pair_dev={"Red": {"BR": 0.03, "WR": -0.03}}), p.book)
    after = p.arch_values([red])
    assert after["BR"] > base["BR"] and after["WR"] < base["WR"]
    assert after["UR"] == pytest.approx(base["UR"])


def test_shrink_pulls_noisy_slopes_to_kind_mean():
    df = pd.DataFrame({"kind": ["type"] * 4, "rel": [0.02, 0.0, 0.01, 0.01], "se": [0.05, 0.001, 0.001, 0.001],
                       "theme": "type:A", "card": list("abcd"), "games": 5000, "iwd": 0.0, "e0": 3.0,
                       "in_hand": 0.45})
    out = shrink_payoffs(df)
    noisy = out.iloc[0]
    assert abs(noisy["post"] - 0.0067) < abs(noisy["rel"] - 0.0067)


def test_centered_deviation_removes_card_and_pair_effects():
    rows = []
    for c, qc in (("A", 0.05), ("B", -0.02), ("C", 0.0)):
        for p, qp in (("WU", 0.01), ("BR", -0.01), ("WG", 0.0)):
            n = 10000
            rows.append(dict(card=c, colors=p, day="2026-01-01", n=n, w=n * (0.55 + qc + qp)))
    g = _centered(pd.DataFrame(rows))
    assert np.abs(g["dev"]).max() < 1e-6


def test_short2_feature_counts_missing_two_drops():
    names = [f"c{i}" for i in range(4)]
    cards = [card("c0", 0, "R", mv=2), card("c1", 0, "R", mv=3), card("c2", 0, "R", mv=4), card("c3", 0, "R", mv=2)]
    book = make_book(cards)
    ca = CardArrays.from_book(names, book)
    D = np.array([[2, 10, 9, 0], [5, 5, 5, 3]])
    f = deck_matrix_features(D, ca, pd.Series(["R", "R"]), pd.Series(["", ""]), book)
    assert list(f["short2"]) == [SHORT2_MIN - 2, 0]


def test_builder_prefers_two_drops_with_short2_penalty():
    model = make_model()
    model.coef["short2"] = -0.005
    twos = [card(f"Two{i}", 0.0, "R", mv=2) for i in range(8)]
    fives = [card(f"Five{i}", 0.001, "R", mv=5) for i in range(8)]
    rest = [card(f"R{i}", 0.01, "R", mv=3) for i in range(15)]
    book = make_book(twos + fives + rest)
    b = Builder(book, model).build(twos + fives + rest, "WR")
    assert sum(c.mv == 2 for c in b.spells) >= SHORT2_MIN
