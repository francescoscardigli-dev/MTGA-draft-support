"""Fase 22: modello di pick leggero (preferenze per carta e affinita' con il pool), su dati sintetici."""

import numpy as np

from draftbot.engine import affinity as af


def _synthetic(n=3000, n_cards=30, two=False, seed=0):
    """Due 'colori' (carte pari e dispari): chi ha preso carte di un colore prende quel colore."""
    rng = np.random.default_rng(seed)
    K = 8
    pack = np.stack([rng.choice(n_cards, K, replace=False) for _ in range(n)]).astype(np.int16)
    pool = np.full((n, af.MAX_POOL), -1, dtype=np.int16)
    color = rng.integers(0, 2, n)
    npool = rng.integers(0, 12, n)
    for i in range(n):
        same = np.arange(color[i], n_cards, 2)
        pool[i, :npool[i]] = rng.choice(same, npool[i])
    chosen = []
    for i in range(n):
        good = [c for c in pack[i] if c % 2 == color[i] or npool[i] == 0]
        good = sorted(good, key=lambda c: -c)            # carte con indice alto: piu' forti
        pick = list(good[:2]) if len(good) >= 2 else list(pack[i][:2])
        chosen.append(pick[:2] if two else pick[:1])
    return af.PickData([f"c{i}" for i in range(n_cards)], pack, pool, np.array(chosen, dtype=np.int16),
                       rng.random(n).astype(np.float32), np.arange(n), np.array(["2026-01-01"] * n),
                       np.array(["high"] * n))


def test_learns_color_affinity_premier():
    tr, te = _synthetic(seed=1), _synthetic(n=500, seed=2)
    m = af.fit(tr, dim=4, epochs=8, batch=64, lr=0.05, l2=1e-5, log=lambda s: None)
    t1, _ = af.evaluate(m, te)
    assert t1 > 0.8
    # stessa carta, pool di colore diverso: l'affinita' cambia l'ordine
    s_even = m.score_names(["c28", "c29"], ["c0", "c2", "c4"], 0.5)
    s_odd = m.score_names(["c28", "c29"], ["c1", "c3", "c5"], 0.5)
    assert s_even["c28"] > s_even["c29"] and s_odd["c29"] > s_odd["c28"]


def test_pick_two_pairs():
    tr, te = _synthetic(two=True, seed=3), _synthetic(n=400, two=True, seed=4)
    m = af.fit(tr, dim=4, epochs=8, batch=64, lr=0.05, l2=1e-5, log=lambda s: None)
    t1, ll = af.evaluate(m, te)
    assert t1 > 0.6 and ll > -2.0


def test_gradient_matches_finite_differences():
    for two in (False, True):
        d = _synthetic(n=60, n_cards=12, two=two, seed=5)
        rng = np.random.default_rng(0)
        params = [rng.normal(0, 0.3, 12), rng.normal(0, 0.3, 12), rng.normal(0, 0.3, (12, 3)),
                  rng.normal(0, 0.3, (12, 3))]
        ii = np.arange(len(d))
        _, grads = af.loss_grad(params, d, ii, l2=0.01)
        for k, P in enumerate(params):
            for idx in [(1,), (7,)] if P.ndim == 1 else [(2, 1), (9, 0)]:
                old_v = P[idx]
                P[idx] = old_v + 1e-5
                up = af.loss_grad(params, d, ii, l2=0.01)[0] / len(ii) + 0.005 * sum((q ** 2).sum() for q in params)
                P[idx] = old_v - 1e-5
                dn = af.loss_grad(params, d, ii, l2=0.01)[0] / len(ii) + 0.005 * sum((q ** 2).sum() for q in params)
                P[idx] = old_v
                assert abs((up - dn) / 2e-5 - grads[k][idx]) < 1e-5, (two, k, idx)


def test_rerank_puts_basic_lands_last():
    from draftbot.engine.book import Card
    from draftbot.engine.imitation import FEATURES, ImitationModel, rerank
    from draftbot.engine.pick import Option

    def card(name, basic=False, q=-0.03):
        c = Card.__new__(Card)
        c.__dict__.update(name=name, q=0.0 if basic else q, colors="" if basic else "R", rarity="common",
                          is_land=basic, is_basic=basic)
        return c
    opts = [Option((card("Mountain", basic=True),), 0.0, {}), Option((card("Weak Red Card"),), 0.0, {})]
    m = ImitationModel(np.array([0.0, 1.0] + [0.0] * (len(FEATURES) - 2)))   # solo la qualita': la base vincerebbe
    ranked = rerank(m, opts, {"WU": 1.0}, {}, 0.9)
    assert ranked[0][0].names == ("Weak Red Card",) and ranked[1][1] == 0.0
    only = rerank(m, opts[:1], {"WU": 1.0}, {}, 0.9)                         # solo basi: resta
    assert only[0][1] == 1.0


