"""The rows of numbers below the axis: own headings, and names with two lines."""

from __future__ import annotations

from typing import Any

import pytest
from reading import words
from test_rules import PEOPLE

import tabsummary as ts
from tabsummary import InputError

TWO = {"arm": {"Placebo": "Arm A", "Drug\n54 mg": "Arm B", "Drug\n81 mg": "Arm C"}}
SAID: dict[str, Any] = {"id": "id", "by": "arm"}


def test_states_take_a_dictionary_too() -> None:
    plot = ts.plot.states(
        PEOPLE.assign(start=0), "stage", start="start", end="days", id="id",
        numbers_below={"at risk": "Followed"},
    )  # fmt: skip
    assert "Followed" in words(plot.pages[0])
    assert "Number at risk" not in words(plot.pages[0])


def test_a_page_that_is_too_low_for_its_texts_stops() -> None:
    """Of any figure: matplotlib only warns, and draws the texts over each other."""
    plot = ts.plot.qq(PEOPLE, "x", **SAID, size=(7.2, 1))
    with pytest.raises(InputError, match="size="):
        plot._bytes(plot.pages[0], "png", 60, True)
