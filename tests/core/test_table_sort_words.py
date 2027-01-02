"""``sort="frequency"``, ``"events"`` and ``"alphabetical"`` in the rows of a table.

Made by hand, subjects and events of each row over both treatments:

    Skin   3 subjects,  8 events    Rash 3, 3    itch 1, 5
    Heart  2 subjects, 12 events    Angina 1, 9  Palpitation 2, 3
    Bone   1 subject,   1 event     Ache 1, 1
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from table_data import only_page, ordered, stops

import tabsummary as ts

PEOPLE = pd.DataFrame({"id": [1, 2, 3, 4, 5], "arm": list("AAABB"), "days": 50})
EVENTS = pd.DataFrame(
    [
        *[(one, "Skin", "Rash") for one in (1, 2, 3)],
        *[(1, "Skin", "itch")] * 5,
        *[(4, "Heart", "Angina")] * 9,
        *[(4, "Heart", "Palpitation")] * 2,
        (5, "Heart", "Palpitation"),
        (2, "Bone", "Ache"),
    ],
    columns=["id", "class", "term"],
)
CLASSES = {one: {"class": one} for one in ("Skin", "Bone", "Heart")}
DAYS = {"time": "days", "time_unit": "days"}


def table(**words: Any) -> Any:
    return ts.subject_data(PEOPLE, id="id", by="arm").table(EVENTS, **words)


def printed(made: Any) -> list[str]:
    return [label for label, _ in only_page(made).rows]


def test_events_first() -> None:
    # Equal ones, Palpitation and Rash, keep the order of the data: A to Z.
    order = ["Angina", "itch", "Palpitation", "Rash", "Ache"]
    for stats in ("n (%)", "events", "n (%) [events]"):
        made = table().add_count("term", stats=stats, sort="events")
        assert printed(made)[-5:] == order


@pytest.mark.parametrize("more", [{}, {"total": True}])
def test_within_a_class(more: Any) -> None:
    def made(sort: Any) -> list[str]:
        step = table(**more).add_count("term", inside="class", **ordered(sort))
        return printed(step)

    assert made("frequency") == [
        "Skin", "Rash", "itch", "Heart", "Palpitation", "Angina", "Bone", "Ache",
    ]  # fmt: skip
    assert made("events") == [
        "Heart", "Angina", "Palpitation", "Skin", "itch", "Rash", "Bone", "Ache",
    ]  # fmt: skip
    assert made("alphabetical") == [
        "Bone", "Ache", "Heart", "Angina", "Palpitation", "Skin", "itch", "Rash",
    ]  # fmt: skip


def test_rows_that_the_user_writes() -> None:
    def made(sort: Any) -> list[str]:
        return printed(table(total=True).add_count(rows=CLASSES, **ordered(sort)))

    assert made("frequency") == ["Skin", "Heart", "Bone"]
    assert made("events") == ["Heart", "Skin", "Bone"]
    assert made("alphabetical") == ["Bone", "Heart", "Skin"]


def test_a_wide_class_is_not_counted_twice() -> None:
    arms = {"arm": {"A": "A", "B": "B", "Any": ["A", "B"]}}
    for more in ({"total": True}, {"levels": arms}):
        made = table(**more).add_count("term", sort="events")
        assert printed(made)[-5:] == ["Angina", "itch", "Palpitation", "Rash", "Ache"]


def test_levels_and_the_alphabet() -> None:
    terms = ["Rash", "itch", "Palpitation", "Angina", "Ache"]
    given = table(levels={"term": terms, "class": ["Skin", "Heart", "Bone"]})
    a_to_z = ["Ache", "Angina", "itch", "Palpitation", "Rash"]
    assert printed(given.add_count("term"))[-5:] == terms
    assert printed(given.add_count("term", sort="alphabetical"))[-5:] == a_to_z
    # If all variables have an order, sort= is about the innermost.
    known = EVENTS.assign(termN=EVENTS.term.map(terms.index))
    safety = ts.subject_data(PEOPLE, id="id", by="arm")
    twice = safety.table(known, levels={"class": ["Skin", "Heart", "Bone"]})
    for word in ("alphabetical", "events"):
        both = printed(twice.add_count("term", inside="class", **ordered(word)))
        assert both == [
            "Skin", "itch", "Rash", "Heart", "Angina", "Palpitation", "Bone", "Ache",
        ]  # fmt: skip


SEVERITY = pd.DataFrame(
    [
        *[(one, "Rash", "MODERATE", 2) for one in (1, 2, 4)],
        (3, "Rash", "MILD", 1),
        *[(5, "Ache", "SEVERE", 3)] * 5,
        *[(2, "Ache", "MILD", 1)] * 2,
    ],
    columns=["id", "term", "sev", "grade"],
)
"""Rash: 4 subjects, 4 events, 3 moderate and 1 mild. Ache: 2 subjects, 7 events, 1
severe with 5 events and 1 mild with 2."""
GIVEN = ["MILD", "MODERATE", "SEVERE"]
BY_SIZE = ["Rash", "MODERATE", "MILD", "Ache", "MILD", "SEVERE"]
KEPT = ["Rash", "MILD", "MODERATE", "Ache", "MILD", "SEVERE"]


def severities(data: Any = SEVERITY, **words: Any) -> Any:
    return ts.subject_data(PEOPLE, id="id", by="arm").table(data, **words)


def both_steps(made: Any, name: str, **words: Any) -> list[list[str]]:
    return [
        [x for x in printed(step) if x != "SEVERE" or "Ache" in printed(step)]
        for step in (
            made.add_count(name, inside="term", **words),
            made.add_rate(
                name, inside="term", count="subjects", stats="rate", **DAYS, **words
            ),
        )
    ]


def test_grades_below_a_term_keep_their_order() -> None:
    in_order = SEVERITY.assign(sev=pd.Categorical(SEVERITY.sev, GIVEN, ordered=True))
    with_numbers = SEVERITY.rename(columns={"grade": "sevn"}).rename(
        columns={"sev": "SEV", "sevn": "SEVN"}
    )
    ways: list[tuple[Any, str]] = [
        (severities(per_subject={"sev": GIVEN}), "sev"),
        (severities(in_order), "sev"),
        (severities(with_numbers), "SEV"),
    ]
    for made, name in ways:
        for words in ("frequency", "A"):
            for found in both_steps(made, name, **ordered(words)):
                assert found == KEPT
    worst = severities(per_subject={"grade": "highest"})
    for found in both_steps(worst, "grade", sort="frequency"):
        assert found == ["Rash", "1", "2", "Ache", "1", "3"]


def test_the_number_of_a_site_is_a_name() -> None:
    sites = pd.DataFrame({"land": ["X"] * 4, "site": [701, 702, 702, 703]})
    made = ts.table(sites, one_row_per_subject=True).add_count(
        "site", inside="land", sort="frequency"
    )
    assert printed(made) == ["X", "702", "701", "703"]


def test_levels_of_the_inner_variable_keep_their_order() -> None:
    made = severities(levels={"sev": GIVEN})
    for found in both_steps(made, "sev", sort="frequency"):
        assert found[:3] == ["Rash", "MILD", "MODERATE"]
        assert found[-3:] == ["MILD", "MODERATE", "SEVERE"]
    by_events = printed(made.add_count("sev", inside="term", sort="events"))
    assert by_events == ["Ache", *GIVEN, "Rash", *GIVEN]
    a_to_z = severities(levels={"sev": GIVEN[::-1]}).add_count(
        "sev", inside="term", sort="alphabetical"
    )
    assert printed(a_to_z) == ["Ache", *GIVEN[::-1], "Rash", *GIVEN[::-1]]


def test_texts_without_an_order_are_sorted() -> None:
    for found in both_steps(severities(), "sev", sort="frequency"):
        assert found == BY_SIZE


def test_one_variable_is_sorted_as_the_user_asks() -> None:
    made = severities(levels={"sev": GIVEN}, labels={"sev": "S"})
    for word, order in (
        ("frequency", ["MODERATE", "MILD", "SEVERE"]),  # 3, 2 and 1 subjects
        ("events", ["SEVERE", "MILD", "MODERATE"]),  # 5, 3 and 3 events
        ("alphabetical", GIVEN),
        ("B", ["MODERATE", "SEVERE", "MILD"]),
    ):  # fmt: skip
        assert printed(made.add_count("sev", **ordered(word)))[-3:] == order
        rate = made.add_rate(
            "sev", count="subjects", stats="rate", **ordered(word), **DAYS
        )
        assert printed(rate)[-3:] == order


def test_numbers_stand_by_size_and_missing_last() -> None:
    weeks = ["Week 10", "Week 2", None, "week 1"]
    data = pd.DataFrame({"week": weeks})
    made = ts.table(
        data, one_row_per_subject=True, levels={"week": [*weeks[:2], "week 1"]}
    )
    assert printed(made.add_count("week", sort="alphabetical"))[-4:] == [
        "week 1", "Week 2", "Week 10", "Missing",
    ]  # fmt: skip


def test_frequency_counts_what_the_cells_show() -> None:
    by_events = ["Angina", "itch", "Palpitation", "Rash", "Ache"]
    by_subjects = ["Rash", "Palpitation", "Ache", "Angina", "itch"]
    for stats, order in (
        ("events", by_events), ("n (%) [events]", by_subjects), ("n", by_subjects),
    ):  # fmt: skip
        made = table().add_count("term", stats=stats, sort="frequency")
        assert printed(made)[-5:] == order


def test_rates() -> None:
    def made(count: str, sort: Any) -> list[str]:
        step = table().add_rate(
            "term", count=count, **ordered(sort), stats="rate", **DAYS
        )
        return printed(step)[-5:]

    by_events = ["Angina", "itch", "Palpitation", "Rash", "Ache"]
    assert made("subjects", "events") == by_events
    assert made("events", "events") == made("events", "frequency") == by_events
    assert made("subjects", "alphabetical") == [
        "Ache", "Angina", "itch", "Palpitation", "Rash",
    ]  # fmt: skip


def test_top_still_counts_subjects() -> None:
    made = table().add_count("term", top=2, sort="events")
    assert printed(made)[-2:] == ["Palpitation", "Rash"]


def test_one_value_for_each_subject_has_no_events() -> None:
    order = ["Ache", "itch", "Angina", "Palpitation", "Rash"]
    worst = table(per_subject={"term": order})
    stops(lambda: worst.add_count("term", sort="events"), "sort=", "per_subject=")
    assert printed(worst.add_count("term", sort="alphabetical"))


def test_the_old_texts_and_other_words_stop() -> None:
    for said, rule in (("events", "events"), ("alphabet", "alphabetical"),
                       ("subjects", "frequency")):  # fmt: skip
        stops(lambda s=said: table().add_count("term", sort_by=s), f'sort="{rule}"')
    stops(
        lambda: table().add_count("term", sort="start"),
        "sort='start' has no meaning here", '"events"', '"alphabetical"',
    )  # fmt: skip
    arms = {"arm": {"events": "A", "alphabet": "B"}}
    own = table(levels=arms).add_count("term", sort_by="alphabet")
    assert printed(own)[-5:][:2] == ["Palpitation", "Angina"]  # 2 and 1 in B
