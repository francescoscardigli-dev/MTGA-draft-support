"""Punto 6: finestra dei draft del modello dei pick per configurazione, dalle righe "[config] N draft (da .. a,
mediano m)" delle uscite di ``affinitycheck --samplings``. Uso: ``python scripts/followup/windows.py <log>...``"""
import re
import sys
from pathlib import Path

pat = re.compile(r"\[(\S+)\] (\d+) draft \((\S+) \.\. (\S+), mediano (\S+)\)")
print("| Set e formato | Config. | Draft | Dal | Al | Giorno mediano |")
print("|---|---|---|---|---|---|")
for f in sys.argv[1:]:
    name = Path(f).stem.replace("p6_aff_", "")
    for line in Path(f).read_text().splitlines():
        m = pat.search(line)
        if m:
            c, n, a, b, med = m.groups()
            print(f"| {name} | {c} | {int(n):,} | {a} | {b} | {med} |".replace(",", "."))
