"""The rows of numbers below the axis: own headings, and names with two lines."""

from __future__ import annotations

from typing import Any

import pytest
from reading import check_readable, texts, words
from test_rules import PEOPLE, UP, VISITS

import tabular_summary as ts
from tabular_summary import InputError

TWO = {"arm": {"Placebo": "Arm A", "Drug\n54 mg": "Arm B", "Drug\n81 mg": "Arm C"}}
SAID: dict[str, Any] = {"id": "id", "by": "arm"}


def curves(name: str, **more: Any) -> Any:
    more = {"time": "days", **UP, **SAID, **more}
    if name == "cumulative_incidence":
        more["competing"] = {"end": 2}
    return getattr(ts.plot, name)(PEOPLE, **more)


@pytest.mark.parametrize("name", ["survival", "cumulative_incidence", "hazard"])
def test_a_dictionary_gives_the_headings(name: str) -> None:
    said = {"at risk": "Still followed", "events": "Deaths so far"}
    plot = curves(name, numbers_below=said)
    shown = words(plot.pages[0])
    assert {"Still followed", "Deaths so far"} <= {*shown}
    assert not {"Number at risk", "Cumulative events"} & {*shown}
    plain = words(curves(name, numbers_below=["at risk", "events"]).pages[0])
    assert len(plain) == len(shown)
    with pytest.raises(InputError, match="'at rsk' is not known"):
        curves(name, numbers_below={"at rsk": "Followed"})


def test_a_dictionary_gives_the_headings_at_visits() -> None:
    said = {"n": "Subjects left", "mean (sd)": "Average"}
    for name in ("means", "lines", "boxplot"):
        draw = getattr(ts.plot, name)
        plot = draw(VISITS, "value", time="visit", **SAID, numbers_below=said)
        shown = words(plot.pages[0])
        assert {"Subjects left", "Average"} <= {*shown}
        assert "Number of subjects" not in shown


def test_states_take_a_dictionary_too() -> None:
    plot = ts.plot.states(
        PEOPLE.assign(start=0), "stage", start="start", end="days", id="id",
        numbers_below={"at risk": "Followed"},
    )  # fmt: skip
    assert "Followed" in words(plot.pages[0])
    assert "Number at risk" not in words(plot.pages[0])


@pytest.mark.parametrize("panels", [None, "stage"])
@pytest.mark.parametrize("name", ["survival", "cumulative_incidence", "hazard"])
def test_names_with_two_lines_have_room(name: str, panels: str | None) -> None:
    plot = curves(name, levels=TWO, panels=panels, numbers_below=["at risk", "events"])
    check_readable(plot)
    _rows_stand_beside_their_names(plot)


@pytest.mark.parametrize("name", ["means", "lines", "concentration", "boxplot"])
def test_names_with_two_lines_have_room_at_visits(name: str) -> None:
    data = VISITS.merge(PEOPLE[["id", "stage"]])
    draw, time = getattr(ts.plot, name), "week" if name == "concentration" else "visit"
    for panels in (None, "stage")[: 1 if name == "concentration" else 2]:
        plot = draw(
            data, "value", time=time, **SAID, levels=TWO, panels=panels,
            numbers_below=["n", "mean (sd)"],
        )  # fmt: skip
        check_readable(plot)
        if panels is None:
            _rows_stand_beside_their_names(plot)


def _rows_stand_beside_their_names(plot: Any) -> None:
    """The middle of each name is the middle of a row of numbers."""
    page = plot.pages[0]
    box = {id(t): t.get_window_extent() for t in texts(page)}
    ax = page.axes[0]
    names = [t for t in ax.texts if t.get_text() == "Drug\n81 mg"]
    assert names
    for name in names:
        middle = (box[id(name)].y0 + box[id(name)].y1) / 2
        beside = [
            t for t in ax.texts
            if t.get_text()[:1].isdigit() and box[id(t)].y0 < middle < box[id(t)].y1
        ]  # fmt: skip
        assert len(beside) > 2


def test_a_size_without_room_for_the_rows_stops() -> None:
    """Rows of numbers never fall off the page."""
    rows = ["n", "mean", "sd", "min", "q1", "median", "q3", "max"]
    said = {"time": "visit", **SAID, "numbers_below": rows}
    with pytest.raises(InputError, match=r"size=.*size=\(9.4, \d+\.\d\)"):
        ts.plot.boxplot(VISITS, "value", **said, size=(9.4, 4))
    fits = ts.plot.boxplot(VISITS, "value", **said)
    check_readable(fits)
    assert "Max" in words(fits.pages[0])


def test_a_page_that_is_too_low_for_its_texts_stops() -> None:
    """Of any figure: matplotlib only warns, and draws the texts over each other."""
    plot = ts.plot.means(VISITS, "value", time="visit", **SAID, size=(7.2, 1.6))
    with pytest.raises(InputError, match="size="):
        plot._bytes(plot.pages[0], "png", 60, True)
