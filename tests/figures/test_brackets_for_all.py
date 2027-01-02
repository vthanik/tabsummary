"""``.add_bracket()`` without names: how high the brackets stand, and what it says."""

from itertools import pairwise

import numpy as np
import pandas as pd
import pytest
from looking import faults

import tabsummary as ts
from tabsummary._errors import InputError

WEEKS = ["Week 4", "Week 8", "Week 12", "Week 16"]
DATA = pd.DataFrame([
    {"arm": arm, "week": week, "test": test,
     "value": 10 + (7 * i + 3 * k + j) % 19 + 30 * (i == 0 and j == 2)}
    for test in ("ALT", "AST", "ALP") for j, week in enumerate(WEEKS)
    for k, arm in enumerate("ABC") for i in range(12)
])  # fmt: skip
SAME = pd.DataFrame({"arm": list("AABBCC") * 3, "value": [5, 5, 5, 5, 5, 7] * 3})
"""A and B hold 5 only, so their p-value cannot be estimated."""


def draw(data=DATA, reference="all pairs", **words):
    plot = ts.plot.boxplot(data, "value", by="arm", **words)
    return plot.add_comparison("p-value", reference=reference)


def lines_of(plot, panel):
    """The lines of the brackets above one panel."""
    page = plot._layout_of()
    box = next(p for p in page.plots if p.panel.name == panel)
    above = [p.bottom for p in page.plots if p.bottom > box.bottom + 1]
    return [
        s for s in page.strokes if s.part == "brackets" and abs(s.y - s.y2) < 0.01
        and box.left - 20 < s.x < box.left + box.wide
        and box.bottom < s.y < min(above, default=page.height)
    ]  # fmt: skip


def levels(plot, panel):
    """How high they stand, from below, and how many there are."""
    lines = lines_of(plot, panel)
    return sorted({round(s.y, 1) for s in lines}), len(lines)


@pytest.mark.parametrize(("to", "count", "most"), [("all pairs", 12, 6), ("A", 8, 4)])
def test_brackets_that_cannot_touch_share_a_level(to, count, most):
    """Three narrow panels: the texts of two neighbors are in each other's way.

    So each step of a visit needs two heights, and not one for each of the four visits:
    2 times 3 for all pairs, 2 times 2 for two comparisons with A.
    """
    plot = draw(reference=to, x="week", panels="test").add_bracket()
    assert faults(plot._layout_of()) == []
    for panel in ("ALT", "AST", "ALP"):
        heights, brackets = levels(plot, panel)
        assert brackets == count and len(heights) <= most
        assert all(b - a > 10 for a, b in pairwise(heights))


@pytest.mark.parametrize("width", [6, 7.2])
@pytest.mark.parametrize("to", ["A", "all pairs"])
def test_a_wide_bracket_stands_above_the_narrow_ones_within_it(to, width):
    plot = draw(reference=to, x="week", panels="test").layout(width=width).add_bracket()
    lines = lines_of(plot, "ALT")
    assert len(lines) == {"A": 8, "all pairs": 12}[to]
    for wide in lines:
        for one in lines:
            if one is not wide and wide.x < one.x + 0.1 and wide.x2 > one.x2 - 0.1:
                assert wide.y > one.y + 10


def test_a_second_call_stops():
    plot = draw(reference="A").add_bracket()
    with pytest.raises(InputError, match=r"have brackets already. Write .add_bracket"):
        plot.add_bracket()
    named = draw(reference="A").add_bracket("A", "B").add_bracket()
    assert len(named._spec.brackets) == len(plot._spec.brackets)
    other = draw(reference="A", x="week")
    both = other.add_bracket(x="Week 4").add_bracket(x="Week 8")
    assert len(both._spec.brackets) == 4


def test_without_a_comparison_the_message_shows_a_call_that_runs():
    plot = ts.plot.boxplot(DATA[DATA["week"] == "Week 4"], "value", by="arm",
                           panels="test")  # fmt: skip
    with pytest.raises(InputError, match="no groups were compared") as error:
        plot.add_bracket()
    call = str(error.value).partition("Write ")[2].partition(" before")[0]
    assert call == '.add_comparison("p-value", reference="A")'
    assert eval(f"plot{call}.add_bracket()")._spec.brackets
    alone = ts.plot.boxplot(DATA[DATA["week"] == "Week 4"], "value", panels="test")
    with pytest.raises(InputError, match=r"compares no groups\. Name two groups"):
        alone.add_bracket()


def test_a_comparison_without_a_result_is_named():
    plot = draw(SAME, reference="A")
    some = plot.add_bracket()
    assert len(some._spec.brackets) == 1
    assert "No bracket for A and B: not estimable." in some.notes
    with pytest.raises(InputError, match="'A' and 'B' were compared, and the result"):
        plot.add_bracket("A", "B")
    with pytest.raises(InputError, match="were compared, and the result is not"):
        draw(SAME[SAME["arm"] != "C"], reference="A").add_bracket()


def test_a_visit_without_a_result_is_named():
    data = pd.concat([
        SAME.assign(week="one"), SAME.assign(week="two", value=np.arange(18)),
    ])  # fmt: skip
    plot = draw(data, reference="A", x="week").add_bracket("A", "B")
    assert len(plot._spec.brackets) == 1
    assert "No bracket for A and B (one): not estimable." in plot.notes


@pytest.mark.parametrize(
    ("words", "says"),
    [
        ({"x": "Week 99"}, "'Week 99' is no place on the x axis"),
        ({"text": "{difference}"}, r"\{difference\} is not known"),
        ({"color": "blurple"}, "'blurple' is not a color"),
    ],
)
def test_another_mistake_is_not_taken_for_a_missing_comparison(words, says):
    with pytest.raises(InputError, match=says):
        draw(reference="A", x="week", panels="test").add_bracket(**words)
