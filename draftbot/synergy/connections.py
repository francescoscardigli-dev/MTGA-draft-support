"""Database delle connessioni (Fase 11): per ogni carta, in quale coppia di colori rende di piu' e da quali
altre carte dipende.

Due misure, entrambe sui game data pubblici 17Lands (si usa il Premier dello stesso set anche per il Pick
Two: le connessioni tra carte non dipendono dal formato e il Premier ha 3-4 volte i dati):

1. **Qualita' per coppia di colori** (``pair_dev``): GIH WR della carta nei mazzi di una coppia meno
   quella attesa (GIH WR della carta + forza della coppia), con centratura a due vie. Il rumore di ogni
   cella e' binomiale; la varianza reale tau^2 si stima dalla covarianza delle deviazioni tra giorni pari e
   dispari (stessa carta, stessa coppia, dati indipendenti). Ogni deviazione si restringe verso 0 con il
   fattore tau^2 / (tau^2 + se^2). docs/synergy_report.md: correlazione tra meta' 0,4-0,5 in Premier.

2. **Payoff ed enabler** (``payoffs``): per ogni payoff di un tema (``sets/<SET>.tags.yaml``), di quanto
   cresce il suo IWD (win rate quando e' in mano meno quando e' nel mazzo ma non pescato) per ogni enabler
   in piu' nel mazzo, al netto della stessa misura sulle altre carte (anche le carte qualsiasi rendono un
   po' meno nei mazzi con molte carte di un tema). La pendenza si restringe verso la media del tipo di tema
   e si converte in punti di win rate del mazzo moltiplicando per la quota di partite con il payoff in
   mano. Le pendenze negative si azzerano (di solito sono tag sbagliati).

Per un set senza game data (TRK al 2026-11-28) i payoff prendono la pendenza media del loro tipo di tema
dai set con dati (``priors/connections_prior.yaml``) e non c'e' qualita' per coppia.

Nessun dato di set nel codice: i temi vengono dai file di tag, i numeri dai dati.
"""

from __future__ import annotations

import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from ..config import ROOT, load_format, load_set
from ..engine.book import PAIRS
from ..paths import raw_dir
from ..stats.prior import PRIORS_DIR
from .tags import load_tags

SOURCE_FORMAT = "premier"
MIN_GIH = 150            # partite con la carta in mano per una cella carta x coppia
MIN_DECK_GAMES = 3000    # partite con il payoff nel mazzo per stimarne la pendenza
MAX_ENABLER_GAP = 6.0
MAX_NOTE_ENABLERS = 60   # oltre, "fa girare X" non si mostra (quasi ogni carta del set e' un enabler)    # oltre questo scarto dagli enabler medi l'effetto non e' misurato: si tronca


def theme_kind(theme: str, d: dict | None = None) -> str:
    """Tipo di tema, per prendere in prestito le pendenze tra set: 'type' (tribali, Equipment...), 'kw'
    (keyword del set) o il nome del tema generico (lifegain, artifacts, ...). Il file dei tag puo'
    indicarlo con ``kind`` (es. un tema che conta i tipi di creatura e' di tipo 'type')."""
    if d and d.get("kind"):
        return d["kind"]
    if theme.startswith("type:"):
        return "type"
    if theme.startswith("kw:"):
        return "kw"
    return theme


@dataclass
class Payoff:
    theme: str
    enablers: list[str]
    slope: float          # punti di win rate del mazzo (frazione) per enabler in piu' rispetto a e0
    e0: float             # enabler medi (escluso il payoff) nei mazzi con il payoff
    measured: bool        # True: dai dati del set; False: media del tipo di tema da altri set
    raw_slope_iwd: float | None = None
    z: float | None = None


