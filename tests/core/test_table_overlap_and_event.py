"""A test says when subjects would drop out of it, and a hint never guesses an event."""

import pandas as pd
import pytest

import tabsummary as ts

DOSES = pd.DataFrame(
    {"id": range(8), "arm": list("AAAABBBB"), "dose": [0, 10, 20, 20, 0, 0, 10, 10]}
)
SAFETY = ts.subject_data(DOSES, id="id", by="arm")


def p_of(levels):
    table = SAFETY.table(levels={"dose": levels}).add_count("dose")
    return table.add_comparison("p-value").numbers


def test_subjects_only_in_the_wider_class_stop_the_test():
    with pytest.raises(ts.InputError, match=r"3 subjects.*\"Any dose\", which"):
        p_of({"None": 0, "Any dose": ">0", "High": 20})


def test_a_wider_class_takes_no_part_if_its_subjects_have_a_class():
    with_any = p_of({"None": 0, "Any dose": ">0", "Low": 10, "High": 20})
    without = p_of({"None": 0, "Low": 10, "High": 20})
    (one,), (other,) = (n[n["statistic"] == "p"]["value"] for n in (with_any, without))
    assert one == other


def test_two_classes_with_the_same_values_stop_the_test():
    # Each one is inside the other, so none is the wider one.
    with pytest.raises(ts.InputError, match="dose has several"):
        p_of({"None": 0, "Ten": [10, 20], "Any dose": ">0"})


def test_the_hint_shows_the_values_of_the_event_column():
    data = pd.DataFrame({"id": range(4), "time": [1, 2, 3, 4], "cnsr": [0, 1, 1, 0]})
    table = ts.table(data, id="id")
    with pytest.raises(ts.InputError, match=r"cnsr holds 0 and 1.*it happened") as e:
        str(table.add_survival(time="time", time_unit="months", event="cnsr"))
    assert '{"cnsr": 1}' not in str(e.value)


def test_the_method_of_a_corrected_p_names_the_correction():
    three = pd.DataFrame({"id": range(9), "arm": list("AAABBBCCC")})
    three["x"] = [1.0, 2, 3, 3, 4, 6, 5, 7, 8]
    table = ts.subject_data(three, id="id", by="arm").table().add_summary("x")
    numbers = table.add_comparison("p-value", reference="A", p_adjust="holm").numbers
    methods = {*numbers[numbers["statistic"] == "p"]["method"]}
    assert methods == {"Welch t test, Holm"}


def test_explain_says_how_many_subjects_a_test_of_all_rows_uses():
    doses = DOSES.assign(grade=["mild", "severe", "mild", None] * 2)
    table = ts.subject_data(doses, id="id", by="arm").table().add_count("grade")
    told = str(table.add_comparison("p-value").explain("grade", "p-value"))
    assert "Tests 6 of 8 subjects: the others have no value." in told


GRADES = pd.DataFrame(
    {"id": range(8), "arm": list("AAAABBBB"), "grade": list("LMHHLLMM")}
)
RANKS = {"tests": {"grade": "wilcoxon"}}


def by_rank(data, **words):
    table = ts.subject_data(data, id="id", by="arm").table().add_count("grade")
    return table.add_comparison("p-value", **RANKS, **words).numbers


def test_an_ordered_category_brings_its_order_to_the_rank_test():
    grade = pd.Categorical(GRADES["grade"], ["L", "M", "H"], ordered=True)
    found = by_rank(GRADES.assign(grade=grade))
    numbers = GRADES.assign(grade=GRADES["grade"].map({"L": 1, "M": 2, "H": 3}))
    table = ts.subject_data(numbers, id="id", by="arm").table().add_summary("grade")
    want = table.add_comparison("p-value", tests="wilcoxon").numbers
    (one,), (other,) = (n[n["statistic"] == "p"]["value"] for n in (found, want))
    assert one == pytest.approx(other)


def test_a_rank_test_of_single_rows_says_how_to_rank_all():
    with pytest.raises(ts.InputError, match="Leave each= out"):
        by_rank(GRADES, each="row")
