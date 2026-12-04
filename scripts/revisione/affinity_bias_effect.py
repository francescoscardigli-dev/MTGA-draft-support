"""Effetto della distorsione del campione di read_picks (max_drafts) sull'accordo con i forti dopo il taglio.

Stesse variabili dello strato (affinitycheck.picks_with_pool), tre modelli dei pick stimati fino al taglio senza
i draft di stima dello strato, tutti su 20.000 draft (come il tool): A = campione di read_picks (seed 17, come
fit_for_set), B = 20.000 draft a caso tra tutti, C = i 20.000 piu' recenti. Accordo top-1 dello strato + modello
sui pick di verifica (tutti e solo i pick che contano), differenze appaiate con bootstrap sui draft."""
import sys, time
import numpy as np
from draftbot import db
from draftbot.engine.affinitycheck import picks_with_pool, option_affinity, with_column
from draftbot.engine.affinity import read_picks, fit, _h, late_turns
from draftbot.engine.imitation import fit as fit_logit, agreement, paired_ci, PickFeatures
from draftbot.config import format_for

set_code, fmt, cutoff = sys.argv[1], sys.argv[2], sys.argv[3]
prior = sys.argv[4:]
N = 20000
con = db.connect()
t0 = time.time()
tr_ids, train, test = picks_with_pool(con, set_code, fmt, cutoff, prior)
print(f"variabili: {len(train)} pick di stima, {len(test)} di verifica ({time.time()-t0:.0f} s)", flush=True)
ex = set(tr_ids)
dA = read_picks(set_code, fmt, until=cutoff, exclude=ex, skip_late=True, max_drafts=N, seed=17)
dall = read_picks(set_code, fmt, until=cutoff, exclude=ex, skip_late=True)
keep = np.unique(dall.draft)
print("draft disponibili fino al taglio:", len(keep))
rnd = keep[np.argsort([_h(str(k), 99) for k in keep])][:N]
dB = dall.subset(np.isin(dall.draft, rnd))
import pandas as pd
first_day = pd.Series(dall.day).groupby(dall.draft).first()
recent = first_day.sort_values(kind="stable").index.to_numpy()[-N:]
dC = dall.subset(np.isin(dall.draft, recent))
for name, d in (("A", dA), ("B", dB), ("C", dC)):
    fd = pd.Series(d.day).groupby(d.draft).first()
    print(name, "draft", len(fd), "giorno mediano", sorted(fd)[len(fd)//2], "ultimo", max(fd), flush=True)
del dall
fcfg = format_for(fmt, set_code)
lt = late_turns(fcfg)
def counts(p):  # pick che contano: senza gli ultimi turni di ogni busta (come la Fase 22b)
    turn = int(round(p.progress * (fcfg.total_picks - 1))) % fcfg.picks_per_pack
    return turn < fcfg.picks_per_pack - lt
res = {}
for name, d in (("A", dA), ("B", dB), ("C", dC)):
    t1 = time.time()
    m = fit(d, dim=12, log=lambda s: None)
    a_tr = [option_affinity(m, p) for p in train]
    a_te = [option_affinity(m, p) for p in test]
    full = fit_logit(with_column(train, a_tr))
    te2 = with_column(test, a_te)
    acc = agreement(te2, lambda p: full.scores(p.X))
    te2c = [p for p in te2 if counts(p)]
    accc = agreement(te2c, lambda p: full.scores(p.X))
    res[name] = (acc, accc)
    print(f"{name}: strato + modello top-1 {acc[0]:.2%} (pick che contano {accc[0]:.2%}) ({time.time()-t1:.0f} s)", flush=True)
for a, b in (("B", "A"), ("C", "A"), ("C", "B")):
    d, lo, hi = paired_ci(res[a][0][2], res[b][0][2])
    d2, lo2, hi2 = paired_ci(res[a][1][2], res[b][1][2])
    print(f"{a} - {b}: {d*100:+.2f} [{lo*100:+.2f}, {hi*100:+.2f}] punti; pick che contano {d2*100:+.2f} [{lo2*100:+.2f}, {hi2*100:+.2f}]")
