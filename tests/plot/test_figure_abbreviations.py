"""The last note of a figure explains the short forms that the figure prints."""

from __future__ import annotations

import pandas as pd
import pytest

import tabsummary as ts
from tabsummary._abbreviations import of_figure

LAB = pd.DataFrame(
    {
        "id": [1, 2, 3, 4, 5, 6] * 2,
        "arm": ["A", "A", "A", "B", "B", "B"] * 2,
        "week": [1] * 6 + [2] * 6,
        "value": [1.0, 2, 4, 3, 5, 4, 2, 3, 6, 5, 7, 8],
    }
)
BEST = pd.DataFrame(
    {"id": range(1, 7), "change": [-60, -20, 5, 30, -10, 12.0],
     "best": ["PR", "SD", "SD", "PD", "SD", "NE"]}
)  # fmt: skip


def means(**words):
    data = {"id": "id", "by": "arm", "time": "week"}
    return ts.plot.concentration(LAB, "value", **(data | words))


def test_a_figure_does_not_explain_what_every_reader_knows():
    """CI, SD, n and N."""
    for plot in (means(), means(stats="mean (sd)")):
        assert plot.notes and not any("Abbreviation" in n for n in plot.notes)


@pytest.mark.parametrize("short", ["SD", "NE"])
def test_a_response_with_the_name_of_a_statistic_is_not_explained(short):
    plot = ts.plot.waterfall(BEST, "change", id="id", color="best")
    drawn = [t.label for s in plot._draft.sections for t in s.entries]
    assert any(short in text for text in drawn)
    assert not any("standard" in n or "estimable" in n for n in plot.notes)


def test_a_note_that_defines_it_is_enough():
    line = "Abbreviations: NE, not estimable; SD, standard deviation."
    assert of_figure(["NE", "Mean (SD)"], [line]) == line
    assert of_figure(["NE"], [line]) == "Abbreviation: NE, not estimable."
    assert of_figure(["NE"], ["NE = not enough subjects.", line]) == ""
