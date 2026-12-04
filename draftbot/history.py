"""Storico dei draft dell'utente: mazzo giocato, win rate attesa, risultato reale.

Per ogni draft letto dal log si salvano in ``data/draftbot.sqlite`` (tabella ``my_drafts``):
- set, formato, evento, data in cui e' stato visto;
- le build proposte dal motore (etichetta e win rate attesa);
- il mazzo registrato in Arena (``CourseDeck``) con la sua win rate attesa e l'incertezza dovuta alle carte;
- vittorie e sconfitte dell'evento e se e' finito.

Il log di Arena si riscrive a ogni avvio (``Player-prev.log`` tiene solo la sessione precedente): lo storico va
salvato man mano, quindi lo aggiornano sia la UI (a ogni riga nuova del log) sia ``python -m draftbot history``.

La win rate attesa e' quella del valutatore di mazzo per un giocatore medio (``Builder.player_wr``). Per i set
senza game data (es. TRK fino ai primi di dicembre 2026) le qualita' vengono dal modello generico: lo storico
serve proprio a vedere se le stime tornano con i risultati.
"""

from __future__ import annotations

import json
import math
import sqlite3
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, Sequence

import numpy as np

SCHEMA = """
CREATE TABLE IF NOT EXISTS my_drafts (
    draft_id TEXT PRIMARY KEY,
    set_code TEXT,
    format TEXT,
    event TEXT,
    first_seen TEXT,
    updated TEXT,
    picks INTEGER,
    builds TEXT,              -- JSON: [{"label", "expected_wr", "wr_sd"}]
    deck TEXT,                -- JSON: nomi delle carte del mazzo registrato
    deck_label TEXT,
    deck_wr REAL,
    deck_wr_sd REAL,
    wins INTEGER,
    losses INTEGER,
    finished INTEGER,
    game_data INTEGER         -- 1 se il set aveva game data quando il mazzo e' stato valutato
);
"""


# risultato scritto a mano (partite giocate da iPhone, log perso): colonne aggiunte dopo, con ALTER TABLE
MANUAL_COLS = {"manual_wins": "INTEGER", "manual_losses": "INTEGER", "manual_finished": "INTEGER",
               "manual_updated": "TEXT"}


def connect_table(con: sqlite3.Connection) -> sqlite3.Connection:
    con.executescript(SCHEMA)
    have = {r[1] for r in con.execute("PRAGMA table_info(my_drafts)")}
    for c, t in MANUAL_COLS.items():
        if c not in have:
            con.execute(f"ALTER TABLE my_drafts ADD COLUMN {c} {t}")
    return con


def set_manual(con: sqlite3.Connection, draft_id: str, wins: int | None, losses: int | None,
               finished: bool = False) -> dict:
    """Risultato scritto a mano per un draft dello storico (``wins`` None: lo cancella). Il risultato finito si
    deduce anche dai limiti del formato (Premier 7/3, Pick Two 4/2)."""
    from .config import load_format
    connect_table(con)
    row = con.execute("SELECT format FROM my_drafts WHERE draft_id=?", (draft_id,)).fetchone()
    if row is None:
        raise KeyError(f"draft {draft_id} non nello storico")
    if wins is None:
        con.execute("UPDATE my_drafts SET manual_wins=NULL, manual_losses=NULL, manual_finished=NULL, "
                    "manual_updated=NULL WHERE draft_id=?", (draft_id,))
    else:
        fmt = load_format(row[0])
        mw, ml = fmt.event_max_wins, fmt.event_max_losses
        losses = int(losses or 0)
        wins = int(wins)
        if wins < 0 or losses < 0 or (mw and wins > mw) or (ml and losses > ml) or (mw and ml and wins == mw
                                                                                      and losses == ml):
            raise ValueError(f"risultato non possibile: {wins}-{losses} (massimo {mw} vittorie, {ml} sconfitte)")
        done = int(bool(finished) or (mw and wins >= mw) or (ml and losses >= ml))
        con.execute("UPDATE my_drafts SET manual_wins=?, manual_losses=?, manual_finished=?, manual_updated=? "
                    "WHERE draft_id=?", (wins, losses, done, _now(), draft_id))
    con.commit()
    return next(r for r in rows(con) if r["draft_id"] == draft_id)


