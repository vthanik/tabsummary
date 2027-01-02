"""The word label in figures, as in tables."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

import tabsummary as ts
from tabsummary import InputError

ROWS = pd.DataFrame({
    "part": ["Sex", "Sex"], "label": ["Women", "Men"], "estimate": [0.6, 0.8],
    "conf_low": [0.4, 0.5], "conf_high": [0.9, 1.2],
})  # fmt: skip
PEOPLE = pd.DataFrame({"id": [1, 2, 3, 4], "arm": ["A", "B"] * 2})
EVENTS = pd.DataFrame({
    "id": [1, 2, 3], "class": ["Skin", "Skin", "Head"], "term": ["Rash", "Itch", "Ache"]
})  # fmt: skip


def dots(**more: Any) -> Any:
    words = {"id": "id", "by": "arm", "subject_data": PEOPLE, **more}
    return ts.plot.dots(EVENTS, "term", **words)


def test_the_label_of_a_panel() -> None:
    data = pd.DataFrame({"x": [1, 2, 3, 4], "y": [1, 2, 3, 4], "arm": ["A", "B"] * 2})
    plot = ts.plot.scatter(data, "x", "y", panels="arm")
    assert plot.panel_labels(color="navy") is not None
    with pytest.raises(AttributeError, match=r"panel_labels\(\)"):
        getattr(plot, "panel_headings")  # noqa: B009
    with pytest.raises(InputError, match=r"panel_labels\(\): .* no labels"):
        ts.plot.scatter(data, "x", "y").panel_labels(color="navy")


def test_rows_stand_in_sections() -> None:
    plot = ts.plot.forest(ROWS, row_groups="part")
    assert [*plot.numbers["row_group"]] == ["Sex", "Sex"]
    assert set(dots(row_groups="class").numbers["row_group"]) <= {"Skin", "Head"}


@pytest.mark.parametrize(
    "make",
    [
        lambda: ts.plot.forest(ROWS, heading="part"),
        lambda: dots(heading="class"),
    ],
)
def test_the_old_word_shows_the_new_one(make: Any) -> None:
    with pytest.raises(InputError, match="Write row_groups="):
        make()


def test_no_help_text_and_no_name_of_a_part_says_heading() -> None:
    from tabsummary.plot._nouns import NOUNS

    helps = {n: getattr(ts.plot, n).__doc__ or "" for n in ts.plot.__all__}
    figure = ts.plot.Figure
    helps |= {n: getattr(figure, n).__doc__ or "" for n in dir(figure) if n[0] != "_"}
    assert [k for k, v in helps.items() if "heading" in v.lower()] == []
    assert [k for k, v in NOUNS.items() if "heading" in f"{k} {v}".lower()] == []
