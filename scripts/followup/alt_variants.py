"""Punto 5 (revisione, M2): alternative con delta positivo nelle build proposte, con il codice attuale e con la
variante "stesse candidate" (``Builder(splash_all=True)``: la ricerca locale prova tutte le carte di splash
permesse, sempre al massimo MAX_SPLASH nel mazzo). Come ``scripts/revisione/alt_variants.py`` (stessi draft:
seed 5, giocatori high, tutti i dati, motore dal vivo), con in piu':
- per ogni alternativa positiva, se la carta che entra e' una carta di splash che la ricerca non prova
  (oltre le prime MAX_SPLASH per qualita', o con q < SPLASH_MIN_Q);
- un CSV con una riga per build (``--csv``).

Uso: ``python scripts/followup/alt_variants.py FRA premier 120 now|stesse [--csv file]``
"""
import sys
import time
from collections import Counter

import numpy as np

from draftbot import db
from draftbot.engine import build as B
from draftbot.engine.backtest import _cards, read_drafts
from draftbot.live import load_engine

set_code, fmt, n, variant = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
csv_path = sys.argv[sys.argv.index("--csv") + 1] if "--csv" in sys.argv else None
con = db.connect()
eng = load_engine(con, set_code, fmt)
bld = eng.builder
bld.splash_all = variant == "stesse"
drafts = read_drafts(set_code, fmt, tiers=("high",), max_drafts=n, seed=5)
t0 = time.time()
st, deltas, rows = Counter(), [], []
for d in drafts:
    pool = _cards(eng.projector.book, d.final_pool())
    bs = bld.best_builds(pool, k=3)
    for r, b in enumerate(bs):
        kind = "splash" if b.splash else ("tre colori" if len(b.main) > 2 else "coppia")
        st["build"] += 1
        st[kind] += 1
        pos = [a for a in b.alternatives if a[2] > 1e-9]
        # carte di splash che la ricerca di sempre prova: le prime MAX_SPLASH con q >= SPLASH_MIN_Q
        sp = sorted((c for c in pool if B._allowed(c, b.main, b.splash) and not c.castable_in(b.main)),
                    key=lambda c: c.q, reverse=True)
        tried = {c.name for c in [c for c in sp if c.q >= B.SPLASH_MIN_Q][:B.MAX_SPLASH]}
        untried = 0
        for bn, out_name, dlt in pos:
            card = eng.projector.book.cards.get(bn)
            if b.splash and card is not None and not card.castable_in(b.main) and bn not in tried:
                untried += 1
        st["alt_pos_splash_non_provata"] += untried
        if pos:
            st["build_con_positivi"] += 1
            st["con_positivi_" + kind] += 1
            if r == 0:
                st["prima_con_positivi"] += 1
        deltas += [a[2] for a in pos]
        rows.append((d.draft_id, r, b.main, b.splash, round(b.expected_wr * 100, 4), len(pos), untried,
                     round(max([a[2] for a in pos], default=0) * 100, 4)))
print(variant, set_code, fmt, dict(st), f"{time.time() - t0:.0f} s")
if deltas:
    print("  delta positivi: n", len(deltas), "mediana", round(float(np.median(deltas)) * 100, 2), "max",
          round(max(deltas) * 100, 2), "punti")
if csv_path:
    import csv
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["draft_id", "rango", "colori", "splash", "wr_attesa_punti", "alt_positive",
                    "alt_positive_splash_non_provata", "delta_max_punti"])
        w.writerows(rows)
