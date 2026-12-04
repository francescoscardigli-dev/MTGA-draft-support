"""Fase 22: modello di pick leggero per set (preferenze per carta e affinita' con il pool).

Idea da RyanSaxe/mtg (Apache-2.0), che addestra per ogni set un transformer sui pick 17Lands. Qui una
versione piccola, in numpy, senza nuove dipendenze. Per una carta ``c`` in busta, con il pool ``P``:

    s(c | P) = b_c + g_c * avanzamento + u_c . media_{p in P} v_p

- ``b_c``: quanto la carta e' presa in generale (al di la' di qualita' e popolarita' misurate altrove);
- ``g_c``: quanto la preferenza cambia nel corso del draft (es. terre e carte da wheel);
- ``u_c``, ``v_p``: vettori corti (``dim`` numeri) imparati, il cui prodotto e' l'affinita' tra la carta e
  le carte gia' prese (colori, archetipo, sinergie viste dai giocatori).

P(scelta) = softmax(s) sulle carte della busta; in Pick Two sulle coppie, con s(coppia) = s(c1) + s(c2).
Stima per massima verosimiglianza (Adam, minibatch, penalita' L2) sui draft data 17Lands di un set fino a
un giorno di taglio. Nessun dato di un set nel codice: i parametri si stimano dai file 17Lands.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import format_for
from ..stats.ingest import tier_of
from .backtest import _h, draft_data_path
from . import progress as _progress

MAX_POOL = 45
# Nel tool (Fase 22c): servono almeno MIN_DRAFTS draft (con 1.000 si ha circa tre quarti del guadagno); se ne usano
# al massimo MAX_DRAFTS, per la memoria e il tempo sul computer dell'utente (FRA: 10.000 draft 64,1% contro 65,1%
# con tutti).
MIN_DRAFTS = 1000
MAX_DRAFTS = 20000
DIM = 12


def late_turns(fmt_cfg) -> int:
    """Turni finali di ogni busta 'di risulta' (Fase 22b: carte quasi mai giocate): Premier 3, Pick Two 2."""
    return 3 if fmt_cfg.picks_per_turn == 1 else 2


@dataclass
class PickData:
    """Pick in forma compatta: indici delle carte (``-1`` = vuoto)."""
    cards: list[str]
    pack: np.ndarray      # n x carte per busta (int16)
    pool: np.ndarray      # n x MAX_POOL (int16)
    chosen: np.ndarray    # n x picks_per_turn (int16): indici delle carte prese
    progress: np.ndarray  # n (float32), 0 = primo pick, 1 = ultimo
    draft: np.ndarray     # n (int32): indice del draft
    day: np.ndarray       # n (str): giorno del draft
    tier: np.ndarray      # n (str)

    def __len__(self) -> int:
        return len(self.chosen)

    def subset(self, m: np.ndarray) -> "PickData":
        return PickData(self.cards, self.pack[m], self.pool[m], self.chosen[m], self.progress[m],
                        self.draft[m], self.day[m], self.tier[m])


SAMPLINGS = ("primi", "caso", "recenti")


def set_start_day(set_code: str, con=None) -> str | None:
    """Primo giorno del set nei dati 17Lands: il piu' presto tra i formati, dai draft data e dai game data
    importati nel database (``stat_picks``, ``stat_games``). ``None`` se il set non e' nel database."""
    from .. import db
    c = con or db.connect()
    days = [r[0] for r in c.execute("SELECT MIN(day) FROM stat_picks WHERE set_code = ? UNION ALL "
                                    "SELECT MIN(day) FROM stat_games WHERE set_code = ?", (set_code, set_code))
            if r[0]]
    return min(days) if days else None


def shift_day(day: str, n: int) -> str:
    from datetime import date, timedelta
    return (date.fromisoformat(day) + timedelta(days=n)).isoformat()


