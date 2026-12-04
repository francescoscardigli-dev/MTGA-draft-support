"""Campione fisso di draft di giocatori forti (Fase 18), salvato nel repository.

Serve a misurare ogni modifica del motore sempre sugli stessi draft, senza riscaricare i dati 17Lands.

Criteri (decisi con l'utente il 2026-11-30):
- giocatori forti: fascia di win rate 17Lands >= 58% (``tier_of`` == "high");
- draft dalla terza settimana del formato in poi (le prime 2 settimane si escludono: il meta si assesta);
- draft completi; estrazione casuale riproducibile (hash del draft id), fino a ``N_DRAFTS`` per set e formato;
- per ogni draft si salvano vittorie e sconfitte: il sottogruppo "mazzi forti" ha almeno ``STRONG_WINS``
  vittorie (Premier 5 su 7; Pick Two 4, il massimo: in entrambi circa un terzo dei draft dei forti).

File: ``samples/<SET>_<formato>.json.gz``. Ogni draft ha l'elenco dei pick (busta, pick, carte della busta,
carte prese); il pool di un pick e' l'insieme delle carte prese prima (verificato in costruzione contro le
colonne ``pool_`` di 17Lands). Dati: 17Lands, licenza CC BY 4.0.

Uso:
    python -m draftbot sample-build FRA --format premier
    python -m draftbot sample-check FRA --format premier [--drafts 300]
"""

from __future__ import annotations

import gzip
import warnings
import json
import zlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import ROOT, format_for, load_set
from ..sources.seventeenlands import ATTRIBUTION
from .backtest import DraftRec, PickRow, draft_data_path

SAMPLES = ROOT / "samples"
N_DRAFTS = 1000
SKIP_DAYS = 14
MIN_BUCKET = 0.58
STRONG_WINS = {"premier": 5, "pick_two": 4}
VERSION = 1


def sample_path(set_code: str, fmt: str) -> Path:
    return SAMPLES / f"{load_set(set_code).code}_{fmt}.json.gz"


def _h(s: str) -> int:
    return zlib.crc32(s.encode())


def build(set_code: str, fmt: str, n: int = N_DRAFTS, chunksize: int = 40_000, log=print) -> Path:
    from .deckmodel import canonical_names
    code = load_set(set_code).code
    fmt_cfg = format_for(fmt, code)
    path = draft_data_path(code, fmt)
    h = pd.read_csv(path, nrows=0).columns
    pack_cols = [c for c in h if c.startswith("pack_card_")]
    raw = [c[len("pack_card_"):] for c in pack_cols]
    pool_cols = [f"pool_{r}" for r in raw]
    names = canonical_names(code, raw)
    canon = dict(zip(raw, names))
    pos = {nm: j for j, nm in enumerate(names)}
    two = "pick_2" in h
    meta = ["draft_id", "draft_time", "pack_number", "pick_number", "pick", "event_match_wins",
            "event_match_losses", "user_game_win_rate_bucket"] + (["pick_2"] if two else [])
    days = pd.read_csv(path, usecols=["draft_time"])["draft_time"].astype(str).str[:10]
    first = pd.Timestamp(days.min())
    since = (first + pd.Timedelta(days=SKIP_DAYS)).strftime("%Y-%m-%d")
    del days
    log(f"{code} {fmt}: primo giorno {first.date()}, campione dai draft dal {since}")
    D: dict[str, dict] = {}
    warnings.filterwarnings("ignore", category=pd.errors.DtypeWarning)
    for ch in pd.read_csv(path, usecols=meta + pack_cols + pool_cols, chunksize=chunksize,
                          dtype={c: np.int8 for c in pack_cols + pool_cols}):
        day = ch["draft_time"].astype(str).str[:10]
        b = pd.to_numeric(ch["user_game_win_rate_bucket"], errors="coerce")
        ch = ch[(day >= since) & (b >= MIN_BUCKET)]
        if not len(ch):
            continue
        P = ch[pack_cols].to_numpy()
        Q = ch[pool_cols].to_numpy()
        for i, r in enumerate(ch.itertuples(index=False)):
            d = D.setdefault(r.draft_id, {"id": r.draft_id, "day": str(r.draft_time)[:10],
                                          "wins": int(r.event_match_wins), "losses": int(r.event_match_losses),
                                          "bucket": float(r.user_game_win_rate_bucket), "picks": [], "pools": []})
            pack = [int(j) for j in np.nonzero(P[i])[0] for _ in range(int(P[i, j]))]
            picked = [canon.get(x, x) for x in (r.pick, getattr(r, "pick_2", None)) if isinstance(x, str) and x]
            d["picks"].append([int(r.pack_number), int(r.pick_number), pack, [pos[x] for x in picked]])
            d["pools"].append(sorted(int(j) for j in np.nonzero(Q[i])[0] for _ in range(int(Q[i, j]))))
    full = [d for d in D.values() if len(d["picks"]) == fmt_cfg.total_picks]
    log(f"draft di giocatori forti dal {since}: {len(D)}, completi {len(full)}")
    if not full:
        raise RuntimeError(f"nessun draft di giocatori forti dal {since}: dati del formato ancora troppo recenti")
    full.sort(key=lambda d: _h(d["id"]))
    chosen = full[:n]
    # il pool di un pick = carte prese prima: verifica contro le colonne pool_ di 17Lands
    # (MSH Pick Two: le colonne pool_ di 17Lands contengono solo la prima delle due carte prese; si accetta se
    # la differenza si spiega esattamente cosi' e si usa il pool completo ricostruito dai pick)
    bad = bad_first = 0
    for d in chosen:
        order = sorted(range(len(d["picks"])), key=lambda k: (d["picks"][k][0], d["picks"][k][1]))
        acc: list[int] = []
        first: list[int] = []
        for k in order:
            bad += sorted(acc) != d["pools"][k]
            bad_first += sorted(first) != d["pools"][k]
            acc += d["picks"][k][3]
            first += d["picks"][k][3][:1]
        d["picks"] = [d["picks"][k] for k in order]
        del d["pools"]
    n_picks = sum(len(d["picks"]) for d in chosen)
    log(f"pool ricostruito dai pick diverso da quello di 17Lands in {bad} pick su {n_picks}")
    note = ""
    if bad > 0.01 * n_picks:
        if bad_first <= 0.01 * n_picks:
            note = ("pool_ di 17Lands con la sola prima carta presa a ogni pick: pool ricostruito dai pick "
                    "(entrambe le carte)")
            log("nota: " + note)
        else:
            raise RuntimeError("pool non ricostruibile dai pick: il formato del file va cambiato")
    strong = STRONG_WINS.get(fmt, 5)
    out = {"version": VERSION, "set": code, "format": fmt, "attribution": ATTRIBUTION,
           "criteria": {"min_bucket": MIN_BUCKET, "since": since, "skip_days": SKIP_DAYS, "strong_wins": strong,
                        "drafts_available": len(full), "note": note},
           "cards": names, "drafts": chosen}
    p = sample_path(code, fmt)
    p.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(out, separators=(",", ":")).encode("utf-8")
    with open(p, "wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", mtime=0) as f:   # mtime=0: file riproducibile
        f.write(data)
    n_strong = sum(d["wins"] >= strong for d in chosen)
    log(f"scritto {p} ({p.stat().st_size / 1e6:.1f} MB): {len(chosen)} draft, di cui {n_strong} con almeno "
        f"{strong} vittorie")
    return p


