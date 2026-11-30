"""Fase 20: magie che hanno bisogno di una propria creatura in campo (riconosciute dal testo Oracle).

- ``bite``: morsi e lotte ("creature(s) you control deal(s) damage equal to its/their power", "fights");
- ``support``: equipaggiamenti, aure sulle proprie creature, potenziamenti "target creature you control".

Solo magie non creatura (una creatura che lotta entrando porta il proprio corpo). Nessun dato di set nel codice.
Misure: docs/phase20_report.md.
"""

from __future__ import annotations

import re

BITE = re.compile(r"creatures? you control (?:each )?deals? damage equal to (?:its|their) power|"
                  r"you control fights|\bfights? (?:up to one )?(?:another )?target creature")
SUPPORT = re.compile(r"equipped creature|enchant creature you control|target creature you control gets \+|"
                     r"put (?:a|two|three) \+1/\+1 counters? on target creature you control")


def needs_creature(text: str | None, type_line: str | None, is_creature: bool, is_land: bool) -> str:
    """'bite', 'support' oppure '' (non dipende dalle proprie creature)."""
    if is_creature or is_land:
        return ""
    t = re.sub(r"\([^)]*\)", "", text or "").lower()
    if BITE.search(t):
        return "bite"
    if SUPPORT.search(t) or "Equipment" in (type_line or ""):
        return "support"
    return ""


def load_dependency(path=None) -> dict | None:
    """Coefficienti stimati (priors/dependency.yaml): valore per carta e per creatura oltre ``c0``. None se assenti
    o spenti (``active: false``)."""
    from pathlib import Path

    import yaml

    from ..stats.prior import PRIORS_DIR

    p = Path(path) if path else PRIORS_DIR / "dependency.yaml"
    if not p.is_file():
        return None
    d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if not d.get("active", False):
        return None
    return {"bite": float(d.get("bite", 0.0)), "support": float(d.get("support", 0.0)), "c0": float(d.get("c0", 14.0))}
