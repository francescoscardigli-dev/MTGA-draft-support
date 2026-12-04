"""Storico dei draft: risultati dal log, vittorie attese, valutazione del mazzo registrato, riepilogo."""

import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from draftbot import db, history
from draftbot.arenalog.parser import LogParser, read_lines
from draftbot.config import load_format

FIX = Path(__file__).parent / "fixtures" / "logs"


def _draft(name):
    return LogParser().feed(read_lines(FIX / name)).results()[0]


def test_course_from_real_logs():
    d = _draft("premier_trk_real.log")
    assert d.course is not None and (d.course.wins, d.course.losses) == (0, 0)
    assert len(d.course.deck) == 40 and len(d.course.sideboard) == 14 and not d.course.complete
    d2 = _draft("pick_two_trk_real.log")              # corso nella risposta di DraftCompleteDraft
    assert d2.course is not None and d2.course.module == "DeckSelect" and d2.course.deck == []


def _course_line(event, pool, wins, losses, module, deck=None):
    c = {"CourseId": "x", "InternalEventName": event, "CurrentModule": module, "CardPool": pool}
    if wins:
        c["CurrentWins"] = wins
    if losses:
        c["CurrentLosses"] = losses
    if deck:
        c["CourseDeck"] = {"MainDeck": [{"cardId": g, "quantity": 1} for g in deck], "Sideboard": []}
    return "<== EventGetCoursesV2(1)\n" + json.dumps({"Courses": [c]})


def test_course_results_follow_the_event():
    """Le righe dei corsi dopo le partite aggiornano vittorie e sconfitte; un record piu' vecchio non torna indietro."""
    lines = (FIX / "premier_trk_real.log").read_text(encoding="utf-8").splitlines()
    p = LogParser().feed(lines)
    d = p.results()[0]
    pool, ev = d.pool, d.event_name
    for w, l, m in ((1, 0, "CreateMatch"), (3, 1, "CreateMatch"), (1, 0, "CreateMatch"), (5, 3, "Complete")):
        p.feed(_course_line(ev, pool, w, l, m).split("\n"))
        if (w, l) == (1, 0) and d.course.wins == 3:
            assert d.course.losses == 1                     # il record vecchio e' stato ignorato
    assert (d.course.wins, d.course.losses, d.course.complete) == (5, 3, True)
    assert len(d.course.deck) == 40                         # il mazzo resta quello registrato


def test_win_distribution():
    for w, l in ((7, 3), (4, 2)):
        dist = history.win_distribution(0.5, w, l)
        assert sum(dist.values()) == pytest.approx(1.0)
        assert max(dist) == w
    assert history.expected_wins(0.5, 7, 3) == pytest.approx(2.87, abs=0.01)
    assert history.expected_wins(0.6, 4, 2) > history.expected_wins(0.5, 4, 2)
    assert load_format("premier").event_max_wins == 7 and load_format("pick_two").event_max_losses == 2


@dataclass
class C:
    name: str
    colors: str
    q: float = 0.0
    q_sd: float = 0.01
    is_land: bool = False
    is_basic: bool = False


def test_deck_colors():
    spells = [C(f"w{i}", "W") for i in range(9)]
    spells += [C(f"u{i}", "U") for i in range(12)] + [C("b", "B"), C("wb", "WB")]
    assert history.deck_colors(spells) == ("WU", "B")
    tri = [C(f"r{i}", "R") for i in range(8)] + [C(f"g{i}", "G") for i in range(8)] + [C(f"b{i}", "B") for i in range(5)]
    assert history.deck_colors(tri) == ("BRG", "")


class FakeModel:
    intercept, control_coef = 0.5, 0.0


class FakeBook:
    def __init__(self, cards):
        self.cards = {c.name: c for c in cards}


class FakeBuilder:
    """Valutatore finto: win rate = 0,5 + media delle qualita' delle magie."""
    def __init__(self, cards):
        self.book, self.model, self.player_wr = FakeBook(cards), FakeModel(), 0.55

    def evaluate(self, spells, lands, basics, main, splash):
        return sum(c.q for c in spells) / len(spells), 0.0, {}