def draft_days(set_code: str, fmt: str, *, since: str | None = None, until: str | None = None,
               tiers: tuple[str, ...] | None = None, exclude: set[str] | None = None,
               chunksize: int = 200_000) -> pd.Series:
    """Giorno di ogni draft dei draft data (indice: draft id), con gli stessi filtri di ``read_picks``. Legge
    solo poche colonne: serve a scegliere il campione prima di leggere le buste."""
    path = draft_data_path(set_code, fmt)
    parts = []
    for ch in pd.read_csv(path, usecols=["draft_id", "draft_time", "user_game_win_rate_bucket"], dtype=str,
                          chunksize=chunksize):
        ch = ch.drop_duplicates("draft_id")
        day = ch["draft_time"].str[:10]
        m = pd.Series(True, index=ch.index)
        if since:
            m &= day >= since
        if until:
            m &= day <= until
        if tiers:
            m &= tier_of(ch["user_game_win_rate_bucket"]).isin(tiers)
        if exclude:
            m &= ~ch["draft_id"].isin(exclude)
        parts.append(pd.Series(day[m].to_numpy(), index=ch["draft_id"][m].to_numpy()))
    s = pd.concat(parts) if parts else pd.Series(dtype=object)
    return s[~s.index.duplicated()]


def choose_drafts(days: pd.Series, sampling: str, max_drafts: int, seed: int) -> set[str]:
    """``caso``: ``max_drafts`` draft uniformi (per hash) tra quelli dati; ``recenti``: i piu' recenti (a parita'
    di giorno, per hash). I giorni sono gia' limitati alla finestra (mai un draft dopo il taglio)."""
    ids = days.index.to_numpy()
    hv = np.array([_h(str(x), seed) for x in ids], dtype=np.int64)
    if sampling == "caso":
        order = np.argsort(hv, kind="stable")
    elif sampling == "recenti":
        # giorno come numero (20261013); una data mancante o strana conta come la piu' vecchia invece di fermare la
        # stima (Prepara userebbe lo strato senza modello dei pick)
        num = pd.to_numeric(days.astype(str).str.replace("-", "", regex=False), errors="coerce").fillna(0)
        order = np.lexsort((hv, -num.to_numpy(dtype=np.int64)))
    else:
        raise ValueError(f"campionamento sconosciuto: {sampling}")
    return set(ids[order[:max_drafts]].tolist())


def sample_window(set_code: str, fmt: str, *, since: str | None, until: str | None, skip_days: int,
                  tiers=None, exclude=None, min_drafts: int = 0, log=print) -> tuple[str | None, dict]:
    """Inizio della finestra dei draft con i primi ``skip_days`` giorni del set esclusi. Se ne restano meno di
    ``min_drafts`` si usano anche i primi giorni (set appena uscito) e lo si dice. Restituisce il ``since`` da usare
    e un riassunto (giorno di inizio del set, draft con e senza i primi giorni, se l'esclusione e' applicata)."""
    info = {"skip_days": skip_days, "start_day": None, "applied": False}
    if not skip_days:
        return since, info
    start = set_start_day(set_code)
    days = draft_days(set_code, fmt, since=since, until=until, tiers=tiers, exclude=exclude)
    if start is None:
        start = min(days) if len(days) else None
    info["start_day"] = start
    info["drafts_all"] = int(len(days))
    if start is None:
        return since, info
    first_ok = shift_day(start, skip_days)
    n_after = int((days >= first_ok).sum())
    info["drafts_after"] = n_after
    if n_after < max(min_drafts, 1):
        log(f"{set_code} {fmt}: senza i primi {skip_days} giorni del set (dal {start}) restano {n_after} draft "
            f"(ne servono {min_drafts}): uso anche i primi giorni")
        return since, info
    info["applied"] = True
    return max(since or first_ok, first_ok), info


