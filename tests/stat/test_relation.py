"""The shape of a column and the smooth line, against R.

``validation/derive/relation.R`` makes the numbers.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

import numpy as np
import pytest

from tabsummary._errors import InputError
from tabsummary.stat import relation as S

ROOT = Path(__file__).parents[2] / "validation"
ROWS = list(csv.DictReader((ROOT / "expected/relation.csv").read_text().splitlines()))
PEOPLE = list(csv.DictReader((ROOT / "data/plot_people.csv").read_text().splitlines()))
LABS = list(csv.DictReader((ROOT / "data/plot_labs.csv").read_text().splitlines()))
AGE = [float(r["age"]) for r in PEOPLE if r["group"] == "Placebo"]


def want(test: str, element: str) -> tuple[list[float], float]:
    rows = [
        r
        for r in ROWS
        if r["test"] == test and r["element"].rstrip("0123456789") == element
    ]
    assert rows
    return [float(r["value"]) for r in rows], max(float(r["tolerance"]) for r in rows)


def same(have: object, test: str, element: str) -> None:
    values, tolerance = want(test, element)
    assert np.asarray(have) == pytest.approx(values, rel=0, abs=tolerance)


def test_cumulative_as_r() -> None:
    steps = S.cumulative(AGE)
    same(steps.value, "cumulative", "value")
    same(steps.proportion, "cumulative", "share")


def test_cumulative_counts_as_a_loop() -> None:
    steps = S.cumulative([*AGE, None])
    for at in (0, 55, 70, 70.5, 88, 200):
        assert steps.up_to(at) == sum(v <= at for v in AGE)
        assert steps.from_(at) == sum(v >= at for v in AGE)


@pytest.mark.parametrize(("test", "level"), [("qq 0.95", 0.95), ("qq 0.90", 0.90)])
def test_normal_plot_as_r(test: str, level: float) -> None:
    x = AGE if level == 0.95 else AGE[:9]
    plot = S.normal_plot(x, level)
    same(plot.expected, test, "expected")
    same(plot.low, test, "low")
    same(plot.high, test, "high")
    assert plot.value.tolist() == sorted(x)
    assert plot.line([0, 1]) == pytest.approx(
        [np.mean(x), np.mean(x) + np.std(x, ddof=1)]
    )


@pytest.mark.parametrize("degree", [1, 2])
@pytest.mark.parametrize("span", [0.5, 0.75])
def test_smooth_as_r(degree: int, span: float) -> None:
    first = LABS[0]["test"]
    rows = [r for r in LABS if r["week"] == "2" and r["test"] == first and r["change"]]
    y = [float(r["value"]) for r in rows]
    x = [float(r["value"]) - float(r["change"]) for r in rows]
    at, line = S.smooth(x, y, [8, 12.5, 17, 25, 40], span=span, degree=degree)
    same(line, f"smooth {degree} {span:g}", "y")
    assert at.tolist() == [8, 12.5, 17, 25, 40]


def test_smooth_of_a_line_is_the_line() -> None:
    x = np.arange(30.0)
    at, line = S.smooth(x, 3 - 2 * x)
    assert len(at) == 100
    assert line == pytest.approx(3 - 2 * at)


def test_odd_input() -> None:
    assert S.cumulative([]).n == 0 and len(S.cumulative([]).proportion) == 0
    one = S.normal_plot([4.0])
    assert one.mean == 4 and math.isnan(one.sd) and np.isnan(one.low).all()
    assert len(S.normal_plot([]).value) == 0
    assert np.isnan(S.smooth([1, 2], [3, 4], [1.5])[1]).all()
    assert np.isnan(S.smooth([1] * 9, range(9), [1])[1]).all()
    many = S.smooth([1] * 9 + [2, 3, 4], range(12), [1], span=0.5)[1]
    assert many == pytest.approx([4])
    with pytest.raises(InputError, match="pairs"):
        S.smooth([1, 2, 3], [1, 2])
    with pytest.raises(InputError, match="proportion of the points"):
        S.smooth([1, 2, 3], [1, 2, 3], span=2)
    with pytest.raises(InputError, match="1 or 2"):
        S.smooth([1, 2, 3], [1, 2, 3], degree=3)
