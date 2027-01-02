"""``F``, ``f`` and ``F `` of one variable: a note names what counts apart."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from table_data import only_page

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(8),
        "arm": ["A", "B"] * 4,
        "sex": ["F", "f", "F ", "M", "M", "F", None, "M"],
        "site": [
            "North",
            "North ",
            " North",
            "South",
            "South",
            "South",
            "East",
            "East",
        ],
    }
)
EVENTS = pd.DataFrame(
    {
        "id": [0, 0, 1, 2, 3],
        "term": ["Dry mouth", "dry  mouth", "Nausea", "Nausea", "Rash"],
        "visit": ["Week 1", "Week 2", "Week 1", "Week 1", "Week 1"],
    }
)
STUDY = ts.subject_data(PEOPLE, id="id", by="arm")


def notes(table: Any) -> list[str]:
    return [one for one in only_page(table).notes if '"' in one]


def test_a_counted_variable() -> None:
    made = STUDY.table(labels={"sex": "Sex"}).add_count("sex", "site", stats="n")
    labels = [label.strip() for label, _ in only_page(made).rows]
    assert labels[1:4] == ["F", "f", "M"]
    assert notes(made) == ['Sex: "F" and "f" count as different values.']


def test_blanks_at_the_ends_are_joined_without_a_note() -> None:
    made = STUDY.table().add_count("site", stats="n")
    shown = sorted(label.strip() for label, _ in only_page(made).rows)
    assert shown == ["East", "North", "South"]
    assert notes(made) == []


@pytest.mark.parametrize("levels", [["F", "f", "M"], {"Women": ["F", "f"], "Men": "M"}])
def test_levels_say_it_already(levels: Any) -> None:
    assert notes(STUDY.table(levels={"sex": levels}).add_count("sex")) == []


def test_a_column_and_terms() -> None:
    assert notes(STUDY.table(columns="sex").add_count("arm")) == [
        'sex: "F" and "f" count as different values.'
    ]
    assert notes(STUDY.table(EVENTS).add_count("term")) == [
        'term: "Dry mouth" and "dry  mouth" count as different values.'
    ]
    week = STUDY.table(EVENTS, where={"visit": "Week 1"}).add_count("term")
    assert notes(week) == []  # there only one of them is left


@pytest.mark.parametrize(
    ("want", "text"),
    [
        ("F", 'sex: "F" counts, and "f" (1 subject) does not.'),
        ("!=F", 'sex: "f" counts, and "F" (3 subjects) does not.'),
        (["F", "f"], None),
        ("M", None),
    ],
)
def test_a_condition(want: Any, text: str | None) -> None:
    found = [text] if text else []
    rule = {"sex": want}
    table = STUDY.table()
    assert notes(table.add_count(rows={"Here": rule})) == found
    assert notes(table.add_count(rows="Here", where=rule)) == found
    only = ts.subject_data(PEOPLE, id="id", by="arm", where=rule)
    assert notes(only.table().add_count(rows="Here")) == found


def test_a_condition_on_records() -> None:
    table = STUDY.table(EVENTS)
    made = table.add_count(rows="Here", where={"term": "Dry mouth"})
    assert notes(made) == [
        'term: "Dry mouth" counts, and "dry  mouth" (1 record) does not.'
    ]
    whole = STUDY.table(EVENTS, where={"term": "Dry mouth"}).add_count(rows="Here")
    assert notes(whole) == notes(made)
    week = {"term": "Dry mouth", "visit": "Week 1"}
    assert notes(table.add_count(rows="Here", where=week)) == []


def test_many_words_make_a_short_note() -> None:
    words = [f"word{x}" for x in "abcdef"]
    data = pd.DataFrame({"x": [*words, *map(str.upper, words)]})
    found = notes(ts.table(data, one_row_per_subject=True).add_count("x"))
    assert len(found) == 1
    assert found[0].endswith("The same for 3 more words.")
