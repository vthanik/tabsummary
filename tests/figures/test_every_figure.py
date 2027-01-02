"""Rules that every figure follows, over every figure that they hold for.

What no test here sees: that a figure reads well. Look at the pictures for that.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
import pytest
from looking import faults

import tabsummary as ts
from tabsummary import InputError

N = 60
RNG = np.random.default_rng(3)
PEOPLE = pd.DataFrame(
    {
        "id": range(N),
        "arm": [f"Arm {'ABC'[i % 3]}" for i in range(N)],
        "x": RNG.uniform(10, 40, N).round(1),
        "days": RNG.integers(5, 300, N),
        "end": RNG.integers(0, 3, N),
        "dose": [(0, 5, 10, 20)[i // 3 % 4] for i in range(N)],
        "stage": [("II", "III", "IV")[i // 5 % 3] for i in range(N)],
        "start": 0,
    }
)
PEOPLE["y"] = (PEOPLE["x"] * RNG.uniform(0.8, 1.3, N)).round(1)
PEOPLE["change"] = (PEOPLE["y"] - 28).round(1)
PEOPLE["ill"] = np.where(PEOPLE["y"] + RNG.normal(0, 8, N) > 25, "yes", "no")
PEOPLE["gap"] = PEOPLE["x"].where(PEOPLE["x"] > 20)
VISITS = pd.concat(
    [PEOPLE.assign(week=w, y=PEOPLE["y"] + w / 4) for w in (0, 4, 8)]
).reset_index(drop=True)
EVENTS = pd.DataFrame(
    [
        {"id": i, "term": term, "grade": ("Mild", "Severe")[i % 2]}
        for i in range(N)
        for k, term in enumerate(("Rash", "Cough", "Pain"))
        if (i + k) % (k + 2) == 0
    ]
)
LIVER = PEOPLE.melt(["id", "arm"], ["x", "y"], "test").replace(
    {"x": "ALT", "y": "BILI"}
)
TIME = {"time": "days", "event": {"end": 1}}


def people(name: str, *what: Any, data: Any = PEOPLE, **more: Any) -> Any:
    return lambda data=data, **w: getattr(ts.plot, name)(
        data, *what, **{"id": "id", "by": "arm", **more, **w}
    )


def events(name: str, *what: Any, **more: Any) -> Any:
    def draw(where: Any = None, **w: Any) -> Any:
        # where= would pick rows of the events, not of the subjects
        subjects = ts.subject_data(PEOPLE, id="id", by="arm", where=where)
        return getattr(ts.plot, name)(EVENTS, *what, subject_data=subjects, **more, **w)

    return draw


FIGURES: dict[str, Callable[..., Any]] = {
    "bars": events("bars", "term"),
    "bland_altman": people("bland_altman", "x", "y"),
    "boxplot": people("boxplot", "y"),
    "concentration": people("concentration", "y", x="week", data=VISITS),
    "cumulative_incidence": people(
        "cumulative_incidence", **TIME, competing={"end": 2}
    ),
    "dose_response": people("dose_response", "y", x="dose"),
    "dots": events("dots", "term"),
    "ecdf": people("ecdf", "x"),
    "hazard": people("hazard", **TIME),
    "histogram": people("histogram", "x"),
    "hys_law": people(
        "hys_law",
        "value",
        data=LIVER,
        parameter="test",
        liver="ALT",
        bilirubin="BILI",
        uln=20,
    ),
    "lines": people("lines", "y", x="week", data=VISITS),
    "means": people("means", "y", x="week", data=VISITS),
    "pairs": people("pairs", ["x", "y", "days"]),
    "qq": people("qq", "x"),
    "radar": events("radar", "term"),
    "roc": people("roc", "x", event={"ill": "yes"}),
    "scatter": people("scatter", "x", "y"),
    "spider": people("spider", "y", x="week", data=VISITS),
    "survival": people("survival", **TIME),
    "volcano": events("volcano", "term", reference="Arm A"),
    "waterfall": people("waterfall", "change"),
}
"""Every figure whose groups have a color."""
OTHERS: dict[str, Callable[..., Any]] = {
    "butterfly": lambda: events("butterfly", "term")(
        where={"arm": ["Arm A", "Arm B"]}
    ),
    "flow": lambda: ts.plot.flow(PEOPLE, id="id", by="arm"),
    "forest": lambda: ts.plot.forest(
        pd.DataFrame({"who": ["A", "B"], "hr": [0.8, 1.1], "lo": [0.6, 0.7],
                      "hi": [1.1, 1.6]}),
        label="who", estimate="hr", conf_low="lo", conf_high="hi",
    ),
    "heatmap": lambda: ts.plot.heatmap(PEOPLE, ["x", "y", "days"], id="id"),
    "missing": lambda: ts.plot.missing(PEOPLE, ["gap", "y"], id="id"),
    "sankey": lambda: ts.plot.sankey(PEOPLE, ["stage", "ill"], id="id"),
    "shift": lambda: ts.plot.shift(PEOPLE, "y", baseline="x", id="id", by="arm",
                                   uln=35),
    "states": lambda: ts.plot.states(
        PEOPLE, "stage", start="start", end="days", id="id"
    ),
    "sunburst": lambda: ts.plot.sunburst(EVENTS, ["grade", "term"], id="id"),
    "swimmer": lambda: ts.plot.swimmer(PEOPLE.head(12), "days", id="id"),
    "upset": lambda: ts.plot.upset(EVENTS, "term", id="id"),
    "venn": lambda: ts.plot.venn(EVENTS, "term", id="id"),
    "profile": lambda: ts.plot.profile(
        VISITS, 1, id="id", panels={"Test": {"value": "y", "day": "week"}}
    ),
    "timeline": lambda: ts.plot.timeline(
        PEOPLE, 1, id="id", bars={"start": "start", "end": "days"}
    ),
}  # fmt: skip


def colors(plot: Any) -> dict[str, Any]:
    """The color of each group."""
    return {
        mark.group: mark.own["color"]
        for page in plot._pages()
        for panel in page._spec.panels
        for mark in panel.marks
        if mark.group and "color" in mark.own and mark.part != "error_bars"
    }


def test_no_figure_is_forgotten() -> None:
    known = {*FIGURES, *OTHERS, "Figure", "Combined", "combine"}
    assert known == {*ts.plot.__all__}


@pytest.mark.parametrize("name", FIGURES)
def test_a_group_keeps_its_color_when_another_is_left_out(name: str) -> None:
    every, some = (
        colors(FIGURES[name](**w)) for w in ({}, {"where": {"arm": ["Arm A", "Arm C"]}})
    )
    assert "Arm C" in some and "Arm B" not in some
    assert some == {k: every[k] for k in some}
    assert len({*every.values()}) == len(every)


@pytest.mark.parametrize("name", [*FIGURES, *OTHERS])
def test_no_text_is_cut_or_covered(name: str) -> None:
    for page in {**FIGURES, **OTHERS}[name]()._pages():
        found = faults(page._layout_of())
        if name == "radar":  # its labels stand around the circle, in the square
            found = [f for f in found if not f.endswith("lies in a plot")]
        assert found == []


@pytest.mark.parametrize("name", ["hys_law", "radar"])
def test_large_letters_on_a_small_page_do_not_meet(name: str) -> None:
    plot = FIGURES[name]().layout(width=3.5).font(fontsize=12)
    found = faults(plot._layout_of())
    assert [f for f in found if not f.endswith("lies in a plot")] == []


def test_a_ring_of_the_user_without_room_has_a_note() -> None:
    plot = FIGURES["radar"]().layout(width=3.5).font(fontsize=12)
    plot = plot.y_axis(ticks=[*range(0, 101, 10)])
    found = faults(plot._layout_of())
    assert [f for f in found if not f.endswith("lies in a plot")] == []
    assert any("without a number, for lack of space" in n for n in plot.notes)


@pytest.mark.parametrize("name", FIGURES)
def test_a_choice_without_rows_is_an_error(name: str) -> None:
    with pytest.raises(InputError, match=r"no rows are left|nobody is left"):
        FIGURES[name](where={"id": ">1000"})
