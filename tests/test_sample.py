"""Campione fisso di draft di giocatori forti (Fase 18): formato dei file e criteri di selezione."""

import gzip
import json

import pytest

from draftbot.config import format_for
from draftbot.engine.sample import MIN_BUCKET, SAMPLES, STRONG_WINS, load


def _write(tmp_path, drafts, fmt="premier"):
    p = tmp_path / "X_premier.json.gz"
    with gzip.open(p, "wt", encoding="utf-8") as f:
        json.dump({"version": 1, "set": "FRA", "format": fmt, "attribution": "17Lands",
                   "criteria": {"min_bucket": 0.58, "since": "2026-10-13", "skip_days": 14, "strong_wins": 5,
                                "drafts_available": len(drafts)},
                   "cards": ["A", "B", "C", "D"], "drafts": drafts}, f)
    return p


def test_load_rebuilds_pool_from_previous_picks(tmp_path):
    d = {"id": "x1", "day": "2026-10-20", "wins": 6, "losses": 2, "bucket": 0.6,
         "picks": [[0, 0, [0, 1, 2], [1]], [0, 1, [0, 2], [0]], [0, 2, [3], [3]]]}
    s = load("FRA", "premier", path=_write(tmp_path, [d]))
    picks = s.drafts[0].picks
    assert [p.pool for p in picks] == [[], ["B"], ["A", "B"]]
    assert picks[0].pack == ["A", "B", "C"] and picks[2].picked == ["D"]
    assert s.strong_deck("x1") and s.drafts[0].tier == "high"


FILES = sorted(SAMPLES.glob("*.json.gz")) if SAMPLES.is_dir() else []


@pytest.mark.parametrize("path", FILES, ids=[p.name for p in FILES])
def test_committed_samples_follow_the_criteria(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        raw = json.load(f)
    fmt, crit = raw["format"], raw["criteria"]
    total = format_for(fmt, raw["set"]).total_picks
    assert crit["strong_wins"] == STRONG_WINS[fmt] and crit["min_bucket"] == MIN_BUCKET
    assert "17Lands" in raw["attribution"]
    ds = raw["drafts"]
    assert len(ds) == min(1000, crit["drafts_available"]) and len({d["id"] for d in ds}) == len(ds)
    n_cards = len(raw["cards"])
    for d in ds:
        assert d["bucket"] >= MIN_BUCKET and d["day"] >= crit["since"]
        assert len(d["picks"]) == total
        assert all(0 <= j < n_cards for p in d["picks"] for j in p[2] + p[3])
        assert all(set(p[3]) <= set(p[2]) for p in d["picks"])          # la carta presa era nella busta
    share = sum(d["wins"] >= crit["strong_wins"] for d in ds) / len(ds)
    assert 0.15 < share < 0.6                                            # circa un terzo dei draft dei forti
