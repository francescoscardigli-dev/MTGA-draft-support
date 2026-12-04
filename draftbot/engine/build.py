"""Costruzione del mazzo dal pool (Fase 6): 2-3 build alternative con terre e splash.

Per ogni coppia di colori principali, senza splash e con ogni possibile colore di splash:
1. candidate: le carte non base giocabili nei colori (le carte di splash con al massimo due simboli
   del colore di splash, al massimo ``MAX_SPLASH`` carte; il costo dello splash, per carta e per
   simbolo, e' nel valutatore di mazzo: Fase 10);
2. scelta delle magie: si parte dalle migliori per qualita' e si migliora con scambi uno-a-uno
   finche' il punteggio del valutatore di mazzo (Fase 4: qualita', top 3, curva, terre, splash) piu'
   le sinergie (Fase 5) cresce;
3. terre: 17, oppure 16 se la curva e' bassa (vedi ``land_count``); le terre non base nei colori del
   pool entrano per prime; le base si dividono in proporzione ai simboli colorati, con almeno
   ``SPLASH_SOURCES`` fonti per il colore di splash.

Le regole su terre e fonti di splash sono euristiche dichiarate, non stimate dai dati (il valutatore
di mazzo da' a ogni terra oltre le 17 circa -0,9 punti, ma l'effetto e' confuso con la curva).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Sequence

from .book import COLORS, PAIRS, Card, CardBook
from .deckmodel import DeckModel, deck_features

MAX_SPLASH = 3
ALT_TOL = 0.01           # Fase 20: alternative entro 1 punto di win rate attesa (sotto il rumore del modello)
ALT_MAX = 5
SPLASH_MIN_Q = 0.0       # nessuna soglia: il costo dello splash e' nel valutatore (Fase 10)
SPLASH_SOURCES = 3       # fonti per il colore di splash; 4 se una carta ha due simboli del colore
SPLASH_MAX_PIPS = 2
# Revisione, M2: la ricerca locale prova tutte le carte di splash permesse (come ``alternatives``), sempre al
# massimo MAX_SPLASH nel mazzo. Spenta: in prova (docs/review_followup.md, punto 5).
SPLASH_ALL_CANDIDATES = False
MIN_MAIN_CARDS = 4       # con tre colori principali: almeno 4 carte per colore (altrimenti e' uno splash)
MIN_MAIN_SOURCES = 3     # fonti minime per ogni colore principale
BASIC_NAMES = {"W": "Plains", "U": "Island", "B": "Swamp", "R": "Mountain", "G": "Forest"}
DECK_SIZE = 40


@dataclass
class Build:
    main: str
    splash: str
    spells: list[Card]
    lands: list[Card]                 # terre non base scelte
    basics: dict[str, int]
    score: float                      # punteggio del valutatore (relativo) + sinergie
    synergy: float
    expected_wr: float                # win rate attesa per un giocatore medio (indicativa)
    features: dict[str, float] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    alternatives: list[tuple[str, str, float]] = field(default_factory=list)   # (entra, esce, punti; Fase 20)

    @property
    def label(self) -> str:
        return self.main + (f" + splash {self.splash}" if self.splash else "")

    @property
    def n_lands(self) -> int:
        return len(self.lands) + sum(self.basics.values())

    def counts(self) -> Counter:
        c = Counter(x.name for x in self.spells) + Counter(x.name for x in self.lands)
        for n, k in self.basics.items():
            c[n] += k
        return c

    def curve(self) -> dict[int, int]:
        out: Counter = Counter()
        for c in self.spells:
            out[min(int(c.mv), 6)] += 1
        return dict(sorted(out.items()))


def land_count(spells: Sequence[Card]) -> int:
    """17 terre; 16 con curva bassa (costo medio <= 2,75 e al massimo 3 carte di costo >= 5)."""
    if not spells:
        return 17
    avg = sum(c.mv for c in spells) / len(spells)
    heavy = sum(c.mv >= 5 for c in spells)
    return 16 if avg <= 2.75 and heavy <= 3 else 17


def _allowed(c: Card, main: str, splash: str) -> bool:
    if c.is_basic or c.is_land:
        return False
    if c.castable_in(main):
        return True
    if not splash or not c.castable_in(main + splash):
        return False
    return c.pips.count(splash) <= SPLASH_MAX_PIPS


def _land_ok(c: Card, colors: str) -> bool:
    prod = c.produces or ""
    return c.is_land and not c.is_basic and (not prod or all(x in colors for x in prod)) and \
        (c.q >= 0 or any(x in colors for x in prod))


def distinct_builds(builds: Sequence["Build"]) -> list["Build"]:
    """Build distinte, nell'ordine dato: stesse magie con le stesse copie = stessa build (multiinsieme; revisione,
    B8: con l'insieme dei nomi due build che differiscono solo per il numero di copie contavano come una)."""
    seen, out = set(), []
    for b in builds:
        key = frozenset(Counter(c.name for c in b.spells).items())
        if key not in seen:
            seen.add(key)
            out.append(b)
    return out


