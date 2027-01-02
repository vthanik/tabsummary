"""Proportions: how many of how many. One group, two groups, whole tables, pairs.

Two groups are given as ``f([28, 12], denominator=[75, 75])``: 28 of 75 in the first
group, 12 of 75 in the second. A result is always the first against the second.

Formulas: SAS/STAT 15.4, "The FREQ Procedure", Statistical Computations, and
the papers named at each function.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import exp, inf, isnan, log, nan, sqrt
from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import stats
from scipy.optimize import brentq
from scipy.special import betainc, betaincinv, chdtrc, gammaln, ndtr, ndtri, xlogy

from .._errors import InputError, one_of
from ._answer import Answer
from ._catalogue import Entry
from ._input import Floats, confidence_level, counts, numbers

__all__ = [
    "barnard",
    "beta_posterior",
    "binomial_test",
    "boschloo",
    "bowker",
    "chi_square",
    "cochran_armitage",
    "cochran_q",
    "fisher",
    "frequencies",
    "goodness_of_fit",
    "mcnemar",
    "number_needed",
    "odds_ratio",
    "proportion",
    "risk_difference",
    "risk_ratio",
]

Limits = tuple[float, float]
Side = str

_TOL = 1e-7
"""Two probabilities closer than this (relative) are equal, as in R and SAS."""


# ---- small tools ---------------------------------------------------------


def _z(confidence: float) -> float:
    return float(-ndtri((1 - confidence) / 2))


def _two_sided(z: float) -> float:
    return float(2 * ndtr(-abs(z)))


def _chi_p(statistic: float, df: float) -> float:
    return float(chdtrc(df, statistic)) if df > 0 else nan


def _root(f: Callable[[float], float], low: float, high: float) -> float:
    """Where ``f`` crosses 0. The end where it stays if it never does."""
    a, b = f(low), f(high)
    if a == 0 or isnan(a):
        return low
    if b == 0 or isnan(b) or (a > 0) == (b > 0):
        return high
    return float(brentq(f, low, high, xtol=1e-13, rtol=1e-14, maxiter=300))


def _table(table: Any, denominator: Any = None) -> Floats:
    """A checked table of counts, one row for each group."""
    if denominator is not None:
        x, n = counts(table, denominator)
        return np.column_stack([x, n - x])
    try:
        out = np.asarray(table, dtype=np.float64)
    except (TypeError, ValueError):
        raise InputError(
            "The table holds something that is not a number, or its rows have "
            "different lengths. Write [[28, 47], [12, 63]]."
        ) from None
    if out.ndim != 2:
        raise InputError("The table needs rows and columns: [[28, 47], [12, 63]].")
    if not np.isfinite(out).all() or (out < 0).any() or (out % 1 != 0).any():
        raise InputError("The table must hold counts: whole numbers, 0 or more.")
    return out


def _square(table: Any, size: int | None = None) -> Floats:
    out = _table(table)
    if out.shape[0] != out.shape[1] or (size and out.shape[0] != size):
        need = f"{size} rows and {size} columns" if size else "as many rows as columns"
        raise InputError(
            f"The table needs {need}, the same categories in both. "
            f"It has {out.shape[0]} rows and {out.shape[1]} columns."
        )
    return out


def _two(events: Any, denominator: Any) -> tuple[float, float, float, float]:
    x, n = counts(events, denominator)
    if len(x) != 2:
        raise InputError(
            f"Two groups are needed: [28, 12], denominator=[75, 75]. Got {len(x)}."
        )
    return float(x[0]), float(n[0]), float(x[1]), float(n[1])


def _share(x: float, n: float) -> float:
    return x / n if n else nan


# ---- one share -----------------------------------------------------------


def _wilson(x: float, n: float, z: float, correct: bool = False) -> Limits:
    """Wilson 1927; corrected: Newcombe 1998, Stat Med 17:857, method 4."""
    if n == 0:
        return nan, nan
    p, q, zz = x / n, 1 - x / n, z * z
    if correct:
        low = 2 * x + zz - 1 - z * sqrt(max(zz - 2 - 1 / n + 4 * p * (n * q + 1), 0))
        high = 2 * x + zz + 1 + z * sqrt(max(zz + 2 - 1 / n + 4 * p * (n * q - 1), 0))
        low, high = low / (2 * (n + zz)), high / (2 * (n + zz))
    else:
        middle, half = x + zz / 2, z * sqrt(n * p * q + zz / 4)
        low, high = (middle - half) / (n + zz), (middle + half) / (n + zz)
    return 0.0 if x == 0 else max(low, 0.0), 1.0 if x == n else min(high, 1.0)


def _clopper_pearson(x: float, n: float, z: float) -> Limits:
    a = float(ndtr(-z))
    low = 0.0 if x == 0 else float(betaincinv(x, n - x + 1, a))
    high = 1.0 if x == n else float(betaincinv(x + 1, n - x, 1 - a))
    return low, high


def _jeffreys(x: float, n: float, z: float) -> Limits:
    a = float(ndtr(-z))
    low = 0.0 if x == 0 else float(betaincinv(x + 0.5, n - x + 0.5, a))
    high = 1.0 if x == n else float(betaincinv(x + 0.5, n - x + 0.5, 1 - a))
    return low, high


def _agresti_coull(x: float, n: float, z: float) -> Limits:
    m = n + z * z
    p = (x + z * z / 2) / m
    half = z * sqrt(p * (1 - p) / m)
    return max(p - half, 0.0), min(p + half, 1.0)


def _wald(x: float, n: float, z: float, correct: bool = False) -> Limits:
    p = x / n
    if not correct and p in (0, 1):
        return nan, nan
    half = z * sqrt(p * (1 - p) / n) + (0.5 / n if correct else 0)
    return max(p - half, 0.0), min(p + half, 1.0)


def _mid_p(x: float, n: float, z: float) -> Limits:
    a = float(ndtr(-z))
    law = stats.binom

    def above(p: float) -> float:
        return float(law.sf(x, n, p) + law.pmf(x, n, p) / 2) - a

    def below(p: float) -> float:
        return float(law.cdf(x - 1, n, p) + law.pmf(x, n, p) / 2) - a

    low = 0.0 if x == 0 else _root(above, 0.0, x / n)
    high = 1.0 if x == n else _root(below, x / n, 1.0)
    return low, high


def _blaker_low(x: float, n: float, z: float) -> float:
    """The smallest proportion that the test of Blaker accepts.

    Between two jumps of the other tail the acceptability falls first and rises
    then, and at each jump it is above alpha. So the limit is in the piece that
    starts at the Clopper-Pearson limit, or at its end. No search on a grid.
    """
    if x == 0:
        return 0.0
    alpha, law = 2 * float(ndtr(-z)), stats.binom
    start = _clopper_pearson(x, n, z)[0]
    tail = float(law.sf(x - 1, n, start))
    k = np.arange(-1, x)
    d = int(k[law.cdf(k, n, start) <= tail * (1 + 1e-12)][-1])

    def jump(p: float) -> float:
        return float(law.cdf(d + 1, n, p) - law.sf(x - 1, n, p))

    def accepted(p: float) -> float:
        return float(law.sf(x - 1, n, p) + law.cdf(d, n, p)) - alpha

    # Beyond d = x - 1 there is no other tail: everything is accepted.
    end = _root(jump, start, 1.0) if d + 1 < x else x / n
    return _root(accepted, start, end) if accepted(end) > 0 else end


def _blaker(x: float, n: float, z: float) -> Limits:
    return _blaker_low(x, n, z), 1 - _blaker_low(n - x, n, z)


SHARE_INTERVALS: dict[str, tuple[str, Callable[[float, float, float], Limits]]] = {
    "wilson": ("Wilson", _wilson),
    "wilson corrected": (
        "Wilson with continuity correction",
        lambda x, n, z: _wilson(x, n, z, True),
    ),
    "exact": ("Clopper-Pearson", _clopper_pearson),
    "jeffreys": ("Jeffreys", _jeffreys),
    "agresti-coull": ("Agresti-Coull", _agresti_coull),
    "wald": ("Wald", _wald),
    "wald corrected": (
        "Wald with continuity correction",
        lambda x, n, z: _wald(x, n, z, True),
    ),
    "mid-p": ("exact with mid-p", _mid_p),
    "blaker": ("Blaker", _blaker),
}


def proportion(
    events: float, denominator: float, method: str = "wilson", confidence: float = 0.95
) -> Answer:
    """Calculate a proportion with its confidence interval.

    For example ``proportion(28, 75)``.

    ``method`` with the option of SAS ``BINOMIAL`` that gives the same. The first is the
    default:

    - ``"wilson"`` (``CL=WILSON``): all proportions that a score test does not reject.
      Close to its level also in small groups and near 0% and 100%.
    - ``"wilson corrected"`` (``CL=WILSON(CORRECT)``): with continuity correction,
      wider.
    - ``"exact"`` (``CL=EXACT``): Clopper-Pearson. Never holds the true proportion less
      often than ``confidence`` says, so it is often wider than needed.
    - ``"mid-p"`` (``CL=MIDP``): as ``"exact"``, but the observed count is counted half.
      Narrower.
    - ``"blaker"`` (``CL=BLAKER``): exact too, and never wider than ``"exact"``.
    - ``"jeffreys"`` (``CL=JEFFREYS``): the interval of a Bayes posterior with the prior
      (0.5, 0.5).
    - ``"agresti-coull"`` (``CL=AC``): the Wald formula around the center of the Wilson
      interval. Never narrower than ``"wilson"``.
    - ``"wald"`` (``CL=WALD``): the proportion plus and minus 1.96 standard errors. For
      large groups only.
    - ``"wald corrected"`` (``CL=WALD(CORRECT)``): the same, wider by half a subject at
      each end.

    How often does a 95% interval hold the true proportion in groups of 20? On average
    over all proportions from 2% to 98%: ``"wilson"`` 95%, ``"exact"`` 98%, ``"wald"``
    87%.

    With no event, or with an event in everybody, ``"wald"`` has no interval: the limits
    are ``nan``, and the note says so. ``"wald corrected"`` is then far too narrow. All
    other methods work.
    """
    name, interval = SHARE_INTERVALS[one_of(method, SHARE_INTERVALS, "method")]
    level = confidence_level(confidence)
    xs, ns = counts(events, denominator)
    if len(xs) != 1:
        raise InputError("proportion() takes one group: proportion(28, 75).")
    x, n = float(xs[0]), float(ns[0])
    base = Answer(
        "proportion",
        nan,
        nan,
        nan,
        nan,
        level,
        name,
        n=int(n),
        more={"events": int(x)},
    )
    if n == 0:
        return base.with_(note="The group has no subjects.")
    p = x / n
    low, high = interval(x, n, _z(level))
    note = None
    if isnan(low):
        note = (
            "None or all of the subjects have the event: the Wald interval has no "
            'width. Use method="wilson".'
        )
    return base.with_(
        estimate=p,
        std_error=sqrt(p * (1 - p) / n),
        conf_low=low,
        conf_high=high,
        note=note,
    )


def beta_posterior(
    events: float,
    denominator: float,
    prior: Sequence[float] = (1, 1),
    above: float | Sequence[float] | None = None,
    confidence: float = 0.95,
) -> Answer:
    """Calculate what is known of a proportion after the study (Bayes, beta prior).

    ``beta_posterior(7, 20, prior=(1, 1), above=0.3)``: 7 of 20 subjects responded.
    How probable is it that the true proportion is above 0.3?

    ``prior`` holds two numbers above 0. They count as events and as subjects without
    the event that were seen before the study. ``(1, 1)`` takes all proportions as
    equally likely, ``(0.5, 0.5)`` is the prior of Jeffreys, and ``(3, 7)`` counts like
    3 events in 10 earlier subjects. The posterior is a beta distribution with
    ``prior[0] + events`` and ``prior[1] + denominator - events``.

    The estimate is the mean of the posterior and ``std_error`` its standard deviation.
    The interval is the credible interval with the same probability on both sides.
    ``above=`` is one proportion, or several: ``above=[0.2, 0.3]``. The probabilities
    are in the note and, with all digits, in ``more["above"]``. ``more["median"]`` is
    the median of the posterior.
    """
    level = confidence_level(confidence)
    xs, ns = counts(events, denominator)
    if len(xs) != 1:
        raise InputError("beta_posterior() takes one group: beta_posterior(7, 20).")
    if (
        not _all_numbers(prior)
        or len(prior) != 2
        or not all(0 < v < inf for v in prior)
    ):
        raise InputError(f"prior= needs two numbers above 0: (1, 1), not {prior!r}.")
    limits = [] if above is None else [above] if np.isscalar(above) else above
    if (above is not None and not _all_numbers(limits)) or not all(
        0 <= v <= 1 for v in limits
    ):
        raise InputError(
            f"above= is a proportion such as 0.3, or a list of them, not {above!r}."
        )
    a, b = float(prior[0] + xs[0]), float(prior[1] + ns[0] - xs[0])
    tail = (1 - level) / 2
    chance = {v: float(betainc(b, a, 1 - v)) for v in limits}
    said = "; ".join(f"above {v:g}: {p:.4f}" for v, p in chance.items())
    return Answer(
        "posterior mean of the proportion",
        a / (a + b),
        sqrt(a * b / (a + b + 1)) / (a + b),
        float(betaincinv(a, b, tail)),
        float(betaincinv(a, b, 1 - tail)),
        level,
        f"credible interval, beta prior ({prior[0]:g}, {prior[1]:g})",
        n=int(ns[0]),
        note=f"Probability that the proportion is {said}." if chance else None,
        more={
            "events": int(xs[0]),
            "median": float(betaincinv(a, b, 0.5)),
            "above": chance,
            "posterior": (a, b),
        },
    )


def _all_numbers(values: Any) -> bool:
    """At least one number, and nothing else."""
    if isinstance(values, str) or not isinstance(values, Sequence | np.ndarray):
        return False
    good = (int, float, np.number)
    return bool(len(values)) and all(
        isinstance(v, good) and not isinstance(v, bool) for v in values
    )


_ONE_SIDED = ("two-sided", "greater", "less")
_BINOMIAL = {
    "exact": "Exact binomial test",
    "exact by likelihood": "Exact binomial test, summing the less likely results",
    "mid-p": "Binomial test with mid-p",
    "normal": "Z test of a proportion",
    "normal corrected": "Z test of a proportion with continuity correction",
}


def frequencies(events: ArrayLike, denominator: ArrayLike | None = None) -> Answer:
    """Calculate percentages and cumulative percentages of counts.

    Cumulative numbers are added up from the first to the last.

    ``frequencies([1861, 1405, 1791])``. ``denominator`` is 100%, the sum of the counts
    if you write nothing. ``more`` holds ``"n"``, ``"percent"``, ``"cumulative n"`` and
    ``"cumulative percent"``, each a list. A cumulative percent is the sum of the counts
    divided once, so the last one is 100 and not a sum of rounded numbers.
    """
    x = numbers(events, "events")
    whole = (
        float(x.sum())
        if denominator is None
        else float(numbers([denominator], "denominator")[0])
    )
    if (x < 0).any() or (x % 1 != 0).any() or x.sum() > whole or whole % 1 != 0:
        raise InputError(
            "frequencies() needs whole numbers, 0 or more, that are together not more "
            f"than denominator=. Got {x.tolist()} out of {whole:g}."
        )
    so_far = np.cumsum(x)
    return Answer(
        "frequencies",
        n=int(whole),
        more={
            "n": [int(v) for v in x],
            "percent": [100 * float(v) / whole if whole else nan for v in x],
            "cumulative n": [int(v) for v in so_far],
            "cumulative percent": [
                100 * float(v) / whole if whole else nan for v in so_far
            ],
        },
    )


def binomial_test(
    events: float,
    denominator: float,
    p: float = 0.5,
    method: str = "exact",
    alternative: str = "two-sided",
    confidence: float = 0.95,
) -> Answer:
    """Compare a proportion with a fixed value.

    For example ``binomial_test(28, 75, p=0.25)``.

    ``method`` is the way to the p-value:

    - ``"exact"`` (SAS: ``EXACT BINOMIAL``): twice the smaller tail. The default.
    - ``"exact by likelihood"`` (R: ``binom.test``): adds up all results that are not
      more likely than yours. One-sided it is the same as ``"exact"``.
    - ``"mid-p"``: as ``"exact"``, but your result is counted half. Never larger.
    - ``"normal"`` (SAS: ``BINOMIAL``): z test, for large groups.
    - ``"normal corrected"`` (SAS: ``BINOMIAL(CORRECT)``): z test with continuity
      correction. Larger than ``"normal"``.

    The interval is Clopper-Pearson for the first three methods and Wilson for the other
    two. It has two sides for every ``alternative``.
    """
    one_of(method, _BINOMIAL, "method")
    one_of(alternative, _ONE_SIDED, "alternative")
    if isinstance(p, bool) or not 0 < p < 1:
        raise InputError(
            f"p= is a proportion between 0 and 1, such as 0.25, not {p!r}."
        )
    way = "wilson" if method.startswith("normal") else "exact"
    out = proportion(events, denominator, way, confidence)
    out = out.with_(method=_BINOMIAL[method], more={**out.more, "null proportion": p})
    if not out.n:
        return out.with_(p_value=nan)
    n, x = out.n, out.more["events"]
    if method.startswith("normal"):
        gap = x / n - p
        if method == "normal corrected":
            gap -= 0.5 / n if gap > 0 else -0.5 / n
        z = gap / sqrt(p * (1 - p) / n)
        above, below = float(ndtr(-z)), float(ndtr(z))
        return out.with_(statistic=z, p_value=_pick(above, below, alternative))
    law = stats.binom(n, p)
    half = float(law.pmf(x)) / 2 if method == "mid-p" else 0.0
    above, below = float(law.sf(x - 1)) - half, float(law.cdf(x)) - half
    if method == "exact by likelihood" and alternative == "two-sided":
        every = law.pmf(np.arange(n + 1))
        p = float(every[every <= law.pmf(x) * (1 + _TOL)].sum())
        return out.with_(p_value=min(p, 1.0))
    return out.with_(p_value=_pick(above, below, alternative))


def _pick(above: float, below: float, alternative: str) -> float:
    if alternative == "two-sided":
        return min(1.0, 2 * min(above, below))
    return above if alternative == "greater" else below


def goodness_of_fit(
    events: ArrayLike, shares: ArrayLike | None = None, method: str = "pearson"
) -> Answer:
    """Compare counts with fixed proportions.

    For example ``goodness_of_fit([20, 30, 50], [.25, .25, .5])``.

    Without ``shares`` every category is expected to be equal. Percentages work as well:
    ``[25, 25, 50]``. The proportions must add up to 1 or to 100. SAS:
    ``TABLES / CHISQ TESTP=(...)``.

    ``method``: ``"pearson"``, the default, compares the counts with those that are
    expected. ``"likelihood ratio"`` compares the likelihoods.
    """
    one_of(method, ("pearson", "likelihood ratio"), "method")
    x = numbers(events, "events")
    if (x < 0).any() or (x % 1 != 0).any():
        raise InputError("events must be counts: whole numbers, 0 or more.")
    p = np.ones(len(x)) if shares is None else numbers(shares, "shares")
    if len(p) != len(x):
        raise InputError(f"There are {len(x)} counts and {len(p)} proportions.")
    if (p <= 0).any():
        raise InputError("Every proportion must be above 0.")
    if shares is not None and min(abs(p.sum() - 1), abs(p.sum() - 100)) > 1e-6:
        raise InputError(
            f"The proportions must add up to 1 or to 100, not {p.sum():g}."
        )
    n, df = float(x.sum()), len(x) - 1
    if n == 0 or df < 1:
        return Answer("goodness of fit", statistic=nan, df=df, p_value=nan, n=int(n))
    e = n * p / p.sum()
    if method == "pearson":
        value = float(((x - e) ** 2 / e).sum())
        name = "Chi-square goodness-of-fit test"
    else:
        value = float(2 * xlogy(x, x / e).sum())
        name = "Likelihood ratio goodness-of-fit test"
    return Answer(
        "goodness of fit",
        statistic=value,
        df=df,
        p_value=_chi_p(value, df),
        method=name,
        n=int(n),
        note=_few(e),
        more={"expected": e},
    )


# ---- tables --------------------------------------------------------------


def _few(expected: Floats) -> str | None:
    share = float((expected < 5).mean())
    if share <= 0.2:
        return None
    return (
        f"{100 * share:.0f}% of the cells have an expected count below 5; an exact "
        "test may be more appropriate."
    )


_CHI = {
    "pearson": "Chi-square test",
    "corrected": "Chi-square test with continuity correction",
    "likelihood ratio": "Likelihood ratio chi-square test",
}


def chi_square(
    table: ArrayLike, denominator: ArrayLike | None = None, method: str = "pearson"
) -> Answer:
    """Compare the proportions of several groups with a chi-square test.

    For example ``chi_square([[28, 47], [12, 63]])``.

    One row for each group, one column for each answer, any size. For yes and no
    you can write ``chi_square([28, 12], denominator=[75, 75])``.

    SAS ``TABLES / CHISQ`` prints all three tests:

    - ``"pearson"``: observed against expected counts. The default; in R
      ``chisq.test(correct=FALSE)``.
    - ``"corrected"``: with continuity correction, only for 2 by 2 tables. A larger
      p-value. It is the default of R ``chisq.test`` for 2 by 2 tables.
    - ``"likelihood ratio"``: for yes and no, it is the likelihood ratio test of the
      group in a logistic model.

    Empty rows and columns are left out, as in SAS. ``more["expected"]`` holds the
    expected counts. If some are small, ``fisher`` calculates the p-value without an
    approximation.
    """
    one_of(method, _CHI, "method")
    full = _table(table, denominator)
    if method == "corrected" and full.shape != (2, 2):
        raise InputError(
            'The continuity correction exists only for 2 by 2. Use method="pearson".'
        )
    t = full[full.sum(1) > 0][:, full.sum(0) > 0]
    n = float(t.sum())
    df = (t.shape[0] - 1) * (t.shape[1] - 1)
    base = Answer(
        "association", statistic=nan, p_value=nan, method=_CHI[method], n=int(n)
    )
    if n == 0 or df == 0:
        return base.with_(note="Not estimable: only one group or one category.")
    e = np.outer(t.sum(1), t.sum(0)) / n
    if method == "likelihood ratio":
        value = float(2 * xlogy(t, t / e).sum())
    else:
        gap = np.abs(t - e)
        if method == "corrected":
            gap = np.maximum(gap - 0.5, 0)
        value = float((gap**2 / e).sum())
    return base.with_(
        statistic=value,
        df=df,
        p_value=_chi_p(value, df),
        note=_few(e),
        more={"expected": e},
    )


def fisher(
    table: ArrayLike, denominator: ArrayLike | None = None, limit: int = 30_000_000
) -> Answer:
    """Compare proportions with Fisher's exact test, for tables of any size.

    ``fisher([[3, 9], [8, 2]])`` or ``fisher([3, 8], denominator=[12, 10])``. Two-sided:
    the chance of all tables that are not more likely than yours, as SAS
    (``EXACT FISHER``) and R do. For 2 by 2 ``more`` holds ``"greater"`` and
    ``"less"``, the one-sided p-values for the first group.

    Larger tables are counted exactly (no random numbers), row by row, joining all ways
    that lead to the same place (idea: Mehta and Patel 1983, JASA 78:427). ``limit``
    stops a table that takes too long. The default is about ten seconds, and
    ``limit=300_000_000`` about ten times as long.
    """
    full = _table(table, denominator)
    t = full[full.sum(1) > 0][:, full.sum(0) > 0]
    n = int(t.sum())
    base = Answer("association", p_value=nan, method="Fisher exact test", n=n)
    if t.size == 0 or 1 in t.shape:
        return base.with_(note="Not estimable: only one group or one category.")
    stopped = ""
    try:
        p, at = _exact_table(t, limit)
    except InputError as error:
        stopped = str(error)
    if stopped:  # a new error: the first one holds all the tables made so far
        raise InputError(stopped)
    more: dict[str, Any] = {"table_probability": at}
    if full.shape == (2, 2):
        law = stats.hypergeom(n, t[0].sum(), t[:, 0].sum())
        more["greater"] = float(law.sf(t[0, 0] - 1))
        more["less"] = float(law.cdf(t[0, 0]))
    return base.with_(p_value=p, more=more)


def _too_large(what: str, instead: str) -> InputError:
    return InputError(f"{what} is too large for these counts. {instead}")


def _splits(
    rest: NDArray[np.int64], c: int, more_work: Callable[[int], None]
) -> NDArray[np.int64]:
    """Every way to take ``c`` from the rows, each at most empty."""
    behind = rest[::-1].cumsum()[::-1]
    left = np.array([c])
    taken = np.zeros((1, 0), dtype=np.int64)
    for i in range(len(rest) - 1):
        low = np.maximum(left - behind[i + 1], 0)
        ways = np.minimum(rest[i], left) - low + 1
        more_work(int(ways.sum()))
        again = np.repeat(np.arange(len(left)), ways)
        first = np.repeat(np.cumsum(ways) - ways, ways)
        value = np.arange(len(again)) - first + low[again]
        left = left[again] - value
        taken = np.column_stack([taken[again], value])
    return np.column_stack([taken, left])


def _bounds(rest: NDArray[np.int64], columns: Any, lf: Floats) -> tuple[Floats, ...]:
    """What is known of every way to fill the ``columns`` from the free places.

    The log weight of a way is minus the sum of log(cell!). Given back: a value
    that no way exceeds, one that no way falls below, and the log of the sum of
    all. The first: with any a and b, a weight is the product of (a b)^x / x!
    divided by a^rows b^columns, and each factor is largest at its mode.
    """
    c = np.asarray(columns, float)
    n, r, k = c.sum(), rest.shape[1], len(c)
    a = np.log(rest + k / 2) - log(n + r * k / 2)
    b = np.log(c + r / 2)
    mean = a[:, :, None] + b
    mode = np.minimum(np.floor(np.exp(mean)), n).astype(np.int64)
    top = (mode * mean - lf[mode]).sum((1, 2)) - (rest * a).sum(1) - (c * b).sum()
    by_row, by_column = lf[rest].sum(1), lf[c.astype(np.int64)].sum()
    low = np.maximum(-by_row, -by_column)
    return top, low, lf[int(n)] - by_row - by_column


def _exact_table(table: Floats, limit: int) -> tuple[float, float]:
    """Chance of the tables that are not more likely, and of this table.

    A table is filled column by column, small columns first. What matters for
    the rest are the free places of each row, in any order: that is a "place".
    For each place all different log weights up to there are kept, with how
    often they occur. As soon as it is sure that all ways from there count, or
    none, they are added at once or dropped. The last two columns are read from
    a sorted sum.
    """
    t = (table if table.shape[0] <= table.shape[1] else table.T).astype(np.int64)
    rows, columns = t.sum(1), np.sort(t.sum(0))
    lf = gammaln(np.arange(int(rows.sum()) + 1) + 1.0)
    total = lf[-1] - lf[rows].sum() - lf[columns].sum()
    seen = float(-lf[t].sum())
    edge = seen + _TOL
    base = float(rows.max() + 1)
    if base ** (len(rows) - 1) > 4e18:
        raise _too_large("Fisher's exact test", "Use chi_square() instead.")
    radix = np.int64(base) ** np.arange(len(rows) - 1)
    work, chance = 0, 0.0

    def more_work(steps: int) -> None:
        nonlocal work
        work += steps
        if work > limit:
            raise _too_large("Fisher's exact test", "Use chi_square() instead.")

    places = np.sort(rows)[None, :]
    past = [(np.zeros(1), np.ones(1))]
    for i, c in enumerate(columns[:-2]):
        found: list[tuple[Any, Floats, Floats]] = []
        waiting = 0
        for place, (value, often) in zip(places, past, strict=True):
            took = _splits(place, int(c), more_work)
            child = np.sort(place - took, axis=1)
            step = -lf[took].sum(1)
            top, low, every = _bounds(child, columns[i + 1 :], lf)
            first = np.searchsorted(value, edge - step - top - 1e-9)
            last = np.searchsorted(value, edge - step - low + 1e-9)
            last = np.maximum(first, last)
            sums = np.concatenate([[0.0], np.cumsum(often * np.exp(value - value[-1]))])
            chance += float(
                (sums[first] * np.exp(value[-1] + step + every - total)).sum()
            )
            many = last - first
            more_work(int(many.sum()))
            key, block = child[:, :-1] @ radix, np.cumsum(many) // 2_000_000
            for j in np.unique(block[many > 0]):
                part = np.flatnonzero((block == j) & (many > 0))
                m = many[part]
                way = np.repeat(part, m)
                old = np.arange(len(way)) + np.repeat(first[part] - np.cumsum(m) + m, m)
                found.append(_merge(key[way], value[old] + step[way], often[old]))
                waiting += len(found[-1][0])
                if waiting > 5_000_000:
                    found = [_merge(*map(np.concatenate, zip(*found, strict=True)))]
                    waiting = len(found[0][0])
                    if waiting > 4_000_000:
                        more_work(limit)
        if not found:
            break
        key, value, often = _merge(*map(np.concatenate, zip(*found, strict=True)))
        keys, start = np.unique(key, return_index=True)
        head = keys[:, None] // radix % np.int64(base)
        rest = int(columns[i + 1 :].sum()) - head.sum(1)
        places = np.column_stack([head, rest])
        past = list(
            zip(np.split(value, start[1:]), np.split(often, start[1:]), strict=True)
        )

    else:
        chance += _last_two(places, past, int(columns[-2]), edge, total, lf, more_work)
    return min(chance, 1.0), exp(seen - total)


def _last_two(
    places: NDArray[np.int64],
    past: list[tuple[Floats, Floats]],
    c: int,
    edge: float,
    total: float,
    lf: Floats,
    more_work: Callable[[int], None],
) -> float:
    chance = 0.0
    for place, (value, often) in zip(places, past, strict=True):
        took = _splits(place, c, more_work)
        ends = np.sort(-lf[took].sum(1) - lf[place - took].sum(1))
        sums = np.concatenate([[0.0], np.cumsum(np.exp(ends - ends[-1]))])
        upto = np.searchsorted(ends, edge - value, side="right")
        chance += float((often * np.exp(value + ends[-1] - total) * sums[upto]).sum())
    return chance


def _merge(at: Any, value: Floats, often: Floats) -> tuple[Any, Floats, Floats]:
    """Join equal values at the same place. The result is sorted by place."""
    if len(at) == 0:
        return at, value, often
    order = np.lexsort((value, at))
    at, value, often = at[order], value[order], often[order]
    new = np.ones(len(at), bool)
    new[1:] = (at[1:] != at[:-1]) | (value[1:] - value[:-1] > 1e-11)
    return at[new], value[new], np.add.reduceat(often, np.flatnonzero(new))


# ---- two groups: difference ----------------------------------------------


def _difference_fit(
    p1: Floats, n1: Floats, p2: Floats, n2: Floats, d: float
) -> tuple[Floats, Floats]:
    """The most likely proportions if their difference is ``d``.

    Farrington and Manning 1990, Stat Med 9:1447.
    """
    t = n2 / n1
    a = 1 + t
    b = -(1 + t + p1 + t * p2 + d * (t + 2))
    c = d * d + d * (2 * p1 + t + 1) + p1 + t * p2
    e = -p1 * d * (1 + d)
    v = (b / (3 * a)) ** 3 - b * c / (6 * a * a) + e / (2 * a)
    u = np.sqrt(np.maximum((b / (3 * a)) ** 2 - c / (3 * a), 0))
    u = np.where(v < 0, -u, u)
    with np.errstate(divide="ignore", invalid="ignore"):
        turn = np.where(np.abs(u) > 1e-9, v / u**3, 0.0)
    w = (np.pi + np.arccos(np.clip(turn, -1, 1))) / 3
    q1 = np.clip(2 * u * np.cos(w) - b / (3 * a), max(0.0, d), min(1.0, 1 + d))
    return q1, np.clip(q1 - d, 0.0, 1.0)


def _score_variance(
    p1: Floats, n1: Floats, p2: Floats, n2: Floats, d: float, correct: bool
) -> Floats:
    """Variance of a difference if it is ``d``; ``correct`` is n / (n - 1)."""
    q1, q2 = _difference_fit(p1, n1, p2, n2, d)
    var = q1 * (1 - q1) / n1 + q2 * (1 - q2) / n2
    if correct:
        var = var * (n1 + n2) / (n1 + n2 - 1)
    return np.asarray(np.maximum(var, 0))


def _difference_score(
    x1: Any, n1: Any, x2: Any, n2: Any, d: float, correct: bool
) -> Floats:
    """Score statistic of a difference; above 0 if the seen one is above ``d``."""
    x1, n1, x2, n2 = (np.asarray(v, float) for v in (x1, n1, x2, n2))
    p1, p2 = x1 / n1, x2 / n2
    var = _score_variance(p1, n1, p2, n2, d, correct)
    gap = p1 - p2 - d
    gap = np.where(np.abs(gap) < 1e-14, 0.0, gap)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(gap == 0, 0.0, gap / np.sqrt(var))
    return np.asarray(out, float)


@dataclass(frozen=True, slots=True)
class _Difference:
    """A difference of two proportions, by one method."""

    x1: float
    n1: float
    x2: float
    n2: float
    method: str

    @property
    def d(self) -> float:
        return self.x1 / self.n1 - self.x2 / self.n2

    def _normal(self) -> tuple[float, float, float]:
        """Middle, standard error and correction of the simple methods."""
        x1, n1, x2, n2 = self.x1, self.n1, self.x2, self.n2
        c = 0.0
        if self.method == "agresti-caffo":
            x1, n1, x2, n2 = x1 + 1, n1 + 2, x2 + 1, n2 + 2
        p1, p2 = x1 / n1, x2 / n2
        m1, m2 = n1, n2
        if self.method == "hauck-anderson":
            m1, m2, c = n1 - 1, n2 - 1, 0.5 / min(n1, n2)
        if self.method == "wald corrected":
            c = (1 / n1 + 1 / n2) / 2
        if min(m1, m2) <= 0:
            return p1 - p2, nan, c
        return p1 - p2, sqrt(p1 * (1 - p1) / m1 + p2 * (1 - p2) / m2), c

    def interval(self, z: float) -> Limits:
        x1, n1, x2, n2 = self.x1, self.n1, self.x2, self.n2
        if self.method.startswith("newcombe"):
            # Newcombe 1998, Stat Med 17:873, methods 10 and 11.
            fix = self.method == "newcombe corrected"
            (l1, u1), (l2, u2) = _wilson(x1, n1, z, fix), _wilson(x2, n2, z, fix)
            p1, p2 = x1 / n1, x2 / n2
            low = self.d - sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
            return low, self.d + sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
        if self.method in ("miettinen-nurminen", "mee"):
            return (
                _root(lambda d: self.score(d) - z, -1.0, self.d),
                _root(lambda d: self.score(d) + z, self.d, 1.0),
            )
        if self.method.startswith("exact"):
            a = float(ndtr(-z))
            plain = self.method == "exact plain"
            return (
                _exact_low(x1, n1, x2, n2, a, plain),
                -_exact_low(x2, n2, x1, n1, a, plain),
            )
        middle, se, c = self._normal()
        if isnan(se) or se + c == 0:
            return nan, nan
        return max(middle - c - z * se, -1.0), min(middle + c + z * se, 1.0)

    def score(self, d: float) -> float:
        fix = self.method != "mee"
        return float(_difference_score(self.x1, self.n1, self.x2, self.n2, d, fix))

    def against(self, d: float) -> float:
        """The z of a test against ``d``; above 0 if the difference is larger."""
        if self.method in ("miettinen-nurminen", "mee"):
            return self.score(d)
        if self.method.startswith("newcombe"):
            return _z_of_limit(self.interval, d)
        middle, se, c = self._normal()
        gap = middle - d
        gap -= c if gap > 0 else -c
        return gap / se if se > 0 else nan

    def above(self, d: float) -> float:
        """One-sided p-value of "the difference is not above d"."""
        if self.method.startswith("exact"):
            plain = self.method == "exact plain"
            return _exact_above(self.x1, self.n1, self.x2, self.n2, d, plain)
        return float(ndtr(-self.against(d)))

    def swapped(self) -> _Difference:
        return _Difference(self.x2, self.n2, self.x1, self.n1, self.method)


_DIFFERENCE = {
    "newcombe": "Newcombe",
    "newcombe corrected": "Newcombe with continuity correction",
    "miettinen-nurminen": "Miettinen-Nurminen",
    "mee": "Miettinen-Nurminen-Mee",
    "wald": "Wald",
    "wald corrected": "Wald with continuity correction",
    "agresti-caffo": "Agresti-Caffo",
    "hauck-anderson": "Hauck-Anderson",
    "exact": "exact unconditional, score statistic",
    "exact plain": "exact unconditional, plain difference",
}
_WITH_TEST = {
    "miettinen-nurminen": "Miettinen-Nurminen score test",
    "mee": "Farrington-Manning score test",
    "wald": "Wald test",
    "wald corrected": "Wald test with continuity correction",
    "hauck-anderson": "Hauck-Anderson test",
}


def risk_difference(
    events: ArrayLike,
    denominator: ArrayLike,
    method: str = "newcombe",
    confidence: float | None = None,
    *,
    not_worse_by: float | None = None,
    higher_is_better: bool | None = None,
    equal_within: float | Sequence[float] | None = None,
) -> Answer:
    """Calculate the difference of two proportions, first minus second.

    ``risk_difference([28, 12], denominator=[75, 75])`` is 28/75 minus 12/75. The
    result is no percent: 0.213 is 21.3 percentage points.

    ``method``, with the option of SAS ``RISKDIFF`` that gives the same:

    - ``"newcombe"`` (``CL=NEWCOMBE``): made from the Wilson intervals of both groups.
      The default.
    - ``"newcombe corrected"`` (``CL=NEWCOMBE(CORRECT)``): with continuity correction,
      wider.
    - ``"miettinen-nurminen"`` (``CL=MN``): all differences that a score test does not
      reject. With its p-value.
    - ``"mee"`` (``CL=MN(CORRECT=NO)``, ``METHOD=FM`` for tests): the same without the
      factor n / (n - 1). Its p-value is that of the Pearson chi-square test.
    - ``"wald"`` (``CL=WALD``): the difference plus and minus 1.96 standard errors, with
      its p-value. For large groups only.
    - ``"wald corrected"`` (``CL=WALD(CORRECT)``): with continuity correction, wider.
    - ``"agresti-caffo"`` (``CL=AC``): Wald after one more subject with and one without
      the event in each group.
    - ``"hauck-anderson"`` (``CL=HA``): Wald with another correction and n - 1 in the
      variance, with its p-value.
    - ``"exact"`` (``EXACT RISKDIFF``, Chan and Zhang 1999): never holds the true
      difference less often than ``confidence`` says. Wide.
    - ``"exact plain"`` (``EXACT RISKDIFF(METHOD=NOSCORE)``, Santner and Snell 1980):
      the same promise, much wider with few events.

    How often does a 95% interval hold the true difference in two groups of 20? On
    average over all pairs of proportions from 2% to 98%: ``"newcombe"``,
    ``"miettinen-nurminen"`` and ``"mee"`` 95%, ``"wald"`` 92%. If nobody or everybody
    has the event in both groups, the Wald and Hauck-Anderson methods have no interval.

    The methods without a p-value need a separate test, such as ``chi_square`` or
    ``fisher``.

    ``not_worse_by=0.1, higher_is_better=True`` asks if the first proportion is higher
    than the second minus 0.1. With ``higher_is_better=False`` it asks if the first is
    lower than the second plus 0.1. The p-value is one-sided: compare it with 0.025,
    which agrees with the 95% interval.

    ``equal_within=0.1``, or ``(-0.1, 0.1)``, asks if the difference is between these
    limits. The p-value is the larger one of two one-sided tests: compare it with 0.05,
    which agrees with the 90% interval that is shown.

    ``more["met"]`` is ``True`` if the interval stays inside the margins. For Newcombe
    the p-value is the one that belongs to the interval; SAS gives only the interval.
    """
    one_of(method, _DIFFERENCE, "method")
    limits = _margins(not_worse_by, higher_is_better, equal_within)
    level = confidence_level(
        (0.90 if equal_within is not None else 0.95)
        if confidence is None
        else confidence
    )
    x1, n1, x2, n2 = _two(events, denominator)
    p1, p2 = _share(x1, n1), _share(x2, n2)
    out = Answer(
        "risk difference",
        p1 - p2,
        nan,
        nan,
        nan,
        level,
        _DIFFERENCE[method],
        n=int(n1 + n2),
        more={"first": p1, "second": p2},
    )
    if n1 == 0 or n2 == 0:
        return out.with_(note="Not estimable: one group has no subjects.")
    how = _Difference(x1, n1, x2, n2, method)
    if method.startswith("exact") and (n1 + 1) * (n2 + 1) > 250_000:
        raise _too_large("The exact method", 'Use method="miettinen-nurminen".')
    low, high = how.interval(_z(level))
    se = sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    note = None
    if se == 0 and method in ("wald", "wald corrected", "hauck-anderson"):
        note = (
            "In both groups, none or all of the subjects have the event, so the "
            'variance is 0. Use method="newcombe" or "miettinen-nurminen".'
        )
    out = out.with_(std_error=se, conf_low=low, conf_high=high, note=note)
    if limits is not None:
        name = _WITH_TEST.get(method, _DIFFERENCE[method])
        below = how.swapped()
        return _margin_test(out, limits, how.above, lambda d: below.above(-d), name)
    if method in _WITH_TEST:
        z = how.against(0.0)
        out = out.with_(
            statistic=z,
            p_value=nan if isnan(z) else _two_sided(z),
            method=_WITH_TEST[method],
        )
    return out


def _margins(
    not_worse_by: float | None,
    higher_is_better: bool | None,
    equal_within: Any,
    shares: bool = True,
) -> Limits | None:
    """The limits that the difference must stay between, or None.

    ``shares=False``: a difference of means, so a margin can be larger than 1.
    """
    most = 1.0 if shares else inf
    if not_worse_by is not None and equal_within is not None:
        raise InputError("Give not_worse_by= or equal_within=, not both.")
    if not_worse_by is None and equal_within is None:
        if higher_is_better is not None:
            raise InputError("higher_is_better= needs not_worse_by=, such as 0.1.")
        return None
    if not_worse_by is not None:
        if not isinstance(higher_is_better, bool):
            good, bad = (
                ("responders", "adverse events") if shares else ("walking", "pain")
            )
            raise InputError(
                f"Say what is good: not_worse_by={not_worse_by!r}, "
                f"higher_is_better=True for {good}, higher_is_better=False for {bad}."
            )
        margin = _margin(not_worse_by, "not_worse_by", most)
        return (-margin, inf) if higher_is_better else (-inf, margin)
    if isinstance(equal_within, int | float):
        margin = _margin(equal_within, "equal_within", most)
        return -margin, margin
    try:
        low, high = (float(v) for v in equal_within)
    except (TypeError, ValueError):
        raise InputError("equal_within= is a pair such as (-0.1, 0.1).") from None
    if not -most < low < high < most:
        what = "a pair of proportions such as (-0.1, 0.1)" if shares else "a pair"
        raise InputError(
            f"equal_within= is {what}, the lower one first. Got {equal_within!r}."
        )
    return low, high


def _margin(value: Any, name: str, most: float) -> float:
    ok = isinstance(value, int | float) and not isinstance(value, bool)
    if ok and 0 < value < most:
        return float(value)
    if most == inf:
        raise InputError(
            f"{name}= is a number above 0, in the unit of the values, not {value!r}."
        )
    raise InputError(
        f"{name}= is a proportion above 0 and below 1: 0.1 for 10 percentage "
        f"points, not {value!r}."
    )


def _margin_test(
    out: Answer,
    limits: Limits,
    above: Callable[[float], float],
    below: Callable[[float], float],
    name: str,
) -> Answer:
    """``above(d)``: the p-value for "larger than d"; ``below(d)``: for "smaller"."""
    low, high = limits
    tests = [above(low)] if low > -inf else []
    if high < inf:
        tests.append(below(high))
    assert out.conf_low is not None and out.conf_high is not None
    met = out.conf_low > low and out.conf_high < high
    if len(tests) == 2:
        what = f"Two one-sided equivalence tests, margins {low:g} and {high:g}"
    else:
        margin = high if low == -inf else -low
        what = f"One-sided non-inferiority test, margin {margin:g}"
    return out.with_(
        p_value=max(tests) if not any(map(isnan, tests)) else nan,
        method=f"{what} ({name})",
        more={**out.more, "margins": limits, "met": met},
    )


def _z_of_limit(interval: Callable[[float], Limits], d: float) -> float:
    """The z that belongs to ``d``: with it as quantile, a limit is at ``d``."""
    low, high = interval(0.0)
    if low > d:
        return _root(lambda z: interval(z)[0] - d, 0.0, 38.0)
    if high < d:
        return -_root(lambda z: d - interval(z)[1], 0.0, 38.0)
    return 0.0 if low == low else nan


# ---- exact, without fixed margins ----------------------------------------


def _largest(f: Callable[[Floats], Floats], low: float, high: float, n: float) -> float:
    """The maximum of a sum of binomial chances over the unknown proportion.

    A dense grid, closer at the ends, then the best places looked at closer.
    """
    if high <= low:
        return float(f(np.array([low]))[0])
    turn = np.linspace(0, np.pi / 2, int(200 + 40 * sqrt(n)))
    grid = low + (high - low) * np.sin(turn) ** 2
    seen = f(grid)
    best = float(seen.max())
    inner = (seen >= np.roll(seen, 1)) & (seen >= np.roll(seen, -1))
    tops = np.flatnonzero(inner | (seen == best))
    for i in tops[np.argsort(-seen[tops])][:3]:
        a, b = grid[max(i - 1, 0)], grid[min(i + 1, len(grid) - 1)]
        for _ in range(5):
            near = np.linspace(a, b, 21)
            here = f(near)
            j = int(here.argmax())
            best = max(best, float(here[j]))
            a, b = near[max(j - 1, 0)], near[min(j + 1, 20)]
    return best


def _region_chance(
    region: NDArray[np.bool_], n1: float, n2: float, d: float
) -> Callable[[Floats], Floats]:
    """Chance of a set of tables, as a function of the second proportion."""
    k1, k2 = np.arange(n1 + 1), np.arange(n2 + 1)
    kept = region.astype(float)

    def chance(p2: Floats) -> Floats:
        p1 = np.clip(p2 + d, 0, 1)
        first = stats.binom.pmf(k1[None, :], n1, p1[:, None])
        second = stats.binom.pmf(k2[None, :], n2, p2[:, None])
        return np.asarray(((first @ kept) * second).sum(1))

    return chance


def _exact_above(
    x1: float, n1: float, x2: float, n2: float, d: float, plain: bool
) -> float:
    """Largest chance of a result as high as this one, if the difference is ``d``."""
    k1, k2 = np.arange(n1 + 1)[:, None], np.arange(n2 + 1)[None, :]
    t = k1 / n1 - k2 / n2 if plain else _difference_score(k1, n1, k2, n2, d, False)
    seen = t[int(x1), int(x2)]
    region = t >= seen - 1e-9 * max(1.0, abs(seen)) if abs(seen) < inf else t >= seen
    f = _region_chance(region, n1, n2, d)
    return min(1.0, _largest(f, max(0.0, -d), min(1.0, 1 - d), n1 + n2))


def _exact_low(
    x1: float, n1: float, x2: float, n2: float, a: float, plain: bool
) -> float:
    """Lower limit: below it, a result as high as this one is too unlikely."""
    low, high = -1.0, x1 / n1 - x2 / n2
    if _exact_above(x1, n1, x2, n2, low, plain) > a:
        return low
    while high - low > 1e-9:
        middle = (low + high) / 2
        if _exact_above(x1, n1, x2, n2, middle, plain) > a:
            high = middle
        else:
            low = middle
    return high


def barnard(events: ArrayLike, denominator: ArrayLike) -> Answer:
    """Compare two proportions with Barnard's exact test.

    It has more power than Fisher's exact test.

    Only the group sizes are fixed. The statistic is the difference divided by
    its pooled standard error; the p-value is the largest one over the unknown
    common proportion. SAS: ``EXACT BARNARD`` (two-sided). R: ``Exact::exact.test``
    with ``method = "z-pooled"``. Suissa and Shuster 1985, JRSS A 148:317.
    """
    x1, n1, x2, n2 = _two(events, denominator)
    out = _unconditional(x1, n1, x2, n2, "Barnard exact test")
    if n1 == 0 or n2 == 0:
        return out
    k1, k2 = np.arange(n1 + 1)[:, None], np.arange(n2 + 1)[None, :]
    p = (k1 + k2) / (n1 + n2)
    se = np.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(se > 0, (k1 / n1 - k2 / n2) / se, 0.0)
    seen = float(t[int(x1), int(x2)])
    f = _region_chance(np.abs(t) >= abs(seen) - 1e-9, n1, n2, 0.0)
    return out.with_(statistic=seen, p_value=min(1.0, _largest(f, 0, 1, n1 + n2)))


def boschloo(events: ArrayLike, denominator: ArrayLike) -> Answer:
    """Compare two proportions with Boschloo's exact test.

    It takes the two-sided p-value of Fisher as its statistic and never gives a
    larger p-value than Fisher. SAS has no option for it.
    R: ``exact2x2::boschloo`` with ``tsmethod = "minlike"``.
    Boschloo 1970, Statistica Neerlandica 24:1.
    """
    x1, n1, x2, n2 = _two(events, denominator)
    out = _unconditional(x1, n1, x2, n2, "Boschloo exact test")
    if n1 == 0 or n2 == 0:
        return out
    p = _all_fisher(int(n1), int(n2))
    seen = float(p[int(x1), int(x2)])
    f = _region_chance(p <= seen * (1 + _TOL), n1, n2, 0.0)
    best = min(1.0, _largest(f, 0, 1, n1 + n2))
    return out.with_(p_value=best, more={**out.more, "fisher_p": seen})


def _unconditional(x1: float, n1: float, x2: float, n2: float, name: str) -> Answer:
    if (n1 + 1) * (n2 + 1) > 1_000_000:
        raise _too_large(name, "Use chi_square() instead.")
    p1, p2 = _share(x1, n1), _share(x2, n2)
    return Answer(
        "risk difference",
        p1 - p2,
        p_value=nan,
        method=name,
        n=int(n1 + n2),
        note="Not estimable: one group has no subjects."
        if n1 == 0 or n2 == 0
        else None,
        more={"first": p1, "second": p2},
    )


def _all_fisher(n1: int, n2: int) -> Floats:
    """The two-sided p-value of Fisher for every table with these group sizes."""
    out = np.ones((n1 + 1, n2 + 1))
    for m in range(n1 + n2 + 1):
        k = np.arange(max(0, m - n2), min(n1, m) + 1)
        chance = stats.hypergeom.pmf(k, n1 + n2, n1, m)
        order = np.sort(chance)
        to = np.searchsorted(order, chance * (1 + _TOL), side="right")
        out[k, m - k] = np.minimum(np.cumsum(order)[to - 1], 1.0)
    return out


# ---- two groups: ratios --------------------------------------------------


def _ratio_score(
    x1: float, n1: float, x2: float, n2: float, r: float, correct: bool
) -> float:
    """Miettinen and Nurminen 1985, Stat Med 4:213; Koopman 1984 without n/(n-1)."""
    n = n1 + n2
    b = r * (n1 + x2) + x1 + n2
    c = x1 + x2
    q2 = 2 * c / (b + sqrt(max(b * b - 4 * n * r * c, 0)))
    q1 = min(r * q2, 1.0)
    var = q1 * (1 - q1) / n1 + r * r * q2 * (1 - q2) / n2
    gap = x1 / n1 - r * x2 / n2
    if correct:
        var *= n / (n - 1)
    if abs(gap) < 1e-15 * max(1.0, r):
        return 0.0
    return gap / sqrt(var) if var > 0 else inf * gap


def _odds_score(x1: float, n1: float, x2: float, n2: float, r: float) -> float:
    n, c = n1 + n2, x1 + x2
    a = n2 * (r - 1)
    b = n1 * r + n2 - c * (r - 1)
    # The stable form of the root of a q^2 + b q - c = 0.
    q2 = 2 * c / (b + sqrt(max(b * b + 4 * a * c, 0)))
    q1 = q2 * r / (1 + q2 * (r - 1))
    var = 1 / _positive(n1 * q1 * (1 - q1)) + 1 / _positive(n2 * q2 * (1 - q2))
    return (x1 - n1 * q1) * sqrt(var * (n - 1) / n)


def _positive(value: float) -> float:
    return max(value, 1e-300)


def _log_scale(score: Callable[[float], float], start: float, z: float) -> float:
    """The ratio at which a falling score reaches ``z``: 0 or ``inf`` if never."""
    step = -1.0 if score(exp(start)) < z else 1.0
    near, far = start, start + step
    while (score(exp(far)) < z) == (step < 0):
        near, far, step = far, far + 2 * step, 2 * step
        if abs(far) > 300:
            return 0.0 if far < 0 else inf
    low, high = min(near, far), max(near, far)
    return exp(brentq(lambda v: score(exp(v)) - z, low, high, xtol=1e-13))


def _ratio_answer(
    measure: str,
    counted: tuple[float, float, float, float],
    estimate: float,
    level: float,
    name: str,
) -> Answer:
    x1, n1, x2, n2 = counted
    more = {"first": _share(x1, n1), "second": _share(x2, n2)}
    return Answer(
        measure,
        estimate,
        None,
        nan,
        nan,
        level,
        name,
        n=int(n1 + n2),
        more=more,
    )


def _open_end(out: Answer, low: float, high: float) -> Answer:
    """No upper limit is ``nan``, with a note."""
    if high < inf:
        return out.with_(conf_low=low, conf_high=high)
    note = "No upper confidence limit, because a count is 0."
    return out.with_(conf_low=low, conf_high=nan, note=out.note or note)


_RATIO = {
    "log": ("log", "Wald test of the log ratio"),
    "miettinen-nurminen": ("Miettinen-Nurminen", "Miettinen-Nurminen score test"),
    "koopman": ("Koopman", "Score test"),
}


def risk_ratio(
    events: ArrayLike,
    denominator: ArrayLike,
    method: str = "log",
    confidence: float = 0.95,
) -> Answer:
    """Calculate the ratio of two proportions, first divided by second.

    ``risk_ratio([28, 12], denominator=[75, 75])`` is 28/75 divided by 12/75.

    ``method``, with the option of SAS ``RELRISK`` that gives the same:

    - ``"log"`` (``CL=WALD``, the default there): from the standard error of the
      logarithm. The default. It has no interval and no p-value if a group has no event.
    - ``"miettinen-nurminen"`` (``CL=SCORE``): all ratios that a score test does not
      reject. Without events in one group it still gives the limit that exists.
    - ``"koopman"`` (``CL=SCORE(CORRECT=NO)``): the same without the factor n / (n - 1),
      a little narrower.

    Without events in the second group ``estimate`` and ``conf_high`` are ``nan``: the
    ratio has no upper limit. ``conf_low`` still has a value with the last two methods,
    and the note says why. ``more["log_std_error"]`` is the standard error of the
    logarithm.
    """
    name, test = _RATIO[one_of(method, _RATIO, "method")]
    level = confidence_level(confidence)
    x1, n1, x2, n2 = counted = _two(events, denominator)
    ratio = (x1 / n1) / (x2 / n2) if n1 and n2 and x2 else nan
    out = _ratio_answer("risk ratio", counted, ratio, level, name)
    if n1 == 0 or n2 == 0:
        return out.with_(note="Not estimable: one group has no subjects.")
    if x1 + x2 == 0:
        return out.with_(note="Not estimable: no events.")
    if method == "log":
        v = 1 / x1 + 1 / x2 - 1 / n1 - 1 / n2 if x1 and x2 else nan
        return _log_interval(out, ratio, v, _z(level), test)
    fix = method == "miettinen-nurminen"

    def score(r: float) -> float:
        return _ratio_score(x1, n1, x2, n2, r, fix)

    z = score(1.0)
    start = log((x1 + 0.5) / (n1 + 0.5) * (n2 + 0.5) / (x2 + 0.5))
    low = _log_scale(score, start, _z(level)) if x1 else 0.0
    high = _log_scale(score, start, -_z(level)) if x2 else inf
    out = out.with_(statistic=z, p_value=_two_sided(z), method=test)
    return _open_end(out, low, high)


def _log_interval(out: Answer, ratio: float, v: float, z: float, test: str) -> Answer:
    if isnan(v) or v <= 0:
        return out.with_(
            note="A count is 0 or all subjects have the event: the log method gives no "
            'interval. Use method="miettinen-nurminen".',
            method=test,
            statistic=nan,
            p_value=nan,
        )
    se = sqrt(v)
    return out.with_(
        conf_low=ratio * exp(-z * se),
        conf_high=ratio * exp(z * se),
        statistic=log(ratio) / se,
        p_value=_two_sided(log(ratio) / se),
        method=test,
        more={**out.more, "log_std_error": se},
    )


@dataclass(frozen=True, slots=True)
class _Conditional:
    """How many events the first group has when all margins are fixed.

    One table, or the sum over several tables with one common odds ratio.
    """

    low: int
    log_weight: Floats

    @classmethod
    def of(cls, tables: Sequence[tuple[float, float, float, float]]) -> _Conditional:
        low, out = 0, np.zeros(1)
        # Close to the common ratio nothing gets lost when chances are joined.
        tilt = _tilt(tables)
        for x1, n1, x2, n2 in tables:
            m = x1 + x2
            k = np.arange(max(0, m - n2), min(n1, m) + 1)
            w = _log_choose(n1, k) + _log_choose(n2, m - k) + tilt * k
            low += int(k[0])
            top = np.convolve(np.exp(out - out.max()), np.exp(w - w.max()))
            with np.errstate(divide="ignore"):
                out = np.log(top)
        k = low + np.arange(len(out))
        return cls(low, out - tilt * k)

    @property
    def k(self) -> NDArray[np.int64]:
        return self.low + np.arange(len(self.log_weight))

    def chances(self, log_ratio: float) -> Floats:
        w = self.log_weight + log_ratio * (self.k - self.low)
        w = np.exp(w - w.max())
        return np.asarray(w / w.sum())

    def tails(self, s: int, log_ratio: float) -> tuple[float, float, float]:
        """Chance of more, of exactly, and of fewer than ``s``."""
        p, i = self.chances(log_ratio), s - self.low
        return float(p[i + 1 :].sum()), float(p[i]), float(p[:i].sum())

    def estimate(self, s: int) -> float:
        if s == self.low:
            return 0.0
        if s == self.low + len(self.log_weight) - 1:
            return inf

        def score(v: float) -> float:
            return s - float((self.k * self.chances(v)).sum())

        return _log_scale(lambda r: score(log(r)), 0.0, 0.0)

    def interval(self, s: int, a: float, part: float) -> Limits:
        """``part`` is how much of the seen table counts: 1 exact, 0.5 mid-p.

        With a table at the end of its range only one limit exists, and SAS
        gives it all of alpha.
        """
        first, last = s == self.low, s == self.low + len(self.log_weight) - 1
        if first or last:
            a *= 2

        def more(r: float) -> float:
            up, at, _ = self.tails(s, log(r))
            return -(up + part * at)

        def less(r: float) -> float:
            _, at, down = self.tails(s, log(r))
            return down + part * at

        low = 0.0 if first else _log_scale(more, 0.0, -a)
        high = inf if last else _log_scale(less, 0.0, a)
        return low, high


def _log_choose(n: float, k: Any) -> Floats:
    return np.asarray(gammaln(n + 1) - gammaln(k + 1) - gammaln(n - k + 1))


def _tilt(tables: Sequence[tuple[float, float, float, float]]) -> float:
    top = sum(x1 * (n2 - x2) / (n1 + n2) for x1, n1, x2, n2 in tables)
    under = sum(x2 * (n1 - x1) / (n1 + n2) for x1, n1, x2, n2 in tables)
    return log((top + 0.01) / (under + 0.01))


_ODDS = {
    "log": ("log", "Wald test of the log odds ratio"),
    "exact": ("exact conditional", "Fisher exact test"),
    "mid-p": ("exact conditional with mid-p", "Fisher exact test with mid-p"),
    "miettinen-nurminen": ("Miettinen-Nurminen", "Miettinen-Nurminen score test"),
}


def odds_ratio(
    events: ArrayLike,
    denominator: ArrayLike,
    method: str = "log",
    confidence: float = 0.95,
) -> Answer:
    """Calculate the odds ratio of two groups, first against second.

    ``odds_ratio([28, 12], denominator=[75, 75])`` is (28/47) divided by (12/63).

    ``method``, with the option of SAS that gives the same:

    - ``"log"`` (``OR(CL=WALD)``, the default there): from the standard error of the
      logarithm. The default. It has no interval and no p-value if a group has no event,
      or only events.
    - ``"miettinen-nurminen"`` (``OR(CL=SCORE)``): all ratios that a score test does not
      reject.
    - ``"exact"`` (``EXACT OR``): never holds the true ratio less often than
      ``confidence`` says. Its p-value is that of ``fisher``.
    - ``"mid-p"`` (``OR(CL=MIDP)``): as ``"exact"``, but the observed table is counted
      half. Narrower.

    Without events in the second group ``estimate`` and ``conf_high`` are ``nan``: the
    ratio has no upper limit. ``conf_low`` still has a value with the last three
    methods, and the note says why.

    The estimate is always the plain odds ratio, as in SAS.
    ``more["conditional_estimate"]`` of ``"exact"`` and ``"mid-p"`` is the one that R
    prints in ``fisher.test``. If a group has no event or only events, one exact limit
    remains. SAS then uses all of alpha for it, R only half; this is as SAS.
    """
    name, test = _ODDS[one_of(method, _ODDS, "method")]
    level = confidence_level(confidence)
    x1, n1, x2, n2 = counted = _two(events, denominator)
    under = (n1 - x1) * x2
    ratio = x1 * (n2 - x2) / under if under else nan
    out = _ratio_answer("odds ratio", counted, ratio, level, name)
    if n1 == 0 or n2 == 0:
        return out.with_(note="Not estimable: one group has no subjects.")
    if x1 + x2 in (0, n1 + n2):
        return out.with_(
            estimate=nan,
            note="In both groups, none or all of the subjects have the event.",
        )
    if method == "log":
        cells = (x1, n1 - x1, x2, n2 - x2)
        v = sum(1 / c for c in cells) if all(cells) else nan
        return _log_interval(out, ratio, v, _z(level), test)
    low_end = x1 == max(0, x1 + x2 - n2)
    high_end = x1 == min(n1, x1 + x2)
    if method == "miettinen-nurminen":

        def score(r: float) -> float:
            return _odds_score(x1, n1, x2, n2, r)

        z = score(1.0)
        out = out.with_(statistic=z, p_value=_two_sided(z), method=test)
        start = log(
            (x1 + 0.5) * (n2 - x2 + 0.5) / (n1 - x1 + 0.5) / (x2 + 0.5),
        )
        low = 0.0 if low_end else _log_scale(score, start, _z(level))
        high = inf if high_end else _log_scale(score, start, -_z(level))
        return _open_end(out, low, high)
    law = _Conditional.of([counted])
    part = 0.5 if method == "mid-p" else 1.0
    low, high = law.interval(int(x1), float(ndtr(-_z(level))), part)
    if method == "exact":
        p = _less_likely(law.chances(0.0), int(x1) - law.low)
    else:
        up, at, down = law.tails(int(x1), 0.0)
        p = min(1.0, 2 * min(up, down) + at)
    more = {**out.more, "conditional_estimate": law.estimate(int(x1))}
    return _open_end(out.with_(p_value=p, method=test, more=more), low, high)


def _less_likely(chances: Floats, i: int) -> float:
    return min(1.0, float(chances[chances <= chances[i] * (1 + _TOL)].sum()))


def number_needed(
    events: ArrayLike,
    denominator: ArrayLike,
    method: str = "newcombe",
    confidence: float = 0.95,
    *,
    higher_is_better: bool = True,
) -> Answer:
    """Calculate the number needed to treat.

    How many subjects must get the first treatment for one more good result?

    ``number_needed([28, 12], denominator=[75, 75])`` is 1 divided by the difference:
    4.69, for a good event. ``higher_is_better=False`` is for bad events. If the
    first group is worse, the measure is "number needed to harm".

    The limits are 1 divided by those of ``risk_difference`` with the same
    ``method``. If the difference can be 0, no single pair of limits exists: they
    are ``nan``, and ``more["benefit"]`` and ``more["harm"]`` hold the two ranges,
    each up to infinity (Altman 1998, BMJ 317:1309).
    """
    if not isinstance(higher_is_better, bool):
        raise InputError("higher_is_better= is True or False.")
    d = risk_difference(events, denominator, method, confidence)
    assert d.estimate is not None and d.conf_low is not None
    assert d.conf_high is not None
    sign = 1 if higher_is_better else -1
    gain = sign * d.estimate
    low, high = sorted((sign * d.conf_low, sign * d.conf_high))
    measure = "number needed to harm" if gain < 0 else "number needed to treat"
    out = d.with_(
        measure=measure,
        estimate=1 / abs(gain) if gain else nan,
        std_error=None,
        conf_low=nan,
        conf_high=nan,
        statistic=None,
        p_value=None,
        method=None,
        conf_method=f"1 / difference, {d.conf_method}",
        more={**d.more, "difference": d.estimate},
    )
    if gain == 0:
        out = out.with_(note="Not estimable: the two percentages are equal.")
    if isnan(low) or isnan(high):
        return out
    if low > 0 or high < 0:
        ends = sorted((1 / abs(low), 1 / abs(high)))
        return out.with_(conf_low=ends[0], conf_high=ends[1])
    benefit = (1 / high, inf) if high > 0 else None
    harm = (1 / -low, inf) if low < 0 else None
    return out.with_(
        note=out.note
        or "The interval of the difference includes 0, so this one includes infinity.",
        more={**out.more, "benefit": benefit, "harm": harm},
    )


# ---- trend and pairs -----------------------------------------------------


def cochran_armitage(
    events: ArrayLike, denominator: ArrayLike, scores: ArrayLike | None = None
) -> Answer:
    """Test for a trend in proportions over ordered groups, such as doses.

    ``cochran_armitage([6, 7, 9, 14, 23], [32, 33, 32, 32, 32])``. ``scores`` are
    the doses; without them 1, 2, 3 and so on. The statistic is above 0 if the
    proportion rises. The p-value is two-sided. SAS: ``TABLES / TREND``; there the
    sign follows the first column. R: ``prop.trend.test`` gives the square.
    """
    x, n = counts(events, denominator)
    s = np.arange(1.0, len(x) + 1) if scores is None else numbers(scores, "scores")
    if len(s) != len(x):
        raise InputError(f"There are {len(x)} groups and {len(s)} scores.")
    total = float(n.sum())
    base = Answer(
        "trend",
        statistic=nan,
        p_value=nan,
        method="Cochran-Armitage trend test",
        n=int(total),
        more={"scores": s},
    )
    if total == 0:
        return base
    p = float(x.sum()) / total
    gap = s - float((n * s).sum()) / total
    var = p * (1 - p) * float((n * gap**2).sum())
    if var <= 0:
        return base.with_(note="Not estimable: only one group or one category.")
    z = float((x * gap).sum()) / sqrt(var)
    return base.with_(statistic=z, p_value=_two_sided(z))


_MCNEMAR = {
    "chi-square": "McNemar test",
    "corrected": "McNemar test with continuity correction",
    "exact": "Exact McNemar test",
}
_PAIRED = {"newcombe": "Newcombe for pairs", "tango": "Tango", "wald": "Wald"}


def mcnemar(
    table: ArrayLike,
    method: str = "chi-square",
    confidence: float = 0.95,
    interval: str = "newcombe",
) -> Answer:
    """Compare a yes-or-no answer at two times in the same subjects (McNemar).

    ``mcnemar([[30, 12], [5, 40]])``: rows are the first time (yes, no), columns
    the second time (yes, no). The estimate is the proportion of yes the first
    time minus the second time. SAS: ``TABLES / AGREE``, ``EXACT MCNEM``.

    ``method`` is the test. It uses only the subjects whose answer changed:

    - ``"chi-square"`` (``AGREE``): the default; in R ``mcnemar.test(correct=FALSE)``.
    - ``"corrected"``: with continuity correction, a larger p-value. The default of R
      ``mcnemar.test``.
    - ``"exact"`` (``EXACT MCNEM``): the binomial test, for few changes. It has no
      ``statistic``.

    ``interval`` is for the difference and does not change the p-value:

    - ``"newcombe"``: made from two Wilson intervals (Newcombe 1998, Stat Med 17:2635,
      method 10). The default.
    - ``"tango"``: all differences that a score test does not reject (Tango 1998, Stat
      Med 17:891).
    - ``"wald"``: plus and minus 1.96 standard errors. It has no interval if no answer
      changed.
    """
    one_of(method, _MCNEMAR, "method")
    one_of(interval, _PAIRED, "interval")
    level = confidence_level(confidence)
    (a, b), (c, d) = _square(table, 2).tolist()
    n = a + b + c + d
    out = Answer(
        "paired risk difference",
        nan,
        nan,
        nan,
        nan,
        level,
        _PAIRED[interval],
        nan if method != "exact" else None,
        1 if method != "exact" else None,
        p_value=nan,
        method=_MCNEMAR[method],
        n=int(n),
    )
    if n == 0:
        return out.with_(note="There are no pairs.")
    gap, changed = (b - c) / n, b + c
    se = sqrt(max(changed - (b - c) ** 2 / n, 0)) / n
    z = _z(level)
    if interval == "newcombe":
        low, high = _newcombe_paired(a, b, c, d, z)
    elif interval == "tango":
        low = _root(lambda v: _tango(b, c, n, v) - z, -1.0, gap)
        high = _root(lambda v: _tango(b, c, n, v) + z, gap, 1.0)
    elif se > 0:
        low, high = max(gap - z * se, -1.0), min(gap + z * se, 1.0)
    else:
        low = high = nan
        out = out.with_(note='The Wald interval has no width. Use "newcombe".')
    more = {"first": (a + b) / n, "second": (a + c) / n}
    out = out.with_(estimate=gap, std_error=se, conf_low=low, conf_high=high, more=more)
    if method == "exact":
        tail = float(stats.binom.cdf(min(b, c), changed, 0.5))
        return out.with_(p_value=min(1.0, 2 * tail))
    if changed == 0:
        return out.with_(note=out.note or "There are no discordant pairs.")
    top = abs(b - c) - (1 if method == "corrected" else 0)
    value = max(top, 0) ** 2 / changed
    return out.with_(statistic=value, p_value=_chi_p(value, 1))


def _newcombe_paired(a: float, b: float, c: float, d: float, z: float) -> Limits:
    n = a + b + c + d
    p1, p2 = (a + b) / n, (a + c) / n
    (l1, u1), (l2, u2) = _wilson(a + b, n, z), _wilson(a + c, n, z)
    under = (a + b) * (c + d) * (a + c) * (b + d)
    top = a * d - b * c
    if top > 0:
        top = max(top - n / 2, 0.0)
    phi = top / sqrt(under) if under else 0.0

    def half(g: float, h: float) -> float:
        return sqrt(max(g * g - 2 * phi * g * h + h * h, 0))

    gap = p1 - p2
    return gap - half(p1 - l1, u2 - p2), gap + half(u1 - p1, p2 - l2)


def _tango(b: float, c: float, n: float, d: float) -> float:
    gap = b - c - n * d
    if abs(gap) < 1e-13 * n:
        return 0.0
    k = -b - c + (2 * n - b + c) * d
    e = -c * d * (1 - d)
    q = (sqrt(max(k * k - 8 * n * e, 0)) - k) / (4 * n)
    var = n * (2 * q + d * (1 - d))
    return gap / sqrt(var) if var > 0 else inf * gap


def bowker(table: ArrayLike) -> Answer:
    """Test a square table of paired answers for symmetry (Bowker).

    Is the table the same on both sides of the diagonal?

    McNemar's test for more than two categories: ``bowker(table)``, rows are the
    first time, columns the second. SAS: ``TABLES / AGREE`` (Bowker's symmetry
    test); as there, pairs of cells that are both 0 still count for the degrees
    of freedom. ``more["df_used"]`` counts without them (``DFSYM=ADJUST``).
    """
    t = _square(table)
    i, j = np.triu_indices(len(t), 1)
    up, down = t[i, j], t[j, i]
    both = up + down
    base = Answer(
        "symmetry",
        statistic=nan,
        df=len(i),
        p_value=nan,
        method="Bowker test of symmetry",
        n=int(t.sum()),
        more={"df_used": int((both > 0).sum())},
    )
    if both.sum() == 0:
        return base.with_(note="There are no discordant pairs.")
    keep = both > 0
    value = float(((up - down)[keep] ** 2 / both[keep]).sum())
    note = None
    if not keep.all():
        gone = int((~keep).sum())
        note = f"{gone} pairs of categories have no subjects."
        if gone == 1:
            note = "1 pair of categories has no subjects."
    return base.with_(statistic=value, p_value=_chi_p(value, len(i)), note=note)


def cochran_q(*conditions: ArrayLike) -> Answer:
    """Compare several yes-or-no answers of the same subjects (Cochran's Q).

    Is the proportion of yes the same under all conditions?

    ``cochran_q(week_4, week_8, week_12)``: a variable of 0 and 1 for each, one row
    for each subject. A subject with a missing value is excluded. With two
    conditions it is McNemar's test. SAS: ``TABLES a*b*c / AGREE``.
    """
    if len(conditions) < 2:
        raise InputError("cochran_q() needs two or more variables of 0 and 1.")
    read = [numbers(c, f"variable {i}", True) for i, c in enumerate(conditions, 1)]
    if len({len(c) for c in read}) != 1:
        raise InputError("Every variable needs one row for each subject.")
    x = np.column_stack(read)
    x = x[~np.isnan(x).any(1)]
    if not np.isin(x, (0, 1)).all():
        raise InputError("cochran_q() takes only 0 (no) and 1 (yes).")
    k = x.shape[1]
    columns, rows, total = x.sum(0), x.sum(1), float(x.sum())
    under = k * total - float((rows**2).sum())
    out = Answer(
        "equal proportions",
        statistic=nan,
        df=k - 1,
        p_value=nan,
        method="Cochran Q test",
        n=len(x),
        more={"shares": columns / len(x) if len(x) else columns * nan},
    )
    if under == 0:
        return out.with_(note="All subjects have the same response each time.")
    value = (k - 1) * (k * float((columns**2).sum()) - total**2) / under
    return out.with_(statistic=value, p_value=_chi_p(value, k - 1))


# ---- catalogue -----------------------------------------------------------

CATALOGUE: tuple[Entry, ...] = (
    Entry(
        "proportion",
        "What is the percentage, with its confidence interval?",
        "ts.stat.proportion(28, 75)",
        '.add_count("sex", stats="% (ci)")',
        "PROC FREQ; TABLES / BINOMIAL(CL=WILSON);",
        "binom.test, prop.test",
        ("percent", "rate", "Wilson", "Clopper-Pearson", "Jeffreys", "Blaker"),
    ),
    Entry(
        "beta_posterior",
        "How probable is it that the percentage is above a value?",
        "ts.stat.beta_posterior(7, 20, prior=(1, 1), above=0.3)",
        "",
        "PROBBETA(), QUANTILE('BETA', )",
        "pbeta, qbeta",
        ("Bayesian", "posterior probability", "credible interval", "beta-binomial"),
    ),
    Entry(
        "frequencies",
        "How often does each category occur, with cumulative counts?",
        "ts.stat.frequencies([1861, 1405, 1791])",
        '.add_count("severity", stats=["n (%)", "cumulative n (cumulative %)"])',
        "PROC FREQ; TABLES status;",
        "table, proportions, cumsum",
        ("cumulative", "frequency", "running total", "one-way table", "cumulative %"),
    ),
    Entry(
        "binomial_test",
        "Does a percentage differ from a fixed value?",
        "ts.stat.binomial_test(28, 75, p=0.25)",
        "",
        "PROC FREQ; TABLES / BINOMIAL(P=0.25); EXACT BINOMIAL;",
        "binom.test",
        ("one sample", "single arm", "response rate"),
    ),
    Entry(
        "goodness_of_fit",
        "Do the counts agree with percentages specified in advance?",
        "ts.stat.goodness_of_fit([20, 30, 50], [0.25, 0.25, 0.5])",
        "",
        "PROC FREQ; TABLES / CHISQ TESTP=(25 25 50);",
        "chisq.test(x, p = )",
        ("multinomial", "one-way chi-square"),
    ),
    Entry(
        "chi_square",
        "Are the percentages equal in all groups?",
        "ts.stat.chi_square([[28, 47], [12, 63]])",
        '.add_comparison("p-value")',
        "PROC FREQ; TABLES / CHISQ;",
        "chisq.test(correct = FALSE)",
        ("Pearson", "Yates", "likelihood ratio", "association", "contingency"),
    ),
    Entry(
        "fisher",
        "Are the percentages equal in all groups, when counts are small?",
        "ts.stat.fisher([[3, 9], [8, 2]])",
        '.add_comparison("p-value", tests="fisher")',
        "PROC FREQ; EXACT FISHER;",
        "fisher.test",
        ("exact test", "Freeman-Halton", "small counts"),
    ),
    Entry(
        "risk_difference",
        "What is the difference between two percentages?",
        "ts.stat.risk_difference([28, 12], denominator=[75, 75])",
        '.add_comparison("difference (ci)", reference="Placebo")',
        "PROC FREQ; TABLES / RISKDIFF(CL=(NEWCOMBE MN));",
        "prop.test, DescTools::BinomDiffCI",
        (
            "difference of proportions",
            "difference of percents",
            "Newcombe",
            "Miettinen-Nurminen",
            "Farrington-Manning",
            "non-inferiority",
            "equivalence",
            "margin",
        ),
    ),
    Entry(
        "risk_ratio",
        "What is the ratio of two percentages?",
        "ts.stat.risk_ratio([28, 12], denominator=[75, 75])",
        '.add_comparison("risk ratio (ci)", reference="Placebo")',
        "PROC FREQ; TABLES / RELRISK;",
        "DescTools::RelRisk",
        ("relative risk", "RR", "Koopman"),
    ),
    Entry(
        "odds_ratio",
        "What is the ratio of the odds in two groups?",
        "ts.stat.odds_ratio([28, 12], denominator=[75, 75])",
        '.add_comparison("odds ratio (ci)", reference="Placebo")',
        "PROC FREQ; TABLES / OR; EXACT OR;",
        "fisher.test, DescTools::OddsRatio",
        ("OR", "Woolf", "conditional"),
    ),
    Entry(
        "number_needed",
        "How many subjects must be treated for one additional favorable outcome?",
        "ts.stat.number_needed([28, 12], denominator=[75, 75])",
        "",
        "1 / the limits of RISKDIFF",
        "",
        ("NNT", "NNH", "number needed to treat", "number needed to harm"),
    ),
    Entry(
        "barnard",
        "Are two percentages equal, exactly and with more power than Fisher?",
        "ts.stat.barnard([7, 2], denominator=[10, 10])",
        "",
        "PROC FREQ; EXACT BARNARD;",
        'Exact::exact.test(method = "z-pooled")',
        ("unconditional", "exact test", "Suissa-Shuster"),
    ),
    Entry(
        "boschloo",
        "Are two percentages equal, exactly and with more power than Fisher?",
        "ts.stat.boschloo([7, 2], denominator=[10, 10])",
        "",
        "",
        "exact2x2::boschloo",
        ("unconditional", "exact test"),
    ),
    Entry(
        "cochran_armitage",
        "Does the percentage increase or decrease with the dose?",
        "ts.stat.cochran_armitage([6, 7, 9], denominator=[32, 33, 32], "
        "scores=[0, 5, 10])",
        '.add_comparison("p-value", tests="trend")',
        "PROC FREQ; TABLES / TREND;",
        "prop.trend.test",
        ("trend", "dose response", "ordered groups"),
    ),
    Entry(
        "mcnemar",
        "Did a binary outcome change within the same subjects?",
        "ts.stat.mcnemar([[30, 12], [5, 40]])",
        "",
        "PROC FREQ; TABLES / AGREE; EXACT MCNEM;",
        "mcnemar.test",
        ("paired", "before and after", "Tango", "matched pairs"),
    ),
    Entry(
        "bowker",
        "Did the categories change more often in one direction than in the other?",
        "ts.stat.bowker(table)",
        "",
        "PROC FREQ; TABLES / AGREE;",
        "mcnemar.test",
        ("symmetry", "paired", "shift table"),
    ),
    Entry(
        "cochran_q",
        "Is the percentage equal at several visits within the same subjects?",
        "ts.stat.cochran_q(week_4, week_8, week_12)",
        "",
        "PROC FREQ; TABLES a*b*c / AGREE;",
        "DescTools::CochranQTest",
        ("repeated", "paired", "matched"),
    ),
)