@dataclass
class Sample:
    set_code: str
    format: str
    criteria: dict
    drafts: list[DraftRec]
    wins: dict[str, int]
    losses: dict[str, int]

    def strong_deck(self, draft_id: str) -> bool:
        return self.wins[draft_id] >= self.criteria["strong_wins"]


def load(set_code: str, fmt: str, path: Path | None = None) -> Sample:
    p = path or sample_path(set_code, fmt)
    with gzip.open(p, "rt", encoding="utf-8") as f:
        raw = json.load(f)
    cards = raw["cards"]
    drafts, wins, losses = [], {}, {}
    for d in raw["drafts"]:
        rec = DraftRec(d["id"], d["day"], "high")
        acc: list[str] = []
        for pack_n, pick_n, pack, picked in d["picks"]:
            got = [cards[j] for j in picked]
            rec.picks.append(PickRow(pack_n, pick_n, [cards[j] for j in pack], sorted(acc), got))
            acc += got
        drafts.append(rec)
        wins[d["id"]], losses[d["id"]] = d["wins"], d["losses"]
    return Sample(raw["set"], raw["format"], raw["criteria"], drafts, wins, losses)


def campione_tag(S: Sample, sampling: str = "primi", skip_days: int = 0) -> str:
    """Suffisso del modello dei pick stimato senza i draft del campione (B3): firma dei draft esclusi, delle opzioni
    di stima e del codice."""
    from . import affinity as aff
    from .cachekey import ids_hash, key
    k = key(excluded=ids_hash(d.draft_id for d in S.drafts), max_drafts=aff.MAX_DRAFTS, sampling=sampling,
            skip_days=skip_days)
    return f"_campione_{k}"


