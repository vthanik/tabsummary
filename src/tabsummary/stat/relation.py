"""The shape of one variable, and a smooth line through two."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import special, stats

from .._errors import InputError
from ._catalogue import Entry
from ._input import confidence_level, numbers
from ._show import Shown

__all__ = ["Cumulative", "NormalPlot", "cumulative", "normal_plot", "smooth"]

Floats = NDArray[np.float64]
NAN = math.nan


def _pairs(x: Any, y: Any) -> tuple[Floats, Floats]:
    a, b = numbers(x, "x", keep_missing=True), numbers(y, "y", keep_missing=True)
    if len(a) != len(b):
        raise InputError(f"x has {len(a)} values and y has {len(b)}. They are pairs.")
    ok = ~np.isnan(a) & ~np.isnan(b)
    return a[ok], b[ok]


# ---- the shape of one column


@dataclass(frozen=True, repr=False)
class Cumulative(Shown):
    """The cumulative distribution: ``count`` of ``n`` values are up to ``value``."""

    value: Floats
    """Every different value, the smallest first."""
    count: NDArray[np.int64]
    n: int

    @property
    def proportion(self) -> Floats:
        """Proportion of the values up to each value."""
        return self.count / np.float64(self.n) if self.n else np.empty(0)

    def up_to(self, value: float) -> int:
        """How many values are ``value`` or less."""
        place = int(np.searchsorted(self.value, value, "right"))
        return int(self.count[place - 1]) if place else 0

    def from_(self, value: float) -> int:
        """How many values are ``value`` or more."""
        place = int(np.searchsorted(self.value, value, "left"))
        return self.n - (int(self.count[place - 1]) if place else 0)


def cumulative(x: ArrayLike) -> Cumulative:
    """Calculate the cumulative distribution of a variable (ECDF).

    How many values are at or below each value?

    SAS: ``PROC UNIVARIATE``, ``CDFPLOT``.
    """
    values = numbers(x)
    different, often = np.unique(values, return_counts=True)
    return Cumulative(different, often.cumsum(), len(values))


@dataclass(frozen=True, repr=False)
class NormalPlot(Shown):
    """The points of a QQ plot, and what a normal shape would give."""

    expected: Floats
    """Quantiles of the standard normal distribution."""
    value: Floats
    """The values, sorted."""
    mean: float
    sd: float
    low: Floats
    """Between ``low`` and ``high`` lies each single value with the asked confidence,
    if the shape is normal with this mean and SD."""
    high: Floats

    def line(self, at: Any) -> Floats:
        """The line of a normal shape."""
        return np.asarray(self.mean + self.sd * np.asarray(at, np.float64))


def normal_plot(x: ArrayLike, confidence: float = 0.95) -> NormalPlot:
    """Calculate the points of a normal QQ plot.

    The value with rank i stands at the normal quantile of (i - 0.375) / (n + 0.25), as
    in ``PROC UNIVARIATE``, ``QQPLOT`` (Blom 1958). R takes (i - 0.5) / n above 10
    values. The line is mean + SD * quantile. The limits of one value come from the
    beta distribution of its rank.
    """
    level = confidence_level(confidence)
    y = np.sort(numbers(x))
    n = len(y)
    rank = np.arange(1, n + 1)
    mean = float(y.mean()) if n else NAN
    sd = float(y.std(ddof=1)) if n > 1 else NAN
    ends = [
        mean + sd * special.ndtri(stats.beta.ppf(p, rank, n + 1 - rank))
        for p in ((1 - level) / 2, (1 + level) / 2)
    ]
    expected = special.ndtri((rank - 0.375) / (n + 0.25))
    return NormalPlot(expected, y, mean, sd, ends[0], ends[1])


# ---- a line that follows the points


def smooth(
    x: ArrayLike,
    y: ArrayLike,
    at: ArrayLike | None = None,
    *,
    span: float = 0.75,
    degree: int = 2,
) -> tuple[Floats, Floats]:
    """Fit a smooth line through points (LOESS).

    Gives the places, and the height at each.

    ``span`` is the proportion of the points that each place uses, above 0 and up to
    1: ``0.3`` follows the points closely, ``1`` is the smoothest line. ``degree`` 1
    fits a line around each place, 2 a curve. Cleveland and Devlin (1988), JASA 83:596.
    As ``loess(y ~ x, surface = "direct")`` in R.

    Without ``at``: 100 places from the smallest to the largest x. A place outside the
    data continues the line, without a message.
    """
    a, b = _pairs(x, y)
    if isinstance(span, bool) or not 0 < span <= 1:
        raise InputError(
            f"span= is a proportion of the points such as 0.75, not {span!r}."
        )
    if degree not in (1, 2):
        raise InputError(f"degree= is 1 or 2, not {degree!r}.")
    if at is None:
        at = np.linspace(a.min(), a.max(), 100) if len(a) else np.empty(0)
    places = numbers(at, "at", keep_missing=True)
    many = min(int(len(a) * span + 1e-5), len(a))
    if many <= degree or len(np.unique(a)) <= degree:
        return places, np.full(len(places), NAN)
    out = np.empty(len(places))
    for i, place in enumerate(places):
        far = np.abs(a - place)
        reach = float(np.partition(far, many - 1)[many - 1])
        if not reach > 0:  # more equal places than the line may use
            out[i] = b[far == 0].mean()
            continue
        near = far < reach
        root = np.sqrt((1 - (far[near] / reach) ** 3) ** 3)
        powers = np.vander((a[near] - place) / reach, degree + 1, increasing=True)
        fit = np.linalg.lstsq(powers * root[:, None], b[near] * root, rcond=None)[0]
        out[i] = fit[0]
    return places, out


CATALOGUE = (
    Entry("Cumulative distribution", "How many values are at or below each value?",
          "ts.stat.cumulative(x)", "", "PROC UNIVARIATE CDFPLOT", "ecdf",
          ("ECDF", "CDF", "responder")),
    Entry("Normal QQ plot", "Do the values follow a normal distribution?",
          "ts.stat.normal_plot(x)", "", "PROC UNIVARIATE QQPLOT", "qqnorm",
          ("quantile", "normal probability plot")),
    Entry("Smooth line",
          "What is the trend of the points, without assuming a straight line?",
          "ts.stat.smooth(x, y)", "", "PROC LOESS", "loess", ("LOESS", "LOWESS")),
)  # fmt: skip
