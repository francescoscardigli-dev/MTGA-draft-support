"""Strato di scelta stimato sui pick dei giocatori forti (logit condizionale).

Il motore ordina le opzioni per valore atteso sul mazzo finale. Qui si stima, sui pick reali dei
giocatori della fascia alta, quanto pesano nella loro scelta il valore del motore e poche altre
grandezze note al momento del pick:

- ``value``: valore del motore (punti, wheel compreso);
- ``q``: qualita' delle carte (punti);
- ``pop``: popolarita' (1 - ATA normalizzata), cioe' quanto presto la carta viene presa in media;
- ``fit``: quanto le carte stanno negli archetipi probabili del pool (somma su archetipi di P(a) per le
  carte giocabili in a);
- ``rare``: carte rare o mitiche; ``gold``: carte multicolore; ``land``: terre non base;
- ``pop_arch`` (Fase 14): popolarita' nell'archetipo, cioe' quanto piu' spesso della media della carta la
  prendono i giocatori che finiscono nella coppia a (draft data, ``synergy/draftfit.py``), pesata con P(a);
  in punti percentuali di frequenza di presa. Una carta da cimitero e' presa di piu' da chi va in BG;
- le interazioni di valore, qualita', popolarita' e fit con ``early`` = 1 - avanzamento del draft.

P(opzione) = softmax(X beta) sulle opzioni della busta (in Pick Two: tutte le coppie). La stima e'
per massima verosimiglianza con una piccola penalita' L2 (Newton). Le variabili non dipendono dal set,
quindi i coefficienti si possono stimare su un set e usare su un altro.

Imitare non e' lo stesso che vincere: lo strato si tiene solo se l'accordo fuori campione migliora.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

import numpy as np
import yaml

from ..config import ROOT
from .book import Card
from .pick import Option

FEATURES = ("value", "q", "pop", "fit", "rare", "gold", "land",
            "value_early", "q_early", "pop_early", "fit_early", "pop_arch", "affinity")
BASE_FEATURES = FEATURES[:-1]   # senza il modello dei pick per set (Fase 22c): il file usato quando manca


@dataclass
class PickFeatures:
    X: np.ndarray            # opzioni x variabili
    chosen: int              # indice dell'opzione scelta dal giocatore
    draft: int               # indice del draft (per il bootstrap)
    phase: str
    keys: list[tuple[str, ...]] = field(default_factory=list)
    probs: dict[str, float] | None = None   # archetipi al momento del pick (per ricalcolare variabili nuove)
    pool: list[str] | None = None           # Fase 22: pool e avanzamento (per variabili per set)
    progress: float = 0.0


@dataclass
class ImitationModel:
    coef: np.ndarray
    features: tuple[str, ...] = FEATURES
    l2: float = 1.0
    n_picks: int = 0
    loglik: float = 0.0
    notes: list[str] = field(default_factory=list)
    temperature: float = 1.0   # Fase 22c: le probabilita' si calcolano con i punteggi divisi per questo numero

    def scores(self, X: np.ndarray) -> np.ndarray:
        # X puo' non avere la colonna del modello dei pick (coefficiente 0 nei modelli che non la usano)
        k = min(X.shape[1], len(self.coef))
        return X[:, :k] @ self.coef[:k]

    def probs(self, X: np.ndarray) -> np.ndarray:
        s = self.scores(X) / self.temperature
        e = np.exp(s - s.max())
        return e / e.sum()

    @property
    def uses_affinity(self) -> bool:
        return "affinity" in self.features and abs(self.coef[FEATURES.index("affinity")]) > 0

    # -- salvataggio ---------------------------------------------------------------------------
    def to_dict(self) -> dict:
        return {"features": list(self.features), "coef": [float(x) for x in self.coef], "l2": float(self.l2),
                "n_picks": int(self.n_picks), "loglik": float(self.loglik), "temperature": float(self.temperature),
                "notes": list(self.notes)}

    @classmethod
    def from_dict(cls, d: dict) -> "ImitationModel":
        feats = tuple(d["features"])
        unknown = [f for f in feats if f not in FEATURES]
        if unknown:
            raise ValueError(f"variabili del modello salvato sconosciute al codice: {unknown}")
        # modelli salvati prima di nuove variabili: le variabili mancanti hanno coefficiente 0
        saved = dict(zip(feats, d["coef"]))
        coef = np.array([float(saved.get(f, 0.0)) for f in FEATURES])
        return cls(coef, FEATURES, d.get("l2", 1.0), d.get("n_picks", 0),
                   d.get("loglik", 0.0), list(d.get("notes", [])), float(d.get("temperature", 1.0)))


def model_path(fmt: str, affinity: bool = False) -> Path:
    """``<formato>_imitation.yaml``: senza il modello dei pick (set con pochi draft data);
    ``<formato>_imitation_affinity.yaml`` (Fase 22c): con il modello dei pick come variabile in piu'."""
    return ROOT / "priors" / f"{fmt}_imitation{'_affinity' if affinity else ''}.yaml"


