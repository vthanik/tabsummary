"""Counts of events, with time at risk: Poisson and negative binomial models."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import numpy as np
from numpy.typing import ArrayLike
from scipy import optimize, special, stats

from .._errors import InputError, one_of
from ._catalogue import Entry
from ._design import WEIGHTS, Design, Floats, by_column, make_design
from ._fit import (
    NAN,
    TESTS,
    Fit,
    FitRow,
    Likelihood,
    Scale,
    TestRow,
    coefficient_rows,
    flat_direction,
    level_rows,
    newton,
    no_reference,
    not_estimable,
    outcome,
    subject_count,
    term_tests,
    undecided,
    wald_tests_on_part,
    with_means,
)
from ._input import confidence_level

__all__ = ["negative_binomial", "poisson"]

SCALES = ("pearson", "deviance")
_SCALE_NAMES = {"pearson": "Pearson", "deviance": "deviance"}


def _rates(mean: str) -> Scale:
    return Scale(
        "log rate ratio",
        "log rate ratio",
        mean,
        "rate ratio",
        lambda x: math.exp(min(x, 700.0)),
        lambda x: math.exp(min(x, 700.0)),
    )


def poisson(
    events: ArrayLike,
    data: Mapping[str, Any],
    predictors: Iterable[str] | None = None,
    *,
    exposure: ArrayLike | None = None,
    scale: str | None = None,
    reference: Mapping[str, Any] | None = None,
    levels: Mapping[str, Sequence[Any]] | None = None,
    per: Mapping[str, float] | None = None,
    test: str = "wald",
    means: str | None = None,
    weights: str = "equal",
    id: ArrayLike | None = None,
    confidence: float = 0.95,
) -> Fit:
    """Fit a Poisson model and estimate rate ratios.

    What changes a rate of events?

    ``poisson(falls, {"TRT01A": arm}, exposure=years)``.

    As PROC GENMOD: ``model n = trt01a / dist=poisson link=log offset=logtime``.
    ``test="likelihood ratio"`` is ``type3``, and ``"wald"`` is ``type3 wald``.

    Parameters
    ----------
    events
        How many events each row has: 0, 1, 2, ...
    exposure
        The time at risk of each row, more than 0. Rates are for one unit of it.
    scale
        ``"pearson"`` or ``"deviance"`` multiplies the standard errors by how much more
        the counts vary than Poisson allows, measured with this statistic (``scale=p``,
        ``scale=d``). The ratios stay the same. Without it: no change.
    test
        ``"wald"`` or ``"likelihood ratio"`` for the test of each predictor.
    means
        The category that gets adjusted rates and their ratios.

    The other words are those of ``linear``.
    """
    if scale is not None:
        one_of(scale, SCALES, "scale")
    return _count(
        "poisson",
        events,
        data,
        predictors,
        exposure,
        scale,
        {"reference": reference, "levels": levels, "per": per},
        test,
        means,
        weights,
        id,
        confidence,
    )


def negative_binomial(
    events: ArrayLike,
    data: Mapping[str, Any],
    predictors: Iterable[str] | None = None,
    *,
    exposure: ArrayLike | None = None,
    reference: Mapping[str, Any] | None = None,
    levels: Mapping[str, Sequence[Any]] | None = None,
    per: Mapping[str, float] | None = None,
    test: str = "wald",
    means: str | None = None,
    weights: str = "equal",
    id: ArrayLike | None = None,
    confidence: float = 0.95,
) -> Fit:
    """Fit a negative binomial model and estimate rate ratios.

    For counts that differ more between subjects than a Poisson model allows.

    ``negative_binomial(exacerbations, {"TRT01A": arm}, exposure=years)``.

    As PROC GENMOD with ``dist=negbin``: the variance is ``m + k * m**2``. The
    dispersion ``k`` is found by maximum likelihood and stands in
    ``.more["dispersion"]``. The errors come from the full observed information,
    so they allow for not knowing ``k``. ``MASS::glm.nb`` in R takes ``k`` as known
    and its errors differ a little.

    The words are those of ``poisson``.
    """
    return _count(
        "negative binomial",
        events,
        data,
        predictors,
        exposure,
        None,
        {"reference": reference, "levels": levels, "per": per},
        test,
        means,
        weights,
        id,
        confidence,
    )


def _count(
    kind: str,
    events: Any,
    data: Mapping[str, Any],
    predictors: Iterable[str] | None,
    exposure: Any,
    scale: str | None,
    words: dict[str, Any],
    test: str,
    means: str | None,
    weights: str,
    id: Any,
    confidence: float,
) -> Fit:
    confidence = confidence_level(confidence)
    data = by_column(data)
    one_of(test, TESTS, "test")
    one_of(weights, WEIGHTS, "weights")
    y = outcome(events, "events")
    seen = y[~np.isnan(y)]
    if (seen < 0).any() or (seen % 1 != 0).any():
        raise InputError("events must be whole numbers: 0, 1, 2, ...")
    complete = ~np.isnan(y)
    offset = np.zeros(len(y))
    if exposure is not None:
        time = outcome(exposure, "exposure")
        if len(time) != len(y):
            raise InputError(f"exposure has {len(time)} values, not {len(y)}.")
        if (time[~np.isnan(time)] <= 0).any():
            raise InputError(
                "exposure must be more than 0 in every row. Take out the subjects "
                "without time at risk."
            )
        complete &= ~np.isnan(time)
        offset = np.log(np.where(complete, time, 1.0))
    design = make_design(data, predictors, complete=complete, **words)
    y, offset = y[design.used], offset[design.used]
    n, rank, notes = design.n, design.rank, [*design.notes, *design.overlap_notes()]
    negative = kind == "negative binomial"
    whole = _Counts(design.x, y, offset, negative)
    beta, loglik, converged = whole.fit(np.zeros(rank), np.eye(rank))
    _, zero = whole.maximise(np.zeros(rank), flat_direction(design))
    shown, model = design, whole
    if not whole.safe(beta):
        keep = undecided(-design.x, y > 0)
        if not keep.all():
            shown = design.with_(keep=keep)
            model = _Counts(shown.x, y[keep], offset[keep], negative)
            beta, loglik, converged = model.fit(
                np.zeros(shown.rank), np.eye(shown.rank)
            )
            notes += _zero_notes(design, shown, y)
    if not converged:
        notes.append("The model did not converge. Do not use these estimates.")
    k = model.k
    cov, k_error = model.covariance(beta)
    mu = np.zeros(n)
    kept = np.ones(n, dtype=bool) if shown.keep is None else shown.keep
    mu[kept] = np.exp(model.x @ beta + model.offset)
    df = n - rank
    with np.errstate(divide="ignore", invalid="ignore"):
        pearson = float(np.nansum((y - mu) ** 2 / (mu + k * mu**2)))
    deviance = _deviance(y, mu, k)
    width = 1.0
    if scale is not None:
        width = (pearson if scale == "pearson" else deviance) / df if df > 0 else NAN
        cov = cov * width
    if negative and k == 0:
        notes.append(
            "No overdispersion: the estimated dispersion is 0, which gives the "
            "Poisson model."
        )
    solution = Likelihood(beta, cov, loglik, model.maximise, width)
    names = _rates("adjusted rate" if exposure is not None else "adjusted count")
    estimates, ratios = coefficient_rows(shown, solution, names, confidence)
    tests = term_tests(shown, solution, test)
    if shown is not design:
        tests = wald_tests_on_part(
            design, shown, solution, whole.maximise, loglik, tests, test
        )
    chi = max(2 * (loglik - zero) / width, 0.0)
    scaled = f", limits scaled by the {_SCALE_NAMES[scale]} statistic" if scale else ""
    df1 = rank - flat_direction(design).shape[1]
    size = rank + int(negative)
    fit = Fit(
        kind=kind,
        method=(
            f"{'Negative binomial' if negative else 'Poisson'} model with log link"
            f"{', time at risk as offset' if exposure is not None else ''}"
            f"{scaled}, "
            f"Wald confidence limits, "
            f"{'Wald' if test == 'wald' else 'likelihood ratio'} tests, type 3"
        ),
        confidence=confidence,
        estimates=estimates,
        ratios=ratios,
        tests=tests,
        overall_test=TestRow(
            "all predictors",
            df1,
            None,
            chi if df1 else NAN,
            float(stats.chi2.sf(chi, df1)) if df1 else NAN,
            "Likelihood ratio test of all predictors",
        ),
        fit=FitRow(
            kind,
            design.rows_read,
            n,
            subject_count(id, design, data),
            int(y.sum()),
            loglik,
            -2 * loglik + 2 * size,
            -2 * loglik + math.log(n) * size,
            converged,
        ),
        levels=level_rows(design, y),
        notes=tuple(notes),
        more={
            "pearson": pearson,
            "deviance": deviance,
            "residual_df": df,
            "scale": math.sqrt(width) if width == width else NAN,
        }
        | ({"dispersion": k, "dispersion_std_error": k_error} if negative else {}),
        _design=shown,
        _solution=solution,
        _scale=names,
        _weights=weights,
    )
    return with_means(fit, means)


def _zero_notes(design: Design, shown: Design, y: Floats) -> list[str]:
    out = []
    for row in level_rows(design, y):
        if row.events == 0:
            text = f"{row.column} {row.level!r} has no events."
            out.append(text + no_reference(row))
    lost = not_estimable(design, shown)
    if lost:
        out.append(
            f"Not estimable: {lost}. A rate ratio requires events in both groups. "
            "ts.stat.rate_ratio gives an exact limit."
        )
    return out


def _deviance(y: Floats, mu: Floats, k: float) -> float:
    part = special.xlogy(y, y) - special.xlogy(y, np.where(y > 0, mu, 1.0))
    if k == 0:
        return float(2 * (part - (y - mu)).sum())
    return float(2 * (part - (y + 1 / k) * (np.log1p(k * y) - np.log1p(k * mu))).sum())


class _Counts:
    """The likelihood of counts. ``k = 0`` is Poisson."""

    def __init__(self, x: Floats, y: Floats, offset: Floats, negative: bool) -> None:
        self.x, self.y, self.offset, self.negative = x, y, offset, negative
        self.k = 0.0
        self.constant = float(special.gammaln(y + 1).sum())
        # How many rows have more than j events. Sums over j replace differences of
        # gamma functions, which are only noise where ``k`` is small.
        self.above = np.cumsum(np.bincount(y.astype(np.intp))[::-1])[::-1][1:]
        self.j = np.arange(len(self.above))

    def value(self, b: Floats) -> float:
        eta = self.x @ b + self.offset
        if eta.max(initial=0.0) > 600:
            return -math.inf
        mu, y, k = np.exp(eta), self.y, self.k
        if k == 0:
            return float((y * eta - mu).sum()) - self.constant
        return (
            float((y * eta - (y + 1 / k) * np.log1p(k * mu)).sum())
            + float(self.above @ np.log1p(k * self.j))
            - self.constant
        )

    def slopes(self, b: Floats) -> tuple[Floats, Floats]:
        mu = np.exp(self.x @ b + self.offset)
        wide = 1 + self.k * mu
        gradient = self.x.T @ ((self.y - mu) / wide)
        weight = mu * (1 + self.k * self.y) / wide**2
        return gradient, (self.x * weight[:, None]).T @ self.x

    def _slope_k(self, b: Floats) -> float:
        """How the likelihood changes with ``r = 1 / k``."""
        mu, y = np.exp(self.x @ b + self.offset), self.y
        r = 1 / self.k
        return float((self.above / (r + self.j)).sum()) + float(
            ((mu - y) / (r + mu) - np.log1p(mu / r)).sum()
        )

    def fit(self, start: Floats, free: Floats) -> tuple[Floats, float, bool]:
        """The best coefficients along ``free``, and with them the best ``k``."""
        self.k = 0.0
        if not len(self.y):
            return start, 0.0, True
        if not start.any() and free.shape == (len(start), len(start)):
            # A first step: the mean rate for everybody.
            rate = math.log(max(self.y.sum(), 0.5) / np.exp(self.offset).sum())
            start = self.x.T @ np.full(len(self.x), rate) / max(len(self.x), 1)
        b, best, ok = newton(start, free, self.value, self.slopes, 200, 5.0)
        if not self.negative:
            return b, best, ok
        mu = np.exp(self.x @ b + self.offset)
        if float(((self.y - mu) ** 2 - self.y).sum()) <= 0:
            return b, best, ok
        place = [b]

        def slope(t: float) -> float:
            self.k = math.exp(t)
            place[0] = newton(place[0], free, self.value, self.slopes, 200, 5.0)[0]
            return self._slope_k(place[0])

        low, high = math.log(1e-7), 0.0
        while slope(high) < 0 and high < 12:
            high += 2
        # More ``k`` is more spread: the slope for ``r`` goes from minus to plus.
        if slope(low) * slope(high) > 0:
            self.k = 0.0
            return b, best, ok
        t = float(optimize.brentq(slope, low, high, xtol=1e-13, rtol=1e-14))
        self.k = math.exp(t)
        b, best, ok = newton(place[0], free, self.value, self.slopes, 200, 5.0)
        return b, best, ok

    def maximise(self, start: Floats, free: Floats) -> tuple[Floats, float]:
        keep = self.k
        b, best, _ = self.fit(start, free)
        self.k = keep
        return b, best

    def covariance(self, b: Floats) -> tuple[Floats, float]:
        """From the observed information of the coefficients and ``k`` together."""
        info = self.slopes(b)[1]
        if self.k == 0:
            return np.linalg.inv(info), NAN
        mu, y, k = np.exp(self.x @ b + self.offset), self.y, self.k
        r = 1 / k
        cross = self.x.T @ (mu * (y - mu) / (1 + k * mu) ** 2)
        curve = (mu / (r * (r + mu)) - (mu - y) / (r + mu) ** 2).sum() - (
            self.above / (r + self.j) ** 2
        ).sum()
        p = len(b)
        whole = np.zeros((p + 1, p + 1))
        whole[:p, :p], whole[:p, p], whole[p, :p] = info, cross, cross
        whole[p, p] = -curve * r**4
        inverse = np.linalg.inv(whole)
        return inverse[:p, :p], math.sqrt(max(float(inverse[p, p]), 0.0))

    def safe(self, b: Floats) -> bool:
        return float((self.x @ b + self.offset).min(initial=0.0)) > -12.0


CATALOGUE = (
    Entry(
        name="Poisson model (rate ratios)",
        question="Which predictors are associated with the rate of events?",
        direct='ts.stat.poisson(events, {"group": arm}, exposure=years)',
        in_table='.add_model("poisson", value="falls", '
        'predictors=["group"], classes=["group"], '
        'reference={"group": "Placebo"}, options={"exposure": "years"})',
        sas="PROC GENMOD; MODEL / DIST=POISSON OFFSET= TYPE3",
        r="glm(family = poisson)",
        words=("rate ratio", "incidence rate", "count", "offset", "overdispersion"),
    ),
    Entry(
        name="Negative binomial model (rate ratios)",
        question="Which predictors are associated with the rate of events, if the "
        "counts vary widely?",
        direct='ts.stat.negative_binomial(events, {"group": arm}, exposure=years)',
        in_table='.add_model("negative binomial", value="falls", '
        'predictors=["group"], classes=["group"], '
        'reference={"group": "Placebo"}, options={"exposure": "years"})',
        sas="PROC GENMOD; MODEL / DIST=NEGBIN OFFSET= TYPE3",
        r="MASS::glm.nb()",
        words=("rate ratio", "exacerbation", "relapse", "overdispersion", "count"),
    ),
)
