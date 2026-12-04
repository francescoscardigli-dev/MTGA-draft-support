"""Verifica dello strato di imitazione su draft 17Lands, senza dati futuri.

Tutto e' stimato fino al giorno di taglio (qualita', modello del mazzo, archetipi, wheel, flusso dei
colori, coefficienti dello strato); la verifica e' sui draft successivi dei giocatori forti. Le variabili
di ogni pick si calcolano una volta e si salvano in data/, cosi' le varianti si confrontano in fretta.
"""

from __future__ import annotations

import pickle
from datetime import date, timedelta

import numpy as np

from ..config import format_for
from ..paths import data_dir
from .backtest import _cards, _phase, archetype_samples, final_colors, read_drafts
from .imitation import BASE_FEATURES, FEATURES, PickFeatures, agreement, fit, option_features, paired_ci
from .pick import recommend
from .projection import Projector, fit_lambda
from .signals import SignalBaseline, SignalModel, SignalState, fit_future_shift, future_shift
from .wheel import fit_logit_wheel, wheel_samples
from . import progress as _progress


def setup(con, set_code: str, fmt: str, cutoff: str, prior_sets: list[str], n_fit: int = 600, log=print,
          quality_skip_days: int = 0):
    """Motore come in uso (wheel e flusso dei colori attivi), con tutto stimato fino al taglio.
    ``quality_skip_days``: giorni iniziali del set esclusi dalla qualita' delle carte (revisione, punto 7)."""
    from ..stats.prior import fit as fit_prior, load_prior, tables_for
    from .book import load_book
    from .deckmodel import fit_deck_model
    from .phase7check import popularity

    fmt_cfg = format_for(fmt, set_code)
    saved = load_prior(fmt)
    prior = fit_prior(tables_for(con, prior_sets, fmt), fmt)
    prior.half_life = saved.half_life if saved else None
    book = load_book(con, set_code, fmt, prior=prior, as_of=cutoff, half_life=prior.half_life,
                     skip_days=quality_skip_days, log=log)
    try:
        model = fit_deck_model(con, {set_code: book}, fmt, as_of=cutoff)
    except FileNotFoundError:  # set senza game data (TRK): come nel tool, il modello del mazzo salvato
        from .deckmodel import load_deck_model
        model = load_deck_model(fmt)
        log(f"{set_code} {fmt}: niente game data, modello del mazzo salvato (stimato su altri set)")
    proj = Projector(book, model, fmt_cfg)
    fit_d = read_drafts(set_code, fmt, until=cutoff, max_drafts=n_fit, seed=1)
    colors = final_colors(set_code, fmt)
    proj.arch = fit_lambda(proj, archetype_samples(fit_d, colors, book))
    base = SignalBaseline.fit((p.pack_number, p.pick_number, _cards(book, p.pack)) for d in fit_d for p in d.picks)
    delta, _, _ = fit_future_shift(proj, fit_d, colors, base)
    flow = SignalModel(0.0, 0.0, 0.0, [], future_shift=max(delta, 0.0))
    pop = popularity(con, set_code, fmt, cutoff)
    wm = fit_logit_wheel(list(wheel_samples(fit_d, book, fmt_cfg)), fmt_cfg, pop)
    log(f"{set_code} {fmt}: motore stimato fino al {cutoff} ({len(fit_d)} draft), flusso delta {delta:+.3f}")
    return proj, base, flow, wm, pop


def arch_pop_for(con, set_code: str, as_of: str | None) -> dict[str, dict[str, float]]:
    """Fase 14: deviazione della frequenza di presa per coppia di colori (draft data fino ad ``as_of``)."""
    from ..synergy.draftfit import measure
    dm, _ = measure(con, set_code, as_of=as_of)
    out: dict[str, dict[str, float]] = {}
    if "pk" in dm:
        for (c, p), v in dm["pk"].items():
            if v:
                out.setdefault(c, {})[p] = float(v)
    return out


def collect(proj: Projector, drafts, base, flow, wm, pop, arch_pop=None) -> list[PickFeatures]:
    fmt = proj.fmt
    n_turn = fmt.picks_per_turn
    wheel_fn = lambda rem: wm.survival(rem, fmt, pop)
    out: list[PickFeatures] = []
    for di, d in enumerate(drafts):
        st = SignalState()
        for p in sorted(d.picks, key=lambda p: (p.pack_number, p.pick_number)):
            pack = _cards(proj.book, p.pack)
            st.observe(p.pack_number, p.pick_number, pack, fmt, base)
            sh = future_shift(st, fmt, p.pack_number, p.pick_number, flow.future_shift,
                              getattr(flow, "future_shift_pair", 0.0))
            if len(pack) < len(p.pack) or len(p.picked) != n_turn or len(pack) < n_turn:
                continue
            pool = _cards(proj.book, p.pool)
            opts, probs = recommend(proj, pool, pack, k=10_000, wheel=wheel_fn, shift=sh)
            keys = [tuple(sorted(o.names)) for o in opts]
            human = tuple(sorted(p.picked))
            if human not in keys:
                continue
            progress = _progress.of_pick(fmt, p.pack_number, p.pick_number)
            X = option_features(opts, probs, pop, progress, arch_pop)
            out.append(PickFeatures(X, keys.index(human), di, _phase(p.pick_number, fmt.picks_per_pack), keys,
                                    dict(probs), list(p.pool), progress))
    return out


