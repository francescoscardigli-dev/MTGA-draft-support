"""Proiezione del mazzo finale a meta' draft e probabilita' degli archetipi.

Per ogni archetipo a (coppia di colori) il mazzo finale atteso e' formato dalle migliori 23 carte tra:
- le carte del pool giocabili in a;
- le carte attese dai pick futuri: pick rimasti x quota di pick che finisce nel mazzo, con la qualita'
  del profilo di un mazzo tipico (in proporzione: se arriveranno m carte, si prendono m posti del
  profilo distribuiti uniformemente);
- se non basta, carte di riempimento con la qualita' dell'ultimo posto del profilo.

Il valore E_a del mazzo proiettato usa i coefficienti del valutatore di mazzo per qualita' media,
top 3 e forza dell'archetipo. Curva, terre e splash non sono proiettabili a meta' draft e qui non
entrano (contano nella costruzione del mazzo).

Probabilita' degli archetipi:  P(a | pool) proporzionale a  quota_a * exp(lambda(t) * E_a),
con lambda che cresce col procedere del draft (t = carte nel pool / carte totali), stimato per massima
verosimiglianza sui colori finali dei mazzi reali (vedi fit_lambda).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Sequence

import numpy as np

from ..config import FormatConfig
from .book import PAIRS, Card, CardBook
from .deckmodel import DECK_SLOTS, FIX_CAP, DeckModel

N_BUCKETS = 10
PICK_INTERACTION = False   # Fase 13: interazione nel valore dei pick (vedi docs/phase13_report.md)
INTER_TARGET = 5.0         # obiettivo di interazioni nel mazzo per il valore al pick


@dataclass
class ArchetypeModel:
    lambdas: list[float]                      # per decimo di avanzamento del draft
    mix: list[float] | None = None            # quota "cambio di strada" per decimo (miscela con le quote)
    tiebreak: float = 0.0                     # peso del termine secondario (vedi Projector.secondary)
    early_temp: float = 1.0                   # moltiplicatore di lambda nella prima busta (impegno sui colori)
    early_until: float = 1 / 3                # fino a che frazione del draft vale early_temp
    log_likelihood: float | None = None
    n_samples: int = 0
    notes: list[str] = field(default_factory=list)

    def lam(self, progress: float) -> float:
        i = min(int(progress * N_BUCKETS), N_BUCKETS - 1)
        return self.lambdas[i] * (self.early_temp if progress < self.early_until else 1.0)

    def eps(self, progress: float) -> float:
        if not self.mix:
            return 0.0
        return self.mix[min(int(progress * N_BUCKETS), N_BUCKETS - 1)]


class Projector:
    def __init__(self, book: CardBook, model: DeckModel, fmt: FormatConfig, arch: ArchetypeModel | None = None):
        self.book, self.model, self.fmt = book, model, fmt
        self.arch = arch or ArchetypeModel([0.0] * N_BUCKETS)
        self.profile = np.asarray(model.profile, dtype=float)
        self.c_mean = model.coef["mean_q"]
        self.c_top = model.coef["top3"]
        self.c_arch = model.coef["arch"]
        self.synergy = None      # SynergyRuntime opzionale (Fase 5): entra nel punteggio
        self.synergy_info = None  # SynergyRuntime solo per spiegare (temi delle carte)
        self.connections = None   # ConnectionsRuntime (Fase 11): qualita' per coppia, payoff ed enabler
        self.fix_scale = 1.0      # Fase 17: fattore sul valore delle terre di fixing al pick (verifica in fixcheck)
        # Fase 13: interazione (rimozioni, contromagie) nel mazzo proiettato, con il coefficiente del valutatore
        self.c_inter = max(model.coef.get("n_inter", 0.0), 0.0)
        self.c_splash_inter = max(model.coef.get("splash_inter", 0.0), 0.0)
        # al pick l'interazione peggiora l'accordo con i giocatori forti (Fase 13: FRA Premier top-1 da 50,6% a
        # 44,5%, Pick Two da 35,8% a 33,4%): resta nel costruttore di mazzi, qui solo su richiesta
        self.use_interaction = PICK_INTERACTION and self.c_inter > 0
        self.use_offcolor = PICK_INTERACTION and self.c_inter > 0
        self._inter_rate: dict[str, float] | None = None
        # obiettivo di interazioni (idea dell'utente): una rimozione vale c_inter finche' il mazzo proiettato ne ha
        # meno di inter_target, poi 0. None = lineare (come nel valutatore di mazzo)
        self.inter_target: float | None = INTER_TARGET
        self.shift: dict[str, float] = {}   # spostamento delle carte future per archetipo (segnali, signals.py)
        self.copies: dict | None = None      # Fase 21: penalita' per le copie in piu' di leggendari (copies.py)

    # -- valore del mazzo proiettato -----------------------------------------------------------
    def future_values(self, n_pool: int) -> np.ndarray:
        remaining = max(0, self.fmt.pool_size - n_pool)
        m = remaining * self.model.playable_share
        if m <= 0:
            return np.empty(0)
        if m >= DECK_SLOTS:
            return self.profile.copy()
        k = int(np.floor(m))
        frac = m - k
        pos = ((np.arange(k) + 0.5) * DECK_SLOTS / max(m, 1e-9)).astype(int).clip(0, DECK_SLOTS - 1)
        vals = list(self.profile[pos])
        if frac > 0:  # parte frazionaria: una carta "a meta'" (valore pesato verso il riempimento)
            vals.append(frac * self.profile[min(int((k + 0.5) * DECK_SLOTS / m), DECK_SLOTS - 1)]
                        + (1 - frac) * self.profile[-1])
        return np.array(vals)

    def deck_value(self, values: np.ndarray, pair: str) -> float:
        # una carta peggiore del riempimento non si gioca: si prendono le 23 migliori tra carte e riempimento
        v = np.sort(np.concatenate([values, np.full(DECK_SLOTS, self.profile[-1])]))[::-1][:DECK_SLOTS]
        return self.c_mean * v.mean() + self.c_top * v[:3].mean() + self.c_arch * self.book.arch_delta.get(pair, 0.0)

    def pool_values(self, pool: Sequence[Card], pair: str) -> np.ndarray:
        # solo magie: le terre non occupano i 23 posti delle magie, valgono per il fixing
        cx = self.connections
        cards = [c for c in pool if not c.is_land and c.castable_in(pair)]
        if cx is not None and cx.use_pair:
            vals = np.array([c.q + cx.dev(c.name, pair) for c in cards], dtype=float)
        else:
            vals = np.array([c.q for c in cards], dtype=float)
        if self.copies and self.copies.get("legend") and len(cards):
            # Fase 21: una copia in piu' di un leggendario vale meno; la penalita' (frazione di win rate) diventa
            # qualita' di una carta su DECK_SLOTS con il coefficiente della qualita' media
            from .copies import extra_legendary
            extra = np.array(extra_legendary(cards))
            if extra.any() and self.c_mean > 0:
                vals = vals + extra * self.copies["legend"] * DECK_SLOTS / self.c_mean
        return vals

    def fixing_value(self, cards: Sequence[Card], pair: str) -> float:
        """Valore delle terre di fixing nell'archetipo ``pair`` (Fase 10).

        Il mazzo finale puo' essere a 2 colori, a 2 colori con splash o a 3 colori (quote dai mazzi del
        formato). Nel primo caso contano le terre che producono entrambi i colori; negli altri quelle che
        producono almeno 2 dei 3 colori, con il terzo colore ugualmente probabile tra i 3 rimasti.
        Coefficienti dal valutatore di mazzo, negativi trattati come 0, fino a FIX_CAP terre.
        """
        lands = [c for c in cards if c.is_land and not c.is_basic and c.produces]
        coef, share = self.model.coef, self.model.type_share or {}
        c2, cs, c3 = (max(coef.get(k, 0.0), 0.0) for k in ("fix_2c", "fix_splash", "fix_3c"))
        if not lands or not (c2 or cs or c3):
            return 0.0
        n2 = min(sum(c.fixes(pair) for c in lands), FIX_CAP)
        others = [x for x in "WUBRG" if x not in pair]
        n3 = float(np.mean([min(sum(c.fixes(pair + x) for c in lands), FIX_CAP) for x in others]))
        return (share.get("2c", 0.0) * c2 * n2
                + (share.get("splash", 0.0) * cs + share.get("3c", 0.0) * c3) * n3)

    def inter_rate(self, pair: str) -> float:
        """Quota di interazione tra le carte giocabili in ``pair`` (pesate per frequenza di rarita')."""
        if self._inter_rate is None:
            w = {"common": 10.0, "uncommon": 3.0, "rare": 1.0, "mythic": 0.5}
            cards = [c for c in self.book.cards.values() if not c.is_land]
            self._inter_rate = {}
            for a in PAIRS:
                ok = [c for c in cards if c.castable_in(a)]
                tot = sum(w.get(c.rarity, 3.0) for c in ok) or 1.0
                self._inter_rate[a] = sum(w.get(c.rarity, 3.0) for c in ok if c.interaction) / tot
        return self._inter_rate[pair]

    def interaction_value(self, cards: Sequence[Card], pair: str, n_future: float, scale: float) -> float:
        """Rimozioni e contromagie nel mazzo proiettato (Fase 13), piu' quelle fuori colore giocabili in splash."""
        v = 0.0
        if self.use_interaction:
            n = sum(c.interaction for c in cards if not c.is_land and c.castable_in(pair))
            proj = n * scale + n_future * self.inter_rate(pair)
            v += self.c_inter * (min(proj, self.inter_target) if self.inter_target else proj)
        if self.use_offcolor:
            # rimozione fuori colore: giocabile con uno splash di un colore (al massimo 2 simboli); vale per la
            # probabilita' di finire con uno splash (quota dei mazzi del formato), al piu' 2 carte
            share = (self.model.type_share or {}).get("splash", 0.0)
            off = sorted((c for c in cards if c.interaction and not c.is_land and not c.castable_in(pair)
                          and len(set(c.colors) - set(pair)) == 1
                          and sum(c.pips.count(x) for x in set(c.colors) - set(pair)) <= 2),
                         key=lambda c: -c.q)[:2]
            for c in off:
                v += share * max(self.c_inter + self.c_splash_inter + self.c_mean * c.q / DECK_SLOTS, 0.0)
        return v

    def arch_values(self, pool: Sequence[Card], extra: Sequence[Card] = (), n_cards: int | None = None
                    ) -> dict[str, float]:
        """``n_cards``: carte nel pool da usare per i pick futuri (default: pool + extra)."""
        n = len(pool) + len(extra) if n_cards is None else n_cards
        fut = self.future_values(n)
        out = {}
        for a in PAIRS:
            f = fut + self.shift.get(a, 0.0) if self.shift else fut
            vals = np.concatenate([self.pool_values(list(pool) + list(extra), a), f])
            out[a] = self.deck_value(vals, a) + self.fix_scale * self.fixing_value(list(pool) + list(extra), a)
            if self.synergy is not None or self.connections is not None or self.use_interaction or self.use_offcolor:
                cs = [c for c in list(pool) + list(extra) if not c.is_basic and c.castable_in(a)]
                total = len(cs) + len(fut)
                scale = min(1.0, DECK_SLOTS / total) if total else 1.0
                if self.use_interaction or self.use_offcolor:
                    out[a] += self.interaction_value(list(pool) + list(extra), a, len(fut), scale)
                if self.synergy is not None:
                    out[a] += self.synergy.value(cs, len(fut), scale)
                if self.connections is not None:
                    out[a] += self.connections.payoff_value(cs, a, len(fut), scale)
        return out

    # -- archetipi -----------------------------------------------------------------------------
    def probs(self, pool: Sequence[Card], values: dict[str, float] | None = None,
              extra_logits: dict[str, float] | None = None) -> dict[str, float]:
        """``extra_logits``: termini aggiuntivi per archetipo (segnali dei vicini, signals.py)."""
        values = values or self.arch_values(pool)
        t = len(pool) / self.fmt.pool_size
        lam, eps = self.arch.lam(t), self.arch.eps(t)
        share = np.array([self.book.arch_share.get(a, 1 / len(PAIRS)) for a in PAIRS])
        share = share / share.sum()
        logits = np.log(share) + lam * np.array([values[a] for a in PAIRS])
        if extra_logits:
            logits = logits + np.array([extra_logits.get(a, 0.0) for a in PAIRS])
        p = np.exp(logits - logits.max())
        p = (1 - eps) * p / p.sum() + eps * share
        return dict(zip(PAIRS, p))

    # -- valore di un'opzione ------------------------------------------------------------------
    def option_value(self, pool: Sequence[Card], option: Sequence[Card], base: dict[str, float],
                     probs: dict[str, float]) -> tuple[float, dict[str, float]]:
        """Miglioramento atteso del mazzo finale (in punti di win rate), per archetipo e pesato."""
        after = self.arch_values(pool, option)
        gains = {a: after[a] - base[a] for a in PAIRS}
        return float(sum(probs[a] * gains[a] for a in PAIRS)), gains


    def secondary(self, option: Sequence[Card], probs: dict[str, float]) -> float:
        """Contributo che l'opzione darebbe se entrasse nel mazzo, nei colori probabili.

        Serve quando nessuna opzione entra nel mazzo proiettato (tipico a fine busta): una carta poco
        sotto la soglia ha comunque qualche probabilita' di finire nel mazzo. Stessa scala del valore
        principale (una carta su 23, coefficiente della qualita' media).
        """
        tot = 0.0
        for a, p in probs.items():
            tot += p * sum(c.q for c in option if not c.is_land and c.castable_in(a))
        return self.c_mean * tot / DECK_SLOTS


def fit_lambda(projector: Projector, samples: Iterable[tuple[list[Card], str]],
               grid: Sequence[float] = tuple(np.linspace(0, 800, 41)),
               mix_grid: Sequence[float] = (0.0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5)) -> ArchetypeModel:
    """Stima lambda(t) e la miscela eps(t) per massima verosimiglianza sui colori finali.

    P(a) = (1 - eps) * softmax(log quota_a + lambda * E_a) + eps * quota_a. La miscela rappresenta i
    giocatori che cambiano strada anche con un pool ben definito: senza, le probabilita' alte sono
    troppo sicure (verificato su FRA: 97% previsto contro circa 75% reale).
    """
    by_bucket: dict[int, list[tuple[np.ndarray, int]]] = {i: [] for i in range(N_BUCKETS)}
    share = np.array([projector.book.arch_share.get(a, 0.1) for a in PAIRS])
    share = share / share.sum()
    logshare = np.log(share)
    for pool, final in samples:
        if final not in PAIRS:
            continue
        vals = projector.arch_values(pool)
        v = np.array([vals[a] for a in PAIRS])
        b = min(int(len(pool) / projector.fmt.pool_size * N_BUCKETS), N_BUCKETS - 1)
        by_bucket[b].append((v - v.max(), PAIRS.index(final)))
    lambdas, mixes, total_ll, n = [], [], 0.0, 0
    for b in range(N_BUCKETS):
        rows = by_bucket[b]
        if not rows:
            lambdas.append(lambdas[-1] if lambdas else 0.0)
            mixes.append(mixes[-1] if mixes else 0.0)
            continue
        V = np.array([r[0] for r in rows])
        y = np.array([r[1] for r in rows])
        best = None
        for lam in grid:
            z = logshare + lam * V
            z = z - z.max(1, keepdims=True)
            soft = np.exp(z)
            soft /= soft.sum(1, keepdims=True)
            ps = soft[np.arange(len(y)), y]
            for eps in mix_grid:
                ll = float(np.log((1 - eps) * ps + eps * share[y]).sum())
                if best is None or ll > best[2]:
                    best = (lam, eps, ll)
        lambdas.append(float(best[0]))
        mixes.append(float(best[1]))
        total_ll += best[2]
        n += len(rows)
    return ArchetypeModel(lambdas=[float(x) for x in lambdas], mix=mixes, log_likelihood=float(total_ll),
                          n_samples=n, notes=["lambda e miscela per decimo di avanzamento"])
