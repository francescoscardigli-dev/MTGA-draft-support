"""Fase 22c: stima dello strato di imitazione con il modello dei pick del set come variabile in piu'.

Per ogni set di stima (``SET:TAGLIO``), come in ``affinitycheck``:

- variabili dello strato sui 400 draft di stima (fino al taglio) e sui 300 di verifica (dopo), giocatori forti;
- modello dei pick stimato come nel tool (tutti i giocatori, al massimo ``MAX_DRAFTS`` draft, senza gli ultimi
  pick di ogni busta) sui draft data fino al taglio, **senza** i 400 draft di stima dello strato.

Poi:

1. coefficienti sui soli pick di stima (senza gli ultimi pick di ogni busta) -> accordo sui pick di verifica,
   fuori campione: e' la verifica della regola;
2. temperatura: il numero per cui dividere i punteggi che rende massima la verosimiglianza dei pick di verifica
   (le probabilita' fuori campione erano troppo sicure in Pick Two); non cambia l'ordine delle scelte;
3. coefficienti finali su stima + verifica (come lo strato in uso), con quella temperatura.
"""

from __future__ import annotations

import numpy as np

from . import affinity as aff
from .affinitycheck import option_affinity, picks_with_pool, with_column
from .imitation import FEATURES, ImitationModel, PickFeatures, agreement, fit, paired_ci
from ..config import format_for
from . import progress as _progress


def verify_tag(cutoff: str, excluded, sampling: str = "primi", skip_days: int = 0) -> str:
    """Suffisso del modello dei pick per le verifiche (B3): taglio, draft esclusi, opzioni di stima, codice."""
    from .cachekey import ids_hash, key
    k = key(excluded=ids_hash(excluded), max_drafts=aff.MAX_DRAFTS, sampling=sampling, skip_days=skip_days)
    return f"_verifica_{cutoff}_{k}"


def model_for_check(set_code: str, fmt: str, cutoff: str, tr_ids: list[str], sampling: str = "primi",
                    skip_days: int = 0, log=print) -> aff.AffinityModel:
    path = aff.model_path(set_code, fmt, verify_tag(cutoff, tr_ids, sampling, skip_days))
    m = aff.load(path)
    if m is None:
        m = aff.fit_for_set(set_code, fmt, until=cutoff, exclude=set(tr_ids), path=path, sampling=sampling,
                            skip_days=skip_days, log=log)
    return m


def is_late(p: PickFeatures, fmt_cfg) -> bool:
    turn = _progress.turn_in_pack(fmt_cfg, p.progress)
    return turn >= fmt_cfg.picks_per_pack - aff.late_turns(fmt_cfg)


def fit_temperature(model: ImitationModel, picks: list[PickFeatures]) -> float:
    """Temperatura di massima verosimiglianza (griglia fine tra 0,5 e 3)."""
    S = [model.scores(p.X) for p in picks]
    best, best_ll = 1.0, -np.inf
    for t in np.arange(0.5, 3.0001, 0.02):
        ll = 0.0
        for s, p in zip(S, picks):
            z = s / t
            z = z - z.max()
            ll += z[p.chosen] - np.log(np.exp(z).sum())
        if ll > best_ll:
            best, best_ll = float(t), ll
    return best


def calibration(model: ImitationModel, picks: list[PickFeatures], bins=(0, .4, .6, .8, .9, 1.0001)) -> str:
    tops = []
    for p in picks:
        pr = model.probs(p.X)
        i = int(np.argmax(pr))
        tops.append((pr[i], i == p.chosen))
    t = np.array(tops, dtype=float)
    out = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (t[:, 0] >= lo) & (t[:, 0] < hi)
        if m.sum() >= 10:
            out.append(f"{lo:.0%}-{min(hi, 1):.0%}: detta {t[m, 0].mean():.0%}, reale {t[m, 1].mean():.0%} "
                       f"({int(m.sum())})")
    return "; ".join(out)