@dataclass
class Connections:
    set_code: str
    source_format: str | None
    as_of: str | None
    pair_dev: dict[str, dict[str, float]]          # carta -> coppia -> deviazione della qualita' (frazione)
    payoffs: dict[str, list[Payoff]]                # carta -> temi in cui e' payoff
    tau: float | None = None                        # deviazione reale tra coppie (frazione)
    notes: list[str] = field(default_factory=list)
    fitted_at: str = ""
    # Fase 14: carta -> coppia -> deviazione della frequenza di presa (draft data), per lo strato di imitazione
    pick_dev: dict[str, dict[str, float]] = field(default_factory=dict)

    # -- uso ---------------------------------------------------------------------------------
    def dev(self, card: str, pair: str) -> float:
        return self.pair_dev.get(card, {}).get(pair, 0.0)

    def payoffs_of(self, card: str) -> list[Payoff]:
        return self.payoffs.get(card, [])

    def enabler_of(self, card: str) -> list[tuple[str, Payoff]]:
        """Payoff (con il tema) che questa carta fa girare."""
        return [(p, x) for p, xs in self.payoffs.items() for x in xs if card in x.enablers and p != card]

    # -- file --------------------------------------------------------------------------------
    def save(self, path: Path | None = None) -> Path:
        path = path or connections_path(self.set_code)
        path.parent.mkdir(parents=True, exist_ok=True)
        d = asdict(self)
        d["pair_dev"] = {c: {p: round(v, 5) for p, v in sorted(x.items())} for c, x in sorted(self.pair_dev.items())}
        d["pick_dev"] = {c: {p: round(v, 4) for p, v in sorted(x.items()) if abs(v) >= 5e-4}
                         for c, x in sorted(self.pick_dev.items())}
        head = ("# Connessioni tra carte generate da 'python -m draftbot connections'. Non modificare a mano:\n"
                "# i temi si correggono in sets/<SET>.tags.yaml e poi si rigenera questo file.\n")
        path.write_text(head + yaml.safe_dump(_plain(d), sort_keys=False, allow_unicode=True), encoding="utf-8")
        return path


def _plain(x):
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    if isinstance(x, np.generic):
        return x.item()
    return x


def connections_path(set_code: str) -> Path:
    return PRIORS_DIR / f"{set_code}_connections.yaml"


def load_connections(set_code: str, path: Path | None = None) -> Connections | None:
    path = path or connections_path(set_code)
    if not path.is_file():
        return None
    d = yaml.safe_load(path.read_text(encoding="utf-8"))
    d["payoffs"] = {c: [Payoff(**x) for x in xs] for c, xs in (d.get("payoffs") or {}).items()}
    d["pair_dev"] = d.get("pair_dev") or {}
    d["pick_dev"] = d.get("pick_dev") or {}
    return Connections(**d)


# --------------------------------------------------------------------------- 1. qualita' per coppia

def _pair_table(con: sqlite3.Connection, set_code: str, fmt: str, as_of: str | None) -> pd.DataFrame:
    sql = ("SELECT card, colors, day, SUM(n_gih) AS n, SUM(w_gih) AS w FROM stat_games WHERE set_code=? AND "
           "format=? AND snapshot_id=(SELECT MAX(snapshot_id) FROM stat_games WHERE set_code=? AND format=?)")
    args: list[object] = [set_code, fmt, set_code, fmt]
    if as_of:
        sql += " AND day <= ?"
        args.append(as_of)
    df = pd.read_sql_query(sql + " GROUP BY card, colors, day", con, params=args)
    df["colors"] = df["colors"].fillna("").map(lambda s: "".join(c for c in "WUBRG" if c in s))
    basics = {r[0] for r in con.execute("SELECT name FROM cards WHERE set_code=? AND type_line LIKE '%Basic Land%'",
                                        (set_code,))}
    return df[df["colors"].isin(PAIRS) & ~df["card"].isin(basics)]


