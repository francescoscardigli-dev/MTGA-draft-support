"""Punto 8: accordo di uno strato di imitazione (file di coefficienti) sui pick di verifica di un set dopo il taglio,
per draft (``imitationfit.evaluate_layer``). Per TRK, che i coefficienti non hanno mai visto, e' la verifica fuori
campione della Fase 22c.

Uso: ``python scripts/followup/layer_eval.py TRK pick_two 2026-11-17 --prior FRA HOB MSH --coef priors/x.yaml
      [--aff-sampling caso] [--aff-skip-days 7] [--quality-skip-days 7] --csv out.csv``
"""
import argparse
import csv
from pathlib import Path

import yaml

from draftbot import db
from draftbot.engine.imitation import ImitationModel
from draftbot.engine.imitationfit import evaluate_layer

ap = argparse.ArgumentParser()
ap.add_argument("set_code")
ap.add_argument("fmt")
ap.add_argument("cutoff")
ap.add_argument("--prior", nargs="+", required=True)
ap.add_argument("--coef", type=Path, required=True)
ap.add_argument("--aff-sampling", default="primi")
ap.add_argument("--aff-skip-days", type=int, default=0)
ap.add_argument("--quality-skip-days", type=int, default=0)
ap.add_argument("--csv", type=Path)
a = ap.parse_args()
m = ImitationModel.from_dict(yaml.safe_load(a.coef.read_text(encoding="utf-8")))
r = evaluate_layer(db.connect(), m, a.set_code, a.fmt, a.cutoff, a.prior, aff_sampling=a.aff_sampling,
                   aff_skip_days=a.aff_skip_days, quality_skip_days=a.quality_skip_days)
print(f"{a.set_code} {a.fmt} (taglio {a.cutoff}), {a.coef}: top-1 {r['all'][0]:.2%} su {r['n_picks']} pick, "
      f"{r['main'][0]:.2%} sui {r['n_main']} pick che contano")
if a.csv:
    a.csv.parent.mkdir(parents=True, exist_ok=True)
    pa, pm = r["all"][2], r["main"][2]
    with open(a.csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["draft", "n", "ok", "n_main", "ok_main"])
        for i in range(len(pa)):
            mm = pm[i] if i < len(pm) else (0, 0)
            w.writerow([i, int(pa[i][0]), int(pa[i][1]), int(mm[0]), int(mm[1])])
