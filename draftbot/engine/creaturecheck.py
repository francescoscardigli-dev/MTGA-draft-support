"""Fase 20: le carte che hanno bisogno di una propria creatura valgono meno nei mazzi con poche creature?

Domanda nata dal draft dell'utente del 2026-11-30 (TRK Pick Two): il costruttore ha messo 3 Common Goal ("una o due
creature che controlli infliggono danno pari alla loro forza") in un mazzo con 12 creature. Il valutatore di mazzo
non sa che una carta del genere senza creature non fa niente.

Gruppi di carte (testo Oracle, solo magie non creatura, nessun dato di set nel codice):
- **morso/lotta** (``BITE``): "creature(s) you control deal(s) damage equal to its/their power", "fights";
- **supporto** (``SUPPORT``): equipaggiamenti, aure sulle proprie creature, "target creature you control gets +";
- **rimozione di controllo**: le altre carte di interazione (Fase 13) non creatura: non dipendono dalle creature e
  servono da confronto (se anche loro "valgono di piu'" con tante creature, l'effetto non e' della dipendenza).

Per ogni mazzo dei game data 17Lands (Premier e Pick Two, tutti i giocatori): residuo = win rate reale meno quella
prevista dal valutatore di mazzo (qualita' delle carte, curva, terre, interazione...) al netto del livello del
giocatore. Regressione pesata per partite del residuo su numero di carte di ciascun gruppo, numero di creature
(centrato) e le interazioni gruppo x creature. Il coefficiente "morso x creature" dice quanti punti guadagna ogni
carta di morso per ogni creatura in piu' nel mazzo; quello della rimozione di controllo fa da placebo.

Misura nel campione (qualita' e valutatore stimati sugli stessi dati): basta per decidere se l'effetto esiste;
prima di entrare nel punteggio servono le verifiche senza dati futuri.

Uso: python -m draftbot.engine.creaturecheck FRA HOB MSH EOE OM1 ... [--out docs/phase20_data.csv]
"""

from __future__ import annotations

import argparse
import re
import sys

import numpy as np
import pandas as pd

from .. import db
from ..config import load_set
from ..stats.prior import load_prior
from .book import load_book
from .deckmodel import CardArrays, deck_matrix_features, fit_deck_model, load_decks

from .dependency import needs_creature

GROUPS = ("bite", "support", "ctl")
BINS = ((0, 12), (13, 14), (15, 16), (17, 40))


def classify(con, code: str, book) -> dict[str, str]:
    """Nome -> gruppo ('bite', 'support', 'ctl') per le magie non creatura; le altre carte non compaiono."""
    out = {}
    for name, text, tl, cr, land in con.execute(
            "SELECT name, oracle_text, type_line, is_creature, is_land FROM cards WHERE set_code=?", (code,)):
        g = needs_creature(text, tl, bool(cr), bool(land))
        if g:
            out[name] = g
        elif not cr and not land and book.get(name) is not None and book.get(name).interaction:
            out[name] = "ctl"
    return out


def collect(set_code: str, fmt: str, log=print) -> pd.DataFrame:
    con = db.connect()
    code = load_set(set_code).code
    book = load_book(con, code, fmt, prior=load_prior(fmt))
    model = fit_deck_model(con, {code: book}, fmt)
    deck, info = load_decks(code, fmt)
    ca = CardArrays.from_book(list(deck.columns), book)
    D = deck.to_numpy().astype(float)
    F = deck_matrix_features(D, ca, info["colors"], info["splash"], book)
    pred = model.intercept + sum(model.coef.get(k, 0.0) * F[k].to_numpy() for k in model.coef)
    pl = info["player"].fillna(info["player"].mean()).to_numpy()
    pred = pred + model.control_coef * pl
    y = (info["wins"] / info["games"]).to_numpy()
    groups = classify(con, code, book)
    crea = np.array([bool(book.get(n) and book.get(n).is_creature and not book.get(n).is_land) for n in deck.columns])
    df = pd.DataFrame({"set": code, "fmt": fmt, "games": info["games"].to_numpy(), "resid": y - pred,
                       "crea": D[:, crea].sum(1), "spells": D[:, ca.spell].sum(1)})
    for g in GROUPS:
        m = np.array([groups.get(n) == g for n in deck.columns])
        df[g] = D[:, m].sum(1) if m.any() else 0.0
    df = df[(df.spells >= 20) & (df.spells <= 26)].reset_index(drop=True)   # mazzi da 40 normali
    names = {g: sorted(n for n, x in groups.items() if x == g) for g in ("bite", "support")}
    log(f"{code} {fmt}: {len(df)} mazzi, {int(df.games.sum())} partite; morso: {', '.join(names['bite']) or '-'}; "
        f"supporto: {len(names['support'])} carte")
    df.attrs["names"] = names
    return df


