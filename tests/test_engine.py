"""Test offline del motore (Fase 4) con un catalogo di carte finto."""

import numpy as np
import pytest

from draftbot.config import load_format
from draftbot.engine.backtest import propose_deck
from draftbot.engine.book import PAIRS, Card, CardBook
from draftbot.engine.deckmodel import DECK_SLOTS, DeckModel
from draftbot.engine.pick import recommend
from draftbot.engine.projection import ArchetypeModel, Projector, fit_lambda


def card(name, q, colors, mv=2, creature=True):
    return Card(name, q, 0.01, colors, mv, False, False, creature, "common")


def make_book(cards):
    return CardBook("XXX", "premier", {c.name: c for c in cards}, 0.56,
                    arch_delta={p: 0.0 for p in PAIRS}, arch_share={p: 0.1 for p in PAIRS})


def make_model():
    profile = list(np.linspace(0.06, -0.01, DECK_SLOTS))
    return DeckModel("premier", 0.0, {"mean_q": 1.3, "top3": 1.4, "arch": 0.5, "n_le2": 0, "n_ge5": 0,
                                       "lands": 0, "splash": -0.03, "extra_colors": -0.03},
                     0.95, profile, 0.55, ["XXX"], 0, None, "2026-11-27")


def projector(cards, fmt="premier", lambdas=None):
    return Projector(make_book(cards), make_model(), load_format(fmt),
                     ArchetypeModel(lambdas or [100.0] * 10))


def test_empty_pool_prefers_stronger_card():
    a, b = card("Bomb", 0.08, "R"), card("Filler", 0.0, "R")
    opts, probs = recommend(projector([a, b]), [], [b, a], k=2)
    assert opts[0].names == ("Bomb",)
    assert opts[0].value > opts[1].value
    assert sum(probs.values()) == pytest.approx(1.0)


def test_flexible_mono_color_beats_equal_gold_card_early():
    mono, gold = card("Mono", 0.03, "W"), card("Gold", 0.03, "WU")
    opts, _ = recommend(projector([mono, gold]), [], [gold, mono], k=2)
    assert opts[0].names == ("Mono",)       # giocabile in 4 archetipi su 10


def test_committed_pool_prefers_on_color_card_late():
    pool = [card(f"WU{i}", 0.02, "W" if i % 2 else "U") for i in range(14)]
    on, off = card("OnColor", 0.02, "U"), card("OffColor", 0.035, "R")
    p = projector(pool + [on, off], lambdas=[800.0] * 10)   # giocatore molto impegnato sui colori
    opts, probs = recommend(p, pool, [off, on], k=2)
    assert max(probs, key=probs.get) == "WU"
    assert opts[0].names == ("OnColor",)


def test_card_below_replacement_is_worth_little():
    pool = [card(f"G{i}", 0.05, "G") for i in range(23)]       # 23 carte forti: il mazzo e' pieno
    weak = card("Weak", -0.02, "G")
    opts, _ = recommend(projector(pool + [weak]), pool, [weak], k=1)
    assert abs(opts[0].value) < 1e-9


def test_pick_two_evaluates_pairs():
    cs = [card("A", 0.05, "W"), card("B", 0.04, "W"), card("C", 0.045, "B"), card("D", -0.01, "G")]
    p = projector(cs, fmt="pick_two")
    opts, _ = recommend(p, [], cs, k=6)
    assert all(len(o.cards) == 2 for o in opts)
    assert len(opts) == 6                     # C(4,2) coppie
    assert set(opts[0].names) == {"A", "C"} or set(opts[0].names) == {"A", "B"}
    assert opts[-1].names.count("D") == 1


def test_future_values_shrink_as_draft_progresses():
    p = projector([card("A", 0.0, "W")])
    assert len(p.future_values(0)) == DECK_SLOTS
    assert len(p.future_values(30)) < len(p.future_values(10))
    assert len(p.future_values(42)) == 0


