"""The order of events in figures, and the note on a missing group.

They stood beside tests of the old tables. All orders are counted by hand.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

import tabsummary as ts

WHO = {
    "Ache": [0, 5, 6, 7],
    "Dizzy": [0, 1, 5],
    "Rash": [0, 1, 2, 5],
    "Itch": [3, 4, 5, 8, 9],
    "Spot": [0],
}
EVENTS = pd.DataFrame([{"id": i, "term": t} for t, who in WHO.items() for i in who])
PEOPLE = pd.DataFrame({"id": range(10), "arm": ["A"] * 5 + ["B"] * 5})
STUDY = ts.subject_data(PEOPLE, id="id", by="arm")


@pytest.mark.parametrize("name", ["bars", "butterfly", "dots", "radar", "heatmap"])
def test_both_directions(name: str) -> None:
    """All: Itch 5, Ache 4, Rash 4, Dizzy 3, Spot 1. B: Ache 3, Itch 3. A: 1 and 2."""

    def order(**said: Any) -> list[str]:
        found = getattr(STUDY.plot, name)(EVENTS, "term", **said).numbers
        column = next(c for c in found.columns if set(found[c]) >= {*WHO})
        return [*dict.fromkeys(found[column])]

    up = ["Spot", "Dizzy", "Ache", "Rash", "Itch"]
    assert order(sort="frequency", ascending=True) == up
    assert order(sort="alphabetical", ascending=False)[0] == "Spot"
    assert order(sort_by=["B", "A"], ascending=[False, True])[:2] == ["Ache", "Itch"]


def test_the_effect() -> None:
    """B minus A, of 5 each: Ache +2, Itch +1, Dizzy -1, Spot -1, Rash -2."""

    def order(**said: Any) -> list[str]:
        plot = STUDY.plot.dots(EVENTS, "term", **said)
        plot = plot.add_comparison("difference (ci)", reference="A")
        return [*dict.fromkeys(plot.numbers["name"])]

    assert order(ascending=True) == ["Rash", "Dizzy", "Spot", "Itch", "Ache"]
    assert order() == ["Ache", "Itch", "Dizzy", "Spot", "Rash"]
    with pytest.raises(ts.InputError, match="True or False"):
        order(ascending="up")


def test_heatmap_of_means_has_no_direction() -> None:
    data = EVENTS.assign(body="Skin")
    with pytest.raises(ts.InputError, match="ascending="):
        ts.plot.heatmap(data, "id", rows="term", columns="body", ascending=True)


@pytest.mark.parametrize("id", ["id", None])
def test_a_missing_group_is_named_with_its_label(id: str | None) -> None:
    people = pd.DataFrame({"id": range(8), "DIET": ["HIGH", None, "LOW", "LOW"] * 2})
    people = people.assign(y=range(8))
    plot = ts.plot.boxplot(people, "y", by="DIET", id=id, labels={"DIET": "Diet"})
    assert "2 subjects with missing diet" in "\n".join(plot.notes)
