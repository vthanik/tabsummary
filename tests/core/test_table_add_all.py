"""``.add_all()``: every column of the subjects, counted or summarized."""

from __future__ import annotations

import warnings
from datetime import date
from typing import Any

import pandas as pd
import polars as pl
import pytest
from table_data import EVENTS, InputError, safety, stops

import tabsummary as ts

SIZE = 120
PEOPLE = pd.DataFrame(
    {
        "id": range(SIZE),
        "arm": ["A", "B"] * (SIZE // 2),
        "age": [20 + i % 50 for i in range(SIZE)],
        "sex": ["F", "M", "M"] * (SIZE // 3),
        "icu": [i % 2 for i in range(SIZE)],
        "smoker": [i % 3 == 0 for i in range(SIZE)],
        "weight": [60 + i / 7 for i in range(SIZE)],
    }
)
OTHER = PEOPLE.assign(
    name=[f"Name {i}" for i in range(SIZE)],
    town=[f"Town {i % 30}" for i in range(SIZE)],
    start=[date(2024, 1, 1 + i % 28) for i in range(SIZE)],
    number=[90000 + 7 * i for i in range(SIZE)],
    empty=[None] * SIZE,
)


def table(data: Any = PEOPLE, **words: Any) -> Any:
    return ts.table(data, id="id", **{"columns": "arm", **words})


def kinds(made: Any) -> list[tuple[str, str]]:
    """The columns in the rows, and whether they are counted."""
    found = made.numbers.drop_duplicates(["kind", "column"])
    return [*zip(found["column"], found["kind"], strict=True)]


ALL = [
    ("age", "summary"), ("sex", "count"), ("icu", "count"), ("smoker", "count"),
    ("weight", "summary"),
]  # fmt: skip


@pytest.mark.parametrize("frame", [pd.DataFrame, pl.DataFrame])
def test_all_columns_but_the_id_and_the_treatment(frame: Any) -> None:
    data = frame(PEOPLE.to_dict("list"))
    made = table(data).add_all()
    numbers = made.numbers if frame is pd.DataFrame else made.numbers.to_pandas()
    found = numbers.drop_duplicates(["kind", "column"])
    assert [*zip(found["column"], found["kind"], strict=True)] == ALL


def test_it_is_the_same_as_one_step_for_each() -> None:
    by_hand = table().add_summary("age").add_count("sex", "icu", "smoker")
    assert str(table().add_all()) == str(by_hand.add_summary("weight"))


def test_columns_of_the_table_do_not_print_twice() -> None:
    made = table(pages="sex", subgroups="smoker").add_summary("age").add_all()
    assert kinds(made) == [ALL[0], ALL[2], ALL[4]]


def test_what_does_not_fit_is_left_out_and_named() -> None:
    with pytest.warns(ts.SummaryWarning) as heard:
        made = table(OTHER).add_all()
    assert kinds(made) == ALL
    assert len(heard) == 1
    said = str(heard[0].message)
    for part in (
        "name (120 different values)", "town (30 different values)", "start (dates)",
        "number (a number for each subject)", "empty (no values)", ".add_count(",
    ):  # fmt: skip
        assert part in said


def test_a_column_that_the_user_names_prints_in_any_case() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        made = table(OTHER).add_all("town", "start", "number", "age")
    assert [name for name, _ in kinds(made)] == ["town", "start", "number", "age"]


def test_levels_say_that_a_column_has_categories() -> None:
    towns = {"town": {"One": "Town 1", "Two": "Town 2"}}
    with pytest.warns(ts.SummaryWarning):
        made = table(OTHER, levels=towns).add_all()
    assert ("town", "count") in kinds(made)


def test_a_column_that_holds_only_an_order_is_not_printed() -> None:
    data = PEOPLE.assign(SEXN=[1, 2, 2] * 40, rank=[2, 1, 1] * 40).rename(
        columns={"sex": "SEX"}
    )
    assert "SEXN" not in dict(kinds(table(data).add_all()))
    made = table(data, levels={"SEX": "rank"}).add_all()
    assert "rank" not in dict(kinds(made))


# ---- categorical= and continuous=


def test_only_these_columns_are_counted_and_numbers_are_still_found() -> None:
    with pytest.warns(ts.SummaryWarning, match=r"icu \(not in categorical=\)"):
        made = table().add_all(categorical=["sex"])
    assert kinds(made) == [ALL[0], ALL[1], ALL[4]]


def test_only_these_columns_are_summarized_and_categories_are_still_found() -> None:
    assert kinds(table().add_all(continuous="age")) == ALL[:4]


def test_a_number_can_be_counted_and_a_number_with_two_values_summarized() -> None:
    made = table().add_all(categorical=["age"], continuous=["icu"])
    assert kinds(made) == [("age", "count"), ("icu", "summary")]


def test_both_lists_are_exact_and_nothing_is_said() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        made = table(OTHER).add_all(categorical=["sex"], continuous=["age"])
    assert kinds(made) == ALL[:2]


def test_an_empty_list_means_none_of_this_kind() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        made = table().add_all(categorical=[])
        assert kinds(made) == [ALL[0], ALL[4]]
        assert kinds(table().add_all(continuous=[])) == ALL[1:4]


def test_the_order_is_that_of_the_data_or_of_the_names() -> None:
    made = table().add_all(categorical=["icu", "sex"], continuous=["weight", "age"])
    assert kinds(made) == [ALL[0], ALL[1], ALL[2], ALL[4]]
    made = table().add_all("weight", "icu", "age")
    assert kinds(made) == [ALL[4], ALL[2], ALL[0]]


# ---- stats=


def test_statistics_of_all_numbers_or_of_some_columns() -> None:
    one = table().add_all(stats="mean (sd)")
    hand = table().add_summary("age", stats="mean (sd)")
    hand = hand.add_count("sex", "icu", "smoker").add_summary(
        "weight", stats="mean (sd)"
    )
    assert str(one) == str(hand)
    some = table().add_all(stats={"age": "median [q1, q3]", "sex": "n"})
    hand = (
        table().add_summary("age", stats="median [q1, q3]").add_count("sex", stats="n")
    )
    hand = hand.add_count("icu", "smoker").add_summary("weight")
    assert str(some) == str(hand)


def test_the_statistics_also_find_a_column_by_its_label() -> None:
    labels = {"age": "Age (years)"}
    made = table(labels=labels).add_all("age", stats={"Age (years)": "median"})
    assert str(made) == str(table(labels=labels).add_summary("age", stats="median"))


# ---- errors


def test_errors_of_the_lists() -> None:
    def add(*names: str, **said: Any) -> Any:
        return lambda: table().add_all(*names, **said)

    stops(
        add(categorical=["sex", "age"], continuous=["age"]),
        r'Write categorical=\["sex"\], continuous=\["age"\]',
    )
    stops(
        add(categorical=["sex"], continuous=["age", "sex"]),
        r'Write categorical=\["sex"\], continuous=\["age"\]',
    )
    stops(
        add(continuous=["age", "sex"]),
        r"sex in continuous= holds 'F'",
        r'Write categorical=\["sex"\], continuous=\["age"\]',
    )
    stops(add(categorical=["sexx"]), "no variable 'sexx'", "Did you mean 'sex'")
    stops(add("agge"), "no variable 'agge'", "Did you mean 'age'")
    stops(add(categorical=["sex", "arm"]), "arm stands in columns=", "Leave it out")
    stops(add("age", categorical="sex"), r'\.add_all\("age", "sex", ...\)')
    stops(
        add("age", "icu", "sex", categorical="sex"),
        r'Write categorical=\["sex", "icu"\]',
    )
    stops(add(categorical=[], continuous=[]), "no variable is left", r"\.add_all\(")


def test_errors_of_the_statistics() -> None:
    stops(
        lambda: table().add_all(nonnormal=["age"]), r"stats=\{.age.: .median \[q1, q3\]"
    )
    stops(lambda: table().add_all(stats={"Average": "mean"}), "'Average'", "'weight'")
    stops(lambda: table().add_all("sex", stats="mean"), "none is printed here")
    stops(
        lambda: table().add_all("sex", "age", stats={"aeg": "mean"}),
        'Write stats={"age"',
    )
    with pytest.raises(InputError) as error:  # a count has no mean to show
        table().add_all("sex", stats={"aeg": "mean"})
    assert "mean (sd)" not in str(error.value)


def test_records_and_finished_numbers_have_no_columns_of_subjects() -> None:
    stops(
        lambda: safety().table(EVENTS).add_all(), "records", r"\.table\(\)\.add_all\(\)"
    )
    stops(lambda: ts.table().add_all(), "add_all")


def test_the_condition_of_the_study_is_no_variable() -> None:
    study = ts.subject_data(
        PEOPLE.assign(safe="Y"), id="id", by="arm", where={"safe": "Y"}
    )
    assert kinds(study.table().add_all()) == ALL


def test_a_number_with_three_values_is_summarized() -> None:
    three = PEOPLE.assign(grade=[i % 3 for i in range(SIZE)])[["id", "arm", "grade"]]
    assert kinds(table(three).add_all()) == [("grade", "summary")]


def test_statistics_need_a_number_and_the_message_shows_one_of_the_table() -> None:
    stops(
        lambda: table().add_all("sex", "icu", stats="mean"),
        "none is printed here", r'continuous=\["icu"\]',
    )  # fmt: skip
    stops(lambda: table().add_all("sex", stats="mean"), "Leave stats= out")
    stops(lambda: table().add_all(stats={"agee": "mean"}), r'stats=\{"age": "mean')