def save(model: ImitationModel, fmt: str, affinity: bool = False) -> Path:
    p = model_path(fmt, affinity)
    p.write_text(yaml.safe_dump(model.to_dict(), sort_keys=False, allow_unicode=True), encoding="utf-8")
    return p


def load(fmt: str, affinity: bool = False) -> ImitationModel | None:
    p = model_path(fmt, affinity)
    if not p.is_file():
        return None
    return ImitationModel.from_dict(yaml.safe_load(p.read_text(encoding="utf-8")))


# --------------------------------------------------------------------------- variabili

def _fits(card: Card, pair: str) -> bool:
    return card.is_land or set(card.colors) <= set(pair)


def arch_pop_value(cards, probs: dict[str, float], arch_pop: dict[str, dict[str, float]] | None) -> float:
    """Somma sulle carte di sum_a P(a) x deviazione della frequenza di presa nella coppia a (punti percentuali)."""
    if not arch_pop:
        return 0.0
    return 100 * sum(sum(p * arch_pop.get(c.name, {}).get(a, 0.0) for a, p in probs.items()) for c in cards)


def option_features(options: Sequence[Option], probs: dict[str, float], pop: dict[str, float],
                    progress: float, arch_pop: dict[str, dict[str, float]] | None = None,
                    affinity: np.ndarray | None = None) -> np.ndarray:
    """Variabili delle opzioni. Senza ``affinity`` (punteggi del modello dei pick, uno per opzione) le colonne
    sono quelle di ``BASE_FEATURES``; con, quelle di ``FEATURES``."""
    early = 1.0 - progress
    rows = []
    for o in options:
        v = o.value * 100
        q = sum(c.q for c in o.cards) * 100
        pp = sum(pop.get(c.name, 0.5) for c in o.cards)
        fit = sum(sum(p for a, p in probs.items() if _fits(c, a)) for c in o.cards if not c.is_basic)
        rare = sum(c.rarity in ("rare", "mythic") for c in o.cards)
        gold = sum(len(c.colors) > 1 for c in o.cards)
        land = sum(c.is_land and not c.is_basic for c in o.cards)
        pa = arch_pop_value(o.cards, probs, arch_pop)
        rows.append([v, q, pp, fit, rare, gold, land, v * early, q * early, pp * early, fit * early, pa])
    X = np.array(rows, dtype=float)
    if affinity is not None:
        X = np.column_stack([X, affinity])
    return X