def _centered(df: pd.DataFrame) -> pd.DataFrame:
    """Deviazione per cella (carta, coppia) dopo la centratura a due vie pesata, con l'errore standard."""
    g = df.groupby(["card", "colors"])[["n", "w"]].sum()
    g = g[g["n"] >= MIN_GIH].copy()
    g["r"] = g["w"] / g["n"]
    p0 = g["w"].sum() / g["n"].sum()
    g["se"] = np.sqrt(p0 * (1 - p0) / g["n"])
    dev = g["r"] - p0
    for _ in range(10):
        a = (dev * g["n"]).groupby(level=0).sum() / g["n"].groupby(level=0).sum()
        dev = dev - a.reindex(g.index.get_level_values(0)).to_numpy()
        b = (dev * g["n"]).groupby(level=1).sum() / g["n"].groupby(level=1).sum()
        dev = dev - b.reindex(g.index.get_level_values(1)).to_numpy()
    g["dev"] = dev
    return g


def estimate_pair_dev(con: sqlite3.Connection, set_code: str, fmt: str = SOURCE_FORMAT,
                      as_of: str | None = None) -> tuple[dict[str, dict[str, float]], float, list[str]]:
    df = _pair_table(con, set_code, fmt, as_of)
    if df.empty:
        return {}, 0.0, [f"nessun dato per coppia in {set_code} {fmt}"]
    even = pd.to_datetime(df["day"]).dt.dayofyear % 2 == 0
    h0, h1 = _centered(df[even]), _centered(df[~even])
    j = h0[["dev"]].join(h1[["dev"]], lsuffix="0", rsuffix="1", how="inner")
    w = np.ones(len(j))
    tau2 = float(np.average((j["dev0"] - j["dev0"].mean()) * (j["dev1"] - j["dev1"].mean()), weights=w))
    corr = float(np.corrcoef(j["dev0"], j["dev1"])[0, 1]) if len(j) > 2 else 0.0
    tau2 = max(tau2, 0.0)
    full = _centered(df)
    shrink = tau2 / (tau2 + full["se"] ** 2)
    full["post"] = full["dev"] * shrink
    out: dict[str, dict[str, float]] = {}
    for (card, pair), v in full["post"].items():
        if abs(v) >= 0.001:
            out.setdefault(card, {})[pair] = float(v)
    notes = [f"qualita' per coppia da {set_code} {fmt}: {len(full)} celle carta x coppia (>= {MIN_GIH} partite "
             f"in mano); correlazione giorni pari/dispari {corr:+.2f}; tau {np.sqrt(tau2) * 100:.2f} punti; "
             f"restringimento medio {shrink.mean():.2f}"]
    return out, float(np.sqrt(tau2)), notes


# --------------------------------------------------------------------------- 2. payoff ed enabler

def _game_matrix(set_code: str, fmt: str, as_of: str | None):
    from ..engine.deckmodel import canonical_names
    cfg, f = load_set(set_code), load_format(fmt)
    path = raw_dir("17lands") / f"game_data_public.{cfg.seventeenlands_expansion}.{f.seventeenlands_event_type}.csv.gz"
    if not path.is_file():
        return None
    h = pd.read_csv(path, nrows=0).columns
    cards = [c[5:] for c in h if c.startswith("deck_")]
    meta = ["won", "game_time"]
    use = meta + [p + c for c in cards for p in ("deck_", "drawn_", "opening_hand_")]
    df = pd.read_csv(path, usecols=use, dtype={c: np.int8 for c in use if c not in meta} | {m: str for m in meta})
    if as_of:
        df = df[df["game_time"].str[:10] <= as_of]
    names = canonical_names(set_code, cards)
    uniq = sorted(set(names))
    idx = {n: [i for i, m in enumerate(names) if m == n] for n in uniq}
    deck = df[[f"deck_{c}" for c in cards]].to_numpy()
    hand = (df[[f"drawn_{c}" for c in cards]].to_numpy() + df[[f"opening_hand_{c}" for c in cards]].to_numpy()) > 0
    deck = np.column_stack([deck[:, idx[n]].sum(1) for n in uniq])
    hand = np.column_stack([hand[:, idx[n]].any(1) for n in uniq])
    won = df["won"].str.lower().eq("true").to_numpy(float)
    return uniq, deck, hand, won


