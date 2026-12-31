"""Numbers of one column, and tests for means, spread, shape and relation.

The definitions are those of the SAS procedures MEANS, UNIVARIATE, TTEST, GLM and
CORR. Formulas: "Base SAS 9.4 Procedures Guide: Statistical Procedures" and
"SAS/STAT 15.1 User's Guide".
"""

from __future__ import annotations

import math
import re
import warnings
from collections.abc import Callable, Iterable, Mapping, Sequence
from functools import cached_property
from typing import Any

import numpy as np
from numpy.typing import ArrayLike
from scipy import optimize, special, stats

from .._errors import InputError, nearest, one_of
from ._answer import Answer
from ._catalogue import Entry
from ._input import Floats, confidence_level, numbers
from ._show import Named
from .shares import _margin_test, _margins

__all__ = [
    "anova",
    "correlation",
    "cv",
    "describe",
    "effect_size",
    "equal_variances",
    "geometric_cv",
    "geometric_mean",
    "geometric_mean_ci",
    "geometric_mean_ratio",
    "geometric_sd",
    "geometric_se",
    "iqr",
    "kurtosis",
    "largest",
    "mad",
    "mean",
    "mean_ci",
    "median",
    "median_ci",
    "missing",
    "mode",
    "n",
    "normality",
    "q1",
    "q3",
    "quantile",
    "sd",
    "sd_ci",
    "se",
    "skewness",
    "smallest",
    "standardized_difference",
    "standardized_difference_shares",
    "t_test",
    "total",
    "trimmed_mean",
    "value_range",
    "variance",
    "welch_anova",
]

NAN = math.nan
Pair = tuple[float, float]
Groups = Mapping[Any, ArrayLike] | Sequence[ArrayLike]


# ---- One column -------------------------------------------------------------


class _Column:
    """One column. Each number is calculated when it is first asked for."""

    def __init__(self, values: Any, name: str = "x") -> None:
        everything = numbers(values, name, keep_missing=True)
        empty = np.isnan(everything)
        self.missing = int(np.count_nonzero(empty))
        self.x: Floats = everything[~empty] if self.missing else everything
        self.n = len(self.x)

    @classmethod
    def of(cls, clean: Floats) -> _Column:
        """From an array that has no missing values."""
        column = cls.__new__(cls)
        column.x, column.n, column.missing = clean, len(clean), 0
        return column

    @cached_property
    def min(self) -> float:
        return float(self.x.min()) if self.n else NAN

    @cached_property
    def max(self) -> float:
        return float(self.x.max()) if self.n else NAN

    @cached_property
    def constant(self) -> bool:
        """All values equal.

        Asked of the values, because a spread that is only rounding error must not
        become a test.
        """
        return self.n > 0 and self.min == self.max

    @cached_property
    def sum(self) -> float:
        return float(self.x.sum()) if self.n else NAN

    @cached_property
    def mean(self) -> float:
        if not self.n:
            return NAN
        if self.constant:
            return self.min
        first = float(self.x.mean())
        with np.errstate(invalid="ignore"):
            return first + float((self.x - first).mean())

    @cached_property
    def distance(self) -> Floats:
        with np.errstate(invalid="ignore"):
            return self.x - self.mean

    @cached_property
    def squares(self) -> float:
        """Sum of squares around the mean, exactly 0 if all values are equal."""
        if self.constant:
            return 0.0
        d = self.distance
        rest = float(d.sum())
        with np.errstate(over="ignore"):
            return float((d * d).sum()) - rest * rest / self.n if self.n else NAN

    @cached_property
    def variance(self) -> float:
        return self.squares / (self.n - 1) if self.n > 1 else NAN

    @cached_property
    def sd(self) -> float:
        return math.sqrt(self.variance) if self.n > 1 else NAN

    @cached_property
    def se(self) -> float:
        return self.sd / math.sqrt(self.n) if self.n > 1 else NAN

    @cached_property
    def cv(self) -> float:
        return 100 * self.sd / self.mean if self.mean else NAN

    @cached_property
    def sorted(self) -> Floats:
        return np.sort(self.x)

    def quantile(self, p: float) -> float:
        """Rule 5 of SAS. The tolerance is for products such as 0.07 * 100."""
        if not self.n:
            return NAN
        place = self.n * p
        whole = math.floor(place + 1e-9)
        if place - whole > 1e-9:
            return float(self.sorted[whole])
        low = self.sorted[max(whole - 1, 0)]
        return float((low + self.sorted[min(whole, self.n - 1)]) / 2)

    @cached_property
    def median(self) -> float:
        return self.quantile(0.5)

    @cached_property
    def iqr(self) -> float:
        return self.quantile(0.75) - self.quantile(0.25)

    @cached_property
    def range(self) -> float:
        return self.max - self.min

    @cached_property
    def mad(self) -> float:
        return _Column.of(np.abs(self.x - self.median)).median if self.n else NAN

    @cached_property
    def mode(self) -> float:
        if self.n < 2:
            return NAN
        starts = np.flatnonzero(np.r_[True, np.diff(self.sorted) != 0])
        length = np.diff(np.r_[starts, self.n])
        if length.max() == 1:
            return NAN
        return float(self.sorted[starts[int(length.argmax())]])

    def trimmed(self, share: float) -> float:
        cut = math.ceil(self.n * share - 1e-9)
        if self.n - 2 * cut < 1:
            return NAN
        return _Column.of(self.sorted[cut : self.n - cut]).mean

    @cached_property
    def skewness(self) -> float:
        k = self.n
        if k < 3 or self.squares == 0:
            return NAN
        z = self.distance / self.sd
        return float((z * z * z).sum()) * k / ((k - 1) * (k - 2))

    @cached_property
    def kurtosis(self) -> float:
        k = self.n
        if k < 4 or self.squares == 0:
            return NAN
        z = self.distance / self.sd
        z2 = z * z
        fourth = float((z2 * z2).sum()) * k * (k + 1) / ((k - 1) * (k - 2) * (k - 3))
        return fourth - 3 * (k - 1) ** 2 / ((k - 2) * (k - 3))

    @cached_property
    def logs(self) -> _Column:
        """The logarithms, or an empty column if a value is 0 or below."""
        usable = self.n > 0 and self.min > 0
        return _Column.of(np.log(self.x) if usable else self.x[:0])

    @cached_property
    def geometric_mean(self) -> float:
        if self.constant and self.min > 0:
            return self.min
        return _exp(self.logs.mean)

    @cached_property
    def geometric_sd(self) -> float:
        return _exp(self.logs.sd)

    @cached_property
    def geometric_se(self) -> float:
        return self.geometric_mean * self.logs.se

    @cached_property
    def geometric_cv(self) -> float:
        return _cv_of_log_variance(self.logs.variance)

    # Intervals: (low, high)

    def mean_ci(self, confidence: float) -> Pair:
        if self.n < 2 or self.squares == 0:
            return NAN, NAN
        half = _t_quantile(confidence, self.n - 1) * self.se
        return self.mean - half, self.mean + half

    def median_ci(self, confidence: float) -> Pair:
        low, high, _ = _median_ranks(self.n, confidence)
        if not low:
            return NAN, NAN
        return float(self.sorted[low - 1]), float(self.sorted[high - 1])

    def geometric_mean_ci(self, confidence: float) -> Pair:
        low, high = self.logs.mean_ci(confidence)
        return _exp(low), _exp(high)

    def sd_ci(self, confidence: float) -> Pair:
        if self.n < 2 or self.squares == 0:
            return NAN, NAN
        tail = (1 - confidence) / 2
        df = self.n - 1
        return (
            math.sqrt(self.squares / float(special.chdtri(df, tail))),
            math.sqrt(self.squares / float(special.chdtri(df, 1 - tail))),
        )


def _exp(value: float) -> float:
    """Infinite where the number is too large for a computer, instead of an error."""
    return math.inf if value > 709 else math.exp(value)


