"""Differenza appaiata sui draft tra due esiti per draft (CSV), con ``imitation.paired_ci`` (bootstrap sui draft).

Uso: ``python scripts/followup/paired_csv.py A.csv B.csv --key draft --n n --ok ok [--n2 ... --ok2 ...]``
     Le righe si accoppiano sulla colonna ``--key``; ``--n``/``--ok`` = pick e accordi (A), ``--n2``/``--ok2`` = (B)
     se hanno nomi diversi. Con ``--loss COL``: differenza della media per pick di una colonna (es. valore perso).
"""
import argparse

import numpy as np
import pandas as pd

from draftbot.engine.imitation import paired_ci

ap = argparse.ArgumentParser()
ap.add_argument("a")
ap.add_argument("b")
ap.add_argument("--key", default="draft")
ap.add_argument("--n", default="n")
ap.add_argument("--ok", default="ok")
ap.add_argument("--n2")
ap.add_argument("--ok2")
ap.add_argument("--loss")
a = ap.parse_args()
A = pd.read_csv(a.a).set_index(a.key)
B = pd.read_csv(a.b).set_index(a.key)
ids = [i for i in A.index if i in B.index]
A, B = A.loc[ids], B.loc[ids]
n2, ok2 = a.n2 or a.n, a.ok2 or a.ok
x = A[[a.n, a.ok]].to_numpy(float)
y = B[[n2, ok2]].to_numpy(float)
d, lo, hi = paired_ci(x, y)
print(f"{len(ids)} draft in comune, {int(x[:, 0].sum())} / {int(y[:, 0].sum())} pick; top-1 A {x[:, 1].sum() / x[:, 0].sum():.2%}, "
      f"B {y[:, 1].sum() / y[:, 0].sum():.2%}; A - B {d * 100:+.2f} [{lo * 100:+.2f}, {hi * 100:+.2f}] punti")
if a.loss:
    la, lb = A[a.loss].to_numpy(float), B[a.loss].to_numpy(float)
    na, nb = x[:, 0], y[:, 0]
    rng = np.random.default_rng(0)
    idx = rng.integers(0, len(ids), size=(1000, len(ids)))
    f = lambda ii: la[ii].sum(-1) / na[ii].sum(-1) - lb[ii].sum(-1) / nb[ii].sum(-1)
    lo2, hi2 = np.percentile(f(idx), [2.5, 97.5])
    print(f"{a.loss} per pick: A {la.sum() / na.sum():.3f}, B {lb.sum() / nb.sum():.3f}; A - B "
          f"{float(f(np.arange(len(ids)))):+.3f} [{lo2:+.3f}, {hi2:+.3f}]")
