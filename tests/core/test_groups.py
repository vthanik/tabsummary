"""Who is counted, in which group, and in which order."""

import datetime as dt

import pandas as pd
import pytest
from make import PEOPLE

import tabsummary as ts
from tabsummary import InputError
from tabsummary._data import Data
from tabsummary._groups import levels_of, natural


def order(frame, name, levels=None):
    return [one.label for one in levels_of(Data(frame), name, levels)]


# ---- order


def test_people_sort_numbers_by_size():
    texts = ["Week 10", "Week 2", "Baseline", ">80", "<65", "65-80", "week 3", "10 mg",
             "9 mg", "≥100"]  # fmt: skip
    assert sorted(texts, key=natural) == [
        "9 mg", "10 mg", "<65", "65-80", ">80", "≥100", "Baseline", "Week 2", "week 3",
        "Week 10",
    ]  # fmt: skip


VISITS = pd.DataFrame(
    {
        "visit": ["Week 2", "End", "Baseline", "Week 10", None],
        "visitN": [2, 99, 0, 10, None],
    }
)


def test_the_three_rules_of_the_order():
    said = {"visit": ["End", "Baseline", "Week 2", "Week 10"]}
    assert order(VISITS, "visit", said) == ["End", "Baseline", "Week 2", "Week 10"]
    assert order(VISITS, "visit") == ["Baseline", "Week 2", "Week 10", "End"]
    alone = VISITS.drop(columns="visitN")
    assert order(alone, "visit") == ["Baseline", "End", "Week 2", "Week 10"]


def test_the_number_with_an_n_wins_over_num():
    data = pd.DataFrame({"VISIT": ["a", "b"], "VISITN": [2, 1], "VISITNUM": [1, 2]})
    assert order(data, "VISIT") == ["b", "a"]


def test_one_visit_with_two_numbers_does_not_lose_the_order():
    odd = {"visit": ["End", "End", "Week 10", "Unscheduled", "Unscheduled"]}
    more = pd.DataFrame({**odd, "visitN": [-1, None, 10, 2.1, 10.2]})
    assert order(pd.concat([VISITS, VISITS, more]), "visit") == [
        "Baseline", "Week 2", "Unscheduled", "Week 10", "End",
    ]  # fmt: skip


@pytest.mark.parametrize(
    ("text", "number"),
    [("MCRIT1ML", "MCRIT1MN"), ("AVALC", "AVAL"), ("BASEC", "BASE"),
     ("APERIODC", "APERIOD"), ("ASPERC", "ASPER"), ("AEBODSYS", "AEBODSYN"),
     ("PARAMCD", "PARAMN"), ("LBSTRESC", "LBSTRESN")],
)  # fmt: skip
def test_the_other_pairs_of_text_and_number(text, number):
    data = pd.DataFrame({text: ["Low", "High", "Mid"], number: [1, 3, 2]})
    assert order(data, text) == ["Low", "Mid", "High"]


@pytest.mark.parametrize(
    ("values", "want"),
    [
        ([10, 9, 1.5], ["1.5", "9", "10"]),
        ([True, None, False], ["Yes", "No"]),
        ([True], ["Yes", "No"]),
        ([dt.date(2024, 5, 1), dt.date(2023, 1, 1)], ["2023-01-01", "2024-05-01"]),
        (["1", 1, "2"], ["1", "2"]),  # text and number of the same kind are one level
        (["A", "A ", "B"], ["A", "B"]),
    ],
)
def test_order_of_other_kinds(values, want):
    assert order(pd.DataFrame({"x": pd.Series(values, dtype=object)}), "x") == want


# ---- levels=


# ---- the groups


# ---- subjects and other tables


def test_two_rows_for_a_subject_stop():
    twice = pd.concat([PEOPLE, PEOPLE.iloc[[1, 4]]])
    with pytest.raises(InputError, match=r"but 2 have more: 2, 5\. Keep one row"):
        ts.subject_data(twice, id="id", by="arm")
    with pytest.raises(InputError, match="but 1 has more: 2"):
        ts.subject_data(twice.iloc[:9], id="id")


def test_a_subject_without_a_name_stops():
    with pytest.raises(InputError, match="id is empty in 1 row of the subjects"):
        ts.subject_data(PEOPLE.assign(id=[None, *range(2, 9)]), id="id")


# ---- one table, and names that are strange
