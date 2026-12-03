"""Verifica dei segnali (Fase 16): peso del segnale secondo il momento della busta 1 e segnale per archetipo.

Stessa misura di ``signals.fit_future_shift``: di quanto il segnale sposta la qualita' del mazzo finale
realmente ottenuto (nell'archetipo finale del giocatore) rispetto alla proiezione senza segnale. Qui:

1. il taglio varia (pick 3, 5 e ultimo della busta 1, inizio busta 2): delta per taglio;
2. oltre al segnale per colore, un segnale per **coppia**: offerta delle carte giocabili nella coppia con la loro
   qualita' nella coppia (q + deviazione per coppia, Fase 11/14) rispetto all'atteso. Si stima insieme al segnale
   per colore: il coefficiente dice se la coppia aggiunge qualcosa ai colori.

Uso: python -m draftbot.engine.signalcheck FRA pick_two 2026-10-13 HOB MSH
"""

from __future__ import annotations

import sys
from collections import defaultdict

import numpy as np

from .book import PAIRS
from .signals import PLAYABLE, SignalState, future_shift


def pair_supply(pack, dev) -> dict[str, float]:
    out = dict.fromkeys(PAIRS, 0.0)
    for c in pack:
        if c.is_land:
            continue
        for a in PAIRS:
            if c.castable_in(a):
                out[a] += max(c.q + dev(c.name, a) - PLAYABLE, 0.0)
    return out


def run(con, set_code: str, fmt: str, cutoff: str, prior_sets: list[str], n: int = 1500, log=print) -> dict:
    from .backtest import final_colors, read_drafts
    from .imitationcheck import setup
    from ..synergy.connections import runtime_for
    from .deckmodel import DECK_SLOTS
    proj, base, _flow, _wm, _pop = setup(con, set_code, fmt, cutoff, prior_sets, log=log)
    cx = runtime_for(con, proj.book, set_code, as_of=cutoff, use_payoffs=False)
    dev = cx.dev if cx is not None else (lambda n_, a: 0.0)
    book, F = proj.book, proj.fmt
    drafts = read_drafts(set_code, fmt, until=cutoff, max_drafts=n, seed=7)
    colors = final_colors(set_code, fmt)
    # atteso dell'offerta per coppia per (busta, pick)
    exp = defaultdict(lambda: defaultdict(float))
    cnt = defaultdict(int)
    for d in drafts:
        for p in d.picks:
            s = pair_supply([book.cards[x] for x in p.pack if x in book.cards], dev)
            for a, v in s.items():
                exp[(p.pack_number, p.pick_number)][a] += v
            cnt[(p.pack_number, p.pick_number)] += 1

    def top(vals):
        v = np.sort(np.concatenate([vals, np.full(DECK_SLOTS, proj.profile[-1])]))[::-1][:DECK_SLOTS]
        return float(v.mean())

    cuts = {"busta 1 pick 3": 2, "busta 1 pick 5": 4, "fine busta 1": F.picks_per_pack - 1,
            "inizio busta 2": F.picks_per_pack + 3}
    rows = {k: [] for k in cuts}
    for d in drafts:
        a = colors.get(d.draft_id)
        if a not in PAIRS:
            continue
        picks = sorted(d.picks, key=lambda p: (p.pack_number, p.pick_number))
        final = [book.cards[x] for x in d.final_pool() if x in book.cards]
        real = top(proj.pool_values(final, a))
        for label, cut in cuts.items():
            if cut >= len(picks):
                continue
            st = SignalState()
            pdev = {"left": 0.0, "right": 0.0}
            pn = {"left": 0, "right": 0}
            for q in picks[:cut + 1]:
                pack = [book.cards[x] for x in q.pack if x in book.cards]
                st.observe(q.pack_number, q.pick_number, pack, F, base)
                if q.pick_number == 0:
                    continue
                k = (q.pack_number, q.pick_number)
                dr = F.pass_directions[q.pack_number]
                pdev[dr] += pair_supply(pack, dev)[a] - exp[k][a] / cnt[k]
                pn[dr] += 1
            p = picks[cut]
            pool = [book.cards[x] for x in p.pool if x in book.cards]
            fut = proj.future_values(len(pool))
            pv = proj.pool_values(pool, a)
            allv = np.concatenate([pv, fut])
            mf = int(np.sum(np.argsort(-allv)[:DECK_SLOTS] >= len(pv))) / DECK_SLOTS
            zc = future_shift(st, F, p.pack_number, p.pick_number, 1.0)[a]
            # segnale per coppia nella stessa forma (media per pick delle direzioni delle buste rimanenti)
            dirs = [F.pass_directions[p.pack_number]] * max(F.picks_per_pack - p.pick_number - 1, 0)
            for pk in range(p.pack_number + 1, F.packs):
                dirs += [F.pass_directions[pk]] * F.picks_per_pack
            zp = float(np.mean([pdev[x] / pn[x] if pn[x] else 0.0 for x in dirs])) if dirs else 0.0
            rows[label].append((real - top(allv), mf * zc, mf * zp))
    out = {}
    for label, r in rows.items():
        y, zc, zp = (np.array(x) for x in zip(*r))
        res = {}
        for name, Z in (("colore", np.column_stack([zc])), ("colore + coppia", np.column_stack([zc, zp]))):
            X = np.column_stack([np.ones(len(y)), Z])
            b, *_ = np.linalg.lstsq(X, y, rcond=None)
            e = y - X @ b
            cov = np.linalg.inv(X.T @ X) * (e @ e) / max(len(y) - X.shape[1], 1)
            res[name] = [(float(b[i]), float(np.sqrt(cov[i, i]))) for i in range(1, X.shape[1])]
        out[label] = (len(y), res)
        c = res["colore"][0]
        c2 = res["colore + coppia"]
        log(f"{label:<16} n {len(y):5d}  delta colore {c[0]:+.3f} +- {c[1]:.3f}   con coppia: colore "
            f"{c2[0][0]:+.3f} +- {c2[0][1]:.3f}, coppia {c2[1][0]:+.3f} +- {c2[1][1]:.3f}")
    return out




