"""Time to event with several predictors: the Cox model of PROC PHREG."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import numpy as np
from numpy.typing import ArrayLike
from scipy import stats

from .._errors import InputError, nearest, one_of
from ._catalogue import Entry
from ._cox import TIES, fit_cox, named_ties, sandwich
from ._design import Design, Floats, Ints, as_list, by_column, is_missing, make_design
from ._fit import (
    NAN,
    TESTS,
    Fit,
    FitRow,
    Likelihood,
    Scale,
    TestRow,
    coefficient_rows,
    level_rows,
    limits_name,
    newton,
    no_reference,
    not_estimable,
    outcome,
    subject_count,
    subjects,
    term_tests,
    wald,
    wald_tests_on_part,
    with_means,
)
from ._input import confidence_level

__all__ = ["cox"]

INTERVALS = ("wald", "profile")
_HAZARD = Scale("log hazard ratio", "log hazard ratio", "", "hazard ratio")


def cox(
    time: ArrayLike,
    event: ArrayLike,
    data: Mapping[str, Any],
    predictors: Iterable[str] | None = None,
    *,
    start: ArrayLike | None = None,
    strata: ArrayLike | None = None,
    ties: str = "efron",
    reference: Mapping[str, Any] | None = None,
    levels: Mapping[str, Sequence[Any]] | None = None,
    per: Mapping[str, float] | None = None,
    ci: str = "wald",
    test: str = "wald",
    robust: bool = False,
    means: str | None = None,
    id: ArrayLike | None = None,
    confidence: float = 0.95,
) -> Fit:
    """Fit a Cox model and estimate hazard ratios.

    What makes the event come earlier?

    ``cox(days, event, {"TRT01A": arm, "AGE": age}, reference={"TRT01A": "Placebo"})``.

    As PROC PHREG: ``class trt01a; model days*cens(1) = trt01a age / ties=efron rl;``.
    PHREG itself takes ``ties=breslow`` if you say nothing.

    Parameters
    ----------
    time
        The time to the event, or to the end of the observation.
    event
        1 or ``True`` if the event occurred at ``time``, 0 or ``False`` if the subject
        was censored.
    start
        For data in intervals: a row counts after ``start`` up to ``time``.
    strata
        Each stratum has a hazard of its own (``STRATA``). A variable, the name of a
        variable of ``data``, or a list of names.
    ties
        How events at the same time count: ``"efron"``, ``"breslow"``, ``"exact"`` or
        ``"discrete"``, as in ``hazard_ratio`` and PHREG.
    ci
        The limits of the ratios: ``"wald"``, the estimate plus and minus 1.96 standard
        errors on the log scale, or ``"profile"``, from the likelihood (``rl=pl``).
    test
        The test of each predictor in ``.tests``: ``"wald"`` or ``"likelihood ratio"``.
        The p-value of each ratio stays the Wald one.
    robust
        ``True`` gives standard errors that allow for several rows of one subject
        (``covs(aggregate)``). Needs ``id=``, and does not go with ``ci="profile"`` or
        ``test="likelihood ratio"``.
    means
        The category that gets hazard ratios for each pair of its levels.
    id
        The subject of each row, or the name of its variable. Needed for
        ``robust=True``, else only to count the subjects.

    The other words are those of ``linear``.
    """
    confidence = confidence_level(confidence)
    data = by_column(data)
    one_of(ties, TIES, "ties")
    one_of(ci, INTERVALS, "ci")
    one_of(test, TESTS, "test")
    if robust and id is None:
        raise InputError("robust=True needs id=, the subject of each row.")
    if robust and (ci == "profile" or test == "likelihood ratio"):
        raise InputError(
            "Robust errors have no likelihood. Leave out ci='profile' and "
            "test='likelihood ratio', or robust=True."
        )
    t, d = outcome(time, "time"), outcome(event, "event")
    seen = d[~np.isnan(d)]
    if not np.isin(seen, (0, 1)).all():
        raise InputError(
            "event must be 1 for the event and 0 for censored. Write a comparison: "
            "[c == 0 for c in censored]."
        )
    if len(t) != len(d):
        raise InputError(f"time has {len(t)} values and event has {len(d)}.")
    complete = ~np.isnan(t) & ~np.isnan(d)
    begin = None if start is None else outcome(start, "start")
    if begin is not None:
        if len(begin) != len(t):
            raise InputError(f"start has {len(begin)} values, not {len(t)}.")
        complete &= ~np.isnan(begin)
    blocks = _strata(strata, data, len(t))
    if blocks is not None:
        complete &= blocks >= 0
    design = make_design(
        data,
        predictors,
        reference=reference,
        levels=levels,
        per=per,
        complete=complete,
    )
    use, n = design.used, design.n
    t, d = t[use], d[use]
    begin = None if begin is None else begin[use]
    blocks = None if blocks is None else blocks[use]
    design = design.with_(
        groups=np.zeros(n, dtype=np.intp) if blocks is None else blocks
    )
    kept, _ = design.independent()
    design = design.with_(columns=tuple(kept))
    x = design.full[:, kept]
    cluster = None
    if robust:
        names: dict[Any, int] = {}
        who = subjects(id, design, data)
        cluster = np.array([names.setdefault(w, len(names)) for w in who])

    model = fit_cox(t, d, x, start=begin, strata=blocks, ties=ties, cluster=cluster)
    evaluate = model.problem.evaluate
    finite = np.isfinite(model.coef)
    shown = design
    notes = [*design.notes, *design.overlap_notes()]
    beta, loglik = np.where(finite, model.coef, 0.0), model.loglik
    cov = model.cov if model.robust_cov is None else model.robust_cov
    inner = x - _means(x, blocks)

    def maximise(start: Floats, free: Floats) -> tuple[Floats, float]:
        ways = _ways(inner, free)
        near = start + ways @ (ways.T @ inner.T @ inner @ (beta - start)) / n
        b, top, _ = newton(
            near, ways, lambda b: evaluate(b)[0], lambda b: evaluate(b)[1:], 100, 5.0
        )
        return b, top

    if not finite.all():
        beta, loglik = maximise(beta, np.eye(len(beta)))
        away, kept_ways, spread = _run_away(
            _ways(inner, np.eye(len(beta))),
            evaluate(np.zeros(len(beta)))[2],
            evaluate(beta)[2],
        )
        if cluster is not None:
            rows = model.problem.residuals(beta) @ kept_ways
            spread = sandwich(rows, spread, cluster)
        cov = kept_ways @ spread @ kept_ways.T
        shown = design.with_(away=away)
        notes += _notes(design, shown, d)
    solution = Likelihood(beta, cov, loglik, maximise)
    limits = (lambda c: solution.profile(c, confidence)) if ci == "profile" else None
    name = "Profile likelihood" if ci == "profile" else "Wald"
    estimates, ratios = coefficient_rows(
        shown,
        solution,
        _HAZARD,
        confidence,
        intercept=False,
        limits=limits,
        conf_method=name,
    )
    tests = term_tests(shown, solution, test)
    if shown is not design:
        tests = wald_tests_on_part(
            design, shown, solution, maximise, loglik, tests, test
        )
    p, events = len(kept), model.events
    chi = max(2 * (loglik - model.loglik0), 0.0) if p and events else NAN
    robust_chi = wald(np.eye(p), solution.beta, solution.cov)[0]
    fit = Fit(
        kind="cox",
        method=(
            f"Cox model, {named_ties(ties)} "
            "method for ties"
            f"{', stratified' if blocks is not None else ''}"
            f"{', robust errors' if robust else ''}, {limits_name(ci)}, "
            f"{'Wald' if test == 'wald' else 'likelihood ratio'} tests, type 3"
        ),
        confidence=confidence,
        estimates=estimates,
        ratios=ratios,
        tests=tests,
        overall_test=TestRow(
            "all predictors",
            p,
            None,
            chi,
            float(stats.chi2.sf(chi, p)) if chi == chi else NAN,
            "Likelihood ratio test of all predictors",
        ),
        fit=FitRow(
            "cox",
            design.rows_read,
            n,
            subject_count(id, design, data),
            events,
            loglik,
            -2 * loglik + 2 * p,
            -2 * loglik + math.log(events) * p if events else NAN,
            model.converged or bool((~finite).any()),
        ),
        levels=level_rows(design, d),
        notes=tuple(notes),
        more={
            "ties": ties,
            "log_likelihood_without_predictors": model.loglik0,
            "score_statistic": model.score_test,
            "wald_statistic": robust_chi if finite.all() else NAN,
        },
        _design=shown,
        _solution=solution,
        _scale=_HAZARD,
    )
    return with_means(fit, means)


def _strata(strata: Any, data: Mapping[str, Any], n: int) -> Ints | None:
    """A number for each stratum, and -1 where it is missing."""
    if strata is None:
        return None
    if isinstance(strata, str):
        strata = [strata]
    names = list(data)
    if isinstance(strata, list | tuple) and all(isinstance(s, str) for s in strata):
        named = [s in names for s in strata]
        if all(named) or (any(named) and len(strata) != n) or len(strata) == 1:
            for s in strata:
                if s not in names:
                    raise InputError(
                        f"strata= names {s!r}, which is not a variable. "
                        f"{nearest(s, names, 'The variables are')}"
                    )
            columns = [as_list(data[s], s) for s in strata]
        else:
            columns = [list(strata)]
    else:
        columns = [as_list(strata, "strata")]
    if any(len(c) != n for c in columns):
        raise InputError(f"strata= needs one value for each of the {n} rows.")
    codes: dict[tuple[Any, ...], int] = {}
    out = [
        -1 if any(is_missing(v) for v in cell) else codes.setdefault(cell, len(codes))
        for cell in zip(*columns, strict=True)
    ]
    return np.array(out, dtype=np.intp)


def _ways(inner: Floats, free: Floats) -> Floats:
    """The directions of ``free`` in steps of one SD of the linear predictor.

    A year near 2000 and its product with a treatment need tiny steps, a share needs
    large ones.
    """
    _, s, vt = np.linalg.svd(inner @ free, full_matrices=False)
    good = s > 1e-11 * s.max(initial=0.0)
    return np.asarray(free @ (vt[good].T / s[good]) * math.sqrt(len(inner)))


def _run_away(
    ways: Floats, before: Floats, after: Floats
) -> tuple[Floats, Floats, Floats]:
    """Directions without information, because the likelihood rises for ever there.

    Then the others, and the covariance along them.
    """
    before, after = ways.T @ before @ ways, ways.T @ after @ ways
    values, vectors = np.linalg.eigh(after)
    gone = values <= 1e-8 * np.einsum("ij,ik,kj->j", vectors, before, vectors)
    away, stays = ways @ vectors[:, gone], ways @ vectors[:, ~gone]
    # What only rounding put there is no part of a direction.
    unit = np.sqrt(((np.linalg.pinv(ways)) ** 2).sum(0))[:, None]
    away[np.abs(away) * unit < 1e-7 * (np.abs(away) * unit).max(initial=0.0)] = 0.0
    return away, stays, np.diag(1 / values[~gone])


def _means(x: Floats, blocks: Ints | None) -> Floats:
    """The mean of each column within the stratum of the row."""
    if blocks is None:
        return np.broadcast_to(x.mean(0), x.shape) if len(x) else x
    out = np.zeros_like(x)
    for block in np.unique(blocks):
        out[blocks == block] = x[blocks == block].mean(0)
    return out


def _notes(design: Design, shown: Design, d: Floats) -> list[str]:
    if not d.any():
        return ["Hazard ratio not estimable: no events."]
    out = []
    for row in level_rows(design, d):
        if row.events == 0:
            text = f"{row.column} {row.level!r} has no events."
            out.append(text + no_reference(row))
    lost = not_estimable(design, shown)
    if lost:
        out.append(f"Not estimable: {lost}. The hazard ratio is not finite.")
    return out


CATALOGUE = (
    Entry(
        name="Cox model with several predictors (hazard ratios)",
        question="Which predictors are associated with the time to the event?",
        direct='ts.stat.cox(days, event, {"group": arm, "age": age}, strata=sex)',
        in_table='.add_model("cox", time="months", event={"died": 1}, '
        'predictors=["group", "age"], classes=["group"], '
        'reference={"group": "Placebo"})',
        sas="PROC PHREG; MODEL t*c(1) = ... / TIES=EFRON RL; STRATA",
        r="survival::coxph()",
        words=("hazard ratio", "proportional hazards", "survival regression"),
    ),
)
