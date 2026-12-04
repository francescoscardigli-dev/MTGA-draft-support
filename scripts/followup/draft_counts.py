"""Punto 6: per set e formato, giorno di inizio del set (il piu' presto tra i formati, dal database), draft totali,
draft nella prima settimana e draft fino al taglio delle verifiche.

Uso: ``python scripts/followup/draft_counts.py [--csv docs/candidati/esiti/draft_counts.csv]``
"""
import sys

from draftbot.config import load_set
from draftbot.engine.affinity import draft_days, set_start_day, shift_day

CUTOFFS = {"FRA": "2026-10-13", "EOE": "2025-08-14", "OM1": "2025-10-09", "TRK": "2026-11-17"}
rows = []
for code in ("FRA", "HOB", "MSH", "TRK", "EOE", "OM1"):
    start = set_start_day(code)
    for fmt in load_set(code).formats:
        try:
            d = draft_days(code, fmt)
        except FileNotFoundError:
            continue
        wk = shift_day(start, 7)
        cut = CUTOFFS.get(code)
        r = {"set": code, "format": fmt, "start_day": start, "first_day_fmt": min(d), "last_day": max(d),
             "drafts": len(d), "first_week": int((d < wk).sum()), "after_first_week": int((d >= wk).sum()),
             "cutoff": cut or "", "drafts_to_cutoff": int((d <= cut).sum()) if cut else "",
             "to_cutoff_after_first_week": int(((d <= cut) & (d >= wk)).sum()) if cut else ""}
        rows.append(r)
        print(r, flush=True)
if len(sys.argv) > 2 and sys.argv[1] == "--csv":
    import csv
    with open(sys.argv[2], "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
