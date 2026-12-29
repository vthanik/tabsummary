"""``"text"`` in ``marks=``: a text beside each symbol."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from reading import check_readable, words

import tabular_summary as ts
from tabular_summary import InputError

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


def test_the_text_stands_at_its_symbol() -> None:
    plot = ts.plot.swimmer(PEOPLE, "days", id="id", marks={"Event": MARK})
    check_readable(plot)
    marks = plot.numbers[plot.numbers["part"] == "mark"]
    assert marks["text"].tolist() == ["Rash", "Fever, Itch", "Cough", "Pain"]
    found = _places(plot)
    for text, day in zip(marks["text"], marks["start"], strict=True):
        assert found[text][0] == day


def test_a_moved_symbol_takes_its_text_along() -> None:
    near = EVENTS.assign(day=[10, 11, 12, 20, 85])
    plot = ts.plot.swimmer(
        PEOPLE, "days", id="id", marks={"Event": {**MARK, "data": near}}
    )
    check_readable(plot)
    texts = _places(plot)
    heights = {texts[t][1] for t in ("Rash", "Itch", "Fever")}
    assert len(heights) == 3
    dots = {round(float(v.get_ydata()[0]), 6) for v in plot.axes.lines
            if len(v.get_xdata()) == 1}  # fmt: skip
    assert {round(h, 6) for h in heights} <= dots


def test_other_figures() -> None:
    said: dict[str, Any] = {"id": "id", "marks": {"Event": MARK}}
    bars = {"Drug": {"end": "days"}}
    text = words(ts.plot.timeline(PEOPLE, 1, bars=bars, **said).pages[0])
    assert {"Rash", "Fever, Itch"} <= {*text}
    lines = pd.DataFrame({"id": [1, 1, 2], "t": [0, 90, 0], "v": [0.0, 5, 0]})
    said["marks"]["Event"] = {**MARK, "data": EVENTS[EVENTS["id"] == 1]}
    text = words(ts.plot.spider(lines, "v", "t", **said).pages[0])
    assert {"Rash", "Fever, Itch"} <= {*text}
    named = {"High": {"where": {"last": ">4"}, "text": "id"}}
    plot = ts.plot.scatter(PEOPLE, "base", "last", id="id", marks=named)
    assert "2" in words(plot.pages[0])
    plot = ts.plot.shift(PEOPLE, "last", id="id", start="base", marks=named)
    check_readable(plot)
    ax = plot.axes
    text = next(t for t in ax.texts if t.get_text() == "2" and t.get_visible())
    at = ax.transData.transform((2, 5)) * 72 / ax.figure.dpi
    assert abs(text.get_position()[0] * 72 - at[0]) < 12


def test_texts_without_room_are_counted() -> None:
    same = pd.DataFrame({"id": [*range(60)], "x": 1.0, "y": 1.0})
    said = {"All": {"where": {"x": 1}, "text": "id"}}
    plot = ts.plot.scatter(same, "x", "y", id="id", marks=said, size=(3, 3))
    assert "marked points not labeled" in " ".join(plot.notes)


def test_errors() -> None:
    with pytest.raises(InputError, match="'trm'"):
        ts.plot.swimmer(PEOPLE, "days", id="id", marks={"E": {**MARK, "text": "trm"}})
    with pytest.raises(InputError, match='"text" has no room'):
        ts.plot.waterfall(PEOPLE, "last", id="id", marks={"E": {"text": "id"}})
