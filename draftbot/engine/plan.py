"""Piano del draft a ogni pick (Fase 16, richiesta dell'utente del 2026-11-29).

A ogni pick il tool deve dire cosa si sta costruendo, cosa e' aperto e cosa e' chiuso, e se un cambio di coppia e'
plausibile, contando quante carte gia' prese sono utilizzabili nella nuova coppia.

- **coppia che si costruisce**: la migliore per valore del mazzo proiettato senza i segnali (pool + carte future
  medie), cioe' quella che il pool sostiene;
- **mazzo atteso** per coppia: valore del mazzo proiettato con i segnali (le carte future di una coppia aperta
  valgono di piu', ``signals.future_shift``), in punti rispetto alla coppia che si costruisce;
- **apertura**: somma, sui due colori, dell'offerta in piu' o in meno del previsto per pick;
- **utilizzabili**: magie del pool giocabili nella coppia e sopra la soglia di carta giocabile.

Avviso di cambio solo quando il motore lo vede: la coppia migliore con i segnali non e' quella che si costruisce.
Se la coppia piu' aperta non conviene, una riga spiega perche' (decisione dell'utente).
Nessun dato di set: tutto viene dal proiettore e dai segnali.
"""

from __future__ import annotations

from typing import Sequence

from .book import PAIRS, Card
from .signals import PLAYABLE

MIN_POOL = 4            # prima non c'e' ancora un pool da cui partire
OPEN_MARGIN = 0.005     # apertura (frazione: 0,5 punti di qualita' per pick) oltre la coppia attuale per spiegare il no
ROWS = 4
MIN_GAIN = 0.002        # avviso di cambio solo oltre 0,2 punti di mazzo atteso (sotto e' rumore del modello)


def _usable(pool: Sequence[Card], pair: str) -> int:
    return sum(1 for c in pool if not c.is_land and c.castable_in(pair) and c.q > PLAYABLE)


def draft_plan(projector, pool: Sequence[Card], probs: dict[str, float], shift: dict[str, float] | None,
               colors_open: dict[str, float] | None, pairs_open: dict[str, float] | None = None) -> dict | None:
    """``pairs_open``: apertura misurata per coppia (Fase 16); se manca, somma dei due colori."""
    if len(pool) < MIN_POOL:
        return None
    old = projector.shift
    try:
        projector.shift = {}
        base = projector.arch_values(pool)
        projector.shift = shift or {}
        sig = projector.arch_values(pool) if shift else base
    finally:
        projector.shift = old
    opn = (dict(pairs_open) if pairs_open else
           {a: sum((colors_open or {}).get(c, 0.0) for c in a) for a in PAIRS})
    building = max(PAIRS, key=lambda a: base[a])
    best = max(PAIRS, key=lambda a: sig[a])
    rows = [{"pair": a, "prob": float(probs.get(a, 0.0)), "expected": float(sig[a] - sig[building]),
             "open": float(opn[a]), "usable": _usable(pool, a)}
            for a in sorted(PAIRS, key=lambda a: -sig[a])[:ROWS]]
    alert = note = None
    if best != building and sig[best] - sig[building] > MIN_GAIN:
        alert = (f"cambio plausibile: {best} e' aperta ({opn[best] * 100:+.1f}), {_usable(pool, best)} carte gia' "
                 f"utilizzabili, mazzo atteso {(sig[best] - sig[building]) * 100:+.2f} punti rispetto a {building}")
    else:
        most = max(PAIRS, key=lambda a: opn[a])
        if most != building and opn[most] - opn[building] >= OPEN_MARGIN:
            note = (f"{most} e' piu' aperta ({opn[most] * 100:+.1f} contro {opn[building] * 100:+.1f}) ma ha {_usable(pool, most)} "
                    f"carte utilizzabili contro {_usable(pool, building)}: mazzo atteso "
                    f"{(sig[most] - sig[building]) * 100:+.2f} punti rispetto a {building}")
    return {"building": building, "usable": _usable(pool, building), "open": float(opn[building]),
            "rows": rows, "alert": alert, "note": note}
