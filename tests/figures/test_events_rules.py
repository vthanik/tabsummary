"""Adverse events in a figure: levels below a class, who is at risk, the highest level.

All counts are from the table in `small_data.py`, counted by hand.
"""

from __future__ import annotations

import re
from typing import Any

import pandas as pd
import pytest
from small_data import EVENTS, PEOPLE, counts, event_bars

import tabsummary as ts
from tabsummary import InputError

CHANGES = EVENTS.assign(change=EVENTS["grade"] - 2, turned=3 - EVENTS["grade"])
SHORT = EVENTS["sev"].str[:3]


def dots(**words: Any) -> Any:
    words = {
        "row_groups": "class",
        "id": "id",
        "by": "arm",
        "subject_data": PEOPLE,
        **words,
    }
    return ts.plot.dots(EVENTS, "term", **words)


def test_levels_can_stand_below_their_class() -> None:
    below = {"Skin": {"Itch": "Itching"}, "Nerves": {"Headache": "Headache"}}
    plot = dots(levels={"term": below})
    table = plot.numbers
    lines = zip(table["row_group"], table["name"], table["n"], strict=True)
    assert sorted(lines) == [
        ("Nerves", "Headache", 2), ("Nerves", "Headache", 3),
        ("Skin", "Itch", 0), ("Skin", "Itch", 2),
    ]  # fmt: skip
    excluded_from_analysis = (
        "7 records of 5 subjects with another value of term (Dizziness, Rash)."
    )
    assert f"Not shown: {excluded_from_analysis}" in plot.notes


def test_a_level_that_is_named_below_another_class_is_not_shown_and_told() -> None:
    nerves = {"Headache": "Headache", "Rash": "Rash"}
    plot = dots(levels={"term": {"Skin": {"Itch": "Itching"}, "Nerves": nerves}})
    excluded_from_analysis = (
        "7 records of 5 subjects with another value of term (Dizziness, Rash)."
    )
    assert f"Not shown: {excluded_from_analysis}" in plot.notes


@pytest.mark.parametrize(
    ("levels", "said"),
    [
        (
            {"Skin": {"Rash": "Rash"}, "Headache": "Headache"},
            "some levels of term stand below a row, and others do not.",
        ),
        (
            {"Skin": {"A": "Rash"}, "Nerves": {"A": "Headache"}},
            "'A' of term means 'Rash' below one row and 'Headache' below another.",
        ),
        (
            {"Skn": {"A": "Rash"}, "Nerves": {"B": "Headache"}},
            "term has levels below 'Skn', and there is no such row or plot above it. "
            "Did you mean 'Skin'?",
        ),
        (
            {"Skin": ["Rash"], "Headache": ["Headache"]},
            "write a dictionary: {'term': {'Skin': {'Rash': 'Rash'}}}.",
        ),
    ],
)
def test_levels_below_a_class_must_be_clear(levels: Any, said: str) -> None:
    with pytest.raises(InputError, match=re.escape(said)):
        dots(levels={"term": levels})


def test_each_plot_shows_the_levels_of_its_kind() -> None:
    terms = ["Rash", "Itching", "Headache", "Cough"]
    words = {"where": {"term": terms[:3]}, "levels": {"term": terms}}
    with pytest.warns(ts.SummaryWarning, match="nobody has 'Cough', and each class"):
        plot = event_bars(panels="class", **words)
    assert counts(plot, panel="Skin")["Itching", "Placebo"] == "2/4"
    assert counts(plot, panel="Nerves")["Headache", "Drug"] == "3/5"


def test_levels_give_the_order_so_ascending_has_nothing_to_sort() -> None:
    with pytest.raises(InputError, match="ascending=: levels= gives the order of term"):
        dots(levels={"term": ["Rash", "Headache"]}, ascending={"term": False})


# ---- who is at risk