def _even(values: Floats, size: Floats) -> Floats:
    """The values, all made equal if they differ only by rounding.

    3.3 - 3.0 and 0.6 - 0.3 differ in the last bit. A test would take that for a
    spread, and find a p-value of 0. ``size`` is the size of the numbers that each
    value was calculated from.
    """
    slack = 4 * np.finfo(np.float64).eps * size
    if len(values) and (values - slack).max() <= (values + slack).min():
        return np.full(len(values), values.mean())
    return values


def _cv_of_log_variance(variance: float) -> float:
    if math.isnan(variance):
        return NAN
    return 100 * math.sqrt(math.expm1(variance)) if variance < 700 else NAN


def _t_quantile(confidence: float, df: float) -> float:
    return float(special.stdtrit(df, (1 + confidence) / 2))


def _t_p(t: float, df: float) -> float:
    """Two-sided p-value."""
    # In this order nan stays nan.
    return min(2 * float(special.stdtr(df, -abs(t))), 1.0)


def _median_ranks(count: int, confidence: float) -> tuple[int, int, float]:
    """Ranks of the limits of the median and their coverage, ``CIPCTLDF`` of SAS.

    The shortest distance between two ranks with enough coverage. When two places
    are equally good, the higher one. SAS documents only "symmetric or nearly
    symmetric"; this rule gives the ranks of its printed examples with 75, 100, 500
    and 2568 values. ``(0, 0, nan)`` if even the whole range is not enough.
    """

    def place(width: int) -> tuple[int, int, float]:
        low = (count + 2 - width) // 2
        high = low + width
        inside = special.bdtr(high - 1, count, 0.5) - special.bdtr(low - 1, count, 0.5)
        return low, high, float(inside)

    if count < 2 or place(count - 1)[2] < confidence:
        return 0, 0, NAN
    short, long = 0, count - 1
    while long - short > 1:
        middle = (short + long) // 2
        if place(middle)[2] >= confidence:
            long = middle
        else:
            short = middle
    return place(long)


# ---- Words for tables -------------------------------------------------------

WORDS: dict[str, str] = {
    "n": "n",
    "missing": "Missing",
    "mean": "Mean",
    "sd": "SD",
    "se": "SE",
    "variance": "Variance",
    "sum": "Sum",
    "median": "Median",
    "q1": "Q1",
    "q3": "Q3",
    "iqr": "IQR",
    "min": "Min",
    "max": "Max",
    "range": "Range",
    "cv": "CV %",
    "mad": "MAD",
    "mode": "Mode",
    "trimmed mean": "Trimmed mean",
    "geometric mean": "Geometric mean",
    "geometric sd": "Geometric SD",
    "geometric se": "Geometric SE",
    "geometric cv": "Geometric CV %",
    "skewness": "Skewness",
    "kurtosis": "Kurtosis",
    "p5": "5th percentile",
    "p10": "10th percentile",
    "p90": "90th percentile",
    "p95": "95th percentile",
    "mean ci": "CI of the mean",
    "median ci": "CI of the median",
    "geometric mean ci": "CI of the geometric mean",
    "sd ci": "CI of the SD",
}
"""Every word for a number of one column, and its short label.

Any other percentile works too: ``"p2.5"``, ``"p33"``. See ``label_of``.
"""

_SINGLE: dict[str, Callable[[_Column], float]] = {
    "n": lambda c: c.n,
    "missing": lambda c: c.missing,
    "mean": lambda c: c.mean,
    "sd": lambda c: c.sd,
    "se": lambda c: c.se,
    "variance": lambda c: c.variance,
    "sum": lambda c: c.sum,
    "median": lambda c: c.median,
    "q1": lambda c: c.quantile(0.25),
    "q3": lambda c: c.quantile(0.75),
    "iqr": lambda c: c.iqr,
    "min": lambda c: c.min,
    "max": lambda c: c.max,
    "range": lambda c: c.range,
    "cv": lambda c: c.cv,
    "mad": lambda c: c.mad,
    "mode": lambda c: c.mode,
    "trimmed mean": lambda c: c.trimmed(0.1),
    "geometric mean": lambda c: c.geometric_mean,
    "geometric sd": lambda c: c.geometric_sd,
    "geometric se": lambda c: c.geometric_se,
    "geometric cv": lambda c: c.geometric_cv,
    "skewness": lambda c: c.skewness,
    "kurtosis": lambda c: c.kurtosis,
}
_INTERVAL: dict[str, Callable[[_Column, float], Pair]] = {
    "mean ci": _Column.mean_ci,
    "median ci": _Column.median_ci,
    "geometric mean ci": _Column.geometric_mean_ci,
    "sd ci": _Column.sd_ci,
}


def _percentile(word: str) -> float | None:
    """``"p2.5"`` to 2.5, else ``None``."""
    found = re.fullmatch(r"p(\d+(?:\.\d+)?)", word)
    value = float(found[1]) if found else NAN
    return value if 0 <= value <= 100 else None


def label_of(word: str) -> str:
    """The short label of a word: ``"sd"`` to ``"SD"``.

    Percentiles become ``"2.5th percentile"``.
    """
    if word in WORDS:
        return WORDS[word]
    if _percentile(word) is None:
        raise InputError(_unknown(word))
    text = word[1:]
    last = "" if "." in text or text[-2:] in ("11", "12", "13") else text[-1]
    ending = {"1": "st", "2": "nd", "3": "rd"}.get(last, "th")
    return f"{text}{ending} percentile"


def _unknown(word: object) -> str:
    return f"There is no statistic {word!r}. {nearest(word, WORDS)}"


def calculate(
    x: Any, words: Iterable[str], confidence: float = 0.95
) -> dict[str, float | Pair]:
    """Only the numbers that you name, by their words.

    >>> calculate([1, 2, 3, 4], ["mean", "p25", "mean ci"])
    {'mean': 2.5, 'p25': 1.5, 'mean ci': (0.445..., 4.554...)}

    The words are the keys of ``WORDS``, and any percentile: ``"p2.5"``.
    An interval is a pair, low and high.
    """
    level = confidence_level(confidence)
    if isinstance(words, str):
        words = [words]
    column = _Column(x)
    out: dict[str, float | Pair] = {}
    for word in words:
        if word in _SINGLE:
            out[word] = _SINGLE[word](column)
        elif word in _INTERVAL:
            out[word] = _INTERVAL[word](column, level)
        elif isinstance(word, str) and (percent := _percentile(word)) is not None:
            out[word] = column.quantile(percent / 100)
        else:
            raise InputError(_unknown(word))
    return out


def describe(x: ArrayLike, confidence: float = 0.95) -> dict[str, float | Pair]:
    """Calculate all descriptive statistics of a column.

    The result is a dictionary. Its keys are the lines that it prints, and the same
    words work in ``.stats()``. ``mean ci``, ``median ci``, ``geometric mean ci`` and
    ``sd ci`` are pairs: the lower and the upper limit. ``confidence`` changes only
    these four.
    """
    return Named(calculate(x, WORDS, confidence))


# ---- One function for each number -------------------------------------------


def n(x: ArrayLike) -> float:
    """Count the values that are not missing."""
    return _Column(x).n


def missing(x: ArrayLike) -> float:
    """Count the missing values."""
    return _Column(x).missing


def mean(x: ArrayLike) -> float:
    """Calculate the mean."""
    return _Column(x).mean


def sd(x: ArrayLike) -> float:
    """Calculate the standard deviation.

    The divisor is n - 1.
    """
    return _Column(x).sd


def se(x: ArrayLike) -> float:
    """Calculate the standard error of the mean."""
    return _Column(x).se


def variance(x: ArrayLike) -> float:
    """Calculate the variance.

    The divisor is n - 1.
    """
    return _Column(x).variance


def total(x: ArrayLike) -> float:
    """Calculate the sum.

    ``nan`` for an empty column, as in SAS.
    """
    return _Column(x).sum


def median(x: ArrayLike) -> float:
    """Calculate the median."""
    return _Column(x).median


def quantile(x: ArrayLike, p: float) -> float:
    """Calculate a quantile, the value below which the share ``p`` lies.

    For example ``quantile(x, 0.9)``.

    Rule 5 of SAS (``PCTLDEF=5``), type 2 in R.
    """
    return _Column(x).quantile(_share(p, "p", "0.9"))