def _interaction(y: np.ndarray, inhand: np.ndarray, E: np.ndarray) -> tuple[float, float, float]:
    """IWD, sua variazione per enabler (interazione) ed errore standard dell'interazione."""
    Ec = E - E.mean()
    X = np.column_stack([np.ones(len(y)), inhand, Ec, inhand * Ec])
    XtX = X.T @ X
    beta = np.linalg.solve(XtX, X.T @ y)
    r = y - X @ beta
    cov = np.linalg.inv(XtX) * (r @ r) / max(len(y) - 4, 1)
    return float(beta[1]), float(beta[3]), float(np.sqrt(cov[3, 3]))


def measure_payoffs(set_code: str, fmt: str = SOURCE_FORMAT, as_of: str | None = None,
                    sample_others: int = 60, seed: int = 0) -> tuple[pd.DataFrame, list[str]]:
    """Una riga per (tema, payoff) con pendenza relativa (IWD per enabler, al netto delle altre carte)."""
    tags = load_tags(set_code)
    gm = _game_matrix(set_code, fmt, as_of)
    if tags is None or gm is None:
        return pd.DataFrame(), [f"nessun game data o tag per {set_code} {fmt}"]
    names, deck, hand, won = gm
    col = {n: j for j, n in enumerate(names)}
    rng = np.random.default_rng(seed)
    rows = []
    for theme, d in tags.themes.items():
        e_idx = [col[n] for n in d.get("enablers", []) if n in col]
        p_idx = [col[n] for n in d.get("payoffs", []) if n in col]
        if not e_idx or not p_idx:
            continue
        E_all = deck[:, e_idx].sum(1)
        others = [j for j in range(len(names)) if j not in e_idx and j not in p_idx]
        others = list(rng.choice(others, size=min(sample_others, len(others)), replace=False))
        base, base_w = [], []
        for j in others:
            m = deck[:, j] > 0
            if m.sum() < MIN_DECK_GAMES:
                continue
            _, b, s = _interaction(won[m], hand[m, j].astype(float), E_all[m].astype(float))
            base.append(b)
            base_w.append(1 / s ** 2)
        if not base:
            continue
        b0 = float(np.average(base, weights=base_w))
        b0_se = float(1 / np.sqrt(np.sum(base_w)))
        for j in p_idx:
            m = deck[:, j] > 0
            if m.sum() < MIN_DECK_GAMES:
                continue
            E = E_all[m] - (deck[m, j] if j in e_idx else 0)
            iwd, b, s = _interaction(won[m], hand[m, j].astype(float), E.astype(float))
            rows.append(dict(theme=theme, kind=theme_kind(theme, d), card=names[j], games=int(m.sum()),
                             iwd=iwd, rel=b - b0, se=float(np.hypot(s, b0_se)), e0=float(E.mean()),
                             in_hand=float(hand[m, j].mean())))
    df = pd.DataFrame(rows)
    return df, [f"payoff misurati in {set_code} {fmt}: {len(df)} (tema, payoff) con >= {MIN_DECK_GAMES} partite"]


def shrink_payoffs(df: pd.DataFrame, kind_prior: dict[str, float] | None = None) -> pd.DataFrame:
    """Restringe le pendenze verso la media del tipo di tema (empirical Bayes)."""
    if df.empty:
        return df
    df = df.copy()
    w = 1 / df["se"] ** 2
    m_all = float(np.average(df["rel"], weights=w))
    v = max(float(np.average((df["rel"] - m_all) ** 2, weights=w) - np.average(df["se"] ** 2, weights=w)), 1e-8)
    means = {}
    for k, g in df.groupby("kind"):
        gw = 1 / g["se"] ** 2
        # media del tipo ristretta verso la media generale
        n_eff = gw.sum() * v
        means[k] = (np.average(g["rel"], weights=gw) * n_eff + m_all) / (n_eff + 1)
    if kind_prior:
        means = {k: kind_prior.get(k, m) if k not in means else m for k, m in means.items()}
    mu = df["kind"].map(means)
    f = v / (v + df["se"] ** 2)
    df["post"] = mu + f * (df["rel"] - mu)
    df["z"] = df["rel"] / df["se"]
    return df


