"""N of a subgroup: in the row of ``within=``, and in the parts of ``split_by()``."""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
import pytest
from reference import text

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(1, 11),
        "arm": [*"AAAAABBBBB"],
        "sex": [*"FFFMMFMMMM"],
        "age": [">=65", "<65"] * 2 + [">=65"] * 2 + ["<65", ">=65"] * 2,
        "stage": [*"121222222", None],
        "months": [2, 4, 6, 8, 10, 3, 5, 7, 9, 11],
        "died": [1, 1, 0, 1, 1, 1, 0, 1, 1, 0],
        "site": [1] * 5 + [2] * 5,
    }
)
EVENTS = pd.DataFrame({"id": [1, 1, 2, 4, 6, 7], "term": ["Rash"] * 6})
TESTS = pd.DataFrame(
    [(i, t, v, 1.0 * i) for i in PEOPLE.id for t in "KN" for v in (1, 2)],
    columns=["id", "test", "week", "value"],
)


def people(data: Any = PEOPLE, **more: Any) -> ts.SubjectData:
    return ts.subject_data(data, id="id", by="arm", **more)


def sizes(table: ts.Result) -> list[list[str]]:
    return [row for row in text(table) if any(c.startswith("N = ") for c in row[1:])]


BOTH = [["F", "N = 3", "N = 1"], ["M", "N = 2", "N = 4"]]


def test_each_question_prints_the_n_of_a_section() -> None:
    p = people()
    assert sizes(p.summary(["months"], within="sex")) == BOTH
    assert sizes(p.counts(EVENTS, {"term": "Term"}, within="sex")) == BOTH
    one = {"where": {"test": "K"}, "time": "week", "within": "sex"}
    assert sizes(p.over_time(TESTS, "value", **one)) == BOTH
    assert sizes(p.survival(time="months", event={"died": 1}, within="sex")) == BOTH
    cross = p.crosstab(rows="sex", columns="stage", within="age")
    assert [[c for c in row if c] for row in sizes(cross)] == [
        ["<65", "N = 2", "N = 2"], [">=65", "N = 3", "N = 3"],
    ]  # fmt: skip


def test_the_percent_of_a_section_is_based_on_its_n() -> None:
    table = people().counts(EVENTS, {"term": "Term"}, within="sex")
    assert text(table)[1] == ["  Rash", "2 (66.7)", "1 (100)"]


def test_sections_inside_sections_have_their_own_n() -> None:
    table = people().summary(["months"], within=["sex", "age"]).stats("n")
    assert sizes(table) == [
        ["F", "N = 3", "N = 1"],
        ["  <65", "N = 1", "N = 0"],
        ["  >=65", "N = 2", "N = 1"],
        ["M", "N = 2", "N = 4"],
        ["  <65", "N = 1", "N = 2"],
        ["  >=65", "N = 1", "N = 2"],
    ]


def test_a_laboratory_test_is_no_part_of_the_subjects() -> None:
    table = people().over_time(TESTS, "value", time="week", within=["test", "sex"])
    assert sizes(table) == [["  F", *BOTH[0][1:]], ["  M", *BOTH[1][1:]]] * 2


def test_the_sign_of_n_can_be_changed_everywhere() -> None:
    table = people().summary(["months"], within="sex").texts({"N = {n}": "n={n}"})
    assert text(table)[0] == ["F", "n=3", "n=1"]


def test_the_n_of_a_section_stands_in_the_middle() -> None:
    lines = str(people().summary(["months"], within="sex")).split("\n")
    top = next(x for x in lines if "N = 5" in x)
    own = next(x for x in lines if "N = 3" in x)
    assert abs(top.index("N = 5") - own.index("N = 3")) <= 1


def test_names_in_columns_leave_the_row_out() -> None:
    table = people().summary(["months"], within="sex").headings("column")
    assert "N = 3" not in str(table)