def _share(value: Any, name: str, example: str, top: float = 1.0) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, int | float | np.floating | np.integer)
        or not 0 <= value <= top
    ):
        raise InputError(
            f"{name} is a proportion from 0 to {top:g}, not {value!r}. "
            f"Write {name}={example}."
        )
    return float(value)


def q1(x: ArrayLike) -> float:
    """Calculate the first quartile.

    Rule 5 of SAS.
    """
    return _Column(x).quantile(0.25)


def q3(x: ArrayLike) -> float:
    """Calculate the third quartile.

    Rule 5 of SAS.
    """
    return _Column(x).quantile(0.75)


def iqr(x: ArrayLike) -> float:
    """Calculate the interquartile range, the third quartile minus the first."""
    return _Column(x).iqr


def smallest(x: ArrayLike) -> float:
    """Find the smallest value."""
    return _Column(x).min


def largest(x: ArrayLike) -> float:
    """Find the largest value."""
    return _Column(x).max


def value_range(x: ArrayLike) -> float:
    """Calculate the range, the largest value minus the smallest."""
    return _Column(x).range


def cv(x: ArrayLike) -> float:
    """Calculate the coefficient of variation, the SD in percent of the mean.

    ``nan`` if the mean is 0.
    """
    return _Column(x).cv


def mad(x: ArrayLike, scaled: bool = False) -> float:
    """Calculate the median absolute deviation, the median distance from the median.

    This is ``MAD`` of UNIVARIATE ``ROBUSTSCALE``. ``scaled=True`` multiplies it by
    1.4826, so that it estimates the SD: "Estimate of Sigma" in SAS, ``mad()`` in R.
    """
    return _Column(x).mad * (1.4826 if scaled else 1.0)


def mode(x: ArrayLike) -> float:
    """Find the most frequent value.

    The smallest one if there are several, and ``nan`` if no value comes twice, as
    in SAS.
    """
    return _Column(x).mode


def trimmed_mean(x: ArrayLike, proportion: float = 0.1) -> float:
    """Calculate the mean without the smallest and the largest values.

    ``proportion`` is the part that is excluded at each end.

    ``TRIMMED=`` of UNIVARIATE: a part of a value is rounded up, so 10% of 22 values
    cuts 3 at each end. R rounds down.
    """
    return _Column(x).trimmed(_share(proportion, "proportion", "0.1", 0.5))


def skewness(x: ArrayLike) -> float:
    """Calculate the skewness, a measure of how far the shape leans to one side.

    0 is even. As SAS, type 2 in R.
    """
    return _Column(x).skewness


def kurtosis(x: ArrayLike) -> float:
    """Calculate the kurtosis, a measure of how heavy the tails are.

    0 is normal. As SAS, type 2 in R.
    """
    return _Column(x).kurtosis


def geometric_mean(x: ArrayLike) -> float:
    """Calculate the geometric mean.

    The mean on the log scale, transformed back. ``nan`` if a value is 0 or below.
    """
    return _Column(x).geometric_mean


def geometric_sd(x: ArrayLike) -> float:
    """Calculate the geometric standard deviation.

    The SD of the logs, transformed back: a factor, without a unit.
    """
    return _Column(x).geometric_sd


def geometric_se(x: ArrayLike) -> float:
    """Calculate the standard error of the geometric mean.

    It has the unit of the data.

    Geometric mean times the standard error of the logs (delta method). It is what
    ``GMEAN`` of PROC SURVEYMEANS prints and what stands behind "geometric mean (SE)"
    in tables of drug concentrations. The other quantity with this name, a factor,
    is ``math.exp(se(logs))``.
    """
    return _Column(x).geometric_se


def geometric_cv(x: ArrayLike) -> float:
    """Calculate the geometric coefficient of variation in percent.

    For data that follow a normal distribution after taking the logarithm.

    ``100 * sqrt(exp(s**2) - 1)``, with ``s`` the SD of the natural logs.
    """
    return _Column(x).geometric_cv


# ---- Intervals for one column -----------------------------------------------


def mean_ci(x: ArrayLike, confidence: float = 0.95) -> Answer:
    """Calculate the mean with its confidence interval.

    From the t distribution, as ``CLM`` of MEANS.
    """
    level, c = confidence_level(confidence), _Column(x)
    low, high = c.mean_ci(level)
    return Answer(
        "mean", c.mean, c.se, low, high, level, "t",
        df=c.n - 1 if c.n > 1 else NAN, n=c.n,
    )  # fmt: skip


def median_ci(x: ArrayLike, confidence: float = 0.95) -> Answer:
    """Calculate the median with its confidence interval.

    The interval needs no assumption on the shape of the distribution.

    ``CIPCTLDF`` of UNIVARIATE: two of the sorted values. ``more`` holds their ranks
    and the real coverage, which is at least the one asked for. ``nan`` if there are
    too few values: 5 or fewer for 95%.
    """
    level, c = confidence_level(confidence), _Column(x)
    low, high = c.median_ci(level)
    rank_low, rank_high, coverage = _median_ranks(c.n, level)
    note = None
    if c.n and not rank_low:
        note = "Too few values for a confidence interval for the median."
    return Answer(
        "median", c.median, None, low, high, level, "order statistics", n=c.n,
        note=note,
        more={"rank_low": rank_low, "rank_high": rank_high, "coverage": coverage},
    )  # fmt: skip


def geometric_mean_ci(x: ArrayLike, confidence: float = 0.95) -> Answer:
    """Calculate the geometric mean with its confidence interval.

    The interval is a t interval on the log scale.
    """
    level, c = confidence_level(confidence), _Column(x)
    low, high = c.geometric_mean_ci(level)
    return Answer(
        "geometric mean", c.geometric_mean, None, low, high, level,
        "t on the log scale",
        df=c.n - 1 if c.n > 1 else NAN, n=c.n, note=_not_positive(c),
        more={"cv": c.geometric_cv, "se": c.geometric_se},
    )  # fmt: skip


def _not_positive(*columns: _Column) -> str | None:
    if any(c.n and c.min <= 0 for c in columns):
        return "Not estimable: values of 0 or below have no logarithm."
    return None


def sd_ci(x: ArrayLike, confidence: float = 0.95) -> Answer:
    """Calculate the standard deviation with its confidence interval.

    From the chi-square distribution.

    Equal tails: ``CI=EQUAL`` of TTEST, ``CIBASIC`` of UNIVARIATE.
    """
    level, c = confidence_level(confidence), _Column(x)
    low, high = c.sd_ci(level)
    return Answer(
        "standard deviation", c.sd, None, low, high, level, "chi-square",
        df=c.n - 1 if c.n > 1 else NAN, n=c.n,
    )  # fmt: skip


# ---- Means of one and two groups --------------------------------------------


def finite(value: Any, name: str) -> float:
    """One number that the user gives, such as the value to test against."""
    if (
        isinstance(value, bool)
        or not isinstance(value, int | float | np.floating | np.integer)
        or not math.isfinite(value)
    ):
        raise InputError(f"{name}= is a number, not {value!r}.")
    return float(value)


def read_pairs(x: Any, y: Any) -> tuple[Floats, Floats]:
    """Two columns of the same subjects. A pair with a missing value is excluded."""
    a, b = numbers(x, "x", keep_missing=True), numbers(y, "y", keep_missing=True)
    if len(a) != len(b):
        raise InputError(
            f"Paired data need the same subjects in both columns. x has {len(a)} "
            f"values and y has {len(b)}. Write a missing value where one is missing."
        )
    both = ~(np.isnan(a) | np.isnan(b))
    return a[both], b[both]


