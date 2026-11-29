"""Analisi osservazionale (Fase 15): chi cambia coppia dopo i primi pick verso una coppia aperta vince di piu'?

Uso: python -m draftbot.engine.pivotcheck SET FORMATO. Vedi docs/phase15_report.md, sezione 4.
"""
import sys, zlib
from collections import defaultdict
import numpy as np, pandas as pd
from draftbot import db
from draftbot.engine.backtest import draft_data_path
from draftbot.engine.deckmodel import canonical_names
from draftbot.engine.book import load_book, PAIRS
from draftbot.stats.prior import load_prior
from draftbot.synergy.draftfit import deck_pair, _card_info
from draftbot.engine.signals import availability

set_code, fmt = sys.argv[1], sys.argv[2]
EARLY = 4 if fmt == "premier" else 2
con = db.connect()
book = load_book(con, set_code, fmt, prior=load_prior(fmt))
colors, lands = _card_info(con, set_code)
path = draft_data_path(set_code, fmt)
h = pd.read_csv(path, nrows=0).columns
pack_cols = [c for c in h if c.startswith("pack_card_")]
raw = [c[len("pack_card_"):] for c in pack_cols]
names = canonical_names(set_code, raw)
canon = dict(zip(raw, names))
two = "pick_2" in h
meta = ["draft_id", "pack_number", "pick_number", "pick", "pick_maindeck_rate", "event_match_wins",
        "event_match_losses", "user_game_win_rate_bucket"] + (["pick_2", "pick_2_maindeck_rate"] if two else [])
D = defaultdict(lambda: {"picks": [], "p1": []})
for ch in pd.read_csv(path, usecols=meta + pack_cols, dtype={c: np.int8 for c in pack_cols}, chunksize=50000):
    P = ch[pack_cols].to_numpy()
    for i, r in enumerate(ch.itertuples(index=False)):
        d = D[r.draft_id]
        d["w"], d["l"], d["tier"] = r.event_match_wins, r.event_match_losses, r.user_game_win_rate_bucket
        ps = [(r.pick, r.pick_maindeck_rate)] + ([(r.pick_2, r.pick_2_maindeck_rate)] if two else [])
        for p, m in ps:
            if isinstance(p, str) and p:
                d["picks"].append((canon.get(p, p), float(m) if m == m else np.nan, int(r.pack_number) * 100 + int(r.pick_number)))
        if int(r.pack_number) == 0 and int(r.pick_number) >= 1:
            pack = [book.cards[names[j]] for j in np.nonzero(P[i])[0] if names[j] in book.cards]
            d["p1"].append((int(r.pick_number), availability(pack)))
# atteso per pick
exp = defaultdict(lambda: np.zeros(5)); cnt = defaultdict(int)
for d in D.values():
    for k, av in d["p1"]:
        exp[k] += np.array([av[c] for c in "WUBRG"]); cnt[k] += 1
exp = {k: v / cnt[k] for k, v in exp.items()}
rows = []
for did, d in D.items():
    final = deck_pair([(n, m) for n, m, _ in d["picks"]], colors, lands)
    g = d["w"] + d["l"]
    if final is None or not g or not d["p1"]:
        continue
    sig = np.mean([np.array([av[c] for c in "WUBRG"]) - exp[k] for k, av in d["p1"]], axis=0)
    s = dict(zip("WUBRG", sig))
    # coppia guida a fine busta 1: due colori con piu' carte prese nella busta 1 (non terre)
    cc = defaultdict(int)
    for n, m, pk in d["picks"]:
        if pk < EARLY and n not in lands:
            for x in colors.get(n, ""):
                cc[x] += 1
    top = sorted(cc.items(), key=lambda kv: -kv[1])
    if len(top) < 2:
        continue
    lead = "".join(x for x in "WUBRG" if x in (top[0][0], top[1][0]))
    open_final = sum(s[c] for c in final); open_lead = sum(s[c] for c in lead)
    shared = len(set(final) & set(lead))
    rows.append((did, d["w"] / g, g, float(d["tier"]) if d["tier"] == d["tier"] else np.nan, final, lead,
                 shared, open_final, open_lead))
df = pd.DataFrame(rows, columns=["id", "wr", "games", "tier", "final", "lead", "shared", "open_final", "open_lead"])
df = df.dropna()
df["gain"] = df.open_final - df.open_lead
# residuo rispetto al livello del giocatore
b = np.polyfit(df.tier, df.wr, 1, w=df.games)
df["res"] = df.wr - np.polyval(b, df.tier)
sd = df.open_final.std()
print(f"{set_code} {fmt}: draft {len(df)}; sd apertura coppia finale {sd:.3f}")
for k, lab in ((2, "resta sulla coppia della busta 1"), (1, "cambia un colore"), (0, "cambia entrambi")):
    sub = df[df.shared == k]
    print(f"  {lab:<34} {len(sub)/len(df):5.1%}  vittorie al netto del giocatore {np.average(sub.res, weights=sub.games)*100:+.2f}")
    if k < 2 and len(sub) > 200:
        q = pd.qcut(sub.gain, 3, labels=["verso coppia piu' chiusa", "simile", "verso coppia piu' aperta"])
        for name, g2 in sub.groupby(q, observed=True):
            se = np.sqrt(np.average((g2.res - np.average(g2.res, weights=g2.games))**2, weights=g2.games) / len(g2))
            print(f"      {name:<26} {np.average(g2.res, weights=g2.games)*100:+.2f} +- {se*100:.2f} (n {len(g2)})")
q = pd.qcut(df.open_final, 3, labels=["chiusa", "media", "aperta"])
print("  apertura (busta 1) della coppia finale:", ", ".join(
    f"{n} {np.average(g.res, weights=g.games)*100:+.2f}" for n, g in df.groupby(q, observed=True)))
print("  coppia della busta 1 per apertura -> resta / cambia (cambia: verso coppia piu' aperta di quella lasciata)")
df["piv"] = df.shared < 2
ql = pd.qcut(df.open_lead, 3, labels=["chiusa", "media", "aperta"])
for name, g in df.groupby(ql, observed=True):
    def m(x):
        if len(x) < 50: return "   -   "
        mu = np.average(x.res, weights=x.games); se = x.res.std() / np.sqrt(len(x))
        return f"{mu*100:+.2f} +- {se*100:.2f} (n {len(x)})"
    st, pv = g[~g.piv], g[g.piv]
    print(f"    {name:<7} resta {m(st)}   cambia {m(pv)}   cambia verso aperta {m(pv[pv.gain > 0])}   verso chiusa {m(pv[pv.gain <= 0])}")
