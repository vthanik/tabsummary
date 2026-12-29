"""``ts.summary(..., missing_column=)``: the missing values in a column of their own.

The numbers are counted by pandas.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
import pytest
from reference import HOME

import tabular_summary as ts
from tabular_summary import InputError

PENGUINS = pd.read_csv(HOME.parent / "docs/examples/data/penguins.csv").assign(
    id=lambda d: range(len(d)), big=lambda d: d["body_mass"].gt(4000)
)
SHOWN = {"bill_length": "Bill length (mm)", "sex": "Sex", "island": "Island"}
GONE = PENGUINS.isna().sum()
BASED = "Percentages are based on subjects with a non-missing value."


def rows(table: Any) -> dict[str, dict[str, str]]:
    return {r.label: r.cells for r in table._board.rows}


def column(table: Any, name: str = "Missing") -> dict[str, str]:
    """The rows that have a number in this column."""
    return {k: v[name] for k, v in rows(table).items() if name in v}


@pytest.mark.parametrize("engine", [pd.DataFrame, pl.from_pandas])
def test_the_first_row_of_each_variable_has_the_number(engine: Any) -> None:
    data = engine(PENGUINS)
    off = ts.summary(data, SHOWN, by="species").stats("mean ± sd")
    on = ts.summary(data, SHOWN, by="species", missing_column=True).stats("mean ± sd")
    assert [c.key for c in on._board.columns] == [
        "Missing", "Adelie", "Chinstrap", "Gentoo",
    ]  # fmt: skip
    assert column(on) == {
        "Bill length (mm), mean ± SD": str(GONE["bill_length"]),
        "Sex, n (%)": str(GONE["sex"]),
        "Island, n (%)": "0",
    }
    assert "Missing" in rows(off) and "Bill length (mm), missing" in rows(off)
    assert "Missing" not in rows(on) and "Bill length (mm), missing" not in rows(on)
    # Everything else is as before, and the note says what 100% is
    for label, cells in rows(on).items():
        assert {k: v for k, v in cells.items() if k != "Missing"} == rows(off)[label]
    assert on.notes[:-1] == off.notes[:-1] == (BASED,)


def test_own_heading_and_the_heading_row_of_several_statistics() -> None:
    table = ts.summary(PENGUINS, SHOWN, by="species", missing_column="Missing, n")
    assert column(table, "Missing, n") == {
        "Bill length (mm)": "2", "Sex, n (%)": "11", "Island, n (%)": "0",
    }  # fmt: skip
    assert table.cell("Sex", "Missing, n") == "11"
    assert len(table.rows_behind("Sex, n (%)", "Missing, n")) == 11
    said = table.numbers.query("statistic == 'missing'")
    assert dict(zip(said["column"], said["value"], strict=True)) == {
        "bill_length": 2, "sex": 11, "island": 0,
    }  # fmt: skip


def test_all_groups_count_once() -> None:
    options: dict[str, Any] = {"total": True, "pool": {"Two": ["Adelie", "Gentoo"]}}
    table = ts.summary(PENGUINS, SHOWN, by="species", missing_column=True, **options)
    assert column(table)["Sex, n (%)"] == "11"
    two = {"species": ["Adelie", "Gentoo"]}
    table = ts.summary(PENGUINS, SHOWN, by="species", missing_column=True, levels=two)
    some = PENGUINS[PENGUINS["species"].isin(two["species"])]
    assert column(table)["Bill length (mm)"] == str(some["bill_length"].isna().sum())


def test_blocks_flags_and_columns_of_statistics() -> None:
    table = ts.summary(
        PENGUINS, ["bill_length", "sex"], by="species", within="island",
        missing_column=True,
    ).stats("mean")  # fmt: skip
    want = PENGUINS.groupby("island")[["bill_length", "sex"]].agg(
        lambda x: x.isna().sum()
    )
    found = [r.cells["Missing"] for r in table._board.rows if "Missing" in r.cells]
    assert found == [str(v) for v in want.to_numpy().ravel()]
    heavy = {"Heavy": {"body_mass": ">4000"}}
    flags = ts.summary(
        PENGUINS, ["big"], flags=heavy, by="species", missing_column=True
    )
    assert column(flags) == {"big, n (%)": "0", "Heavy, n (%)": "2"}
    assert BASED in flags.notes
    beside = ts.summary(PENGUINS, SHOWN, across="stats", missing_column=True)
    assert beside._board.columns[0].key == "Missing"
    assert [*column(beside).values()] == ["2", "11", "0"]
    assert not any("missing in" in note for note in beside.notes)
    alone = ts.summary(PENGUINS, "bill_length", within="island", missing_column=True)
    assert [r.cells["Missing"] for r in alone._board.rows if "Missing" in r.cells] == [
        str(v) for v in want["bill_length"]
    ]


def test_answers_as_columns() -> None:
    table = ts.summary(PENGUINS, ["sex"], across="levels", missing_column=True)
    assert column(table) == {"sex": "11"}


def test_what_the_percent_is_based_on_is_said() -> None:
    whole = ts.summary(
        PENGUINS, ["sex"], by="species", percent_of="group", missing_column=True
    )
    assert "Missing" not in rows(whole)
    female = PENGUINS.query("species == 'Adelie' and sex == 'Female'")
    n, every = len(female), (PENGUINS["species"] == "Adelie").sum()
    assert whole.cell("Female", "Adelie") == f"{n} ({100 * n / every:.1f})"
    assert whole.notes[:-1] == (
        "Percentages are based on all subjects of the group, also those with a missing "
        "value.",
    )


def test_steps_beside_it_and_the_subjects_of_a_study() -> None:
    study = ts.subject_data(PENGUINS, id="id", by="species", total=True)
    table = study.summary([*SHOWN], missing_column=True).stats("mean (sd)")
    table = table.compare("Adelie", groups=["Gentoo"]).p_values()
    assert [c.role for c in table._board.columns] == [
        "missing", "group", "group", "group", "group", "effect", "p",
    ]  # fmt: skip
    assert column(table)["bill_length, mean (SD)"] == "2"
    plain = study.summary([*SHOWN]).stats("mean (sd)")
    plain = plain.compare("Adelie", groups=["Gentoo"]).p_values()
    for label, cells in rows(table).items():
        rest = {k: v for k, v in cells.items() if k != "Missing"}
        assert rest == rows(plain)[label]
    below = study.summary(["bill_length"], missing_column=True).stats("mean")
    assert below.compare("Adelie", place="below")._board.columns[0].key == "Missing"


def test_a_subject_with_several_rows_counts_once() -> None:
    long = pd.DataFrame({"who": [1, 1, 2, 2, 3], "sick": ["a", None, None, None, "b"]})
    table = ts.summary(long, ["sick"], id="who", missing_column=True)
    assert column(table) == {"sick, n (%)": "1"}


def test_a_survey_counts_the_people_that_a_row_stands_for() -> None:
    table = ts.summary(
        PENGUINS.assign(w=3.0), ["sex"], weights="w", missing_column=True
    )
    assert column(table) == {"sex, n (%)": "33"}


def test_two_tables_below_each_other_share_the_column() -> None:
    both = ts.combine({
        name: ts.summary(PENGUINS, [name], by="species", missing_column=True)
        for name in ("sex", "island")
    })  # fmt: skip
    assert [c.key for c in both._board.columns].count("Missing") == 1
    assert [*column(both).values()] == ["11", "0"]


@pytest.mark.parametrize(
    ("words", "said"),
    [
        ({"missing_column": ""}, "missing_column=: write"),
        ({"missing_column": 1}, "missing_column=: write"),
        ({"missing_column": "Adelie"}, "a group is called 'Adelie'"),
        ({"missing_column": True, "missing": "Not known"}, "leave missing= out"),
    ],
)
def test_mistakes_stop_with_help(words: dict[str, Any], said: str) -> None:
    with pytest.raises(InputError, match=said):
        ts.summary(PENGUINS, SHOWN, by="species", **words)


def test_off_by_default() -> None:
    plain = ts.summary(PENGUINS, SHOWN, by="species")
    off = ts.summary(PENGUINS, SHOWN, by="species", missing_column=False)
    assert repr(plain) == repr(off)
    assert "Missing" not in [c.key for c in plain._board.columns]