def test_evaluate_deck_and_uncertainty():
    cards = [C(f"s{i}", "R" if i < 12 else "G", q=0.02, q_sd=0.02) for i in range(23)]
    cards += [C("Mountain", "", is_land=True, is_basic=True), C("Forest", "", is_land=True, is_basic=True)]
    b = FakeBuilder(cards)
    names = [f"s{i}" for i in range(23)] + ["Mountain"] * 9 + ["Forest"] * 8
    est = history.evaluate_deck(b, names)
    assert est.label == "RG" and est.expected_wr == pytest.approx(0.52)
    # 23 carte indipendenti con sd 2 punti: sd della media circa 2/sqrt(23) = 0,42 punti
    assert est.wr_sd == pytest.approx(0.02 / 23 ** 0.5, rel=0.25)
    assert b.book.cards["s0"].q == 0.02                     # il catalogo torna com'era


def test_record_and_summary():
    con = db.connect()
    lines = (FIX / "premier_trk_real.log").read_text(encoding="utf-8").splitlines()
    p = LogParser().feed(lines)
    d = p.results()[0]

    @dataclass
    class Eng:
        names: dict
        builder: object
        game_data: bool = False

    ids = sorted(set(d.course.deck))
    cards = [C(f"c{g}", "W" if i % 2 else "U", q=0.01) for i, g in enumerate(ids)]
    eng = Eng({g: f"c{g}" for g in ids}, FakeBuilder(cards))
    row = history.record(con, d, lambda s, f: eng, builds=[{"label": "WU", "expected_wr": 0.55, "wr_sd": 0.01}])
    assert row["deck_label"] == "WU" and row["deck_wr"] == pytest.approx(0.51) and row["finished"] == 0
    p.feed(_course_line(d.event_name, d.pool, 7, 2, "Complete").split("\n"))
    history.record(con, d, lambda s, f: eng)
    s = history.summary(con)["groups"][0]
    assert (s["wins"], s["losses"], s["finished"], s["event_wins"]) == (7, 2, 1, 7)
    assert s["expected_wr"] == pytest.approx(0.51) and s["real_wr"] == pytest.approx(7 / 9)
    assert s["expected_event_wins"] == pytest.approx(history.expected_wins(0.51, 7, 3))
    assert "WU" in history.format_table(con)
    r = history.rows(con)[0]
    assert r["builds"][0]["label"] == "WU"                  # le build proposte restano dopo l'aggiornamento


def test_manual_result(tmp_path):
    """Risultato scritto a mano (partite da iPhone): vale se e' piu' avanti di quello del log, si puo' togliere."""
    con = db.connect()
    history.connect_table(con)
    con.execute("INSERT INTO my_drafts (draft_id, set_code, format, first_seen, deck_wr, wins, losses, finished) "
                "VALUES ('d1', 'TRK', 'premier', '2026-12-04', 0.6, 1, 0, 0)")
    con.commit()
    r = history.set_manual(con, "d1", 5, 3)
    assert (r["wins"], r["losses"], r["finished"], r["result_source"]) == (5, 3, 1, "a mano")
    g = history.summary(con)["groups"][0]
    assert (g["wins"], g["losses"], g["finished"]) == (5, 3, 1)
    with pytest.raises(ValueError):
        history.set_manual(con, "d1", 8, 0)
    with pytest.raises(KeyError):
        history.set_manual(con, "nessuno", 1, 1)
    con.execute("UPDATE my_drafts SET wins=6, losses=3 WHERE draft_id='d1'")   # il log e' andato piu' avanti
    con.commit()
    assert [x for x in history.rows(con) if x["draft_id"] == "d1"][0]["result_source"] == "log"
    r = history.set_manual(con, "d1", None, None)
    assert (r["wins"], r["losses"], r["result_source"]) == (6, 3, "log")
    assert "a mano" not in history.format_table(con)


def test_summary_interval_not_zero_at_extremes():
    """Revisione: con 0-2 l'intervallo della win rate reale era "±0%" (approssimazione normale); ora Wilson."""
    con = db.connect()
    history.connect_table(con)
    con.execute("INSERT INTO my_drafts (draft_id, set_code, format, first_seen, deck_wr, wins, losses, finished) "
                "VALUES ('d1', 'TRK', 'pick_two', '2026-12-04', 0.62, 0, 2, 1)")
    con.commit()
    g = history.summary(con)["groups"][0]
    assert g["real_wr"] == 0 and g["real_wr_lo"] == 0 and g["real_wr_hi"] > 0.6
    assert g["real_wr_ci"] > 0.6
    lo, hi = history.wilson(7, 9)
    assert lo < 7 / 9 < hi and 0.4 < lo < 0.5 and 0.9 < hi < 0.97
    assert "95%: 0%-66%" in history.format_table(con)
