"""Test offline del costruttore di mazzi (Fase 6)."""

import numpy as np

from draftbot.engine.book import PAIRS, Card, CardBook
from draftbot.engine.build import Builder, land_count
from draftbot.engine.deckmodel import DECK_SLOTS, DeckModel


def card(name, q, colors, mv=2, pips=None, land=False, produces=""):
    return Card(name, q, 0.0, colors, mv, land, False, not land, "common", pips if pips is not None else colors,
                produces)


def model():
    return DeckModel("premier", 0.2, {"mean_q": 1.5, "top3": 1.4, "arch": 0.0, "n_le2": 0.0, "n_ge5": 0.0,
                                      "lands": -0.009, "splash": -0.03, "extra_colors": -0.035},
                     0.95, list(np.linspace(0.06, -0.01, DECK_SLOTS)), 0.55, ["X"], 0, None, "x")


def book(cards):
    basics = [Card(n, 0.0, 0.0, "", 0, True, True, False, "common") for n in
              ("Plains", "Island", "Swamp", "Mountain", "Forest")]
    return CardBook("X", "premier", {c.name: c for c in cards + basics}, 0.56,
                    {p: 0.0 for p in PAIRS}, {p: 0.1 for p in PAIRS})


def test_two_color_build_with_17_lands_and_proportional_basics():
    pool = [card(f"W{i}", 0.02, "W", mv=3, pips="WW") for i in range(14)] + \
           [card(f"U{i}", 0.01, "U", mv=3) for i in range(12)] + [card(f"R{i}", -0.03, "R") for i in range(10)]
    b = Builder(book(pool), model()).best_builds(pool, k=1)[0]
    assert b.main == "WU" and not b.splash
    assert len(b.spells) + b.n_lands == 40 and b.n_lands == 17
    assert b.basics["Plains"] > b.basics["Island"]        # piu' simboli bianchi


def test_splash_cards_and_enough_sources():
    pool = [card(f"W{i}", 0.01, "W", mv=3) for i in range(12)] + [card(f"U{i}", 0.01, "U", mv=3) for i in range(11)] + \
           [card("Bomb", 0.12, "R", mv=4, pips="R"), card("Heavy", 0.12, "R", mv=4, pips="RR")]
    builds = Builder(book(pool), model()).best_builds(pool, k=3)
    sp = [b for b in builds if b.splash == "R"]
    assert sp, "la build con splash della bomba deve comparire"
    names = {c.name for c in sp[0].spells}
    assert "Bomb" in names
    # le carte con due simboli sono ammesse (il costo e' nel valutatore) ma vogliono 4 fonti
    assert sp[0].basics.get("Mountain", 0) >= (4 if "Heavy" in names else 3)


def test_land_count_rule():
    low = [card(f"a{i}", 0, "W", mv=2) for i in range(24)]
    high = [card(f"b{i}", 0, "W", mv=4) for i in range(23)]
    assert land_count(low) == 16 and land_count(high) == 17


def test_not_enough_playables_returns_no_build():
    pool = [card(f"W{i}", 0.01, "W") for i in range(8)] + [card(f"U{i}", 0.01, "U") for i in range(5)]
    assert Builder(book(pool), model()).best_builds(pool) == []


def test_three_colors_need_enough_cards_per_color():
    pool = [card(f"W{i}", 0.02, "W") for i in range(12)] + [card(f"U{i}", 0.02, "U") for i in range(10)] + \
           [card("B1", 0.03, "B")]
    builds = Builder(book(pool), model()).best_builds(pool, k=5)
    assert all(len(b.main) == 2 for b in builds)       # WUB con una sola carta nera non e' a tre colori


def test_alternatives_list_near_equal_bench_cards_only():
    # 23 carte WU nel mazzo; in panchina una quasi uguale all'ultima e una molto peggiore
    pool = [card(f"W{i}", 0.03 - i * 0.001, "W", mv=3) for i in range(12)] + \
           [card(f"U{i}", 0.02 - i * 0.001, "U", mv=3) for i in range(11)] + \
           [card("Quasi", 0.0095, "U", mv=3), card("Scarsa", -0.30, "W", mv=3)]
    b = Builder(book(pool), model()).best_builds(pool, k=1)[0]
    names = {c.name for c in b.spells}
    assert "Quasi" not in names and "Scarsa" not in names
    alts = {a: (o, d) for a, o, d in b.alternatives}
    assert "Quasi" in alts and "Scarsa" not in alts
    assert alts["Quasi"][0] in names and -0.01 <= alts["Quasi"][1] <= 0