def check(set_code: str, fmt: str, n_drafts: int = 300, log=print, pick_model: str = "campione",
          sampling: str = "primi", skip_days: int = 0) -> dict:
    """Accordo top-1 del motore completo (come nella UI) con i giocatori del campione: tutti i forti e il
    sottogruppo dei mazzi forti. La qualita' delle carte viene da tutti i dati del set: il valore assoluto e'
    un po' ottimista; i confronti tra versioni del motore sullo stesso campione sono corretti.

    ``pick_model`` (Fase 22c): ``off`` = strato senza il modello dei pick del set; ``campione`` = con il modello
    stimato sui draft data del set **senza i draft del campione** (quello del tool li contiene)."""
    from .. import db
    from ..live import load_engine
    from .backtest import _cards
    from .pick import recommend
    from .signals import SignalState, extra_logits, future_shift
    S = load(set_code, fmt)
    con = db.connect()
    eng = load_engine(con, S.set_code, fmt)
    from . import affinity as aff
    from .imitation import load as load_imitation
    base_layer, aff_layer = load_imitation(fmt), load_imitation(fmt, affinity=True)
    eng.affinity, eng.imitation = None, base_layer
    if pick_model == "campione" and aff_layer is not None:
        path = aff.model_path(S.set_code, fmt, campione_tag(S, sampling, skip_days))
        am = aff.load(path) or aff.fit_for_set(S.set_code, fmt, exclude={d.draft_id for d in S.drafts}, path=path,
                                               sampling=sampling, skip_days=skip_days, log=log)
        if am is not None:
            eng.affinity, eng.imitation = am, aff_layer
    log(f"modello dei pick: {'attivo (stimato senza i draft del campione)' if eng.affinity is not None else 'spento'}")
    fmt_cfg = format_for(fmt, S.set_code)
    book = eng.projector.book
    wheel_fn = (lambda rem: eng.wheel.survival(rem, fmt_cfg, eng.pop)) if eng.wheel is not None else None
    imit = eng.imitation_args()
    drafts = S.drafts[:n_drafts]
    per_draft = []
    for d in drafts:
        st = SignalState()
        n = ok = 0
        for p in d.picks:
            pack = _cards(book, p.pack)
            xl = sh = None
            if eng.signal_model is not None:
                st.observe(p.pack_number, p.pick_number, pack, fmt_cfg, eng.signal_base)
                xl = extra_logits(eng.signal_model, st, fmt_cfg.pass_directions[p.pack_number])
                sh = future_shift(st, fmt_cfg, p.pack_number, p.pick_number, eng.signal_model.future_shift,
                                  getattr(eng.signal_model, "future_shift_pair", 0.0))
            if len(pack) < len(p.pack) or len(p.picked) != fmt_cfg.picks_per_turn:
                continue
            opts, _ = recommend(eng.projector, _cards(book, p.pool), pack, k=1, extra_logits=xl, wheel=wheel_fn,
                                shift=sh, imitation=imit)
            n += 1
            ok += bool(opts) and tuple(sorted(opts[0].names)) == tuple(sorted(p.picked))
        per_draft.append((d.draft_id, n, ok))
    arr = np.array([(n, ok, S.strong_deck(i)) for i, n, ok in per_draft], dtype=float)
    rng = np.random.default_rng(0)

    def rate(a):
        idx = rng.integers(0, len(a), size=(1000, len(a)))
        b = a[idx, 1].sum(-1) / a[idx, 0].sum(-1)
        return a[:, 1].sum() / a[:, 0].sum(), np.percentile(b, 2.5), np.percentile(b, 97.5)

    res = {"set": S.set_code, "format": fmt, "drafts": len(drafts), "picks": int(arr[:, 0].sum()),
           "top1": rate(arr), "strong": rate(arr[arr[:, 2] == 1]), "n_strong": int(arr[:, 2].sum()),
           "per_draft": per_draft, "strong_ids": {i for i, *_ in per_draft if S.strong_deck(i)}}
    log(f"{S.set_code} {fmt}: {len(drafts)} draft del campione, {res['picks']} pick")
    log(f"  top-1 con i forti: {res['top1'][0]:.2%} [{res['top1'][1]:.2%}, {res['top1'][2]:.2%}]")
    log(f"  top-1 con i forti con almeno {S.criteria['strong_wins']} vittorie ({res['n_strong']} draft): "
        f"{res['strong'][0]:.2%} [{res['strong'][1]:.2%}, {res['strong'][2]:.2%}]")
    return res


def paired(a: dict, b: dict, strong_only: bool = False) -> tuple[float, float, float]:
    """Differenza di top-1 a - b tra due esiti di ``check`` sugli stessi draft, con intervallo al 95% appaiato
    (bootstrap sui draft, ``imitation.paired_ci``). ``strong_only``: solo i draft con mazzo forte (B14)."""
    from .imitation import paired_ci
    ra = {i: (n, ok) for i, n, ok in a["per_draft"]}
    rb = {i: (n, ok) for i, n, ok in b["per_draft"]}
    ids = [i for i in ra if i in rb and (not strong_only or i in a.get("strong_ids", ()))]
    if not ids:
        raise ValueError("nessun draft in comune")
    A = np.array([ra[i] for i in ids], dtype=float)
    B = np.array([rb[i] for i in ids], dtype=float)
    if not np.array_equal(A[:, 0], B[:, 0]):
        raise ValueError("i due esiti non hanno gli stessi pick per draft")
    return paired_ci(A, B)


def write_csv(path: Path, runs: dict[str, dict]) -> Path:
    """Esito per draft di una o piu' configurazioni: ``draft_id, mazzo_forte, pick, ok_<configurazione>...``."""
    import csv
    names = list(runs)
    first = runs[names[0]]
    rows = {i: [i, int(i in first.get("strong_ids", ())), n] for i, n, _ in first["per_draft"]}
    for nm in names:
        r = {i: ok for i, _, ok in runs[nm]["per_draft"]}
        for i in rows:
            rows[i].append(r.get(i, ""))
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["draft_id", "mazzo_forte", "pick"] + [f"ok_{nm}" for nm in names])
        w.writerows(rows.values())
    return path
