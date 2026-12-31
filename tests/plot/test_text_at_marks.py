"""``"text"`` in ``marks=``: a text beside each symbol."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from reading import check_readable, words

import tabsummary as ts
from tabsummary import InputError

PEOPLE = pd.DataFrame(
    {"id": [1, 2, 3], "days": [90, 60, 30], "base": [1.0, 2, 3], "last": [2.0, 5, 3]}
)
EVENTS = pd.DataFrame(
    {
        "id": [1, 1, 1, 2, 2],
        "day": [10, 40, 40, 20, 85],
        "term": ["Rash", "Itch", "Fever", "Cough", "Pain"],
    }
)
MARK: dict[str, Any] = {"data": EVENTS, "day": "day", "text": "term"}


def _places(plot: ts.plot.Figure) -> dict[str, tuple[float, float]]:
    """Where each text stands."""
    ax = plot.axes
    return {t.get_text(): t.xy for t in ax.texts if hasattr(t, "xy")}




def test_other_figures() -> None:
    said: dict[str, Any] = {"id": "id", "marks": {"Event": MARK}}
    bars = {"Drug": {"end": "days"}}
    text = words(ts.plot.timeline(PEOPLE, 1, bars=bars, **said).pages[0])
    assert {"Rash", "Fever, Itch"} <= {*text}
    named = {"High": {"where": {"last": ">4"}, "text": "id"}}
    plot = ts.plot.bland_altman(PEOPLE, "base", "last", id="id", marks=named)
    assert "2" in words(plot.pages[0])
    check_readable(plot)


def test_texts_without_room_are_counted() -> None:
    same = pd.DataFrame({"id": [*range(60)], "x": 1.0, "y": 1.0})
    said = {"All": {"where": {"x": 1}, "text": "id"}}
    plot = ts.plot.bland_altman(same, "x", "y", id="id", marks=said, size=(3, 3))
    assert "marked points not labeled" in " ".join(plot.notes)


def test_errors() -> None:
    with pytest.raises(InputError, match="'trm'"):
        ts.plot.timeline(PEOPLE, 1, bars={"Drug": {"end": "days"}}, id="id",
                         marks={"E": {**MARK, "text": "trm"}})  # fmt: skip
