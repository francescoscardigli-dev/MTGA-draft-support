"""Alternative con delta positivo con il codice attuale (panchina corretta) e con varianti della ricerca locale,
per attribuire le cause: piu' passate, terre base ricalcolate a ogni prova, ricerca rifatta se cambia il numero
di terre, candidate di splash come nelle alternative."""
import sys, time, inspect, textwrap
from collections import Counter
from draftbot import db
from draftbot.live import load_engine
from draftbot.engine.backtest import read_drafts, _cards
from draftbot.engine import build as B

set_code, fmt, n, variant = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
con = db.connect()
eng = load_engine(con, set_code, fmt)
bld = eng.builder
src = textwrap.dedent(inspect.getsource(B.Builder.build))
def rep(a, b):
    global src
    assert a in src, a
    src = src.replace(a, b)
if "passes" in variant:
    rep("passes: int = 3", "passes: int = 20")
if "basics" in variant:
    rep("s, sy, xx = self.evaluate(trial, lands, basics, main, splash)",
        "s, sy, xx = self.evaluate(trial, lands, self._basics(trial, lands, n_lands, main, splash), main, splash)")
if variant != "now":
    ns = dict(vars(B))
    exec(src, ns)
    B.Builder.build = ns["build"]
drafts = read_drafts(set_code, fmt, tiers=("high",), max_drafts=n, seed=5)
t0 = time.time()
st, deltas = Counter(), []
for d in drafts:
    pool = _cards(eng.projector.book, d.final_pool())
    bs = bld.best_builds(pool, k=3)
    for r, b in enumerate(bs):
        st["build"] += 1
        st["splash" if b.splash else ("tre colori" if len(b.main) > 2 else "coppia")] += 1
        pos = [a for a in b.alternatives if a[2] > 1e-9]
        if pos:
            st["build_con_positivi"] += 1
            st["con_positivi_" + ("splash" if b.splash else ("tre colori" if len(b.main) > 2 else "coppia"))] += 1
            if r == 0:
                st["prima_con_positivi"] += 1
        deltas += [a[2] for a in pos]
import numpy as np
print(variant, set_code, fmt, dict(st), f"{time.time()-t0:.0f} s")
if deltas:
    print("  delta positivi: n", len(deltas), "mediana", round(float(np.median(deltas)) * 100, 2), "max",
          round(max(deltas) * 100, 2), "punti")
