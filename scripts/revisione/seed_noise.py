"""Rumore della stima del modello dei pick: stessa configurazione ("caso", 20.000 draft fino al taglio) con semi
diversi; accordo strato + modello sui pick che contano dei 300 draft di verifica, differenze appaiate tra semi."""
import sys
import numpy as np
from draftbot import db
from draftbot.config import format_for
from draftbot.engine import affinitycheck as ac
from draftbot.engine.affinity import MAX_DRAFTS, MIN_DRAFTS, read_picks

set_code, fmt, cutoff, *prior = sys.argv[1:]
con = db.connect()
fcfg = format_for(fmt, set_code)
tr_ids, train, test = ac.picks_with_pool(con, set_code, fmt, cutoff, prior, log=print)
res = {}
for seed in (17, 18, 19, 20):
    data = read_picks(set_code, fmt, until=cutoff, exclude=set(tr_ids), skip_late=True, max_drafts=MAX_DRAFTS,
                      seed=seed, sampling="caso", min_drafts=MIN_DRAFTS, log=lambda s: None)
    m = ac.fit(data, dim=12, log=lambda s: None)
    tr2 = ac.with_column(train, [ac.option_affinity(m, p) for p in train])
    te2 = ac.with_column(test, [ac.option_affinity(m, p) for p in test])
    full = ac.fit_logit(tr2)
    res[seed] = ac.agreement([p for p in te2 if ac.counts(p, fcfg)], lambda p: full.scores(p.X))
    print(f"seme {seed}: pick che contano {res[seed][0]:.2%}", flush=True)
seeds = list(res)
for i, a in enumerate(seeds):
    for b in seeds[i + 1:]:
        d, lo, hi = ac.paired_ci(res[a][2], res[b][2])
        print(f"{a}-{b}: {d * 100:+.2f} [{lo * 100:+.2f}, {hi * 100:+.2f}]", flush=True)
