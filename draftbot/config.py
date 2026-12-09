"""Caricamento e validazione delle config di set e formato.

Il motore non conosce nessun set: tutto cio' che dipende dal set o dal formato
arriva da ``sets/<codice>.yaml`` e ``formats/<nome>.yaml``.
"""

from __future__ import annotations

import re

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
SETS_DIR = ROOT / "sets"
FORMATS_DIR = ROOT / "formats"


class ConfigError(ValueError):
    """Config mancante o non valida."""


@dataclass(frozen=True)
class FormatConfig:
    name: str
    display_name: str
    seventeenlands_event_type: str
    arena_event_prefixes: tuple[str, ...]
    pod_size: int
    packs: int
    pack_size: int
    picks_per_turn: int
    pass_directions: tuple[str, ...]
    best_of: int
    # Fase 15: altri formati da cui prendere anche la qualita' delle carte (stessa grandezza: GIH WR)
    quality_also_from: tuple[str, ...] = ()
    # fine dell'evento: vittorie o sconfitte massime (0 = sconosciute); servono allo storico dei draft
    event_max_wins: int = 0
    event_max_losses: int = 0

    def __post_init__(self) -> None:
        if self.pod_size < 2:
            raise ConfigError(f"{self.name}: pod_size deve essere >= 2")
        if self.picks_per_turn < 1 or self.pack_size % self.picks_per_turn:
            raise ConfigError(f"{self.name}: pack_size deve essere multiplo di picks_per_turn")
        if len(self.pass_directions) != self.packs:
            raise ConfigError(f"{self.name}: serve una direzione di passaggio per busta")
        if any(d not in ("left", "right") for d in self.pass_directions):
            raise ConfigError(f"{self.name}: direzioni ammesse: left, right")

    @property
    def picks_per_pack(self) -> int:
        """Numero di turni di pick per busta (indice 0-based da 0 a picks_per_pack-1)."""
        return self.pack_size // self.picks_per_turn

    def pack_size_at(self, pick_index: int) -> int:
        """Carte presenti nella busta al pick ``pick_index`` (0-based)."""
        if not 0 <= pick_index < self.picks_per_pack:
            raise ValueError(f"pick fuori range: {pick_index}")
        return self.pack_size - pick_index * self.picks_per_turn

    def wheel_picks(self) -> list[int]:
        """Pick (0-based) in cui torna una busta gia' vista: multipli di pod_size."""
        return list(range(self.pod_size, self.picks_per_pack, self.pod_size))

    def first_seen_pick(self, pick_index: int) -> int | None:
        """Pick in cui si e' vista per la prima volta la busta di ``pick_index``, se e' una wheel."""
        return pick_index - self.pod_size if pick_index >= self.pod_size else None

    @property
    def total_picks(self) -> int:
        return self.packs * self.picks_per_pack

    @property
    def pool_size(self) -> int:
        return self.total_picks * self.picks_per_turn


@dataclass(frozen=True)
class SetConfig:
    code: str
    name: str
    scryfall_sets: tuple[str, ...]
    seventeenlands_expansion: str
    formats: tuple[str, ...]
    arena_id_sources: tuple[str, ...]
    release_date: str | None = None
    name_aliases: dict[str, str | None] = field(default_factory=dict)
    mechanics: tuple[str, ...] = ()
    archetypes: tuple[Any, ...] = ()
    synergy_tags_file: str | None = None
    # eccezioni ai parametri di un formato per questo set (es. buste da 13 carte): {formato: {campo: valore}}
    format_overrides: dict[str, dict[str, Any]] = field(default_factory=dict)
    # emivita del decadimento dei game data per formato (giorni; None = nessun decadimento), al posto di quella
    # di priors/<formato>.yaml; un formato assente usa quella del prior
    half_life: dict[str, float | None] = field(default_factory=dict)


