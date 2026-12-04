"""Draft del campione fisso usati anche per stimare lo strato di imitazione in uso (stima + verifica)."""
import gzip, json, sys
from datetime import date, timedelta
from draftbot.engine.backtest import read_drafts

for spec in sys.argv[1:]:
    code, fmt, cutoff = spec.split(":")
    smp = json.load(gzip.open(f"samples/{code}_{fmt}.json.gz"))
    ids = {d["id"] for d in smp["drafts"]}
    since = (date.fromisoformat(cutoff) + timedelta(days=1)).isoformat()
    tr = read_drafts(code, fmt, until=cutoff, tiers=("high",), max_drafts=400, seed=5)
    te = read_drafts(code, fmt, since=since, tiers=("high",), max_drafts=300, seed=2)
    a = sum(d.draft_id in ids for d in tr)
    b = sum(d.draft_id in ids for d in te)
    print(f"{code} {fmt}: campione {len(ids)} draft dal {smp['criteria']['since']}; nello strato: stima {a}/{len(tr)}, "
          f"verifica {b}/{len(te)} -> {a + b} draft del campione ({(a + b) / len(ids):.1%}) usati per i coefficienti", flush=True)
