"""Catalogo delle carte per il motore: qualita' (dalla Fase 3), colori, tipo, costo.

La qualita' ``q`` di una carta e' la sua GIH WR bayesiana meno la GIH WR media del set: e' in
"punti di win rate" e vale 0 per una carta nella media.
"""

from __future__ import annotations

import itertools
import sqlite3
from dataclasses import dataclass, field

import numpy as np
from typing import Sequence
import pandas as pd

from ..stats.prior import PriorModel
from ..stats.ratings import Filters, ratings

COLORS = "WUBRG"
PAIRS = tuple("".join(p) for p in itertools.combinations(COLORS, 2))   # 10 archetipi a due colori


@dataclass(frozen=True)
class Card:
    name: str
    q: float                 # qualita' (punti di win rate sopra la media)
    q_sd: float              # incertezza della qualita'
    colors: str              # colori richiesti dal costo (per le terre: identita' di colore)
    mv: float
    is_land: bool
    is_basic: bool
    is_creature: bool
    rarity: str
    pips: str = ""           # simboli colorati del costo, es. "WWU" (per terre e splash)
    produces: str = ""       # per le terre non base: colori di mana prodotti (identita' di colore; WUBRG per
                             # le terre "di ogni colore" e per quelle che cercano una base)
    interaction: bool = False  # rimozione o contromagia (Fase 13, engine/interaction.py)
    needs: str = ""            # Fase 20: 'bite' / 'support' se ha bisogno di una propria creatura (engine/dependency.py)
    legendary: bool = False    # Fase 21: permanente leggendario (la seconda copia vale meno)

    def fixes(self, colors: str) -> bool:
        """Terra di fixing per un mazzo di questi colori: produce almeno due dei suoi colori."""
        return self.is_land and not self.is_basic and sum(c in colors for c in set(self.produces)) >= 2

    def castable_in(self, pair: str) -> bool:
        return all(c in pair for c in self.colors)


@dataclass
class CardBook:
    set_code: str
    format: str
    cards: dict[str, Card]
    baseline_gih: float
    arch_delta: dict[str, float] = field(default_factory=dict)   # win rate dell'archetipo - media
    arch_share: dict[str, float] = field(default_factory=dict)   # quota di mazzi per archetipo
    as_of: str | None = None

    def get(self, name: str) -> Card | None:
        return self.cards.get(name)

    def __contains__(self, name: str) -> bool:
        return name in self.cards


def _arch_stats(con: sqlite3.Connection, set_code: str, fmt: str, f: Filters, shrink: float = 2000.0
                ) -> tuple[dict[str, float], dict[str, float]]:
    """Win rate (ristretta verso la media) e quota dei mazzi a due colori principali."""
    sql = ("SELECT colors, SUM(n), SUM(w) FROM stat_decks WHERE set_code=? AND format=? AND snapshot_id="
           "(SELECT MAX(snapshot_id) FROM stat_decks WHERE set_code=? AND format=?)")
    args: list[object] = [set_code, fmt, set_code, fmt]
    if f.as_of:
        sql += " AND day <= ?"
        args.append(f.as_of)
    if f.since:
        sql += " AND day >= ?"
        args.append(f.since)
    rows = {r[0]: (r[1], r[2]) for r in con.execute(sql + " GROUP BY colors", args)}
    n_all = sum(n for n, _ in rows.values())
    if not n_all:
        return {p: 0.0 for p in PAIRS}, {p: 1 / len(PAIRS) for p in PAIRS}
    p0 = sum(w for _, w in rows.values()) / n_all
    delta, share = {}, {}
    n_pairs = sum(rows.get(p, (0, 0))[0] for p in PAIRS)
    for p in PAIRS:
        n, w = rows.get(p, (0, 0))
        delta[p] = (w + shrink * p0) / (n + shrink) - p0
        share[p] = (n + 50) / (n_pairs + 50 * len(PAIRS))
    return delta, share


_ANY_COLOR = ("mana of any color", "mana of any one color",
              "search your library for a basic land", "search your library for up to one basic land")


def _produces(m) -> str:
    text = (m.get("oracle_text") or "").lower()
    if any(s in text for s in _ANY_COLOR):
        return COLORS
    return m["color_identity"] or ""


def _pooled(con, set_code, f, t, pool_with):
    """Sostituisce gih_bayes e gih_sd con la media pesata tra formati (scarti dalla media di ciascun formato)."""
    base = t.cards.set_index("card")
    num = (base["gih_bayes"] - t.baseline_gih) / base["gih_sd"].clip(lower=1e-4) ** 2
    den = 1 / base["gih_sd"].clip(lower=1e-4) ** 2
    for fmt2, prior2 in pool_with:
        t2 = ratings(con, set_code, fmt2, f, prior=prior2)
        o = t2.cards.set_index("card").reindex(base.index)
        ok = o["gih_bayes"].notna() & o["gih_sd"].notna()
        w = (1 / o["gih_sd"].clip(lower=1e-4) ** 2).where(ok, 0.0)
        num = num + ((o["gih_bayes"] - t2.baseline_gih) * w).where(ok, 0.0)
        den = den + w
    cards = t.cards.copy()
    idx = cards["card"]
    cards["gih_bayes"] = (num / den).reindex(idx).to_numpy() + t.baseline_gih
    cards["gih_sd"] = (1 / np.sqrt(den)).reindex(idx).to_numpy()
    import dataclasses
    return dataclasses.replace(t, cards=cards)