def kind_means(frames: list[pd.DataFrame]) -> dict[str, float]:
    """Pendenza media (IWD per enabler, ristretta) per tipo di tema su piu' set: prior per i set senza dati."""
    df = pd.concat([f for f in frames if not f.empty], ignore_index=True)
    # le keyword del set con un payoff sono rare (1-2 casi): si stimano insieme ai temi di tipo, che sono
    # anch'essi meccaniche del set con molti payoff misurati
    df["kind"] = df["kind"].replace({"kw": "type"})
    out = {}
    for k, g in df.groupby("kind"):
        out[k] = float(max(np.average(g["post"], weights=1 / g["se"] ** 2), 0.0))
    out["kw"] = out.get("type", 0.0)
    return out


def prior_path() -> Path:
    return PRIORS_DIR / "connections_prior.yaml"


def load_kind_prior() -> dict:
    p = prior_path()
    return yaml.safe_load(p.read_text(encoding="utf-8")) if p.is_file() else {}


# --------------------------------------------------------------------------- costruzione

def build_connections(con: sqlite3.Connection, set_code: str, *, as_of: str | None = None,
                      fmt: str = SOURCE_FORMAT, measured: pd.DataFrame | None = None) -> Connections:
    set_code = load_set(set_code).code
    notes: list[str] = []
    pair_dev, tau, n1 = estimate_pair_dev(con, set_code, fmt, as_of)
    notes += n1
    if not pair_dev:
        # Fase 14: senza game data la qualita' per coppia viene dai draft data (carte messe in mazzo e prese per
        # coppia di colori), con il database scritto a mano (sets/<SET>.archetypes.yaml) per le carte con pochi dati
        from .draftfit import draft_pair_dev, load_archetypes, with_hand_fallback
        pair_dev, n3 = draft_pair_dev(con, set_code, as_of=as_of)
        notes += n3
        if pair_dev:
            castable = _castable_pairs(con, set_code)
            pair_dev, n4 = with_hand_fallback(pair_dev, load_archetypes(set_code), castable)
            notes += n4
    tags = load_tags(set_code)
    prior = load_kind_prior()
    kp = prior.get("kind_slope_iwd", {})
    in_hand = prior.get("in_hand", 0.45)
    if measured is None:
        measured, n2 = measure_payoffs(set_code, fmt, as_of)
        notes += n2
    payoffs: dict[str, list[Payoff]] = {}
    if not measured.empty:
        sh = shrink_payoffs(measured, kp)
        for _, r in sh.iterrows():
            slope = max(float(r["post"]), 0.0) * float(r["in_hand"])
            if slope <= 0:
                continue
            ens = [n for n in tags.themes[r["theme"]].get("enablers", []) if n != r["card"]]
            payoffs.setdefault(r["card"], []).append(Payoff(r["theme"], ens, slope, float(r["e0"]), True,
                                                            float(r["rel"]), float(r["z"])))
    elif tags is not None and kp:
        # nessun game data: pendenza del tipo di tema, enabler medi dalla frequenza nel set
        notes.append("payoff senza game data: pendenza media del tipo di tema (priors/connections_prior.yaml)")
        e0_by = prior.get("kind_e0_share", {})
        for theme, d in tags.themes.items():
            k = theme_kind(theme, d)
            s = kp.get(k, 0.0)
            if s <= 0:
                continue
            ens = list(d.get("enablers", []))
            share = len(ens) / max(len(_set_cards(con, set_code)), 1)
            e0 = float(e0_by.get(k, 23 * share))
            for p in d.get("payoffs", []):
                payoffs.setdefault(p, []).append(Payoff(theme, [n for n in ens if n != p], s * in_hand, e0, False))
    pick_dev: dict[str, dict[str, float]] = {}
    try:
        from .draftfit import measure as draft_measure
        dm, _info = draft_measure(con, set_code, as_of=as_of)
        if "pk" in dm:
            for (c, p), v in dm["pk"].items():
                if v:
                    pick_dev.setdefault(c, {})[p] = float(v)
    except FileNotFoundError:
        pass
    return Connections(set_code, fmt, as_of, pair_dev, payoffs, tau, notes, date.today().isoformat(), pick_dev)


