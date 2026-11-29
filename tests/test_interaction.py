"""Fase 13: riconoscimento delle carte di interazione dal testo."""

import pytest

from draftbot.engine.interaction import is_counter, is_interaction, is_removal


@pytest.mark.parametrize("text", [
    "Plasma Cascade deals 3 damage to any target. You may discard a card.",
    "Destroy target creature. Surveil 1.",
    "Target creature gets -2/-2 until end of turn.",
    "One or two target creatures you control each deal damage equal to their power to target creature an opponent controls.",
    "When this artifact enters, exile target nonland permanent an opponent controls until this artifact leaves the battlefield.",
    "Flying\nWhen this creature enters, if you cast it, destroy all nonartifact creatures.",
    "Choose one —\n• Destroy target creature with power 4 or greater.\n• Draw a card.",
    "Each opponent sacrifices a nontoken creature of their choice.",
    "Enchant creature\nEnchanted creature can't attack or block.",
    "{6}, Sacrifice this creature: Choose target creature or planeswalker an opponent controls. Its owner shuffles it into their library.",
])
def test_removal_recognized(text):
    assert is_removal(text)


@pytest.mark.parametrize("text", [
    "When this artifact enters, draw a card.\n{2}, {T}, Sacrifice this artifact: Choose one —\n• This artifact deals 2 damage to target opponent.\n• You gain 3 life.",
    "Choose one —\n• Destroy target artifact.\n• Target creature gets +3/+2 until end of turn.",
    "Trample\nWhen this creature dies, it deals 1 damage to any target.",
    "Whenever you attack, target creature can't block this turn.",
    "Exile target creature you control. Return that card to the battlefield under its owner's control.",
    "When this creature enters, exile target creature card with mana value 3 or less from your graveyard.",
    "{3}{U}, Exile this card from your graveyard: Tap target creature and put a stun counter on it.",
])
def test_not_removal(text):
    assert not is_removal(text)


def test_counter_and_overrides():
    assert is_counter("Kicker {1}{U}\nCounter target spell with mana value 2 or less.")
    assert not is_counter("Counter target activated or triggered ability.")
    assert is_interaction("Draw a card.", "X", {"add": ["X"]})
    assert not is_interaction("Destroy target creature.", "Y", {"remove": ["Y"]})


def test_projection_values_interaction():
    from test_engine import card, make_model, projector
    from draftbot.engine.book import Card
    kill = Card("Kill", 0.0, 0.01, "B", 2, False, False, False, "common", "B", "", True)
    bear = card("Bear", 0.0, "B")
    p = projector([kill, bear])
    p.model.coef["n_inter"] = 0.005
    p.c_inter, p.use_interaction, p.inter_target = 0.005, True, None    # al pick e' spento di default (Fase 13): qui lo si accende
    base = p.arch_values([])
    with_kill, with_bear = p.arch_values([], [kill]), p.arch_values([], [bear])
    assert with_kill["WB"] - with_bear["WB"] == pytest.approx(0.005, rel=0.3)
    assert with_kill["WU"] == pytest.approx(with_bear["WU"])


def test_interaction_target_saturates():
    from test_engine import card, projector
    from draftbot.engine.book import Card
    kills = [Card(f"Kill{i}", 0.0, 0.01, "B", 2, False, False, False, "common", "B", "", True) for i in range(8)]
    p = projector(kills + [card("Bear", 0.0, "B")])
    p.c_inter, p.use_interaction, p.inter_target = 0.005, True, 5.0
    few = p.interaction_value(kills[:2], "WB", 0, 1.0)
    many = p.interaction_value(kills[:7], "WB", 0, 1.0)
    assert few == pytest.approx(0.010) and many == pytest.approx(0.025)   # oltre 5 non conta di piu'
    # il valore marginale di una rimozione in piu': pieno sotto l'obiettivo, zero sopra
    assert p.interaction_value(kills[:3], "WB", 0, 1.0) - few == pytest.approx(0.005)
    assert p.interaction_value(kills[:8], "WB", 0, 1.0) - many == pytest.approx(0.0)
