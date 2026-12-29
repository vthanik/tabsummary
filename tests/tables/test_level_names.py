"""Levels that nobody has, that look like others, and that choose the group."""

from __future__ import annotations

import warnings

import pandas as pd
import pytest

import tabular_summary as ts

PEOPLE = pd.DataFrame(
    {
        "id": [1, 2, 3],
        "status": ["Female of nonchildbearing potential", "Male", "Male"],
        "temp": [38.5, 39.5, 41.0],
    }
)
CROSSED = pd.DataFrame(
    {
        "id": [1, 1, 2, 2, 3, 3],
        "arm": list("ABABAB"),
        "x": [1.0, 10, 2, 20, 3, 30],
        "week": ["W1"] * 6,
        "term": list("uvuvvv"),
    }
)


def test_a_level_that_looks_like_another_one_is_no_mistake_if_both_are_named() -> None:
    levels = ["Female of childbearing potential",
              "Female of nonchildbearing potential", "Male"]  # fmt: skip
    table = ts.summary(PEOPLE, "status", levels={"status": levels})
    assert [r.cells.get("All") for r in table._board.rows[1:]] == [
        "0", "1 (33.3)", "2 (66.7)",
    ]  # fmt: skip


def test_a_level_that_looks_like_a_value_warns_if_other_levels_exist() -> None:
    levels = {"status": ["Female of childbearing potential", "Male"]}
    with pytest.warns(UserWarning, match="Did you mean 'Female of nonchild"):
        table = ts.summary(PEOPLE, "status", levels=levels)
    assert "Not shown: 1 row with another value of status" in " ".join(table.notes)


def test_a_typing_mistake_alone_still_stops() -> None:
    wrong, said = "Female of childbearing potential", "Did you mean 'Female of nonchild"
    with pytest.raises(ts.InputError, match=said):
        ts.summary(PEOPLE, "status", levels={"status": [wrong]})
    with pytest.raises(ts.InputError, match=said):
        ts.summary(PEOPLE, "temp", where={"status": [wrong, "Male"]})


def test_one_group_in_levels_chooses_the_rows_of_a_crossover() -> None:
    levels = {"arm": ["A"]}
    own = CROSSED[CROSSED["arm"] == "A"]
    found = ts.summary(CROSSED, "x", id="id", by="arm", levels=levels).stats("mean")
    assert found.cell("x, mean", "A") == f"{own['x'].mean():.1f}"
    visits = ts.over_time(
        CROSSED, "x", time="week", id="id", by="arm", levels=levels
    ).stats("mean")
    assert visits.cell("W1", "A") == f"{own['x'].mean():.1f}"
    events = ts.counts(
        CROSSED, "term", id="id", by="arm", out_of=CROSSED, levels=levels
    ).stats("n")
    for term in ("u", "v"):
        n = own[own["term"] == term]["id"].nunique()
        assert events.cell(term, "A") == str(n)


def test_the_data_must_say_the_group_of_a_row_also_with_one_group() -> None:
    with pytest.raises(ts.InputError, match="Add the column arm to the data"):
        ts.counts(
            CROSSED.drop(columns="arm"), "term", id="id", by="arm", out_of=CROSSED,
            levels={"arm": ["A"]},
        )  # fmt: skip


def test_two_ranges_that_hold_every_number_warn() -> None:
    said = r'">=39, <=40"'
    with pytest.warns(UserWarning, match=said):
        ts.summary(PEOPLE, "temp", levels={"temp": {"39 to 40": [">=39", "<=40"]}})
    with pytest.warns(UserWarning, match=said):
        ts.summary(PEOPLE, "status", where={"temp": ["<=40", ">=39"]})
    with pytest.warns(UserWarning, match=said):
        ts.summary(PEOPLE, flags={"39 to 40": {"temp": [">=39", "<=40"]}})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        outside = ts.summary(PEOPLE, flags={"Outside": {"temp": ["<39", ">40"]}})
        ts.summary(PEOPLE, flags={"All": {"temp": ["<39", ">=39"]}})
        ts.summary(PEOPLE, flags={"39 to 40": {"temp": ">=39, <=40"}})
    n = int(((PEOPLE["temp"] < 39) | (PEOPLE["temp"] > 40)).sum())
    assert outside.stats(categories="n").cell("Outside, n", "All") == str(n)
