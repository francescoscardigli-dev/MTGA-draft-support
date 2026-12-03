"""Pick speculativi e fixing (Fase 17): cosa fanno i giocatori forti e se conviene.

Situazione studiata: il giocatore ha gia' due colori delineati (pool con almeno ``MIN_COLORED`` carte colorate,
almeno ``MIN_SHARE`` giocabili nella coppia guida) e nella busta c'e'

- una carta **speculativa**: fuori dalla coppia di un solo colore, con al massimo 2 simboli di quel colore
  (giocabile in splash), oppure
- una carta di **fixing**: terra non base che produce un colore della coppia e almeno uno fuori. (Prima
  versione: anche le magie con tesori o mana di ogni colore; tolte perche' includevano bombe come Vraska.)

Per ogni situazione: qualita' della migliore carta nei colori (``q_on``), della migliore speculativa (``q_spec``)
e del miglior fixing (``q_fix``); che cosa ha preso il giocatore (``on``, ``spec``, ``fix``, ``other``); se la
carta presa e' finita nel mazzo (``pick_maindeck_rate`` di 17Lands); colori del mazzo finale; win rate
dell'evento e fascia del giocatore.

Uso: python -m draftbot.engine.speccheck FRA premier [--out docs/backtest/spec_FRA_premier.txt]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from .. import db
from ..config import load_set
from ..paths import data_dir
from ..stats.prior import load_prior
from .backtest import draft_data_path
from .book import COLORS, load_book
from .deckmodel import canonical_names

MIN_COLORED = 5          # carte colorate (non terre) nel pool per dire che i colori sono delineati
MIN_SHARE = 0.7          # quota del pool colorato giocabile nella coppia guida
MAX_SPLASH_PIPS = 2
ANY_COLOR = ("mana of any color", "mana of any one color", "add one mana of any", "treasure token")
GAP_BINS = [-np.inf, 0.0, 0.01, 0.02, 0.03, 0.05, np.inf]
GAP_LABELS = ["<0", "0-1", "1-2", "2-3", "3-5", ">5"]
QON_BINS = [-np.inf, -0.01, 0.01, np.inf]
QON_LABELS = ["filler (<-1)", "medio (-1..+1)", "buono (>+1)"]


def card_table(con, set_code: str, fmt: str, names: list[str]) -> pd.DataFrame:
    """Attributi delle carte nell'ordine delle colonne 17Lands."""
    book = load_book(con, set_code, fmt, prior=load_prior(fmt))
    code = load_set(set_code).code
    oracle = dict(con.execute("SELECT name, oracle_text FROM cards WHERE set_code=?", (code,)).fetchall())
    rows = []
    for n in names:
        c = book.cards.get(n)
        if c is None:
            rows.append(dict(name=n, known=False, q=np.nan, land=False, basic=False, rarity="",
                             **{f"c{x}": 0 for x in COLORS}, **{f"p{x}": 0 for x in COLORS},
                             **{f"m{x}": 0 for x in COLORS}, anycolor=False))
            continue
        text = (oracle.get(n) or "").lower()
        rows.append(dict(name=n, known=True, q=c.q, land=c.is_land, basic=c.is_basic, rarity=c.rarity,
                         **{f"c{x}": int(x in c.colors) for x in COLORS},
                         **{f"p{x}": c.pips.count(x) for x in COLORS},
                         **{f"m{x}": int(x in c.produces) for x in COLORS},
                         anycolor=(not c.is_land) and any(s in text for s in ANY_COLOR)))
    return pd.DataFrame(rows)


