"""``combine(height_ratios=)``: how high the rows are, and a size that is not used."""

from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import tabsummary as ts
from tabsummary import InputError, SummaryWarning

BABIES = pd.read_csv(Path(__file__).parents[2] / "docs/examples/data/births.csv")
WIDE = ts.plot.histogram(BABIES, "birth_weight")
BOXES = ts.plot.boxplot(BABIES, "birth_weight", by="smokes")


def rows(whole) -> list[float]:
    """How high the rows are, from the top."""
    placed = iter(whole._sheet()[1])
    out = []
    for row in whole._rows:
        here = [next(placed) for _ in row]
        top = max(p.at[1] + p.page.height for p in here)
        out.append(top - min(p.at[1] for p in here))
    return out


@pytest.mark.parametrize("letters", [False, True])
def test_the_rows_share_a_given_height(letters) -> None:
    whole = ts.plot.combine([[WIDE], [BOXES]], height_ratios=[2, 1], letters=letters)
    a, b = rows(whole.layout(height=9))
    assert a == pytest.approx(2 * b, abs=0.5)
    assert whole.layout(height=9)._sheet()[0].height == pytest.approx(9 * 72)


def test_without_a_height_the_figure_stays_as_high_as_it_was() -> None:
    a, b = rows(ts.plot.combine([[WIDE], [BOXES]], height_ratios=[2, 1]))
    assert a == pytest.approx(2 * b, abs=0.5)
    assert a + b == pytest.approx(sum(rows(ts.plot.combine([[WIDE], [BOXES]]))), abs=1)
    even = ts.plot.combine([[WIDE], [WIDE]], height_ratios=[1, 1])
    same = ts.plot.combine([[WIDE], [WIDE]])
    assert rows(even) == pytest.approx(rows(same), abs=0.5)


def test_without_a_height_a_row_that_needs_more_room_gets_it() -> None:
    a, b = rows(ts.plot.combine([[WIDE], [BOXES]], height_ratios=[12, 1]))
    assert a == pytest.approx(12 * b, abs=0.5)
    assert a + b > sum(rows(ts.plot.combine([[WIDE], [BOXES]]))) + 10


def test_heights_and_widths_together() -> None:
    whole = ts.plot.combine([[WIDE, BOXES], [BOXES, WIDE]], width_ratios=[2, 1],
                            height_ratios=np.array([1, 3]))  # fmt: skip
    a, b = rows(whole.layout(width=11, height=10))
    assert b == pytest.approx(3 * a, abs=0.5)
    _, placed = whole.layout(width=11, height=10)._sheet()
    assert placed[0].page.width == pytest.approx(2 * placed[1].page.width)


def test_too_low_says_the_height_that_is_enough() -> None:
    whole = ts.plot.combine([[WIDE], [BOXES]], height_ratios=[6, 1])
    with pytest.raises(InputError, match="height=") as error:
        whole.layout(height=5).notes  # noqa: B018
    size = float(str(error.value).split("height=")[1].split(")")[0])
    a, b = rows(whole.layout(height=size))
    assert a == pytest.approx(6 * b, abs=0.5)
    assert size > 5


@pytest.mark.parametrize(
    "height_ratios",
    [[1], [1, 2, 3], [1, 0], [1, -1], [1, True], [1, "2"], 2, "21", [1, float("nan")],
     [1, float("inf")], [], {1: 2, 2: 1}],
)  # fmt: skip
def test_heights_has_a_number_for_each_row(height_ratios) -> None:
    says = r"height_ratios= has a number above 0 for each row, such as \[1, 1\]"
    with pytest.raises(InputError, match=says):
        ts.plot.combine([[WIDE], [BOXES]], height_ratios=height_ratios)


@pytest.mark.parametrize("width_ratios", [2, [1, float("nan")], [1, 2, 3], []])
def test_widths_has_a_number_for_each_figure(width_ratios) -> None:
    with pytest.raises(
        InputError, match=r"width_ratios= has a number above 0 .*\[1, 1\]"
    ):
        ts.plot.combine([WIDE, BOXES], width_ratios=width_ratios)


def test_the_word_of_other_tools() -> None:
    with pytest.raises(InputError, match="Write height_ratios="):
        ts.plot.combine([[WIDE], [BOXES]], heights=[2, 1])


@pytest.mark.parametrize("size", [{"width": 3}, {"height": 3}])
def test_the_size_of_one_figure_is_not_used_and_a_warning_says_so(size) -> None:
    small = BOXES.layout(**size)
    with pytest.warns(SummaryWarning) as said:
        whole = ts.plot.combine([[small], [small]])
    (one,) = said
    for word in ("height_ratios=", "width_ratios=", ".layout()"):
        assert word in str(one.message)
    assert one.filename == __file__
    assert rows(whole) == rows(ts.plot.combine([[BOXES], [BOXES]]))


def test_a_number_of_columns_is_used_without_a_word() -> None:
    three = ts.plot.histogram(BABIES, "birth_weight", panels="smokes").layout(columns=1)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        ts.plot.combine([[three], [BOXES.layout(height="auto")]]).notes  # noqa: B018
