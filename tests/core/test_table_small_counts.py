"""The note on small expected counts, and exact tests that need too much time."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from table_data import only_page

import tabsummary as ts


def rare(rows: int) -> pd.DataFrame:
    """Two arms of 20. Each finding has 2 subjects in one arm, so 1 is expected."""
    data = pd.DataFrame({"id": range(40), "arm": ["A", "B"] * 20, "week": 1})
    for i in range(rows):
        data[f"F{i}"] = np.where((data["id"] % 2 == i % 2) & (data["id"] < 4), "Y", "N")
    return data


def many(arms: int) -> pd.DataFrame:
    """So many subjects that the exact test would count for hours."""
    r = np.random.default_rng(1)
    race = ["White", "Black", "Asian", "Other", "Unknown"]
    return pd.DataFrame(
        {
            "id": range(4000), "week": np.arange(4000) % 2,
            "arm": r.choice(list("ABCDE")[:arms], 4000), "RACE": r.choice(race, 4000),
        }
    )  # fmt: skip


def note_of(table: Any) -> str:
    notes = [str(one) for one in only_page(table).notes]
    return next(one for one in notes if "expected count below 5" in one)


@pytest.mark.parametrize("rows", [3, 5, 10])
def test_the_note_names_each_row(rows: int) -> None:
    table = ts.table(rare(rows), id="id", columns="arm")
    for i in range(rows):
        table = table.add_count(f"F{i}")
    *first, last = [f"F{i}" for i in range(rows)]
    table = table.add_comparison("p-value", tests="chi-square")
    assert note_of(table) == (
        f"{', '.join(first)} and {last}: more than 20% of the cells have an expected "
        "count below 5; an exact test may be more appropriate."
    )


@pytest.mark.parametrize(("rows", "others"), [(11, "1 other"), (14, "4 others")])
def test_a_long_note_names_ten_rows_and_the_numbers_have_all(
    rows: int, others: str
) -> None:
    data = rare(rows).assign(big=["Y", "Y", "N", "N"] * 10)
    table = ts.table(data, id="id", columns="arm").add_count("big")
    for i in range(rows):
        table = table.add_count(f"F{i}")
    table = table.add_comparison("p-value", tests="chi-square")
    assert note_of(table) == (
        f"{', '.join(f'F{i}' for i in range(10))} and {others}: more than 20% of the "
        "cells have an expected count below 5; an exact test may be more appropriate. "
        "table.numbers names all of them."
    )
    numbers = table.numbers
    small = numbers[numbers["method"].fillna("").str.contains("small expected counts")]
    assert small["column"].tolist() == [f"F{i}" for i in range(rows)]


def test_a_long_list_of_visits_is_short_too() -> None:
    data = pd.concat([rare(1).assign(week=i) for i in range(1, 14)])
    data.loc[data["week"] == 13, "F0"] = np.where(data["id"] < 20, "Y", "N")[:40]
    table = ts.table(data, id="id", columns="arm", row_groups="week").add_count("F0")
    note = note_of(table.add_comparison("p-value", tests="chi-square"))
    assert "week: 10 and 2 others)" in note and "week: 11" not in note
    assert note.endswith("table.numbers names all of them.")
    table = ts.table(data[data["week"] < 13], id="id", columns="arm", row_groups="week")
    table = table.add_count("F0").add_comparison("p-value", tests="chi-square")
    assert note_of(table).startswith("F0: ") and "table.numbers" not in note_of(table)


def test_the_note_names_each_visit() -> None:
    data = pd.concat([rare(1).assign(week=i) for i in range(1, 7)])
    data.loc[data["week"] == 6, "F0"] = np.where(data["id"] < 20, "Y", "N")[:40]
    table = ts.table(data, id="id", columns="arm", row_groups="week").add_count("F0")
    note = note_of(table.add_comparison("p-value", tests="chi-square"))
    for week in range(1, 6):
        assert f"week: {week}" in note
    assert "places" not in note and "week: 6" not in note


@pytest.mark.parametrize("words", [{}, {"row_groups": "week"}])
@pytest.mark.parametrize("tests", ["fisher", {"RACE": "fisher"}, {"Race": "fisher"}])
def test_an_exact_test_that_is_too_large_names_the_variable(
    tests: Any, words: dict[str, str]
) -> None:
    table = ts.table(
        many(5), id="id", columns="arm", labels={"RACE": "Race"}, **words
    ).add_count("RACE")
    key = "Race" if "Race" in tests else "RACE"
    with pytest.raises(ts.InputError) as error:
        _ = table.add_comparison("p-value", tests=tests).pages
    assert str(error.value) == (
        "add_comparison(): Fisher's exact test is too large for the counts of Race. "
        f'Write tests={{"{key}": "chi-square"}}.'
    )
    page = only_page(table.add_comparison("p-value", tests={key: "chi-square"}))
    assert any("chi-square test" in str(one) for one in page.notes)


def test_an_exact_interval_that_is_too_large_names_the_row() -> None:
    table = ts.table(many(2), id="id", columns="arm").add_count("RACE")
    with pytest.raises(ts.InputError) as error:
        _ = table.add_comparison("difference (exact ci)", reference="A").pages
    said = str(error.value)
    assert said.startswith(
        "add_comparison(): The exact method is too large for the counts of RACE, "
    )
    assert said.endswith('Write "(miettinen-nurminen ci)" behind the name.')
