"""Punto 7: qualita' delle carte di un set con e senza i primi giorni, come nel tool (``enginecli._projector``:
prior salvato, emivita, Pick Two anche dalle partite Premier). Correlazione, differenza media (punti), dati che
restano. Uso: ``python scripts/followup/trk_quality.py TRK 7 [--csv file]``"""
import sys

import numpy as np

from draftbot import db
from draftbot.config import format_for, load_set
from draftbot.engine.affinity import draft_days, set_start_day, shift_day
from draftbot.engine.book import load_book, quality_since
from draftbot.stats.prior import load_prior

code, skip = sys.argv[1], int(sys.argv[2])
csv_path = sys.argv[sys.argv.index("--csv") + 1] if "--csv" in sys.argv else None
con = db.connect()
start = set_start_day(code, con)
print(f"{code}: primo giorno nei dati 17Lands {start}; esclusi i giorni fino al {shift_day(start, skip - 1)}")
rows = []
for fmt in load_set(code).formats:
    prior = load_prior(fmt)
    pool_with = [(f2, load_prior(f2)) for f2 in format_for(fmt, code).quality_also_from
                 if f2 != fmt and f2 in load_set(code).formats]
    kw = dict(prior=prior, half_life=prior.half_life if prior else None, pool_with=pool_with)
    a = load_book(con, code, fmt, skip_days=0, **kw)
    b = load_book(con, code, fmt, skip_days=skip, **kw)
    since, info = quality_since(con, code, fmt, skip)
    names = [n for n, c in a.cards.items() if not c.is_basic and n in b.cards]
    qa = np.array([a.cards[n].q for n in names])
    qb = np.array([b.cards[n].q for n in names])
    sa = np.array([a.cards[n].q_sd for n in names])
    sb = np.array([b.cards[n].q_sd for n in names])
    games = con.execute("SELECT COALESCE(SUM(n), 0) FROM stat_decks WHERE set_code=? AND format=? AND snapshot_id="
                        "(SELECT MAX(snapshot_id) FROM stat_decks WHERE set_code=? AND format=?)" +
                        (" AND day >= ?" if since else ""), [code, fmt, code, fmt] + ([since] if since else [])
                        ).fetchone()[0]
    games_all = con.execute("SELECT COALESCE(SUM(n), 0) FROM stat_decks WHERE set_code=? AND format=? AND snapshot_id="
                            "(SELECT MAX(snapshot_id) FROM stat_decks WHERE set_code=? AND format=?)",
                            [code, fmt, code, fmt]).fetchone()[0]
    d = draft_days(code, fmt)
    n_after = int((d >= shift_day(start, skip)).sum())
    print(f"{code} {fmt}: {len(names)} carte; esclusione applicata: {info.get('applied')} (dati dal {since}); "
          f"draft {len(d)} -> {n_after}; partite (game data) {games_all} -> {games if since else games_all}")
    print(f"  correlazione delle qualita' {np.corrcoef(qa, qb)[0, 1]:.3f}; differenza media (senza - con) "
          f"{(qb - qa).mean() * 100:+.2f} punti; differenza assoluta media {np.abs(qb - qa).mean() * 100:.2f} punti, "
          f"massima {np.abs(qb - qa).max() * 100:.2f}; deviazione delle qualita' {qa.std() * 100:.2f} punti; "
          f"incertezza tipica per carta {np.median(sa) * 100:.2f} -> {np.median(sb) * 100:.2f} punti")
    order = np.argsort(-(np.abs(qb - qa)))
    print("  carte che si spostano di piu': " + "; ".join(f"{names[i]} {qa[i] * 100:+.1f} -> {qb[i] * 100:+.1f}"
                                                      for i in order[:6]))
    rows += [(fmt, names[i], round(qa[i] * 100, 3), round(qb[i] * 100, 3)) for i in range(len(names))]
if csv_path:
    import csv
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["formato", "carta", "qualita_tutti_punti", f"qualita_senza_{skip}_giorni_punti"])
        w.writerows(rows)
