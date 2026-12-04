"""Punto 9 (revisione, B5): quante buste hanno copie della stessa carta e quanto cambia il consiglio del motore con
WHEEL_COPIES_FIX. Uso: ``python scripts/followup/b5_probe.py`` (FRA Premier, 100 draft high, seme 5, motore dal vivo)."""
import sys
from draftbot import db
from draftbot.engine import pick
from draftbot.engine.backtest import _cards, read_drafts
from draftbot.live import load_engine
con=db.connect(); eng=load_engine(con,"FRA","premier")
proj=eng.projector; fmt=proj.fmt
W=lambda rem: eng.wheel.survival(rem, fmt, eng.pop)
drafts=read_drafts("FRA","premier",tiers=("high",),max_drafts=100,seed=5)
n=dup=chg=0; dv=[]
for d in drafts:
    for p in d.picks:
        pack=_cards(proj.book,p.pack); pool=_cards(proj.book,p.pool)
        if len(pack)<2: continue
        names=[c.name for c in pack]
        if len(set(names))==len(names): continue
        dup+=1
        pick.WHEEL_COPIES_FIX=False; a,_=pick.recommend(proj,pool,pack,k=3,wheel=W)
        pick.WHEEL_COPIES_FIX=True; b,_=pick.recommend(proj,pool,pack,k=3,wheel=W)
        if a[0].names!=b[0].names: chg+=1
        dv.append(abs(a[0].value-b[0].value))
    n+=len(d.picks)
import numpy as np
print(f"pick {n}, con copie nella busta {dup}, prima scelta del motore cambiata {chg}, |diff valore prima| media {np.mean(dv)*100:.3f} max {np.max(dv)*100:.3f} punti")
