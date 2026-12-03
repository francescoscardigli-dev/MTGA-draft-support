"""Fase 17: peso del valore delle terre di fixing al pick (``Projector.fix_scale``).

Motore completo come nella UI (segnali, wheel, strato di imitazione) su un campione fisso di draft di giocatori
forti; per ogni valore del fattore: accordo top-1 con il giocatore su tutti i pick e quota di terre di fixing
prese dal motore e dal giocatore nelle situazioni di ``speccheck`` (colori delineati, terra di fixing in busta).
La qualita' delle carte viene da tutti i dati del set (come nella UI): uguale per tutti i valori del fattore,
quindi il confronto tra i valori e' corretto, il livello assoluto dell'accordo e' un po' ottimista.

Uso: python -m draftbot.engine.fixcheck FRA premier 1 0.5 0 [--drafts 200]
"""

from __future__ import annotations

import argparse
import sys

import numpy as np

from .. import db
from ..config import format_for, load_set


def run(set_code: str, fmt: str, scales: list[float], n_drafts: int = 200, seed: int = 11, log=print) -> list[dict]:
    from ..live import load_engine
    from .backtest import _cards, read_drafts
    from .pick import recommend
    from .signals import SignalState, extra_logits, future_shift
    from .speccheck import classify
    con = db.connect()
    eng = load_engine(con, load_set(set_code).code, fmt)
    fmt_cfg = format_for(fmt, set_code)
    book = eng.projector.book
    drafts = read_drafts(set_code, fmt, tiers=("high",), max_drafts=n_drafts, seed=seed)
    log(f"{set_code} {fmt}: {len(drafts)} draft di giocatori forti")
    wheel_fn = (lambda rem: eng.wheel.survival(rem, fmt_cfg, eng.pop)) if eng.wheel is not None else None
    cx = getattr(eng.projector, "connections", None)
    imit = ((eng.imitation, eng.pop, cx.conn.pick_dev if cx is not None else None)
            if eng.imitation is not None else None)
    # stato dei segnali e situazioni calcolati una volta, poi il motore per ogni fattore
    picks = []
    for d in drafts:
        st = SignalState()
        for p in sorted(d.picks, key=lambda p: (p.pack_number, p.pick_number)):
            pack = _cards(book, p.pack)
            xl = sh = None
            if eng.signal_model is not None:
                st.observe(p.pack_number, p.pick_number, pack, fmt_cfg, eng.signal_base)
                xl = extra_logits(eng.signal_model, st, fmt_cfg.pass_directions[p.pack_number])
                sh = future_shift(st, fmt_cfg, p.pack_number, p.pick_number, eng.signal_model.future_shift,
                                  getattr(eng.signal_model, "future_shift_pair", 0.0))
            if len(pack) < len(p.pack) or len(p.picked) != fmt_cfg.picks_per_turn:
                continue
            pool = _cards(book, p.pool)
            cl = classify(pool, pack, set())
            fixsit = cl is not None and "fix" in cl[1].values()
            picks.append((d.draft_id, pool, pack, xl, sh, tuple(sorted(p.picked)), cl[1] if fixsit else None))
    log(f"pick: {len(picks)}, di cui con una terra di fixing e colori delineati: {sum(x[6] is not None for x in picks)}")
    out = []
    for lam in scales:
        eng.projector.fix_scale = lam
        top1, nfix, eng_fix, hum_fix, agree_fix = 0, 0, 0, 0, 0
        per_draft: dict[str, list[int]] = {}
        for did, pool, pack, xl, sh, human, cat in picks:
            opts, _ = recommend(eng.projector, pool, pack, k=1, extra_logits=xl, wheel=wheel_fn, shift=sh,
                                imitation=imit)
            ok = bool(opts) and tuple(sorted(opts[0].names)) == human
            top1 += ok
            pd_ = per_draft.setdefault(did, [0, 0])
            pd_[0] += 1
            pd_[1] += ok
            if cat is not None:
                nfix += 1
                e = bool(opts) and any(cat.get(n) == "fix" for n in opts[0].names)
                h = any(cat.get(n) == "fix" for n in human)
                eng_fix += e
                hum_fix += h
                agree_fix += ok
        out.append(dict(scale=lam, n=len(picks), top1=top1 / len(picks), n_fix=nfix,
                        eng_fix=eng_fix / max(nfix, 1), hum_fix=hum_fix / max(nfix, 1),
                        top1_fix=agree_fix / max(nfix, 1), per_draft=np.array(list(per_draft.values()))))
        r = out[-1]
        log(f"  fattore {lam:g}: top-1 {r['top1']:.2%}; situazioni fixing {nfix}: motore prende la terra "
            f"{r['eng_fix']:.1%}, giocatori {r['hum_fix']:.1%}, top-1 {r['top1_fix']:.1%}")
    eng.projector.fix_scale = 1.0
    # differenza di top-1 rispetto al primo fattore, intervallo bootstrap sui draft
    rng = np.random.default_rng(0)
    base = out[0]["per_draft"]
    idx = rng.integers(0, len(base), size=(1000, len(base)))
    for r in out[1:]:
        x = r["per_draft"]
        f = lambda ii: x[ii, 1].sum(-1) / x[ii, 0].sum(-1) - base[ii, 1].sum(-1) / base[ii, 0].sum(-1)
        b = f(idx)
        r["diff"] = (float(f(np.arange(len(base)))), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5)))
        log(f"  fattore {r['scale']:g} - fattore {out[0]['scale']:g}: top-1 {100 * r['diff'][0]:+.2f} punti "
            f"[{100 * r['diff'][1]:+.2f}, {100 * r['diff'][2]:+.2f}]")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("set_code")
    ap.add_argument("fmt")
    ap.add_argument("scales", nargs="+", type=float)
    ap.add_argument("--drafts", type=int, default=200)
    a = ap.parse_args(argv)
    run(a.set_code, a.fmt, a.scales, a.drafts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
