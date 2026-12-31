"""A note counts subjects, and a code such as ``AEREL`` is not in it."""

from __future__ import annotations

import pandas as pd
import pytest

import tabsummary as ts

PEOPLE = pd.DataFrame({"id": range(1, 9), "arm": ["A", "B"] * 4, "STAGE": [1, 2] * 4})
EVENTS = pd.DataFrame(
    {
        "id": [1, 1, 1, 2, 3, 3, 4],
        "term": ["Rash", "Rash", "Cough", "Rash", "Cough", "Rash", "Rash"],
        "AEREL": ["PROBABLE", None, None, None, "NONE", "PROBABLE", "NONE"],
        "AVISIT": ["Week 1", None, None, "Week 1", "Week 2", None, "Week 2"],
        "x": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
    }
)
SAFETY = ts.subject_data(PEOPLE, id="id", by="arm")
RELATED = {"Related to study drug": {"AEREL": ["PROBABLE", None]}}


def notes(table) -> str:
    return "\n".join(table.notes)


def test_missing_values_of_a_flag_count_subjects_and_show_no_code() -> None:
    # Three rows, but two subjects.
    text = notes(SAFETY.counts(EVENTS, flags=RELATED))
    assert "Related to study drug: includes 2 subjects with a missing value." in text
    assert "AEREL" not in text and "row" not in text.split("includes")[1][:40]


def test_the_label_of_the_user_comes_first() -> None:
    labels = {"AEREL": "Relationship to study drug"}
    text = notes(SAFETY.counts(EVENTS, flags=RELATED, labels=labels))
    assert "includes 2 subjects with missing relationship to study drug." in text


def test_a_count_of_events_keeps_its_word() -> None:
    text = notes(SAFETY.counts(EVENTS, flags=RELATED, unit="events"))
    assert "includes 3 events with a missing value." in text


def test_left_out_records_do_not_sound_like_left_out_subjects() -> None:
    table = SAFETY.summary(EVENTS, "x", within="AVISIT", labels={"AVISIT": "Visit"})
    text = notes(table)
    assert "Excluded: 3 records of 2 subjects with missing visit." in text


def test_missing_in_a_table_of_subjects() -> None:
    people = PEOPLE.assign(AGE=[60, None, 50, 40, None, 30, 20, 10])
    table = ts.summary(people, {"AGE": "Age"}, by="arm", id="id").stats("mean")
    assert "Age: missing in 2 subjects (A: 1, B: 1)." in notes(table)
    table = ts.summary(people, "AGE", by="arm").stats("mean")
    assert "AGE: missing in 2 subjects (A: 1, B: 1)." in notes(table)


def test_other_values_of_repeated_data() -> None:
    table = SAFETY.counts(EVENTS, "term", levels={"term": ["Cough"]})
    assert "Not shown: 5 records of 4 subjects with another value of term (Rash)." in (
        notes(table)
    )


def test_a_row_of_the_table_keeps_its_name() -> None:
    table = SAFETY.summary(PEOPLE.assign(STAGE=[1, None] * 4), "STAGE").stats("mean")
    assert "STAGE: missing in 4 subjects" in notes(table)


@pytest.mark.parametrize("id", ["id", None])
def test_the_note_of_a_figure(id: str | None) -> None:
    people = PEOPLE.assign(DIET=["HIGH", None, "LOW", "LOW"] * 2, y=range(8))
    plot = ts.plot.boxplot(people, "y", by="DIET", id=id, labels={"DIET": "Diet"})
    text = "\n".join(plot.notes)
    assert "2 subjects with missing diet" in text


def test_a_group_with_a_code_as_its_name() -> None:
    people = PEOPLE.assign(ARM=["A", "B", None, "C"] * 2, x=1)
    table = ts.summary(people, "x", by="ARM", id="id", levels={"ARM": ["A", "B"]})
    assert "Excluded: 2 subjects in other groups." in notes(table)
    assert "Excluded: 2 subjects without a group." in notes(table)


def test_nobody_said_that_the_subjects_are_repeated() -> None:
    table = ts.summary(EVENTS, "x", within="AVISIT", labels={"AVISIT": "Visit"})
    assert "Excluded: 3 records with missing visit." in notes(table)
