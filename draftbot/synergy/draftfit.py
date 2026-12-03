"""Adattamento delle carte agli archetipi dai soli draft data 17Lands (Fase 14).

Idea dell'utente (2026-11-29): una carta va pesata secondo l'archetipo verso cui si sta andando. Esempio di
TRK: una carta verde che milla e riprende un permanente e' ottima in BG e scarsa in RG, dove non c'e' modo di
sfruttare il cimitero.

I game data (win rate per carta e per coppia, ``connections.py``) arrivano settimane dopo l'uscita del set. I
draft data invece ci sono da subito e, per ogni pick, dicono se la carta e' finita nel mazzo
(``pick_maindeck_rate``). Misura usata:

- colori del mazzo: dai pick finiti nel mazzo, i due colori con piu' carte (almeno 15 carte in mazzo e 4 del
  secondo colore);
- per ogni carta giocabile nella coppia del mazzo: quota di volte in cui e' stata messa in mazzo
  (``md``), e quota di volte in cui e' stata presa quando era nella busta (``pk``, esclusi i primi 5 pick);
- deviazioni con centratura a due vie (carta e coppia), come per la qualita' per coppia dei game data;
- varianza reale dalla covarianza tra due meta' dei draft, restringimento di ogni cella verso 0;
- conversione in punti di win rate con la regressione sulle deviazioni dei game data dei set con entrambi
  (``priors/draftfit_prior.yaml``, stimata da ``fit_prior``).

Verifica su FRA (docs/phase14_report.md): correlazione tra meta' +0,84/+0,94 (md), con i game data +0,50/+0,55.
Le vittorie dell'evento per draft non servono (correlazione tra meta' vicina a 0).

Nessun dato di set nel codice.
"""

from __future__ import annotations

import sqlite3
import zlib
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from ..config import load_format, load_set
from ..engine.book import PAIRS
from ..paths import raw_dir
from ..stats.prior import PRIORS_DIR

MIN_DECK_CARDS = 15     # carte in mazzo (non terre) per riconoscere i colori del mazzo
MIN_SECOND = 4          # carte del secondo colore
SKIP_FIRST = 5          # pick del primo giro esclusi dalla misura "presa" (colori non ancora decisi)
MIN_CELL = 30           # osservazioni per cella carta x coppia
MEASURES = ("md", "pk")


def _draft_path(set_code: str, fmt: str) -> Path | None:
    cfg, f = load_set(set_code), load_format(fmt)
    p = raw_dir("17lands") / f"draft_data_public.{cfg.seventeenlands_expansion}.{f.seventeenlands_event_type}.csv.gz"
    return p if p.is_file() else None


def _card_info(con: sqlite3.Connection, set_code: str) -> tuple[dict[str, str], set[str]]:
    colors, lands = {}, set()
    for n, c, l in con.execute("SELECT name, cost_colors, is_land FROM cards WHERE set_code=?", (set_code,)):
        colors[n] = "".join(x for x in "WUBRG" if x in (c or ""))
        if l:
            lands.add(n)
    return colors, lands


def deck_pair(picks: list[tuple[str, float]], colors: dict[str, str], lands: set[str]) -> str | None:
    """Coppia del mazzo dai pick finiti in mazzo (maindeck rate >= 0,5)."""
    cnt: dict[str, int] = defaultdict(int)
    n = 0
    for name, md in picks:
        if md == md and md >= 0.5 and name not in lands:
            n += 1
            for x in colors.get(name, ""):
                cnt[x] += 1
    if n < MIN_DECK_CARDS:
        return None
    top = sorted(cnt.items(), key=lambda kv: -kv[1])
    if len(top) < 2 or top[1][1] < MIN_SECOND:
        return None
    return "".join(x for x in "WUBRG" if x in (top[0][0], top[1][0]))