def cached(name: str, make):
    path = data_dir() / "imitation" / f"{name}.pkl"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        return pickle.loads(path.read_bytes())
    obj = make()
    path.write_bytes(pickle.dumps(obj))
    return obj


def cache_tag(set_code: str, fmt: str, cutoff: str, prior_sets, n_train: int, n_test: int, version: str,
              **options) -> str:
    """Nome della cache delle variabili di una verifica (B3): set dei prior, numeri di draft, opzioni (solo quelle
    diverse da 0/predefinite) e versione del codice entrano nella firma."""
    from .cachekey import key
    extra = {k: v for k, v in options.items() if v}
    k = key(prior_sets=sorted(prior_sets), n_train=n_train, n_test=n_test, **extra)
    return f"{set_code}_{fmt}_{cutoff}_{version}_{k}"


def run(con, set_code: str, fmt: str, cutoff: str, prior_sets: list[str], n_train: int = 400,
        n_test: int = 300, log=print) -> dict:
    tag = cache_tag(set_code, fmt, cutoff, prior_sets, n_train, n_test, "v14")

    def make():
        proj, base, flow, wm, pop = setup(con, set_code, fmt, cutoff, prior_sets, log=log)
        ap = arch_pop_for(con, set_code, cutoff)
        since = (date.fromisoformat(cutoff) + timedelta(days=1)).isoformat()
        tr = read_drafts(set_code, fmt, until=cutoff, tiers=("high",), max_drafts=n_train, seed=5)
        te = read_drafts(set_code, fmt, since=since, tiers=("high",), max_drafts=n_test, seed=2)
        log(f"stima su {len(tr)} draft fino al {cutoff}, verifica su {len(te)} dal {since}")
        return collect(proj, tr, base, flow, wm, pop, ap), collect(proj, te, base, flow, wm, pop, ap)

    train, test = cached(tag, make)
    return evaluate(train, test, log=log) | {"set": set_code, "format": fmt, "cutoff": cutoff,
                                             "n_train": len(train), "n_test": len(test)}


def evaluate(train, test, log=print) -> dict:
    vi = FEATURES.index("value")
    eng1, eng3, eng_pd = agreement(test, lambda p: p.X[:, vi])
    res = {"engine": (eng1, eng3)}
    log(f"motore: top-1 {eng1:.1%}, top-3 {eng3:.1%} ({len(test)} pick)")
    old = [i for i, f in enumerate(BASE_FEATURES) if f != "pop_arch"]
    variants = {
        "valore + qualita' + popolarita'": [FEATURES.index(f) for f in ("value", "q", "pop")],
        "+ fit e carte": [FEATURES.index(f) for f in ("value", "q", "pop", "fit", "rare", "gold", "land")],
        "completo senza archetipo (Fase 10)": old,
        "completo (con popolarita' per archetipo)": list(range(len(BASE_FEATURES))),
    }
    models = {}
    for name, cols in variants.items():
        m = fit(train, cols=cols)
        t1, t3, pd_ = agreement(test, lambda p: m.scores(p.X))
        d, lo, hi = paired_ci(pd_, eng_pd)
        ll = float(np.mean([np.log(m.probs(p.X)[p.chosen]) for p in test]))
        res[name] = (t1, t3, d, lo, hi, ll)
        models[name] = m
        log(f"{name}: top-1 {t1:.1%} ({d * 100:+.1f} [{lo * 100:+.1f}, {hi * 100:+.1f}]), top-3 {t3:.1%}, "
            f"log-verosimiglianza media {ll:.3f}")
    full = models["completo (con popolarita' per archetipo)"]
    o = models["completo senza archetipo (Fase 10)"]
    d, lo, hi = paired_ci(agreement(test, lambda p: full.scores(p.X))[2], agreement(test, lambda p: o.scores(p.X))[2])
    log(f"popolarita' per archetipo: top-1 {d * 100:+.1f} punti [{lo * 100:+.1f}, {hi * 100:+.1f}] rispetto alla Fase 10")
    res["arch_vs_old"] = (d, lo, hi)
    log("coefficienti (completo): " + ", ".join(f"{f} {c:+.3f}" for f, c in zip(FEATURES, full.coef)))
    by = {}
    for ph in sorted({p.phase for p in test}):
        sub = [p for p in test if p.phase == ph]
        by[ph] = (agreement(sub, lambda p: p.X[:, vi])[0], agreement(sub, lambda p: full.scores(p.X))[0], len(sub))
    log("per fase (motore -> strato): " + "; ".join(f"{k} {a:.1%} -> {b:.1%}" for k, (a, b, _) in by.items()))
    res["by_phase"] = by
    res["models"] = models
    return res
