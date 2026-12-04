"""Punto 4: modelli dei pick stimati come ``fit-affinity --force`` (``affinity.fit_for_set``), salvati in una
cartella a parte, per confrontare il codice prima e dopo la ricostruzione dei pool in ``read_picks``.

Uso: ``PYTHONPATH=<albero del codice> python scripts/followup/affinity_pools_check.py <cartella> SET:fmt ...``
     ``python scripts/followup/affinity_pools_check.py --compare <cartella prima> <cartella dopo>``
"""
import sys
from pathlib import Path

import numpy as np


def run(out: Path, specs: list[str]) -> None:
    from draftbot.engine import affinity as aff
    out.mkdir(parents=True, exist_ok=True)
    for spec in specs:
        code, fmt = spec.split(":")
        dest = out / f"{code}_{fmt}.npz"
        if dest.is_file():
            continue
        try:
            aff.fit_for_set(code, fmt, path=dest, log=print)
        except FileNotFoundError as e:
            print(f"{spec}: {e}")


def compare(a: Path, b: Path) -> None:
    for pa in sorted(a.glob("*.npz")):
        pb = b / pa.name
        if not pb.is_file():
            print(f"{pa.stem}: manca in {b}")
            continue
        za, zb = np.load(pa), np.load(pb)
        same = all(np.array_equal(za[k], zb[k]) for k in ("cards", "b", "g", "U", "V"))
        diff = "" if same else (f"; |b| medio {np.abs(za['b'] - zb['b']).mean():.4f}, correlazione b "
                                f"{np.corrcoef(za['b'], zb['b'])[0, 1]:.4f}")
        print(f"{pa.stem}: {'identici' if same else 'diversi'}{diff}")


if __name__ == "__main__":
    if sys.argv[1] == "--compare":
        compare(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        run(Path(sys.argv[1]), sys.argv[2:])