def test_fit_lambda_recovers_true_value():
    rng = np.random.default_rng(0)
    cards = [card(f"{c}{i}", rng.normal(0, 0.03), c) for c in "WUBRG" for i in range(40)]
    p = projector(cards, lambdas=[0.0] * 10)
    true_lam = 150.0
    samples = []
    for _ in range(600):
        pool = list(rng.choice(cards, 20, replace=False))
        v = p.arch_values(pool)
        z = np.array([true_lam * v[a] for a in PAIRS])
        pr = np.exp(z - z.max())
        pr /= pr.sum()
        samples.append((pool, PAIRS[rng.choice(len(PAIRS), p=pr)]))
    m = fit_lambda(p, samples, grid=np.linspace(0, 400, 81))
    fitted = m.lambdas[4]                     # pool di 20 carte su 42 -> quinto decimo
    assert 90 <= fitted <= 220


def test_propose_deck_picks_best_pair():
    cs = [card(f"W{i}", 0.03, "W") for i in range(15)] + [card(f"U{i}", 0.02, "U") for i in range(15)] + \
         [card(f"R{i}", -0.02, "R") for i in range(15)]
    book = make_book(cs)
    pair, counts = propose_deck(book, make_model(), cs)
    assert pair == "WU"
    assert sum(counts.values()) == DECK_SLOTS        # niente terre base nel catalogo finto


def test_bad_card_never_has_negative_value():
    # a fine draft il mazzo proiettato non e' pieno: una carta pessima non deve togliere valore
    pool = [card(f"W{i}", 0.01, "W") for i in range(10)]
    awful = card("Awful", -0.10, "W")
    p = projector(pool + [awful])
    opts, _ = recommend(p, pool + [card(f"X{i}", 0.0, "G") for i in range(30)], [awful], k=1)
    assert opts[0].deck_gain >= -1e-12


def test_deck_model_roundtrip_with_lambdas(tmp_path):
    from draftbot.engine.deckmodel import load_deck_model
    m = make_model()
    m.lambdas, m.tiebreak = [float(x) for x in np.linspace(100, 200, 10)], 0.0
    m.save(tmp_path / "d.yaml")
    assert load_deck_model("premier", tmp_path / "d.yaml").lambdas == m.lambdas


def test_mixture_caps_archetype_confidence():
    pool = [card(f"W{i}", 0.05, "W" if i % 2 else "U") for i in range(20)]
    p = projector(pool, lambdas=[2000.0] * 10)
    p.arch.mix = [0.2] * 10
    probs = p.probs(pool)
    assert max(probs.values()) <= 0.8 + 0.2 * 0.1 + 1e-9
    assert min(probs.values()) >= 0.2 * 0.1 - 1e-9