def observations(con: sqlite3.Connection, set_code: str, fmt: str, *, as_of: str | None = None,
                 chunksize: int = 50_000) -> dict[str, pd.DataFrame] | None:
    """Osservazioni grezze (carta, coppia, y, meta') dai draft data di un formato."""
    from ..engine.deckmodel import canonical_names
    path = _draft_path(set_code, fmt)
    if path is None:
        return None
    code = load_set(set_code).code
    h = pd.read_csv(path, nrows=0).columns
    pack_cols = [c for c in h if c.startswith("pack_card_")]
    raw = [c[len("pack_card_"):] for c in pack_cols]
    canon = dict(zip(raw, canonical_names(code, raw)))
    names = [canon[r] for r in raw]
    colors, lands = _card_info(con, code)
    two = "pick_2" in h
    meta = ["draft_id", "draft_time", "pack_number", "pick_number", "pick", "pick_maindeck_rate"]
    md2 = "pick_2_maindeck_rate" in h      # assente nei file piu' vecchi (HOB, MSH)
    if two:
        meta += ["pick_2"] + (["pick_2_maindeck_rate"] if md2 else [])
    drafts: dict[str, dict] = defaultdict(lambda: {"picks": [], "seen": []})
    for ch in pd.read_csv(path, usecols=meta + pack_cols, dtype={c: np.int8 for c in pack_cols},
                          chunksize=chunksize):
        if as_of:
            ch = ch[ch["draft_time"].str[:10] <= as_of]
            if not len(ch):
                continue
        P = ch[pack_cols].to_numpy()
        for i, r in enumerate(ch.itertuples(index=False)):
            d = drafts[r.draft_id]
            picked = []
            pairs = [(r.pick, r.pick_maindeck_rate)]
            if two:
                pairs.append((r.pick_2, r.pick_2_maindeck_rate if md2 else np.nan))
            for p, m in pairs:
                if isinstance(p, str) and p:
                    nm = canon.get(p, p)
                    picked.append(nm)
                    d["picks"].append((nm, float(m) if m == m else np.nan))
            if int(r.pack_number) == 0 and int(r.pick_number) < SKIP_FIRST:
                continue
            d["seen"].append(([names[j] for j in np.nonzero(P[i])[0]], picked))
    rows = {"md": [], "pk": []}
    for did, d in drafts.items():
        pair = deck_pair(d["picks"], colors, lands)
        if pair is None:
            continue
        half = zlib.crc32(did.encode()) % 2

        def ok(nm: str) -> bool:
            return nm not in lands and all(x in pair for x in colors.get(nm, "?"))
        for nm, m in d["picks"]:
            if m == m and ok(nm):
                rows["md"].append((nm, pair, m, half))
        for pack, picked in d["seen"]:
            for nm in set(pack):
                if ok(nm):
                    rows["pk"].append((nm, pair, 1.0 if nm in picked else 0.0, half))
    return {k: pd.DataFrame(v, columns=["card", "pair", "y", "half"]) for k, v in rows.items()}


def centered(df: pd.DataFrame, min_n: int = MIN_CELL) -> pd.DataFrame:
    """Media per cella carta x coppia meno l'effetto della carta e della coppia (pesi = osservazioni)."""
    g = df.groupby(["card", "pair"]).agg(n=("y", "size"), m=("y", "mean")).reset_index()
    g = g[g.n >= min_n].copy()
    g = g[g.groupby("card")["card"].transform("size") >= 2].copy()
    g["dev"] = g["m"]
    for _ in range(25):
        for key in ("card", "pair"):
            w = g["n"] * g["dev"]
            g["dev"] -= (w.groupby(g[key]).transform("sum") / g["n"].groupby(g[key]).transform("sum"))
    g["se2"] = (g["m"] * (1 - g["m"])).clip(lower=0.01) / g["n"]
    return g.set_index(["card", "pair"])


def shrunk(df: pd.DataFrame, min_n: int = MIN_CELL) -> tuple[pd.Series, float, float]:
    """Deviazioni ristrette verso 0. Restituisce (serie, tau, correlazione tra meta')."""
    a, b = centered(df[df.half == 0], min_n), centered(df[df.half == 1], min_n)
    j = a[["dev"]].join(b[["dev"]], lsuffix="_a", rsuffix="_b", how="inner")
    tau2 = max(float(np.cov(j.dev_a, j.dev_b)[0, 1]), 0.0) if len(j) > 10 else 0.0
    r = float(j.corr().iloc[0, 1]) if len(j) > 10 else float("nan")
    full = centered(df, min_n)
    k = tau2 / (tau2 + full["se2"]) if tau2 > 0 else 0.0 * full["se2"]
    return full["dev"] * k, float(np.sqrt(tau2)), r