def effective_result(r: dict) -> dict:
    """Risultato da usare: quello del log o quello scritto a mano, il piu' avanti (piu' partite giocate; a parita'
    quello a mano). Aggiunge ``result_source``: "log", "a mano" o None."""
    log = (r.get("wins"), r.get("losses"), r.get("finished"))
    man = (r.get("manual_wins"), r.get("manual_losses"), r.get("manual_finished"))
    r["log_wins"], r["log_losses"], r["log_finished"] = log
    src = "log" if log[0] is not None else None
    if man[0] is not None and (log[0] is None or man[0] + man[1] >= log[0] + (log[1] or 0)):
        r["wins"], r["losses"], r["finished"] = man
        src = "a mano"
    r["result_source"] = src
    return r


# --------------------------------------------------------------------------- vittorie attese

def win_distribution(p: float, max_wins: int, max_losses: int) -> dict[int, float]:
    """Probabilita' di finire l'evento con k vittorie (partite indipendenti, ciascuna vinta con probabilita' p).

    L'evento finisce a ``max_wins`` vittorie o ``max_losses`` sconfitte (Premier 7/3, Pick Two 4/2).
    """
    out: dict[int, float] = {}
    # stato (vittorie, sconfitte) -> probabilita'
    state = {(0, 0): 1.0}
    while state:
        nxt: dict[tuple[int, int], float] = {}
        for (w, l), pr in state.items():
            for (w2, l2), q in (((w + 1, l), p), ((w, l + 1), 1 - p)):
                if w2 >= max_wins or l2 >= max_losses:
                    out[w2] = out.get(w2, 0.0) + pr * q
                else:
                    nxt[(w2, l2)] = nxt.get((w2, l2), 0.0) + pr * q
        state = nxt
    return out


def expected_wins(p: float, max_wins: int, max_losses: int) -> float:
    return sum(k * v for k, v in win_distribution(p, max_wins, max_losses).items())


# --------------------------------------------------------------------------- valutazione di un mazzo dato

def deck_colors(spells: Sequence[Any], min_main: int = 4) -> tuple[str, str]:
    """Colori principali e splash di un mazzo, dalle magie: principali i colori con almeno ``min_main`` carte
    (al massimo 3; almeno i 2 piu' presenti), splash il colore restante piu' presente."""
    cnt: Counter = Counter()
    for c in spells:
        for col in set(c.colors):
            cnt[col] += 1
    order = [c for c, _ in cnt.most_common()]
    main = [c for c in order if cnt[c] >= min_main][:3]
    for c in order:
        if len(main) >= 2:
            break
        if c not in main:
            main.append(c)
    rest = [c for c in order if c not in main]
    canon = lambda s: "".join(c for c in "WUBRG" if c in s)
    return canon(main), (rest[0] if rest else "")


@dataclass
class DeckEstimate:
    label: str
    main: str
    splash: str
    expected_wr: float
    wr_sd: float
    n_cards: int
    unknown: list[str]


def wr_uncertainty(builder, spells: Sequence[Any], lands: Sequence[Any], basics: dict[str, int], main: str,
                   splash: str, n: int = 120, seed: int = 0) -> float:
    """Deviazione standard della win rate attesa dovuta alla sola incertezza delle qualita' delle carte
    (``q_sd``, indipendenti tra carte): si rifa' la valutazione con qualita' estratte a caso."""
    from dataclasses import replace
    rng = np.random.default_rng(seed)
    book = builder.book
    names = {c.name for c in spells} | {c.name for c in lands}
    orig = {nm: book.cards[nm] for nm in names if nm in book.cards}
    vals = []
    try:
        for _ in range(n):
            for nm, c in orig.items():
                book.cards[nm] = replace(c, q=c.q + (rng.normal(0.0, c.q_sd) if c.q_sd > 0 else 0.0))
            sp = [book.cards.get(c.name, c) for c in spells]
            ld = [book.cards.get(c.name, c) for c in lands]
            vals.append(builder.evaluate(sp, ld, basics, main, splash)[0])
    finally:
        book.cards.update(orig)
    return float(np.std(vals))