def test_imitation_fit_recovers_preferences_and_reranks():
    import numpy as np
    from draftbot.engine.imitation import FEATURES, ImitationModel, PickFeatures, agreement, fit
    rng = np.random.default_rng(0)
    true = np.zeros(len(FEATURES))
    true[FEATURES.index("value")], true[FEATURES.index("pop")] = 2.0, 3.0
    picks = []
    for i in range(600):
        X = rng.normal(size=(10, len(FEATURES)))
        p = np.exp(X @ true); p /= p.sum()
        picks.append(PickFeatures(X, int(rng.choice(10, p=p)), i // 20, "x"))
    m = fit(picks)
    assert abs(m.coef[FEATURES.index("pop")] - 3.0) < 0.5 and abs(m.coef[FEATURES.index("value")] - 2.0) < 0.5
    top1 = agreement(picks, lambda p: m.scores(p.X))[0]
    assert top1 > agreement(picks, lambda p: p.X[:, FEATURES.index("value")])[0]
    assert ImitationModel.from_dict(m.to_dict()).coef.tolist() == m.coef.tolist()


def test_rebuild_pools_fixes_half_pools_of_17lands():
    """Revisione: in OM1 e MSH Pick Two le colonne pool_ di 17Lands hanno solo la prima carta di ogni turno; il
    pool si ricostruisce dai pick. Dove il pool di 17Lands e' completo non cambia niente."""
    from draftbot.engine.backtest import DraftRec, PickRow, rebuild_pools
    picks = [("A", "B"), ("C", "D"), ("E", "F")]
    half = DraftRec("d", "2025-10-01", "high", [PickRow(0, k, ["x"], [c for pk in picks[:k] for c in pk[:1]],
                                                         list(picks[k])) for k in range(3)])
    assert rebuild_pools(half) == 2
    assert [sorted(p.pool) for p in half.picks] == [[], ["A", "B"], ["A", "B", "C", "D"]]
    assert sorted(half.final_pool()) == ["A", "B", "C", "D", "E", "F"]
    full = DraftRec("d", "2025-10-01", "high", [PickRow(0, k, ["x"], [c for pk in picks[:k] for c in pk],
                                                         list(picks[k])) for k in range(3)])
    assert rebuild_pools(full) == 0
    # un pool di 17Lands con carte che non vengono dai pick non si tocca
    odd = DraftRec("d", "2025-10-01", "high", [PickRow(0, 0, ["x"], ["Z"], ["A"])])
    assert rebuild_pools(odd) == 0 and odd.picks[0].pool == ["Z"]


def test_verification_cache_keys_are_complete():
    """Revisione, B3: la cache delle verifiche cambia con set dei prior, numeri di draft e draft esclusi; il
    modello dei pick dal vivo conserva il suo nome."""
    from draftbot.engine import affinity as aff
    from draftbot.engine.imitationcheck import cache_tag
    from draftbot.engine.imitationfit import verify_tag
    a = cache_tag("FRA", "premier", "2026-10-13", ["HOB", "MSH"], 400, 300, "v14")
    assert a == cache_tag("FRA", "premier", "2026-10-13", ["MSH", "HOB"], 400, 300, "v14")
    assert a != cache_tag("FRA", "premier", "2026-10-13", ["HOB"], 400, 300, "v14")
    assert a != cache_tag("FRA", "premier", "2026-10-13", ["HOB", "MSH"], 200, 300, "v14")
    assert a != cache_tag("FRA", "premier", "2026-10-13", ["HOB", "MSH"], 400, 100, "v14")
    assert a != cache_tag("FRA", "premier", "2026-10-13", ["HOB", "MSH"], 400, 300, "v22")
    assert verify_tag("2026-10-13", ["a", "b"]) == verify_tag("2026-10-13", ["b", "a"])
    assert verify_tag("2026-10-13", ["a", "b"]) != verify_tag("2026-10-13", ["a", "c"])
    assert aff.model_path("FRA", "premier").name == "FRA_premier.npz"
    # opzioni dei punti 7-8: 0 = come senza opzioni; diverse da 0 = altra cache
    assert a == cache_tag("FRA", "premier", "2026-10-13", ["HOB", "MSH"], 400, 300, "v14", quality_skip_days=0)
    assert a != cache_tag("FRA", "premier", "2026-10-13", ["HOB", "MSH"], 400, 300, "v14", quality_skip_days=7)
    assert a != cache_tag("FRA", "premier", "2026-10-13", ["HOB", "MSH"], 400, 300, "v14", layer_skip_days=7)
    assert verify_tag("2026-10-13", ["a"]) != verify_tag("2026-10-13", ["a"], "caso")
    assert verify_tag("2026-10-13", ["a"]) != verify_tag("2026-10-13", ["a"], "primi", 7)


def test_sample_check_paired_difference(tmp_path):
    """Revisione, B14: differenza appaiata tra due esiti di sample-check sugli stessi draft."""
    from draftbot.engine.sample import paired, write_csv
    a = {"per_draft": [("d1", 10, 6), ("d2", 10, 5), ("d3", 10, 7)], "strong_ids": {"d1"}}
    b = {"per_draft": [("d1", 10, 5), ("d2", 10, 5), ("d3", 10, 6)], "strong_ids": {"d1"}}
    d, lo, hi = paired(a, b)
    assert abs(d - 2 / 30) < 1e-12 and lo <= d <= hi and lo >= 0     # mai peggio su nessun draft
    d1, lo1, hi1 = paired(a, b, strong_only=True)
    assert abs(d1 - 0.1) < 1e-12 and lo1 == hi1 == d1
    p = write_csv(tmp_path / "x.csv", {"a": a, "b": b})
    assert p.read_text().splitlines()[1] == "d1,1,10,6,5"


def _fake_draft_csv(path, half: bool, n_drafts: int = 3, pick_two: bool = True, start_day: int = 1):
    """Draft data finti nel formato 17Lands (Pick Two: 2 carte per turno, buste da 14)."""
    import pandas as pd
    names = [f"C{i}" for i in range(30)]
    rows = []
    rng = np.random.default_rng(0)
    for d in range(n_drafts):
        taken: list[str] = []
        for pk in range(3):
            for k in range(7 if pick_two else 14):
                pack = list(rng.choice(names, 14 - k * (2 if pick_two else 1), replace=True))
                got = pack[:2] if pick_two else pack[:1]
                r = {"draft_id": f"d{d}", "draft_time": f"2026-10-{start_day + d % 20:02d} 10:00:00",
                     "pack_number": pk, "pick_number": k, "pick": got[0],
                     "user_game_win_rate_bucket": 0.6}
                if pick_two:
                    r["pick_2"] = got[1]
                for n in names:
                    r[f"pack_card_{n}"] = pack.count(n)
                    pool = [c for i, c in enumerate(taken) if not half or i % 2 == 0]
                    r[f"pool_{n}"] = pool.count(n)
                rows.append(r)
                taken += got
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def test_read_picks_rebuilds_half_pools(tmp_path, monkeypatch):
    """Revisione, A1 nel modello dei pick: read_picks ricostruisce i pool a meta' (OM1, MSH Pick Two) come
    backtest.rebuild_pools, anche se le righe di un draft stanno in pezzi diversi del file, e prima di togliere
    gli ultimi pick; con pool completi non cambia niente."""
    from draftbot.engine import affinity as aff
    full = _fake_draft_csv(tmp_path / "full.csv", half=False)
    half = _fake_draft_csv(tmp_path / "half.csv", half=True)
    monkeypatch.setattr(aff, "canonical_names", lambda s, x: list(x), raising=False)
    import draftbot.engine.deckmodel as dm
    monkeypatch.setattr(dm, "canonical_names", lambda s, x: list(x))
    for skip_late in (False, True):
        out = {}
        for nm, path in (("full", full), ("half", half)):
            monkeypatch.setattr(aff, "draft_data_path", lambda s, f, p=path: p)
            out[nm] = aff.read_picks("XXX", "pick_two", chunksize=10, skip_late=skip_late, log=lambda m: None)
        a, b = out["full"], out["half"]
        assert len(a) == len(b) and len(a) == (3 * 21 if not skip_late else 3 * 15)
        assert np.array_equal(np.sort(a.pool, 1), np.sort(b.pool, 1))
        assert np.array_equal(a.chosen, b.chosen)
    fixed, n = aff.rebuild_pool_array(a.pool, a.chosen, a.draft, a.progress)
    assert n == 0 and np.array_equal(fixed, a.pool)


def test_read_picks_sampling_and_skipped_days(tmp_path, monkeypatch):
    """Revisione, M1: campione 'caso' e 'recenti' (mai dopo il taglio), primi giorni del set esclusi con ripiego se
    restano troppo pochi draft; 'primi' e 0 giorni restano come prima."""
    from draftbot.engine import affinity as aff
    import draftbot.engine.deckmodel as dm
    path = _fake_draft_csv(tmp_path / "d.csv", half=False, n_drafts=20)      # giorni 1..20 ottobre
    monkeypatch.setattr(dm, "canonical_names", lambda s, x: list(x))
    monkeypatch.setattr(aff, "draft_data_path", lambda s, f: path)
    monkeypatch.setattr(aff, "set_start_day", lambda s, con=None: "2026-10-01")
    q = dict(chunksize=50, skip_late=True, log=lambda m: None, seed=17)
    days = lambda d: sorted(set(d.day.tolist()))
    base = aff.read_picks("X", "pick_two", **q)
    assert len(days(base)) == 20
    rec = aff.read_picks("X", "pick_two", until="2026-10-15", max_drafts=5, sampling="recenti", **q)
    assert days(rec) == [f"2026-10-{d}" for d in range(11, 16)]                 # i piu' recenti prima del taglio
    rnd = aff.read_picks("X", "pick_two", until="2026-10-15", max_drafts=5, sampling="caso", **q)
    assert len(days(rnd)) == 5 and max(days(rnd)) <= "2026-10-15" and days(rnd) != days(rec)
    sk = aff.read_picks("X", "pick_two", skip_days=7, min_drafts=5, **q)
    assert min(days(sk)) == "2026-10-08" and sk.window["applied"] and sk.window["start_day"] == "2026-10-01"
    few = aff.read_picks("X", "pick_two", until="2026-10-10", skip_days=7, min_drafts=5, **q)   # ne restano 3
    assert min(days(few)) == "2026-10-01" and not few.window["applied"]
    same = aff.read_picks("X", "pick_two", max_drafts=50, **q)                  # primi, 0 giorni: come prima
    assert np.array_equal(same.pool, base.pool) and np.array_equal(same.draft, base.draft)
    with pytest.raises(ValueError):
        aff.read_picks("X", "pick_two", sampling="boh", **q)
    assert aff.options_tag("primi", 0) == "" and aff.options_tag("caso", 7) == "_caso_s7"


def test_quality_since_skips_first_days_with_fallback(tmp_path):
    """Revisione, punto 7: qualita' senza i primi giorni del set (il piu' presto tra i formati), con ripiego se
    restano dati per meno di MIN_DRAFTS draft; 0 giorni = nessun filtro."""
    from draftbot import db
    from draftbot.engine.book import quality_since
    con = db.connect(tmp_path / "t.sqlite")
    rows = []
    for d in range(1, 21):
        day = f"2026-10-{d:02d}"
        rows.append((1, "XXX", "premier", day, "high", "A", 0, 42 * 100, 0, 0, 0))   # 100 draft al giorno
    rows.append((1, "XXX", "pick_two", "2026-09-30", "high", "A", 0, 42, 0, 0, 0))    # il pick two comincia prima
    con.executemany("INSERT INTO stat_picks VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    assert quality_since(con, "XXX", "premier", 0) == (None, {"skip_days": 0, "applied": False})
    since, info = quality_since(con, "XXX", "premier", 7, min_drafts=1000)
    assert since == "2026-10-07" and info["start_day"] == "2026-09-30" and info["applied"]
    assert info["drafts_after"] == 1400
    msgs = []
    since, info = quality_since(con, "XXX", "premier", 7, as_of="2026-10-12", min_drafts=1000, log=msgs.append)
    assert since is None and not info["applied"] and info["drafts_after"] == 600 and msgs


def test_wheel_bonus_copies_option(monkeypatch):
    """Revisione, B5: con l'opzione, prendere una copia lascia l'altra copia tra le carte che possono tornare."""
    from types import SimpleNamespace as NS
    from draftbot.config import load_format
    from draftbot.engine import pick
    fmt = load_format("premier")
    dup, other = NS(name="Dup"), NS(name="Other")
    pack = [dup, dup, other] + [NS(name=f"X{i}") for i in range(7)]      # 10 carte: torna dopo un giro
    proj = NS(fmt=fmt)
    single = {0: 0.05, 1: 0.05, 2: 0.01, **{i: 0.0 for i in range(3, 10)}}
    wheel = lambda rem: np.full(len(rem), 0.5)
    off = pick.wheel_bonus(proj, pack, (dup,), single, wheel)
    monkeypatch.setattr(pick, "WHEEL_COPIES_FIX", True)
    on = pick.wheel_bonus(proj, pack, (dup,), single, wheel)
    assert abs(off - 0.01 * 0.5) < 1e-12              # senza opzione l'altra copia sparisce dal ritorno
    assert abs(on - (0.05 * 0.5 + 0.01 * 0.25)) < 1e-12


def test_layer_since_skips_first_days_with_fallback(monkeypatch):
    """Revisione, punto 8: i draft di stima dello strato partono da inizio + N giorni; se non ne restano abbastanza
    si usano anche i primi giorni; con 0 nessun filtro."""
    from draftbot.engine import affinity, affinitycheck
    monkeypatch.setattr(affinity, "set_start_day", lambda code, con=None: "2026-10-01")
    seen = []

    def fake_read(code, fmt, since=None, until=None, tiers=None, max_drafts=None, seed=None):
        seen.append(since)
        return list(range(500 if since == "2026-10-08" else 0))
    monkeypatch.setattr(affinitycheck, "read_drafts", fake_read)
    assert affinitycheck.layer_since("XXX", "premier", "2026-10-13", 0, 400) is None and not seen
    assert affinitycheck.layer_since("XXX", "premier", "2026-10-13", 7, 400) == "2026-10-08"
    msgs = []
    assert affinitycheck.layer_since("XXX", "premier", "2026-10-13", 7, 600, log=msgs.append) is None and msgs


def test_tool_option_files_are_valid():
    """priors/affinity_options.yaml e priors/quality_options.yaml, se ci sono, si devono leggere: un valore sbagliato
    fermerebbe il caricamento del motore dal vivo (affinity.live_options in live.load_engine)."""
    from draftbot.engine import affinity, book
    o = affinity.live_options()
    assert o["sampling"] in affinity.SAMPLINGS and o["skip_days"] >= 0
    assert book.quality_skip_days() >= 0


def test_recent_sampling_on_and_old_model_reestimated(tmp_path, monkeypatch):
    """Decisione dell'utente del 2026-12-04: modello dei pick sui draft piu' recenti (``priors/affinity_options.yaml``).
    Il modello della versione 3 (stesso set, stessi draft data, nome senza suffisso) non basta: il primo Prepara dopo
    l'aggiornamento lo ristima, poi non piu' finche' i draft data non cambiano."""
    from draftbot.engine import affinity as aff
    assert aff.live_options() == {"sampling": "recenti", "skip_days": 0}
    assert aff.model_path("FRA", "premier", aff.live_tag()).name == "FRA_premier_recenti.npz"
    src = tmp_path / "draft_data_public.FRA.PremierDraft.csv.gz"
    src.write_bytes(b"draft data")
    monkeypatch.setattr(aff, "draft_data_path", lambda code, fmt: src)
    m = aff.AffinityModel(["a", "b"], np.zeros(2), np.zeros(2), np.zeros((2, 2)), np.zeros((2, 2)))
    meta = {"source": aff.source_signature("FRA", "premier")}
    aff.save(m, aff.model_path("FRA", "premier"), meta)                    # modello della versione 3
    assert not aff.is_current("FRA", "premier")
    aff.save(m, aff.model_path("FRA", "premier", aff.live_tag()), meta)     # stimato dal primo Prepara
    assert aff.is_current("FRA", "premier")


def test_recent_sampling_survives_missing_dates():
    """Campione "recenti" (revisione, M1): una data mancante nei draft data non deve fermare la stima del modello dei
    pick; conta come la piu' vecchia."""
    import pandas as pd
    from draftbot.engine.affinity import choose_drafts
    days = pd.Series(["2026-10-02", None, "2026-10-01", "2026-10-03"], index=["a", "b", "c", "d"], dtype=object)
    assert choose_drafts(days, "recenti", 2, 0) == {"d", "a"}
    assert choose_drafts(days, "recenti", 3, 0) == {"d", "a", "c"}
