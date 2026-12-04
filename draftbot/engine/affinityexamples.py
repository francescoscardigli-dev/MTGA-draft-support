"""Fase 22: esempi del modello di pick leggero su un draft reale (log di Arena o draft 17Lands).

Per ogni pick: la carta presa, la prima scelta del motore, quella dello strato di imitazione in uso e quella
dello strato con il modello leggero come variabile in piu' (rete di sicurezza applicata a entrambi). Dove le
ultime due differiscono, la spiegazione: preferenza propria della carta e carte del pool che ne alzano o
abbassano il punteggio.

Il modello leggero si stima su tutti i draft data del set tranne i draft usati per stimare i coefficienti dello
strato; i coefficienti (13 variabili) si stimano su quei draft (cache della verifica, ``affinitycheck``).

Uso: ``python -m draftbot.engine.affinityexamples FRA premier --cutoff 2026-10-13 --prior-sets HOB MSH
--log Player.log`` oppure ``--draft-17lands N``
(gli N draft dei forti piu' recenti nei draft data).
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import numpy as np

from ..paths import data_dir
from .affinity import AffinityModel, fit, read_picks
from .affinitycheck import option_affinity, picks_with_pool, with_column
from .imitation import PickFeatures, fit as fit_logit, option_features
from .pick import guard_committed, recommend
from . import progress as _progress


def model_file(set_code: str, fmt: str) -> Path:
    return data_dir() / "affinity" / f"{set_code}_{fmt}_esempi.npz"


def load_or_fit(set_code: str, fmt: str, exclude: set[str], log=print) -> AffinityModel:
    p = model_file(set_code, fmt)
    if p.is_file():
        z = np.load(p, allow_pickle=False)
        return AffinityModel(list(z["cards"]), z["b"], z["g"], z["U"], z["V"])
    data = read_picks(set_code, fmt, exclude=exclude, log=log)
    m = fit(data, dim=12, log=lambda s: log("  " + s))
    p.parent.mkdir(parents=True, exist_ok=True)
    np.savez(p, cards=np.array(m.cards), b=m.b, g=m.g, U=m.U, V=m.V)
    return m


def explain(model: AffinityModel, card: str, pool: list[str], progress: float, top: int = 3) -> str:
    ix = model.index
    if card not in ix:
        return f"{card}: sconosciuta al modello"
    c = ix[card]
    cnt = Counter(n for n in pool if n in ix)
    n = max(sum(cnt.values()), 1)
    contrib = {p: k * float(model.U[c] @ model.V[ix[p]]) / n for p, k in cnt.items()}
    aff = sum(contrib.values())
    pos = sorted(((v, p) for p, v in contrib.items() if v > 0), reverse=True)[:top]
    neg = sorted((v, p) for p, v in contrib.items() if v < 0)[:top]
    s = (f"{card}: preferenza propria {model.b[c]:+.2f}, fase del draft {model.g[c] * progress:+.2f}, "
         f"affinita' con il pool {aff:+.2f}")
    if pos:
        s += "; la alzano: " + ", ".join(f"{p} {v:+.2f}" for v, p in pos)
    if neg:
        s += "; la abbassano: " + ", ".join(f"{p} {v:+.2f}" for v, p in neg)
    return s


def picks_from_log(path: Path, eng, set_code: str, fmt: str):
    from ..arenalog.parser import parse_files
    names = eng.names
    out = []
    for d in parse_files([path]).results():
        if d.set_code != set_code or not d.fmt or d.fmt.name != fmt:
            continue
        rows, pool = [], []
        for p in d.picks:
            if p.pack_cards is not None and p.picked:
                rows.append((p.pack + 1, p.pick + 1, [names.get(g, f"#{g}") for g in p.pack_cards], list(pool),
                             sorted(names.get(g, f"#{g}") for g in p.picked)))
            pool += [names.get(g, f"#{g}") for g in p.picked]
        out.append((d.event_name or d.draft_id, rows))
    return out


def picks_from_17lands(set_code: str, fmt: str, n: int):
    from .backtest import read_drafts
    ds = read_drafts(set_code, fmt, tiers=("high",), max_drafts=4000, seed=3)
    ds = sorted(ds, key=lambda d: d.day)[-n:]
    return [(f"17Lands {d.draft_id[:8]} ({d.day})",
             [(p.pack_number + 1, p.pick_number + 1, p.pack, p.pool, sorted(p.picked))
              for p in sorted(d.picks, key=lambda p: (p.pack_number, p.pick_number))]) for d in ds]


def run(eng, aff: AffinityModel, full_coef: np.ndarray, drafts, log=print) -> None:
    book = eng.projector.book
    fmt_cfg = eng.projector.fmt
    wheel_fn = (lambda rem: eng.wheel.survival(rem, fmt_cfg, eng.pop)) if eng.wheel is not None else None
    cx = getattr(eng.projector, "connections", None)
    arch_pop = cx.conn.pick_dev if cx is not None else None
    for title, rows in drafts:
        log(f"\n=== {title} ===")
        agree = Counter()
        for pk, pi, pack_n, pool_n, taken in rows:
            pack = [book.cards[x] for x in pack_n if x in book.cards]
            pool = [book.cards[x] for x in pool_n if x in book.cards]
            if len(pack) < fmt_cfg.picks_per_turn:
                continue
            opts, probs = recommend(eng.projector, pool, pack, k=10_000, wheel=wheel_fn)
            n = fmt_cfg.picks_per_turn
            progress = _progress.of_pool(fmt_cfg, len(pool), n)
            X = option_features(opts, probs, eng.pop, progress, arch_pop)
            keys = [tuple(sorted(o.names)) for o in opts]
            a = option_affinity(aff, PickFeatures(X, 0, 0, "", keys, None, pool_n, progress))
            X2 = np.column_stack([X, a])

            def ranked(scores):
                p = np.exp(scores - scores.max())
                p /= p.sum()
                order = np.argsort(-p, kind="stable")
                return guard_committed([(opts[i], float(p[i])) for i in order], probs, progress)

            old = ranked(eng.imitation.scores(X))
            new = ranked(X2 @ full_coef)
            eng_top = keys[0]
            o_top, n_top = tuple(sorted(old[0][0].names)), tuple(sorted(new[0][0].names))
            me = tuple(taken)
            agree["motore"] += eng_top == me
            agree["strato"] += o_top == me
            agree["nuovo"] += n_top == me
            agree["n"] += 1
            mark = "" if o_top == n_top else "  <-- cambia"
            log(f"P{pk}p{pi}: preso {' + '.join(me)} | motore {' + '.join(eng_top)} | strato {' + '.join(o_top)} "
                f"({old[0][1]:.0%}) | con il modello {' + '.join(n_top)} ({new[0][1]:.0%}){mark}")
            if o_top != n_top:
                arch = ", ".join(f"{k} {v:.0%}" for k, v in sorted(probs.items(), key=lambda kv: -kv[1])[:2])
                log(f"    archetipi probabili: {arch}")
                for nm in dict.fromkeys(o_top + n_top):
                    log("    " + explain(aff, nm, pool_n, progress))
        if agree["n"]:
            log(f"accordo con i tuoi pick: motore {agree['motore']}/{agree['n']}, strato {agree['strato']}/"
                f"{agree['n']}, con il modello {agree['nuovo']}/{agree['n']}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("set_code")
    ap.add_argument("fmt")
    ap.add_argument("--log", type=Path, nargs="*")
    ap.add_argument("--draft-17lands", type=int, default=0)
    ap.add_argument("--cutoff", required=True, help="taglio della verifica (cache di affinitycheck)")
    ap.add_argument("--prior-sets", nargs="+", required=True)
    a = ap.parse_args(argv)
    from .. import db
    from ..live import load_engine
    con = db.connect()
    eng = load_engine(con, a.set_code, a.fmt)
    tr_ids, train, _ = picks_with_pool(con, a.set_code, a.fmt, a.cutoff, a.prior_sets)
    aff = load_or_fit(a.set_code, a.fmt, set(tr_ids))
    full = fit_logit(with_column(train, [option_affinity(aff, p) for p in train]))
    drafts = []
    for p in a.log or []:
        drafts += picks_from_log(p, eng, a.set_code, a.fmt)
    if a.draft_17lands:
        drafts += picks_from_17lands(a.set_code, a.fmt, a.draft_17lands)
    run(eng, aff, full.coef, drafts)


if __name__ == "__main__":
    main()