def read_picks(set_code: str, fmt: str, *, since: str | None = None, until: str | None = None,
               tiers: tuple[str, ...] | None = None, max_drafts: int | None = None, seed: int = 0,
               exclude: set[str] | None = None, skip_late: bool = False, chunksize: int = 50_000,
               sampling: str = "primi", skip_days: int = 0, min_drafts: int = 0, log=print) -> PickData:
    """Pick dei draft data 17Lands in forma compatta. ``max_drafts``: campione riproducibile;
    ``exclude``: draft id da lasciare fuori (es. quelli usati per stimare lo strato di imitazione);
    ``skip_late``: senza gli ultimi turni di ogni busta (``late_turns``).

    Revisione, M1. ``sampling`` (conta solo con ``max_drafts``): ``primi`` = come in origine (una quota per hash
    che cala mentre si legge il file, in ordine di data: quasi solo i primi giorni nei set grandi); ``caso`` =
    uniforme sui draft della finestra; ``recenti`` = i piu' recenti della finestra (con ``until``: prima del
    taglio). ``skip_days``: senza i primi giorni del set (``sample_window``; ripiego con meno di ``min_drafts``)."""
    from .deckmodel import canonical_names
    if sampling not in SAMPLINGS:
        raise ValueError(f"campionamento sconosciuto: {sampling} (ammessi: {', '.join(SAMPLINGS)})")
    window = {"skip_days": skip_days, "applied": False}
    if skip_days:
        since, window = sample_window(set_code, fmt, since=since, until=until, skip_days=skip_days, tiers=tiers,
                                      exclude=exclude, min_drafts=min_drafts, log=log)
    chosen_ids = None
    if max_drafts and sampling != "primi":
        days = draft_days(set_code, fmt, since=since, until=until, tiers=tiers, exclude=exclude)
        chosen_ids = choose_drafts(days, sampling, max_drafts, seed)
    path = draft_data_path(set_code, fmt)
    fcfg = format_for(fmt, set_code)
    h = pd.read_csv(path, nrows=0).columns
    pack_cols = [c for c in h if c.startswith("pack_card_")]
    pool_cols = [c for c in h if c.startswith("pool_")]
    names = canonical_names(set_code, [c[len("pack_card_"):] for c in pack_cols])
    pool_names = canonical_names(set_code, [c[len("pool_"):] for c in pool_cols])
    cards = sorted(set(names) | set(pool_names))
    idx = {n: i for i, n in enumerate(cards)}
    pack_map = np.array([idx[n] for n in names], dtype=np.int16)
    pool_map = np.array([idx[n] for n in pool_names], dtype=np.int16)
    raw_to_idx = {c[len("pack_card_"):]: idx[n] for c, n in zip(pack_cols, names)}
    meta = ["draft_id", "draft_time", "pack_number", "pick_number", "pick", "user_game_win_rate_bucket"]
    two = fcfg.picks_per_turn == 2  # i draft data Premier hanno anche pick_2, vuota
    if two:
        meta.append("pick_2")
    n_turn = fcfg.picks_per_turn
    dtypes = {c: np.int8 for c in pack_cols + pool_cols}
    dtypes.update({m: str for m in meta})
    frac = 1.0
    if max_drafts and chosen_ids is None:
        frac = None  # deciso al primo pezzo: si tiene una quota dei draft per hash
    out = {k: [] for k in ("pack", "pool", "chosen", "progress", "draft", "day", "tier", "late")}
    did: dict[str, int] = {}
    t0 = time.time()
    rows = 0
    for ch in pd.read_csv(path, usecols=meta + pack_cols + pool_cols, dtype=dtypes, chunksize=chunksize):
        day = ch["draft_time"].str[:10]
        m = pd.Series(True, index=ch.index)
        if since:
            m &= day >= since
        if until:
            m &= day <= until
        tier = tier_of(ch["user_game_win_rate_bucket"])
        if tiers:
            m &= tier.isin(tiers)
        if exclude:
            m &= ~ch["draft_id"].isin(exclude)
        if chosen_ids is not None:
            m &= ch["draft_id"].isin(chosen_ids)
        elif max_drafts:
            hv = ch["draft_id"].map(lambda s: _h(s, seed) % 1_000_000 / 1_000_000)
            m &= hv < (frac if frac is not None else 1.0)
        ch, day, tier = ch[m], day[m], tier[m]
        if not len(ch):
            continue
        P = ch[pack_cols].to_numpy()
        Q = ch[pool_cols].to_numpy()
        n = len(ch)
        pack = np.full((n, fcfg.pack_size), -1, dtype=np.int16)
        pool = np.full((n, MAX_POOL), -1, dtype=np.int16)
        for i in range(n):
            jj = np.repeat(np.nonzero(P[i])[0], P[i][P[i] > 0])[: fcfg.pack_size]
            pack[i, : len(jj)] = pack_map[jj]
            kk = np.repeat(np.nonzero(Q[i])[0], Q[i][Q[i] > 0])[:MAX_POOL]
            pool[i, : len(kk)] = pool_map[kk]
        chosen = np.full((n, n_turn), -1, dtype=np.int16)
        chosen[:, 0] = ch["pick"].map(lambda x: raw_to_idx.get(x, -1)).to_numpy()
        if two:
            chosen[:, 1] = ch["pick_2"].map(lambda x: raw_to_idx.get(x, -1) if isinstance(x, str) else -1).to_numpy()
        pn = ch["pack_number"].astype(int).to_numpy()
        kn = ch["pick_number"].astype(int).to_numpy()
        prog = _progress.of_pick(fcfg, pn, kn)
        ids = ch["draft_id"].to_numpy()
        dd = np.array([did.setdefault(x, len(did)) for x in ids], dtype=np.int32)
        out["pack"].append(pack)
        out["pool"].append(pool)
        out["chosen"].append(chosen)
        out["progress"].append(prog.astype(np.float32))
        out["draft"].append(dd)
        out["day"].append(day.to_numpy())
        out["tier"].append(tier.astype(str).to_numpy())
        out["late"].append(kn >= fcfg.picks_per_pack - late_turns(fcfg))
        rows += n
        if max_drafts and frac is None:
            frac = 1.0
        if max_drafts and chosen_ids is None and len(did) > 1.3 * max_drafts:
            frac = max(frac * 0.7, 1e-4)
    if not rows:
        raise ValueError(f"nessun pick {set_code} {fmt} nel periodo richiesto")
    data = PickData(cards, *(np.concatenate(out[k]) for k in ("pack", "pool", "chosen", "progress", "draft",
                                                               "day", "tier")))
    late = np.concatenate(out["late"])
    # pool ricostruiti dai pick dove quelli di 17Lands sono a meta' (OM1, MSH Pick Two): prima di togliere gli
    # ultimi pick, che servono alla ricostruzione (revisione, A1)
    data.pool, n_fixed = rebuild_pool_array(data.pool, data.chosen, data.draft, data.progress)
    if n_fixed:
        log(f"{set_code} {fmt}: pool ricostruito dai pick in {n_fixed} righe su {len(data)} (colonne pool_ incomplete)")
    if skip_late:
        data = data.subset(~late)
    # pick validi: carte prese riconosciute e presenti in busta
    ok = (data.chosen >= 0).all(1)
    for j in range(data.chosen.shape[1]):
        ok &= (data.pack == data.chosen[:, [j]]).any(1)
    data = data.subset(ok)
    if max_drafts:
        keep = np.unique(data.draft)
        keep = keep[np.argsort([_h(str(k), seed + 7) for k in keep])][:max_drafts]
        data = data.subset(np.isin(data.draft, keep))
    log(f"{set_code} {fmt}: {len(data)} pick da {len(np.unique(data.draft))} draft "
        f"({time.time() - t0:.0f} s)")
    data.window = window | {"sampling": sampling, "since": since or ""}
    return data