@pytest.mark.parametrize(
    ("rule", "said"),
    [
        ({"sex": "!=F"}, "sex other than F"),
        ({"sex": ["!=F", "!="]}, "sex other than F and not missing"),
        ({"sex": "!="}, "sex not missing"),
        ({"sex": ["F", None]}, "sex = F or no value"),
        ({"age": ">=65, <75"}, "age of 65 or more and less than 75"),
        ({"age": [">80", "<=55"]}, "age of more than 80 or 55 or less"),
        ({"seen": ">=2026-02-01"}, "seen of 2026-02-01 or later"),
        ({"seen": "<2026-02-01"}, "seen of before 2026-02-01"),
    ],
)
@pytest.mark.filterwarnings("ignore:at_risk")
def test_the_note_says_the_condition_in_words(rule: Any, said: str) -> None:
    people = PEOPLE.assign(seen=pd.Timestamp("2026-01-15"))
    plot = event_bars(subject_data=people, at_risk={"Rash": rule})
    note = f"Rash: percentages are based only on subjects with {said}."
    assert note in plot.notes


def test_a_condition_on_the_events_counts_the_subjects_with_such_a_row() -> None:
    """S04 has no row with teae = Y, and S09 has no row at all."""
    found = counts(event_bars(at_risk={"Rash": {"teae": "Y"}}))
    assert (found["Rash", "Placebo"], found["Rash", "Drug"]) == ("1/3", "2/4")
    assert (found["Itching", "Placebo"], found["Itching", "Drug"]) == ("2/4", "0/5")


@pytest.mark.parametrize(
    ("risk", "levels", "said"),
    [
        (["Rash"], None, 'at_risk=: write {"Pregnancy": {"sex": "female"}}.'),
        ({"Rahs": {"sex": "F"}}, None, "there is no row 'Rahs'. Did you mean 'Rash'?"),
        ({"Rash": "F"}, None, "the condition for 'Rash' is a dictionary"),
        (
            {"Rash": {"sex": "F"}}, {"Any": ["Rash", "Itching"]},
            "'Rash' is in the row 'Any' together with other values.",
        ),
        (
            {"Rash": {"sex": "F"}, "Skin rash": {"sex": "F"}}, {"Skin rash": "Rash"},
            "at_risk=: 'Rash' and 'Skin rash' are the same row.",
        ),
    ],
)  # fmt: skip
def test_at_risk_names_a_row_and_a_condition(risk: Any, levels: Any, said: str) -> None:
    words = {"levels": {"term": levels}} if levels else {}
    with pytest.raises(InputError, match=re.escape(said)):
        event_bars(at_risk=risk, **words)


def test_many_rows_with_one_condition_have_a_short_note() -> None:
    terms = [f"T{i}" for i in range(8)]
    events = pd.DataFrame(
        [(s, t) for s in ("S01", "S05") for t in terms], columns=["id", "term"]
    )
    risk = {t: {"sex": "F"} for t in terms[:6]}
    told = event_bars(events, at_risk=risk).notes
    assert any(text.startswith("T0, T1, T2, T3 and 2 more rows: ") for text in told)


def test_percent_of_must_be_known() -> None:
    with pytest.raises(
        InputError, match="denominator_by=: there is no variable 'clas'"
    ):
        event_bars(denominator_by="clas")


def test_where_that_takes_subjects_out_of_the_100_percent_is_told() -> None:
    rows = EVENTS[["id", "term"]].assign(visit=[1, 2] * 7, done=["Y"] * 5 + ["N"] * 9)
    plot = event_bars(rows, denominator_by="visit", panels="visit", where={"done": "Y"})
    note = "Percentages are based on subjects with the same visit and done = Y."
    assert note in plot.notes


# ---- the highest level of a subject


def highest(data: Any, stack: str, **words: Any) -> Any:
    return event_bars(data, "class", stack=stack, **words)


