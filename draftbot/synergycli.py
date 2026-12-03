"""Comandi CLI della Fase 5 (tag-set, synergy) e della Fase 11 (connections)."""

from __future__ import annotations

import argparse

from . import db
from .config import load_format, load_set
from .sources.seventeenlands import ATTRIBUTION


def add_parsers(sub: argparse._SubParsersAction) -> None:
    ts = sub.add_parser("tag-set", help="genera i tag dei temi di sinergia (file da rivedere a mano)")
    ts.add_argument("code")
    sy = sub.add_parser("synergy", help="misura le sinergie sui game data del set e salva gli effetti")
    sy.add_argument("code")
    sy.add_argument("--format", dest="fmt", default="premier")
    sy.add_argument("--cutoff", help="giorno di taglio per la verifica (default: al 60%% dei giorni di dati)")
    cn = sub.add_parser("connections", help="database delle connessioni: qualita' per coppia di colori, "
                                             "payoff ed enabler (Fase 11)")
    cn.add_argument("codes", nargs="+", help="set; con --fit-prior i set con game data da cui stimare il prior")
    cn.add_argument("--as-of", help="usa solo i dati fino a questo giorno")
    cn.add_argument("--fit-prior", action="store_true",
                    help="stima il prior per tipo di tema (per i set senza game data) dai set indicati")
    cn.add_argument("--show", type=int, default=12, help="payoff da mostrare")
    df = sub.add_parser("draftfit", help="adattamento delle carte agli archetipi dai draft data (Fase 14)")
    df.add_argument("codes", nargs="+", help="set; con --fit-prior i set con game data da cui stimare la scala")
    df.add_argument("--fit-prior", action="store_true",
                    help="stima la conversione in punti di win rate sui set con game data")
    df.add_argument("--card", action="append", default=[], help="mostra solo queste carte")
    df.add_argument("--show", type=int, default=15, help="carte da mostrare (le piu' legate a un archetipo)")


def run(args: argparse.Namespace) -> int:
    con = db.connect()
    if args.command == "connections":
        return run_connections(con, args)
    if args.command == "draftfit":
        return run_draftfit(con, args)
    code = load_set(args.code).code
    if args.command == "tag-set":
        from .synergy.tags import write_tags, load_tags
        path, new = write_tags(con, code)
        ts = load_tags(code, path)
        print(("Creato " if new else "Il file dei tag esiste gia' (non toccato). Nuova versione in ") + str(path))
        for t, d in sorted(ts.themes.items()):
            print(f"  {t:<24} enabler {len(d['enablers']):3d}  payoff {len(d['payoffs']):3d}")
        print("Rivedi il file a mano e imposta reviewed: true.")
        return 0

    from .engine.book import load_book
    from .engine.deckmodel import load_deck_model
    from .stats.prior import load_prior
    from .synergy.measure import measure
    from .synergy.tags import load_tags
    load_format(args.fmt)
    tags = load_tags(code)
    if tags is None:
        print(f"Tag mancanti: esegui prima python -m draftbot tag-set {code}")
        return 1
    model = load_deck_model(args.fmt)
    prior = load_prior(args.fmt)
    book = load_book(con, code, args.fmt, prior=prior, half_life=prior.half_life if prior else None)
    cutoff = args.cutoff
    if not cutoff:
        days = [r[0] for r in con.execute(
            "SELECT DISTINCT day FROM stat_decks WHERE set_code=? AND format=? ORDER BY day", (code, args.fmt))]
        if not days:
            print(f"Nessun game data per {code} {args.fmt}: le sinergie non si possono misurare.")
            return 1
        cutoff = days[int(len(days) * 0.6)]
    sm = measure(model, book, tags, code, args.fmt, cutoff)
    path = sm.save()
    print(f"Sinergie {code} {args.fmt} (stima fino al {cutoff}, verifica dopo); tag rivisti: "
          f"{'si' if tags.reviewed else 'no'}")
    print(f"{'tema':<24} {'tipo':<12} {'prima':>8} {'+-':>6} {'dopo':>8} {'mazzi':>7}")
    for d in sm.details:
        mark = " *" if d["theme"] in sm.effects else ""
        print(f"{d['theme']:<24} {d['kind']:<12} {d['coef'] * 100:+8.2f} {d['se'] * 100:6.2f} "
              f"{d['coef_late'] * 100:+8.2f} {d['n_decks_with']:7d}{mark}")
    print(f"(* = tenuti) pendenza fuori campione: {sm.oos_slope:.2f} +- {sm.oos_slope_se:.2f} "
          f"(gli effetti si usano moltiplicati per questa calibrazione)")
    print(f"Scritto: {path}")
    print(ATTRIBUTION)
    return 0


