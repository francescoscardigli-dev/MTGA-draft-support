"""Chiavi delle cache delle verifiche (revisione, B3).

Le cache in ``data/imitation`` e ``data/affinity`` (``_verifica_``, ``_campione``) dipendono da piu' cose del
solo set, formato e taglio: set dei prior, numero di draft di stima e di verifica, draft esclusi, opzioni di
campionamento e codice che calcola le variabili. Tutto entra in una firma corta nel nome del file, cosi' una
verifica con altri parametri non riusa in silenzio variabili vecchie.

``CODE_VERSION``: da alzare quando cambia il codice che produce le variabili in cache (``collect``,
``read_picks``, ``rebuild_pools``, la stima del modello dei pick).
"""
from __future__ import annotations

import hashlib
import json

CODE_VERSION = "2026-12-04b"   # b: pool ricostruiti in read_picks (punto 4)


def ids_hash(ids) -> str:
    """Firma di un insieme di draft id (ordine indifferente)."""
    h = hashlib.sha1()
    for x in sorted(set(map(str, ids or ()))):
        h.update(x.encode())
        h.update(b"\n")
    return h.hexdigest()[:12]


def key(**parts) -> str:
    """Firma corta (10 caratteri esadecimali) delle parti date, piu' la versione del codice."""
    parts = dict(parts, code=CODE_VERSION)
    raw = json.dumps(parts, sort_keys=True, default=str)
    return hashlib.sha1(raw.encode()).hexdigest()[:10]
