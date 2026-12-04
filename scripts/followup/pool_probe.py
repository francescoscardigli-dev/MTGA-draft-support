"""Punto 4: quali righe cambiano con la ricostruzione dei pool in read_picks e quale carta mancava nel pool di 17Lands.
Uso: ``python scripts/followup/pool_probe.py`` (EOE Premier, come fit_for_set)."""
import numpy as np
from collections import Counter
from draftbot.engine import affinity as aff
orig = aff.rebuild_pool_array
def spy(pool, chosen, draft, progress):
    out, n = orig(pool, chosen, draft, progress)
    rows = np.nonzero((out != pool).any(1))[0]
    spy.info = (pool, out, draft, progress, rows)
    return out, n
aff.rebuild_pool_array = spy
d = aff.read_picks("EOE", "premier", skip_late=True, max_drafts=aff.MAX_DRAFTS, seed=17, log=print)
pool, out, draft, progress, rows = spy.info
print("righe cambiate", len(rows), "draft", len(np.unique(draft[rows])))
for r in rows[:8]:
    a = Counter(int(x) for x in pool[r] if x >= 0); b = Counter(int(x) for x in out[r] if x >= 0)
    print("draft", draft[r], "prog", round(float(progress[r]), 3), "manca nel pool 17Lands:", [d.cards[i] for i in (b - a)])
