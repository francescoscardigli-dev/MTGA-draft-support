"""Fase 19: lo splash nel costruttore di mazzi. Il tool ne propone meno dei giocatori: chi ha ragione?

Senza dati futuri: qualita' delle carte e valutatore di mazzo stimati fino al taglio (fine delle prime 2
settimane del formato); verifica sui draft successivi dei giocatori forti, pool finale (draft data) unito alla
prima build giocata (game data). Solo mazzi reali con 2 colori principali.

Per ogni draft:
- **margine**: punteggio della nostra migliore build con splash meno quella senza splash, con gli stessi due
  colori principali del giocatore (stesso pool, stesso valutatore). Positivo = il costruttore farebbe splash;
- **residuo del mazzo reale**: win rate reale (al netto del livello del giocatore) meno quella prevista dal
  valutatore per il mazzo reale. Se i mazzi reali con splash hanno residui piu' alti di quelli senza, il
  valutatore fa pagare troppo lo splash (e il costruttore e' troppo prudente); se piu' bassi, troppo poco;
- carte splashate dal giocatore (numero, qualita', rimozioni).

Uso: python -m draftbot.engine.splashcheck FRA premier --prior-sets HOB MSH [--drafts 1000]
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

from .. import db
from ..config import load_set
from ..stats.prior import fit, load_prior, tables_for
from .backtest import _cards, read_drafts
from .book import load_book
from .build import Builder
from .deckmodel import CardArrays, deck_matrix_features, fit_deck_model, load_decks

SKIP_DAYS = 14


def _norm(s) -> str:
    s = s if isinstance(s, str) else ""
    return "".join(c for c in "WUBRG" if c in s)


def cutoff_for(set_code: str, fmt: str) -> str:
    from .backtest import draft_data_path
    first = pd.read_csv(draft_data_path(set_code, fmt), usecols=["draft_time"])["draft_time"].astype(str).str[:10].min()
    return (date.fromisoformat(first) + timedelta(days=SKIP_DAYS - 1)).isoformat()


def collect(set_code: str, fmt: str, prior_sets: list[str], n_drafts: int = 1500, log=print) -> pd.DataFrame:
    con = db.connect()
    code = load_set(set_code).code
    cutoff = cutoff_for(code, fmt)
    since = (date.fromisoformat(cutoff) + timedelta(days=1)).isoformat()
    saved = load_prior(fmt)
    prior = fit(tables_for(con, [load_set(x).code for x in prior_sets], fmt), fmt)
    prior.half_life = saved.half_life if saved else None
    book = load_book(con, code, fmt, prior=prior, as_of=cutoff, half_life=prior.half_life)
    model = fit_deck_model(con, {code: book}, fmt, as_of=cutoff)
    log(f"{code} {fmt}: modelli fino al {cutoff} ({model.n_decks} mazzi); verifica dal {since}")
    deck, info = load_decks(code, fmt)
    ids = info.index.get_level_values(0)
    builds = info.index.get_level_values(1).astype(str)
    first = {did: i for i, (did, b) in enumerate(zip(ids, builds)) if b == "0"}
    drafts = [d for d in read_drafts(code, fmt, since=since, tiers=("high",), max_drafts=n_drafts * 2, seed=19)
              if d.draft_id in first][:n_drafts]
    ca = CardArrays.from_book(list(deck.columns), book)
    builder = Builder(book, model)
    base = model.intercept + model.control_coef * builder.player_wr
    rows = []
    for k, d in enumerate(drafts):
        i = first[d.draft_id]
        row = info.iloc[i]
        main, spl = _norm(row["colors"]), _norm(row["splash"])
        if len(main) != 2:
            continue
        pool = _cards(book, d.final_pool())
        plain = builder.build(pool, main, "")
        if plain is None:
            continue
        best_s = None
        for x in "WUBRG":
            if x in main:
                continue
            b = builder.build(pool, main, x)
            if b is not None and b.splash and (best_s is None or b.score > best_s.score):
                best_s = b
        counts = deck.iloc[i]
        F = deck_matrix_features(counts.to_numpy()[None, :], ca, pd.Series([row["colors"]]), pd.Series([row["splash"]]),
                                 book).iloc[0].to_dict()
        real_pred = base + model.score(F)
        player = row["player"] if row["player"] == row["player"] else builder.player_wr
        actual = row["wins"] / row["games"] - model.control_coef * (player - builder.player_wr)
        sp_cards = [book.get(n) for n, c in counts.items() if c > 0 and book.get(n) and not book.get(n).is_land
                    and not book.get(n).castable_in(main)]
        rows.append(dict(
            draft_id=d.draft_id, games=row["games"], main=main, real_splash=bool(spl),
            real_n_splash=len(sp_cards), real_splash_q=max([c.q for c in sp_cards], default=np.nan),
            real_splash_inter=sum(c.interaction for c in sp_cards),
            margin=(best_s.score - plain.score) if best_s is not None else np.nan,
            our_splash_n=len([c for c in best_s.spells if not c.castable_in(main)]) if best_s is not None else 0,
            our_splash_q=max([c.q for c in best_s.spells if not c.castable_in(main)], default=np.nan) if best_s else np.nan,
            resid=actual - real_pred, real_score=model.score(F), plain_score=plain.score))
        if (k + 1) % 250 == 0:
            log(f"  {k + 1} draft")
    df = pd.DataFrame(rows)
    df.attrs.update(set=code, fmt=fmt, cutoff=cutoff, since=since)
    return df


def _wmean(x, w):
    """Media pesata per partite; errore standard binomiale (circa 0,25 / partite), come in buildcheck."""
    w = np.asarray(w, float)
    return float(np.average(x, weights=w)), float(np.sqrt(0.25 / w.sum()))


def report(df: pd.DataFrame) -> str:
    a = df.attrs
    L = [f"# Splash: {a['set']} {a['fmt']} (modelli fino al {a['cutoff']}, verifica dal {a['since']})", ""]
    n = len(df)
    real = df.real_splash
    ours = df.margin > 0
    L.append(f"draft con mazzo reale a 2 colori principali: {n}")
    L.append(f"splash: giocatori {real.mean():.0%}, costruttore (stessi colori principali) {ours.mean():.0%}")
    ct = pd.crosstab(real.map({True: "giocatore splash", False: "giocatore no"}),
                     ours.map({True: "noi splash", False: "noi no"}))
    L.append("\n" + ct.to_string() + "\n")

    L.append("## 1. Il valutatore stima bene i mazzi con splash? (residuo = reale - previsto, punti)")
    for lab, m in (("mazzi reali senza splash", ~real), ("mazzi reali con splash", real),
                   ("  splash di 1 carta", real & (df.real_n_splash == 1)),
                   ("  splash di 2 carte", real & (df.real_n_splash == 2)),
                   ("  splash di 3+ carte", real & (df.real_n_splash >= 3)),
                   ("  splash con almeno una rimozione", real & (df.real_splash_inter > 0))):
        g = df[m]
        if len(g) < 20:
            continue
        mu, se = _wmean(g.resid, g.games)
        L.append(f"{lab:<36} n {len(g):>5}  residuo {100 * mu:+.2f} +- {100 * se:.2f}")
    g1, g0 = df[real], df[~real]
    m1, s1 = _wmean(g1.resid, g1.games)
    m0, s0 = _wmean(g0.resid, g0.games)
    L.append(f"differenza con splash - senza: {100 * (m1 - m0):+.2f} +- {100 * np.hypot(s1, s0):.2f} punti")
    L.append("(positiva = il valutatore fa pagare troppo lo splash)\n")

    L.append("## 2. Quando il giocatore fa splash e il costruttore no: quanto e' netta la scelta?")
    g = df[real & ~ours & df.margin.notna()]
    if len(g):
        q = np.percentile(g.margin * 100, [10, 25, 50, 75, 90])
        L.append(f"n {len(g)}; margine (splash - senza) in punti: p10 {q[0]:+.2f}, p25 {q[1]:+.2f}, mediana {q[2]:+.2f}, "
                 f"p75 {q[3]:+.2f}, p90 {q[4]:+.2f}")
        L.append(f"scelte quasi alla pari (margine sopra -0,5 punti): {(g.margin > -0.005).mean():.0%}")
        mu, se = _wmean(g.resid, g.games)
        L.append(f"residuo del loro mazzo con splash: {100 * mu:+.2f} +- {100 * se:.2f} punti")
    L.append("")
    L.append("## 3. Che splash fanno i giocatori e che splash proporrebbe il costruttore")
    if real.any():
        L.append(f"giocatori: carte splashate in media {df[real].real_n_splash.mean():.1f}; qualita' della migliore "
                 f"{100 * df[real].real_splash_q.median():+.1f} punti (mediana); con rimozioni "
                 f"{(df[real].real_splash_inter > 0).mean():.0%}")
    if ours.any():
        L.append(f"costruttore: carte splashate in media {df[ours].our_splash_n.mean():.1f}; qualita' della migliore "
                 f"{100 * df[ours].our_splash_q.median():+.1f} punti (mediana)")
    # residuo per fascia di margine: se il valutatore fosse giusto, splash e no-splash rendono uguale per ogni margine
    L.append("\n## 4. Residuo per margine (splash del giocatore contro no-splash, a parita' di margine)")
    df = df[df.margin.notna()].copy()
    df["mb"] = pd.cut(df.margin * 100, [-np.inf, -2, -1, -0.5, 0, 0.5, np.inf],
                      labels=["< -2", "-2..-1", "-1..-0,5", "-0,5..0", "0..0,5", "> 0,5"])
    L.append(f"{'margine':<10} {'n splash':>8} {'residuo splash':>15} {'n no':>6} {'residuo no':>11}")
    for b in df.mb.cat.categories:
        s, o = df[(df.mb == b) & df.real_splash], df[(df.mb == b) & ~df.real_splash]
        if len(s) < 15 or len(o) < 15:
            continue
        ms, ss = _wmean(s.resid, s.games)
        mo, so = _wmean(o.resid, o.games)
        L.append(f"{b:<10} {len(s):>8} {100 * ms:>+9.2f}+-{100 * ss:.2f} {len(o):>6} {100 * mo:>+6.2f}+-{100 * so:.2f}")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("set_code")
    ap.add_argument("fmt")
    ap.add_argument("--prior-sets", nargs="+", required=True,
                    help="set da cui stimare il prior (Fase 19: gli altri tra FRA, HOB, MSH; per EOE tutti e tre)")
    ap.add_argument("--drafts", type=int, default=1500)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    from ..paths import data_dir
    cache = data_dir() / f"splash_{a.set_code}_{a.fmt}_{a.drafts}_v19.pkl"
    if cache.is_file():
        df = pd.read_pickle(cache)
    else:
        df = collect(a.set_code, a.fmt, a.prior_sets, a.drafts)
        df.to_pickle(cache)
    txt = report(df)
    print(txt)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(txt + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
