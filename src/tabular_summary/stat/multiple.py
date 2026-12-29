"""Many comparisons at once: adjusted p-values, Dunnett and Tukey.

As PROC MULTTEST and the ``ADJUST=`` options of PROC GLM. The formulas are named at
each function.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from typing import Any

import numpy as np
from scipy import optimize, special

from .._errors import InputError, one_of
from ._answer import Answer
from ._catalogue import Entry
from ._input import Floats, confidence_level, numbers
from .numbers import Groups, _Column, read_groups

__all__ = ["adjust_p", "dunnett", "tukey"]

NAN = math.nan


# ---- Adjusted p-values ------------------------------------------------------


def _step_down(p: Floats, factor: Floats) -> Floats:
    out: Floats = np.maximum.accumulate(p * factor)
    return out


def _step_up(p: Floats, factor: Floats) -> Floats:
    out: Floats = np.minimum.accumulate((p * factor)[::-1])[::-1]
    return out


def _hommel(p: Floats) -> Floats:
    """Hommel (1988), in the form of Wright (1992), Biometrics 48, algorithm 2."""
    m = len(p)
    place = np.arange(1, m + 1)
    best = np.full(m, float((m * p / place).min()))
    out = best.copy()
    for size in range(m - 1, 1, -1):
        first = m - size + 1  # the hypotheses first-1 ... m-1 are the size-1 largest
        tail = p[first:]
        least = float((size * tail / np.arange(2, size + 1)).min())
        best[:first] = np.minimum(size * p[:first], least)
        best[first:] = best[first - 1]
        out = np.maximum(out, best)
    return np.maximum(out, p)


_ADJUST: dict[str, Callable[[Floats, Floats, int], Floats]] = {
    "bonferroni": lambda p, place, m: p * m,
    "holm": lambda p, place, m: _step_down(p, m - place + 1),
    "hochberg": lambda p, place, m: _step_up(p, m - place + 1),
    "hommel": lambda p, place, m: _hommel(p),
    "fdr": lambda p, place, m: _step_up(p, m / place),
    "by": lambda p, place, m: _step_up(p, m / place * float((1 / place).sum())),
    "sidak": lambda p, place, m: -np.expm1(m * np.log1p(-np.minimum(p, 1 - 1e-16))),
}


def adjust_p(p_values: Iterable[Any], method: str = "holm") -> list[float]:
    """Adjust the p-values of several tests for multiple comparisons.

    - ``"bonferroni"``, ``"holm"``, ``"hochberg"``, ``"hommel"``, ``"sidak"``: the
      chance of any false finding stays below the limit. Holm needs no assumption and
      is never weaker than Bonferroni.
    - ``"fdr"``: the false discovery rate of Benjamini and Hochberg. ``"by"``:
      the same without an assumption, Benjamini and Yekutieli.

    The answer has the order of the input. A missing p-value stays missing and does not
    count. As PROC MULTTEST and ``p.adjust`` of R.
    """
    one_of(method, _ADJUST, "method")
    p = numbers(p_values, "p_values", keep_missing=True)
    here = ~np.isnan(p)
    used = p[here]
    if ((used < 0) | (used > 1)).any():
        wrong = float(used[(used < 0) | (used > 1)][0])
        raise InputError(f"A p-value lies between 0 and 1. Got {wrong!r}.")
    if len(used):
        order = np.argsort(used, kind="stable")
        place = np.arange(1, len(used) + 1, dtype=np.float64)
        fixed = np.empty(len(used))
        fixed[order] = np.minimum(_ADJUST[method](used[order], place, len(used)), 1.0)
        p[here] = fixed
    return [float(v) for v in p]


# ---- The largest of several t values ----------------------------------------
#
# Both distributions are an average over s, the estimated SD divided by the true one:
#     P(max > c) = integral of f(s) * tail(c * s) ds
# with a tail for known SD that is one more integral over the normal curve. The
# trapezoid rule is used for both. For such smooth functions that die out at both ends
# its error falls faster than any power of the step (Trefethen and Weideman 2014), so
# the numbers are good to about 12 digits up to 100 groups, 8 for 1000.


def _over_sd(tail: Callable[[Floats], Floats], df: float) -> float:
    """The average of ``tail(s)``, with ``df * s**2`` chi-square."""
    if math.isinf(df):
        return float(tail(np.ones(1))[0])
    # On w = log(s) the density is smooth, also for df = 1.
    width = 1 / math.sqrt(2 * df)
    top = math.log(df / 2) * df / 2 - math.lgamma(df / 2) + math.log(2)

    def log_density(w: Floats) -> Floats:
        out: Floats = top + df * w - df / 2 * np.exp(2 * w)
        return out

    step = width / 10
    # Below: the density falls as exp(df * w). Above: much faster.
    low = -(45 + max(0.0, top)) / df if df < 40 else -12 * width
    w = np.arange(low, 9 * width + 0.5, step)
    density = log_density(w)
    w = w[density > -60]
    return min(1.0, float((np.exp(log_density(w)) * tail(np.exp(w))).sum() * step))


def largest_t_tail(t: float, df: float, loadings: Sequence[float]) -> float:
    """P(the largest of several |t| is above ``t``), two-sided.

    The t values share one estimate of the SD, and their correlation is the product of
    two loadings, ``loadings[i] * loadings[j]``: the case of several groups against one
    control. With one loading it is the usual t distribution. Dunnett (1955); ``PROBMC``
    of SAS with ``"DUNNETT2"``.
    """
    if math.isnan(t) or math.isnan(df):
        return NAN
    if t <= 0:
        return 1.0
    share = np.asarray(loadings, dtype=np.float64)
    rest = np.sqrt(1 - share**2)
    slope = share / rest
    step = 0.25 / math.sqrt(1 + float((slope**2).max(initial=0.0)))
    z = np.arange(-13.0, 13.0 + step, step)
    weight = np.exp(-z * z / 2) / math.sqrt(2 * math.pi) * step

    def tail(s: Floats) -> Floats:
        inside = np.zeros((len(s), len(z)))
        for a, r in zip(slope, rest, strict=True):
            edge = (t * s / r)[:, None]
            outside = special.ndtr(a * z - edge) + special.ndtr(-a * z - edge)
            # Sums of logs keep small tails exact.
            inside += np.log1p(-np.minimum(outside, 1.0 - 1e-16))
        out: Floats = -(np.expm1(inside) * weight).sum(axis=1)
        return out

    return _over_sd(tail, df)


def range_tail(q: float, count: int, df: float) -> float:
    """P(the studentized range of ``count`` means is above ``q``).

    ``PROBMC`` of SAS with ``"RANGE"``, ``ptukey`` of R.
    """
    if math.isnan(q) or math.isnan(df):
        return NAN
    if q <= 0:
        return 1.0
    step = 0.125
    z = np.arange(-9.5, 9.5 + step, step)
    weight = count * np.exp(-z * z / 2) / math.sqrt(2 * math.pi) * step
    below = special.ndtr(z)

    def tail(s: Floats) -> Floats:
        # The largest of the means is z. All others lie in (z - q * s, z).
        far = special.ndtr(z - q * s[:, None])
        with np.errstate(divide="ignore"):
            gone = -np.expm1((count - 1) * np.log1p(-np.minimum(far / below, 1.0)))
        out: Floats = (weight * below ** (count - 1) * gone).sum(axis=1)
        return out

    return _over_sd(tail, df)


def _critical(tail: Callable[[float], float], confidence: float) -> float:
    """The point with ``1 - confidence`` above it."""
    high = 4.0
    while tail(high) > 1 - confidence:
        high *= 2
        if high > 1e8:
            return NAN
    return float(
        optimize.brentq(
            lambda c: tail(c) - (1 - confidence), 1e-6, high, xtol=1e-10, rtol=1e-12
        )
    )


def largest_t_critical(
    confidence: float, df: float, loadings: Sequence[float]
) -> float:
    """The factor of the standard error for simultaneous Dunnett intervals."""
    return _critical(lambda t: largest_t_tail(t, df, loadings), confidence)


def range_critical(confidence: float, count: int, df: float) -> float:
    """The critical value of the studentized range."""
    return _critical(lambda q: range_tail(q, count, df), confidence)


# ---- Several groups ---------------------------------------------------------


def _pooled(columns: Sequence[_Column]) -> tuple[float, float]:
    """The common variance and its degrees of freedom."""
    used = [c for c in columns if c.n]
    df = sum(c.n for c in used) - len(used)
    squares = sum(c.squares for c in used)
    if df <= 0 or squares <= 0:
        return NAN, df if df > 0 else NAN
    return squares / df, df


def _comparison(
    a: _Column, b: _Column, variance: float, df: float, factor: float,
    level: float, tail: Callable[[float], float], names: tuple[Any, Any], text: str,
) -> Answer:  # fmt: skip
    t = p = low = high = error = NAN
    difference = a.mean - b.mean
    if a.n and b.n and not math.isnan(variance):
        error = math.sqrt(variance * (1 / a.n + 1 / b.n))
        t = difference / error
        p = tail(abs(t))
        low, high = difference - factor * error, difference + factor * error
    return Answer(
        "mean difference", difference, error, low, high, level, text, t, df=df,
        p_value=p, method=f"{text} test", n=a.n + b.n,
        more={"group": names[0], "reference": names[1], "factor": factor},
    )  # fmt: skip


def dunnett(groups: Groups, control: Any, confidence: float = 0.95) -> list[Answer]:
    """Compare every group with one control group (Dunnett).

    The p-values and intervals are adjusted for all comparisons together.

    ``dunnett({"Placebo": [...], "Low": [...], "High": [...]}, "Placebo")`` gives low
    minus placebo and high minus placebo. ``more`` holds the names. All groups share
    one variance: ``MEANS / DUNNETT`` or ``LSMEANS / ADJUST=DUNNETT`` of PROC GLM. The
    groups may differ in size. For groups without names ``control`` is a place, 0 for
    the first.
    """
    level = confidence_level(confidence)
    names, values = read_groups(groups)
    if control not in names:
        listed = ", ".join(map(repr, names))
        raise InputError(f"control= must be one of {listed}, not {control!r}.")
    columns = [_Column.of(v) for v in values]
    at = names.index(control)
    base = columns[at]
    variance, df = _pooled(columns)
    loadings = [
        math.sqrt(c.n / (c.n + base.n))
        for i, c in enumerate(columns)
        if i != at and c.n and base.n
    ]
    factor = NAN
    if loadings and not math.isnan(variance):
        factor = largest_t_critical(level, df, loadings)
    return [
        _comparison(
            c, base, variance, df, factor, level,
            lambda t: largest_t_tail(t, df, loadings), (name, control), "Dunnett",
        )
        for i, (name, c) in enumerate(zip(names, columns, strict=True))
        if i != at
    ]  # fmt: skip


def tukey(groups: Groups, confidence: float = 0.95) -> list[Answer]:
    """Compare all pairs of groups (Tukey).

    The p-values and intervals are adjusted for all comparisons together.

    First minus second, in the order of the groups. ``more`` holds the names. Tukey's
    studentized range, for groups of different size in the form of Kramer:
    ``MEANS / TUKEY`` or ``LSMEANS / ADJUST=TUKEY`` of PROC GLM.
    """
    level = confidence_level(confidence)
    names, values = read_groups(groups)
    columns = [_Column.of(v) for v in values]
    variance, df = _pooled(columns)
    count = sum(c.n > 0 for c in columns)
    factor = NAN
    if count > 1 and not math.isnan(variance):
        factor = range_critical(level, count, df) / math.sqrt(2)
    return [
        _comparison(
            columns[i], columns[j], variance, df, factor, level,
            lambda t: range_tail(t * math.sqrt(2), count, df),
            (names[i], names[j]), "Tukey",
        )
        for i in range(len(names))
        for j in range(i + 1, len(names))
    ]  # fmt: skip


# ---- Catalogue --------------------------------------------------------------

CATALOGUE: tuple[Entry, ...] = (
    Entry("Adjusted p-values", "What are the p-values worth, when there are many?",
          'ts.stat.adjust_p([0.01, 0.03, 0.2], "holm")',
          '.p_values(correct_for="holm", family="rows")',
          "PROC MULTTEST INPVALUES=", "p.adjust",
          ("Bonferroni", "Holm", "Hochberg", "Hommel", "false discovery rate", "FDR",
           "Benjamini", "Sidak", "multiplicity")),
    Entry("Dunnett test", "Which doses differ from placebo?",
          'ts.stat.dunnett(groups, "Placebo")', '.p_values(correct_for="dunnett")',
          "PROC GLM MEANS / DUNNETT", "multcomp::glht",
          ("control", "many to one", "multiplicity")),
    Entry("Tukey test", "Which groups differ from each other?",
          "ts.stat.tukey(groups)", '.p_values(correct_for="tukey")',
          "PROC GLM MEANS / TUKEY",
          "TukeyHSD", ("HSD", "Tukey-Kramer", "studentized range", "all pairs")),
)  # fmt: skip
