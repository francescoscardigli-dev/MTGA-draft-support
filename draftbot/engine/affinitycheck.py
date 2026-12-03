"""Fase 22: verifica del modello di pick leggero (``affinity.py``) senza dati futuri.

Stessa verifica dello strato di imitazione (``imitationcheck.py``): tutto stimato fino al giorno di taglio,
accordo con i pick dei giocatori forti nei draft successivi (300 draft), intervalli al 95% appaiati con
bootstrap sui draft. Si confrontano:

- il motore (valore) e lo strato di imitazione in uso;
- il modello leggero da solo;
- lo strato di imitazione con il punteggio del modello leggero come variabile in piu'.

Il modello leggero si stima sui draft data fino al taglio **senza** i draft usati per stimare i coefficienti
dello strato, cosi' la variabile nuova non e' misurata sugli stessi pick su cui si stimano i coefficienti.

Uso: ``python -m draftbot.engine.affinitycheck FRA premier 2026-10-13 HOB MSH [--dims 8 16] [--tiers all high]``
"""

from __future__ import annotations

import argparse
import time
from datetime import date, timedelta

import numpy as np

from .affinity import AffinityModel, fit, read_picks
from .backtest import read_drafts
from .imitation import PickFeatures, agreement, fit as fit_logit, paired_ci


def picks_with_pool(con, set_code: str, fmt: str, cutoff: str, prior_sets: list[str], n_train: int = 400,
                    n_test: int = 300, log=print):
    """Variabili dello strato per i pick di stima e di verifica (come ``imitationcheck.run``), con il pool."""
    from .imitationcheck import arch_pop_for, cached, collect, setup
    tag = f"{set_code}_{fmt}_{cutoff}_v22"

    def make():
        proj, base, flow, wm, pop = setup(con, set_code, fmt, cutoff, prior_sets, log=log)
        ap = arch_pop_for(con, set_code, cutoff)
        since = (date.fromisoformat(cutoff) + timedelta(days=1)).isoformat()
        tr = read_drafts(set_code, fmt, until=cutoff, tiers=("high",), max_drafts=n_train, seed=5)
        te = read_drafts(set_code, fmt, since=since, tiers=("high",), max_drafts=n_test, seed=2)
        log(f"strato: stima su {len(tr)} draft fino al {cutoff}, verifica su {len(te)} dal {since}")
        return ([d.draft_id for d in tr], collect(proj, tr, base, flow, wm, pop, ap),
                collect(proj, te, base, flow, wm, pop, ap))

    return cached(tag, make)


def option_affinity(model: AffinityModel, p: PickFeatures) -> np.ndarray:
    """Punteggio del modello leggero per ogni opzione (somma sulle carte: in Pick Two la coppia)."""
    names = sorted({n for k in p.keys for n in k})
    sc = model.score_names(names, p.pool or [], p.progress)
    lo = min(sc.values()) if sc else 0.0
    return np.array([sum(sc.get(n, lo) for n in k) for k in p.keys])


def with_column(picks: list[PickFeatures], col: list[np.ndarray]) -> list[PickFeatures]:
    return [PickFeatures(np.column_stack([p.X, c]), p.chosen, p.draft, p.phase, p.keys, p.probs, p.pool, p.progress)
            for p, c in zip(picks, col)]


def compare(train: list[PickFeatures], test: list[PickFeatures], model: AffinityModel, label: str, log=print
            ) -> dict:
    from .imitation import FEATURES
    vi = FEATURES.index("value")
    eng = agreement(test, lambda p: p.X[:, vi])
    base = fit_logit(train)
    lay = agreement(test, lambda p: base.scores(p.X))
    a_tr = [option_affinity(model, p) for p in train]
    a_te = [option_affinity(model, p) for p in test]
    alone = agreement([PickFeatures(a[:, None], p.chosen, p.draft, p.phase) for p, a in zip(test, a_te)],
                      lambda p: p.X[:, 0])
    tr2, te2 = with_column(train, a_tr), with_column(test, a_te)
    full = fit_logit(tr2)
    comb = agreement(te2, lambda p: full.scores(p.X))
    ll_lay = float(np.mean([np.log(base.probs(p.X)[p.chosen]) for p in test]))
    ll_comb = float(np.mean([np.log(full.probs(p.X)[p.chosen]) for p in te2]))
    out = {"label": label, "engine": eng[:2], "layer": lay[:2], "alone": alone[:2], "combined": comb[:2],
           "alone_vs_layer": paired_ci(alone[2], lay[2]), "combined_vs_layer": paired_ci(comb[2], lay[2]),
           "ll_layer": ll_lay, "ll_combined": ll_comb, "coef_aff": float(full.coef[-1])}
    d1, l1, h1 = out["alone_vs_layer"]
    d2, l2, h2 = out["combined_vs_layer"]
    log(f"[{label}] motore {eng[0]:.1%} | strato {lay[0]:.1%} (top-3 {lay[1]:.1%}) | modello leggero da solo "
        f"{alone[0]:.1%} ({d1 * 100:+.1f} [{l1 * 100:+.1f}, {h1 * 100:+.1f}]) | strato + modello {comb[0]:.1%} "
        f"(top-3 {comb[1]:.1%}; {d2 * 100:+.1f} [{l2 * 100:+.1f}, {h2 * 100:+.1f}]) | log-ver. {ll_lay:.3f} -> "
        f"{ll_comb:.3f} | coeff. {out['coef_aff']:+.3f}")
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("set_code")
    ap.add_argument("fmt")
    ap.add_argument("cutoff")
    ap.add_argument("prior_sets", nargs="+")
    ap.add_argument("--dims", type=int, nargs="+", default=[12])
    ap.add_argument("--tiers", nargs="+", default=["all"], help="all, high o mid+high")
    ap.add_argument("--max-drafts", type=int, nargs="+", default=[0], help="0 = tutti")
    ap.add_argument("--epochs", type=int, default=6)
    ap.add_argument("--l2", type=float, default=1e-4)
    a = ap.parse_args(argv)
    from .. import db
    con = db.connect()
    t0 = time.time()
    tr_ids, train, test = picks_with_pool(con, a.set_code, a.fmt, a.cutoff, a.prior_sets)
    print(f"variabili dello strato: {len(train)} pick di stima, {len(test)} di verifica ({time.time() - t0:.0f} s)")
    for tiers in a.tiers:
        tt = None if tiers == "all" else tuple(tiers.split("+"))
        for md in a.max_drafts:
            data = read_picks(a.set_code, a.fmt, until=a.cutoff, tiers=tt, max_drafts=md or None, seed=11,
                              exclude=set(tr_ids))
            for dim in a.dims:
                t1 = time.time()
                m = fit(data, dim=dim, epochs=a.epochs, l2=a.l2, log=lambda s: print("  " + s))
                compare(train, test, m, f"giocatori {tiers}, {md or 'tutti i'} draft, dim {dim}, "
                                        f"{time.time() - t1:.0f} s")


if __name__ == "__main__":
    main()