def t_test(
    x: ArrayLike,
    y: ArrayLike | None = None,
    *,
    paired: bool = False,
    equal_variances: bool = False,
    mean: float = 0.0,
    confidence: float | None = None,
    not_worse_by: float | None = None,
    higher_is_better: bool | None = None,
    equal_within: float | Sequence[float] | None = None,
) -> Answer:
    """Compare two means with a t test.

    Gives the difference, first minus second, with its interval and p-value.

    - ``t_test(high, placebo)``: unequal variances, "Satterthwaite" in PROC TTEST.
      ``equal_variances=True`` gives "Pooled".
    - ``t_test(after, before, paired=True)``: the same subjects twice.
    - ``t_test(x, mean=80)``: one group against a value.

    ``mean=`` is the value to test against, ``H0=`` in SAS. With two columns it is the
    difference to test against.

    ``not_worse_by=5, higher_is_better=True`` asks if the first mean is higher than the
    second minus 5. With ``higher_is_better=False`` it asks if the first is lower than
    the second plus 5. The p-value is one-sided: compare it with 0.025, which agrees
    with the 95% interval.

    ``equal_within=5``, or ``(-5, 5)``, asks if the difference is between these limits.
    The p-value is the larger one of two one-sided tests: compare it with 0.05, which
    agrees with the 90% interval that is shown.

    ``more["met"]`` is ``True`` if the interval stays inside the margins. Both need two
    columns.
    """
    limits = _margins(not_worse_by, higher_is_better, equal_within, shares=False)
    if confidence is None:
        confidence = 0.95 if equal_within is None else 0.90
    level = confidence_level(confidence)
    mean = finite(mean, "mean")
    if limits is not None:
        if y is None or mean != 0:
            raise InputError(
                "not_worse_by= and equal_within= compare two columns: "
                "t_test(new, old, not_worse_by=5, higher_is_better=True)."
            )
        out = t_test(
            x, y, paired=paired, equal_variances=equal_variances, confidence=level
        )
        return margin_of_mean(out, limits)
    if y is None:
        if paired:
            raise InputError("paired=True needs two columns: t_test(after, before).")
        return _one_mean(_Column(x), mean, level, "mean", "One-sample t test")
    if paired:
        a, b = read_pairs(x, y)
        c = _Column.of(_even(a - b, np.maximum(np.abs(a), np.abs(b))))
        return _one_mean(c, mean, level, "mean difference", "Paired t test")
    return _two_means(_Column(x), _Column(y, "y"), equal_variances, mean, level)


def margin_of_mean(out: Answer, limits: tuple[float, float]) -> Answer:
    """The test of a difference of means against margins, instead of against 0."""
    estimate, error, df = out.estimate, out.std_error, out.df
    if estimate is None or not error or not error > 0:
        return out
    freedom = math.inf if df is None else df

    def t(d: float) -> float:
        return (estimate - d) / error

    tested = _margin_test(
        out, limits,
        lambda d: float(stats.t.sf(t(d), freedom)),
        lambda d: float(stats.t.cdf(t(d), freedom)),
        out.method or "t test",
    )  # fmt: skip
    # The statistic of the p-value that is shown.
    against = [t(d) for d in limits if math.isfinite(d)]
    return tested.with_(statistic=min(against, key=abs))


def _one_mean(
    c: _Column, null: float, level: float, measure: str, method: str
) -> Answer:
    low, high = c.mean_ci(level)
    testable = c.n > 1 and c.squares > 0
    t = (c.mean - null) / c.se if testable else NAN
    return Answer(
        measure, c.mean, c.se, low, high, level, "t", t,
        df=c.n - 1 if c.n > 1 else NAN,
        p_value=_t_p(t, c.n - 1) if testable else NAN,
        method=method, n=c.n, more={"sd": c.sd},
    )  # fmt: skip


def _two_means(
    a: _Column, b: _Column, equal: bool, null: float, level: float
) -> Answer:
    left = a.n + b.n - 2
    pooled = NAN
    if a.n and b.n and left > 0:
        pooled = (a.squares + b.squares) / left
    if equal:
        error = pooled * (1 / a.n + 1 / b.n) if a.n and b.n else NAN
        df: float = left if left > 0 else NAN
    elif a.n > 1 and b.n > 1:
        va, vb = a.variance / a.n, b.variance / b.n
        error = va + vb
        # In shares of the sum, because the square of a large variance is too large.
        df = NAN
        if error > 0:
            df = 1 / ((va / error) ** 2 / (a.n - 1) + (vb / error) ** 2 / (b.n - 1))
    else:
        error = df = NAN
    difference = a.mean - b.mean
    low = high = t = p = NAN
    if error > 0:
        root = math.sqrt(error)
        half = _t_quantile(level, df) * root
        low, high = difference - half, difference + half
        t = (difference - null) / root
        p = _t_p(t, df)
    return Answer(
        "mean difference", difference, math.sqrt(error), low, high, level,
        "t, equal variances" if equal else "t, unequal variances", t, df=df, p_value=p,
        method="t test, equal variances" if equal else "Welch t test",
        n=a.n + b.n,
        more={
            "mean_1": a.mean, "mean_2": b.mean, "sd_1": a.sd, "sd_2": b.sd,
            "n_1": a.n, "n_2": b.n, "sd_pooled": math.sqrt(pooled),
        },
    )  # fmt: skip


def geometric_mean_ratio(
    x: ArrayLike,
    y: ArrayLike,
    *,
    paired: bool = False,
    equal_variances: bool = False,
    ratio: float = 1.0,
    confidence: float = 0.95,
) -> Answer:
    """Compare two geometric means by their ratio, first divided by second.

    A t test on the logs, taken back: ``DIST=LOGNORMAL`` of PROC TTEST. For
    bioequivalence write ``confidence=0.90``. ``ratio=`` is the value to test against.
    """
    level = confidence_level(confidence)
    if not isinstance(ratio, int | float) or not ratio > 0:
        raise InputError(f"ratio= is a number above 0, not {ratio!r}.")
    if paired:
        one, two = map(_Column.of, read_pairs(x, y))
    else:
        one, two = _Column(x), _Column(y, "y")
    note = _not_positive(one, two)
    if paired:
        # The logs of both columns are empty if one of them has a value of 0.
        size = min(one.logs.n, two.logs.n)
        u, v = one.logs.x[:size], two.logs.x[:size]
        logs = _Column.of(_even(u - v, 1 + np.maximum(np.abs(u), np.abs(v))))
        a = _one_mean(
            logs, math.log(ratio), level, "", "Paired t test on the log scale"
        )
    else:
        a = _two_means(one.logs, two.logs, equal_variances, math.log(ratio), level)
        kind = "t test on the log scale, equal variances" if equal_variances else None
        a = a.with_(method=kind or "Welch t test on the log scale")
    more: dict[str, Any] = {
        "geometric_mean_1": one.geometric_mean,
        "geometric_mean_2": two.geometric_mean,
        "log_se": a.std_error,
    }
    if paired:
        more["cv"] = _cv_of_log_variance(a.more["sd"] ** 2)
    assert a.estimate is not None and a.conf_low is not None
    assert a.conf_high is not None
    return a.with_(
        measure="geometric mean ratio", estimate=_exp(a.estimate), std_error=None,
        conf_low=_exp(a.conf_low), conf_high=_exp(a.conf_high),
        conf_method=(a.conf_method or "").replace("t", "t on the log scale", 1),
        n=one.n if paired else one.n + two.n, note=note, more=more,
    )  # fmt: skip


# ---- Several groups ---------------------------------------------------------


def read_groups(groups: Groups) -> tuple[list[Any], list[Floats]]:
    """Names and clean values: from ``{"Placebo": [...], ...}`` or ``[[...], ...]``.

    Without names a group is called by its place: 0, 1, 2.
    """
    if isinstance(groups, Mapping):
        names, values = list(groups), list(groups.values())
    elif isinstance(groups, str) or not isinstance(groups, Iterable):
        raise InputError(
            "groups needs several columns of numbers: "
            '{"Placebo": [...], "High": [...]} or [[...], [...]].'
        )
    else:
        values = list(groups)
        names = list(range(len(values)))
    if len(names) < 2:
        raise InputError(f"groups needs two or more groups, not {len(names)}.")
    return names, [
        numbers(v, f"Group {name!r}") for name, v in zip(names, values, strict=True)
    ]


def _empty_note(names: Sequence[Any], sizes: Sequence[int]) -> str | None:
    gone = [str(k) for k, size in zip(names, sizes, strict=True) if not size]
    return f"Excluded (no values): {', '.join(gone)}." if gone else None


