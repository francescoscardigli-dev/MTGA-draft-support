import sys, pandas as pd, numpy as np
path = sys.argv[1]
h = pd.read_csv(path, nrows=0).columns
meta = ["draft_id", "draft_time", "pack_number", "pick_number", "user_game_win_rate_bucket"]
df = pd.read_csv(path, usecols=meta, dtype=str)
print(path.split("/")[-1], "righe", len(df), "draft", df.draft_id.nunique())
print("pick_number unici:", sorted(df.pick_number.astype(int).unique())[:20], "pack:", sorted(df.pack_number.astype(int).unique()))
# ordine del file: il giorno cresce con la posizione?
day = df.draft_time.str[:10]
first = df.groupby("draft_id", sort=False).head(1)
d = first.draft_time.str[:10].to_numpy()
n = len(d)
for q in (0, .1, .25, .5, .75, .9, .999):
    i = int(q * (n - 1))
    print(f"  posizione {q:.0%} del file: giorno {d[i]}")
print("  frazione di draft consecutivi con giorno non decrescente:", np.mean(d[1:] >= d[:-1]).round(3))
