"""Is mean (SD) a fair summary of a variable? What "Look at" of `ts.describe` says.

Three questions, and at most one sentence for a variable:

- More than one peak? The dip test of Hartigan, for values spread over their rounding.
- Skewed? The mean is far from the median, and not only because of far outliers. The
  test is the part for skewness of D'Agostino and Pearson (1973). Their whole test also
  rejects symmetric variables, where mean (SD) is fair.
- Far outliers? The rule of Tukey (1977): more than 3 IQR below Q1 or above Q3.

A test alone is not enough: with many rows it finds the smallest difference. So each
answer also needs a size that a reader would see in the histogram.
"""

from __future__ import annotations

from functools import cached_property

import numpy as np
from numpy.typing import NDArray
from scipy import stats

from .stat._input import Floats
from .stat.numbers import _Column
from .stat.shape import dip_p, smooth_dip

LEAST = 20
"""Values that a variable needs. With 10, 3 of 100 normal ones have a far outlier."""
PEAKS = 0.02
"""Least dip, after the values are spread over a quarter of the IQR."""
APART, STILL = 0.2, 0.1
"""Least distance of mean and median in IQR: of all, and without the far outliers."""


class Numbers:
    """A variable: its different values from low to high, each with its count."""

    def __init__(self, values: Floats, often: NDArray[np.int64]) -> None:
        self.values, self.often = values, often
        column = _Column.of(np.repeat(values, often))
        column.sorted = column.x
        self.n, self.median = column.n, column.median
        self.q1, self.q3 = column.quantile(0.25), column.quantile(0.75)
        self.iqr = self.q3 - self.q1
        self.usable = 0 < self.iqr < np.inf
        self.x = column.x

    @cached_property
    def far(self) -> NDArray[np.bool_]:
        """Which values are far outliers. None if Q1 is equal to Q3."""
        if not self.usable:
            return np.zeros(len(self.values), bool)
        low, high = self.q1 - 3 * self.iqr, self.q3 + 3 * self.iqr
        return (self.values < low) | (self.values > high)

    @property
    def peaks(self) -> bool:
        """Are there several peaks that do not come from the rounding of the values?

        Values in whole years have a peak at every year, and heights in inches at every
        inch. Each value is therefore spread over the usual step to the next one.
        """
        if not self.usable:
            return False
        x = np.clip((self.values - self.median) / self.iqr, -1e6, 1e6)
        steps = np.append(np.diff(x), 0)
        order = np.argsort(steps)
        half = np.searchsorted(self.often[order].cumsum(), self.n / 2)
        step = float(steps[order][half])
        if smooth_dip(x, self.often, max(step, 0.25)) < PEAKS:
            return False
        return dip_p(smooth_dip(x, self.often, max(step, 1e-6)), self.n)[0] < 0.05

    @property
    def apart(self) -> float:
        """How far the mean is above the median, in IQR."""
        return float(self.x.mean() - self.median) / self.iqr if self.usable else 0.0

    @property
    def skewed(self) -> bool:
        """Is the mean far from the median, and not only because of far outliers?"""
        if abs(self.apart) < APART:
            return False
        rest = Numbers(self.values[~self.far], self.often[~self.far])
        if abs(rest.apart) < STILL or (rest.apart > 0) != (self.apart > 0):
            return False
        x = (rest.x - rest.median) / rest.iqr
        return float(stats.skewtest(x).pvalue) < 0.05
