"""Does a variable have one peak or several?

The dip and its test: J. A. Hartigan and P. M. Hartigan (1985), "The Dip Test of
Unimodality", Annals of Statistics 13, 70-84. The steps: P. M. Hartigan (1985),
"Algorithm AS 217", Applied Statistics 34, 320-325. The tests compare the result with
the definition of the dip, solved as a linear program.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import optimize

from ._answer import Answer
from ._catalogue import Entry
from ._input import Floats, numbers
from .numbers import _from_table

__all__ = ["dip"]

# sqrt(n) * dip of n values from a uniform distribution, and how often it is larger.
# ``tools/make_dip_table.py`` calculates these numbers again.
_TAILS = (0.99, 0.95, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.05, 0.02, 0.01,
          0.005, 0.002, 0.001)  # fmt: skip
_TABLE: dict[int, tuple[float, ...]] = {
    4: (
        0.2500,
        0.2500,
        0.2500,
        0.2500,
        0.2500,
        0.2500,
        0.2500,
        0.2500,
        0.2659,
        0.3155,
        0.3751,
        0.4143,
        0.4481,
        0.4636,
        0.4746,
        0.4847,
        0.4892,
    ),
    5: (
        0.2236,
        0.2236,
        0.2236,
        0.2236,
        0.2236,
        0.2435,
        0.2723,
        0.3006,
        0.3295,
        0.3604,
        0.3953,
        0.4166,
        0.4327,
        0.4393,
        0.4430,
        0.4455,
        0.4463,
    ),
    6: (
        0.2041,
        0.2041,
        0.2041,
        0.2267,
        0.2546,
        0.2790,
        0.3016,
        0.3230,
        0.3443,
        0.3662,
        0.3898,
        0.4036,
        0.4395,
        0.4716,
        0.4968,
        0.5220,
        0.5372,
    ),
    7: (
        0.1890,
        0.1924,
        0.2164,
        0.2489,
        0.2730,
        0.2934,
        0.3115,
        0.3283,
        0.3448,
        0.3614,
        0.3816,
        0.4234,
        0.4648,
        0.4877,
        0.5055,
        0.5242,
        0.5358,
    ),
    8: (
        0.1768,
        0.2098,
        0.2325,
        0.2614,
        0.2822,
        0.2994,
        0.3143,
        0.3281,
        0.3411,
        0.3547,
        0.4010,
        0.4359,
        0.4698,
        0.4897,
        0.5061,
        0.5271,
        0.5485,
    ),
    9: (
        0.1835,
        0.2201,
        0.2413,
        0.2670,
        0.2851,
        0.2998,
        0.3124,
        0.3240,
        0.3375,
        0.3688,
        0.4095,
        0.4401,
        0.4709,
        0.4929,
        0.5182,
        0.5472,
        0.5666,
    ),
    10: (
        0.1934,
        0.2275,
        0.2465,
        0.2697,
        0.2853,
        0.2981,
        0.3091,
        0.3231,
        0.3478,
        0.3764,
        0.4132,
        0.4421,
        0.4774,
        0.5051,
        0.5282,
        0.5546,
        0.5718,
    ),
    12: (
        0.2045,
        0.2348,
        0.2506,
        0.2696,
        0.2822,
        0.2959,
        0.3156,
        0.3355,
        0.3565,
        0.3811,
        0.4160,
        0.4499,
        0.4894,
        0.5136,
        0.5363,
        0.5633,
        0.5842,
    ),
    15: (
        0.2111,
        0.2363,
        0.2490,
        0.2683,
        0.2888,
        0.3067,
        0.3238,
        0.3413,
        0.3605,
        0.3862,
        0.4266,
        0.4598,
        0.4994,
        0.5263,
        0.5514,
        0.5783,
        0.6001,
    ),
    20: (
        0.2124,
        0.2360,
        0.2541,
        0.2773,
        0.2951,
        0.3114,
        0.3281,
        0.3475,
        0.3690,
        0.3954,
        0.4351,
        0.4710,
        0.5115,
        0.5394,
        0.5666,
        0.5990,
        0.6238,
    ),
    30: (
        0.2170,
        0.2435,
        0.2597,
        0.2830,
        0.3019,
        0.3194,
        0.3369,
        0.3559,
        0.3778,
        0.4051,
        0.4467,
        0.4838,
        0.5275,
        0.5568,
        0.5858,
        0.6214,
        0.6452,
    ),
    50: (
        0.2219,
        0.2497,
        0.2669,
        0.2906,
        0.3095,
        0.3274,
        0.3455,
        0.3652,
        0.3877,
        0.4161,
        0.4591,
        0.4968,
        0.5420,
        0.5732,
        0.6035,
        0.6381,
        0.6648,
    ),
    100: (
        0.2286,
        0.2563,
        0.2738,
        0.2982,
        0.3178,
        0.3364,
        0.3548,
        0.3750,
        0.3979,
        0.4270,
        0.4713,
        0.5108,
        0.5577,
        0.5908,
        0.6217,
        0.6592,
        0.6868,
    ),
    200: (
        0.2328,
        0.2615,
        0.2792,
        0.3039,
        0.3237,
        0.3424,
        0.3613,
        0.3818,
        0.4055,
        0.4351,
        0.4803,
        0.5207,
        0.5695,
        0.6030,
        0.6362,
        0.6753,
        0.7030,
    ),
    500: (
        0.2378,
        0.2673,
        0.2855,
        0.3101,
        0.3302,
        0.3492,
        0.3683,
        0.3890,
        0.4127,
        0.4430,
        0.4894,
        0.5306,
        0.5804,
        0.6146,
        0.6470,
        0.6912,
        0.7164,
    ),
    1000: (
        0.2400,
        0.2694,
        0.2877,
        0.3125,
        0.3327,
        0.3517,
        0.3711,
        0.3917,
        0.4160,
        0.4468,
        0.4931,
        0.5347,
        0.5846,
        0.6184,
        0.6517,
        0.6938,
        0.7233,
    ),
    5000: (
        0.2440,
        0.2732,
        0.2912,
        0.3166,
        0.3371,
        0.3562,
        0.3758,
        0.3969,
        0.4213,
        0.4521,
        0.4991,
        0.5420,
        0.5922,
        0.6272,
        0.6617,
        0.7016,
        0.7333,
    ),
    20000: (
        0.2459,
        0.2749,
        0.2931,
        0.3182,
        0.3390,
        0.3583,
        0.3779,
        0.3990,
        0.4235,
        0.4548,
        0.5021,
        0.5441,
        0.5958,
        0.6319,
        0.6638,
        0.7069,
        0.7329,
    ),
}


def dip(x: ArrayLike) -> Answer:
    """Test whether the values have more than one peak.

    A small p-value says that they have two peaks or more. ``statistic`` is the dip: the
    largest distance between the cumulative distribution of the values and the nearest
    one with a single peak. It lies between ``1 / (2 * n)`` and 0.25.

    The p-value compares the dip with that of evenly distributed values, as Hartigan and
    Hartigan (1985) do. It comes from a table of 200,000 samples for each size, and
    below 0.001 ``note`` says that the table ends. The test needs four or more values
    that are not all equal.

    Rounded values have a peak at each number. With many rows, the test finds these
    peaks too: whole years of age are enough. `ts.describe` allows for the rounding.
    """
    values, often = np.unique(numbers(x), return_counts=True)
    n = int(often.sum())
    value = p = math.nan
    note: str | None = (
        "The test requires four or more finite values that are not all equal."
    )
    if n > 3 and len(values) > 1 and np.isfinite(values[[0, -1]]).all():
        value = dip_of(values, often)
        p, note = dip_p(value, n)
    return Answer("number of peaks", statistic=value, p_value=p,
                  method="Hartigan dip test", n=n, note=note)  # fmt: skip


def dip_of(values: Floats, often: NDArray[np.int64]) -> float:
    """The dip of different values in their order, each with its count."""
    if values[-1] / 4 - values[0] / 4 > 1e307:  # the range is too large for a number
        values = values / 4
    x = (values - values[0]) / (values[-1] - values[0])
    after = np.cumsum(often).astype(np.float64)
    return max(1.0, _dip(x, after - often, after)) / (2 * float(after[-1]))


def smooth_dip(values: Floats, often: NDArray[np.int64], width: float) -> float:
    """The dip after each value is spread evenly over ``width``, half on either side."""
    after = np.r_[0.0, np.cumsum(often)]
    total = np.r_[0.0, np.cumsum(often * values)]

    def area(x: Floats) -> Floats:
        """Below the cumulative distribution, from the left to x."""
        k = np.searchsorted(values, x, "right")
        return np.asarray(after[k] * x - total[k])

    # Of many values, 1000 and the frequent ones show the shape.
    every = 1 + len(values) // 1000
    kept = often > after[-1] / 1000
    kept[::every] = kept[-1] = True
    x = np.unique(np.r_[values[kept] - width / 2, values[kept] + width / 2])
    share = (area(x + width / 2) - area(x - width / 2)) / width / after[-1]
    return _dip(x, share, share) / 2


def _dip(x: Floats, before: Floats, after: Floats) -> float:
    """Twice the dip of a distribution that rises from ``before`` to ``after`` at x.

    Each round draws the largest convex line below it and the smallest concave line
    above it. Where the two are farthest apart must be the peak. To its left the
    distribution is compared with the convex line, to its right with the concave one,
    and the next round looks only at the part between two corners around the peak.
    """
    found, first, last = 0.0, 0, len(x) - 1
    while first < last:
        part = slice(first, last + 1)
        at, low, high = x[part], before[part], after[part]
        below, above = _corners(at, low, True), _corners(at, high, False)
        under = np.interp(at, at[below], low[below])
        over = np.interp(at, at[above], high[above])
        corners = np.union1d(below, above)
        apart = (over - under)[corners]
        peak = corners[int(apart.argmax())]
        if apart.max() <= found * (1 + 1e-12):
            break
        left = int(below[np.searchsorted(below, peak, "right") - 1])
        right = int(above[np.searchsorted(above, peak)])
        found = max(
            found,
            (high - under)[:left].max(initial=0),
            (over - low)[right + 1 :].max(initial=0),
        )
        if (left, right) == (0, last - first):
            break
        first, last = first + left, first + right
    return float(found)


def _corners(x: Floats, y: Floats, convex: bool) -> NDArray[np.int64]:
    """Where the convex line below the points, or the concave one above, has corners.

    Its slopes are the slopes between the points, averaged until they only rise (or only
    fall).
    """
    wide = np.maximum(np.diff(x), 1e-300)
    with np.errstate(over="ignore"):
        slopes = np.minimum(np.diff(y) / wide, 1e300)
    found = optimize.isotonic_regression(slopes, weights=wide, increasing=convex)
    return np.asarray(found.blocks, np.int64)


def dip_p(value: float, count: int) -> tuple[float, str | None]:
    """How often evenly distributed values have a larger dip, from the table."""
    if value <= 0.5 / count:  # no dip is smaller
        return 1.0, None
    sizes = np.array([*_TABLE], np.float64)
    points = [
        float(np.interp(math.log(count), np.log(sizes), column))
        for column in zip(*_TABLE.values(), strict=True)
    ]
    return _from_table(math.sqrt(count) * value, _TAILS, points)


CATALOGUE: tuple[Entry, ...] = (
    Entry("Test for several peaks", "Do the values have more than one peak?",
          "ts.stat.dip(x)", "", "", "diptest::dip.test",
          ("Hartigan", "dip test", "bimodal", "multimodal", "unimodal", "modality")),
)  # fmt: skip
