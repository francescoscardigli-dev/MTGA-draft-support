"""Fase 21: copie multiple. Quanto vale la seconda (e terza) copia di una carta rispetto alla prima?

Proposta dell'utente (2026-12-01): ci sono carte che si vogliono in piu' copie e altre di cui ne basta una; il motore
oggi conta ogni copia come la prima.

Dati: game data pubblici 17Lands, che per ogni mazzo hanno le copie giocate (``deck_``) e quelle rimaste fuori
(``sideboard_``). Due misure:

1. **scelte dei giocatori**: tra i mazzi che possiedono almeno 2 copie di una carta, quota che ne gioca almeno una e
   quota che le gioca entrambe; per famiglia di carte, per tutti e per i giocatori forti;
2. **valore**: residuo del mazzo (win rate reale meno quella prevista dal valutatore di mazzo, al netto del livello
   del giocatore; il valutatore conta ogni copia con la sua qualita') regredito, per famiglia, sul numero di prime
   copie e sul numero di copie in piu'. ``extra - prima`` dice quanto una copia in piu' vale meno (o piu') di una
   prima copia della stessa famiglia, oltre a quanto gia' dice la qualita' della carta.

Famiglie (testo Oracle e tipo, nessun dato di set nel codice), in quest'ordine di priorita': leggendaria (permanente
non terra), contromagia, morso/lotta, rimozione, supporto (equip./aure), creatura costo <= 2, creatura 3-4,
creatura 5+, altra magia. Misura nel campione (qualita' e valutatore stimati sugli stessi dati).

Uso: python -m draftbot.engine.copycheck FRA HOB MSH ... [--formats premier pick_two] [--out file.csv]
"""

from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

from .. import db
from ..config import load_set
from ..stats.prior import load_prior
from .book import load_book
from .creaturecheck import wls
from .deckmodel import (CardArrays, canonical_names, deck_matrix_features, fit_deck_model, game_data_path)
from .interaction import is_counter

FAMILIES = ("legend", "counter", "bite", "removal", "support", "crea_le2", "crea_34", "crea_5p", "spell")
HIGH = 0.58


def family(card, type_line: str, text: str) -> str:
    tl = type_line or ""
    if "Legendary" in tl and not card.is_land:
        return "legend"
    if is_counter(text or ""):
        return "counter"
    if card.needs == "bite":
        return "bite"
    if card.interaction:
        return "removal"
    if card.needs == "support":
        return "support"
    if card.is_creature:
        return "crea_le2" if card.mv <= 2 else ("crea_34" if card.mv <= 4 else "crea_5p")
    return "spell"


