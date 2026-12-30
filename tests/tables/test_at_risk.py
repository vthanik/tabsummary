"""``at_risk=``: only those who can have an event count in its row."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from test_counts import EVENTS, GRADES, PEOPLE, count

import tabsummary as ts

MEN = {"sex": "M"}


def cells(result: ts.Result, *labels: str) -> list[str]:
    return [result.stats(categories="n/N").cell(label, "A") for label in labels]


def test_the_rows_below_have_the_same_100_percent() -> None:
    grades = count(["term", "grade"], levels=GRADES, at_risk={"Itch": MEN})
    assert cells(grades, "Itch", "Itch > low", "Itch > high") == ["1/2"] * 3
    assert cells(grades, "Rash", "Rash > low") == ["1/3"] * 2


def test_the_terms_of_a_class_and_the_rows_below_a_flag_too() -> None:
    with pytest.warns(ts.SummaryWarning, match="1 subject"):
        kinds = count(["kind", "term"], at_risk={"Skin": MEN})
        assert cells(kinds, "Skin", "Skin > Itch") == ["1/2"] * 2
    flags = {"Related": {"related": "Y", "First week": {"week": 1}}}
    both = count(None, flags=flags, at_risk={"Related": MEN})
    assert cells(both, "Related", "Related > First week") == ["1/2"] * 2
    terms = count("term", flags={"Related": {"related": "Y"}}, at_risk={"Related": MEN})
    assert cells(terms, "Related", "Related > Itch") == ["1/2"] * 2


def test_a_row_with_two_restrictions_needs_both() -> None:
    risk = {"Heart": {"sex": "F"}, "Beat": {"who": 5}}
    with pytest.warns(ts.SummaryWarning):
        result = count(["kind", "term"], at_risk=risk).stats(categories="n/N")
        assert result.cell("Heart", "B") == "1/1"
        assert result.cell("Heart > Beat", "B") == "1/1"


def test_a_condition_can_name_columns_of_both_data_frames() -> None:
    result = count(at_risk={"Itch": MEN | {"week": 1}})
    assert cells(result, "Itch") == ["1/1"]


def test_other_rows_of_a_restricted_class_are_restricted_too() -> None:
    data = pd.DataFrame(
        {"who": [1, 3, 1], "kind": "Skin", "term": ["Itch", "Itch", "Rash"]}
    )
    result = count(
        ["kind", "term"], data, at_risk={"Skin": MEN}, others="Other", at_least=2
    )
    assert cells(result, "Skin", "Skin > Itch", "Skin > Other") == ["2/2", "2/2", "1/2"]


def test_a_warning_counts_the_events_that_are_left_out() -> None:
    said = (
        "at_risk=: 1 subject in the row 'Rash' does not meet the condition sex = M "
        "and is not counted. Check the data and the condition."
    )
    with pytest.warns(ts.SummaryWarning) as found:
        assert cells(count(at_risk={"Rash": MEN}), "Rash") == ["0/2"]
    assert {str(one.message) for one in found} == {said}


def test_the_note_names_percentages_only_if_there_are_some() -> None:
    result = count(at_risk={"Itch": MEN})
    said = "Itch: percentages are based only on subjects with sex = M."
    assert said in result.notes
    assert "Itch: only subjects with sex = M are counted." in result.stats("n").notes


@pytest.mark.parametrize("wrong", ["days", ["Itch"]])
def test_a_wrong_form_names_the_other_parameter(wrong: Any) -> None:
    people = PEOPLE.assign(days=10)
    subjects = ts.subject_data(people, id="who", by="arm")
    with pytest.raises(ts.InputError, match="use time_at_risk="):
        subjects.counts(EVENTS, "term", at_risk=wrong)