def _cache_path(code: str, formats: tuple[str, ...], as_of: str | None) -> Path:
    from ..paths import data_dir
    return data_dir() / "draftfit" / f"{code}_{'+'.join(formats)}_{as_of or 'all'}.pkl"


def measure(con: sqlite3.Connection, set_code: str, *, formats: tuple[str, ...] | None = None,
            as_of: str | None = None, cache: bool = True) -> tuple[pd.DataFrame, dict]:
    """Deviazioni ristrette ``md`` e ``pk`` per carta x coppia, dai draft data di tutti i formati del set.
    Il risultato si salva in data/draftfit/ (si rifa' se un file dei draft data e' piu' recente)."""
    import pickle
    cfg = load_set(set_code)
    formats = formats or tuple(cfg.formats)
    cp = _cache_path(cfg.code, formats, as_of)
    srcs = [p for p in (_draft_path(set_code, f) for f in formats) if p is not None]
    if cache and cp.is_file() and all(p.stat().st_mtime <= cp.stat().st_mtime for p in srcs):
        with cp.open("rb") as fh:
            return pickle.load(fh)
    res = _measure(con, set_code, formats, as_of)
    if cache:
        cp.parent.mkdir(parents=True, exist_ok=True)
        with cp.open("wb") as fh:
            pickle.dump(res, fh)
    return res


def _measure(con, set_code, formats, as_of):
    obs: dict[str, list[pd.DataFrame]] = {k: [] for k in MEASURES}
    used = []
    for f in formats:
        o = observations(con, set_code, f, as_of=as_of)
        if o is None:
            continue
        used.append(f)
        for k in MEASURES:
            obs[k].append(o[k])
    info: dict = {"formats": used}
    cols = {}
    for k in MEASURES:
        if not obs[k]:
            continue
        s, tau, r = shrunk(pd.concat(obs[k], ignore_index=True))
        cols[k] = s
        info[k] = {"tau": round(tau, 4), "half_corr": round(r, 3), "cells": int(len(s))}
    if not cols:
        return pd.DataFrame(columns=list(MEASURES)), info
    return pd.DataFrame(cols).fillna(0.0), info


# --------------------------------------------------------------------------- calibrazione

def prior_path() -> Path:
    return PRIORS_DIR / "draftfit_prior.yaml"


def load_prior() -> dict | None:
    p = prior_path()
    return yaml.safe_load(p.read_text(encoding="utf-8")) if p.is_file() else None