def test_needs_creature_classification():
    from draftbot.engine.dependency import needs_creature
    bite = "One or two target creatures you control each deal damage equal to their power to target creature."
    fight = "Target creature you control fights target creature you don't control."
    assert needs_creature(bite, "Sorcery", False, False) == "bite"
    assert needs_creature(fight, "Instant", False, False) == "bite"
    assert needs_creature("Equipped creature gets +2/+0.", "Artifact — Equipment", False, False) == "support"
    assert needs_creature("Deal 3 damage to target creature.", "Instant", False, False) == ""
    assert needs_creature(fight, "Creature — Bear", True, False) == ""     # porta il proprio corpo


def test_dependency_term_prefers_creatures_with_bite_cards():
    import dataclasses
    bite = [dataclasses.replace(card(f"Bite{i}", 0.02, "G"), is_creature=False, needs="bite") for i in range(3)]
    spells = [dataclasses.replace(card(f"S{i}", 0.02, "G"), is_creature=False) for i in range(5)]
    crea = [card(f"C{i}", 0.02, "G") for i in range(15)]
    b = Builder(book(bite + spells + crea), model(), dependency={"bite": 0.0014, "support": 0.0, "c0": 14.0})
    assert abs(b.dependency_value(bite + spells + crea[:12]) - 3 * 0.0014 * (12 - 14)) < 1e-12
    assert b.dependency_value(spells + crea) == 0.0
    assert Builder(book(crea), model()).dependency_value(bite + crea) == 0.0


def test_extra_legendary_copies_are_penalized():
    import dataclasses
    from draftbot.engine.copies import extra_legendary, penalty
    leg = dataclasses.replace(card("Leg", 0.03, "W"), legendary=True)
    other = card("Other", 0.03, "W")
    cards = [leg, other, leg, other, leg]
    assert extra_legendary(cards) == [False, False, True, False, True]
    assert abs(penalty(cards, {"legend": -0.002}) - (-0.004)) < 1e-12
    assert penalty(cards, None) == 0.0


def test_local_search_can_add_a_second_copy():
    """Revisione: la seconda copia di una carta gia' nel mazzo deve poter entrare con gli scambi. Prima restava
    fuori dalla panchina e lo scambio, a +0,97 punti, compariva solo tra le alternative 'quasi equivalenti'."""
    m = DeckModel("premier", 0.2, {"mean_q": 1.5, "top3": 1.4, "arch": 0.0, "n_le2": 0.01, "n_ge5": 0.0,
                                   "lands": -0.009, "splash": -0.03, "extra_colors": -0.035},
                  0.95, list(np.linspace(0.06, -0.01, DECK_SLOTS)), 0.55, ["X"], 0, None, "x")
    pool = [card(f"Big{i}", 0.02, "W", mv=5) for i in range(11)] + \
           [card(f"UBig{i}", 0.02, "U", mv=5) for i in range(11)]
    dup = card("Dup", 0.015, "U", mv=2)          # due copie: stesso oggetto, come nel catalogo delle carte
    pool += [dup, dup, card("Junk", -0.05, "U", mv=3)]
    b = Builder(book(pool), m).best_builds(pool, k=1)[0]
    assert [c.name for c in b.spells].count("Dup") == 2
    assert all(d <= 1e-9 for _, _, d in b.alternatives)