def situations(set_code: str, fmt: str, chunksize: int = 40_000, log=print) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Una riga per pick in situazione "colori delineati"; e la coppia finale per draft."""
    con = db.connect()
    path = draft_data_path(set_code, fmt)
    h = pd.read_csv(path, nrows=0).columns
    pack_cols = [c for c in h if c.startswith("pack_card_")]
    raw = [c[len("pack_card_"):] for c in pack_cols]
    pool_cols = [f"pool_{r}" for r in raw]
    assert all(c in h for c in pool_cols), "colonne pool_ diverse dalle pack_card_"
    names = canonical_names(set_code, raw)
    idx = {r: i for i, r in enumerate(raw)}
    T = card_table(con, set_code, fmt, names)
    n = len(T)
    q = T.q.to_numpy(float)
    known = T.known.to_numpy()
    land = T.land.to_numpy()
    basic = T.basic.to_numpy()
    CM = T[[f"c{x}" for x in COLORS]].to_numpy(float)          # colori del costo
    PM = T[[f"p{x}" for x in COLORS]].to_numpy(float)          # simboli
    MM = T[[f"m{x}" for x in COLORS]].to_numpy(float)          # mana prodotto (terre)
    anyc = T.anycolor.to_numpy()
    spell = known & ~land
    two = "pick_2" in h and "pick_2_maindeck_rate" in h
    meta = ["draft_id", "draft_time", "pack_number", "pick_number", "pick", "pick_maindeck_rate",
            "event_match_wins", "event_match_losses", "user_game_win_rate_bucket"]
    if two:
        meta += ["pick_2", "pick_2_maindeck_rate"]
    out, allpicks = [], []
    rows_seen = 0
    for ch in pd.read_csv(path, usecols=meta + pack_cols + pool_cols, chunksize=chunksize,
                          dtype={c: np.int8 for c in pack_cols + pool_cols}):
        rows_seen += len(ch)
        P = ch[pack_cols].to_numpy() > 0
        Q = ch[pool_cols].to_numpy().astype(float)
        picks = [ch["pick"].map(idx).to_numpy(float)]
        mds = [ch["pick_maindeck_rate"].to_numpy(float)]
        if two:
            picks.append(ch["pick_2"].map(idx).to_numpy(float))
            mds.append(ch["pick_2_maindeck_rate"].to_numpy(float))
        for pk, md in zip(picks, mds):
            ok = ~np.isnan(pk)
            allpicks.append(pd.DataFrame({"draft_id": ch["draft_id"].to_numpy()[ok], "card": pk[ok].astype(int),
                                          "md": md[ok]}))
        # coppia guida dal pool (solo magie colorate)
        Qs = Q * spell
        cc = Qs @ CM                                            # carte per colore (le multicolori contano per tutti)
        top2 = np.argsort(-cc, axis=1)[:, :2]
        pair = np.zeros((len(ch), 5))
        np.put_along_axis(pair, top2, 1.0, axis=1)
        offn = (1 - pair) @ CM.T                                # colori del costo fuori coppia, per carta
        colored = (CM.sum(1) > 0) & spell
        n_col = Qs @ colored
        n_in = (Qs * colored * (offn == 0)).sum(1)
        committed = (n_col >= MIN_COLORED) & (n_in >= MIN_SHARE * np.maximum(n_col, 1))
        # categorie per carta in ogni riga
        on = spell & (offn == 0)
        offpips = ((1 - pair) @ PM.T)
        spec = spell & (offn == 1) & (offpips <= MAX_SPLASH_PIPS)
        prod_in = pair @ MM.T
        prod_out = (1 - pair) @ MM.T
        fix = known & land & ~basic & (prod_in >= 1) & (prod_out >= 1)   # solo terre (v2: le magie con
        # tesori o mana di ogni colore includevano bombe come Vraska e falsavano il confronto)
        def best(mask):
            v = np.where(P & mask, q[None, :], -np.inf)
            return v.max(1)
        q_on, q_spec, q_fix = best(on & ~fix), best(spec), best(fix)
        q_other = best(~(on | spec | fix) & known[None, :])
        took = []
        for pk in picks:
            ok = ~np.isnan(pk)
            j = np.where(ok, pk, 0).astype(int)
            r = np.arange(len(ch))
            cat = np.full(len(ch), "none", dtype=object)
            cat[ok] = "other"
            cat[ok & on[r, j] & ~fix[r, j]] = "on"
            cat[ok & spec[r, j]] = "spec"
            cat[ok & fix[r, j]] = "fix"
            took.append((cat, np.where(ok, q[j], np.nan), j))
        pq = np.where(Qs.sum(1) > 0, (Qs * np.nan_to_num(q)).sum(1) / np.maximum(Qs.sum(1), 1), np.nan)
        keep = committed & (np.isfinite(q_spec) | np.isfinite(q_fix))
        if not keep.any():
            continue
        w, l = ch["event_match_wins"].to_numpy(float), ch["event_match_losses"].to_numpy(float)
        df = pd.DataFrame({
            "draft_id": ch["draft_id"].to_numpy(), "day": ch["draft_time"].astype(str).str[:10].to_numpy(),
            "pack": ch["pack_number"].to_numpy(), "pick": ch["pick_number"].to_numpy(),
            "pair": ["".join(COLORS[k] for k in sorted(t)) for t in top2],
            "bucket": pd.to_numeric(ch["user_game_win_rate_bucket"], errors="coerce").to_numpy(),
            "wins": w, "losses": l, "q_on": q_on, "q_spec": q_spec, "q_fix": q_fix, "q_other": q_other,
            "pool_q": pq, "n_col": n_col,
            "took": took[0][0], "took_q": took[0][1], "took_card": took[0][2], "md": mds[0],
        })
        if two:
            df["took2"], df["took2_q"], df["took2_card"], df["md2"] = took[1][0], took[1][1], took[1][2], mds[1]
        out.append(df[keep])
        log(f"  {rows_seen} righe lette, {sum(len(o) for o in out)} situazioni")
    S = pd.concat(out, ignore_index=True)
    A = pd.concat(allpicks, ignore_index=True)
    # coppia finale: le due piu' frequenti tra le magie finite in mazzo (maindeck rate >= 0,5)
    A = A[(A.md >= 0.5) & spell[A.card]]
    cnt = pd.DataFrame(CM[A.card], columns=list(COLORS))
    cnt["draft_id"] = A.draft_id.to_numpy()
    g = cnt.groupby("draft_id").sum()
    nd = A.groupby("draft_id").size()
    g = g[nd.reindex(g.index).fillna(0) >= 15]
    arr = g.to_numpy()
    t2 = np.argsort(-arr, axis=1)[:, :2]
    fin = pd.Series(["".join(COLORS[k] for k in sorted(t)) for t in t2], index=g.index, name="final")
    S = S.join(fin, on="draft_id")
    S.attrs["cards"] = T
    return S, T


def cluster_ols(y, X, groups, w=None):
    """Minimi quadrati (pesati) con errori standard robusti per gruppo (draft)."""
    w = np.ones(len(y)) if w is None else w
    sw = np.sqrt(w)
    Xw, yw = X * sw[:, None], y * sw
    XtX_inv = np.linalg.pinv(Xw.T @ Xw)
    b = XtX_inv @ Xw.T @ yw
    e = (yw - Xw @ b)
    codes, _ = pd.factorize(groups)
    G = np.zeros((codes.max() + 1, X.shape[1]))
    np.add.at(G, codes, Xw * e[:, None])
    V = XtX_inv @ (G.T @ G) @ XtX_inv
    return b, np.sqrt(np.diag(V))


def report(S: pd.DataFrame, T: pd.DataFrame, set_code: str, fmt: str) -> str:
    L = []
    two = "took2" in S
    S = S.copy()
    S["tier"] = np.where(S.bucket >= 0.58, "forti", np.where(S.bucket.notna(), "altri", "na"))
    S = S[S.tier != "na"]
    S["games"] = S.wins + S.losses
    S["wr"] = S.wins / S.games.where(S.games > 0)
    if two:
        S["t_spec"] = (S.took == "spec") | (S.took2 == "spec")
        S["t_fix"] = (S.took == "fix") | (S.took2 == "fix")
        S["t_on"] = ((S.took == "on") | (S.took2 == "on")) & ~S.t_spec & ~S.t_fix
    else:
        S["t_spec"], S["t_fix"], S["t_on"] = S.took == "spec", S.took == "fix", S.took == "on"
    nd = S.draft_id.nunique()
    L.append(f"# {set_code} {fmt}: pick speculativi e fixing")
    L.append(f"situazioni con colori delineati e una speculativa o un fixing in busta: {len(S)} in {nd} draft")
    L.append(f"forti = fascia di win rate del giocatore >= 58% ({(S.tier == 'forti').mean():.0%} delle situazioni)")
    L.append("q in punti di win rate in mano sopra la media; gap = q migliore speculativa - q migliore nei colori\n")

    # 1. comportamento: speculativa
    X = S[np.isfinite(S.q_spec)].copy()
    X["gap"] = pd.cut(X.q_spec - X.q_on.where(np.isfinite(X.q_on), -0.2), GAP_BINS, labels=GAP_LABELS)
    X["qon"] = pd.cut(X.q_on.where(np.isfinite(X.q_on), -0.2), QON_BINS, labels=QON_LABELS)
    L.append("## 1. Quanto spesso si prende la speculativa (quota delle situazioni)")
    L.append(f"{'migliore nei colori':<16} {'gap':>5} {'n forti':>8} {'forti':>7} {'altri':>7} {'diff':>7}")
    for qb in QON_LABELS:
        for gb in GAP_LABELS:
            s = X[(X.qon == qb) & (X.gap == gb)]
            a, o = s[s.tier == "forti"], s[s.tier == "altri"]
            if len(a) < 50:
                continue
            pa, po = a.t_spec.mean(), o.t_spec.mean()
            se = np.sqrt(pa * (1 - pa) / len(a) + po * (1 - po) / max(len(o), 1))
            L.append(f"{qb:<16} {gb:>5} {len(a):>8} {pa:>7.1%} {po:>7.1%} {100 * (pa - po):>+6.1f}±{100 * 1.96 * se:.1f}")
    L.append("")

    # 2. comportamento: fixing
    F = S[np.isfinite(S.q_fix)].copy()
    F["qon"] = pd.cut(F.q_on.where(np.isfinite(F.q_on), -0.2), QON_BINS, labels=QON_LABELS)
    F["fgap"] = pd.cut(F.q_fix - F.q_on.where(np.isfinite(F.q_on), -0.2), GAP_BINS, labels=GAP_LABELS)
    L.append("## 2. Quanto spesso si prende il fixing")
    L.append(f"{'migliore nei colori':<16} {'gap fix':>7} {'n forti':>8} {'forti':>7} {'altri':>7} {'diff':>7}")
    for qb in QON_LABELS:
        for gb in GAP_LABELS:
            s = F[(F.qon == qb) & (F.fgap == gb)]
            a, o = s[s.tier == "forti"], s[s.tier == "altri"]
            if len(a) < 50:
                continue
            pa, po = a.t_fix.mean(), o.t_fix.mean()
            se = np.sqrt(pa * (1 - pa) / len(a) + po * (1 - po) / max(len(o), 1))
            L.append(f"{qb:<16} {gb:>7} {len(a):>8} {pa:>7.1%} {po:>7.1%} {100 * (pa - po):>+6.1f}±{100 * 1.96 * se:.1f}")
    L.append("")

    # 3. che fine fa la carta presa
    L.append("## 3. Che fine fa la carta presa (finita nel mazzo = maindeck rate >= 0,5)")
    cards = T.set_index(T.index)
    def fate(sub, col_card, col_md, label):
        if not len(sub):
            return
        md = sub[col_md] >= 0.5
        off = []
        for c, fin in zip(sub[col_card].astype(int), sub.final):
            cols = "".join(x for x in COLORS if cards.at[c, f"c{x}"])
            off.append(isinstance(fin, str) and not all(x in fin for x in cols))
        off = np.array(off)
        L.append(f"{label:<44} n={len(sub):>7}  in mazzo {md.mean():>6.1%}  di cui fuori dai colori finali "
                 f"(splash) {np.mean(md & off) / max(md.mean(), 1e-9):>6.1%}")
    for tier in ("forti", "altri"):
        st = X[(X.tier == tier) & (X.gap.isin(["2-3", "3-5", ">5"]))]
        fate(st[st.took == "spec"], "took_card", "md", f"{tier}: speculativa presa (gap > 2)")
        fate(st[st.took == "on"], "took_card", "md", f"{tier}: carta nei colori presa (gap > 2)")
        ft = F[F.tier == tier]
        fate(ft[ft.took == "fix"], "took_card", "md", f"{tier}: fixing preso")
    L.append("")

    # 4. conviene? win rate dell'evento, a parita' di fascia, qualita' e momento
    L.append("## 4. Effetto sulla win rate dell'evento (osservazionale)")
    L.append("Regressione per situazione: win rate ~ scelta + fascia + q nei colori + gap + qualita' del pool + pick;")
    L.append("errori robusti per draft; pesi = partite. Confronto: speculativa (o fixing) contro carta nei colori.\n")
    def eff(sub, flag, label):
        sub = sub[(sub[flag] | sub.t_on) & sub.games.gt(0) & sub.q_on.apply(np.isfinite)]
        if len(sub) < 500 or sub[flag].sum() < 100:
            L.append(f"{label}: troppo poche situazioni ({len(sub)})")
            return
        qo = sub.q_on.to_numpy()
        alt = sub.q_spec if flag == "t_spec" else sub.q_fix
        Xm = np.column_stack([np.ones(len(sub)), sub[flag].to_numpy(float), sub.bucket.to_numpy(),
                              qo, alt.to_numpy() - qo, sub.pool_q.fillna(0).to_numpy(),
                              sub.pack.to_numpy() * 20 + sub.pick.to_numpy()])
        b, se = cluster_ols(sub.wr.to_numpy(), Xm, sub.draft_id.to_numpy(), sub.games.to_numpy(float))
        L.append(f"{label:<46} n={len(sub):>7} ({int(sub[flag].sum())} scelte)  effetto {100 * b[1]:+.2f} ± "
                 f"{100 * 1.96 * se[1]:.2f} punti di win rate")
    for who, W in (("tutti", S), ("forti", S[S.tier == "forti"]), ("altri", S[S.tier == "altri"])):
        L.append(f"[{who}]")
        for lab, lo in (("gap > 0", 0.0), ("gap > 2", 0.02), ("gap > 3", 0.03)):
            sub = W[np.isfinite(W.q_spec) & ((W.q_spec - W.q_on) > lo)]
            eff(sub, "t_spec", f"speculativa vs nei colori, {lab}")
        for lab, qmax in (("tutti", 9.0), ("migliore nei colori < +1", 0.01), ("migliore nei colori < -1", -0.01)):
            sub = W[np.isfinite(W.q_fix) & (W.q_on < qmax)]
            eff(sub, "t_fix", f"fixing vs nei colori, {lab}")
    return "\n".join(L)


def classify(pool, pack, anycolor: set[str]):
    """Stesse definizioni di ``situations`` per un pick singolo (Card del motore). None se i colori non sono
    delineati o in busta non c'e' ne' una speculativa ne' un fixing; altrimenti (coppia, categoria per carta)."""
    cc = dict.fromkeys(COLORS, 0)
    spells = [c for c in pool if not c.is_land and c.colors]
    for c in spells:
        for x in c.colors:
            cc[x] += 1
    top = sorted(COLORS, key=lambda x: -cc[x])[:2]
    pair = "".join(x for x in COLORS if x in top)
    n_in = sum(all(x in pair for x in c.colors) for c in spells)
    if len(spells) < MIN_COLORED or n_in < MIN_SHARE * len(spells):
        return None
    cat = {}
    for c in pack:
        off = [x for x in set(c.colors) if x not in pair]
        if c.is_land:
            ok = (not c.is_basic and any(x in pair for x in c.produces) and any(x not in pair for x in c.produces))
            cat[c.name] = "fix" if ok else "other"
        elif not off:
            cat[c.name] = "on"
        elif len(off) == 1 and sum(c.pips.count(x) for x in off) <= MAX_SPLASH_PIPS:
            cat[c.name] = "spec"
        else:
            cat[c.name] = "other"
    if not any(v in ("spec", "fix") for v in cat.values()):
        return None
    return pair, cat


def engine_vs_players(set_code: str, fmt: str, n_drafts: int = 300, log=print) -> pd.DataFrame:
    """Il motore attuale (come nella UI: segnali, wheel, imitazione) sui draft dei giocatori forti:
    per ogni situazione, categoria della prima scelta del motore e del giocatore."""
    from ..config import format_for
    from ..live import load_engine
    from .backtest import _cards, read_drafts
    from .pick import recommend
    from .signals import SignalState, extra_logits, future_shift
    con = db.connect()
    eng = load_engine(con, load_set(set_code).code, fmt)
    fmt_cfg = format_for(fmt, set_code)
    book = eng.projector.book
    code = load_set(set_code).code
    anyc = {n for n, t in con.execute("SELECT name, oracle_text FROM cards WHERE set_code=?", (code,))
            if not (book.cards.get(n) and book.cards[n].is_land) and any(s in (t or "").lower() for s in ANY_COLOR)}
    drafts = read_drafts(set_code, fmt, tiers=("high",), max_drafts=n_drafts, seed=7)
    log(f"motore su {len(drafts)} draft di giocatori forti")
    wheel_fn = (lambda rem: eng.wheel.survival(rem, fmt_cfg, eng.pop)) if eng.wheel is not None else None
    cx = getattr(eng.projector, "connections", None)
    imit = ((eng.imitation, eng.pop, cx.conn.pick_dev if cx is not None else None)
            if eng.imitation is not None else None)
    rows = []
    for i, d in enumerate(drafts):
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
            cl = classify(pool, pack, anyc)
            if cl is None:
                continue
            pair, cat = cl
            opts, _ = recommend(eng.projector, pool, pack, k=1, extra_logits=xl, wheel=wheel_fn, shift=sh,
                                imitation=imit)
            q_on = max([c.q for c in pack if cat[c.name] == "on"], default=-0.2)
            q_spec = max([c.q for c in pack if cat[c.name] == "spec"], default=np.nan)
            q_fix = max([c.q for c in pack if cat[c.name] == "fix"], default=np.nan)
            def kind(names):
                ks = {cat.get(n, "other") for n in names}
                return "spec" if "spec" in ks else "fix" if "fix" in ks else "on" if "on" in ks else "other"
            base, _ = recommend(eng.projector, pool, pack, k=1, extra_logits=xl, wheel=wheel_fn, shift=sh)
            rows.append(dict(draft_id=d.draft_id, pack=p.pack_number, pick=p.pick_number, q_on=q_on,
                             q_spec=q_spec, q_fix=q_fix, human=kind(p.picked),
                             engine=kind(opts[0].names) if opts else "none",
                             base=kind(base[0].names) if base else "none"))
        if (i + 1) % 50 == 0:
            log(f"  {i + 1} draft, {len(rows)} situazioni")
    return pd.DataFrame(rows)


def engine_report(E: pd.DataFrame) -> str:
    L = ["## 5. Il motore attuale nelle stesse situazioni (draft dei giocatori forti)",
         f"situazioni: {len(E)} in {E.draft_id.nunique()} draft\n"]
    E = E.copy()
    E["gap"] = pd.cut(E.q_spec - E.q_on, GAP_BINS, labels=GAP_LABELS)
    E["fgap"] = pd.cut(E.q_fix - E.q_on, GAP_BINS, labels=GAP_LABELS)
    hb = "base" in E
    extra = f" {'senza imit.':>11}" if hb else ""
    for lab, gcol, k in (("speculativa, gap", "gap", "spec"), ("fixing, gap", "fgap", "fix")):
        L.append(f"{lab:<18} {'n':>6} {'forti':>7} {'motore':>7}{extra}")
        for gb in GAP_LABELS:
            s = E[E[gcol] == gb]
            if len(s) >= 30:
                L.append(f"{gb:<18} {len(s):>6} {(s.human == k).mean():>7.1%} {(s.engine == k).mean():>7.1%}"
                         + (f" {(s.base == k).mean():>11.1%}" if hb else ""))
        L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("set_code")
    ap.add_argument("fmt")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--engine", type=int, default=0, help="confronto col motore su N draft di giocatori forti")
    a = ap.parse_args(argv)
    cache = data_dir() / f"spec_{a.set_code}_{a.fmt}_v17b.pkl"
    if cache.is_file():
        S, T = pd.read_pickle(cache)
    else:
        S, T = situations(a.set_code, a.fmt)
        pd.to_pickle((S, T), cache)
    txt = report(S, T, a.set_code, a.fmt)
    if a.engine:
        ec = data_dir() / f"spec_engine_{a.set_code}_{a.fmt}_{a.engine}_v17b.pkl"
        if ec.is_file():
            E = pd.read_pickle(ec)
        else:
            E = engine_vs_players(a.set_code, a.fmt, a.engine)
            pd.to_pickle(E, ec)
        txt += "\n\n" + engine_report(E)
    print(txt)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(txt + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