def rebuild_pool_array(pool: np.ndarray, chosen: np.ndarray, draft: np.ndarray, progress: np.ndarray
                       ) -> tuple[np.ndarray, int]:
    """Come ``backtest.rebuild_pools`` sugli array di ``read_picks``: il pool di una riga diventa quello delle carte
    prese prima nello stesso draft se il pool di 17Lands ne e' un sottoinsieme incompleto (OM1 e MSH Pick Two:
    solo la prima carta di ogni turno). Le righe di un draft possono stare in pezzi diversi del file: qui si
    lavora sull'insieme gia' letto. Restituisce il nuovo array e il numero di righe corrette."""
    from collections import Counter
    n = len(pool)
    if not n:
        return pool, 0
    n_turn = chosen.shape[1]
    order = np.lexsort((progress, draft))
    d_sorted = draft[order]
    # numero di righe precedenti dello stesso draft: pool atteso = n_prev * carte per turno
    start = np.r_[0, np.nonzero(d_sorted[1:] != d_sorted[:-1])[0] + 1]
    first = np.repeat(start, np.diff(np.r_[start, n]))
    n_prev = np.empty(n, dtype=np.int64)
    n_prev[order] = np.arange(n) - first
    plen = (pool >= 0).sum(1)
    suspect = plen < n_prev * n_turn          # pool piu' corto delle carte gia' prese: da controllare
    if not suspect.any():
        return pool, 0
    out = pool.copy()
    fixed = 0
    bad_drafts = set(np.unique(draft[suspect]).tolist())
    for a, b in zip(start, np.r_[start[1:], n]):
        if int(d_sorted[a]) not in bad_drafts:
            continue
        if len(np.unique(progress[order[a:b]])) < b - a:
            continue                            # righe ripetute: draft lasciato com'e'
        acc: list[int] = []
        for r in order[a:b]:
            have = Counter(int(x) for x in pool[r] if x >= 0)
            want = Counter(acc)
            if have != want and not (have - want):
                row = acc[: pool.shape[1]]
                out[r] = -1
                out[r, : len(row)] = row
                fixed += 1
            acc += [int(x) for x in chosen[r] if x >= 0]
    return out, fixed