def test_save_load_and_option_scores(tmp_path):
    tr = _synthetic(seed=6)
    m = af.fit(tr, dim=4, epochs=2, batch=64, log=lambda s: None)
    p = af.save(m, tmp_path / "X_premier.npz", {"source": "firma", "drafts": 3000})
    m2 = af.load(p)
    assert m2.cards == m.cards and np.allclose(m2.U, m.U) and any("firma" in n for n in m2.notes)
    sc = af.option_affinity(m2, [("c1",), ("c2",), ("c1", "c2"), ("sconosciuta",)], ["c0", "c2"], 0.3)
    one = m2.score_names(["c1", "c2"], ["c0", "c2"], 0.3)
    assert np.isclose(sc[2], one["c1"] + one["c2"]) and sc[3] == min(one.values())
    ex = af.explain(m2, "c28", ["c0", "c2", "c4"], 0.5)
    assert set(ex) == {"own", "phase", "affinity", "up", "down"}
    assert af.explain(m2, "sconosciuta", [], 0.5) is None
    assert af.load(tmp_path / "manca.npz") is None


def test_imitation_model_with_affinity_and_temperature():
    from draftbot.engine.imitation import BASE_FEATURES, FEATURES, ImitationModel
    old = ImitationModel.from_dict({"features": list(BASE_FEATURES), "coef": [1.0] + [0.0] * 11})
    assert not old.uses_affinity and len(old.coef) == len(FEATURES)
    X12 = np.array([[1.0] + [0.0] * 11, [0.0] * 12])
    assert np.allclose(old.scores(X12), [1.0, 0.0])                     # senza la colonna del modello
    new = ImitationModel.from_dict({"features": list(FEATURES), "coef": [1.0] + [0.0] * 11 + [2.0],
                                    "temperature": 2.0})
    assert new.uses_affinity and new.temperature == 2.0
    X13 = np.column_stack([X12, [0.0, 1.0]])
    assert np.allclose(new.scores(X13), [1.0, 2.0])
    p = new.probs(X13)
    assert np.isclose(p[1] / p[0], np.exp(0.5))                          # (2 - 1) / temperatura 2
    assert ImitationModel.from_dict(new.to_dict()).temperature == 2.0


def test_rerank_uses_affinity_model_when_layer_has_it():
    from draftbot.engine.imitation import FEATURES, ImitationModel, rerank
    from draftbot.engine.pick import Option

    class C:
        def __init__(self, name):
            self.name, self.q, self.colors, self.rarity = name, 0.0, "R", "common"
            self.is_land = self.is_basic = False

    tr = _synthetic(seed=1)
    aff = af.fit(tr, dim=4, epochs=8, batch=64, lr=0.05, l2=1e-5, log=lambda s: None)
    opts = [Option((C("c28"),), 0.0, {}), Option((C("c29"),), 0.0, {})]
    coef = np.zeros(len(FEATURES))
    coef[FEATURES.index("affinity")] = 1.0
    layer = ImitationModel(coef)
    even = rerank(layer, opts, {"WU": 1.0}, {}, 0.5, affinity=aff, pool=["c0", "c2", "c4"])
    odd = rerank(layer, opts, {"WU": 1.0}, {}, 0.5, affinity=aff, pool=["c1", "c3", "c5"])
    assert even[0][0].names == ("c28",) and odd[0][0].names == ("c29",)
    same = rerank(layer, opts, {"WU": 1.0}, {}, 0.5)                    # senza modello: punteggi uguali
    assert np.isclose(same[0][1], 0.5)


def test_recommend_marks_engine_best_and_always_shows_it(monkeypatch):
    """Colori della UI: la prima del motore e' marcata e si mostra anche se lo strato la mette oltre le prime k."""
    from types import SimpleNamespace
    from draftbot.engine import imitation, pick
    opts = [pick.Option((SimpleNamespace(name=f"c{i}"),), value=v, gains={}) for i, v in enumerate([.05, .04, .03, .02])]
    monkeypatch.setattr(pick, "_recommend", lambda *a, **k: (opts, {"WU": 0.2}))
    monkeypatch.setattr(imitation, "rerank", lambda m, o, *a, **k: [(x, p) for x, p in zip(o[::-1], [.4, .3, .2, .1])])
    proj = SimpleNamespace(shift={}, fmt=SimpleNamespace(picks_per_turn=1, total_picks=42))
    out, _ = pick.recommend(proj, [], [], k=2, imitation=(None, {}))
    assert [o.names for o in out] == [("c3",), ("c2",), ("c0",)]
    assert [o.engine_best for o in out] == [False, False, True]
