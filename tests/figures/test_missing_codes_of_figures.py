"""``na_values={"AVAL": [-9]}`` of a figure: as in a table, before every ``where=``.

The expected numbers come from pandas, from data whose codes are empty cells already.
What no test here sees: the data frame of ``.add_points()``, which has no such word.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
import pytest
from test_every_figure import FIGURES, OTHERS

import tabsummary as ts
from tabsummary import InputError

LAB = pd.DataFrame(
    {
        "id": [1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6],
        "arm": ["A"] * 6 + ["B"] * 6,
        "visit": ["W2", "W4"] * 6,
        "AVAL": [10, -9, 12, 20, 14, 22, 30, 40, -9, -9, 34, 44],
        "CHG": [-9, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
    }
)
CODE = {"AVAL": [-9]}
CLEAN = LAB.assign(AVAL=LAB["AVAL"].where(LAB["AVAL"] != -9))
W4 = LAB[LAB["visit"] == "W4"]
PEOPLE = LAB[["id", "arm"]].drop_duplicates()
STUDY = ts.subject_data(PEOPLE, id="id", by="arm")


def boxes(data: Any, **said: Any) -> Any:
    words = {"id": "id", "by": "arm", "where": {"visit": "W2"}, **said}
    return ts.plot.boxplot(data, "AVAL", **words)


USED = {
    "bars": "term", "bland_altman": "x", "boxplot": "y", "concentration": "y",
    "cumulative_incidence": "days", "dose_response": "y", "dots": "term", "ecdf": "x",
    "hazard": "days", "histogram": "x", "hys_law": "value", "lines": "y", "means": "y",
    "pairs": "y", "qq": "x", "radar": "term", "roc": "x", "scatter": "x",
    "spider": "y", "survival": "days", "volcano": "term", "waterfall": "change",
    "butterfly": "term", "flow": "arm", "forest": "hr", "heatmap": "x",
    "missing": "gap", "sankey": "stage", "shift": "y", "states": "stage",
    "sunburst": "grade", "swimmer": "days", "upset": "term", "venn": "term",
    "profile": "y", "timeline": "days",
}  # fmt: skip
"""A column of each figure that gets a code."""


@pytest.mark.parametrize("name", USED)
def test_every_figure_reads_the_codes_as_empty_cells(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The figure is that of the data with empty cells."""
    of_one_subject = name in ("profile", "timeline")
    count = "1 value counts" if of_one_subject else "2 values count"
    draw, column, seen = getattr(ts.plot, name), USED[name], []

    def both(data: Any, *what: Any, **said: Any) -> Any:
        here = pd.Series(range(len(data)), index=data.index) < 2
        text = data[column].dtype.kind not in "if"
        code: Any = "Unknown" if text else -99
        values = data[column] if text else data[column].astype(float)
        for frame, more in (
            (data.assign(**{column: values.mask(here)}), {}),
            (data.assign(**{column: values.mask(here, code)}),
             {"na_values": {column: [code]}}),
        ):  # fmt: skip
            plot = draw(frame, *what, **said, **more)
            notes = [n for n in plot.notes if "as missing" not in n]
            seen.append((plot.numbers.to_dict("list").__repr__(), notes, plot.alt))
            if more:
                assert any(f"{count} as missing" in n for n in plot.notes)
        return plot

    monkeypatch.setattr(ts.plot, name, both)
    {**FIGURES, **OTHERS}[name]()
    assert len(seen) == 2
    assert seen[0] == seen[1]


def test_every_figure_with_where_has_the_word() -> None:
    assert {*USED} == {*ts.plot.__all__} - {"Figure", "Combined", "combine"}


@pytest.mark.parametrize("kind", [pd.DataFrame, pl.from_pandas], ids=["pd", "pl"])
def test_the_code_is_no_value_and_a_note_counts_it(kind: Any) -> None:
    plot = boxes(kind(LAB), na_values=CODE)
    found = pd.DataFrame(plot.numbers.to_dict("list") if kind is pd.DataFrame
                         else plot.numbers.to_dict(as_series=False))  # fmt: skip
    wanted = CLEAN[CLEAN["visit"] == "W2"].groupby("arm")["AVAL"]
    assert [*found["mean"]] == [*wanted.mean()] == [12, 32]
    assert [*found["n"]] == [*wanted.count()]
    assert "AVAL: 1 value counts as missing (-9)." in plot.notes