# --------------------------------------------------------------------------- modello

@dataclass
class AffinityModel:
    cards: list[str]
    b: np.ndarray
    g: np.ndarray
    U: np.ndarray
    V: np.ndarray
    notes: list[str] = field(default_factory=list)

    @property
    def index(self) -> dict[str, int]:
        return {n: i for i, n in enumerate(self.cards)}

    def card_scores(self, pack_idx: np.ndarray, pool_idx: np.ndarray, progress: float) -> np.ndarray:
        """Punteggi delle carte (indici, ``-1`` ignorati -> -inf) dato il pool."""
        pool_idx = pool_idx[pool_idx >= 0]
        m = self.V[pool_idx].mean(0) if len(pool_idx) else np.zeros(self.V.shape[1])
        s = np.full(len(pack_idx), -np.inf)
        ok = pack_idx >= 0
        c = pack_idx[ok]
        s[ok] = self.b[c] + self.g[c] * progress + self.U[c] @ m
        return s

    def score_names(self, pack: list[str], pool: list[str], progress: float) -> dict[str, float]:
        ix = self.index
        p = np.array([ix.get(n, -1) for n in pack])
        q = np.array([ix.get(n, -1) for n in pool])
        s = self.card_scores(p, q, progress)
        return {n: float(v) for n, v in zip(pack, s) if np.isfinite(v)}


def _pair_index(k: int) -> tuple[np.ndarray, np.ndarray]:
    i, j = np.triu_indices(k, 1)
    return i, j


def loss_grad(params: list[np.ndarray], data: PickData, ii: np.ndarray, l2: float = 0.0
              ) -> tuple[float, list[np.ndarray]]:
    """Somma di -log P(scelta) sui pick ``ii`` e gradiente (media sul batch, piu' L2). Le copie uguali di una
    carta (o le coppie uguali) contano come la stessa scelta: P = somma sulle copie."""
    b, g, U, V = params
    dim = U.shape[1]
    K = data.pack.shape[1]
    two = data.chosen.shape[1] == 2
    C = data.pack[ii].astype(np.int64)                                  # B x K
    mask = C >= 0
    Cz = np.where(mask, C, 0)
    Pp = data.pool[ii].astype(np.int64)
    pm = Pp >= 0
    npool = np.maximum(pm.sum(1), 1)
    Pz = np.where(pm, Pp, 0)
    Vm = (V[Pz] * pm[..., None]).sum(1) / npool[:, None]               # B x dim
    prog = data.progress[ii][:, None].astype(float)
    Uc = U[Cz]                                                          # B x K x dim
    s = b[Cz] + g[Cz] * prog + (Uc * Vm[:, None, :]).sum(-1)           # B x K
    if not two:
        os_, omask = s, mask
        hit = mask & (C == data.chosen[ii, :1])
    else:
        pi, pj = _pair_index(K)
        os_ = s[:, pi] + s[:, pj]
        omask = mask[:, pi] & mask[:, pj]  # due copie della stessa carta: coppia valida
        a, c2 = data.chosen[ii, 0][:, None], data.chosen[ii, 1][:, None]
        hit = omask & (((C[:, pi] == a) & (C[:, pj] == c2)) | ((C[:, pi] == c2) & (C[:, pj] == a)))
    z = np.where(omask, os_, -np.inf)
    z = z - z.max(1, keepdims=True)
    e = np.exp(z)
    p = e / e.sum(1, keepdims=True)
    ph = np.where(hit, p, 0.0)
    psum = ph.sum(1, keepdims=True)
    loss = float(-np.log(psum + 1e-300).sum())
    do = p - ph / np.maximum(psum, 1e-300)                              # dL/d(punteggio dell'opzione)
    do = np.where(omask, do, 0.0)
    ds = do if not two else _scatter_pairs(do, pi, pj, K)
    ds = np.where(mask, ds, 0.0)
    n_cards = len(b)
    gb = np.zeros(n_cards)
    gg = np.zeros(n_cards)
    gU = np.zeros_like(U)
    gV = np.zeros_like(V)
    np.add.at(gb, Cz.ravel(), ds.ravel())
    np.add.at(gg, Cz.ravel(), (ds * prog).ravel())
    np.add.at(gU, Cz.ravel(), (ds[..., None] * Vm[:, None, :]).reshape(-1, dim))
    dVm = (ds[..., None] * Uc).sum(1) / npool[:, None]                  # B x dim
    np.add.at(gV, Pz.ravel(), (dVm[:, None, :] * pm[..., None]).reshape(-1, dim))
    B = len(ii)
    grads = [gb / B + l2 * b, gg / B + l2 * g, gU / B + l2 * U, gV / B + l2 * V]
    return loss, grads


