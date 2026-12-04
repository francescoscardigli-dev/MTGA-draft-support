import sys, numpy as np, pandas as pd
from draftbot.engine.affinity import read_picks, MAX_DRAFTS
set_code, fmt = sys.argv[1], sys.argv[2]
until = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "-" else None
md = int(sys.argv[4]) if len(sys.argv) > 4 else MAX_DRAFTS
data = read_picks(set_code, fmt, until=until, skip_late=True, max_drafts=md, seed=17, log=print)
sel = pd.Series(data.day).groupby(data.draft).first()
print("draft selezionati", len(sel))
# distribuzione di tutti i draft (giorno del primo pick) per confronto
from draftbot.engine.backtest import draft_data_path
df = pd.read_csv(draft_data_path(set_code, fmt), usecols=["draft_id", "draft_time"], dtype=str)
allday = df.groupby("draft_id", sort=False)["draft_time"].first().str[:10]
if until:
    allday = allday[allday <= until]
print("draft disponibili", len(allday))
for q in (0.1, 0.25, 0.5, 0.75, 0.9):
    print(f"  quantile {q:.0%}: tutti {allday.quantile(q, interpolation='lower') if False else sorted(allday)[int(q*(len(allday)-1))]}"
          f"  selezionati {sorted(sel)[int(q*(len(sel)-1))]}")
# quota per settimana
wk = lambda s: pd.to_datetime(pd.Series(list(s))).dt.to_period("W").astype(str)
a = wk(allday).value_counts(normalize=True).sort_index()
b = wk(sel).value_counts(normalize=True).sort_index()
print(pd.DataFrame({"tutti": a, "selezionati": b}).fillna(0).round(3).to_string())