class Builder:
    def __init__(self, book: CardBook, model: DeckModel, synergy=None, player_wr: float = 0.55, connections=None,
                 dependency: dict | None = None, copies: dict | None = None, splash_all: bool | None = None):
        self.book, self.model, self.synergy, self.player_wr = book, model, synergy, player_wr
        self.splash_all = SPLASH_ALL_CANDIDATES if splash_all is None else splash_all
        self.connections = connections   # ConnectionsRuntime (Fase 11)
        # Fase 20: {'bite': coef, 'support': coef, 'c0': creature di riferimento}; valore per carta e per creatura
        self.dependency = dependency
        self.copies = copies             # Fase 21: penalita' per le copie in piu' di leggendari

    def dependency_value(self, spells: Sequence[Card]) -> float:
        dep = self.dependency
        if not dep:
            return 0.0
        n_crea = sum(c.is_creature for c in spells)
        return sum(dep.get(c.needs, 0.0) for c in spells if c.needs) * (n_crea - dep.get("c0", 14.0))

    # -- punteggio -----------------------------------------------------------------------------
    def evaluate(self, spells: Sequence[Card], lands: Sequence[Card], basics: dict[str, int], main: str,
                 splash: str) -> tuple[float, float, dict[str, float]]:
        counts: Counter = Counter(c.name for c in spells) + Counter(c.name for c in lands)
        for n, k in basics.items():
            if n in self.book.cards:
                counts[n] += k
        x = deck_features(dict(counts), self.book, main, splash)
        # le terre base mancanti nel catalogo contano comunque come terre
        missing = sum(k for n, k in basics.items() if n not in self.book.cards)
        x["lands"] = x.get("lands", 0.0) + missing
        syn = self.synergy.value(list(spells) + list(lands)) if self.synergy is not None else 0.0
        cx = self.connections
        if cx is not None and spells:
            if len(main) == 2 and cx.use_pair:
                # qualita' per coppia: sposta la qualita' media delle magie (coefficiente del valutatore)
                syn += self.model.coef.get("mean_q", 0.0) * sum(cx.dev(c.name, main) for c in spells) / len(spells)
            # payoff ed enabler: nel mazzo finale contano tutte le magie scelte
            syn += cx.payoff_value(spells, main, castable_only=False)
        from .copies import penalty
        return self.model.score(x) + syn + self.dependency_value(spells) + penalty(spells, self.copies), syn, x

    def _basics(self, spells: Sequence[Card], lands: Sequence[Card], n_lands: int, main: str, splash: str
                ) -> dict[str, int]:
        n_basic = max(0, n_lands - len(lands))
        pips = Counter(p for c in spells for p in c.pips if p in main + splash)
        sources = Counter(p for l in lands for p in (l.produces or "") if p in main + splash)
        out: Counter = Counter()
        if splash:
            two = any(c.pips.count(splash) >= 2 for c in spells)
            need = max(0, SPLASH_SOURCES + two - sources[splash])
            out[splash] = min(need, n_basic)
            n_basic -= out[splash]
        # prima il minimo di fonti per colore principale, poi il resto in proporzione ai simboli
        for c in main:
            need = max(0, MIN_MAIN_SOURCES - sources[c])
            give = min(need, n_basic)
            out[c] += give
            n_basic -= give
        weights = {c: pips[c] + 0.5 for c in main}
        tot = sum(weights.values())
        alloc = {c: n_basic * w / tot for c, w in weights.items()}
        for c in main:
            out[c] += int(alloc[c])
        rest = n_basic - sum(int(alloc[c]) for c in main)
        for c in sorted(main, key=lambda c: alloc[c] - int(alloc[c]), reverse=True)[:rest]:
            out[c] += 1
        return {BASIC_NAMES[c]: k for c, k in out.items() if k > 0}

    # -- costruzione ---------------------------------------------------------------------------
    def build(self, pool: Sequence[Card], main: str, splash: str = "", passes: int = 3) -> Build | None:
        cands = [c for c in pool if _allowed(c, main, splash)]
        splash_cards = sorted((c for c in cands if not c.castable_in(main)), key=lambda c: c.q, reverse=True)
        splash_cards = [c for c in splash_cards if c.q >= SPLASH_MIN_Q]
        if splash and not splash_cards:
            return None
        if self.splash_all:
            # M2: tutte le carte di splash permesse sono candidate (anche oltre le prime MAX_SPLASH e con q < 0)
            all_splash = sorted((c for c in cands if not c.castable_in(main)), key=lambda c: c.q, reverse=True)
            cands = [c for c in cands if c.castable_in(main)] + all_splash
        else:
            cands = [c for c in cands if c.castable_in(main)] + splash_cards[:MAX_SPLASH]
        lands = [c for c in pool if _land_ok(c, main + splash)]
        cands.sort(key=lambda c: c.q, reverse=True)
        n_lands = 17
        n_spells = DECK_SIZE - n_lands
        if len(cands) < n_spells - 1:      # serve quasi un mazzo intero di carte giocabili
            return None
        is_sp = lambda c: not c.castable_in(main)
        chosen = self._take(cands, n_spells, is_sp)
        n_lands = land_count(chosen)
        n_spells = DECK_SIZE - n_lands
        chosen = self._take(cands, n_spells, is_sp)
        lands = lands[: max(0, n_lands - 4)]       # almeno qualche base per colore
        basics = self._basics(chosen, lands, n_lands, main, splash)
        best, syn, x = self.evaluate(chosen, lands, basics, main, splash)
        # panchina = il resto delle candidate come multiinsieme: con ``c not in chosen`` (uguaglianza tra carte)
        # le altre copie di una carta gia' scelta restavano fuori e la ricerca non poteva prenderle
        bench = self._rest(cands, chosen)
        for _ in range(passes):
            improved = False
            for i in range(len(chosen)):
                for j in range(len(bench)):
                    trial = chosen[:i] + [bench[j]] + chosen[i + 1:]
                    if self.splash_all and is_sp(bench[j]) and not is_sp(chosen[i]) and \
                            sum(map(is_sp, chosen)) >= MAX_SPLASH:
                        continue                # al massimo MAX_SPLASH carte di splash nel mazzo
                    s, sy, xx = self.evaluate(trial, lands, basics, main, splash)
                    if s > best + 1e-9:
                        chosen[i], bench[j] = bench[j], chosen[i]
                        best, syn, x = s, sy, xx
                        improved = True
            if not improved:
                break
        # terre ricalcolate sulla scelta finale
        n_new = land_count(chosen)
        if n_new != n_lands:
            n_lands = n_new
            n_spells = DECK_SIZE - n_lands
            chosen = sorted(chosen, key=lambda c: c.q, reverse=True)
            pool_rest = sorted(bench, key=lambda c: c.q, reverse=True)
            chosen = self._take(chosen + pool_rest, n_spells, is_sp) if self.splash_all else \
                (chosen + pool_rest)[:n_spells]
        if len(chosen) < n_spells:
            return None
        if len(main) >= 3 and any(sum(col in c.colors for c in chosen) < MIN_MAIN_CARDS for col in main):
            return None
        basics = self._basics(chosen, lands, n_lands, main, splash)
        best, syn, x = self.evaluate(chosen, lands, basics, main, splash)
        wr = self.model.intercept + self.model.control_coef * self.player_wr + best
        notes = []
        if splash:
            sc = [c.name for c in chosen if not c.castable_in(main)]
            notes.append(f"splash {splash}: {', '.join(sc)}")
        if self.connections is not None:
            _, rows = self.connections.payoff_value(chosen, main, detail=True, castable_only=False, force=True)
            for p, theme, e, e0, v in rows:
                if abs(v) >= 0.0005:
                    notes.append(f"payoff {p}: {e:.0f} enabler ({theme.split(':')[-1]}; in media {e0:.0f})")
        return Build(main, splash, sorted(chosen, key=lambda c: (c.mv, c.name)), lands, basics, best, syn, wr, x,
                     notes)

    def _take(self, cards: list[Card], n: int, is_sp) -> list[Card]:
        """Le prime ``n`` carte nell'ordine dato; con ``splash_all`` al massimo MAX_SPLASH carte di splash."""
        if not self.splash_all:
            return cards[:n]
        out, k = [], 0
        for c in cards:
            if len(out) >= n:
                break
            if is_sp(c):
                if k >= MAX_SPLASH:
                    continue
                k += 1
            out.append(c)
        return out

    @staticmethod
    def _rest(cands: list[Card], chosen: list[Card]) -> list[Card]:
        """Candidate non scelte, come multiinsieme (per identita': copie diverse sono oggetti uguali)."""
        if len(chosen) <= len(cands) and all(a is b for a, b in zip(cands, chosen)):
            return list(cands[len(chosen):])        # caso di sempre: le prime n
        left = list(cands)
        for c in chosen:
            for i, x in enumerate(left):
                if x is c:
                    del left[i]
                    break
        return left

    def alternatives(self, b: Build, pool: Sequence[Card], tol: float = ALT_TOL, k: int = ALT_MAX
                     ) -> list[tuple[str, str, float]]:
        """Fase 20: carte del pool rimaste fuori che valgono quasi quanto una carta del mazzo.

        Per ogni carta in panchina (giocabile nella build) lo scambio uno-a-uno migliore con una carta del mazzo,
        valutato dal valutatore completo (terre base ricalcolate). Si tengono gli scambi che costano al massimo
        ``tol`` (1 punto di win rate attesa): sotto questa soglia il modello non distingue davvero le carte e la
        scelta resta al giocatore. Solo informazione: la build non cambia."""
        used = Counter(c.name for c in b.spells)
        avail = Counter(c.name for c in pool if _allowed(c, b.main, b.splash))
        bench = {c.name: c for c in pool if _allowed(c, b.main, b.splash) and avail[c.name] > used[c.name]}
        if not bench:
            return []
        splash_now = sum(not c.castable_in(b.main) for c in b.spells)
        out = []
        for bn, bc in bench.items():
            best = None
            for i, c in enumerate(b.spells):
                if c.name == bn or (i and b.spells[i - 1].name == c.name):
                    continue
                if b.splash and not bc.castable_in(b.main) and c.castable_in(b.main) and splash_now >= MAX_SPLASH:
                    continue
                trial = b.spells[:i] + [bc] + b.spells[i + 1:]
                basics = self._basics(trial, b.lands, b.n_lands, b.main, b.splash)
                s, _, _ = self.evaluate(trial, b.lands, basics, b.main, b.splash)
                d = s - b.score
                if best is None or d > best[2]:
                    best = (bn, c.name, d)
            if best is not None and best[2] >= -tol:
                out.append(best)
        out.sort(key=lambda t: -t[2])
        return out[:k]

    def best_builds(self, pool: Sequence[Card], k: int = 3) -> list[Build]:
        """Le k build migliori tra: coppie, coppie con splash, tre colori principali."""
        import itertools
        out = []
        for main in PAIRS:
            b = self.build(pool, main)
            if b:
                out.append(b)
            for s in COLORS:
                if s not in main:
                    b = self.build(pool, main, s)
                    if b:
                        out.append(b)
        for tri in itertools.combinations(COLORS, 3):
            b = self.build(pool, "".join(tri))
            if b:
                out.append(b)
        out.sort(key=lambda b: b.score, reverse=True)
        uniq = distinct_builds(out)
        for b in uniq[:k]:
            b.alternatives = self.alternatives(b, pool)
        return uniq[:k]
