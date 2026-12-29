"""``levels=`` also names columns of the other tables that belong to a figure."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pandas as pd
import polars as pl
import pytest
from reading import words

import tabular_summary as ts
from tabular_summary import InputError

PEOPLE = pd.DataFrame(
    {"id": range(8), "arm": list("AB") * 4, "weeks": range(10, 18), "best": range(8)}
)
VISITS = pd.DataFrame(
    {"id": [i for i in range(8) for _ in range(3)], "day": [0, 5, 9] * 8}
)
VISITS["size"] = range(24)
EVENTS = pd.DataFrame(
    {
        "id": [0, 1, 2, 3, 4, 5, 6],
        "from": [1, 2, 3, 1, 2, 3, 4],
        "to": [4, 5, 6, 7, 8, 9, 9],
        "sev": ["mild", "mild", "bad", "worse", "mild", "bad", "mild"],
    }
)
SAID = {"sev": {"Not strong": "mild", "Strong": ["bad", "worse"]}}
Figure = Callable[..., Any]


def marks(plot: Any, engine: Any, **more: Any) -> dict[str, Any]:
    return {
        "marks": {"Event": {"data": engine(EVENTS), "split": "sev", **more}},
        "levels": SAID,
    }


FIGURES: dict[str, Callable[[Any, Any], Any]] = {
    "swimmer": lambda p, e: p.swimmer("weeks", **marks(p, e, day="from")),
    "waterfall": lambda p, e: p.waterfall("best", **marks(p, e)),
    "spider": lambda p, e: p.spider(
        e(VISITS), "size", "day", **marks(p, e, day="from")
    ),
    "timeline": lambda p, e: p.timeline(
        [0, 2, 3], bars={"start": "best", "end": "weeks"}, **marks(p, e, day="from")
    ),
}


@pytest.mark.parametrize("engine", [lambda x: x, pl.from_pandas], ids=["pandas", "pl"])
@pytest.mark.parametrize("name", [*FIGURES])
def test_marks(name: str, engine: Any) -> None:
    trial = ts.subject_data(engine(PEOPLE), id="id", by="arm")
    seen = words(FIGURES[name](trial.plot, engine).figure)
    # The legend counts subjects, but not in a figure of single subjects.
    few, many = ("", "") if name == "timeline" else (" (4)", " (3)")
    assert f"Event: Not strong{few}" in seen and f"Event: Strong{many}" in seen
    assert not any("mild" in t or "bad" in t for t in seen)


def test_colors_and_bars_of_another_table() -> None:
    plot = ts.subject_data(PEOPLE, id="id", by="arm").plot
    color = {"data": EVENTS, "value": "sev"}
    bars = {"data": EVENTS, "start": "from", "end": "to", "color": "sev"}
    for made in (
        plot.waterfall("best", color=color, levels=SAID),
        plot.spider(VISITS, "size", "day", color=color, levels=SAID),
        plot.swimmer("weeks", color=color, levels=SAID),
        plot.swimmer(bars, levels=SAID),
        plot.swimmer("weeks", inner_bars=bars, levels=SAID),
    ):
        seen = " ".join(words(made.figure))
        assert "Not strong" in seen and "Strong" in seen and "mild" not in seen


def test_a_column_that_is_nowhere_is_still_an_error() -> None:
    plot = ts.subject_data(PEOPLE, id="id", by="arm").plot
    said = {"data": EVENTS, "day": "from"}
    with pytest.raises(InputError, match="there is no column 'sew'"):
        plot.swimmer("weeks", marks={"Event": said}, levels={"sew": ["mild"]})
    with pytest.raises(InputError, match="marks="):
        plot.swimmer("weeks", marks=["Event"], levels={"arm": ["A", "B"]})


def test_levels_of_the_subjects_work_as_before() -> None:
    plot = ts.subject_data(PEOPLE, id="id", by="arm").plot
    said = {"data": EVENTS, "day": "from", "split": "sev"}
    made = plot.swimmer(
        "weeks",
        marks={"Event": said},
        levels={"arm": {"Drug": "A", "None": "B"}, **SAID},
    )
    seen = " ".join(words(made.figure))
    assert "Drug" in seen and "Event: Strong (3)" in seen
