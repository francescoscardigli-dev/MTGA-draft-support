"""Progressione del draft: una sola formula per stima, verifiche e uso dal vivo (revisione, B13).

La progressione e' l'indice del turno di pick (0 al primo turno, ``total_picks - 1`` all'ultimo) diviso per
``total_picks - 1``: 0 al primo pick, 1 all'ultimo. Il turno si ricava da busta e pick (dati 17Lands, 0-based)
oppure dalla dimensione del pool (dal vivo: carte gia' prese / carte per turno).

Le funzioni accettano scalari o array numpy (``affinity.read_picks`` le usa su colonne intere).
"""
from __future__ import annotations

import numpy as np


def _den(fmt) -> int:
    return max(fmt.total_picks - 1, 1)


def turn_index(fmt, pack_number, pick_number):
    """Indice del turno nel draft (0-based) da busta e pick 0-based."""
    return pack_number * fmt.picks_per_pack + pick_number


def of_turn(fmt, turn):
    """Progressione di un turno (anche frazionario o array); mai sopra 1."""
    x = turn / _den(fmt)
    if isinstance(x, np.ndarray):
        return np.minimum(x, 1.0)
    return min(x, 1.0)


def of_pick(fmt, pack_number, pick_number):
    """Progressione da busta e pick (0-based), come nei draft data 17Lands."""
    return of_turn(fmt, turn_index(fmt, pack_number, pick_number))


def of_pool(fmt, pool_size: int, picks_per_turn: int | None = None) -> float:
    """Progressione dalla dimensione del pool (dal vivo): i turni gia' fatti sono pool / carte per turno."""
    n = picks_per_turn or fmt.picks_per_turn
    return of_turn(fmt, pool_size / n)


def turn_of(fmt, progress):
    """Inversa: indice del turno (intero) da una progressione."""
    t = np.rint(np.asarray(progress, dtype=float) * _den(fmt)).astype(int)
    return int(t) if t.ndim == 0 else t


def turn_in_pack(fmt, progress):
    """Turno dentro la busta (0-based) da una progressione."""
    return turn_of(fmt, progress) % fmt.picks_per_pack