_ARENA_SOURCES = {"arena_card_database", "seventeenlands", "scryfall"}


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigError(f"file di config non trovato: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ConfigError(f"config non valida (atteso un dizionario): {path}")
    return data


def _require(data: dict[str, Any], keys: list[str], path: Path) -> None:
    missing = [k for k in keys if k not in data]
    if missing:
        raise ConfigError(f"{path.name}: campi mancanti: {', '.join(missing)}")


def load_format(name: str, formats_dir: Path = FORMATS_DIR) -> FormatConfig:
    path = formats_dir / f"{name}.yaml"
    d = _load_yaml(path)
    keys = [
        "name", "display_name", "seventeenlands_event_type", "arena_event_prefixes",
        "pod_size", "packs", "pack_size", "picks_per_turn", "pass_directions", "best_of",
    ]
    _require(d, keys, path)
    if d["name"] != name:
        raise ConfigError(f"{path.name}: name '{d['name']}' diverso dal nome del file")
    return FormatConfig(
        name=d["name"],
        display_name=d["display_name"],
        seventeenlands_event_type=d["seventeenlands_event_type"],
        arena_event_prefixes=tuple(d["arena_event_prefixes"]),
        pod_size=int(d["pod_size"]),
        packs=int(d["packs"]),
        pack_size=int(d["pack_size"]),
        picks_per_turn=int(d["picks_per_turn"]),
        pass_directions=tuple(d["pass_directions"]),
        best_of=int(d["best_of"]),
        quality_also_from=tuple(d.get("quality_also_from") or ()),
        event_max_wins=int(d.get("event_max_wins") or 0),
        event_max_losses=int(d.get("event_max_losses") or 0),
    )


def load_set(code: str, sets_dir: Path = SETS_DIR, formats_dir: Path = FORMATS_DIR) -> SetConfig:
    code = code.upper()
    path = sets_dir / f"{code}.yaml"
    d = _load_yaml(path)
    _require(d, ["code", "name", "scryfall_sets", "seventeenlands_expansion", "formats", "arena_id_sources"], path)
    if str(d["code"]).upper() != code:
        raise ConfigError(f"{path.name}: code '{d['code']}' diverso dal nome del file")
    unknown = set(d["arena_id_sources"]) - _ARENA_SOURCES
    if unknown:
        raise ConfigError(f"{path.name}: fonti arena_id sconosciute: {sorted(unknown)}")
    for f in d["formats"]:
        load_format(f, formats_dir)  # valida che il formato esista
    return SetConfig(
        code=code,
        name=d["name"],
        scryfall_sets=tuple(s.lower() for s in d["scryfall_sets"]),
        seventeenlands_expansion=d["seventeenlands_expansion"],
        formats=tuple(d["formats"]),
        arena_id_sources=tuple(d["arena_id_sources"]),
        release_date=str(d["release_date"]) if d.get("release_date") else None,
        name_aliases=dict(d.get("name_aliases") or {}),
        mechanics=tuple(d.get("mechanics") or ()),
        archetypes=tuple(d.get("archetypes") or ()),
        synergy_tags_file=d.get("synergy_tags_file"),
        format_overrides=_check_overrides(d.get("format_overrides") or {}, path, formats_dir),
        half_life=_check_half_life(d.get("half_life") or {}, path, d["formats"]),
    )


def _check_half_life(hl: dict, path: Path, formats) -> dict[str, float | None]:
    out: dict[str, float | None] = {}
    for f, v in hl.items():
        if f not in formats:
            raise ConfigError(f"{path.name}: half_life.{f}: formato non tra quelli del set")
        if v is not None and (not isinstance(v, (int, float)) or v <= 0):
            raise ConfigError(f"{path.name}: half_life.{f}: serve un numero di giorni positivo o null")
        out[f] = None if v is None else float(v)
    return out


def half_life_for(set_code: str, fmt: str, default: float | None) -> float | None:
    """Emivita da usare per i game data di un set: quella del set se indicata, altrimenti ``default``."""
    try:
        cfg = load_set(set_code)
    except Exception:
        return default
    return cfg.half_life[fmt] if fmt in cfg.half_life else default


_OVERRIDABLE = {"pod_size", "packs", "pack_size", "picks_per_turn", "pass_directions"}


def _check_overrides(ov: dict[str, Any], path: Path, formats_dir: Path) -> dict[str, dict[str, Any]]:
    for f, fields in ov.items():
        bad = set(fields) - _OVERRIDABLE
        if bad:
            raise ConfigError(f"{path.name}: format_overrides.{f}: campi non modificabili {sorted(bad)}")
        _apply(load_format(f, formats_dir), fields)  # valida i valori
    return {f: dict(v) for f, v in ov.items()}


def _apply(fmt: FormatConfig, fields: dict[str, Any]) -> FormatConfig:
    from dataclasses import replace
    vals = {k: (tuple(v) if k == "pass_directions" else int(v)) for k, v in fields.items()}
    return replace(fmt, **vals)   # __post_init__ ricontrolla la coerenza


@lru_cache(maxsize=256)
def format_for(name: str, set_code: str | None = None, sets_dir: Path = SETS_DIR,
               formats_dir: Path = FORMATS_DIR) -> FormatConfig:
    """Config del formato con le eventuali eccezioni del set (es. EOE: buste Premier da 13 carte)."""
    fmt = load_format(name, formats_dir)
    if not set_code:
        return fmt
    try:
        cfg = load_set(set_code, sets_dir, formats_dir)
    except ConfigError:
        return fmt
    ov = cfg.format_overrides.get(name)
    return _apply(fmt, ov) if ov else fmt


_CONFIG_NAME = re.compile(r"^[A-Za-z0-9_]+$")


def available_sets(sets_dir: Path = SETS_DIR) -> list[str]:
    # nomi validi soltanto: copie come "TRK 2.yaml" (create da macOS copiando sopra una cartella) si ignorano
    return sorted(p.stem for p in sets_dir.glob("*.yaml") if _CONFIG_NAME.match(p.stem))


def available_formats(formats_dir: Path = FORMATS_DIR) -> list[str]:
    return sorted(p.stem for p in formats_dir.glob("*.yaml") if _CONFIG_NAME.match(p.stem))
