"""Faults that the review of stages 2 to 4 found, each red before its repair."""

from __future__ import annotations

import time
from typing import Any

import numpy as np
import pandas as pd
from table_data import only_page, stops

import tabsummary as ts

PEOPLE = pd.DataFrame({
    "id": range(1, 41), "arm": ["A", "B"] * 20, "sex": ["F"] * 12 + ["M"] * 28,
    "age": [None, 50.0, 60.0, 70.0] * 10,
})  # fmt: skip
EVENTS = pd.DataFrame({
    "id": [1, 1, 1, 2, 3, 3, 4], "seq": [1, 2, 3, 1, 1, 2, 1],
    "term": ["Rash", "Rash", "Rash", "Ache", "Ache", "Rash", "Ache"],
})  # fmt: skip


def rows(table: Any) -> dict[str, list[str]]:
    return {
        name.strip(): [x.replace("\u2007", " ").strip() for x in cells]
        for name, cells in only_page(table).rows
    }


def study(data: pd.DataFrame = PEOPLE) -> Any:
    return ts.subject_data(data, id="id", by="arm")


def test_the_number_of_an_event_can_start_again_for_each_subject() -> None:
    table = study().table(EVENTS).add_count("term", id="seq", label="Events")
    found = rows(table)
    assert found["Events"] == ["(N=5)", "(N=2)"]
    assert found["Rash"] == ["4 (80.0)", "0"]


def test_a_number_that_one_subject_has_twice_is_none() -> None:
    twice = EVENTS.assign(seq=1)
    stops(
        lambda: study().table(twice).add_count("term", id="seq", label="Events"),
        "belongs to 4 subjects",
    )


def small_counts(**words: Any) -> Any:
    """The expected counts of women are 6 and 6, and 3 of them have an answer."""
    data = PEOPLE.assign(answer=["Y", "N", "N", "N"] * 3 + ["Y", "N", "N", "Y"] * 7)
    table = study(data).table(**words).add_count("answer")
    return table.add_comparison("p-value", tests="chi-square")


def few(notes: Any) -> list[str]:
    return [str(note) for note in notes if "expected count below 5" in str(note)]


def test_a_note_about_one_page_names_the_page() -> None:
    table = small_counts(pages="sex")
    assert [len(few(page.notes)) for page in table.pages] == [1, 0]
    assert "may be more appropriate (sex: F)." in " ".join(str(table).split())


def test_a_note_about_one_section_names_the_section() -> None:
    assert few(only_page(small_counts(row_groups="sex")).notes) == [
        "answer (sex: F): more than 20% of the cells have an expected count below 5; "
        "an exact test may be more appropriate."
    ]


def test_missing_and_its_percentage() -> None:
    table = study().table().add_summary("age", stats=["missing (%)", "mean"])
    assert rows(table)["Missing, n (%)"] == ["10 (50.0)", "0"]
    stops(
        lambda: study().table().add_count("sex", stats="missing (%)"),
        'the row "Missing" comes by itself', "add_summary",
    )  # fmt: skip


def test_a_function_that_cannot_read_a_row_shows_how() -> None:
    table = study().table(EVENTS)
    stops(
        lambda: table.add_count("term", at_least=lambda row: row["A"] > 1),
        r'row\.n\["Drug"\]',
    )


def test_rows_of_events_stand_in_the_order_of_their_events() -> None:
    """Ache has more subjects, Rash more events."""
    table = study().table(EVENTS)
    by_events = table.add_count("term", stats="events", sort="frequency")
    assert [*rows(by_events)][-2:] == ["Rash", "Ache"]
    by_subjects = table.add_count("term", sort="frequency")
    assert [*rows(by_subjects)][-2:] == ["Ache", "Rash"]
    rated = study(PEOPLE.assign(days=100)).table(EVENTS).add_rate(
        "term", count="events", time="days", time_unit="days", sort="frequency"
    )  # fmt: skip
    assert [*rows(rated)][-2:] == ["Rash", "Ache"]


def test_many_events_are_fast() -> None:
    """It asked for the same 100 % in each cell: 2.7 seconds, now 0.5."""
    r = np.random.default_rng(1)
    people = pd.DataFrame({"id": range(2000), "arm": r.choice(["A", "B", "C"], 2000)})
    events = pd.DataFrame({
        "id": r.integers(0, 2000, 100_000), "term": r.integers(0, 300, 100_000),
    }).astype({"term": str})  # fmt: skip
    table = study(people).table(events)
    start = time.process_time()
    str(table.add_count("term", count_rows=True, label="Events"))
    assert time.process_time() - start < 2.0