def _one_way(columns: Sequence[_Column]) -> dict[str, float]:
    """The table of a one-way analysis of variance."""
    count = sum(c.n for c in columns)
    df, df2 = len(columns) - 1, count - len(columns)
    middle = _Column.of(np.concatenate([c.x for c in columns] or [np.empty(0)])).mean
    gaps = [c.mean - middle for c in columns]
    between = sum(c.n * gap * gap for c, gap in zip(columns, gaps, strict=True))
    within = sum(c.squares for c in columns)
    usable = df > 0 and df2 > 0 and within > 0
    f = (between / df) / (within / df2) if usable else NAN
    return {
        "f": f,
        "df": df if df > 0 else NAN,
        "df2": df2 if df2 > 0 else NAN,
        "p": float(special.fdtrc(df, df2, f)) if usable else NAN,
        "ss_between": between,
        "ss_within": within,
        "ms_between": between / df if df > 0 else NAN,
        "ms_within": within / df2 if df2 > 0 else NAN,
        "r_squared": between / (between + within) if between + within else NAN,
    }


def anova(groups: Groups) -> Answer:
    """Compare the means of several groups with a one-way analysis of variance.

    ``anova({"Placebo": [...], "Low": [...], "High": [...]})``. PROC GLM or ANOVA.
    ``more`` holds the sums of squares, ``r_squared`` and the means.
    """
    names, values = read_groups(groups)
    columns = [_Column.of(v) for v in values if len(v)]
    table = _one_way(columns)
    kept = [k for k, v in zip(names, values, strict=True) if len(v)]
    more: dict[str, Any] = {k: v for k, v in table.items() if "_" in k}
    more["means"] = {k: c.mean for k, c in zip(kept, columns, strict=True)}
    return Answer(
        "means", statistic=table["f"], df=table["df"], df2=table["df2"],
        p_value=table["p"], method="Analysis of variance",
        n=sum(c.n for c in columns), more=more,
        note=_empty_note(names, [len(v) for v in values]),
    )  # fmt: skip


def welch_anova(groups: Groups) -> Answer:
    """Compare the means of several groups with unequal variances (Welch).

    Welch (1951), ``MEANS / WELCH`` of PROC GLM.
    """
    names, values = read_groups(groups)
    columns = [_Column.of(v) for v in values if len(v)]
    k = len(columns)
    f = df2 = p = NAN
    if k > 1 and all(c.n > 1 and c.squares > 0 for c in columns):
        weight = np.array([c.n / c.variance for c in columns])
        means = np.array([c.mean for c in columns])
        share = weight / weight.sum()
        middle = float((share * means).sum())
        spread = sum(
            (1 - w) ** 2 / (c.n - 1) for w, c in zip(share, columns, strict=True)
        )
        above = float((weight * (means - middle) ** 2).sum()) / (k - 1)
        f = above / (1 + 2 * (k - 2) / (k**2 - 1) * spread)
        df2 = (k**2 - 1) / (3 * spread)
        p = float(special.fdtrc(k - 1, df2, f))
    return Answer(
        "means", statistic=f, df=k - 1 if k > 1 else NAN, df2=df2, p_value=p,
        method="Welch analysis of variance", n=sum(c.n for c in columns),
        note=_empty_note(names, [len(v) for v in values]),
    )  # fmt: skip


_SPREAD = ("folded f", "levene", "levene absolute", "brown-forsythe", "bartlett")


def equal_variances(groups: Groups, method: str = "folded f") -> Answer:
    """Test whether several groups have the same variance.

    - ``"folded f"``: only two groups, the larger variance divided by the smaller. PROC
      TTEST. The default.
    - ``"brown-forsythe"``: distances from the median. ``HOVTEST=BF``.
    - ``"levene"``: squared distances from the mean, the default of ``HOVTEST`` in PROC
      GLM.
    - ``"levene absolute"``: plain distances from the mean, ``TYPE=ABS``.
    - ``"bartlett"``: compares the logarithms of the variances. ``HOVTEST=BARTLETT``.

    ``"folded f"`` and ``"bartlett"`` need values that follow a normal distribution. In
    4,000 simulated comparisons of three groups of 20 with equal variances, about 5% of
    the tests rejected at 0.05 if the values were normal. For skewed (exponential)
    values it was 4% with ``"brown-forsythe"``, 6% with ``"levene"``, 19% with
    ``"levene absolute"`` and 38% with ``"bartlett"``, and 26% with ``"folded f"`` for
    two of the groups.
    """
    one_of(method, _SPREAD, "method")
    names, values = read_groups(groups)
    note = _empty_note(names, [len(v) for v in values])
    columns = [_Column.of(v) for v in values if len(v)]
    size = sum(c.n for c in columns)
    if method == "folded f":
        if len(values) != 2:
            raise InputError(
                f'"folded f" compares two groups, not {len(values)}. '
                'Write method="levene" or method="brown-forsythe".'
            )
        f = df = df2 = p = NAN
        if len(columns) == 2 and all(c.n > 1 and c.squares > 0 for c in columns):
            small, large = sorted(columns, key=lambda c: c.variance)
            f, df, df2 = large.variance / small.variance, large.n - 1, small.n - 1
            p = min(1.0, 2 * float(special.fdtrc(df, df2, f)))
        return Answer("variances", statistic=f, df=df, df2=df2, p_value=p,
                      method="Folded F test", n=size, note=note)  # fmt: skip
    if method == "bartlett":
        return _bartlett(columns, size, note)
    apart = []
    for c in columns:
        far = np.abs(c.x - c.median if method == "brown-forsythe" else c.distance)
        size_of = np.full(c.n, max(abs(c.min), abs(c.max)))
        if method == "levene":
            far, size_of = far * far, 3 * far * size_of
        apart.append(_Column.of(_even(far, size_of)))
    table = _one_way(apart)
    text = "Brown-Forsythe test" if method == "brown-forsythe" else "Levene test"
    return Answer(
        "variances", statistic=table["f"], df=table["df"], df2=table["df2"],
        p_value=table["p"], method=text, n=size, note=note,
    )  # fmt: skip


def _bartlett(columns: Sequence[_Column], size: int, note: str | None) -> Answer:
    k = len(columns)
    chi = p = NAN
    if k > 1 and all(c.n > 1 and c.squares > 0 for c in columns):
        left = size - k
        pooled = sum(c.squares for c in columns) / left
        apart = left * math.log(pooled) - sum(
            (c.n - 1) * math.log(c.variance) for c in columns
        )
        scale = 1 + (sum(1 / (c.n - 1) for c in columns) - 1 / left) / (3 * (k - 1))
        chi = max(0.0, apart / scale)
        p = float(special.chdtrc(k - 1, chi))
    return Answer(
        "variances", statistic=chi, df=k - 1 if k > 1 else NAN, p_value=p,
        method="Bartlett test", n=size, note=note,
    )  # fmt: skip


# ---- Is the shape normal? ---------------------------------------------------

# Tail shares and values of the changed statistic, mean and SD estimated.
# D'Agostino and Stephens (1986), Goodness-of-Fit Techniques, tables 4.7 and 4.9.
# The 1% point of Cramer-von Mises is 0.178 as in Stephens (1974), not 0.179: only
# with it comes the 0.0200 that SAS prints for the 14 values in the tests.
_KS = (0.15, 0.10, 0.05, 0.025, 0.01), (0.775, 0.819, 0.895, 0.955, 1.035)
_TAILS = (0.25, 0.15, 0.10, 0.05, 0.025, 0.01, 0.005)
_CVM = _TAILS, (0.074, 0.091, 0.104, 0.126, 0.148, 0.178, 0.201)
_AD = _TAILS, (0.470, 0.561, 0.631, 0.752, 0.873, 1.035, 1.159)


def _ks_p(d: float, count: int) -> tuple[float, str | None]:
    root = math.sqrt(count)
    return _from_table(d * (root - 0.01 + 0.85 / root), *_KS)


def _cvm_p(w: float, count: int) -> tuple[float, str | None]:
    return _from_table(w * (1 + 0.5 / count), *_CVM)


def _ad_p(a: float, count: int) -> tuple[float, str | None]:
    return _from_table(a * (1 + 0.75 / count + 2.25 / count**2), *_AD)