def test_splash_all_candidates_option():
    """Revisione, M2: con l'opzione la ricerca locale prova anche le carte di splash oltre le prime MAX_SPLASH
    (come fa ``alternatives``), sempre al massimo MAX_SPLASH nel mazzo; senza opzione resta come prima."""
    from draftbot.engine import build as B
    m = DeckModel("premier", 0.2, {"mean_q": 1.5, "top3": 1.4, "arch": 0.0, "n_le2": 0.02, "n_ge5": 0.0,
                                   "lands": -0.009, "splash": -0.03, "extra_colors": -0.035},
                  0.95, list(np.linspace(0.06, -0.01, DECK_SLOTS)), 0.55, ["X"], 0, None, "x")
    pool = [card(f"W{i}", 0.0, "W", mv=4) for i in range(12)] + [card(f"U{i}", 0.0, "U", mv=4) for i in range(12)]
    pool += [card(f"R{i}", 0.03, "R", mv=5) for i in range(3)] + [card("Cheap", 0.025, "R", mv=2)]
    off = B.Builder(book(pool), m).build(pool, "WU", "R")
    on = B.Builder(book(pool), m, splash_all=True).build(pool, "WU", "R")
    names = lambda b: [c.name for c in b.spells]
    assert "Cheap" not in names(off)                       # oltre le prime 3 di splash: mai provata
    assert "Cheap" in names(on) and on.score > off.score
    assert sum(not c.castable_in("WU") for c in on.spells) <= B.MAX_SPLASH
    assert B.SPLASH_ALL_CANDIDATES is False


def test_distinct_builds_count_copies():
    """Revisione, B8: build che differiscono solo per il numero di copie restano distinte."""
    from types import SimpleNamespace as NS
    from draftbot.engine.build import distinct_builds
    a, b = NS(name="A"), NS(name="B")
    b1 = NS(spells=[a, a, b])
    b2 = NS(spells=[a, b, b])
    b3 = NS(spells=[b, a, a])
    assert distinct_builds([b1, b2, b3]) == [b1, b2]


def test_valutatore_per_set(tmp_path, monkeypatch):
    # priors/<fmt>_deck_<SET>.yaml: dal set solo i coefficienti; profilo e archetipi restano del modello comune
    from draftbot.engine import deckmodel as dm
    monkeypatch.setattr(dm, "PRIORS_DIR", tmp_path)
    common = dm.DeckModel(format="premier", intercept=0.5, coef={"n_ge5": 0.0015, "mean_q": 1.7}, control_coef=0.9,
                          profile=[0.05, 0.03], playable_share=0.5, train_sets=["AAA", "BBB"], n_decks=10,
                          as_of=None, fitted_at="2026-12-01", lambdas=[1.0, 2.0], lambda_set="AAA")
    common.save(tmp_path / "premier_deck.yaml")
    own = dm.DeckModel(format="premier", intercept=0.4, coef={"n_ge5": -0.0027, "mean_q": 1.6}, control_coef=0.8,
                       profile=[9.0], playable_share=0.9, train_sets=["BBB"], n_decks=4, as_of=None,
                       fitted_at="2026-12-22", lambdas=[7.0], lambda_set="BBB")
    p = own.save(dm.set_deck_model_path("premier", "BBB"))
    with p.open("a", encoding="utf-8") as fh:
        fh.write("set_weight: 1.0\n")
    m = dm.load_deck_model("premier", set_code="BBB")
    assert m.coef["n_ge5"] == -0.0027 and m.intercept == 0.4 and m.control_coef == 0.8 and m.train_sets == ["BBB"]
    # peso di default (0,5): media dei coefficienti
    own.save(dm.set_deck_model_path("premier", "BBB"))
    m = dm.load_deck_model("premier", set_code="BBB")
    assert abs(m.coef["n_ge5"] - (-0.0027 + 0.0015) / 2) < 1e-12 and abs(m.intercept - 0.45) < 1e-12
    assert m.profile == [0.05, 0.03] and m.lambdas == [1.0, 2.0] and m.playable_share == 0.5
    # set senza valutatore proprio, o nessun set: modello comune
    assert dm.load_deck_model("premier", set_code="AAA").coef["n_ge5"] == 0.0015
    assert dm.load_deck_model("premier").coef["n_ge5"] == 0.0015


def test_valutatore_del_set_solo_nel_costruttore(monkeypatch):
    # al pick il motore usa il valutatore comune; il costruttore quello del set (se c'e')
    from types import SimpleNamespace
    from draftbot import enginecli
    from draftbot.engine import deckmodel as dm
    common = object()
    proj = SimpleNamespace(model=common)
    monkeypatch.setattr(enginecli, "load_deck_model", lambda fmt, set_code=None: "set" if set_code == "BBB" else None)
    assert enginecli.builder_model(proj, "BBB", "premier") == "set"
    assert enginecli.builder_model(proj, "AAA", "premier") is common
