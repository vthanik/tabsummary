"""A class of ``levels=`` is a range of dates, as in ``where=``.

All expected numbers are counted by hand.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import pandas as pd
import polars as pl
import pytest

import tabsummary as ts

TIMES = [
    dt.datetime(2024, 1, 5, 8, 30), dt.datetime(2024, 1, 31, 23, 59),
    dt.datetime(2024, 2, 1), dt.datetime(2024, 7, 1), dt.datetime(2024, 3, 9, 12),
]  # fmt: skip
JANUARY = ">=2024-01-01, <2024-02-01"
COLUMNS = {
    "date": [one.date() for one in TIMES],
    "time": TIMES,
    "text": [one.date().isoformat() for one in TIMES],
    "text with a time": [one.isoformat() for one in TIMES],
}


def counts(frame: Any, values: list[Any], levels: Any) -> dict[str, list[int]]:
    """For each class the number of subjects in group a (first three) and b."""
    data = frame({"id": range(5), "group": list("aaabb"), "day": values})
    study = ts.subject_data(data, id="id", by="group", levels={"day": levels})
    out: dict[str, list[int]] = {}
    for one in pl.DataFrame(study.table().add_count("day").numbers).to_dicts():
        if one["statistic"] == "n":
            out.setdefault(one["level"], []).append(int(one["count"]))
    return out


@pytest.mark.parametrize("frame", [pd.DataFrame, pl.DataFrame])
@pytest.mark.parametrize("values", COLUMNS.values(), ids=COLUMNS)
@pytest.mark.parametrize(
    ("levels", "want"),
    [
        ({"January": JANUARY}, {"January": [2, 0]}),
        ({"January": ">=2024-01, <=2024-01"}, {"January": [2, 0]}),
        (
            {"January": JANUARY, "Later": ">=2024-02-01", "Before": "<2024"},
            {"January": [2, 0], "Later": [1, 2], "Before": [0, 0]},
        ),
        ([{"January or July": [JANUARY, ">=2024-07-01"]}], {"January or July": [2, 1]}),
        ({"2030": ">=2030-01-01"}, {"2030": [0, 0]}),
    ],
)
def test_a_class_is_a_range_of_dates(
    frame: Any, values: list[Any], levels: Any, want: dict[str, list[int]]
) -> None:
    assert counts(frame, values, levels) == want


@pytest.mark.parametrize("frame", [pd.DataFrame, pl.DataFrame])
@pytest.mark.parametrize("kind", ["time", "text with a time"])
def test_a_class_ends_at_a_time_of_day(frame: Any, kind: str) -> None:
    levels = {"Early": "<2024-01-31T23:59", "Late": ">=2024-01-31 23:59"}
    assert counts(frame, COLUMNS[kind], levels) == {"Early": [1, 0], "Late": [2, 2]}


@pytest.mark.parametrize("frame", [pd.DataFrame, pl.DataFrame])
def test_a_class_is_a_part_of_the_day(frame: Any) -> None:
    times = [one.time() for one in TIMES]
    levels = {"Morning": "<12:00", "Afternoon": ">=12:00"}
    assert counts(frame, times, levels) == {"Morning": [2, 1], "Afternoon": [1, 1]}


def test_the_columns_and_a_figure_know_the_classes() -> None:
    data = pd.DataFrame({"id": range(5), "day": TIMES})
    levels = {"day": {"January": JANUARY, "Later": ">=2024-02-01"}}
    table = ts.table(data, id="id", columns="day", levels=levels).add_count(rows="Any")
    numbers = table.numbers
    assert numbers[numbers["statistic"] == "n"]["count"].tolist() == [2, 3]
    numbers = ts.plot.bars(data, "day", id="id", levels=levels).numbers
    assert numbers["n"].tolist() == [2, 3]


def test_a_class_that_is_planned_stays_a_text() -> None:
    """``"<2024-01-01"`` is a text of the data, so ``">=2024-01-01"`` is one too."""
    levels = ["<2024-01-01", ">=2024-01-01"]
    values = ["<2024-01-01"] * 5
    assert counts(pd.DataFrame, values, levels) == {
        levels[0]: [3, 2],
        levels[1]: [0, 0],
    }


def test_a_date_rule_for_another_column_stops() -> None:
    with pytest.raises(ts.InputError, match="needs a variable of dates, but day holds"):
        counts(pd.DataFrame, list("FMFMF"), {"January": JANUARY})


def test_the_rule_in_the_message_works() -> None:
    with pytest.raises(ts.InputError, match="is no rule for day") as found:
        counts(pd.DataFrame, TIMES, {"January": ">=January"})
    shown = str(found.value).split("'")[3::2]
    assert len(shown) == 2
    for rule in shown:
        counts(pd.DataFrame, TIMES, {"Class": rule})
