"""The dip test: ``validation/expected/shape.csv``, and the definition of the dip."""

from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy.optimize import linprog

import tabsummary as ts
from tabsummary.stat import shape as S

FILE = Path(__file__).parents[2] / "validation/expected/shape.csv"
with FILE.open(encoding="utf-8") as f:
    EXPECTED = [*csv.DictReader(f)]

# Quality of 63 departments of statistics, Hartigan and Hartigan (1985).
FACULTY = [
    30, 33, 35, 36, 37, 37, 39, 39, 39, 39, 39, 40, 40, 40, 40, 41, 42, 43, 43, 43, 44,
    44, 45, 45, 46, 46, 47, 47, 48, 48, 48, 49, 50, 50, 51, 52, 52, 53, 53, 53, 53, 53,
    54, 54, 57, 57, 59, 60, 60, 60, 61, 61, 61, 61, 62, 62, 62, 62, 63, 66, 70, 72, 72,
]  # fmt: skip
MECHLER = [0.0198, 0.1961, 0.2898, 0.3184, 0.3687, 0.4336, 0.4987, 0.5661, 0.6530,
           0.7476, 0.8555]  # fmt: skip
DATA: dict[str, list[Any]] = {
    "faculty": FACULTY,
    "mechler with a tie": [0.0198, *MECHLER],
    "mechler": [*MECHLER, 0.9912],
    "mirror": [0, 2, 3, 5, 6],
    "yong lu": [1, *[2] * 9],
    "two points": [1, 1, 2, 2],
}


@pytest.mark.parametrize("row", EXPECTED, ids=lambda r: f"{r['test']} {r['element']}")
def test_expected(row: dict[str, str]) -> None:
    if row["test"] == "uniform 100":
        found = S.dip_p(float(row["element"].split()[-1]), 100)[0]
    else:
        answer = ts.stat.dip(DATA[row["test"]])
        found = {"dip": answer.statistic, "p": answer.p_value}[row["element"]]
    assert found == pytest.approx(float(row["value"]), abs=float(row["tolerance"]))


def nearest_with_one_peak(x: Any) -> float:
    """The dip from its definition, as a linear program for every place of the peak.

    The unknowns are a curve that is convex up to the peak and concave after it, with a
    jump only at the peak, and its largest distance to the distribution of ``x``.
    """
    v, often = np.unique(x, return_counts=True)
    after = often.cumsum() / often.sum()
    before, k, best = after - often / often.sum(), len(v), 1.0
    size = k + 2  # m + 1 heights before the jump, k - m after it, the distance
    for m in range(k):
        rows, limits = [], []

        def add(limit: float, at: dict[int, float], rows=rows, limits=limits) -> None:
            rows.append([at.get(i, 0.0) for i in range(size)])
            limits.append(limit)

        for i in range(k + 1):
            j = i if i <= m else i - 1  # two heights at the peak
            low = before[j] if i == m else after[j]
            high = after[j] if i == m + 1 else before[j]
            add(high, {i: 1, k + 1: -1})
            add(-low, {i: -1, k + 1: -1})
            if i:
                add(0, {i - 1: 1, i: -1})
        for first, last, sign in ((0, m, 1), (m + 1, k, -1)):
            at = v[: m + 1] if sign == 1 else v[m:]
            for i in range(first + 1, last):
                a, b = 1 / np.diff(at[i - first - 1 : i - first + 2])
                add(0, {i - 1: -sign * a, i: sign * (a + b), i + 1: -sign * b})
        goal = np.eye(size)[-1]
        found = linprog(goal, rows, limits, bounds=[(0, 1)] * size)
        best = min(best, found.fun)
    return max(best, 1 / (2 * len(x)))


@pytest.mark.parametrize("kind", ["even", "ties", "gaps", "two groups"])
def test_the_dip_is_the_distance_to_the_nearest_curve_with_one_peak(kind: str) -> None:
    rng = np.random.default_rng(7)
    for _ in range(40):
        n = int(rng.integers(4, 16))
        x = {
            "even": rng.random(n),
            "ties": rng.integers(0, 8, n).astype(float),
            "gaps": rng.integers(0, 30, n) ** 2.0,
            "two groups": rng.random(n) + 3 * (rng.random(n) < 0.5),
        }[kind]
        if len({*x}) > 1:
            assert ts.stat.dip(x).statistic == pytest.approx(nearest_with_one_peak(x))


def test_order_sign_and_unit_do_not_matter() -> None:
    own = ts.stat.dip(FACULTY)
    for other in (
        FACULTY[::-1],
        [-x for x in FACULTY],
        [x * 1e-9 + 5 for x in FACULTY],
    ):
        assert ts.stat.dip(other).statistic == pytest.approx(own.statistic)
    assert ts.stat.dip([*FACULTY, None]) == own


@pytest.mark.parametrize("x", [[], [1], [1, 2, 3], [5] * 9, [1, 2, 3, math.inf]])
def test_what_cannot_be_tested_is_nan_with_a_note(x: list[float]) -> None:
    answer = ts.stat.dip(x)
    assert math.isnan(answer.statistic or 0) and math.isnan(answer.p_value or 0)
    assert "four or more" in (answer.note or "")


def test_the_largest_range_and_the_smallest_step() -> None:
    assert ts.stat.dip([1.7e308, -1.7e308, 1, 2, 3]).statistic is not None
    assert ts.stat.dip([0, 1e-320, 1, 2, 3]).statistic == pytest.approx(0.1)


def test_the_ends_of_the_table() -> None:
    assert S.dip_p(1 / 200, 100) == (1.0, None)  # the smallest dip there is
    assert "below 0.001" in (ts.stat.dip([0, 1] * 50).note or "")
    rows = np.array([*S._TABLE.values()])
    assert rows.shape == (len(S._TABLE), len(S._TAILS))
    assert (np.diff(rows, axis=1) >= 0).all()


def test_the_table_comes_from_even_values() -> None:
    """A small part of ``tools/make_dip_table.py``, with other random numbers."""
    rng = np.random.default_rng(3)
    dips = [ts.stat.dip(rng.random(50)).p_value for _ in range(4000)]
    for share in (0.5, 0.1, 0.05):
        assert np.mean(np.array(dips) < share) == pytest.approx(share, abs=0.02)


def test_spread_values_lose_the_peaks_of_rounding_and_keep_the_others() -> None:
    x, often = np.unique(np.random.default_rng(1).binomial(100, 0.5, 5000),
                         return_counts=True)  # fmt: skip
    x = x.astype(float)
    assert S.dip_of(x, often) > 0.03 > 0.005 > S.smooth_dip(x, often, 1)
    two = np.array([0.0, 10.0])
    assert S.smooth_dip(two, np.array([5, 5]), 1) == pytest.approx(0.225)
