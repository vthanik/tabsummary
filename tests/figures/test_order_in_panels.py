"""The order of bars, spokes and rows: one for the whole figure, and ``sort=`` wins.

Counted by hand. 12 subjects, 5 in A and 7 in B. Subjects with the term: Cough 4, Itch
4, Rash 4, Fever 2. No woman has a fever, and of the women 2 have a cough, 4 an itch and
3 a rash.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

import tabsummary as ts
from tabsummary import InputError

PEOPLE = pd.DataFrame({
    "id": range(1, 13), "arm": [*"AAAAABBBBBBB"], "sex": [*"FFMMMFFFMMMF"],
})  # fmt: skip
TERMS = {"Rash": [1, 2, 4, 8], "Itch": [1, 2, 6, 7], "Cough": [3, 6, 8, 9],
         "Fever": [10, 11]}  # fmt: skip
EVENTS = pd.DataFrame(
    [(one, term) for term, ids in TERMS.items() for one in ids], columns=["id", "term"]
).sort_values("id")
LEVELS = {"term": ["Rash", "Fever", "Itch", "Cough"]}
A_TO_Z = ["Cough", "Fever", "Itch", "Rash"]


def draw(name: str, **more: Any) -> Any:
    words = {"id": "id", "by": "arm", "subject_data": PEOPLE, **more}
    return getattr(ts.plot, name)(EVENTS, "term", **words)


def orders(plot: Any) -> list[list[str]]:
    """The names of each panel, each once."""
    table = plot.numbers
    name = "name" if "name" in table else "term"
    panels = table["panel"] if "panel" in table else pd.Series("", table.index)
    return [[*dict.fromkeys(part[name])] for _, part in table.groupby(panels)]


@pytest.mark.parametrize("name", ["bars", "radar"])
@pytest.mark.parametrize(
    ("words", "want"),
    [
        ({"sort": "alphabetical"}, A_TO_Z),
        ({"sort": "frequency"}, ["Cough", "Itch", "Rash", "Fever"]),
        ({}, ["Cough", "Itch", "Rash", "Fever"]),
        ({"ascending": True}, ["Fever", "Cough", "Itch", "Rash"]),
        ({"sort_by": "A"}, ["Rash", "Itch", "Cough", "Fever"]),
        ({"levels": LEVELS}, LEVELS["term"]),
        ({"sort": "alphabetical", "at_least": 1}, A_TO_Z),
    ],
)
def test_all_panels_have_the_order_of_the_figure(
    name: str, words: dict[str, Any], want: list[str]
) -> None:
    assert orders(draw(name, panels="sex", **words)) == [want, want]


def test_a_bar_that_is_frequent_in_one_panel_is_in_all_of_them() -> None:
    """Two in a treatment: a cough, an itch, a rash of women, and a fever of men."""
    plot = draw("bars", panels="sex", sort="alphabetical", at_least=2)
    assert orders(plot) == [A_TO_Z, A_TO_Z]
    data = pd.concat([EVENTS, EVENTS.assign(term="Ache").iloc[:1]])
    rare = ts.plot.bars(data, "term", id="id", by="arm", subject_data=PEOPLE,
                        panels="sex", sort="alphabetical", at_least=2)  # fmt: skip
    assert orders(rare) == [A_TO_Z, A_TO_Z]


@pytest.mark.parametrize("name", ["bars", "radar", "dots", "butterfly"])
def test_sort_wins_over_the_order_of_the_levels(name: str) -> None:
    """As in a table."""
    assert orders(draw(name, levels=LEVELS)) == [LEVELS["term"]]
    assert orders(draw(name, levels=LEVELS, sort="alphabetical")) == [A_TO_Z]
    assert orders(draw(name, levels=LEVELS, sort_by="A")) == [
        ["Rash", "Itch", "Cough", "Fever"]
    ]
    table = ts.subject_data(PEOPLE, id="id", by="arm").table(EVENTS, levels=LEVELS)
    rows = table.add_count("term", sort="alphabetical").numbers["row"]
    assert [*dict.fromkeys(rows)] == A_TO_Z


def test_a_class_keeps_the_order_of_its_levels() -> None:
    """``sort=`` is for the terms, as in a table."""
    groups = {"Rash": "Skin", "Itch": "Skin", "Cough": "Lung", "Fever": "Body"}
    data = EVENTS.assign(body=EVENTS["term"].map(groups))
    words = {"id": "id", "by": "arm", "subject_data": PEOPLE}
    levels = {"body": ["Skin", "Lung", "Body"]}
    plot = ts.plot.dots(data, "term", row_groups="body", levels=levels,
                        sort="alphabetical", **words)  # fmt: skip
    found = plot.numbers
    assert [*dict.fromkeys(found["row_group"])] == levels["body"]
    terms = [n for n in dict.fromkeys(found["name"]) if n in A_TO_Z]
    assert terms == ["Itch", "Rash", "Cough", "Fever"]


@pytest.mark.parametrize("name", ["bars", "radar", "dots", "butterfly"])
def test_a_direction_without_a_rule_stops(name: str) -> None:
    """``levels=`` gives the order, so there is nothing to turn round."""
    with pytest.raises(InputError, match="ascending=: levels= gives the order of term"):
        draw(name, levels=LEVELS, ascending=False)


def test_the_alphabet_after_a_treatment_is_the_variable_itself() -> None:
    """The message shows a call, and the call runs."""
    with pytest.raises(InputError) as found:
        draw("bars", sort_by=["A", "alphabetical"])
    assert str(found.value).endswith("sort_by=['A', 'term'].")
    want = ["Rash", "Itch", "Cough", "Fever"]
    assert orders(draw("bars", sort_by=["A", "term"])) == [want]


def test_a_known_order_has_no_direction() -> None:
    best = pd.DataFrame({"id": [1, 2, 3], "best": ["PR", "CR", "PR"]})

    def names(**more: Any) -> list[str]:
        return [*ts.plot.bars(best, "best", id="id", **more).numbers["name"]]

    assert names() == ["CR", "PR"]
    assert names(sort="frequency") == ["PR", "CR"]
    assert names(sort="frequency", ascending=True) == ["CR", "PR"]
    with pytest.raises(InputError, match="best has a known order, CR to"):
        names(ascending=False)
