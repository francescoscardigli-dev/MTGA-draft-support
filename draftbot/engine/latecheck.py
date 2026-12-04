"""Fase 22b: ultimi pick di ogni busta, terre base e calibrazione dello strato di imitazione.

Tre domande, sugli stessi pick della verifica della Fase 22 (``affinitycheck``, cache ``*_v22.pkl``):

1. **Ultimi pick di ogni busta** (Premier: ultimi 3; Pick Two: ultimi 2 turni). I giocatori forti mettono in mazzo
   il 9-24% di quelle carte (contro l'80% dei primi pick): sono scelte tra carte scarse e fuori colore. Si misura
   l'accordo per posizione, l'accordo sui soli pick che contano, e se toglierli dalla stima (dello strato e del
   modello leggero) migliora i pick che contano.
2. **Terre base**: lo strato in uso a volte mette prima una terra base (qualita' 0 per convenzione, fit pieno).
   Regola provata: un'opzione con una terra base va in fondo se c'e' almeno un'opzione senza.
3. **Calibrazione**: quando lo strato dice "scelta dei forti 80%", i forti la scelgono 8 volte su 10?

Uso: ``python -m draftbot.engine.latecheck FRA premier 2026-10-13 HOB MSH``
"""

from __future__ import annotations

import argparse

import numpy as np

from ..config import format_for
from .affinity import fit as fit_aff, read_picks
from .affinitycheck import option_affinity, picks_with_pool, with_column
from .imitation import FEATURES, PickFeatures, agreement, fit as fit_logit, paired_ci


def late_turns(fmt_cfg) -> int:
    """Turni finali di ogni busta considerati 'di risulta': Premier 3, Pick Two 2."""
    return 3 if fmt_cfg.picks_per_turn == 1 else 2


def turn_in_pack(p: PickFeatures, fmt_cfg) -> int:
    i = int(round(p.progress * (fmt_cfg.total_picks - 1)))
    return i % fmt_cfg.picks_per_pack


def is_late(p: PickFeatures, fmt_cfg) -> bool:
    return turn_in_pack(p, fmt_cfg) >= fmt_cfg.picks_per_pack - late_turns(fmt_cfg)


def basic_mask(p: PickFeatures, basics: set[str]) -> np.ndarray:
    """True per le opzioni con una terra base, se esiste almeno un'opzione senza."""
    m = np.array([any(n in basics for n in k) for k in p.keys])
    return m if (~m).any() else np.zeros_like(m)


def no_basics(score, basics):
    def f(p):
        s = np.asarray(score(p), dtype=float).copy()
        s[basic_mask(p, basics)] = -1e9
        return s
    return f


def calibration(picks: list[PickFeatures], probs, bins=(0, .2, .4, .6, .8, .9, 1.0001)) -> list[tuple]:
    """Per fasce della probabilita' della prima scelta: numero di pick, probabilita' media, frequenza reale."""
    rows = []
    tops = []
    for p in picks:
        pr = probs(p)
        i = int(np.argmax(pr))
        tops.append((pr[i], i == p.chosen))
    tops = np.array(tops, dtype=float)
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (tops[:, 0] >= lo) & (tops[:, 0] < hi)
        if m.any():
            rows.append((lo, hi, int(m.sum()), float(tops[m, 0].mean()), float(tops[m, 1].mean())))
    return rows