def _castable_pairs(con: sqlite3.Connection, set_code: str) -> dict[str, list[str]]:
    out = {}
    for n, c in con.execute("SELECT name, cost_colors FROM cards WHERE set_code=? AND is_land=0", (set_code,)):
        cols = set(x for x in "WUBRG" if x in (c or ""))
        out[n] = [p for p in PAIRS if cols <= set(p)]
    return out


def _set_cards(con: sqlite3.Connection, set_code: str) -> list[str]:
    return [r[0] for r in con.execute("SELECT name FROM cards WHERE set_code=? AND is_land=0", (set_code,))]


def fit_prior(frames: list[pd.DataFrame], sets: list[str]) -> Path:
    shr = [shrink_payoffs(f) for f in frames]
    df = pd.concat([f for f in shr if not f.empty], ignore_index=True)
    d = {"sets": sets, "format": SOURCE_FORMAT,
         "kind_slope_iwd": kind_means(shr),
         "in_hand": float(np.average(df["in_hand"], weights=df["games"])),
         "notes": ["pendenza ristretta (IWD per enabler, al netto delle altre carte) media per tipo di tema; "
                   "negativa -> 0", "in_hand: quota di partite con il payoff in mano"],
         "fitted_at": date.today().isoformat()}
    p = prior_path()
    p.write_text("# Prior delle connessioni per i set senza game data. Generato da 'connections --fit-prior'.\n"
                 + yaml.safe_dump(_plain(d), sort_keys=False, allow_unicode=True), encoding="utf-8")
    return p


# --------------------------------------------------------------------------- uso nel motore

RARITY_WEIGHT = {"common": 10.0, "uncommon": 3.0, "rare": 1.0, "mythic": 0.5}   # frequenza relativa nelle buste


class ConnectionsRuntime:
    """Le connessioni nel valore del mazzo (proiettato a meta' draft o finale).

    - ``pair``: la qualita' di una carta nell'archetipo a e' q + deviazione(a);
    - ``payoffs``: per ogni payoff presente tra le carte (pool, opzione o mazzo) e giocabile in a, si aggiunge
      pendenza x (enabler - enabler medi). Gli enabler sono quelli tra le carte, giocabili in a, piu' quelli
      attesi dai pick futuri (carte future x quota degli enabler tra le carte del set giocabili in a, pesata per
      rarita'). Lo scarto e' troncato tra -e0 e +MAX_ENABLER_GAP. A differenza della Fase 5 conta solo per i
      payoff che ci sono davvero: un tema senza payoff non sposta il valore di nessuna carta.
    """

    def __init__(self, conn: Connections, book, use_pair: bool = True, use_payoffs: bool = True,
                 weight: float = 1.0):
        self.conn, self.book = conn, book
        self.use_pair, self.use_payoffs, self.weight = use_pair, use_payoffs, weight
        cards = [c for c in book.cards.values() if not c.is_land]
        self._rate: dict[tuple[str, str, str], float] = {}
        enab_sets = {(p, x.theme): set(x.enablers) for p, xs in conn.payoffs.items() for x in xs}
        for pair in PAIRS:
            ok = [c for c in cards if c.castable_in(pair)]
            tot = sum(RARITY_WEIGHT.get(c.rarity, 3.0) for c in ok) or 1.0
            for (p, t), es in enab_sets.items():
                self._rate[(p, t, pair)] = sum(RARITY_WEIGHT.get(c.rarity, 3.0) for c in ok if c.name in es) / tot

    def dev(self, name: str, pair: str) -> float:
        return self.conn.dev(name, pair) if self.use_pair else 0.0

    def payoff_value(self, cards, pair: str, n_future: float = 0.0, scale: float = 1.0,
                     detail: bool = False, castable_only: bool = True, force: bool = False):
        """Valore (frazione di win rate) dei payoff tra ``cards`` giocabili in ``pair`` (tutte le carte con
        ``castable_only=False``: mazzo finale gia' scelto, anche a 3 colori). ``force``: calcola anche se i
        payoff sono fuori dal punteggio (spiegazioni)."""
        if not self.use_payoffs and not force:
            return (0.0, []) if detail else 0.0
        names = [c.name for c in cards if not c.is_basic and (not castable_only or c.castable_in(pair))]
        present = set(names)
        tot, rows = 0.0, []
        for p in present:
            for x in self.conn.payoffs_of(p):
                es = set(x.enablers)
                e = (sum(n in es for n in names if n != p) * scale
                     + n_future * self._rate.get((p, x.theme, pair), 0.0))
                gap = float(np.clip(e - x.e0, -x.e0, MAX_ENABLER_GAP))
                v = self.weight * x.slope * gap
                tot += v
                if detail:
                    rows.append((p, x.theme, e, x.e0, v))
        return (tot, rows) if detail else tot


