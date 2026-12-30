"""Notes that a reader understands without the program."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(8),
        "arm": ["A", "B"] * 4,
        "sex": list("FFMMFFMM"),
        "age": range(60, 68),
    }
)
SHIFT = PEOPLE.assign(before=list("LNLNHHNL"), after=list("LLNNHHNL"))
EVENTS = pd.DataFrame({"id": [1, 3, 5, 0], "term": "Rash", "x": [1, 5, 2, 2]})
SAFETY = ts.subject_data(PEOPLE, id="id", by="arm")


def test_the_n_of_a_section_does_not_stand_below_a_level() -> None:
    for table in (
        ts.crosstab(SHIFT, "before", "after", within="sex", id="id"),
        ts.counts(SHIFT, ["before", "after"], within="sex", id="id", across="levels"),
    ):
        text = str(table)
        women = int((SHIFT["sex"] == "F").sum())
        assert f"F (N = {women})" in text
        assert not [x for x in text.splitlines() if x.split()[:1] == ["N"] and "4" in x]
    renamed = ts.crosstab(SHIFT, "before", "after", within="sex", id="id").texts(
        {"F": "Women", "N = {n}": "n={n}"}
    )
    assert "Women (n=4)" in str(renamed)


def test_the_note_of_a_crosstab_names_the_section() -> None:
    table = ts.crosstab(SHIFT, "before", "after", within="sex", id="id")
    n = (
        (SHIFT["sex"] == "F") & (SHIFT["before"] == "H") & (SHIFT["after"] == "H")
    ).sum()
    assert table.cell("F > H", "All | H") == f"{n} ({100 * n / 4:.1f})"
    assert "Percentages are based on all subjects with the same sex." in table.notes
    grouped = ts.crosstab(SHIFT, "before", "after", within="sex", id="id", by="arm")
    said = "Percentages are based on all subjects in the group with the same sex."
    assert said in grouped.notes
    assert "Percentages are based on all subjects." in ts.crosstab(
        SHIFT, "before", "after", id="id"
    ).notes  # fmt: skip


def test_a_test_is_named_for_the_rows_that_have_it() -> None:
    flags: Any = {"Rash": {"term": "Rash"}, "Late": {"x": ">9"}}
    notes = SAFETY.counts(EVENTS, flags=flags).p_values("fisher").notes
    assert "p-value: Fisher exact test." in notes
    assert not [x for x in notes if "None" in x]


@pytest.mark.parametrize(
    ("rule", "words"),
    [
        ("<=4", "x of 4 or less"),
        (">4", "x of more than 4"),
        (">=1, <3", "x of 1 or more and less than 3"),
        (range(1, 3), "x of 1 or more and less than 3"),
        ("!=", "x not missing"),
        ("!=5", "x other than 5"),
        (["!=5", "!=2"], "x other than 5 and 2"),
        ([1, 2], "x = 1 or 2"),
        (["<3", None], "x of less than 3 or no value"),
        (5, "x = 5"),
    ],
)
def test_a_condition_prints_in_words(rule: Any, words: str) -> None:
    table = SAFETY.counts(EVENTS, "term", at_risk={"Rash": {"x": rule}})
    assert f"Rash: percentages are based only on subjects with {words}." in table.notes


def test_a_limit_of_dates_prints_in_words() -> None:
    days = EVENTS.assign(day=["2024-01-31", "2024-02-01", "2024-03-01", "2024-01-01"])
    risk = {"Rash": {"day": ">=2024-01-31, <2024-03-01"}}
    notes = SAFETY.counts(days, "term", at_risk=risk).notes
    who = "subjects with day of 2024-01-31 or later and before 2024-03-01."
    assert f"Rash: percentages are based only on {who}" in notes


def test_values_of_a_measurement_are_not_listed() -> None:
    labs = pd.DataFrame({"id": range(8), "arm": ["A", "B"] * 4})
    labs["ALT"] = [1 / 3, 0.7, 1.1, 1.2, 1.9, 2.2, 4, 5]
    labs["AST"] = [0.1, 0.2, 0.3, 0.4, 0.5, 2.6, 6, 7]
    labs["ALP"] = [1, 1, 1, 1, 1, 1, 5, 6]
    limits = {"> 3": ">3"}
    levels = {"ALT": limits, "AST": limits, "ALP": limits}
    notes = ts.summary(labs, ["ALT", "AST"], id="id", by="arm", levels=levels).notes
    n = [int((labs[x] <= 3).sum()) for x in ("ALT", "AST")]
    said = f"Not shown: rows with another value of ALT ({n[0]}) and AST ({n[1]})."
    assert said in notes
    one = ts.summary(labs, "ALT", id="id", by="arm", levels=levels).notes
    assert f"Not shown: {n[0]} rows with another value of ALT." in one
    few = ts.summary(labs, "ALP", id="id", by="arm", levels=levels).notes
    assert "Not shown: 6 rows with another value of ALP (1)." in few
    two = labs.assign(ALP=[1 / 3] * 6 + [5, 6])
    few = ts.summary(two, "ALP", id="id", by="arm", levels=levels).notes
    assert "Not shown: 6 rows with another value of ALP (0.3333)." in few


def test_equal_notes_on_missing_values_are_one_line() -> None:
    labs = PEOPLE.assign(
        ALT=[None, 1, 2, 3, 4, 5, 6, 7], AST=[None, 1, 2, 3, 4, 5, 6, 7]
    )
    labs["ALP"] = [None, None, 2, 3, 4, 5, 6, 7]
    names = ["ALT", "AST", "ALP"]
    levels = {x: {"> 3": ">3"} for x in names}
    trial = ts.subject_data(labs[["id", "arm"]], id="id", by="arm")
    options: Any = {"levels": levels, "missing": False}
    summary = trial.summary(labs, names, **options).notes
    assert [x for x in summary if "missing in" in x] == [
        "ALT and AST: missing in 1 row (A: 1).", "ALP: missing in 2 rows (A: 1, B: 1).",
    ]  # fmt: skip


@pytest.mark.parametrize(("low", "text"), [(2, "3, 4, 5"), (1, "2, 3, 4, ...")])
def test_a_few_other_numbers_are_named_and_the_rest_is_dots(
    low: int, text: str
) -> None:
    data = pd.DataFrame({"id": range(6), "score": range(6)})
    table = ts.summary(data, "score", levels={"score": {"Low": f"<={low}"}}, id="id")
    assert (
        f"Not shown: {5 - low} rows with another value of score ({text})."
        in table.notes
    )


def test_notes_of_different_sections_stay_apart() -> None:
    data = pd.DataFrame(
        {
            "id": range(6), "sex": list("FFFMMM"),
            "a": ["k", None, "k", "k", "l", "l"], "b": ["k", "k", "l", "k", None, "l"],
        }
    )  # fmt: skip
    notes = ts.summary(data, ["a", "b"], id="id", within="sex", missing=False).notes
    assert "a: missing in 1 row (sex = F)." in notes
    assert "b: missing in 1 row (sex = M)." in notes


def test_a_method_names_five_rows_at_most() -> None:
    many, few = [f"c{k}" for k in range(7)], ["n0", "n1"]
    data = PEOPLE.assign(
        **{x: ["x", "x", "y", "y", "x", "y", "x", "y"] for x in many},
        **{x: [1.0, 2, 3, 4, 5, 6, 7, 9] for x in few},
    )
    notes = ts.summary(data, [*many, *few], id="id", by="arm").p_values().notes
    assert any(x.endswith(" for c0, c1, c2, c3 and 3 more rows.") for x in notes)
    assert "p-value: Welch t test for n0 and n1." in notes