def fit(data: PickData, dim: int = 12, l2: float = 1e-4, epochs: int = 6, batch: int = 512, lr: float = 0.02,
        seed: int = 0, valid: PickData | None = None, log=print) -> AffinityModel:
    """Stima per minibatch (Adam); il passo si dimezza a ogni epoca nella seconda meta'."""
    rng = np.random.default_rng(seed)
    n_cards = len(data.cards)
    params = [np.zeros(n_cards), np.zeros(n_cards), rng.normal(0, 0.05, (n_cards, dim)),
              rng.normal(0, 0.05, (n_cards, dim))]
    mom = [np.zeros_like(p) for p in params]
    vel = [np.zeros_like(p) for p in params]
    step = 0
    n = len(data)
    for ep in range(epochs):
        order = rng.permutation(n)
        tot = 0.0
        rate = lr * (0.5 ** max(0, ep + 1 - epochs // 2))
        for s0 in range(0, n, batch):
            loss, grads = loss_grad(params, data, order[s0:s0 + batch], l2)
            tot += loss
            step += 1
            for p_, m_, v_, gr in zip(params, mom, vel, grads):
                m_ *= 0.9
                m_ += 0.1 * gr
                v_ *= 0.999
                v_ += 0.001 * gr * gr
                p_ -= rate * (m_ / (1 - 0.9 ** step)) / (np.sqrt(v_ / (1 - 0.999 ** step)) + 1e-8)
        msg = f"epoca {ep + 1}: log-verosimiglianza media {-tot / n:.3f}"
        if valid is not None and len(valid):
            t1, ll = evaluate(AffinityModel(data.cards, *[p.copy() for p in params]), valid)
            msg += f"; verifica top-1 {t1:.1%}, log-ver. {ll:.3f}"
        log(msg)
    return AffinityModel(data.cards, *params, notes=[f"dim {dim}, l2 {l2}, {n} pick, {epochs} epoche"])


def _scatter_pairs(dps: np.ndarray, pi: np.ndarray, pj: np.ndarray, K: int) -> np.ndarray:
    A = np.zeros((len(pi), K))
    A[np.arange(len(pi)), pi] = 1.0
    A[np.arange(len(pj)), pj] = 1.0
    return dps @ A


def option_scores(model: AffinityModel, data: PickData, i: int) -> tuple[np.ndarray, np.ndarray]:
    """Punteggi delle opzioni del pick ``i`` e maschera delle opzioni scelte (carte o coppie)."""
    C = data.pack[i].astype(np.int64)
    s = model.card_scores(C, data.pool[i].astype(np.int64), float(data.progress[i]))
    if data.chosen.shape[1] == 1:
        return s, C == data.chosen[i, 0]
    pi, pj = _pair_index(len(C))
    ok = np.isfinite(s[pi]) & np.isfinite(s[pj])
    ps = np.where(ok, s[pi] + s[pj], -np.inf)
    a, c2 = data.chosen[i]
    hit = ok & (((C[pi] == a) & (C[pj] == c2)) | ((C[pi] == c2) & (C[pj] == a)))
    return ps, hit


def evaluate(model: AffinityModel, data: PickData) -> tuple[float, float]:
    """Top-1 (le carte o coppie uguali contano come la stessa scelta) e log-verosimiglianza media."""
    t1, ll = 0, 0.0
    for i in range(len(data)):
        s, hit = option_scores(model, data, i)
        best = np.nanmax(s)
        t1 += bool(hit[s == best].any())
        e = np.exp(s - best)
        ll += np.log(e[hit].sum() / e.sum())
    return t1 / len(data), ll / len(data)


# --------------------------------------------------------------------------- nel tool (Fase 22c)

def option_affinity(model: AffinityModel, keys: list[tuple[str, ...]], pool: list[str], progress: float
                    ) -> np.ndarray:
    """Punteggio del modello per ogni opzione (somma sulle sue carte: in Pick Two la coppia). Le carte che il
    modello non conosce prendono il punteggio piu' basso della busta."""
    names = sorted({n for k in keys for n in k})
    sc = model.score_names(names, pool or [], progress)
    lo = min(sc.values()) if sc else 0.0
    return np.array([sum(sc.get(n, lo) for n in k) for k in keys])


def explain(model: AffinityModel, card: str, pool: list[str], progress: float, top: int = 2) -> dict | None:
    """Scomposizione del punteggio di una carta: preferenza propria, fase del draft, affinita' con il pool e le
    carte del pool che la alzano o la abbassano di piu'."""
    ix = model.index
    if card not in ix:
        return None
    c = ix[card]
    cnt: dict[str, int] = {}
    for n in pool:
        if n in ix:
            cnt[n] = cnt.get(n, 0) + 1
    n = max(sum(cnt.values()), 1)
    contrib = {q: k * float(model.U[c] @ model.V[ix[q]]) / n for q, k in cnt.items()}
    pos = sorted(((v, q) for q, v in contrib.items() if v > 0.02), reverse=True)[:top]
    neg = sorted((v, q) for q, v in contrib.items() if v < -0.02)[:top]
    return {"own": float(model.b[c]), "phase": float(model.g[c] * progress), "affinity": sum(contrib.values()),
            "up": [(q, v) for v, q in pos], "down": [(q, v) for v, q in neg]}


def live_options() -> dict:
    """Opzioni di stima del modello dei pick nel tool (revisione, M1): ``priors/affinity_options.yaml`` se c'e'
    (``sampling``: primi/caso/recenti; ``skip_days``: giorni iniziali del set esclusi), altrimenti quelle di
    sempre (``primi``, 0). Dal 2026-12-04 il file c'e', con ``sampling: recenti`` (decisione dell'utente dopo la
    verifica: ``docs/review_followup_verifica.md``)."""
    from ..config import ROOT
    out = {"sampling": "primi", "skip_days": 0}
    p = ROOT / "priors" / "affinity_options.yaml"
    if p.is_file():
        import yaml
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        out.update({k: raw[k] for k in out if k in raw})
    if out["sampling"] not in SAMPLINGS:
        raise ValueError(f"{p}: campionamento sconosciuto {out['sampling']}")
    out["skip_days"] = int(out["skip_days"])
    return out


def options_tag(sampling: str, skip_days: int) -> str:
    """Suffisso dei file per opzioni diverse da quelle di sempre ("" con ``primi`` e 0)."""
    return "" if sampling == "primi" and not skip_days else f"_{sampling}" + (f"_s{skip_days}" if skip_days else "")


def live_tag() -> str:
    """Suffisso del modello dal vivo: vuoto con le opzioni di sempre (il nome del file non cambia)."""
    o = live_options()
    return options_tag(o["sampling"], o["skip_days"])


def model_path(set_code: str, fmt: str, tag: str = "") -> Path:
    from ..paths import data_dir
    return data_dir() / "affinity" / f"{set_code}_{fmt}{tag}.npz"


def save(model: AffinityModel, path: Path, meta: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.npz")
    np.savez(tmp, cards=np.array(model.cards), b=model.b, g=model.g, U=model.U, V=model.V,
             meta=np.array(json.dumps(meta)))
    tmp.replace(path)
    return path


def load(path: Path) -> AffinityModel | None:
    if not path.is_file():
        return None
    z = np.load(path, allow_pickle=False)
    meta = json.loads(str(z["meta"])) if "meta" in z else {}
    return AffinityModel(list(z["cards"]), z["b"], z["g"], z["U"], z["V"],
                         notes=[f"{k}: {v}" for k, v in meta.items()])


def source_signature(set_code: str, fmt: str) -> str:
    """Firma dei draft data da cui si stima (dimensione e data del file): se cambia, il modello va ristimato."""
    p = draft_data_path(set_code, fmt)
    st = p.stat()
    return f"{p.name}:{st.st_size}:{int(st.st_mtime)}"


def is_current(set_code: str, fmt: str) -> bool:
    """True se non c'e' niente da stimare: modello gia' stimato su questi draft data, draft data assenti, oppure
    draft troppo pochi per questi stessi draft data (segnato nel file ``.pochi.json``)."""
    try:
        sig = source_signature(set_code, fmt)
    except FileNotFoundError:
        return True
    few = model_path(set_code, fmt, live_tag()).with_suffix(".pochi.json")
    if few.is_file() and json.loads(few.read_text(encoding="utf-8")).get("source") == sig:
        return True
    path = model_path(set_code, fmt, live_tag())
    if not path.is_file():
        return False
    try:
        z = np.load(path, allow_pickle=False)
        return json.loads(str(z["meta"])).get("source") == sig
    except (OSError, KeyError, ValueError):
        return False


def fit_for_set(set_code: str, fmt: str, *, until: str | None = None, exclude: set[str] | None = None,
                path: Path | None = None, max_drafts: int = MAX_DRAFTS, sampling: str | None = None,
                skip_days: int | None = None, log=print) -> AffinityModel | None:
    """Stima e salva il modello del set (tutti i giocatori, senza gli ultimi pick di ogni busta). Con meno di
    ``MIN_DRAFTS`` draft non si stima: lo strato di imitazione resta quello senza modello.

    ``sampling`` e ``skip_days`` (revisione, M1): se non dati, quelli del tool (``live_options``)."""
    opt = live_options()
    sampling = opt["sampling"] if sampling is None else sampling
    skip_days = opt["skip_days"] if skip_days is None else skip_days
    try:
        data = read_picks(set_code, fmt, until=until, exclude=exclude, skip_late=True, max_drafts=max_drafts,
                          seed=17, sampling=sampling, skip_days=skip_days, min_drafts=MIN_DRAFTS, log=log)
        n_drafts = int(len(np.unique(data.draft)))
    except ValueError:      # nessun pick utilizzabile
        data, n_drafts = None, 0
    if n_drafts < MIN_DRAFTS:
        log(f"{set_code} {fmt}: solo {n_drafts} draft (ne servono {MIN_DRAFTS}): modello dei pick non stimato")
        if path is None:   # nel tool: non ritentare finche' i draft data non cambiano
            few = model_path(set_code, fmt, live_tag()).with_suffix(".pochi.json")
            few.parent.mkdir(parents=True, exist_ok=True)
            few.write_text(json.dumps({"source": source_signature(set_code, fmt), "drafts": n_drafts}),
                           encoding="utf-8")
        return None
    t0 = time.time()
    m = fit(data, dim=DIM, log=lambda s: None)
    meta = {"set": set_code, "format": fmt, "drafts": n_drafts, "picks": int(len(data)),
            "last_day": str(max(data.day)), "until": until or "", "source": source_signature(set_code, fmt),
            "fitted": time.strftime("%Y-%m-%d %H:%M")}
    win = getattr(data, "window", {})
    if sampling != "primi" or skip_days:     # con i valori predefiniti i metadati restano quelli di prima
        meta |= {"sampling": sampling, "skip_days": skip_days, "skip_applied": bool(win.get("applied")),
                 "start_day": win.get("start_day") or "", "first_day": str(min(data.day))}
    if skip_days and not win.get("applied"):
        log(f"{set_code} {fmt}: pochi draft dopo i primi {skip_days} giorni del set: il modello dei pick usa anche "
            f"quelli")
    save(m, path or model_path(set_code, fmt, live_tag()), meta)
    log(f"{set_code} {fmt}: modello dei pick stimato su {n_drafts} draft ({time.time() - t0:.0f} s)")
    m.notes = [f"{k}: {v}" for k, v in meta.items()]
    return m
