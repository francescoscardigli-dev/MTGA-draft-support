"""Fase 21: copie multiple. La seconda (e terza) copia di un permanente leggendario vale meno della prima.

Misura (docs/phase21_report.md, 15 set, 2 milioni di mazzi): copia in piu' meno prima copia, oltre la qualita' della
carta, -0,17 punti in Premier e -0,35 in Pick Two per le leggendarie; per le altre famiglie nessuna perdita (le copie
in piu' valgono anzi un po' di piu'). Coefficienti in ``priors/copies.yaml`` (frazioni di win rate per copia in piu').
"""

from __future__ import annotations

from collections import Counter
from typing import Sequence


def load_copies(fmt: str, path=None, where: str = "builder") -> dict | None:
    """{'legend': penalita' per copia in piu'} per il formato, o None se spento o assente. ``where``: 'builder'
    (costruttore di mazzi) o 'pick' (valore dei pick): ciascuno si accende a parte in ``priors/copies.yaml``."""
    from pathlib import Path

    import yaml

    from ..stats.prior import PRIORS_DIR

    p = Path(path) if path else PRIORS_DIR / "copies.yaml"
    if not p.is_file():
        return None
    d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if not d.get("active", False) or not d.get(f"in_{where}", where == "builder"):
        return None
    leg = (d.get("legend") or {}).get(fmt)
    return {"legend": float(leg)} if leg else None


def extra_legendary(cards: Sequence) -> list[bool]:
    """Per ogni carta (nell'ordine dato): True se e' una copia in piu' di un leggendario gia' visto."""
    seen: Counter = Counter()
    out = []
    for c in cards:
        leg = bool(getattr(c, "legendary", False))
        out.append(leg and seen[c.name] > 0)
        seen[c.name] += 1
    return out


def penalty(cards: Sequence, copies: dict | None) -> float:
    """Penalita' (frazione di win rate) per le copie in piu' di leggendari in un mazzo."""
    if not copies:
        return 0.0
    return copies.get("legend", 0.0) * sum(extra_legendary(cards))
