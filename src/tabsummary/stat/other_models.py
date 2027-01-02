"""Dose response, crossover studies, and results of imputed data joined."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import numpy as np
from numpy.typing import ArrayLike
from scipy import optimize, special, stats

from .._errors import InputError, warn
from ._answer import Answer
from ._catalogue import Entry
from ._design import Floats, as_list, find_level, is_missing, make_design
from ._fit import (
    NAN,
    Fit,
    FitRow,
    LevelRow,
    Row,
    TestRow,
    outcome,
    quantile,
    two_sided,
)
from ._input import confidence_level

__all__ = ["crossover", "emax", "pool_imputations"]


# ---- dose response -----------------------------------------------------------


def emax(
    response: ArrayLike,
    dose: ArrayLike,
    *,
    hill: bool = False,
    confidence: float = 0.95,
) -> Fit:
    """Fit an Emax model, the response as a function of the dose.

    How does the response rise with the dose, and where does it level off?

    ``emax(change, dose)`` fits ``E0 + Emax * dose / (ED50 + dose)``: the response
    without drug, the largest effect, and the dose with half of it. ``hill=True``
    adds the steepness ``h``: ``dose**h / (ED50**h + dose**h)``.

    The doses need at least three different values, and four with ``hill=True``. Without
    a dose of 0, ``E0`` is not measured but follows from the curve.

    As PROC NLIN: least squares, errors from the slopes at the best point, limits from
    the t distribution. ``fit.predict({"dose": [0, 25, 50]})`` gives the curve with its
    limits.
    """
    confidence = confidence_level(confidence)
    y, d = outcome(response, "response"), outcome(dose, "dose")
    if len(y) != len(d):
        raise InputError(f"response has {len(y)} values and dose has {len(d)}.")
    read = len(y)
    ok = ~np.isnan(y) & ~np.isnan(d)
    y, d = y[ok], d[ok]
    if (d < 0).any():
        raise InputError("dose must not be negative.")
    names = ("E0", "Emax", "ED50", *(("hill",) if hill else ()))
    size, n = len(names), len(y)
    doses = np.unique(d)
    if len(doses) < size:
        raise InputError(
            f"{len(doses)} different doses cannot give {size} numbers "
            f"({', '.join(names)}). Use at least {size} doses, with placebo as 0."
        )

    def curve(shape: Floats, at: Floats) -> Floats:
        power = np.exp(shape[1]) if hill else 1.0
        z = power * (np.log(np.maximum(at, 1e-300)) - shape[0])
        return np.asarray(np.where(at > 0, special.expit(z), 0.0))

    def best(shape: Floats) -> tuple[Floats, Floats]:
        """For a given shape the rest is a straight line."""
        x = np.column_stack([np.ones(n), curve(shape, d)])
        b = np.linalg.lstsq(x, y, rcond=None)[0]
        return b, y - x @ b

    top = float(doses[-1])
    small = float(doses[doses > 0][0])
    low, high = math.log(small / 1000), math.log(top * 1000)
    grid = [
        np.array([e, *([h] if hill else [])])
        for e in np.linspace(math.log(small / 10), math.log(top * 10), 25)
        for h in (np.log([0.5, 1, 2, 4, 8]) if hill else [0.0])
    ]
    first = sorted(grid, key=lambda s: float(best(s)[1] @ best(s)[1]))[:3]
    bounds = ([low, *([-4.0] * hill)], [high, *([4.0] * hill)])
    found = [
        optimize.least_squares(
            lambda s: best(s)[1],
            s,
            bounds=bounds,
            xtol=1e-15,
            ftol=1e-15,
            gtol=1e-15,
            x_scale=1.0,
        )
        for s in first
    ]
    shape = min(found, key=lambda f: float(f.cost)).x
    b, _ = best(shape)
    ed50 = math.exp(shape[0])
    steep = math.exp(shape[1]) if hill else 1.0

    def slopes(theta: Floats, at: Floats) -> Floats:
        """How the curve changes with each number."""
        h = theta[3] if hill else 1.0
        s = np.array([math.log(theta[2]), *([math.log(h)] if hill else [])])
        f = curve(s, at)
        by = theta[1] * f * (1 - f)
        columns = [np.ones(len(at)), f, -by * h / theta[2]]
        if hill:
            log = np.log(np.maximum(at, 1e-300) / theta[2])
            columns.append(np.where(at > 0, by * log, 0.0))
        return np.column_stack(columns)

    theta = np.array([b[0], b[1], ed50, *([steep] if hill else [])])
    # A few steps of Gauss and Newton, for the last digits.
    for _ in range(20):
        s = np.array([math.log(theta[2]), *([math.log(theta[3])] if hill else [])])
        r = y - theta[0] - theta[1] * curve(s, d)
        move = np.linalg.lstsq(slopes(theta, d), r, rcond=None)[0]
        new = theta + move
        if not (new[2:] > 0).all() or not np.isfinite(new).all():
            break
        s = np.array([math.log(new[2]), *([math.log(new[3])] if hill else [])])
        after = y - new[0] - new[1] * curve(s, d)
        if after @ after > r @ r * (1 + 1e-12):
            break
        theta = new
        if np.abs(move).max() < 1e-13 * np.abs(theta).max():
            break
    s = np.array([math.log(theta[2]), *([math.log(theta[3])] if hill else [])])
    r = y - theta[0] - theta[1] * curve(s, d)
    rest, df = float(r @ r), n - size
    x = slopes(theta, d)
    scale = np.linalg.norm(x, axis=0)
    notes = []
    edge = not (low + 1e-6 < math.log(theta[2]) < high - 1e-6)
    weak = bool((scale == 0).any()) or np.linalg.cond(x / scale) > 1e7
    if edge or weak:
        notes.append(
            "ED50 and Emax are not estimable: the doses do not show the plateau of the "
            "effect. Do not use these estimates."
        )
    if not edge and theta[2] > top:
        notes.append(
            f"ED50 is above the highest dose ({top:g}): an extrapolation beyond the "
            "data."
        )
    good = not (edge or weak) and df > 0
    cov = np.full((size, size), NAN)
    if good:
        inverse = np.linalg.inv((x / scale).T @ (x / scale)) / np.outer(scale, scale)
        cov = inverse * rest / df
    q = quantile(confidence, df) if df > 0 else NAN

    def row(name: str, value: float, error: float, measure: str, level: Any) -> Row:
        t = value / error if error > 0 else NAN
        return Row(
            (name,),
            (level,),
            (None,),
            measure,
            value,
            error,
            t,
            float(df),
            two_sided(t, df) if df > 0 else NAN,
            value - q * error,
            value + q * error,
            "t",
        )

    def predict(data: Mapping[str, Any]) -> list[Row]:
        if "dose" not in data:
            raise InputError("The new data need the variable 'dose'.")
        at = outcome(data["dose"], "dose")
        s = np.array([math.log(theta[2]), *([math.log(theta[3])] if hill else [])])
        value = theta[0] + theta[1] * curve(s, np.nan_to_num(at))
        by = slopes(theta, np.nan_to_num(at))
        error = np.sqrt(np.einsum("ij,jk,ik->i", by, cov, by))
        return [
            row("dose", NAN if gone else float(v), float(e), "expected mean", float(a))
            for a, v, e, gone in zip(at, value, error, np.isnan(at), strict=True)
        ]

    total = float(((y - y.mean()) ** 2).sum())
    chi = ((total - rest) / (size - 1)) / (rest / df) if df > 0 and rest > 0 else NAN
    loglik = -n / 2 * (math.log(2 * math.pi * rest / n) + 1) if rest > 0 else NAN
    return Fit(
        kind="emax",
        method=f"{'Sigmoid ' if hill else ''}Emax model by least squares, "
        "t confidence limits",
        confidence=confidence,
        estimates=tuple(
            row(m, float(v), math.sqrt(c), "estimate", None)
            for m, v, c in zip(names, theta, np.diag(cov), strict=True)
        ),
        ratios=None,
        tests=(),
        overall_test=TestRow(
            "dose",
            size - 1,
            float(df),
            chi,
            float(stats.f.sf(chi, size - 1, df)) if chi == chi else NAN,
            "F test against no effect of the dose",
        ),
        fit=FitRow(
            "emax",
            read,
            n,
            n,
            None,
            loglik,
            -2 * loglik + 2 * (size + 1),
            -2 * loglik + math.log(n) * (size + 1),
            not (edge or weak),
        ),
        notes=tuple(notes),
        more={"residual_sd": math.sqrt(rest / df) if df > 0 else NAN},
        _predict=predict,
    )


# ---- crossover ---------------------------------------------------------------


def crossover(
    value: ArrayLike,
    treatment: ArrayLike,
    *,
    id: ArrayLike,
    period: ArrayLike,
    reference: Any,
    log: bool = True,
    confidence: float = 0.90,
) -> Fit:
    """Compare two treatments in a crossover study with two periods.

    Every subject receives both treatments, one after the other (2x2 crossover).

    ``crossover(auc, product, id=subject, period=period, reference="R")`` gives the
    ratio of geometric means, test to reference, with the 90% interval that
    bioequivalence needs (``confidence=0.90`` is the default here), and the variation
    within a subject, in ``.more["cv_within"]``. ``log=False`` gives a difference of
    means.

    As PROC GLM: ``class seq subj per trt; model logauc = seq subj(seq) per trt;
    estimate trt;``. The sequence is found from the data. A subject with one period
    only says nothing about the difference and is left out, with a note.
    """
    confidence = confidence_level(confidence)
    y = outcome(value, "value")
    n = len(y)
    columns = {
        "treatment": as_list(treatment, "treatment"),
        "id": as_list(id, "id"),
        "period": as_list(period, "period"),
    }
    for name, column in columns.items():
        if len(column) != n:
            raise InputError(f"{name} has {len(column)} values, not {n}.")
    if log and (y[~np.isnan(y)] <= 0).any():
        raise InputError(
            "value must be more than 0 to take logarithms. Write log=False for a "
            "difference."
        )
    ok = ~np.isnan(y)
    for column in columns.values():
        ok &= ~np.array([is_missing(v) for v in column], dtype=bool)
    if not ok.any():
        raise InputError("No row is complete. Look at the missing values.")
    who = {
        k: list(dict.fromkeys(v for v, u in zip(c, ok, strict=True) if u))
        for k, c in columns.items()
    }
    for name in ("treatment", "period"):
        if len(who[name]) != 2:
            raise InputError(
                f"A 2x2 crossover has two values of {name}, not {len(who[name])}."
            )
    base = find_level(reference, who["treatment"], "treatment", "reference=")
    test = who["treatment"][1 - base]
    reference = who["treatment"][base]
    order = make_design({"period": columns["period"]}, levels=None, complete=ok).levels
    first = order["period"][0] if order else min(who["period"])
    seen: dict[Any, dict[bool, tuple[float, bool]]] = {}
    for i in np.flatnonzero(ok):
        early = columns["period"][i] == first
        mine = seen.setdefault(columns["id"][i], {})
        if early in mine:
            raise InputError(
                f"Subject {columns['id'][i]!r} has two rows in one period. "
                "Keep one row for each subject and period."
            )
        x = math.log(y[i]) if log else float(y[i])
        mine[early] = (x, columns["treatment"][i] == test)
    both = {k: v for k, v in seen.items() if len(v) == 2}
    for k, v in both.items():
        if v[True][1] == v[False][1]:
            raise InputError(f"Subject {k!r} had the same treatment in both periods.")
    notes = []
    if len(both) < len(seen):
        notes.append(
            f"Excluded: {len(seen) - len(both)} of {len(seen)} subjects with data in "
            "one period only."
        )
    # Half the difference between the periods, for each order of treatments.
    change: dict[bool, list[float]] = {True: [], False: []}
    total: dict[bool, list[float]] = {True: [], False: []}
    for v in both.values():
        test_first = v[True][1]
        change[test_first].append(v[True][0] - v[False][0])
        total[test_first].append(v[True][0] + v[False][0])
    a, b = np.array(change[True]), np.array(change[False])
    if not len(a) or not len(b):
        raise InputError(
            "All subjects had the treatments in the same order. Then the effect of "
            "the period cannot be told from that of the treatment."
        )
    df = len(a) + len(b) - 2
    spread = float(((a - a.mean()) ** 2).sum() + ((b - b.mean()) ** 2).sum())
    # A difference holds twice the variance within a subject.
    within = spread / df / 2 if df > 0 else NAN
    size = math.sqrt((1 / len(a) + 1 / len(b)) / 2)
    error = math.sqrt(within) * size
    effect = float(a.mean() - b.mean()) / 2
    q = quantile(confidence, df) if df > 0 else NAN

    def row(name: str, value: float, error: float, levels: Any, base: Any) -> Row:
        t = value / error if error > 0 else NAN
        return Row(
            (name,),
            (levels,),
            (base,),
            "difference of logarithms" if log else "difference",
            value,
            error if error > 0 else NAN,
            t,
            float(df),
            two_sided(t, df) if df > 0 else NAN,
            value - q * error if error > 0 else NAN,
            value + q * error if error > 0 else NAN,
            "t",
        )

    second = next(p for p in who["period"] if p != first)
    of_period = -float(a.mean() + b.mean()) / 2
    estimates = (
        row("treatment", effect, error, test, reference),
        row("period", of_period, error, second, first),
    )
    c, d = np.array(total[True]), np.array(total[False])
    between = (
        float(((c - c.mean()) ** 2).sum() + ((d - d.mean()) ** 2).sum()) / df / 2
        if df > 0
        else NAN
    )
    f = NAN
    if df > 0 and between > 0:
        f = float((c.mean() - d.mean()) / 2) ** 2 * 2 / (1 / len(c) + 1 / len(d))
        f = f / between
    tests = [
        TestRow(r.column, 1, r.df, _square(r), _p(r), "F test, type 3")
        for r in estimates
    ]
    tests.append(
        TestRow(
            "sequence",
            1,
            float(df),
            f,
            float(stats.f.sf(f, 1, df)) if f == f else NAN,
            "F test against the variation between subjects",
        )
    )
    means = {
        test: float((a.mean() + c.mean()) / 2 + (d.mean() - b.mean()) / 2) / 2,
        reference: float((c.mean() - a.mean()) / 2 + (d.mean() + b.mean()) / 2) / 2,
    }
    ratios = None
    if log:
        e = estimates[0]
        assert e.conf_low is not None and e.conf_high is not None
        ratios = (
            Row(
                e.columns,
                e.levels,
                e.references,
                "ratio of geometric means",
                math.exp(e.estimate),
                None,
                e.statistic,
                e.df,
                e.p_value,
                math.exp(e.conf_low),
                math.exp(e.conf_high),
                "t",
            ),
        )
    used = 2 * len(both)
    return Fit(
        kind="crossover",
        method=(
            "2x2 crossover: sequence, subject within sequence, period and treatment"
            f"{', on the log scale' if log else ''}"
        ),
        confidence=confidence,
        estimates=estimates,
        ratios=ratios,
        differences=None if log else estimates[:1],
        tests=tuple(tests),
        overall_test=None,
        fit=FitRow("crossover", n, used, len(both), None, None, None, None, True),
        levels=tuple(
            LevelRow("treatment", t, t == reference, len(both), None)
            for t in (reference, test)
        ),
        means=tuple(
            Row(
                ("treatment",),
                (k,),
                (None,),
                "geometric mean" if log else "adjusted mean",
                math.exp(v) if log else v,
            )
            for k, v in means.items()
        ),
        notes=tuple(notes),
        more={
            "variance_within": within,
            "variance_between": (between - within) / 2,
            "cv_within": math.sqrt(math.exp(within) - 1)
            if log and within == within
            else None,
            "subjects_by_order": {
                f"{test} then {reference}": len(a),
                f"{reference} then {test}": len(b),
            },
        },
    )


def _square(row: Row) -> float:
    return row.statistic**2 if row.statistic is not None else NAN


def _p(row: Row) -> float:
    return row.p_value if row.p_value is not None else NAN


# ---- multiple imputation -----------------------------------------------------


def pool_imputations(
    estimates: Any,
    std_errors: ArrayLike | None = None,
    *,
    complete_df: float | None = None,
    ratio: bool = False,
    measure: str | None = None,
    confidence: float = 0.95,
) -> Answer:
    """Combine the results of several imputed data sets (Rubin).

    Each result comes from the same analysis of another imputed data set.

    ``pool_imputations([-1.2, -0.9, -1.4], [0.5, 0.5, 0.6], complete_df=80)``. Or give
    the rows themselves: ``pool_imputations([fit.differences[0] for fit in fits])``.

    As PROC MIANALYZE: ``modeleffects estimate; stderr stderr;`` with ``edf=80``.

    Parameters
    ----------
    estimates
        One estimate for each data set, two or more. Or the results themselves, such as
        ``[fit.differences[0] for fit in fits]``, without ``std_errors``. For ratios,
        take the rows of ``fit.estimates``, which are logarithms, and ``ratio=True``.
    std_errors
        The standard error of each estimate, in the same order. For ratios, that of the
        logarithm.
    complete_df
        The degrees of freedom of the same analysis without missing values (Barnard and
        Rubin 1999), such as ``fit.differences[0].df``. Results bring it with them, if
        it is the same in all. Without it they are the ones of Rubin 1987, which can be
        more than the data have.
    ratio
        ``True``: the estimates are logarithms, and the result is a ratio.
    """
    confidence = confidence_level(confidence)
    if std_errors is None:
        rows = list(estimates)
        if not all(hasattr(r, "estimate") and hasattr(r, "std_error") for r in rows):
            raise InputError(
                "pool_imputations needs std_errors=, one for each data set."
            )
        if any(r.std_error is None for r in rows):
            raise InputError(
                "A ratio has no standard error. Join the rows of .estimates, which are "
                "logarithms, and write ratio=True."
            )
        dfs = {None if r.df is None else round(float(r.df), 6) for r in rows}
        if complete_df is None and len(dfs) == 1:
            complete_df = dfs.pop()
        if measure is None and rows:
            measure = str(rows[0].measure)
        estimates = [r.estimate for r in rows]
        std_errors = [r.std_error for r in rows]
    q, se = outcome(estimates, "estimates"), outcome(std_errors, "std_errors")
    if len(q) != len(se):
        raise InputError(f"{len(q)} estimates and {len(se)} standard errors.")
    if len(q) < 2:
        raise InputError("Give the results of at least two imputed data sets.")
    if (se[~np.isnan(se)] < 0).any():
        raise InputError("A standard error is negative.")
    if complete_df is not None and not complete_df > 0:
        raise InputError("complete_df= must be more than 0.")
    m = len(q)
    if np.isnan(q).any() or np.isnan(se).any():
        warn(
            "One of the data sets has no estimate, so there is no joined result. Look "
            "at that data set."
        )
    middle = float(q.mean())
    within = float((se**2).mean())
    between = float(((q - middle) ** 2).sum() / (m - 1))
    total = within + (1 + 1 / m) * between
    extra = (1 + 1 / m) * between
    df = math.inf
    increase = missing = NAN
    if total > 0:
        share = extra / total
        increase = extra / within if within > 0 else math.inf
        df = (m - 1) / share**2 if share > 0 else math.inf
        if complete_df is not None:
            seen = (complete_df + 1) / (complete_df + 3) * complete_df * (1 - share)
            df = 1 / (1 / df + 1 / seen) if seen > 0 else df
        # As MIANALYZE, always with the degrees of freedom of 1987.
        old = (m - 1) / share**2 if share > 0 else math.inf
        missing = (increase + 2 / (old + 3)) / (increase + 1) if share < 1 else 1.0
    if math.isnan(total):
        df = NAN
    error = math.sqrt(total) if total >= 0 else NAN
    limit = None if math.isinf(df) else df
    statistic = middle / error if error > 0 else NAN
    k = quantile(confidence, limit) * error if error > 0 else NAN
    back = math.exp if ratio else float
    note = f"Pooled from {m} imputed data sets by Rubin's rules."
    return Answer(
        measure=measure or ("ratio" if ratio else "estimate"),
        estimate=back(middle),
        std_error=None if ratio else error,
        conf_low=back(middle - k),
        conf_high=back(middle + k),
        confidence=confidence,
        conf_method="Rubin, t" if limit is not None else "Rubin, normal",
        statistic=statistic,
        df=df,
        p_value=two_sided(statistic, limit),
        method="Rubin's rules"
        + (", Barnard and Rubin degrees of freedom" if complete_df else ""),
        n=m,
        note=note,
        more={
            "variance_within": within,
            "variance_between": between,
            "variance_total": total,
            "relative_increase": increase,
            "fraction_missing": missing,
            "relative_efficiency": 1 / (1 + missing / m) if missing == missing else NAN,
        },
    )


CATALOGUE = (
    Entry(
        name="Emax dose response",
        question="How does the effect increase with the dose, and where does it reach "
        "a plateau?",
        direct="ts.stat.emax(change, dose)",
        in_table="",
        sas="PROC NLIN; MODEL y = e0 + emax*dose/(ed50 + dose)",
        r="stats::nls(), DoseFinding::fitMod()",
        words=("dose finding", "ED50", "sigmoid", "Hill"),
    ),
    Entry(
        name="Crossover and bioequivalence (2x2)",
        question="Do two products give the same exposure within the same subjects?",
        direct='ts.stat.crossover(auc, product, id=id, period=period, reference="R")',
        sas="PROC GLM; MODEL logauc = seq subj(seq) per trt; ESTIMATE",
        r="lm(log(auc) ~ seq + subj + per + trt)",
        words=("bioequivalence", "ratio of geometric means", "AUC", "Cmax", "CVw"),
    ),
    Entry(
        name="Join results of imputed data sets",
        question="What is the combined result of several imputed data sets?",
        direct="ts.stat.pool_imputations(estimates, std_errors, complete_df=80)",
        in_table="",
        sas="PROC MIANALYZE EDF=",
        r="mice::pool()",
        words=("multiple imputation", "Rubin", "Barnard-Rubin", "MIANALYZE"),
    ),
)
