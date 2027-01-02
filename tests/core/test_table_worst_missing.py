"""The worst value of a subject who also has a record without one."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from table_data import only_page

import tabsummary as ts

PEOPLE = pd.DataFrame({"id": range(1, 7), "arm": ["A", "B"] * 3})
EVENTS = pd.DataFrame(
    [
        (1, "Headache", "MILD", "N"), (1, "Nausea", None, "N"),
        (2, "Headache", "SEVERE", "N"), (2, "Headache", None, "Y"),
        (3, "Nausea", "MILD", "Y"), (4, "Nausea", None, "N"),
        (5, "Headache", "MILD", "Y"), (5, "Nausea", "SEVERE", "N"),
    ],
    columns=["id", "term", "severity", "serious"],
)  # fmt: skip
"""Subject 1 is mild and missing, 2 severe and missing, 4 only missing, 5 is mild with
headache and severe with nausea, and the severe event is not the serious one."""
CLASSES = {"Mild": "MILD", "Severe": ["SEVERE", None]}


def table(order: Any, **words: Any) -> Any:
    safety = ts.subject_data(PEOPLE, id="id", by="arm")
    return safety.table(EVENTS, per_subject={"severity": order}, **words)


def printed(made: Any) -> dict[str, list[str]]:
    return {
        text: [c.split(" ")[0] for c in cells] for text, cells in only_page(made).rows
    }


def notes(made: Any) -> list[str]:
    return [str(one) for one in only_page(made).notes]


def test_a_missing_value_counts_where_none_stands() -> None:
    worst = table(["MILD", "SEVERE", None], levels={"severity": CLASSES})
    assert printed(worst.add_count("severity")) == {
        "Mild": ["1", "0"], "Severe": ["2", "2"],
    }  # fmt: skip
    last = table(["MILD", "SEVERE", None]).add_count("severity")
    assert printed(last) == {
        "MILD": ["1", "0"], "SEVERE": ["1", "0"], "Missing": ["1", "2"],
    }  # fmt: skip
    middle = table(["MILD", None, "SEVERE"]).add_count("severity")
    assert printed(middle) == {
        "MILD": ["1", "0"], "SEVERE": ["1", "1"], "Missing": ["1", "1"],
    }  # fmt: skip


@pytest.mark.parametrize("empty", [float("nan"), pd.NA, pd.NaT])
def test_each_word_for_missing_does(empty: Any) -> None:
    last = table(["MILD", "SEVERE", empty]).add_count("severity")
    assert printed(last)["Missing"] == ["1", "2"]


def test_the_order_in_the_note_shows_the_missing_value() -> None:
    last = table(["MILD", "SEVERE", None])
    said = "Each subject is counted once, at the last value in this order: "
    assert f"{said}MILD, SEVERE, missing." in notes(last.add_count("severity"))
    worst = table(["MILD", "SEVERE", None], levels={"severity": CLASSES})
    assert f"{said}Mild, Severe." in notes(worst.add_count("severity"))
    named = {"severity": {"Mild": "MILD", "Severe": "SEVERE", "Unknown": None}}
    made = table([None, "MILD", "SEVERE"], levels=named).add_count("severity")
    assert f"{said}Unknown, Mild, Severe." in notes(made)


def test_without_none_a_note_counts_who_also_has_a_missing_value() -> None:
    plain = table(["MILD", "SEVERE"], labels={"severity": "Severity"})
    note = "2 subjects also have a record with a missing value of Severity."
    assert note in notes(plain.add_count("severity"))
    one = plain.add_count("severity", where={"term": "Headache"})
    assert "1 subject also has a record with a missing value of Severity." in notes(one)
    for quiet in (
        table(["MILD", "SEVERE", None]).add_count("severity"),
        table("each").add_count("severity"),
        plain.add_count("severity", where={"term": "Nausea"}),
    ):
        assert not any("also ha" in text for text in notes(quiet))


@pytest.mark.parametrize("where", ["row_groups", "columns"])
def test_each_visit_counts_for_itself(where: str) -> None:
    """Subject 2 has both with headache. Subject 1 has one value and one visit each."""
    safety = ts.subject_data(PEOPLE, id="id", by="arm")
    words = {"row_groups": "term"} if where == "row_groups" else {"columns": "term"}
    made = safety.table(EVENTS, per_subject={"severity": ["MILD", "SEVERE"]}, **words)
    said = [text for text in notes(made.add_count("severity")) if "also ha" in text]
    assert said == ["1 subject also has a record with a missing value of severity."]


def test_the_worst_value_is_chosen_again_in_each_term_and_condition() -> None:
    """Subject 5: mild headache, severe nausea, and the serious event is mild."""
    plain = table(["MILD", "SEVERE"])
    terms = plain.add_count("term").add_count("severity", inside="term")
    rows = [
        (text, [c.split(" ")[0] for c in cells])
        for text, cells in only_page(terms).rows
    ]
    at = {text: i for i, (text, _) in enumerate(rows)}
    head, nausea = at["Headache"], at["Nausea"]
    assert dict(rows[head + 1 :][:2])["MILD"] == ["2", "0"]
    assert dict(rows[nausea + 1 :][:2])["SEVERE"] == ["1", "0"]
    serious = plain.add_count("severity", where={"serious": "Y"})
    assert printed(serious)["MILD"] == ["2", "0"]
    assert "SEVERE" not in printed(serious)


def test_the_note_counts_inside_the_rows_in_which_the_value_is_chosen() -> None:
    """Only subject 2 has both with one term. Subject 1 has them with two terms."""
    made = table(["MILD", "SEVERE"]).add_count("severity", inside="term")
    said = [text for text in notes(made) if "also ha" in text]
    assert said == ["1 subject also has a record with a missing value of severity."]
    grades = table(["MILD", "SEVERE"]).add_count("term", inside="severity")
    said = [text for text in notes(grades) if "also ha" in text]
    assert said == ["2 subjects also have a record with a missing value of severity."]


def test_none_in_the_list_says_nothing_if_no_value_is_missing() -> None:
    """Then the note has no word on it, and 1, 3 is the order of the numbers."""
    data = EVENTS.dropna().assign(grade=lambda x: x["severity"].map(len))
    safety = ts.subject_data(PEOPLE, id="id", by="arm")
    words = safety.table(data, per_subject={"severity": ["MILD", "SEVERE", None]})
    last = "Each subject is counted once, at the last value in this order: MILD, "
    assert notes(words.add_count("severity")) == [f"{last}SEVERE."]
    numbers = safety.table(data, per_subject={"grade": [4, 6, None]})
    highest = "Each subject is counted at the highest level."
    assert notes(numbers.add_count("grade")) == [highest]


def test_numbers_stay_as_they_are() -> None:
    grades = EVENTS.assign(grade=EVENTS["severity"].map({"MILD": 1, "SEVERE": 3}))
    safety = ts.subject_data(PEOPLE, id="id", by="arm")
    made = [
        safety.table(grades, per_subject={"grade": order}).add_count("grade")
        for order in ("highest", [1, 3], "lowest")
    ]
    assert printed(made[0]) == printed(made[1])
    assert "Each subject is counted at the highest level." in notes(made[0])
    note = "2 subjects also have a record with a missing value of grade."
    for one in made:
        assert [text for text in notes(one) if "also ha" in text] == [note]
    last = safety.table(grades, per_subject={"grade": [1, 3, None]}).add_count("grade")
    assert not any("highest" in text for text in notes(last))
    assert printed(last)["Missing"] == ["1", "2"]


def test_a_rate_follows_the_same_order() -> None:
    people = PEOPLE.assign(days=100)
    safety = ts.subject_data(people, id="id", by="arm")
    for order, want in ((["MILD", "SEVERE"], "2"), (["MILD", "SEVERE", None], "1")):
        made = safety.table(EVENTS, per_subject={"severity": order}).add_rate(
            "severity", count="subjects", time="days", time_unit="days", stats="n",
            per="100 days",
        )  # fmt: skip
        assert printed(made)["MILD"] == [want, "0"]
        assert any("also have a record" in x for x in notes(made)) is (want == "2")
