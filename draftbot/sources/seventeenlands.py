"""Dataset pubblici di 17Lands (CC BY 4.0).

Si usano SOLO i file elencati in https://www.17lands.com/public_datasets e il file pubblico
cards.csv. Gli endpoint che alimentano le pagine del sito (/api/card_data, /card_ratings/data,
/color_ratings/data) sono riservati a 17Lands.com e non vanno usati.
"""

from __future__ import annotations

import csv
import gzip
import io
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .. import net

INDEX_URL = "https://www.17lands.com/api/public_datasets"
CARDS_CSV_URL = "https://data.17landscapes.com/analysis_data/cards/cards.csv"
ATTRIBUTION = "Dati: 17Lands (https://www.17lands.com), licenza CC BY 4.0"

CARD_PREFIXES = {
    "draft": ("pack_card_", "pool_"),
    "game": ("deck_", "sideboard_", "opening_hand_", "drawn_", "tutored_"),
}


@dataclass(frozen=True)
class Dataset:
    expansion: str
    event_type: str
    kind: str  # draft | game | replay
    url: str
    last_updated: str
    # se diverso da event_type: il file e' quello di questo evento "combinato" e va filtrato su event_type
    source_event: str = ""

    @property
    def filtered(self) -> bool:
        return bool(self.source_event) and self.source_event != self.event_type

    @property
    def local_name(self) -> str:
        """Nome della copia locale: quello del file dell'evento, anche quando viene da un file combinato."""
        name = self.url.rsplit("/", 1)[-1]
        return name.replace(f".{self.source_event}.", f".{self.event_type}.") if self.filtered else name


COMBINED_SUFFIX = "Combined"


def list_datasets() -> list[Dataset]:
    """Dataset dell'indice pubblico.

    Da TRK (2026-12-08) 17Lands pubblica il Premier solo come ``PremierDraftCombined`` (righe con
    ``event_type`` PremierDraft e ContenderDraft). Se per un set c'e' solo la voce combinata, si espone
    anche come ``PremierDraft``, da filtrare sulle righe di quell'evento (``Dataset.filtered``).
    """
    out = []
    for e in net.get_json(INDEX_URL):
        for kind, url in (e.get("urls") or {}).items():
            out.append(Dataset(e["expansion"], e["event_type"], kind, url, e.get("last_updated", "")))
    have = {(d.expansion.upper(), d.event_type, d.kind) for d in out}
    for d in list(out):
        base = d.event_type[:-len(COMBINED_SUFFIX)]
        if d.event_type.endswith(COMBINED_SUFFIX) and base and (d.expansion.upper(), base, d.kind) not in have:
            out.append(Dataset(d.expansion, base, d.kind, d.url, d.last_updated, source_event=d.event_type))
    return out


def filter_event(src: Path, dest: Path, event_type: str, chunksize: int = 20000) -> tuple[int, int]:
    """Copia in ``dest`` (gzip) solo le righe di ``src`` con quell'``event_type``; restituisce (tenute, lette).

    I valori restano come nel file originale (letti come testo).
    """
    import pandas as pd
    tmp = dest.with_suffix(dest.suffix + ".part")
    kept = total = 0
    with gzip.open(tmp, "wt", newline="", encoding="utf-8") as g:
        first = True
        for ch in pd.read_csv(src, chunksize=chunksize, dtype=str, keep_default_na=False):
            total += len(ch)
            ch = ch[ch["event_type"] == event_type]
            kept += len(ch)
            ch.to_csv(g, index=False, header=first)
            first = False
    tmp.replace(dest)
    return kept, total


def download(url: str, dest: Path) -> Path:
    tmp = dest.with_suffix(dest.suffix + ".part")
    with net.request(url, timeout=600) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f)
    tmp.replace(dest)
    return dest


def remote_signature(url: str) -> dict[str, str] | None:
    """Data di modifica e dimensione del file sul server (richiesta HEAD), o None se non disponibili.

    Serve a riconoscere un file ripubblicato: la data ``last_updated`` dell'indice non sempre cambia
    quando 17Lands ricarica i file (verificato il 2026-12-03 su FRA).
    """
    try:
        with net.request(url, method="HEAD", timeout=30, retries=1) as r:
            sig = {"last_modified": r.headers.get("Last-Modified", ""),
                   "content_length": r.headers.get("Content-Length", "")}
    except (net.NetError, OSError):
        return None
    return sig if any(sig.values()) else None


def read_cards_csv(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def header_from_gzip_stream(stream: io.BufferedIOBase) -> list[str]:
    with gzip.open(stream, "rt", newline="", encoding="utf-8") as g:
        return next(csv.reader(g))


def remote_header(url: str) -> list[str]:
    """Legge solo l'intestazione di un dataset remoto, senza scaricarlo tutto."""
    with net.request(url, timeout=120) as r:
        return header_from_gzip_stream(r)


def card_names_from_header(header: list[str], kind: str = "draft") -> list[str]:
    prefix = CARD_PREFIXES[kind][0]
    return [c[len(prefix):] for c in header if c.startswith(prefix)]


def dataset_meta(ds: Dataset) -> dict[str, Any]:
    meta = {"expansion": ds.expansion, "event_type": ds.event_type, "kind": ds.kind,
            "url": ds.url, "last_updated": ds.last_updated}
    if ds.filtered:
        meta["source_event"] = ds.source_event
    return meta


def remote_first_pack_size(url: str, max_rows: int = 3000) -> int | None:
    """Dimensione piu' frequente della busta al primo pick, leggendo solo l'inizio del file remoto."""
    from collections import Counter
    with net.request(url, timeout=120) as r, gzip.open(r, "rt", newline="", encoding="utf-8") as g:
        rd = csv.reader(g)
        header = next(rd)
        pick_i = header.index("pick_number")
        pack_i = [i for i, c in enumerate(header) if c.startswith("pack_card_")]
        sizes: Counter = Counter()
        for n, row in enumerate(rd):
            if n >= max_rows:
                break
            if row[pick_i] == "0":
                sizes[sum(int(row[i] or 0) for i in pack_i)] += 1
    return sizes.most_common(1)[0][0] if sizes else None
