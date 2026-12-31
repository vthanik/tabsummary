"""Many comparisons at once: adjusted p-values, Dunnett and Tukey.

As PROC MULTTEST and the ``ADJUST=`` options of PROC GLM. The formulas are named at
each function.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from functools import cache
from string import ascii_letters
from typing import TYPE_CHECKING, Any

import numpy as np
from scipy import optimize, special

from .._errors import InputError, one_of
from ._answer import Answer
from ._catalogue import Entry
from ._input import Floats, confidence_level, numbers
from ._show import Several
from .numbers import Groups, _Column, read_groups

if TYPE_CHECKING:
    from ._fit import Fit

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

    Five methods limit the chance of any false finding:

    - ``"holm"``: step by step, the smallest p-value first. The default. It needs no
      condition and never gives a larger p-value than ``"bonferroni"``.
    - ``"bonferroni"``: each p-value times the number of tests. It needs no condition.
    - ``"hochberg"``: step by step from the largest p-value. Never larger than
      ``"holm"``. For independent or positively dependent tests.
    - ``"hommel"``: never larger than ``"hochberg"``. For independent or positively
      dependent tests.
    - ``"sidak"``: 1 - (1 - p)^m for m tests. Exact for independent tests.

    Two methods limit the expected proportion of false findings among all findings:

    - ``"fdr"``: the false discovery rate of Benjamini and Hochberg.
    - ``"by"``: the same without a condition, Benjamini and Yekutieli. Larger p-values.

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


_MOST = 1_000_000
"""Points times comparisons: about a second."""


def largest_t_tails(
    t_values: Sequence[float], df: float, cov: Floats, own: Floats
) -> list[float]:
    """P(the largest of several |t| is above t), for each of ``t_values``.

    ``cov``: the covariance of the differences from one control, on any scale. For
    unadjusted means their correlation is a product of two loadings, and
    `largest_t_tail` is enough. A covariate adds to it, so here
    ``cov = diag(own) * c + F @ F.T`` with as few columns of ``F`` as it takes. Given
    the values of these factors the differences are independent, and their chances
    multiply. What is left is one integral for each factor, over the normal curve.

    ``own``: any guess of what each difference has for itself, such as 1 / n of its
    group. A good guess gives few factors. The result does not depend on it.

    No random numbers, so the same data always give the same p-value, good to about 8
    decimals. SAS replaces the covariance by one with a single factor (Hsu 1992,
    "Dunnett-Hsu").
    """
    ways = [_factors(cov, d) for d in (np.asarray(own, float), np.diag(cov))]
    slopes, rest = min(ways, key=lambda way: _points(way[0]))
    z, share = _nodes((slopes**2).sum(0), _MOST // len(cov))
    middle = z @ slopes.T

    def tail(c: float) -> float:
        """The same for a known SD."""
        edge = c / rest
        outside = special.ndtr(middle - edge) + special.ndtr(-middle - edge)
        inside = np.log1p(-np.minimum(outside, 1.0 - 1e-16)).sum(axis=1)
        return min(1.0, float(-(np.expm1(inside) * share).sum()))

    if math.isinf(df):
        return [NAN if math.isnan(t) else tail(abs(t)) for t in t_values]
    # The average over s of `_over_sd`. All t share the points log(t * s) = k * step.
    step = 0.9 / math.sqrt(2 * df + 50)
    known = cache(lambda k: tail(math.exp(k * step)))
    top = math.log(df / 2) * df / 2 - math.lgamma(df / 2) + math.log(2)
    low = -(30 + max(0.0, top)) / df if df < 40 else -9 / math.sqrt(2 * df)
    out = []
    for t in map(abs, t_values):
        if math.isnan(t) or t in (0, math.inf):
            out.append({0: 1.0, math.inf: 0.0}.get(t, NAN))
            continue
        high = 7 / math.sqrt(2 * df) + 0.5
        first, last = ((w + math.log(t)) / step for w in (low, high))
        k = np.arange(math.floor(first), math.ceil(last))
        w = k * step - math.log(t)
        height = top + df * w - df / 2 * np.exp(2 * w)
        k, height = k[height > -30], height[height > -30]
        parts = [
            math.exp(h) * known(i) for i, h in zip(k.tolist(), height, strict=True)
        ]
        out.append(min(1.0, math.fsum(parts) * step))
    return out


def _factors(cov: Floats, own: Floats) -> tuple[Floats, Floats]:
    """Slopes on independent normal factors, one column each, and what stays.

    That is the share of the SD of each difference that no factor explains.
    """
    size = np.sqrt(own)
    values, vectors = np.linalg.eigh(cov / np.outer(size, size))
    least = float(values[0])
    if not least > 1e-9 * float(values[-1]):
        raise InputError("Dunnett: one difference is the sum of others.")
    share = np.maximum(values / least - 1, 0.0)
    order = np.argsort(-share)
    order = order[: max(1, int((share > 1e-13).sum()))]
    rest = size * math.sqrt(least) / np.sqrt(np.diag(cov))
    return np.asarray(vectors[:, order] * np.sqrt(share[order])), rest


def _count(size: float) -> tuple[int, int]:
    """How many points one factor needs: trapezoid rule, and Gauss and Hermite.

    ``size``: the sum of its squared slopes. Good to about 1e-10.
    """
    even = 2 * math.ceil(7.5 * math.sqrt(1 + size) / 0.9) + 1
    return even, math.ceil(-23 / math.log(size / (1 + size))) + 1 if size > 1e-10 else 1


def _points(slopes: Floats) -> int:
    return math.prod(min(_count(size)) for size in (slopes**2).sum(0))


def _nodes(sizes: Floats, most: int) -> tuple[Floats, Floats]:
    """Points and weights of independent normal values, one column for each factor."""
    z, weight = np.zeros((1, 0)), np.ones(1)
    for size in sizes:
        even, few = _count(size)
        if even <= few:
            one = np.linspace(-7.5, 7.5, even)
            own = np.exp(-one * one / 2) / math.sqrt(2 * math.pi) * (one[1] - one[0])
        else:
            one, own = np.polynomial.hermite_e.hermegauss(few)
            own = own / math.sqrt(2 * math.pi)
        if z.shape[1] == 0:  # z and -z give the same, so one half is enough
            keep = one > -1e-9
            one, own = one[keep], np.where(one[keep] < 1e-9, 1, 2) * own[keep]
        z = np.column_stack([np.repeat(z, len(one), axis=0), np.tile(one, len(z))])
        weight = np.outer(weight, own).ravel()
        keep = weight > 1e-14
        z, weight = z[keep], weight[keep]
        if len(z) > most:
            raise InputError(
                "The exact p-value of Dunnett takes too long for so many groups with "
                'these covariates. Write correct_for="holm", family="groups".'
            )
    return z, weight


def of_model(
    fit: Fit, of: str, reference: Any, levels: Sequence[Any] | None = None
) -> dict[Any, float]:
    """Dunnett for the adjusted means of a linear model, by level.

    ``levels``: the ones that are compared. Without it all but the reference.
    """
    found = {r.level: r for r in fit.compare_means(of, reference=reference)}
    found = {
        k: r for k, r in found.items()
        if (levels is None or k in levels) and r.statistic == r.statistic
    }  # fmt: skip
    if not found:
        return {}
    design, solution = fit._parts("adjusted means")
    names = list(design.levels[of])

    def mean(level: Any) -> Floats:
        return fit._mean((of,), (names.index(level),), None, None)

    rows = np.array([design.to_basis(mean(k) - mean(reference)) for k in found])
    rows_of = {r.level: r.rows for r in fit.levels if r.column == of}
    own = np.array([1 / rows_of[k] for k in found])
    assert solution.df is not None
    tails = largest_t_tails(
        [r.statistic or 0.0 for r in found.values()], solution.df,
        rows @ solution.cov @ rows.T, own,
    )  # fmt: skip
    return dict(zip(found, tails, strict=True))


def pairs_of_model(
    fit: Fit, of: str, levels: Sequence[Any] | None = None
) -> dict[frozenset[Any], float]:
    """Tukey and Kramer for each pair of adjusted means of a linear model."""
    rows = [
        r for r in fit.compare_means(of)
        if (levels is None or {r.level, r.reference} <= {*levels})
        and r.statistic == r.statistic
    ]  # fmt: skip
    count = len({k for r in rows for k in (r.level, r.reference)})
    return {
        frozenset((r.level, r.reference)): range_tail(
            abs(r.statistic or 0.0) * math.sqrt(2), count, r.df or NAN
        )
        for r in rows
    }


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
    minus placebo and high minus placebo. ``more["group"]`` and ``more["reference"]``
    hold the names. All groups share one variance: ``MEANS / DUNNETT`` or
    ``LSMEANS / ADJUST=DUNNETT`` of PROC GLM. The groups may differ in size. For groups
    without names ``control`` is a place, 0 for the first.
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
    return Several(
        _comparison(
            c, base, variance, df, factor, level,
            lambda t: largest_t_tail(t, df, loadings), (name, control), "Dunnett",
        )
        for i, (name, c) in enumerate(zip(names, columns, strict=True))
        if i != at
    )  # fmt: skip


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
    return Several(
        _comparison(
            columns[i], columns[j], variance, df, factor, level,
            lambda t: range_tail(t * math.sqrt(2), count, df),
            (names[i], names[j]), "Tukey",
        )
        for i in range(len(names))
        for j in range(i + 1, len(names))
    )  # fmt: skip


def pooled_pairs(groups: Groups, how: str) -> list[Answer]:
    """All pairs of groups with one common variance, for letters behind the means.

    ``how``: ``"tukey"``, or a method of `adjust_p` for the p-values of the t tests, as
    ``pairwise.t.test`` of R.
    """
    found = tukey(groups)
    if how == "tukey":
        return found
    alone = [
        NAN if a.statistic is None or a.df is None
        else 2 * float(special.stdtr(a.df, -abs(a.statistic)))
        for a in found
    ]  # fmt: skip
    fixed = adjust_p(alone, how)
    return [a.with_(p_value=p) for a, p in zip(found, fixed, strict=True)]


def shared_letters(
    order: Sequence[str], differ: Iterable[frozenset[str]]
) -> dict[str, str]:
    """Letters for groups: two share one exactly if they do not differ.

    ``order``: the groups, the one with "a" first. ``differ``: the pairs that differ.

    "Insert and absorb" of Piepho (2004), J Comput Graph Stat 13:456. At first one
    letter belongs to all groups. For each pair that differs, a letter that both have is
    replaced by two, each without one of the pair. A letter whose groups all have
    another letter in common is left out.
    """
    sets = [frozenset(order)]
    for pair in differ:
        kept = [one for one in sets if not pair <= one]
        for one in sets:
            for name in pair if pair <= one else ():
                rest = one - {name}
                if not any(rest <= other for other in kept):
                    kept.append(rest)
        sets = kept
    place = {name: i for i, name in enumerate(order)}
    sets.sort(key=lambda one: sorted(place[name] for name in one))
    if len(sets) > len(ascii_letters):
        raise InputError(f"These groups need {len(sets)} letters, too many to read.")
    return {
        name: "".join(
            x for x, one in zip(ascii_letters, sets, strict=False) if name in one
        )
        for name in order
    }


# ---- Catalogue --------------------------------------------------------------

CATALOGUE: tuple[Entry, ...] = (
    Entry("Adjusted p-values",
          "What are the p-values after adjustment for multiple testing?",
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