def run_connections(con, args: argparse.Namespace) -> int:
    from .synergy import connections as cx
    codes = [load_set(c).code for c in args.codes]
    if args.fit_prior:
        frames = []
        for c in codes:
            df, notes = cx.measure_payoffs(c, as_of=args.as_of)
            print("; ".join(notes))
            frames.append(df)
        print(f"Scritto: {cx.fit_prior(frames, codes)}")
        for k, v in cx.load_kind_prior().get("kind_slope_iwd", {}).items():
            print(f"  {k:<14} {v * 100:+.2f} punti di IWD per enabler")
        return 0
    for c in codes:
        conn = cx.build_connections(con, c, as_of=args.as_of)
        path = conn.save()
        print(f"Connessioni {c}: " + "; ".join(conn.notes))
        print(f"  carte con qualita' per coppia: {len(conn.pair_dev)}; payoff: {len(conn.payoffs)}")
        best = sorted(((x.slope, p, x) for p, xs in conn.payoffs.items() for x in xs), reverse=True)[:args.show]
        for s, p, x in best:
            print(f"  {p:<42} {x.theme:<18} {s * 100:+.2f} punti per enabler (enabler medi {x.e0:.1f}, "
                  f"{'misurato' if x.measured else 'dal prior'})")
        tops = sorted(((max(d.values()) - min(d.values()), n, d) for n, d in conn.pair_dev.items() if len(d) > 1),
                      reverse=True)[:5]
        for _, n, d in tops:
            hi, lo = max(d, key=d.get), min(d, key=d.get)
            print(f"  {n:<42} meglio in {hi} ({d[hi] * 100:+.1f}), peggio in {lo} ({d[lo] * 100:+.1f})")
        print(f"Scritto: {path}")
    print(ATTRIBUTION)
    return 0


def run_draftfit(con, args: argparse.Namespace) -> int:
    from .synergy import draftfit as dfit
    codes = [load_set(c).code for c in args.codes]
    if args.fit_prior:
        path = dfit.fit_prior(con, codes)
        d = dfit.load_prior()
        print(f"Scritto: {path}")
        print("  coefficienti: " + ", ".join(f"{k} {v:+.4f}" for k, v in d["coef"].items())
              + f"; correlazione con i game data {d['corr_fit']:+.2f}")
        for s, x in d["per_set"].items():
            print(f"  {s}: celle {x['cells']}, correlazione md {x['corr_md']:+.2f}, pk {x['corr_pk']:+.2f}")
        print(ATTRIBUTION)
        return 0
    for c in codes:
        pdv, notes = dfit.draft_pair_dev(con, c)
        print(f"{c}: " + "; ".join(notes))
        hand = dfit.load_archetypes(c)
        names = args.card or [n for _, n in sorted(((max(d.values()) - min(d.values()), n)
                                                     for n, d in pdv.items() if len(d) > 1), reverse=True)[:args.show]]
        for n in names:
            d = pdv.get(n)
            if not d:
                print(f"  {n:<40} nessun dato")
                continue
            row = "  ".join(f"{p} {v * 100:+.1f}" for p, v in sorted(d.items(), key=lambda kv: -kv[1]))
            note = (hand or {}).get("cards", {}).get(n, {}).get("note", "")
            print(f"  {n:<40} {row}" + (f"   ({note})" if note else ""))
    print(ATTRIBUTION)
    return 0
