"""Tabelle del resoconto (docs/review_followup.md) dai CSV in docs/candidati/esiti/: si possono rifare senza
rifare i calcoli. Uso: ``python scripts/followup/summarize.py [p6|p7|p8]``"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from draftbot.engine.imitation import paired_ci

E = Path(__file__).resolve().parents[2] / "docs" / "candidati" / "esiti"
pct = lambda x: f"{x * 100:.2f}%"
ci = lambda t: f"{t[0] * 100:+.2f} [{t[1] * 100:+.2f}, {t[2] * 100:+.2f}]"


def p6_affinity():
    print("| Set e formato | Config. | Draft usati (giorno mediano) | Top-1 tutti | Diff. contro primi | Pick che contano | Diff. contro primi |")
    print("|---|---|---|---|---|---|---|")
    for f in sorted(E.glob("p6_affinity_*.csv")):
        sf = f.stem[len("p6_affinity_"):]
        df = pd.read_csv(f)
        cfgs = [c[2:] for c in df.columns if c.startswith("n_") and not c.startswith("n_main_")]
        ref = cfgs[0]
        arr = lambda c, main: df[[f"n_main_{c}", f"ok_main_{c}"]].to_numpy(float) if main else \
            df[[f"n_{c}", f"ok_{c}"]].to_numpy(float)
        for c in cfgs:
            a, m = arr(c, False), arr(c, True)
            r1, r2 = a[:, 1].sum() / a[:, 0].sum(), m[:, 1].sum() / m[:, 0].sum()
            d1 = ci(paired_ci(a, arr(ref, False))) if c != ref else ""
            d2 = ci(paired_ci(m, arr(ref, True))) if c != ref else ""
            print(f"| {sf} | {c} | | {pct(r1)} | {d1} | {pct(r2)} | {d2} |")


def p6_sample():
    print("| Set e formato | Config. | Top-1 (300 draft) | Diff. contro primi | Mazzi forti | Diff. contro primi |")
    print("|---|---|---|---|---|---|")
    sets = sorted({f.stem.split("_")[2] + ("_pick_two" if "_pick_two_" in f.stem else "_premier")
                   for f in E.glob("p6_sample_*.csv")})
    for sf in sets:
        files = {f.stem[len(f"p6_sample_{sf}_"):]: pd.read_csv(f).set_index("draft_id")
                 for f in E.glob(f"p6_sample_{sf}_*.csv")}
        if "primi" not in files:
            continue
        ref = files["primi"]
        for c in ("primi", "caso", "recenti", "caso_s7"):
            if c not in files:
                continue
            df = files[c].loc[ref.index]
            a = df[["pick", "ok_campione"]].to_numpy(float)
            b = ref[["pick", "ok_campione"]].to_numpy(float)
            st = df["mazzo_forte"].to_numpy() == 1
            r1, r2 = a[:, 1].sum() / a[:, 0].sum(), a[st, 1].sum() / a[st, 0].sum()
            d1 = ci(paired_ci(a, b)) if c != "primi" else ""
            d2 = ci(paired_ci(a[st], b[st])) if c != "primi" else ""
            print(f"| {sf} | {c} | {pct(r1)} | {d1} | {pct(r2)} ({int(st.sum())} draft) | {d2} |")


def p7():
    print("| Formato | Taglio | Giorni esclusi | Draft / pick | Top-1 | Diff. contro 0 | Valore perso (punti per pick) | Diff. contro 0 |")
    print("|---|---|---|---|---|---|---|---|")
    for f in sorted(E.glob("p7_backtest_FRA_*_s0.csv")):
        base = pd.read_csv(f).set_index("draft_id")
        for sk in ("s0", "s7"):
            g = Path(str(f).replace("_s0.csv", f"_{sk}.csv"))
            if not g.is_file():
                continue
            df = pd.read_csv(g).set_index("draft_id").loc[base.index]
            a = df[["pick", "top1"]].to_numpy(float)
            b = base[["pick", "top1"]].to_numpy(float)
            la, lb = df["valore_perso_punti"].to_numpy(float), base["valore_perso_punti"].to_numpy(float)
            rng = np.random.default_rng(0)
            idx = rng.integers(0, len(a), size=(1000, len(a)))
            fl = lambda ii: la[ii].sum(-1) / a[ii, 0].sum(-1) - lb[ii].sum(-1) / b[ii, 0].sum(-1)
            lo, hi = np.percentile(fl(idx), [2.5, 97.5])
            parts = f.stem.split("_")
            fmt = "_".join(parts[3:-2])
            print(f"| {fmt} | {parts[-2]} | {sk[1:]} | {len(df)} / {int(a[:, 0].sum())} | {pct(a[:, 1].sum() / a[:, 0].sum())} | "
                  f"{ci(paired_ci(a, b)) if sk != 's0' else ''} | {la.sum() / a[:, 0].sum():.4f} | "
                  f"{'' if sk == 's0' else f'{float(fl(np.arange(len(a)))):+.4f} [{lo:+.4f}, {hi:+.4f}]'} |")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("p6", "all"):
        p6_affinity()
        print()
        p6_sample()
        print()
    if what in ("p7", "all"):
        p7()