def _from_table(
    value: float, tails: Sequence[float], points: Sequence[float]
) -> tuple[float, str | None]:
    """The p-value on the line between two points of the table, as UNIVARIATE."""
    note = None
    if value < points[0]:
        note = (
            f"The p-value is above {tails[0]:g}, the limit of the table for this test."
        )
    elif value > points[-1]:
        note = (
            f"The p-value is below {tails[-1]:g}, the limit of the table for this test."
        )
    return float(np.interp(value, points, tails)), note


_NORMAL = (
    "shapiro-wilk",
    "anderson-darling",
    "kolmogorov-smirnov",
    "cramer-von mises",
)


def normality(x: ArrayLike, method: str = "shapiro-wilk") -> Answer:
    """Test whether the values follow a normal distribution.

    A small p-value says that they do not.

    The four tests of ``NORMAL`` in PROC UNIVARIATE:

    - ``"shapiro-wilk"``: how close the sorted values are to a line in ``normal_plot``.
      The default, and the only one without limits for the p-value.
    - ``"anderson-darling"``: the distance between the two curves, with more weight at
      both ends. p from 0.005 to 0.25.
    - ``"cramer-von mises"``: the distance with the same weight everywhere. p from 0.005
      to 0.25.
    - ``"kolmogorov-smirnov"``: only the largest distance. p from 0.01 to 0.15.

    The last three read the p-value from a table, as SAS does. Where the table ends, SAS
    prints ``>0.2500`` or ``<0.0050``; here the p-value is that last number and ``note``
    says so. The test needs three or more values that are not all equal.
    """
    one_of(method, _NORMAL, "method")
    c = _Column(x)
    note = None
    value = p = NAN
    name = "-".join(w.capitalize() for w in method.split("-"))
    name = {"cramer-von mises": "Cramer-von Mises"}.get(method, name)
    if c.n < 3 or c.squares == 0:
        note = "The test requires three or more values that are not all equal."
    elif method == "shapiro-wilk":
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            value, p = map(float, stats.shapiro(c.sorted))
        if c.n > 5000:
            note = "The p-value may be inaccurate for more than 5000 values."
    else:
        z = (c.sorted - c.mean) / c.sd
        place = np.arange(1, c.n + 1)
        if method == "kolmogorov-smirnov":
            u = special.ndtr(z)
            value = float(max((place / c.n - u).max(), (u - (place - 1) / c.n).max()))
            p, note = _ks_p(value, c.n)
        elif method == "cramer-von mises":
            apart = special.ndtr(z) - (2 * place - 1) / (2 * c.n)
            value = float((apart**2).sum()) + 1 / (12 * c.n)
            p, note = _cvm_p(value, c.n)
        else:
            logs = special.log_ndtr(z) + special.log_ndtr(-z[::-1])
            value = -c.n - float(((2 * place - 1) * logs).sum()) / c.n
            p, note = _ad_p(value, c.n)
    return Answer("normal shape", statistic=value, p_value=p,
                  method=f"{name} test", n=c.n, note=note)  # fmt: skip


# ---- Size of an effect ------------------------------------------------------


def _noncentral_limits(t: float, df: float, level: float) -> Pair:
    """The two shifts of the t distribution that just allow this ``t``."""
    tail = (1 - level) / 2
    step = 2 + abs(float(special.ndtri(tail))) * math.sqrt(1 + t * t / (2 * df))

    def solve(share: float) -> float:
        def miss(shift: float) -> float:
            return float(special.nctdtr(df, shift, t)) - share

        low, high = t - step, t + step
        for _ in range(60):
            if miss(low) > 0 and miss(high) < 0:
                return float(optimize.brentq(miss, low, high, xtol=1e-10))
            low, high = low - step, high + step
        return NAN

    return solve(1 - tail), solve(tail)


_EFFECT = ("cohen", "hedges", "glass")


def effect_size(
    x: ArrayLike, y: ArrayLike, method: str = "cohen", confidence: float = 0.95
) -> Answer:
    """Calculate the difference of two means in units of the SD.

    First group minus second.

    - ``"cohen"``: Cohen's d, divided by the pooled SD. The default.
    - ``"hedges"``: Hedges' g, d with the correction for small groups. The factor is
      0.89 for 9 subjects, 0.98 for 40 and 0.995 for 158.
    - ``"glass"``: Glass' delta, divided by the SD of the second group only. Use it if
      the treatment changes the SD, with the control group as the second group.

    The interval is the exact one, from the noncentral t distribution.
    """
    level = confidence_level(confidence)
    one_of(method, _EFFECT, "method")
    a, b = _Column(x), _Column(y, "y")
    unit = df = NAN
    if method == "glass":
        if b.n > 1:
            unit, df = b.sd, b.n - 1
    elif a.n and b.n and a.n + b.n > 2:
        df = a.n + b.n - 2
        unit = math.sqrt((a.squares + b.squares) / df)
    d = low = high = NAN
    if a.n and unit > 0:
        d = (a.mean - b.mean) / unit
        scale = math.sqrt(1 / a.n + 1 / b.n)
        if method == "glass":
            scale = math.sqrt(a.variance / (a.n * b.variance) + 1 / b.n)
        if not math.isnan(scale):
            low, high = _noncentral_limits(d / scale, df, level)
            low, high = low * scale, high * scale
        if method == "hedges":
            small = math.exp(
                math.lgamma(df / 2) - math.lgamma((df - 1) / 2) - math.log(df / 2) / 2
            ) if df > 1 else NAN  # fmt: skip
            d, low, high = d * small, low * small, high * small
    name = {"cohen": "Cohen's d", "hedges": "Hedges' g", "glass": "Glass' delta"}
    return Answer(name[method], d, None, low, high, level, "noncentral t",
                  df=df, n=a.n + b.n)  # fmt: skip


def standardized_difference(
    x: ArrayLike, y: ArrayLike, confidence: float = 0.95
) -> Answer:
    """Calculate the standardized difference of two means at baseline.

    How far are the groups apart, in units of the SD?

    The difference of the means divided by the root of the mean of the two variances
    (Austin 2009). Values below 0.1 count as balanced. The interval is that of Yang
    and Dalton (2012). For categories use ``standardized_difference_shares``.
    """
    level = confidence_level(confidence)
    a, b = _Column(x), _Column(y, "y")
    unit = math.sqrt((a.variance + b.variance) / 2)
    d = (a.mean - b.mean) / unit if unit > 0 else NAN
    return _standardized(d, a.n, b.n, level)


def standardized_difference_shares(
    x: ArrayLike, y: ArrayLike, confidence: float = 0.95
) -> Answer:
    """Calculate the standardized difference of two groups for a category.

    Give the counts of every category in both groups.

    ``standardized_difference_shares([20, 55], [35, 35])`` for 20 yes and 55 no
    against 35 yes and 35 no. Two categories: the first share minus the second. More
    than two: one distance over all categories, always positive (Yang and Dalton
    2012).
    """
    level = confidence_level(confidence)
    a, b = numbers(x), numbers(y, "y")
    if len(a) != len(b) or len(a) < 2:
        raise InputError(
            "x and y need the count of every category, in the same order: "
            f"[20, 55] and [35, 35]. Got {a.tolist()} and {b.tolist()}."
        )
    if (a < 0).any() or (b < 0).any() or (a % 1 != 0).any() or (b % 1 != 0).any():
        raise InputError("x and y must be counts: whole numbers from 0.")
    d = NAN
    if a.sum() and b.sum():
        used = (a + b) > 0
        p, q = a[used] / a.sum(), b[used] / b.sum()
        gap, p, q = (p - q)[:-1], p[:-1], q[:-1]
        if len(gap) == 1:
            unit = math.sqrt((p[0] * (1 - p[0]) + q[0] * (1 - q[0])) / 2)
            d = float(gap[0]) / unit if unit else NAN
        elif len(gap):
            spread = (np.diag(p) - np.outer(p, p) + np.diag(q) - np.outer(q, q)) / 2
            if np.linalg.matrix_rank(spread) == len(gap):
                d = math.sqrt(float(gap @ np.linalg.solve(spread, gap)))
    return _standardized(d, int(a.sum()), int(b.sum()), level)