def fit_prior(con: sqlite3.Connection, sets: list[str]) -> Path:
    """Regressione delle deviazioni dei game data (connections.py, senza restringimento ulteriore) sulle
    deviazioni dai draft data, sui set con entrambi. Coefficienti comuni ai set."""
    from .connections import estimate_pair_dev
    X, Y, per_set = [], [], {}
    for s in sets:
        dm, _ = measure(con, s)
        gd, _tau, _notes = estimate_pair_dev(con, load_set(s).code)
        y = pd.Series({(c, p): v for c, x in gd.items() for p, v in x.items()})
        y.index.names = ["card", "pair"]
        j = dm.join(y.rename("y"), how="inner")
        if len(j) < 50:
            continue
        X.append(j[list(MEASURES)].to_numpy())
        Y.append(j["y"].to_numpy())
        per_set[s] = {"cells": int(len(j)),
                      "corr_md": round(float(np.corrcoef(j["md"], j["y"])[0, 1]), 3),
                      "corr_pk": round(float(np.corrcoef(j["pk"], j["y"])[0, 1]), 3)}
    Xa, Ya = np.vstack(X), np.concatenate(Y)
    beta, *_ = np.linalg.lstsq(Xa, Ya, rcond=None)
    pred = Xa @ beta
    d = {"fitted_at": date.today().isoformat(), "sets": list(per_set),
         "coef": {k: round(float(b), 5) for k, b in zip(MEASURES, beta)},
         "corr_fit": round(float(np.corrcoef(pred, Ya)[0, 1]), 3), "per_set": per_set,
         "notes": ["pair_dev (frazione di win rate) = somma coef[k] * deviazione ristretta k dai draft data",
                   "target: qualita' per coppia dai game data Premier (gia' ristretta)"]}
    p = prior_path()
    p.write_text("# Generato da 'python -m draftbot draftfit --fit-prior'. Non modificare a mano.\n"
                 + yaml.safe_dump(d, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return p


def draft_pair_dev(con: sqlite3.Connection, set_code: str, *, as_of: str | None = None,
                   coef: dict | None = None) -> tuple[dict[str, dict[str, float]], list[str]]:
    """Qualita' per coppia (frazione di win rate) dai draft data, con i coefficienti del prior."""
    coef = coef or (load_prior() or {}).get("coef")
    if not coef:
        return {}, ["draftfit: prior mancante (python -m draftbot draftfit --fit-prior)"]
    dm, info = measure(con, set_code, as_of=as_of)
    if dm.empty:
        return {}, ["draftfit: nessun draft data"]
    v = sum(coef.get(k, 0.0) * dm[k] for k in MEASURES if k in dm)
    out: dict[str, dict[str, float]] = defaultdict(dict)
    for (c, p), x in v.items():
        out[c][p] = float(x)
    notes = [f"qualita' per coppia dai draft data ({', '.join(info['formats'])}): "
             + ", ".join(f"{k} celle {info[k]['cells']}, tau {info[k]['tau']:.3f}, corr meta' {info[k]['half_corr']:+.2f}"
                         for k in MEASURES if k in info)]
    return dict(out), notes


# --------------------------------------------------------------------------- database scritto a mano

def archetypes_path(set_code: str) -> Path:
    from ..config import ROOT
    return ROOT / "sets" / f"{load_set(set_code).code}.archetypes.yaml"


def load_archetypes(set_code: str) -> dict | None:
    p = archetypes_path(set_code)
    if not p.is_file():
        return None
    d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    d.setdefault("archetypes", {})
    d.setdefault("cards", {})
    for v in d["cards"].values():
        for k in list(v):
            if k != "note" and k not in PAIRS:
                raise ValueError(f"{p.name}: coppia sconosciuta {k!r}")
    return d


def hand_ratings(d: dict) -> pd.Series:
    """Valutazioni a mano (-2..+2) come serie (carta, coppia)."""
    return pd.Series({(c, p): float(x) for c, v in d["cards"].items() for p, x in v.items() if p != "note"},
                     dtype=float)


def hand_scale(pdv: dict[str, dict[str, float]], d: dict) -> float:
    """Punti di win rate per unita' della scala scritta a mano, stimati sulle carte che hanno anche i draft
    data (regressione senza intercetta, valutazioni centrate per carta come le deviazioni)."""
    h = hand_ratings(d)
    xs, ys = [], []
    for c in {c for c, _ in h.index}:
        got = pdv.get(c)
        if not got or len(got) < 2:
            continue
        r = {p: float(h.get((c, p), 0.0)) for p in got}
        m = float(np.mean(list(r.values())))
        for p, v in got.items():
            xs.append(r[p] - m)
            ys.append(v)
    x, y = np.array(xs), np.array(ys)
    return float((x @ y) / (x @ x)) if len(x) > 20 and (x @ x) > 0 else 0.0


def with_hand_fallback(pdv: dict[str, dict[str, float]], d: dict | None, castable: dict[str, list[str]]
                       ) -> tuple[dict[str, dict[str, float]], list[str]]:
    """Carte valutate a mano ma senza draft data sufficienti: deviazione = scala x valutazione centrata sulle
    coppie in cui la carta e' giocabile (``castable``: carta -> coppie)."""
    if not d:
        return pdv, []
    k = hand_scale(pdv, d)
    if k <= 0:
        return pdv, ["database a mano: scala non stimabile, non usato"]
    out = {c: dict(x) for c, x in pdv.items()}
    added = []
    for c, v in d["cards"].items():
        if c in out or c not in castable or len(castable[c]) < 2:
            continue
        r = {p: float(v.get(p, 0.0)) for p in castable[c]}
        m = float(np.mean(list(r.values())))
        out[c] = {p: k * (x - m) for p, x in r.items() if abs(x - m) > 1e-9}
        added.append(c)
    return out, [f"database a mano: {k * 100:.2f} punti per unita' (stimata sui draft data), usato per "
                 f"{len(added)} carte senza draft data sufficienti"]