def wls(X: np.ndarray, y: np.ndarray, w: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Minimi quadrati pesati con errori standard robusti (sandwich HC0, pesi = partite)."""
    X = np.column_stack([np.ones(len(X)), X])
    XtW = X.T * w
    A = np.linalg.pinv(XtW @ X)
    b = A @ (XtW @ y)
    e = y - X @ b
    meat = (X.T * (w * e) ** 2) @ X
    V = A @ meat @ A
    return b[1:], np.sqrt(np.diag(V))[1:]


def slopes(sub: pd.DataFrame, mu: float):
    """(morso - ctl, se, supporto - ctl, se): differenza delle pendenze per creatura, per carta."""
    if len(sub) < 500:
        return None
    cc = sub.crea.to_numpy() - mu
    cols = [sub[g].to_numpy() for g in GROUPS] + [sub[g].to_numpy() * cc for g in GROUPS] + [cc]
    for s in sorted(sub.set.unique())[1:]:
        cols.append((sub.set == s).to_numpy(float))
    for f in sorted(sub.fmt.unique())[1:]:
        cols.append((sub.fmt == f).to_numpy(float))
    X = np.column_stack(cols)
    y, w = sub.resid.to_numpy(), sub.games.to_numpy(float)
    Xc = np.column_stack([np.ones(len(X)), X])
    XtW = Xc.T * w
    A = np.linalg.pinv(XtW @ Xc)
    b = A @ (XtW @ y)
    e = y - Xc @ b
    V = A @ ((Xc.T * (w * e) ** 2) @ Xc) @ A
    def diff(i, j):
        c = np.zeros(len(b)); c[1 + i], c[1 + j] = 1, -1
        return float(c @ b), float(np.sqrt(c @ V @ c))
    d1, s1 = diff(3, 5)
    d2, s2 = diff(4, 5)
    return d1, s1, d2, s2


def report(df: pd.DataFrame, sets_names: dict[str, dict]) -> str:
    L = ["# Fase 20: carte che hanno bisogno di una propria creatura", ""]
    mu = float(np.average(df.crea, weights=df.games))
    L.append(f"Mazzi: {len(df)}, partite: {int(df.games.sum())}; creature per mazzo: media {mu:.1f}, "
             f"quartili {df.crea.quantile(.25):.0f} / {df.crea.median():.0f} / {df.crea.quantile(.75):.0f}")
    L.append("Mazzi con almeno una carta di morso: " + f"{(df.bite > 0).sum()} ({(df.bite > 0).mean():.0%})")
    L.append("")
    L.append("## 1. Regressione del residuo (punti di win rate; +- errore standard robusto)")
    L.append("Per carta nel mazzo, a creature medie, e variazione per ogni creatura in piu'.")
    L.append("")
    for lab, sub in [("tutti", df)] + [(f, df[df.fmt == f]) for f in sorted(df.fmt.unique())]:
        cc = sub.crea.to_numpy() - mu
        cols = [sub[g].to_numpy() for g in GROUPS] + [sub[g].to_numpy() * cc for g in GROUPS] + [cc]
        # effetti fissi per set: residuo medio per set (dovrebbe essere ~0, ma costa poco)
        sets = sorted(sub.set.unique())
        for s in sets[1:]:
            cols.append((sub.set == s).to_numpy(float))
        b, se = wls(np.column_stack(cols), sub.resid.to_numpy(), sub.games.to_numpy(float))
        L.append(f"### {lab} ({len(sub)} mazzi)")
        L.append("| gruppo | per carta | +- | per carta, per creatura in piu' | +- |")
        L.append("|---|---|---|---|---|")
        for i, g in enumerate(GROUPS):
            L.append(f"| {g} | {100 * b[i]:+.2f} | {100 * se[i]:.2f} | {100 * b[3 + i]:+.3f} | {100 * se[3 + i]:.3f} |")
        L.append(f"| (creature, per creatura) | {100 * b[6]:+.3f} | {100 * se[6]:.3f} | | |")
        d = b[3] - b[5]
        L.append(f"\nMorso meno rimozione di controllo, per creatura: {100 * d:+.3f} punti per carta.")
        L.append("")
    L.append("## 2. Per fasce di creature: valore di una carta (punti di residuo, regressione per fascia)")
    L.append("| creature | mazzi | con morso | morso | +- | supporto | +- | rimozione di controllo | +- |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for lo, hi in BINS:
        sub = df[(df.crea >= lo) & (df.crea <= hi)]
        if len(sub) < 200:
            continue
        cols = [sub[g].to_numpy() for g in GROUPS] + [sub.crea.to_numpy() - sub.crea.mean()]
        for s in sorted(sub.set.unique())[1:]:
            cols.append((sub.set == s).to_numpy(float))
        b, se = wls(np.column_stack(cols), sub.resid.to_numpy(), sub.games.to_numpy(float))
        L.append(f"| {lo}-{hi if hi < 40 else '+'} | {len(sub)} | {(sub.bite > 0).sum()} | {100 * b[0]:+.2f} | "
                 f"{100 * se[0]:.2f} | {100 * b[1]:+.2f} | {100 * se[1]:.2f} | {100 * b[2]:+.2f} | {100 * se[2]:.2f} |")
    L.append("")
    L.append("## 3. Per set: pendenza per creatura (punti per carta) e confronto con gli altri set")
    L.append("Morso e supporto meno rimozione di controllo, stimati sul set da solo e sugli altri set (stima fuori set).")
    L.append("| set | mazzi | con morso | morso - ctl (set) | +- | (altri set) | supporto - ctl (set) | +- | (altri set) |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for s in sorted(df.set.unique()):
        a, o = slopes(df[df.set == s], mu), slopes(df[df.set != s], mu)
        if a is None or o is None:
            continue
        L.append(f"| {s} | {(df.set == s).sum()} | {(df[df.set == s].bite > 0).sum()} | {100 * a[0]:+.3f} | "
                 f"{100 * a[1]:.3f} | {100 * o[0]:+.3f} | {100 * a[2]:+.3f} | {100 * a[3]:.3f} | {100 * o[2]:+.3f} |")
    L.append("")
    L.append("## 4. Carte di morso trovate")
    if not sets_names:
        L.append("(mazzi caricati da file: l'elenco e' nelle righe di avanzamento di ogni set)")
    for k, v in sets_names.items():
        L.append(f"- {k}: {', '.join(v['bite']) or '-'}")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sets", nargs="*")
    ap.add_argument("--formats", nargs="+", default=["premier", "pick_two"])
    ap.add_argument("--out", default=None, help="salva i mazzi (CSV) per altre analisi")
    ap.add_argument("--load", default=None, help="riusa i mazzi salvati con --out (i set indicati si aggiungono)")
    a = ap.parse_args(argv)
    parts, names = [], {}
    for s in a.sets:
        for f in a.formats:
            try:
                d = collect(s, f, log=lambda m: print(m, file=sys.stderr))
            except (FileNotFoundError, ValueError, KeyError) as e:
                print(f"{s} {f}: saltato ({e})", file=sys.stderr)
                continue
            parts.append(d)
            names[f"{s} {f}"] = d.attrs["names"]
    df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    if a.out:
        df.to_csv(a.out, index=False)
    if a.load:
        df = pd.concat([pd.read_csv(a.load), df], ignore_index=True) if parts else pd.read_csv(a.load)
    print(report(df, names))
    return 0


if __name__ == "__main__":
    sys.exit(main())
