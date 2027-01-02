"""The order of the rows, and rows that only some subjects can have.

All expected numbers are counted by hand from the small data of this file.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from table_data import labels, only_page, ordered, row

import tabsummary as ts

WHO = {
    ("Head", "Ache"): [0, 5, 6, 7],
    ("Head", "Dizzy"): [0, 1, 5],
    ("Skin", "Itch"): [3, 4, 5, 8, 9],
    ("Skin", "Rash"): [0, 1, 2, 5],
    ("Skin", "Spot"): [0],
}
EVENTS = pd.DataFrame(
    [{"id": i, "body": b, "term": t} for (b, t), who in WHO.items() for i in who]
)
TEN = pd.DataFrame({"id": range(10), "arm": ["A"] * 5 + ["B"] * 5})


@pytest.mark.parametrize(
    ("sort", "order"),
    [
        # all: Itch 5, Ache 4, Rash 4, Dizzy 3, Spot 1
        ("frequency", "Itch Ache Rash Dizzy Spot"),
        # A: Rash 3, Dizzy 2, Itch 2, Ache 1, Spot 1
        ("A", "Rash Dizzy Itch Ache Spot"),
        # B: Ache 3, Itch 3, Dizzy 1, Rash 1, Spot 0
        ("B", "Ache Itch Dizzy Rash Spot"),
        (None, "Ache Dizzy Itch Rash Spot"),
    ],
)
def test_rows_with_the_same_number_follow_the_alphabet(sort: Any, order: str) -> None:
    """Counted by hand, the numbers stand beside each case."""
    said = {} if sort is None else ordered(sort)
    table = ts.subject_data(TEN, id="id", by="arm").table(EVENTS)
    assert labels(only_page(table.add_count("term", **said))) == order.split()


PEOPLE = pd.DataFrame({"id": [1, 2, 3, 4, 5], "arm": [*"AAABB"], "sex": [*"MFMMF"]})
MEN = {"sex": "M"}


def cells(events: pd.DataFrame, *names: str, at_risk: Any) -> Any:
    table = ts.subject_data(PEOPLE, id="id", by="arm").table(events)
    inside, term = names
    return only_page(table.add_count(term, inside=inside, stats="n/N", at_risk=at_risk))


def test_the_grades_of_a_term_have_the_100_percent_of_the_term() -> None:
    """A has the men 1 and 3: one of them low, one high, so 1 of 2 in both rows."""
    events = pd.DataFrame({"id": [1, 3], "term": "Itch", "grade": ["low", "high"]})
    page = cells(events, "term", "grade", at_risk={"Itch": MEN})
    assert row(page, "Itch")[0] == "2/2"
    assert [row(page, grade)[0] for grade in ("low", "high")] == ["1/2", "1/2"]


def test_a_term_never_has_more_subjects_than_its_class() -> None:
    """Subject 2 is a woman: not at risk in the class, so not in its terms either."""
    events = pd.DataFrame({"id": [1, 2], "body": "Skin", "term": "Itch"})
    page = cells(events, "body", "term", at_risk={"Skin": MEN})
    assert row(page, "Skin")[0] == "1/2"
    assert row(page, "Itch")[0] == "1/2"


def test_a_column_of_the_events_cannot_say_who_is_at_risk() -> None:
    """Nobody knows the week of a subject without an event."""
    events = pd.DataFrame({"id": [1], "body": "Skin", "term": "Itch", "week": 1})
    with pytest.raises(ts.InputError, match="week is no variable of the subject data"):
        cells(events, "body", "term", at_risk={"Itch": {"week": 1}})
