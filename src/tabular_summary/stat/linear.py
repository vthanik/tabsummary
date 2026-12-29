"""Linear models: ANOVA, ANCOVA and regression, as PROC GLM."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import numpy as np
from numpy.typing import ArrayLike

from .._errors import one_of
from ._catalogue import Entry
from ._design import WEIGHTS, by_column, make_design
from ._fit import (
    LINEAR,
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
        The outcome. Rows with a missing value anywhere are left out and counted.
    data
        The columns by name.
    predictors
        ``["TRT01A", "BASE", "TRT01A*SEX"]``. ``"a*b"`` is both and their
        interaction, ``"a:b"`` the interaction only. Without it: all columns.
    reference
        ``{"TRT01A": "Placebo"}``. A number that is named here is a category.
    levels
        The levels in their order. Without it they are sorted.
    per
        ``{"AGE": 10}`` gives the effect of 10 years.
    means
        The category that gets adjusted means and their differences.
    weights
        How the other categories weigh in a mean: ``"equal"`` or ``"observed"``.
    id
        The subject of each row, or the name of its column. Only to count them.
    confidence
        ``0.90`` gives 90% limits.
    """
    confidence = confidence_level(confidence)
    data = by_column(data)
    one_of(weights, WEIGHTS, "weights")
    y = outcome(value, "value")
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
    estimates, _ = coefficient_rows(design, solution, LINEAR, confidence)
    statistic, df1, df2, p = solution.joint(design.everything())
    size = rank + 1
    loglik = -n / 2 * (math.log(2 * math.pi * rest / n) + 1) if rest > 0 else NAN
    notes = [*design.notes, *design.overlap_notes()]
    if df <= 0:
        notes.append(
            f"{n} rows and {rank} coefficients: nothing is left to estimate the error."
        )
    elif rest == 0:
        notes.append("The model fits every value exactly, so there are no errors.")
    fit = Fit(
        kind="linear",
        method="Linear model, type 3 F tests, limits from the t distribution",
        confidence=confidence,
        estimates=estimates,
        ratios=None,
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
            "residual_sum_of_squares": rest,
        },
        _design=design,
        _solution=solution,
        _weights=weights,
    )
    return with_means(fit, means)


CATALOGUE = (
    Entry(
        name="Linear model (ANCOVA)",
        question="Do the means differ between groups, after adjusting for others?",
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