@pytest.mark.parametrize(
    ("data", "stack", "levels", "said"),
    [
        (EVENTS, "term", None, "stack=: the order of term is not known"),
        (CHANGES, "change", None, "stack=: change has values below and above 0"),
        (
            CHANGES, "change", {"High": ">0", "Low": "<=0"},
            "stack=: levels= starts with the highest values of change.",
        ),
        (
            EVENTS, "sev", ["MILD", "SEVERE"],
            "the highest value of 2 subjects is not known.",
        ),
    ],
)  # fmt: skip
def test_the_highest_level_must_be_clear(
    data: Any, stack: str, levels: Any, said: str
) -> None:
    words = {"levels": {stack: levels}} if levels else {}
    with pytest.raises(InputError, match=re.escape(said)):
        highest(data, stack, **words)


def test_limits_say_which_change_is_the_highest() -> None:
    rule = {"Low": "<=0", "High": ">0"}
    found = counts(highest(CHANGES, "change", levels={"change": rule}))
    assert found == {
        ("Nerves", "Drug", "Low"): "2/5", ("Nerves", "Drug", "High"): "1/5",
        ("Nerves", "Placebo", "Low"): "3/4", ("Nerves", "Placebo", "High"): "0/4",
        ("Skin", "Drug", "Low"): "2/5", ("Skin", "Drug", "High"): "0/5",
        ("Skin", "Placebo", "Low"): "2/4", ("Skin", "Placebo", "High"): "1/4",
    }  # fmt: skip


def test_another_column_says_which_change_is_the_highest() -> None:
    """``turned`` starts with grade 3, so the lowest grade counts."""
    found = counts(highest(CHANGES, "change", levels={"change": "turned"}))
    assert found["Skin", "Placebo", "-1"] == "3/4"  # S01 has -1 and 1 there
    assert found["Skin", "Placebo", "1"] == "0/4"


def test_a_level_that_is_not_shown_keeps_its_place() -> None:
    """S03 and S05 had a moderate event somewhere, but not in this class."""
    order = pd.Categorical(SHORT, ["MIL", "MOD", "SEV"], ordered=True)
    plot = highest(EVENTS.assign(x=order), "x", levels={"x": ["MIL", "SEV"]})
    found = counts(plot)
    assert found["Skin", "Drug", "MIL"] == "1/5"  # S08. S05 had a moderate rash
    assert found["Skin", "Placebo", "SEV"] == "1/4"
    assert any(
        "whose highest value is one of them is not shown" in t for t in plot.notes
    )


# ---- the order


def order(data: Any = EVENTS, **words: Any) -> list[str]:
    return [*dict.fromkeys(event_bars(data, **words).numbers["name"])]


def test_the_order_of_the_events() -> None:
    by_events = ["Headache", "Rash", "Dizziness", "Itching"]  # 5, 5, 2, 2 rows
    assert order(sort="events") == by_events
    by_name = ["Dizziness", "Headache", "Itching", "Rash"]
    assert (
        order(sort={"term": "alphabetical"}, ascending={"term": False}) == by_name[::-1]
    )
    # The smallest value of an event counts. Events without a value stand last.
    first = {"Headache": 3, "Itching": 2}
    some = EVENTS.assign(place=EVENTS["term"].map(first))
    want = ["Itching", "Headache", "Dizziness", "Rash"]
    assert order(some, sort_by="place") == want
    assert order(some, sort_by="place", ascending=False)[:2] == ["Headache", "Itching"]


@pytest.mark.parametrize(
    ("words", "said"),
    [
        ({"sort": {"trm": "alphabetical"}}, "sort=: 'trm' is not one of the variables"),
        (
            {"sort": {"term": "alphabetical"}, "ascending": True},
            "write the variable here too: ascending={'term': True}.",
        ),
        ({"ascending": "down"}, "ascending=: write True or False, not 'down'."),
        (
            {"ascending": [True, False]},
            "ascending=: the order has 1 rule, so write one",
        ),
        ({"sort": "descending"}, "write the direction on its own: ascending=False."),
        ({"sort": "missing"}, "sort=: 'missing' is no rule."),
    ],
)
def test_the_order_must_be_clear(words: dict[str, Any], said: str) -> None:
    with pytest.raises(InputError, match=re.escape(said)):
        event_bars(**words)