def run(con, specs: list[str], fmt: str, prior_sets: list[str], base: ImitationModel | None, log=print, *,
        aff_sampling: str = "primi", aff_skip_days: int = 0, quality_skip_days: int = 0, layer_skip_days: int = 0
        ) -> tuple[ImitationModel, list[str]]:
    """Revisione, punto 8: ``aff_sampling``/``aff_skip_days`` = campione del modello dei pick (punto 6);
    ``quality_skip_days`` = qualita' delle carte (punto 7); ``layer_skip_days`` = draft di stima dello strato."""
    from ..config import load_set
    lines: list[str] = []
    say = lambda m: (log(m), lines.append(m))
    sets = []
    for spec in specs:
        code, cutoff = spec.split(":")
        code = load_set(code).code
        fcfg = format_for(fmt, code)
        tr_ids, train, test = picks_with_pool(con, code, fmt, cutoff, [s for s in prior_sets if s != code], log=log,
                                              quality_skip_days=quality_skip_days, layer_skip_days=layer_skip_days)
        am = model_for_check(code, fmt, cutoff, tr_ids, aff_sampling, aff_skip_days, log=log)
        tr = with_column(train, [option_affinity(am, p) for p in train])
        te = with_column(test, [option_affinity(am, p) for p in test])
        sets.append((code, cutoff, fcfg, tr, te))
    tr_main = [p for _, _, f, tr, _ in sets for p in tr if not is_late(p, f)]
    m1 = fit(tr_main)
    te_main_all = [p for _, _, f, _, te in sets for p in te if not is_late(p, f)]
    m1.temperature = fit_temperature(m1, te_main_all)
    say(f"temperatura (verosimiglianza dei pick di verifica): {m1.temperature:.2f}")
    say("verifica fuori campione (coefficienti sui soli pick di stima): top-1 su tutti i pick / sui pick che "
        "contano, strato in uso -> strato con il modello")
    for code, cutoff, f, tr, te in sets:
        main = [p for p in te if not is_late(p, f)]
        nb = len(FEATURES) - 1
        base_score = (lambda p: base.scores(p.X[:, :nb])) if base is not None else (lambda p: p.X[:, 0])
        a_all, a_main = agreement(te, base_score), agreement(main, base_score)
        b_all, b_main = agreement(te, lambda p: m1.scores(p.X)), agreement(main, lambda p: m1.scores(p.X))
        d, lo, hi = paired_ci(b_main[2], a_main[2])
        say(f"  {code} {fmt} (taglio {cutoff}): {a_all[0]:.1%} / {a_main[0]:.1%} -> {b_all[0]:.1%} / {b_main[0]:.1%} "
            f"({d * 100:+.1f} [{lo * 100:+.1f}, {hi * 100:+.1f}] sui pick che contano)")
        say(f"    calibrazione con la temperatura: {calibration(m1, main)}")
    allp = tr_main + te_main_all
    m = fit(allp)
    m.temperature = m1.temperature
    m.notes = [f"Fase 22c: stimato su {len(allp)} pick di giocatori forti (senza gli ultimi pick di ogni busta): "
               f"{', '.join(specs)}; modello dei pick stimato fino al taglio senza i draft di stima",
               f"temperatura {m.temperature:.2f} dalla verosimiglianza dei pick di verifica"]
    say("coefficienti finali: " + ", ".join(f"{n} {c:+.3f}" for n, c in zip(m.features, m.coef)))
    return m, lines


def evaluate_layer(con, model: ImitationModel, set_code: str, fmt: str, cutoff: str, prior_sets: list[str], *,
                   aff_sampling: str = "primi", aff_skip_days: int = 0, quality_skip_days: int = 0, log=print
                   ) -> dict:
    """Revisione, punto 8: accordo top-1 di uno strato (coefficienti dati) sui pick di verifica di un set dopo il
    taglio (300 draft di forti), su tutti i pick e sui pick che contano; per draft, per i confronti appaiati. Per
    un set che i coefficienti non hanno mai visto (TRK) e' una verifica fuori campione."""
    tr_ids, _, test = picks_with_pool(con, set_code, fmt, cutoff, [s for s in prior_sets if s != set_code], log=log,
                                      quality_skip_days=quality_skip_days)
    fcfg = format_for(fmt, set_code)
    if getattr(model, "uses_affinity", False) or "affinity" in model.features:
        am = model_for_check(set_code, fmt, cutoff, tr_ids, aff_sampling, aff_skip_days, log=log)
        te = with_column(test, [option_affinity(am, p) for p in test])
    else:
        te = test
    main = [p for p in te if not is_late(p, fcfg)]
    a_all, a_main = agreement(te, lambda p: model.scores(p.X)), agreement(main, lambda p: model.scores(p.X))
    return {"all": a_all, "main": a_main, "n_picks": len(te), "n_main": len(main)}