def softmax(s):
    e = np.exp(s - s.max())
    return e / e.sum()


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("set_code")
    ap.add_argument("fmt")
    ap.add_argument("cutoff")
    ap.add_argument("prior_sets", nargs="+")
    a = ap.parse_args(argv)
    from .. import db
    con = db.connect()
    fmt_cfg = format_for(a.fmt, a.set_code)
    basics = {"Plains", "Island", "Swamp", "Mountain", "Forest", "Wastes"}
    tr_ids, train, test = picks_with_pool(con, a.set_code, a.fmt, a.cutoff, a.prior_sets)
    late_te = np.array([is_late(p, fmt_cfg) for p in test])
    test_main = [p for p, l in zip(test, late_te) if not l]
    print(f"{a.set_code} {a.fmt}: {len(test)} pick di verifica, {len(test_main)} senza gli ultimi "
          f"{late_turns(fmt_cfg)} turni di ogni busta")

    # --- modelli: strato (12 variabili) e strato + modello leggero, stimati con e senza gli ultimi pick
    data = read_picks(a.set_code, a.fmt, until=a.cutoff, exclude=set(tr_ids))
    turn = np.rint(data.progress * (fmt_cfg.total_picks - 1)).astype(int) % fmt_cfg.picks_per_pack
    early_rows = turn < fmt_cfg.picks_per_pack - late_turns(fmt_cfg)
    quiet = lambda s: None
    aff_all = fit_aff(data, dim=12, log=quiet)
    aff_main = fit_aff(data.subset(early_rows), dim=12, log=quiet)
    train_main = [p for p in train if not is_late(p, fmt_cfg)]
    vi = FEATURES.index("value")

    def combo(aff, tr):
        col_tr = [option_affinity(aff, p) for p in tr]
        m = fit_logit(with_column(tr, col_tr))
        return lambda p: m.scores(np.column_stack([p.X, option_affinity(aff, p)]))

    lay_all = fit_logit(train)
    lay_main = fit_logit(train_main)
    rules = {
        "motore": lambda p: p.X[:, vi],
        "strato (in uso)": lambda p: lay_all.scores(p.X),
        "strato senza ultimi pick nella stima": lambda p: lay_main.scores(p.X),
        "strato + modello": combo(aff_all, train),
        "strato + modello, senza ultimi pick nella stima": combo(aff_main, train_main),
    }
    rules["strato (in uso), terre base in fondo"] = no_basics(rules["strato (in uso)"], basics)
    rules["strato + modello, terre base in fondo"] = no_basics(rules["strato + modello"], basics)

    print("\n1-2. accordo (top-1) su tutti i pick / sui pick che contano / sugli ultimi pick; top-3 sui pick che contano")
    base_main = agreement(test_main, rules["strato (in uso)"])[2]
    for name, r in rules.items():
        t_all = agreement(test, r)[0]
        t1, t3, pd_ = agreement(test_main, r)
        t_late = agreement([p for p, l in zip(test, late_te) if l], r)[0]
        d, lo, hi = paired_ci(pd_, base_main)
        print(f"  {name}: {t_all:.1%} / {t1:.1%} ({d * 100:+.1f} [{lo * 100:+.1f}, {hi * 100:+.1f}] sullo strato) / "
              f"{t_late:.1%}; top-3 {t3:.1%}")

    print("\n   per posizione nella busta (strato in uso -> strato + modello):")
    line = []
    for t in range(fmt_cfg.picks_per_pack):
        sub = [p for p in test if turn_in_pack(p, fmt_cfg) == t]
        if sub:
            line.append(f"{t + 1}: {agreement(sub, rules['strato (in uso)'])[0]:.0%}->"
                        f"{agreement(sub, rules['strato + modello'])[0]:.0%}")
    print("   " + "  ".join(line))

    n_basic_top = sum(basic_mask(p, basics)[int(np.argmax(rules["strato (in uso)"](p)))] for p in test)
    n_basic_hum = sum(basic_mask(p, basics)[p.chosen] for p in test)
    print(f"\n2. terre base: prima scelta dello strato in uso in {n_basic_top} pick su {len(test)}; scelte dai forti "
          f"(con alternative) in {n_basic_hum}")

    print("\n3. calibrazione sui pick che contano (fascia: pick, probabilita' media detta, frequenza reale)")
    for name in ("strato (in uso)", "strato + modello", "strato + modello, senza ultimi pick nella stima"):
        r = rules[name]
        rows = calibration(test_main, lambda p: softmax(r(p)))
        print(f"  {name}: " + "; ".join(f"{lo:.0%}-{min(hi, 1):.0%}: {n} pick, detta {pm:.0%}, reale {fr:.0%}"
                                       for lo, hi, n, pm, fr in rows))


if __name__ == "__main__":
    main()
