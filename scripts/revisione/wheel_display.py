"""Probabilita' di ritorno mostrate nella UI (busta prima del pick) contro quelle sulla busta dopo il pick
(come nella stima del modello), confrontate con l'esito reale nei draft 17Lands."""
import sys
import numpy as np
from draftbot import db
from draftbot.live import load_engine
from draftbot.engine.backtest import read_drafts
from draftbot.engine.wheel import wheel_samples
from draftbot.config import format_for

set_code, fmt = sys.argv[1], sys.argv[2]
con = db.connect()
eng = load_engine(con, set_code, fmt)
fc = format_for(fmt, set_code)
book = eng.projector.book
drafts = read_drafts(set_code, fmt, since=sys.argv[3], max_drafts=300, seed=2)
shown, model, ys = [], [], []
for d in drafts:
    by = {(p.pack_number, p.pick_number): p for p in d.picks}
    for cards, y in wheel_samples([d], book, fc):
        pass
    for (pk, t), p in by.items():
        back = by.get((pk, t + fc.pod_size))
        if back is None:
            continue
        rem = list(p.pack)
        for x in p.picked:
            if x in rem:
                rem.remove(x)
        if not all(n in book.cards for n in p.pack):
            continue
        full = [book.cards[n] for n in p.pack]
        remc = [book.cards[n] for n in rem]
        left = list(back.pack)
        out = []
        for c in remc:
            if c.name in left:
                left.remove(c.name); out.append(1)
            else:
                out.append(0)
        s_full = eng.wheel.survival(full, fc, eng.pop)
        # probabilita' mostrata per ogni carta rimasta: quella calcolata sulla busta intera
        sf = dict()
        for c, w in zip(full, s_full):
            sf.setdefault(c.name, w)
        shown += [sf[c.name] for c in remc]
        model += list(eng.wheel.survival(remc, fc, eng.pop))
        ys += out
shown, model, ys = map(np.array, (shown, model, ys))
print(f"{set_code} {fmt}: {len(ys)} carte; esito reale {ys.mean():.1%}; mostrata (busta prima del pick) "
      f"{shown.mean():.1%}; sulla busta dopo il pick {model.mean():.1%}")
print(f"Brier mostrata {np.mean((shown-ys)**2):.4f}, dopo il pick {np.mean((model-ys)**2):.4f}")
for lo, hi in ((0, .1), (.1, .3), (.3, .5), (.5, .7), (.7, .9), (.9, 1.01)):
    m1 = (shown >= lo) & (shown < hi); m2 = (model >= lo) & (model < hi)
    print(f"  fascia {lo:.0%}-{hi:.0%}: mostrata n={m1.sum()} reale {ys[m1].mean() if m1.any() else float('nan'):.1%}"
          f" | dopo il pick n={m2.sum()} reale {ys[m2].mean() if m2.any() else float('nan'):.1%}")
