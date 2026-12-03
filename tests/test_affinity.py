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
