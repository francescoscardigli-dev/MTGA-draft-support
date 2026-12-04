"""Baseline dei segnali in cache mai ricalcolata: quanto cambia se le qualita' cambiano (qualita' dei primi giorni
contro qualita' di oggi), rispetto alla variabilita' del segnale tra draft."""
import sys
import numpy as np
from draftbot import db
from draftbot.config import format_for, load_set
from draftbot.stats.prior import load_prior
from draftbot.engine.book import load_book
from draftbot.engine.backtest import read_drafts, _cards
from draftbot.engine.signals import SignalBaseline, SignalState

set_code, fmt, early = sys.argv[1], sys.argv[2], sys.argv[3]
con = db.connect()
prior = load_prior(fmt)
fc = format_for(fmt, set_code)
pool_with = [(f2, load_prior(f2)) for f2 in fc.quality_also_from if f2 != fmt and f2 in load_set(set_code).formats]
kw = dict(prior=prior, half_life=prior.half_life if prior else None, pool_with=pool_with)
b_new = load_book(con, set_code, fmt, **kw)
b_old = load_book(con, set_code, fmt, as_of=early, **kw)
qd = [b_new.cards[n].q - b_old.cards[n].q for n in b_new.cards if n in b_old.cards and not b_new.cards[n].is_basic]
print(f"qualita': differenza media {np.mean(qd)*100:+.2f} punti, deviazione {np.std(qd)*100:.2f} punti")
drafts = read_drafts(set_code, fmt, max_drafts=400, seed=4)
base_new = SignalBaseline.fit((p.pack_number, p.pick_number, _cards(b_new, p.pack)) for d in drafts for p in d.picks)
base_old = SignalBaseline.fit((p.pack_number, p.pick_number, _cards(b_old, p.pack)) for d in drafts for p in d.picks)
# segnale a fine busta 1 (stato accumulato) con le qualita' di oggi, baseline giusta contro baseline vecchia
test = read_drafts(set_code, fmt, max_drafts=300, seed=9)
sig_ok, sig_stale = [], []
end = fc.picks_per_pack - 1
for d in test:
    s1, s2 = SignalState(), SignalState()
    for p in sorted(d.picks, key=lambda p: (p.pack_number, p.pick_number)):
        if p.pack_number > 0:
            break
        cards = _cards(b_new, p.pack)
        s1.observe(p.pack_number, p.pick_number, cards, fc, base_new)
        s2.observe(p.pack_number, p.pick_number, cards, fc, base_old)
    sig_ok.append([s1.by_dir["left"][c] for c in "WUBRG"])
    sig_stale.append([s2.by_dir["left"][c] for c in "WUBRG"])
A, B = np.array(sig_ok), np.array(sig_stale)
print("segnale a fine busta 1 per colore (punti di qualita' offerta): media con baseline giusta / con baseline vecchia;"
      " deviazione tra draft")
for i, c in enumerate("WUBRG"):
    print(f"  {c}: {A[:, i].mean()*100:+.2f} / {B[:, i].mean()*100:+.2f}  (dev. tra draft {A[:, i].std()*100:.2f})")
print(f"spostamento medio |vecchia - giusta|: {np.abs((B - A).mean(0)).mean()*100:.2f} punti; deviazione tipica tra draft "
      f"{A.std(0).mean()*100:.2f} punti")