def runtime_for(con: sqlite3.Connection, book, set_code: str, *, as_of: str | None = None,
                use_pair: bool = True, use_payoffs: bool = True, weight: float = 1.0) -> ConnectionsRuntime | None:
    """Connessioni del set: dal file in priors/ oppure, con ``as_of`` (verifiche), stimate al volo."""
    code = load_set(set_code).code
    conn = build_connections(con, code, as_of=as_of) if as_of else load_connections(code)
    if conn is None:
        return None
    return ConnectionsRuntime(conn, book, use_pair, use_payoffs, weight)


def card_notes(conn: Connections, name: str, pool_names: list[str], probs: dict[str, float] | None = None,
               hand: dict | None = None) -> list[str]:
    """Spiegazione breve per la UI: payoff con quanti enabler nel pool, o quali payoff del pool fa girare."""
    out = []
    pool = list(pool_names)
    for x in conn.payoffs_of(name):
        have = sum(n in set(x.enablers) for n in pool if n != name)
        out.append(f"payoff {_theme_label(x.theme)}: {have} enabler nel pool (in media {x.e0:.0f} nel mazzo)")
    # temi con moltissimi enabler (es. Federation: tutte le creature) non dicono nulla della singola carta
    helped = sorted({p for p, x in conn.enabler_of(name) if p in pool and len(x.enablers) <= MAX_NOTE_ENABLERS})
    if helped:
        out.append("fa girare " + ", ".join(helped))
    d = conn.pair_dev.get(name, {})
    if d:
        hi, lo = max(d, key=d.get), min(d, key=d.get)
        arch = (hand or {}).get("archetypes", {})
        why = (hand or {}).get("cards", {}).get(name, {}).get("note") or arch.get(hi, "")
        if d[hi] >= 0.005:
            out.append(f"rende di piu' in {hi} ({d[hi] * 100:+.1f})" + (f": {why}" if why else ""))
        top = max(probs, key=probs.get) if probs else None
        # Fase 14: nell'archetipo verso cui si sta andando la carta rende meno della sua media
        if top and probs[top] >= 0.4 and d.get(top, 0.0) <= -0.004:
            out.append(f"in {top} (archetipo probabile, {probs[top]:.0%}) rende meno ({d[top] * 100:+.1f})")
        elif d[lo] <= -0.008 and lo != top:
            out.append(f"rende meno in {lo} ({d[lo] * 100:+.1f})")
    return out


def _theme_label(theme: str) -> str:
    return theme.split(":", 1)[1] if ":" in theme else theme