def run_agreement(con, set_code: str, fmt: str, cutoff: str, prior_sets: list[str], n_fit: int = 1500,
                  n_test: int = 300, log=print) -> dict:
    """Accordo con i forti (wheel e strato di imitazione attivi) con il flusso per colore e con colore + coppia."""
    from datetime import date, timedelta
    from .backtest import _cards, final_colors, pick_agreement, read_drafts
    from .imitation import load as load_imitation
    from .imitationcheck import setup
    from .signals import SignalBaseline, SignalModel, fit_future_shift, fit_future_shift_joint
    from ..stats.ratings import Filters, ratings
    from ..synergy.connections import runtime_for
    proj, _base, flow, wm, pop = setup(con, set_code, fmt, cutoff, prior_sets, log=log)
    cx = runtime_for(con, proj.book, set_code, as_of=cutoff, use_payoffs=False)
    proj.connections = cx
    pdev = cx.conn.pair_dev if cx is not None else {}
    fit_d = read_drafts(set_code, fmt, until=cutoff, max_drafts=n_fit, seed=1)
    colors = final_colors(set_code, fmt)
    base = SignalBaseline.fit(((p.pack_number, p.pick_number, _cards(proj.book, p.pack)) for d in fit_d
                               for p in d.picks), pair_dev=pdev)
    dc, sc, nn = fit_future_shift(proj, fit_d, colors, base)
    jc, jp, sjc, sjp, nj = fit_future_shift_joint(proj, fit_d, colors, base)
    log(f"delta solo colore {dc:+.3f} +- {sc:.3f}; insieme: colore {jc:+.3f} +- {sjc:.3f}, coppia {jp:+.3f} +- {sjp:.3f} "
        f"({nj} campioni)")
    since = (date.fromisoformat(cutoff) + timedelta(days=1)).isoformat()
    test = read_drafts(set_code, fmt, since=since, tiers=("high",), max_drafts=n_test, seed=2)
    ata = ratings(con, set_code, fmt, Filters(as_of=cutoff)).cards.set_index("card")["ata"].to_dict()
    im = load_imitation(fmt)
    imit = (im, pop, cx.conn.pick_dev if cx is not None else None) if im is not None else None
    variants = {
        "nessun flusso": SignalModel(future_shift=0.0),
        "flusso per colore (in uso)": SignalModel(future_shift=max(dc, 0.0)),
        "colore + coppia": SignalModel(future_shift=max(jc, 0.0), future_shift_pair=max(jp, 0.0)),
    }
    out = {"delta": (dc, sc), "joint": (jc, jp, sjc, sjp)}
    per = {}
    for name, sm in variants.items():
        for lab, im_ in (("motore", None), ("con strato", imit)):
            a = next(x for x in pick_agreement(proj, test, ata, signals=(base, sm), wheel=(wm, pop), imitation=im_)
                     if x.label == "motore")
            out[(name, lab)] = (a.top1, a.top3)
            per[(name, lab)] = np.array(a.per_draft, dtype=float) if a.per_draft else None
            log(f"  {name:<28} {lab:<11} top-1 {a.top1:.1%}  top-3 {a.top3:.1%}")
    from .imitation import paired_ci
    for lab in ("motore", "con strato"):
        x, y = per[("colore + coppia", lab)], per[("flusso per colore (in uso)", lab)]
        if x is not None and y is not None and len(x) == len(y):
            d, lo, hi = paired_ci(x, y)
            log(f"  colore + coppia contro in uso ({lab}): top-1 {d * 100:+.1f} punti [{lo * 100:+.1f}, {hi * 100:+.1f}]")
    return out


if __name__ == "__main__":
    from .. import db
    args = sys.argv[1:]
    agree = "--agreement" in args
    args = [a for a in args if a != "--agreement"]
    s, f, cut, *prior = args
    (run_agreement if agree else run)(db.connect(), s, f, cut, prior)