def quality_skip_days() -> int:
    """Giorni iniziali del set esclusi dalla qualita' delle carte nel tool (revisione, punto 7):
    ``priors/quality_options.yaml`` (``skip_days``) se c'e', altrimenti 0 (come sempre)."""
    from ..config import ROOT
    p = ROOT / "priors" / "quality_options.yaml"
    if not p.is_file():
        return 0
    import yaml
    return int((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("skip_days", 0))


def quality_since(con: sqlite3.Connection, set_code: str, fmt: str, skip_days: int, as_of: str | None = None,
                  min_drafts: int | None = None, log=None) -> tuple[str | None, dict]:
    """Primo giorno dei dati per la qualita' delle carte senza i primi ``skip_days`` giorni del set (il piu' presto
    tra i formati, ``affinity.set_start_day``). Ripiego come per il modello dei pick: se dopo l'esclusione (e fino
    a ``as_of``) restano dati per meno di ``MIN_DRAFTS`` draft (prese nei draft data / carte per draft), si usano
    anche i primi giorni. Restituisce ``since`` (o ``None``) e un riassunto."""
    from .affinity import MIN_DRAFTS, set_start_day, shift_day
    info: dict = {"skip_days": skip_days, "applied": False}
    if not skip_days:
        return None, info
    start = set_start_day(set_code, con)
    info["start_day"] = start
    if start is None:
        return None, info
    since = shift_day(start, skip_days)
    sql = "SELECT SUM(n_taken) FROM stat_picks WHERE set_code=? AND format=? AND day >= ?"
    args: list[object] = [set_code, fmt, since]
    if as_of:
        sql += " AND day <= ?"
        args.append(as_of)
    sql += " AND snapshot_id=(SELECT MAX(snapshot_id) FROM stat_picks WHERE set_code=? AND format=?)"
    args += [set_code, fmt]
    taken = con.execute(sql, args).fetchone()[0] or 0
    from ..config import format_for
    n_drafts = taken / max(format_for(fmt, set_code).pool_size, 1)
    info["drafts_after"] = int(n_drafts)
    need = MIN_DRAFTS if min_drafts is None else min_drafts
    if n_drafts < need:
        if log:
            log(f"{set_code} {fmt}: senza i primi {skip_days} giorni del set restano dati per circa {int(n_drafts)} "
                f"draft (ne servono {need}): la qualita' delle carte usa anche i primi giorni")
        return None, info
    info["applied"] = True
    return since, info


def load_book(con: sqlite3.Connection, set_code: str, fmt: str, *, prior: PriorModel | None,
              as_of: str | None = None, half_life: float | None = None,
              pool_with: Sequence[tuple[str, PriorModel | None]] = (), skip_days: int | None = None,
              log=None) -> CardBook:
    """``pool_with``: altri formati (con il loro prior) da cui prendere anche la qualita' delle carte. La qualita'
    e' la media delle stime dei formati pesata con l'inverso della varianza (Fase 15: la win rate in mano di una
    carta e' la stessa grandezza in Premier e Pick Two, FRA correlazione 0,95 con massimo atteso 0,96).

    ``skip_days`` (revisione, punto 7): giorni iniziali del set esclusi dai dati di qualita' (game data e draft
    data, anche dei formati in ``pool_with``) e dalle win rate per coppia; ``None`` = opzione del tool
    (``quality_skip_days``, oggi 0).

    ``half_life``: se il set indica ``half_life`` per il formato in ``sets/<SET>.yaml``, vale quella."""
    skip_days = quality_skip_days() if skip_days is None else skip_days
    from ..config import half_life_for
    half_life = half_life_for(set_code, fmt, half_life)     # eccezione del set (es. TRK: nessun decadimento)
    since, _ = quality_since(con, set_code, fmt, skip_days, as_of, log=log)
    f = Filters(as_of=as_of, half_life=half_life, since=since)
    t = ratings(con, set_code, fmt, f, prior=prior)
    if pool_with:
        t = _pooled(con, set_code, f, t, pool_with)
    meta = pd.read_sql_query(
        "SELECT name AS card, cost_colors, color_identity, mv, is_land, is_creature, type_line, rarity, "
        "pip_w, pip_u, pip_b, pip_r, pip_g, oracle_text FROM cards WHERE set_code=?", con, params=[set_code]).set_index("card")
    q = (t.cards.set_index("card")["gih_bayes"] - t.baseline_gih).to_dict()
    sd = t.cards.set_index("card")["gih_sd"].to_dict()
    from .interaction import is_interaction, load_overrides
    from .dependency import needs_creature
    over = load_overrides(set_code)
    cards = {}
    for name, m in meta.iterrows():
        basic = "Basic Land" in (m["type_line"] or "")
        land = bool(m["is_land"])
        cols = (m["color_identity"] if land else m["cost_colors"]) or ""
        qq = q.get(name, np.nan)
        pips = "".join(c * int(m[f"pip_{c.lower()}"] or 0) for c in COLORS)
        cards[name] = Card(name, 0.0 if basic or qq != qq else float(qq),
                           0.0 if basic else float(sd.get(name, 0.0) or 0.0), "" if basic else cols,
                           float(m["mv"] or 0), land, basic, bool(m["is_creature"]), m["rarity"] or "",
                           pips, _produces(m) if land and not basic else "",
                           (not land) and is_interaction(m["oracle_text"] or "", name, over),
                           needs_creature(m["oracle_text"], m["type_line"], bool(m["is_creature"]), land),
                           (not land) and "Legendary" in (m["type_line"] or ""))
    delta, share = _arch_stats(con, set_code, fmt, f)
    return CardBook(set_code, fmt, cards, t.baseline_gih or 0.0, delta, share, as_of)