def load_deck_sb(set_code: str, fmt: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Mazzo e sideboard per (draft_id, build_index), con le informazioni del mazzo (come ``load_decks``)."""
    path = game_data_path(set_code, fmt)
    h = pd.read_csv(path, nrows=0).columns
    cards = [c[5:] for c in h if c.startswith("deck_")]
    meta = ["draft_id", "build_index", "game_time", "main_colors", "splash_colors", "won", "user_game_win_rate_bucket"]
    cols = [f"deck_{c}" for c in cards] + [f"sideboard_{c}" for c in cards]
    df = pd.read_csv(path, usecols=meta + cols, dtype={**{c: np.int8 for c in cols}, **{m: str for m in meta}})
    df["won"] = df["won"].str.lower().eq("true")
    g = df.groupby(["draft_id", "build_index"], sort=False)
    names = canonical_names(set_code, cards)
    deck = g[[f"deck_{c}" for c in cards]].first()
    sb = g[[f"sideboard_{c}" for c in cards]].first()
    deck.columns, sb.columns = names, names
    deck = deck.T.groupby(level=0).sum().T
    sb = sb.T.groupby(level=0).sum().T
    info = g.agg(games=("won", "size"), wins=("won", "sum"), colors=("main_colors", "first"),
                 splash=("splash_colors", "first"), player=("user_game_win_rate_bucket", "first"))
    info["player"] = pd.to_numeric(info["player"], errors="coerce")
    return deck, sb, info


def collect(set_code: str, fmt: str, log=print) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(mazzi: residuo e conteggi per famiglia; scelte: possedute/giocate per carta e fascia di giocatore)."""
    con = db.connect()
    code = load_set(set_code).code
    book = load_book(con, code, fmt, prior=load_prior(fmt))
    model = fit_deck_model(con, {code: book}, fmt)
    deck, sb, info = load_deck_sb(code, fmt)
    names = list(deck.columns)
    meta = {n: (t, o) for n, t, o in con.execute(
        "SELECT name, type_line, oracle_text FROM cards WHERE set_code=?", (code,))}
    fam = np.array([family(book.get(n), *meta.get(n, ("", ""))) if book.get(n) and not book.get(n).is_land
                    else "" for n in names])
    ca = CardArrays.from_book(names, book)
    D = deck.to_numpy().astype(float)
    S = sb.to_numpy().astype(float)
    F = deck_matrix_features(D, ca, info["colors"], info["splash"], book)
    pl = info["player"].fillna(info["player"].mean()).to_numpy()
    pred = model.intercept + sum(model.coef.get(k, 0.0) * F[k].to_numpy() for k in model.coef) + model.control_coef * pl
    y = (info["wins"] / info["games"]).to_numpy()
    out = pd.DataFrame({"set": code, "fmt": fmt, "games": info["games"].to_numpy(), "resid": y - pred,
                        "spells": D[:, ca.spell].sum(1)})
    for f in FAMILIES:
        m = fam == f
        sub = D[:, m]
        out[f"{f}_1"] = (sub >= 1).sum(1)
        out[f"{f}_x"] = np.clip(sub - 1, 0, None).sum(1)
    out = out[(out.spells >= 20) & (out.spells <= 26)].reset_index(drop=True)
    # scelte: per carta, mazzi che ne possiedono >= 2 copie
    own = D + S
    rows = []
    strong = (info["player"] >= HIGH).to_numpy()
    for j, n in enumerate(names):
        if not fam[j]:
            continue
        o2 = own[:, j] >= 2
        if not o2.any():
            continue
        for tier, sel in (("tutti", np.ones(len(D), bool)), ("forti", strong)):
            k = o2 & sel
            if k.sum() == 0:
                continue
            rows.append(dict(set=code, fmt=fmt, card=n, family=fam[j], rarity=book.get(n).rarity, tier=tier,
                             q=book.get(n).q, own2=int(k.sum()), play1=int((D[k, j] >= 1).sum()),
                             play2=int((D[k, j] >= 2).sum())))
    log(f"{code} {fmt}: {len(out)} mazzi, {int(out.games.sum())} partite")
    return out, pd.DataFrame(rows)


def value_table(df: pd.DataFrame) -> pd.DataFrame:
    cols = [f"{f}_1" for f in FAMILIES] + [f"{f}_x" for f in FAMILIES]
    X = [df[c].to_numpy(float) for c in cols]
    for s in sorted(df.set.unique())[1:]:
        X.append((df.set == s).to_numpy(float))
    for f in sorted(df.fmt.unique())[1:]:
        X.append((df.fmt == f).to_numpy(float))
    Xm = np.column_stack(X)
    y, w = df.resid.to_numpy(), df.games.to_numpy(float)
    Xc = np.column_stack([np.ones(len(Xm)), Xm])
    XtW = Xc.T * w
    A = np.linalg.pinv(XtW @ Xc)
    b = A @ (XtW @ y)
    e = y - Xc @ b
    V = A @ ((Xc.T * (w * e) ** 2) @ Xc) @ A
    k = len(FAMILIES)
    rows = []
    for i, f in enumerate(FAMILIES):
        c = np.zeros(len(b)); c[1 + k + i], c[1 + i] = 1, -1
        rows.append(dict(family=f, n_extra=int((df[f"{f}_x"] > 0).sum()), first=b[1 + i], first_se=np.sqrt(V[1 + i, 1 + i]),
                         extra=b[1 + k + i], extra_se=np.sqrt(V[1 + k + i, 1 + k + i]),
                         diff=float(c @ b), diff_se=float(np.sqrt(c @ V @ c))))
    return pd.DataFrame(rows)


def report(decks: pd.DataFrame, choices: pd.DataFrame) -> str:
    L = ["# Fase 21: copie multiple", ""]
    L.append(f"Mazzi: {len(decks)}, partite: {int(decks.games.sum())}; set: {', '.join(sorted(decks.set.unique()))}")
    L.append("")
    L.append("## 1. Scelte dei giocatori: chi possiede almeno 2 copie, quante ne gioca")
    L.append("| famiglia | casi (tutti) | gioca >= 1 | gioca 2 | casi (forti) | gioca >= 1 | gioca 2 | 2 su >= 1 (forti) |")
    L.append("|---|---|---|---|---|---|---|---|")
    for f in FAMILIES:
        a = choices[(choices.family == f) & (choices.tier == "tutti")]
        s = choices[(choices.family == f) & (choices.tier == "forti")]
        if not len(a):
            continue
        r = lambda d, c: d[c].sum() / max(d.own2.sum(), 1)
        L.append(f"| {f} | {a.own2.sum()} | {r(a, 'play1'):.0%} | {r(a, 'play2'):.0%} | {s.own2.sum()} | "
                 f"{r(s, 'play1'):.0%} | {r(s, 'play2'):.0%} | {s.play2.sum() / max(s.play1.sum(), 1):.0%} |")
    L.append("")
    L.append("Per rarita' (forti): " + "; ".join(
        f"{rr}: gioca 2 {g.play2.sum() / max(g.play1.sum(), 1):.0%} di chi ne gioca una"
        for rr, g in choices[choices.tier == "forti"].groupby("rarity")))
    L.append("")
    L.append("## 2. Valore (punti di win rate oltre la qualita'; +- errore standard robusto)")
    L.append("| famiglia | mazzi con copie in piu' | prima copia | +- | copia in piu' | +- | in piu' - prima | +- |")
    L.append("|---|---|---|---|---|---|---|---|")
    for lab, sub in [("tutti", decks)] + [(f, decks[decks.fmt == f]) for f in sorted(decks.fmt.unique())]:
        t = value_table(sub)
        L.append(f"| **{lab}** | | | | | | | |")
        for _, r in t.iterrows():
            L.append(f"| {r.family} | {r.n_extra} | {100 * r['first']:+.2f} | {100 * r.first_se:.2f} | "
                     f"{100 * r.extra:+.2f} | {100 * r.extra_se:.2f} | {100 * r['diff']:+.2f} | {100 * r.diff_se:.2f} |")
    L.append("")
    L.append("## 3. Per set: copia in piu' - prima copia, leggendarie e contromagie (punti)")
    for s in sorted(decks.set.unique()):
        t = value_table(decks[decks.set == s]).set_index("family")
        L.append(f"- {s}: " + "; ".join(f"{f} {100 * t.loc[f, 'diff']:+.2f} +- {100 * t.loc[f, 'diff_se']:.2f}"
                                         for f in ("legend", "counter", "removal", "crea_le2")))
    L.append("")
    L.append("## 4. Carte con piu' casi (forti, almeno 300 mazzi con 2 copie): quota che gioca la seconda")
    g = (choices[choices.tier == "forti"].groupby(["set", "card", "family"])
         .agg(own2=("own2", "sum"), play1=("play1", "sum"), play2=("play2", "sum"), q=("q", "first")).reset_index())
    g = g[g.own2 >= 300]
    g["r"] = g.play2 / g.play1.clip(lower=1)
    for lab, part in (("meno giocate in 2 copie", g.sort_values("r").head(12)),
                      ("piu' giocate in 2 copie", g.sort_values("r").tail(8))):
        L.append(f"{lab}:")
        for _, r in part.iterrows():
            L.append(f"- {r.set} {r.card} ({r.family}, qualita' {100 * r.q:+.1f}): {r.r:.0%} ({r.play2}/{r.play1})")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sets", nargs="*")
    ap.add_argument("--formats", nargs="+", default=["premier", "pick_two"])
    ap.add_argument("--out", default=None, help="prefisso dei file CSV salvati (mazzi e scelte)")
    ap.add_argument("--load", nargs="*", default=[], help="prefissi di CSV gia' salvati da aggiungere")
    a = ap.parse_args(argv)
    dk, ch = [], []
    for s in a.sets:
        for f in a.formats:
            try:
                d, c = collect(s, f, log=lambda m: print(m, file=sys.stderr, flush=True))
            except (FileNotFoundError, ValueError, KeyError) as e:
                print(f"{s} {f}: saltato ({e})", file=sys.stderr)
                continue
            dk.append(d); ch.append(c)
            if a.out:
                pd.concat(dk).to_csv(f"{a.out}_decks.csv", index=False)
                pd.concat(ch).to_csv(f"{a.out}_choices.csv", index=False)
    for p in a.load:
        dk.append(pd.read_csv(f"{p}_decks.csv")); ch.append(pd.read_csv(f"{p}_choices.csv"))
    print(report(pd.concat(dk, ignore_index=True), pd.concat(ch, ignore_index=True)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
