"""Quante build proposte (live builder) hanno alternative con delta positivo, e per quale causa."""
import sys, time
from collections import Counter
from draftbot import db
from draftbot.live import load_engine
from draftbot.engine.backtest import read_drafts, _cards
from draftbot.engine import build as B

set_code, fmt, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
variant = sys.argv[4] if len(sys.argv) > 4 else "orig"
con = db.connect()
eng = load_engine(con, set_code, fmt)
bld = eng.builder
orig_build = B.Builder.build

if variant in ("bench", "bench+basics", "bench+basics+passes"):
    # stessa funzione, con la panchina come multiinsieme (e, se richiesto, terre base ricalcolate a ogni prova)
    import inspect, textwrap
    src = textwrap.dedent(inspect.getsource(orig_build))
    src = src.replace("bench = [c for c in cands if c not in chosen]", "bench = list(cands[len(chosen):])")
    if "basics" in variant:
        src = src.replace("s, sy, xx = self.evaluate(trial, lands, basics, main, splash)",
                          "s, sy, xx = self.evaluate(trial, lands, self._basics(trial, lands, n_lands, main, splash), main, splash)")
    if "passes" in variant:
        src = src.replace("passes: int = 3", "passes: int = 12")
    ns = dict(vars(B))
    exec(src, ns)
    B.Builder.build = ns["build"]

drafts = read_drafts(set_code, fmt, tiers=("high",), max_drafts=n, seed=5)
t0 = time.time()
stats = Counter()
causes = Counter()
deltas = []
for d in drafts:
    pool = _cards(eng.projector.book, d.final_pool())
    bs = bld.best_builds(pool, k=3)
    for r, b in enumerate(bs):
        stats["build"] += 1
        pos = [a for a in b.alternatives if a[2] > 1e-9]
        if pos:
            stats["build_con_positivi"] += 1
            if r == 0:
                stats["prima_con_positivi"] += 1
        for a, o, dl in pos:
            deltas.append(dl)
            names = [c.name for c in b.spells]
            if a in names:
                causes["copia gia' nel mazzo"] += 1
                continue
            # con le terre base del mazzo fisse (come nella ricerca) lo scambio e' ancora positivo?
            card_in = next(c for c in pool if c.name == a)
            i = names.index(o)
            trial = b.spells[:i] + [card_in] + b.spells[i + 1:]
            s_fixed, _, _ = bld.evaluate(trial, b.lands, b.basics, b.main, b.splash)
            if s_fixed <= b.score + 1e-9:
                causes["terre base ricalcolate"] += 1
            else:
                causes["altro (ricerca locale/terre/splash)"] += 1
    stats["draft"] += 1
print(variant, set_code, fmt, dict(stats), dict(causes), f"{time.time()-t0:.0f} s")
if deltas:
    import numpy as np
    print("delta positivi: n", len(deltas), "mediana", round(float(np.median(deltas))*100, 2), "max", round(max(deltas)*100, 2), "punti")