def test_groups_below_each_other_have_their_n_behind_the_name() -> None:
    everybody = ts.subject_data(PEOPLE, id="id")
    more = {"time": "week", "within": ["test", "arm"], "across": "stats"}
    table = everybody.over_time(TESTS, "value", **more).stats(["n", "mean"])
    frame = table.headings("column").frame
    assert [*frame["label_1"]] == ["K", "", "", "", "N", "", "", ""]
    assert [*frame["label_2"]] == ["A (N = 5)", "", "B (N = 5)", ""] * 2
    named = table.headings("column").texts({"N = {n}": "N={n}", "A": "Placebo"})
    assert [*named.frame["label_2"]][:3] == ["Placebo (N=5)", "", "B (N=5)"]
    # a frame to filter keeps the name alone
    assert {*table.headings("repeat").frame["label_2"]} == {"A", "B"}


# ---- split_by


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_each_part_has_its_own_n(engine: str) -> None:
    data = PEOPLE if engine == "pandas" else pl.from_pandas(PEOPLE)
    parts = people(data).split_by("sex")
    assert [*parts] == ["F", "M"]
    assert "A (N = 3), B (N = 1)" in repr(parts["F"])
    table = parts["F"].counts(EVENTS, {"term": "Term"})
    assert text(table) == [["Rash", "2 (66.7)", "1 (100)"]]


def test_a_part_gives_the_numbers_of_the_section() -> None:
    whole = people().survival(time="months", event={"died": 1}, within="sex", at=[5])
    keys = ["group", "statistic", "level"]
    for name, part in people().split_by("sex").items():
        own = part.survival(time="months", event={"died": 1}, at=[5]).numbers
        found = whole.numbers[whole.numbers["within"] == f"sex = {name}"]
        pd.testing.assert_frame_equal(
            own[[*keys, "value"]].reset_index(drop=True),
            found[[*keys, "value"]].reset_index(drop=True),
        )


def test_a_value_that_looks_like_a_rule_is_a_value() -> None:
    parts = people().split_by("age")
    assert [*parts] == ["<65", ">=65"]
    assert "6 subjects" in repr(parts[">=65"])


def test_several_columns_give_each_combination() -> None:
    parts = people().split_by(["sex", "age"])
    assert [*parts] == [("F", "<65"), ("F", ">=65"), ("M", "<65"), ("M", ">=65")]
    assert "A (N = 1), B (N = 2)" in repr(parts["M", ">=65"])


def test_a_group_without_subjects_keeps_its_column() -> None:
    with pytest.warns(ts.SummaryWarning):
        part = people().split_by("stage")["1"]
    assert "A (N = 2), B (N = 0)" in repr(part)
    # so do the categories that nobody has here
    assert text(part.summary(["sex"])) == [
        ["sex, n (%)", "", ""], ["  F", "2 (100)", "0"], ["  M", "0", "0"],
    ]  # fmt: skip


def test_levels_give_order_names_and_joined_values() -> None:
    said = {"stage": {"Late": "2", "Early": "1"}, "arm": ["B", "A"]}
    with pytest.warns(ts.SummaryWarning, match="1 subject without stage"):
        parts = people(levels=said).split_by("stage")
    assert [*parts] == ["Late", "Early"]
    assert "B (N = 0), A (N = 2)" in repr(parts["Early"])


def test_the_steps_and_the_population_stay() -> None:
    with pytest.warns(ts.SummaryWarning):
        parts = people(where={"site": 2}).stats("median").split_by("stage")
    assert "4 subjects" in repr(parts["2"])
    assert text(parts["2"].summary(["months"])) == [["months, median", "6.0"]]


def test_a_part_can_be_split_again() -> None:
    twice = people().split_by("sex")["M"].split_by("age")[">=65"]
    assert "A (N = 1), B (N = 2)" in repr(twice)


def test_a_wrong_name_stops() -> None:
    with pytest.raises(ts.InputError, match="Did you mean 'sex'"):
        people().split_by("sexx")
    with pytest.raises(ts.InputError, match="each column once"):
        people().split_by(["sex", "sex"])


def test_the_number_of_subjects_is_known() -> None:
    people = pd.DataFrame({"id": [1, 2, 3, 4], "arm": ["A", "B", None, "B"], "in": 1})
    subjects = ts.subject_data(people, id="id", by="arm")
    assert subjects.n == 4  # also the one without a group
    parts = ts.subject_data(people, id="id", where={"id": [1, 2, 4]}).split_by("arm")
    assert [(arm, one.n) for arm, one in parts.items()] == [("A", 1), ("B", 2)]
    assert repr(parts["A"]) == "1 subject"
