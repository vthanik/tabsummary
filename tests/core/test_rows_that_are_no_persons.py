"""``count_rows=True``: what the notes of a table of records say.

The 8 rows come from 4 persons, 2 in each treatment.
"""

from __future__ import annotations

import re
from typing import Any

import pandas as pd
import pytest

import tabsummary as ts
from tabsummary import InputError

ROWS = pd.DataFrame({
    "id": [1, 1, 2, 2, 3, 3, 4, 4], "arm": [*"AAAABBBB"],
    "days": [3, 9, 4, 8, 5, 12, 6, 20], "died": [1, 1, 1, 0, 1, 1, 0, 1],
    "term": ["Ache", "Rash"] * 4,
})  # fmt: skip
STUDY = ts.subject_data(ROWS[["id", "arm"]].drop_duplicates(), id="id", by="arm")


def rows(**more: Any) -> Any:
    return ts.table(ROWS, **{"count_rows": True, "columns": "arm", **more})


def notes(table: Any) -> str:
    return re.sub(r"\s+", " ", str(table))


def test_intervals_say_that_each_record_stands_for_itself() -> None:
    plain, said = "Counts are records, not persons.", "as independent"
    assert plain in notes(rows().add_count("term"))
    assert said not in notes(rows().add_count("term"))
    model = rows(columns=None).add_model(
        "linear", value="days", predictors=["died"], classes=[]
    )
    curve = rows().add_survival(time="days", time_unit="days", event={"died": 1})
    for made in (model, curve, rows().add_count("term").add_comparison("p-value"),
                 rows().add_count("term", stats="n (%) (ci)"),
                 rows().add_summary("days", stats="mean (ci)"),
                 rows().add_summary("days", stats="mean (se)")):  # fmt: skip
        assert plain in notes(made) and said in notes(made)


def test_a_step_that_counts_rows_says_so_too() -> None:
    table = STUDY.table(ROWS[["id", "term"]])
    step = table.add_count("term", count_rows=True, label="Events")
    assert "Events: N is the number of records, not of persons." in notes(step)
    assert "persons" not in notes(table.add_count("term"))


def test_a_step_counts_the_rows_of_its_table() -> None:
    """It needs no ``data=`` if the table has the events."""
    made = ts.table(ROWS, id="id", columns="arm")
    table = made.add_count("term", count_rows=True, label="Events")
    found = table.numbers.query("statistic == 'n' and group == 'A'")
    assert dict(zip(found["level"], found["value"], strict=True)) == {
        "Ache": 2, "Rash": 2
    }  # fmt: skip


def test_the_step_is_not_needed_where_the_table_counts_rows() -> None:
    for more in ({}, {"data": ROWS}):
        with pytest.raises(InputError, match="this table counts rows already"):
            rows().add_count("term", count_rows=True, label="Events", **more)