def evaluate_deck(builder, names: Sequence[str]) -> DeckEstimate | None:
    """Win rate attesa di un mazzo dato per nome (40 carte con le terre base)."""
    from .engine.build import BASIC_NAMES
    book = builder.book
    basic_names = set(BASIC_NAMES.values())
    spells, lands, basics, unknown = [], [], Counter(), []
    for nm in names:
        c = book.cards.get(nm)
        if nm in basic_names or (c is not None and c.is_basic):
            basics[nm] += 1
        elif c is None:
            unknown.append(nm)
        elif c.is_land:
            lands.append(c)
        else:
            spells.append(c)
    if len(spells) < 10:
        return None
    main, splash = deck_colors(spells)
    score, _, _ = builder.evaluate(spells, lands, dict(basics), main, splash)
    wr = builder.model.intercept + builder.model.control_coef * builder.player_wr + score
    sd = wr_uncertainty(builder, spells, lands, dict(basics), main, splash)
    label = main + (f" + splash {splash}" if splash else "")
    return DeckEstimate(label, main, splash, float(wr), sd, len(names), unknown)


def build_uncertainty(builder, b) -> float:
    return wr_uncertainty(builder, b.spells, b.lands, b.basics, b.main, b.splash)


# --------------------------------------------------------------------------- salvataggio

def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")


def record(con: sqlite3.Connection, draft, engine_for: Callable[[str, str], Any] | None,
           builds: list[dict] | None = None) -> dict | None:
    """Aggiorna la riga del draft. ``engine_for(set, formato)`` restituisce il motore (per valutare il mazzo);
    ``builds``: build gia' calcolate dalla UI (si evita di ricalcolarle). Restituisce la riga salvata."""
    connect_table(con)
    fmt = draft.fmt.name if draft.fmt else None
    set_code = draft.set_code
    if not set_code or not fmt:
        return None
    row = con.execute("SELECT * FROM my_drafts WHERE draft_id=?", (draft.draft_id,)).fetchone()
    cur = dict(row) if row is not None else {}
    eng = None
    c = draft.course
    new: dict[str, Any] = {
        "draft_id": draft.draft_id, "set_code": set_code, "format": fmt, "event": draft.event_name,
        "first_seen": cur.get("first_seen") or _now(), "updated": _now(), "picks": len(draft.picks),
    }
    if builds is not None:
        new["builds"] = json.dumps([{k: b.get(k) for k in ("label", "expected_wr", "wr_sd")} for b in builds])
    if c is not None:
        new["wins"], new["losses"] = c.wins, c.losses
        mw, ml = draft.fmt.event_max_wins, draft.fmt.event_max_losses
        new["finished"] = int(c.complete or (mw and c.wins >= mw) or (ml and c.losses >= ml))
        if c.deck:
            if engine_for is not None:
                eng = engine_for(set_code, fmt)
            if eng is not None:
                names = [eng.names.get(g, f"#{g}") for g in c.deck]
                if json.dumps(sorted(names)) != cur.get("deck"):
                    est = evaluate_deck(eng.builder, names)
                    new["deck"] = json.dumps(sorted(names))
                    if est is not None:
                        new["deck_label"], new["deck_wr"], new["deck_wr_sd"] = est.label, est.expected_wr, est.wr_sd
                        new["game_data"] = int(bool(getattr(eng, "game_data", False)))
    if row is not None and all(cur.get(k) == v for k, v in new.items() if k != "updated"):
        return cur
    cols = list(new)
    con.execute(f"INSERT INTO my_drafts ({','.join(cols)}) VALUES ({','.join('?' * len(cols))}) "
                f"ON CONFLICT(draft_id) DO UPDATE SET " + ",".join(f"{k}=excluded.{k}" for k in cols if k != "draft_id"),
                [new[k] for k in cols])
    con.commit()
    cur.update(new)
    return cur


def record_all(con: sqlite3.Connection, drafts: Iterable, engine_for) -> int:
    n = 0
    for d in drafts:
        if record(con, d, engine_for) is not None:
            n += 1
    return n


