"""``levels=`` also names columns of the other tables that belong to a figure."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pandas as pd
import polars as pl
import pytest
from reading import words

import tabsummary as ts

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
    "timeline": lambda p, e: p.timeline(
        [0, 2, 3], bars={"start": "best", "end": "weeks"}, **marks(p, e, day="from")
    ),
}


@pytest.mark.parametrize("engine", [lambda x: x, pl.from_pandas], ids=["pandas", "pl"])
@pytest.mark.parametrize("name", [*FIGURES])
def test_marks(name: str, engine: Any) -> None:
    trial = ts.subject_data(engine(PEOPLE), id="id", by="arm")
    seen = words(FIGURES[name](trial.plot, engine).figure)
    assert "Event: Not strong" in seen and "Event: Strong" in seen
    assert not any("mild" in t or "bad" in t for t in seen)