def test_the_codes_go_before_the_conditions() -> None:
    """-9 is below 15, and is no value below 15."""
    plot = boxes(LAB, na_values=CODE, where={"AVAL": "<15", "visit": "W2"})
    assert [*plot.numbers["n"]] == [3]
    plot = boxes(LAB, where={"AVAL": "<15", "visit": "W2"})
    assert [*plot.numbers["n"]] == [3, 1]


def test_a_study_with_records() -> None:
    plot = STUDY.plot.means(LAB, "AVAL", x="visit", na_values=CODE)
    wanted = CLEAN.groupby(["arm", "visit"])["AVAL"].mean()
    assert [*plot.numbers["value"].round(9)] == [*wanted.unstack(0).unstack().round(9)]
    assert "AVAL: 3 values count as missing (-9)." in plot.notes


def test_all_subjects_in_another_table() -> None:
    plot = boxes(LAB, na_values=CODE, subject_data=PEOPLE)
    assert [*plot.numbers["mean"]] == [12, 32]


def test_every_page_has_its_own_note() -> None:
    plot = ts.plot.boxplot(
        LAB, "AVAL", id="id", by="arm", pages="visit", na_values=CODE
    )
    assert [*plot.numbers["mean"]] == [12, 32, 21, 42]
    assert "AVAL: 1 value counts as missing (-9)." in plot._pages()[0].notes
    assert "AVAL: 2 values count as missing (-9)." in plot._pages()[1].notes


def test_the_table_of_a_part_is_cleaned_too() -> None:
    """Its own words, or those of the study."""
    time = PEOPLE.assign(days=[10, 20, 30, 40, 50, -9])
    seen = pd.DataFrame({"id": [1, 2, 3], "days": [5, -9, 9]})
    marks = {"Seen": {"data": seen, "day": "days"}}
    code = {"days": [-9]}
    plain = ts.plot.swimmer(time, "days", id="id", marks=marks, na_values=code)
    study = ts.subject_data(time, id="id", na_values=code)
    for plot in (plain, study.plot.swimmer("days", marks=marks)):
        assert "days: 1 value counts as missing (-9)." in plot.notes
        assert "Seen: 1 row with a missing day not shown." in plot.notes


def test_the_figure_of_missing_values_takes_the_codes_of_all_columns() -> None:
    """Without columns= it shows each column with an empty cell."""
    plot = ts.plot.missing(W4, id="id", na_values=CODE)
    assert "AVAL: 2 values count as missing (-9)." in plot.notes
    people = PEOPLE.assign(age=[60, 61, -9, 62, 63, 64])
    study = ts.subject_data(people, id="id", by="arm", na_values={"age": [-9]})
    assert "age: 1 value counts as missing (-9)." in study.plot.missing().notes


def test_a_variable_without_a_use_has_no_note() -> None:
    plot = boxes(LAB, na_values={**CODE, "CHG": [-9]})
    assert not any("CHG" in note for note in plot.notes)


def test_other_decimals_of_a_p_value_keep_the_codes() -> None:
    plot = boxes(LAB, na_values=CODE).add_comparison("p-value")
    again = plot.precision(p=".5f")
    assert [*again.numbers["mean"]] == [12, 32]


def test_wrong_words_stop() -> None:
    for said, text in (
        ([-9], "name the variable"),
        ({"AVAL": []}, "write the values"),
        ({"AVLA": [-9]}, "AVAL"),
        ({"AVAL": ["<0"]}, "is a condition"),
    ):
        with pytest.raises(InputError, match=f"na_values=.*{text}"):
            boxes(LAB, na_values=said)
    with pytest.raises(InputError, match="variable of the subject data"):
        STUDY.plot.boxplot(LAB, "AVAL", na_values={"arm": ["A"]})
    with pytest.warns(match="AVAL never holds 999"):
        boxes(LAB, na_values={"AVAL": [-9, 999]})


def test_a_finished_table_has_its_own_word() -> None:
    table = ts.table(
        LAB, one_row_per_subject=True, columns="arm", na_values=CODE
    ).add_summary("AVAL")
    table = table.add_comparison("difference (ci)", reference="A")
    with pytest.raises(InputError, match="na_values= is for a table of numbers"):
        ts.plot.forest(table, na_values=CODE)
