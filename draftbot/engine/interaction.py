"""Carte di interazione (Fase 13): rimozioni e contromagie, riconosciute dal testo Oracle.

Misure in docs/interaction_report.md: ogni rimozione nel mazzo vale circa +0,6/0,7 punti di win rate oltre la
qualita' della carta (GIH WR), senza tetto fino a 7 o piu'; splashare una rimozione rende circa mezzo punto in
piu' che splashare un'altra carta.

Una frase conta come **rimozione** se:
- fa qualcosa che toglie una minaccia: destroy, exile, danni, -N/-N, fight, sacrificio forzato, rimessa nel
  grimorio, "can't attack or block";
- e il bersaglio e' una creatura o un permanente dell'avversario (o "any target", "each/all creatures").

Non contano:
- i danni solo ai giocatori;
- gli effetti sul cimitero o sulle proprie creature;
- la distruzione di soli artefatti o incantesimi;
- "can't block";
- 1 danno quando una creatura muore.

**Contromagia:** "counter target ... spell". Nessun dato di set nel codice; eccezioni per set in
``sets/<SET>.tags.yaml`` alla chiave ``interaction`` (``add`` e ``remove``: elenchi di nomi).
"""

from __future__ import annotations

import re

_ACTION = re.compile(
    r"\b(destroy|exile|deals? [^.]*damage|gets? -\d+/-\d+|gets? -x/-x|fights?|sacrifices?|"
    r"(?:put|puts) [^.]* (?:on the bottom|on top) of (?:its|their) owner's library|"
    r"shuffles? it into (?:their|its owner's) library|can't attack or block)\b")
_OPP_TARGET = re.compile(
    r"(target (?:[\w-]+ ){0,4}?(?:creature|planeswalker|permanent)s?\b(?! cards?)|any target|"
    r"(?:each|all) (?:[\w-]+ ){0,3}?(?:creatures?|permanents?)\b|each opponent sacrifices|"
    r"target (?:player|opponent) sacrifices|enchanted creature)")
_MINE = re.compile(r"you control|your graveyard|from a graveyard|target creature card")
_OPP = re.compile(r"an opponent controls|any target|each opponent sacrifices|target (?:player|opponent) sacrifices|"
                  r"(?:each|all) (?:[\w-]+ ){0,3}?(?:creatures|permanents)")
_PLAYER_ONLY = re.compile(r"damage to (?:target|each) (?:opponent|player)|damage to that [^.]*controller")
_COUNTER = re.compile(r"counter target [^.]*spell")
_DEATH_PING = re.compile(r"when [^.]* dies, it deals 1 damage")
_NONCREATURE = re.compile(r"target (?:artifact|enchantment|artifact or enchantment|land)\b(?! or creature)")


def _clauses(text: str) -> list[str]:
    t = re.sub(r"\([^)]*\)", "", text or "").lower()
    out = []
    for c in re.split(r"[.\n•]|; ", t):
        c = c.strip()
        if ":" in c:          # abilita' attivata: conta solo l'effetto, non il costo ("exile this card: ...")
            c = c.split(":", 1)[1].strip()
        if c:
            out.append(c)
    return out


def is_removal(oracle: str) -> bool:
    cl = _clauses(oracle)
    # anche due frasi consecutive insieme: "choose target creature ... . its owner shuffles it into ..."
    joined = [a + " " + b for a, b in zip(cl, cl[1:]) if re.match(r"(its owner|its controller|that (creature|permanent)|it )", b)
              and "target" not in b]
    for c in cl + joined:
        if _DEATH_PING.search(c) or not _ACTION.search(c) or not _OPP_TARGET.search(c):
            continue
        if _PLAYER_ONLY.search(c) and not re.search(r"target (?:[\w-]+ ){0,4}?creature|any target", c):
            continue
        if _NONCREATURE.search(c) and not re.search(r"creature|planeswalker|nonland permanent", c):
            continue
        if _MINE.search(c) and not _OPP.search(c):
            continue
        if re.search(r"can't block", c) and not re.search(r"destroy|exile|damage|-\d+/-|fight", c):
            continue
        return True
    return False


def is_counter(oracle: str) -> bool:
    return any(_COUNTER.search(c) for c in _clauses(oracle))


def is_interaction(oracle: str, name: str | None = None, overrides: dict | None = None) -> bool:
    if overrides and name:
        if name in set(overrides.get("remove", [])):
            return False
        if name in set(overrides.get("add", [])):
            return True
    return is_removal(oracle) or is_counter(oracle)


def load_overrides(set_code: str) -> dict:
    """Eccezioni del set: chiave ``interaction`` in sets/<SET>.tags.yaml ({add: [...], remove: [...]})."""
    from ..synergy.tags import tags_path
    import yaml
    p = tags_path(set_code)
    if not p.is_file():
        return {}
    d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return d.get("interaction") or {}
