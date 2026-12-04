"""OM1 Pick Two: pool_ di 17Lands con la sola prima carta presa. Accordo dello strato in uso (senza modello dei
pick) sui pick di verifica con il pool di 17Lands ('half') o ricostruito dai pick ('full', come dal vivo).
Nel braccio 'full' il pool ricostruito vale anche per la stima del motore fino al taglio (setup)."""
import sys, pickle
import numpy as np
from draftbot import db
from draftbot.engine import backtest, imitationcheck
from draftbot.engine.imitation import load, agreement, FEATURES

arm, out = sys.argv[1], sys.argv[2]
orig = backtest.read_drafts

def rebuilt(*a, **k):
    ds = orig(*a, **k)
    for d in ds:
        acc = []
        for p in sorted(d.picks, key=lambda p: (p.pack_number, p.pick_number)):
            p.pool = list(acc)
            acc += list(p.picked)
    return ds

if arm == "full":
    backtest.read_drafts = rebuilt
    imitationcheck.read_drafts = rebuilt
con = db.connect()
proj, base, flow, wm, pop = imitationcheck.setup(con, "OM1", "pick_two", "2025-10-09", ["FRA", "HOB", "MSH"])
ap = imitationcheck.arch_pop_for(con, "OM1", "2025-10-09")
te = (rebuilt if arm == "full" else orig)("OM1", "pick_two", since="2025-10-10", tiers=("high",), max_drafts=200, seed=2)
print(arm, "pool medio all'ultimo pick:", np.mean([len(max(d.picks, key=lambda p: (p.pack_number, p.pick_number)).pool) for d in te]))
f = imitationcheck.collect(proj, te, base, flow, wm, pop, ap)
layer = load("pick_two")
vi = FEATURES.index("value")
lay = agreement(f, lambda p: layer.scores(p.X))
eng = agreement(f, lambda p: p.X[:, vi])
print(arm, f"pick {len(f)}: strato {lay[0]:.1%} (top-3 {lay[1]:.1%}), motore {eng[0]:.1%}")
pickle.dump({"lay": lay[2], "eng": eng[2], "keys": [(p.draft, p.chosen, len(p.keys)) for p in f]}, open(out, "wb"))
