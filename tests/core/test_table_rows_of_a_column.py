"""``rows={"race": ...}`` means rows about the race, no others."""

import pandas as pd
import pytest

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": [1, 2, 3, 4],
        "arm": list("AABB"),
        "age": [50, 60, 55, 65],
        "sex": list("FMFM"),
        "race": ["Asian", None, "White", "White"],
    }
)


def table(**levels):
    made = ts.subject_data(PEOPLE, id="id", by="arm", levels=levels).table()
    return made.add_summary("age", stats="mean (sd)").add_count("sex", "race")


def names(made):
    lines = [line for line in repr(made).splitlines() if line[:1] not in "─"]
    return [line.strip().split("  ")[0] for line in lines if line.strip()]


def without(made, *gone):
    return [one for one in names(made) if one not in gone]


@pytest.mark.parametrize("wanted", [None, "Missing", [None]])
def test_hide_the_row_with_the_missing_values(wanted):
    hidden = table().cells(rows={"race": wanted}, visible=False)
    assert "Missing" in names(table())
    assert names(hidden) == without(table(), "Missing")


def test_a_name_of_your_own_for_missing_values():
    own = table(race={"White": "White", "Asian": "Asian", "Not known": None})
    assert "Not known" in names(own)
    hidden = own.cells(rows={"race": None}, visible=False)
    assert names(hidden) == without(own, "Not known")


@pytest.mark.parametrize(
    ("wanted", "gone"),
    [
        ("not missing", ("Asian", "White")),
        ("!=White", ("Asian", "Missing")),
        ("White", ("White",)),
    ],
)
def test_other_rows_stay(wanted, gone):
    hidden = table().cells(rows={"race": wanted}, visible=False)
    assert names(hidden) == without(table(), *gone)


def test_explain_names_who_has_no_value_for_the_condition_of_a_row():
    made = ts.subject_data(PEOPLE, id="id", by="arm").table()
    made = made.add_count(label="White", where={"race": "White"})
    text = str(made.explain("White", "A"))
    assert "1 subject of the 100 % without a value of race." in text
    assert "without a value" not in str(made.explain("White", "B"))
