"""Linear models: ANOVA, ANCOVA and regression, as PROC GLM."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import numpy as np
from numpy.typing import ArrayLike

from .._errors import InputError, one_of
from ._catalogue import Entry
from ._design import WEIGHTS, Design, by_column, make_design
from ._fit import (
    LINEAR,
    LOGARITHMS,
    NAN,
    Fit,
    FitRow,
    Solution,
    TestRow,
    coefficient_rows,
    level_rows,
    outcome,
    subject_count,
    term_tests,
    wald,
    with_means,
)
from ._input import confidence_level

__all__ = ["linear"]


class _F(Solution):
    test_name = "F test, type 3"


def linear(
    value: ArrayLike,
    data: Mapping[str, Any],
    predictors: Iterable[str] | None = None,
    *,
    reference: Mapping[str, Any] | None = None,
    levels: Mapping[str, Sequence[Any]] | None = None,
    per: Mapping[str, float] | None = None,
    means: str | None = None,
    weights: str = "equal",
    log: bool = False,
    id: ArrayLike | None = None,
    confidence: float = 0.95,
) -> Fit:
    """Fit a linear model and estimate slopes, adjusted means and differences.

    ``linear(change, {"TRT01A": arm, "BASE": base}, means="TRT01A",
    reference={"TRT01A": "Placebo"})`` is an analysis of covariance.

    As PROC GLM: ``class trt01a; model chg = trt01a base / ss3 solution;
    lsmeans trt01a / pdiff cl;``. ``weights="observed"`` is ``lsmeans / om``.

    Parameters
    ----------
    value
        The outcome. Rows with a missing value anywhere are excluded and counted.
    data
        A data frame, or a dictionary with the columns by name.
    predictors
        ``["TRT01A", "BASE", "TRT01A*SEX"]``, or one name. ``"a*b"`` is both and their
        interaction, ``"a:b"`` the interaction only. Without it: all columns.
    reference
        The level that the others are compared with, such as ``{"TRT01A": "Placebo"}``.
        Without it, the first level. A column of numbers that is named here is a
        category.
    levels
        All levels of a category in their order, such as
        ``{"TRT01A": ["Placebo", "Low Dose", "High Dose"]}``. Without it they are
        sorted.
    per
        ``{"AGE": 10}`` gives the effect of 10 years.
    means
        The category that gets adjusted means and their differences.
    weights
        How the other categories count in an adjusted mean: ``"equal"``, each level the
        same, or ``"observed"``, each as often as in the data.
    log
        Fit the logarithms of ``value``. The effects are then ratios of geometric means
        (``.ratios``), and the adjusted means are geometric means.
    id
        The subject of each row, or the name of its column. Only to count the subjects.
    confidence
        ``0.90`` gives 90% limits.
    """
    confidence = confidence_level(confidence)
    data = by_column(data)
    one_of(weights, WEIGHTS, "weights")
    y = outcome(value, "value")
    if log:
        if (below := int((y <= 0).sum())) > 0:
            raise InputError(
                f"log=True needs values above 0. Values of 0 or less: {below}. "
                "Leave them out, or replace them as your analysis plan says."
            )
        y = np.log(y)
    scale = LOGARITHMS if log else LINEAR
    design = make_design(
        data,
        predictors,
        reference=reference,
        levels=levels,
        per=per,
        complete=~np.isnan(y),
    )
    y = y[design.used]
    x, n, rank = design.x, design.n, design.rank
    beta = x.T @ y / n
    beta = beta + x.T @ (y - x @ beta) / n  # once more, for the last digits
    rest = float(((y - x @ beta) ** 2).sum())
    total = float(((y - y.mean()) ** 2).sum())
    # What is left of rounding is not variance.
    if rest <= 1e-24 * float((y**2).sum()):
        rest = 0.0
    df = n - rank
    variance = rest / df if df > 0 else NAN
    solution = _F(beta, np.eye(rank) * variance / n, float(df))
    estimates, ratios = coefficient_rows(design, solution, scale, confidence)
    statistic, df1, df2, p = solution.joint(design.everything())
    size = rank + 1
    loglik = -n / 2 * (math.log(2 * math.pi * rest / n) + 1) if rest > 0 else NAN
    notes = [*design.notes, *design.overlap_notes()]
    if df <= 0:
        notes.append(
            f"{n} rows and {rank} coefficients: no degrees of freedom are left for the "
            "error."
        )
    elif rest == 0:
        notes.append(
            "The model fits all values exactly, so the residual variance is 0."
        )
    fit = Fit(
        kind="linear",
        method=f"Linear model{' of the logarithms' if log else ''}, type 3 F tests, "
        "t confidence limits",
        confidence=confidence,
        estimates=estimates,
        ratios=ratios,
        tests=term_tests(design, solution),
        overall_test=TestRow(
            "all predictors", df1, df2, statistic, p, "F test of all predictors"
        ),
        fit=FitRow(
            "linear",
            design.rows_read,
            n,
            subject_count(id, design, data),
            None,
            loglik,
            -2 * loglik + 2 * size,
            -2 * loglik + math.log(n) * size,
            True,
        ),
        levels=level_rows(design),
        notes=tuple(notes),
        more={
            "residual_sd": math.sqrt(variance) if variance == variance else NAN,
            "residual_df": df,
            "r_squared": 1 - rest / total if total > 0 else NAN,
            "adjusted_r_squared": (
                1 - variance / (total / (n - 1)) if total > 0 else NAN
            ),
            "residual_sum_of_squares": rest,
            "total_sum_of_squares": total,
        },
        _design=design,
        _solution=solution,
        _scale=scale,
        _weights=weights,
    )
    return with_means(fit, means)


def sums_of_squares(fit: Fit) -> dict[str, tuple[float, int]]:
    """Type 3 sum of squares and degrees of freedom of each term: SS3 of PROC GLM."""
    design, solution = fit._design, fit._solution
    assert design is not None and solution is not None
    unit = np.eye(design.rank) / design.n
    return {
        "*".join(t): wald(design.type3(t), solution.beta, unit) for t in design.terms
    }


def inflation(design: Design) -> dict[str, float]:
    """The variance inflation of each term.

    One column: 1 / (1 - R squared) of the regression on all others, as VIF of PROC
    REG. Several columns: the generalized one of Fox and Monette (1992), Journal of
    the American Statistical Association 87:178, one number for the whole term.
    """
    kept, x = design.independent()
    kept = [j for j in kept if j]  # without the intercept
    if not kept:
        return {}
    apart = x[:, kept] - x[:, kept].mean(0)
    apart = apart / np.linalg.norm(apart, axis=0)
    r = apart.T @ apart

    def size(which: np.ndarray[Any, np.dtype[np.bool_]]) -> float:
        return float(np.linalg.slogdet(r[np.ix_(which, which)])[1])

    whole, out = size(np.ones(len(kept), bool)), {}
    for term, place in design.places.items():
        own = np.array([place.start <= j < place.stop for j in kept])
        if own.any():
            out["*".join(term)] = math.exp(size(own) + size(~own) - whole)
    return out


CATALOGUE = (
    Entry(
        name="Linear model (ANCOVA)",
        question="Do the means differ between groups, after adjustment for covariates?",
        direct='ts.stat.linear(change, {"group": arm, "baseline": base}, '
        'means="group")',
        in_table='ts.model(df, kind="linear", value="change", '
        'predictors=["group", "baseline"], means="group")',
        sas="PROC GLM; MODEL / SS3 SOLUTION; LSMEANS / PDIFF CL",
        r="lm(), emmeans(), car::Anova(type = 3)",
        words=(
            "ANCOVA",
            "ANOVA",
            "regression",
            "least squares means",
            "LSMEANS",
            "adjusted mean",
        ),
    ),
)