# --------------------------------------------------------------------------- riepilogo

def rows(con: sqlite3.Connection) -> list[dict]:
    connect_table(con)
    con.row_factory = sqlite3.Row
    out = []
    for r in con.execute("SELECT * FROM my_drafts ORDER BY first_seen"):
        d = dict(r)
        d["builds"] = json.loads(d["builds"]) if d.get("builds") else []
        d.pop("deck", None)
        out.append(effective_result(d))
    return out


def wilson(wins: int, n: int, z: float = 1.96) -> tuple[float | None, float | None]:
    """Intervallo di Wilson (95%) della win rate reale: resta largo anche con 0 o tutte vittorie."""
    if not n:
        return None, None
    p = wins / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def summary(con: sqlite3.Connection) -> dict:
    """Per set e formato: partite, win rate reale e attesa, vittorie reali e attese per evento.

    L'intervallo della win rate reale e' binomiale al 95% (Wilson): con poche partite e' largo, e va letto cosi'.
    Con l'approssimazione normale usata prima, 0-2 o 2-0 davano "0% (±0%)": un intervallo nullo proprio dove
    l'incertezza e' massima.
    """
    from .config import load_format
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in rows(con):
        if r.get("wins") is None or r.get("deck_wr") is None:
            continue
        groups.setdefault((r["set_code"], r["format"]), []).append(r)
    out = []
    for (s, f), rs in sorted(groups.items()):
        fmt = load_format(f)
        w = sum(r["wins"] for r in rs)
        l = sum(r["losses"] for r in rs)
        n = w + l
        exp_games = sum(r["deck_wr"] * (r["wins"] + r["losses"]) for r in rs)
        done = [r for r in rs if r["finished"]]
        exp_w = sum(expected_wins(r["deck_wr"], fmt.event_max_wins, fmt.event_max_losses) for r in done) \
            if fmt.event_max_wins and fmt.event_max_losses else None
        real = w / n if n else None
        lo, hi = wilson(w, n)
        half = max(real - lo, hi - real) if n else None
        out.append({"set": s, "format": f, "drafts": len(rs), "finished": len(done), "games": n, "wins": w,
                    "losses": l, "real_wr": real, "real_wr_ci": half, "real_wr_lo": lo, "real_wr_hi": hi,
                    "expected_wr": exp_games / n if n else None,
                    "event_wins": sum(r["wins"] for r in done), "expected_event_wins": exp_w,
                    "game_data": all(r.get("game_data") for r in rs)})
    return {"groups": out}


def format_table(con: sqlite3.Connection) -> str:
    lines = ["Draft                            Set Formato   Mazzo                 Attesa        Risultato"]
    for r in rows(con):
        wr = (f"{r['deck_wr']:.1%}" + (f" ±{r['deck_wr_sd']:.1%}" if r.get("deck_wr_sd") is not None else "")
              if r.get("deck_wr") is not None else "-")
        res = f"{r['wins']}-{r['losses']}" + (" (finito)" if r.get("finished") else " (in corso)") \
            + (" a mano" if r.get("result_source") == "a mano" else "") if r.get("wins") is not None else "-"
        lines.append(f"{(r.get('first_seen') or '')[:16]:<16} {r['draft_id'][:8]}  {r['set_code']:<4}"
                     f"{r['format']:<9} {(r.get('deck_label') or '-'):<21} {wr:<13} {res}")
    s = summary(con)["groups"]
    if s:
        lines.append("")
        for g in s:
            if not g["games"]:
                continue
            ew = (f"; vittorie negli eventi finiti {g['event_wins']} contro {g['expected_event_wins']:.1f} attese"
                  if g["expected_event_wins"] is not None and g["finished"] else "")
            lines.append(f"{g['set']} {g['format']}: {g['wins']}-{g['losses']} in partite, win rate reale "
                         f"{g['real_wr']:.0%} (95%: {g['real_wr_lo']:.0%}-{g['real_wr_hi']:.0%}) contro attesa {g['expected_wr']:.0%}{ew}"
                         + ("" if g["game_data"] else " [qualita' senza game data del set]"))
    return "\n".join(lines)