def _standardized(d: float, n1: int, n2: int, level: float) -> Answer:
    error = low = high = NAN
    if not math.isnan(d):
        error = math.sqrt(1 / n1 + 1 / n2 + d * d / (2 * (n1 + n2)))
        half = float(special.ndtri((1 + level) / 2)) * error
        low, high = d - half, d + half
    return Answer("standardized difference", d, error, low, high, level, "normal",
                  n=n1 + n2)  # fmt: skip


# ---- Two columns of the same subjects ---------------------------------------


def smaller_before(values: Floats, equal: bool = False) -> Floats:
    """For each place, how many earlier values are smaller (or equal).

    Merges blocks of 1, 2, 4 ... values, so 100,000 values take a fraction of a second.
    """
    size = len(values)
    _, rank = np.unique(values, return_inverse=True)
    place = np.arange(size)
    out = np.zeros(size)
    width = 1
    while width < size:
        right = (place // width) % 2
        # On a tie the right half goes first, unless equal values count.
        tie = 1 - right if not equal else right
        order = np.lexsort((tie, rank, place // (2 * width)))
        left = 1 - right[order]
        seen = np.cumsum(left)
        block = place[order] // (2 * width)
        start = np.r_[True, np.diff(block) != 0]
        before = (seen - left)[start]
        inside = seen - np.repeat(before, np.diff(np.r_[np.flatnonzero(start), size]))
        late = right[order] == 1
        out[order[late]] += inside[late]
        width *= 2
    return out


def _agreement(a: Floats, b: Floats) -> tuple[Floats, Floats, Floats]:
    """Both columns in a new order, and the agreement of each subject.

    This is the number of others that differ in the same direction minus the number that
    differ in the opposite one.
    """
    size = len(a)
    order = np.lexsort((b, a))
    x, y = a[order], b[order]
    # Sorted by x, inside equal x by y. A block has equal x, a run has equal x and y.
    block_start = np.searchsorted(x, x, "left")
    block_end = np.searchsorted(x, x, "right")
    new = np.r_[True, (np.diff(x) != 0) | (np.diff(y) != 0)]
    starts = np.flatnonzero(new)
    run = np.cumsum(new) - 1
    run_start, run_end = starts[run], np.r_[starts[1:], size][run]
    ranked = np.sort(b)
    all_less = np.searchsorted(ranked, y, "left")
    all_more = size - np.searchsorted(ranked, y, "right")

    left_less = smaller_before(y) - (run_start - block_start)
    left_same = smaller_before(y, equal=True) - (np.arange(size) - block_start)
    left_more = block_start - left_same
    right_less = all_less - left_less - (run_start - block_start)
    right_more = all_more - left_more - (block_end - run_end)
    return x, y, left_less + right_more - left_more - right_less


def _tie_counts(values: Floats) -> Floats:
    return np.unique(values, return_counts=True)[1].astype(np.float64)


_CORRELATION = ("pearson", "spearman", "kendall")


def correlation(
    x: ArrayLike,
    y: ArrayLike,
    method: str = "pearson",
    *,
    bias_adjusted: bool = True,
    confidence: float = 0.95,
) -> Answer:
    """Calculate the correlation of two columns, with interval and p-value.

    From -1 to 1: how strongly two columns go together.

    - ``"pearson"``: how close the points are to a straight line. The default.
    - ``"spearman"``: the same for the ranks. It is 1 for every curve that only rises,
      and a value far from the others has less weight.
    - ``"kendall"`` (tau-b): pairs of subjects in the same order minus pairs in the
      opposite order, adjusted for equal values.

    The p-value is that of PROC CORR.

    The interval of the first two is Fisher's z and needs four subjects. SAS
    (``FISHER``) moves it a little to remove a bias; ``bias_adjusted=False`` leaves that
    out, as ``cor.test`` of R. The interval of Kendall's tau-b is that of PROC FREQ
    (``MEASURES CL``).
    """
    level = confidence_level(confidence)
    one_of(method, _CORRELATION, "method")
    a, b = read_pairs(x, y)
    size = len(a)
    if size < 2 or a.min() == a.max() or b.min() == b.max():
        name = "tau-b" if method == "kendall" else "correlation"
        return Answer(name, NAN, NAN, NAN, NAN, level, None, NAN, p_value=NAN,
                      method=f"{method.capitalize()} correlation", n=size)  # fmt: skip
    if method == "kendall":
        return _kendall(a, b, level)
    if method == "spearman":
        a, b = stats.rankdata(a), stats.rankdata(b)
    one, two = _Column.of(a), _Column.of(b)
    product = float((one.distance * two.distance).sum())
    r = product / math.sqrt(one.squares) / math.sqrt(two.squares)
    perfect = 1 - r * r < 1e-15
    if perfect:
        r = math.copysign(1.0, r)
    t = p = low = high = adjusted = NAN
    if size > 2:
        t = math.copysign(math.inf, r) if perfect else r * math.sqrt(
            (size - 2) / (1 - r * r)
        )  # fmt: skip
        p = 0.0 if perfect else _t_p(t, size - 2)
    if size > 3 and not perfect:
        half = float(special.ndtri((1 + level) / 2)) / math.sqrt(size - 3)
        z = math.atanh(r)
        moved = z - r / (2 * (size - 1))
        adjusted = math.tanh(moved)
        centre = moved if bias_adjusted else z
        low, high = math.tanh(centre - half), math.tanh(centre + half)
    return Answer(
        "correlation", r, None, low, high, level,
        "Fisher z, bias adjusted" if bias_adjusted else "Fisher z",
        t, df=size - 2 if size > 2 else NAN, p_value=p,
        method=f"{method.capitalize()} correlation", n=size,
        more={"adjusted": adjusted},
    )  # fmt: skip


def _kendall(a: Floats, b: Floats, level: float) -> Answer:
    size = float(len(a))
    x, y, agree = _agreement(a, b)
    t, u = _tie_counts(a), _tie_counts(b)
    wr, wc = size**2 - float((t**2).sum()), size**2 - float((u**2).sum())
    w = math.sqrt(wr) * math.sqrt(wc)
    tau = float(agree.sum()) / w
    # Brown and Benedetti (1977), "Kendall's Tau-b" in the FREQ procedure.
    _, ix, nx = np.unique(x, return_inverse=True, return_counts=True)
    _, iy, ny = np.unique(y, return_inverse=True, return_counts=True)
    v = (nx[ix] * wc + ny[iy] * wr) / w
    part = 2 * agree + tau * v
    middle = size * tau * (wr + wc) / w
    error = math.sqrt(max(0.0, float((part**2).sum()) - size * middle**2)) / w
    half = float(special.ndtri((1 + level) / 2)) * error
    # Noether (1967), "Kendall's Tau-b" in the CORR procedure.
    whole = size * (size - 1) * (2 * size + 5)
    for ties in (t, u):
        whole -= float((ties * (ties - 1) * (2 * ties + 5)).sum())
    spread = whole / 18
    spread += (
        float((t * (t - 1)).sum())
        * float((u * (u - 1)).sum())
        / (2 * size * (size - 1))
    )
    if size > 2:
        third = float((t * (t - 1) * (t - 2)).sum()) * float(
            (u * (u - 1) * (u - 2)).sum()
        )
        spread += third / (9 * size * (size - 1) * (size - 2))
    z = float(agree.sum()) / 2 / math.sqrt(spread)
    usable = error > 0
    return Answer(
        "tau-b", tau, error,
        max(-1.0, tau - half) if usable else NAN,
        min(1.0, tau + half) if usable else NAN,
        level, "asymptotic", z, p_value=2 * float(special.ndtr(-abs(z))),
        method="Kendall correlation", n=int(size),
    )  # fmt: skip


# ---- Catalogue --------------------------------------------------------------


def _number(
    word: str, call: str, question: str, sas: str, r: str, *words: str
) -> Entry:
    return Entry(
        WORDS[word], question, f"ts.stat.{call}(x)", f'.stats("{word}")', sas, r, words
    )


_GEO = "PROC TTEST DIST=LOGNORMAL"

CATALOGUE: tuple[Entry, ...] = (
    _number("n", "n", "How many values are there?", "PROC MEANS N", "sum(!is.na(x))",
            "count", "number of subjects"),
    _number("missing", "missing", "How many values are missing?", "PROC MEANS NMISS",
            "sum(is.na(x))", "not recorded"),
    _number("mean", "mean",
            "What is the arithmetic mean?", "PROC MEANS MEAN", "mean(x)",
            "average", "arithmetic mean"),
    _number("sd", "sd", "How much do the values vary around the mean?",
            "PROC MEANS STD", "sd(x)", "standard deviation", "spread"),
    _number("se", "se", "How precise is the estimate of the mean?", "PROC MEANS STDERR",
            "sd(x) / sqrt(length(x))", "standard error", "sem"),
    _number("variance", "variance", "What is the square of the SD?", "PROC MEANS VAR",
            "var(x)", "spread"),
    _number("sum", "total", "What is the sum of all values?", "PROC MEANS SUM",
            "sum(x)", "total"),
    _number("median", "median", "What is the middle value?",
            "PROC MEANS MEDIAN", "quantile(x, 0.5, type = 2)", "50th percentile"),
    _number("q1", "q1", "Below which value do 25% of the values lie?", "PROC MEANS Q1",
            "quantile(x, 0.25, type = 2)", "quartile", "25th percentile"),
    _number("q3", "q3", "Below which value do 75% of the values lie?",
            "PROC MEANS Q3", "quantile(x, 0.75, type = 2)", "quartile",
            "75th percentile"),
    _number("iqr", "iqr",
            "What is the distance between the first and the third quartile?",
            "PROC MEANS QRANGE",
            "IQR(x, type = 2)", "interquartile range"),
    _number("min", "smallest", "What is the smallest value?", "PROC MEANS MIN",
            "min(x)", "minimum", "lowest"),
    _number("max", "largest", "What is the largest value?", "PROC MEANS MAX",
            "max(x)", "maximum", "highest"),
    _number("range", "value_range",
            "What is the difference between maximum and minimum?", "PROC MEANS RANGE",
            "diff(range(x))"),
    Entry("Percentile", "Below which value does a given percentage of the values lie?",
          "ts.stat.quantile(x, 0.9)", '.stats("p90")', "PROC UNIVARIATE PCTLPTS=",
          "quantile(x, 0.9, type = 2)", ("quantile", "p5", "p95", "percentile")),
    _number("cv", "cv", "How large is the SD compared with the mean?",
            "PROC MEANS CV", "100 * sd(x) / mean(x)", "coefficient of variation"),
    _number("mad", "mad", "What is the median absolute deviation from the median?",
            "PROC UNIVARIATE ROBUSTSCALE", "mad(x, constant = 1)",
            "median absolute deviation"),
    _number("mode", "mode", "Which value is the most frequent?", "PROC UNIVARIATE", "",
            "most frequent"),
    _number("trimmed mean", "trimmed_mean",
            "What is the mean without the most extreme values?",
            "PROC UNIVARIATE TRIMMED=0.1", "mean(x, trim = 0.1)", "robust mean"),
    _number("geometric mean", "geometric_mean",
            "What is the mean on the logarithmic scale, transformed back?", _GEO,
            "exp(mean(log(x)))", "gmean", "concentration", "titre", "titer"),
    _number("geometric sd", "geometric_sd",
            "How much do the values vary on the logarithmic scale, as a factor?",
            _GEO, "exp(sd(log(x)))", "gsd"),
    _number("geometric se", "geometric_se",
            "How precise is the estimate of the geometric mean?",
            "PROC SURVEYMEANS GEOMEAN", "exp(mean(log(x))) * sd(log(x)) / sqrt(n)"),
    _number("geometric cv", "geometric_cv",
            "What is the coefficient of variation from the logarithms?",
            _GEO, "100 * sqrt(exp(var(log(x))) - 1)", "gcv", "between-subject"),
    _number("skewness", "skewness", "Is the distribution asymmetric?",
            "PROC UNIVARIATE", "e1071::skewness(x, type = 2)", "asymmetry"),
    _number("kurtosis", "kurtosis",
            "Does the distribution have heavy tails?", "PROC UNIVARIATE",
            "e1071::kurtosis(x, type = 2)", "tails"),
    _number("mean ci", "mean_ci", "What is the confidence interval of the mean?",
            "PROC MEANS CLM", "t.test(x)$conf.int", "confidence interval"),
    _number("median ci", "median_ci", "What is the confidence interval of the median?",
            "PROC UNIVARIATE CIPCTLDF", "", "distribution free"),
    _number("geometric mean ci", "geometric_mean_ci",
            "What is the confidence interval of the geometric mean?", _GEO,
            "exp(t.test(log(x))$conf.int)", "confidence interval"),
    _number("sd ci", "sd_ci", "What is the confidence interval of the SD?",
            "PROC TTEST CI=EQUAL", "", "confidence interval"),
    Entry("t test", "Do two means differ, and by how much?",
          "ts.stat.t_test(high, placebo)",
          '.compare("Placebo", "difference (ci)").p_values()', "PROC TTEST",
          "t.test(x, y)", ("Welch", "Satterthwaite", "Student", "pooled")),
    Entry("Paired t test", "Did the mean change within the same subjects?",
          "ts.stat.t_test(after, before, paired=True)", "", "PROC TTEST PAIRED",
          "t.test(x, y, paired = TRUE)", ("change from baseline",)),
    Entry("Ratio of geometric means",
          "What is the ratio of the geometric means of two groups?",
          "ts.stat.geometric_mean_ratio(test, reference, confidence=0.90)",
          '.compare("Placebo", "mean ratio (ci)")', "PROC TTEST DIST=LOGNORMAL",
          "exp(t.test(log(x), log(y))$conf.int)", ("bioequivalence", "GMR", "AUC")),
    Entry("Analysis of variance", "Do the means of several groups differ?",
          "ts.stat.anova(groups)", ".p_values()", "PROC GLM",
          "oneway.test(var.equal = TRUE)", ("ANOVA", "F test")),
    Entry("Welch analysis of variance",
          "Do the means of several groups differ, allowing for unequal variances?",
          "ts.stat.welch_anova(groups)", "", "PROC GLM MEANS / WELCH",
          "oneway.test()", ("ANOVA", "unequal variances")),
    Entry("Test for equal variances", "Do the groups have the same variance?",
          'ts.stat.equal_variances(groups, "levene")', "", "PROC GLM HOVTEST",
          "car::leveneTest", ("Levene", "Brown-Forsythe", "Bartlett", "folded F")),
    Entry("Test for a normal shape", "Do the values follow a normal distribution?",
          "ts.stat.normality(x)", "", "PROC UNIVARIATE NORMAL", "shapiro.test",
          ("Shapiro-Wilk", "Anderson-Darling", "Kolmogorov-Smirnov",
           "Cramer-von Mises", "Lilliefors", "Gauss")),
    Entry("Effect size", "How large is the difference in units of the SD?",
          "ts.stat.effect_size(high, placebo)", "", "",
          "effectsize::cohens_d", ("Cohen", "Hedges", "Glass", "d", "g")),
    Entry("Standardized difference", "Are the groups balanced at baseline?",
          "ts.stat.standardized_difference(high, placebo)", "", "",
          "smd::smd", ("SMD", "balance", "propensity")),
    Entry("Standardized difference of categories",
          "Are the groups balanced at baseline in a categorical variable?",
          "ts.stat.standardized_difference_shares([20, 55], [35, 35])", "", "",
          "smd::smd", ("SMD", "balance", "propensity")),
    Entry("All numbers of one column",
          "What are the descriptive statistics of a column?",
          "ts.stat.describe(x)", "", "PROC UNIVARIATE", "summary(x)",
          ("summary", "descriptive statistics")),
    Entry("Correlation", "How strongly are two measurements correlated?",
          'ts.stat.correlation(x, y, "spearman")',
          'ts.correlations(data, columns, method="spearman")', "PROC CORR FISHER",
          "cor.test", ("Pearson", "Spearman", "Kendall", "tau", "rho")),
)  # fmt: skip