def rerank(model: ImitationModel, options: list[Option], probs: dict[str, float], pop: dict[str, float],
           progress: float, arch_pop: dict[str, dict[str, float]] | None = None, affinity=None,
           pool: list[str] | None = None) -> list[tuple[Option, float]]:
    """Opzioni riordinate per probabilita' di scelta di un giocatore forte. ``affinity``: modello dei pick del set
    (Fase 22c), usato se il modello dello strato ha la variabile; ``pool``: nomi delle carte gia' prese."""
    if not options:
        return []
    aff = None
    if affinity is not None and model.uses_affinity:
        from .affinity import option_affinity
        aff = option_affinity(affinity, [tuple(sorted(o.names)) for o in options], pool or [], progress)
    p = model.probs(option_features(options, probs, pop, progress, arch_pop, aff))
    # Fase 22b: un'opzione con una terra base va in fondo se ce n'e' una senza (le basi non servono: se ne
    # hanno quante se ne vuole). Lo strato le metteva prima in circa il 3% dei pick (fine busta: qualita' 0 per
    # convenzione, popolarita' di ripiego, adatte a ogni archetipo); i forti le prendono in 12 pick su 12.600.
    # FRA top-1 Premier +0,3 / Pick Two +0,2 punti sui pick che contano (docs/phase22_report.md).
    has_basic = np.array([any(c.is_basic for c in o.cards) for o in options])
    if has_basic.any() and not has_basic.all():
        p = np.where(has_basic, 0.0, p)
        p = p / p.sum()
    order = np.argsort(-p, kind="stable")
    return [(options[i], float(p[i])) for i in order]


# --------------------------------------------------------------------------- stima

def fit(picks: Sequence[PickFeatures], l2: float = 1.0, iters: int = 50, cols: Sequence[int] | None = None
        ) -> ImitationModel:
    """Logit condizionale per Newton. ``cols``: sottoinsieme di variabili (le altre a 0)."""
    k = picks[0].X.shape[1]  # anche con variabili in piu' (verifiche)
    idx = np.arange(k) if cols is None else np.array(cols)
    # scala delle variabili per una penalita' sensata
    allX = np.vstack([p.X[:, idx] for p in picks])
    sd = allX.std(0)
    sd[sd < 1e-9] = 1.0
    b = np.zeros(len(idx))
    ll = 0.0
    for _ in range(iters):
        g = -l2 * b
        H = -l2 * np.eye(len(idx))
        ll = -0.5 * l2 * float(b @ b)
        for p in picks:
            Z = p.X[:, idx] / sd
            s = Z @ b
            s -= s.max()
            e = np.exp(s)
            w = e / e.sum()
            m = w @ Z
            ll += float(s[p.chosen] - np.log(e.sum()))
            g += Z[p.chosen] - m
            H -= (Z * w[:, None]).T @ Z - np.outer(m, m)
        step = np.linalg.solve(H, g)
        b = b - step
        if np.abs(step).max() < 1e-6:
            break
    coef = np.zeros(k)
    coef[idx] = b / sd
    feats = FEATURES[:k] + tuple(f"extra{i}" for i in range(k - len(FEATURES)))
    return ImitationModel(coef, feats, l2, len(picks), ll)


def agreement(picks: Sequence[PickFeatures], score) -> tuple[float, float, np.ndarray]:
    """top-1, top-3 e, per draft, [pick, top-1 giusti] secondo la funzione di punteggio data."""
    n_d = max((p.draft for p in picks), default=-1) + 1
    per = np.zeros((n_d, 2))
    t1 = t3 = 0
    for p in picks:
        s = score(p)
        order = np.argsort(-s, kind="stable")
        t1 += order[0] == p.chosen
        t3 += p.chosen in order[:3]
        per[p.draft, 0] += 1
        per[p.draft, 1] += order[0] == p.chosen
    n = max(len(picks), 1)
    return t1 / n, t3 / n, per


def paired_ci(a: np.ndarray, b: np.ndarray, B: int = 1000, seed: int = 0) -> tuple[float, float, float]:
    """Differenza di top-1 a - b, con intervallo al 95% (bootstrap sui draft)."""
    keep = a[:, 0] > 0
    a, b = a[keep], b[keep]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), size=(B, len(a)))
    f = lambda ii: a[ii, 1].sum(-1) / a[ii, 0].sum(-1) - b[ii, 1].sum(-1) / b[ii, 0].sum(-1)
    lo, hi = np.percentile(f(idx), [2.5, 97.5])
    return float(f(np.arange(len(a)))), float(lo), float(hi)
