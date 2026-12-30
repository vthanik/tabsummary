"""``sort=`` in both directions, with ``ascending=`` as in pandas."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

import tabsummary as ts

PEOPLE = pd.DataFrame({"id": range(10), "arm": ["A"] * 5 + ["B"] * 5})
HAVE = {
    ("Head", "Ache"): [0, 5, 6, 7],
    ("Head", "Dizzy"): [0, 1, 5],
    ("Skin", "Rash"): [0, 1, 2, 5],
    ("Skin", "Itch"): [3, 4, 8, 9, 5],
    ("Skin", "Spot"): [0],
}
PLACE = {"Ache": 3, "Dizzy": 1, "Rash": 2, "Itch": 5, "Spot": None}
EVENTS = pd.DataFrame(
    [
        {"id": i, "body": body, "term": term, "place": PLACE[term]}
        for (body, term), who in HAVE.items()
        for i in who
    ]
)
STUDY = ts.subject_data(PEOPLE, id="id", by="arm")


def terms(columns: Any = "term", data: pd.DataFrame = EVENTS, **said: Any) -> list[str]:
    table = STUDY.counts(data, columns, **said)
    return [r.label for r in table._board.rows if r.kind != "any"]


@pytest.mark.parametrize(
    ("sort", "up", "down"),
    [
        # one has 1, Dizzy 3, Ache and Rash 4, Itch 5 subjects
        ("subjects", "Spot Dizzy Ache Rash Itch", "Itch Ache Rash Dizzy Spot"),
        ("alphabet", "Ache Dizzy Itch Rash Spot", "Spot Rash Itch Dizzy Ache"),
        # group B: Spot 0, Dizzy and Rash 1, Itch and Ache 3
        ("B", "Spot Dizzy Rash Ache Itch", "Ache Itch Dizzy Rash Spot"),
        # no number stands last in both directions
        ("place", "Dizzy Rash Ache Itch Spot", "Itch Ache Rash Dizzy Spot"),
    ],
)
def test_both_directions(sort: str, up: str, down: str) -> None:
    assert terms(sort=sort, ascending=True) == up.split()
    assert terms(sort=sort, ascending=False) == down.split()
    usual = up if sort in ("alphabet", "place") else down
    assert terms(sort=sort) == usual.split()


def test_without_sort_it_turns_the_usual_order() -> None:
    assert terms(ascending=True) == terms(sort="subjects", ascending=True)


def test_events_count_every_row() -> None:
    more = pd.concat([EVENTS, EVENTS[EVENTS["term"] == "Spot"].iloc[[0] * 9]])
    assert terms(data=more, sort="events")[0] == "Spot"
    assert terms(data=more, sort="events", ascending=True)[-1] == "Spot"


def test_ties_have_a_direction_of_their_own() -> None:
    # group B: Ache 3, Itch 3, Dizzy 1, Rash 1, Spot 0. Group A: 1, 2, 2, 3, 1
    assert terms(sort=["B", "A"]) == ["Itch", "Ache", "Rash", "Dizzy", "Spot"]
    assert terms(sort=["B", "A"], ascending=[False, True]) == [
        "Ache", "Itch", "Dizzy", "Rash", "Spot",
    ]  # fmt: skip
    assert terms(sort=["B", "A"], ascending=[True, False]) == [
        "Spot", "Rash", "Dizzy", "Itch", "Ache",
    ]  # fmt: skip


def test_each_column_has_its_own_direction() -> None:
    both = ["body", "term"]
    assert terms(both, sort="alphabet", ascending=False) == [
        "Skin", "Spot", "Rash", "Itch", "Head", "Dizzy", "Ache",
    ]  # fmt: skip
    found = terms(
        both,
        sort={"body": "alphabet", "term": "B"},
        ascending={"body": False, "term": True},
    )
    assert found == ["Skin", "Spot", "Rash", "Itch", "Head", "Dizzy", "Ache"]
    found = terms(both, sort={"term": ["B", "A"]}, ascending={"term": [False, True]})
    assert found == ["Skin", "Itch", "Rash", "Spot", "Head", "Ache", "Dizzy"]


def test_blocks() -> None:
    def blocks(**said: Any) -> list[str]:
        table = STUDY.counts(EVENTS, "term", within="body", **said)
        return [r.label for r in table._board.rows if r.label in ("Head", "Skin")]

    assert blocks(sort={"body": "alphabet"}) == ["Head", "Skin"]
    assert blocks(sort={"body": "alphabet"}, ascending={"body": False}) == [
        "Skin", "Head",
    ]  # fmt: skip


def test_the_missing_row_keeps_its_place() -> None:
    data = EVENTS.assign(term=EVENTS["term"].replace("Itch", None))
    assert terms(data=data)[-1] == "Missing"
    assert terms(data=data, ascending=True)[-1] == "Missing"
    first = terms(data=data, missing_first=True)
    assert first == ["Missing", "Ache", "Rash", "Dizzy", "Spot"]
    assert terms(data=data, missing_first=True, ascending=True)[0] == "Missing"
    with pytest.raises(ts.InputError, match="missing_first=True"):
        terms(data=data, sort=["missing", "subjects"])


def test_others_stay_below() -> None:
    found = terms(at_least=3, others="Other", ascending=True)
    assert found == ["Ache", "Rash", "Itch", "Other"]


def test_the_effect() -> None:
    # B minus A: Ache +2, Itch +1, Dizzy -1, Rash -2, Spot -1 of 5
    def effect(**said: Any) -> tuple[list[str], str]:
        table = STUDY.counts(EVENTS, "term", sort="effect", **said).compare("A")
        names = [r.label for r in table._board.rows if r.kind != "any"]
        return names, " ".join(table.notes)

    names, notes = effect()
    assert names == ["Ache", "Itch", "Dizzy", "Spot", "Rash"]
    assert "ordered by the difference, largest first." in notes
    names, notes = effect(ascending=True)
    assert names == ["Rash", "Dizzy", "Spot", "Itch", "Ache"]
    assert "ordered by the difference, smallest first." in notes
    table = STUDY.counts(
        EVENTS, ["body", "term"], sort={"body": "effect", "term": "effect"},
        ascending={"term": True},
    ).compare("A")  # fmt: skip
    text = " ".join(table.notes)
    assert "largest first" in text and "smallest first" in text


def test_categories_of_a_summary() -> None:
    def names(**said: Any) -> list[str]:
        table = ts.summary(EVENTS, ["term"], **said)
        return [r.label for r in table._board.rows if r.label in PLACE]

    assert names(sort="subjects", ascending=True) == [
        "Spot", "Dizzy", "Ache", "Rash", "Itch",
    ]  # fmt: skip
    assert names(sort="alphabet", ascending=False)[0] == "Spot"
    with pytest.raises(ts.InputError, match="ascending= needs sort="):
        names(ascending=True)
    amount = {"sum_of": "id", "sort": "sum"}
    assert names(**amount, ascending=True) == names(**amount)[::-1]


def test_columns_of_describe() -> None:
    def names(**said: Any) -> list[str]:
        table = ts.describe(EVENTS, **said)
        return [r.label for r in table._board.rows if r.label in EVENTS]

    assert names(sort="missing")[0] == "place"
    assert names(sort="missing", ascending=True)[-1] == "place"
    assert names(sort="alphabet", ascending=False) == ["term", "place", "id", "body"]
    with pytest.raises(ts.InputError, match="ascending= needs sort="):
        names(ascending=True)


@pytest.mark.parametrize(
    ("said", "text"),
    [
        ({"sort": ["B", "A"], "ascending": True}, r"ascending=\[True, False\]"),
        ({"sort": ["B", "A"], "ascending": [True]}, "2 rules"),
        ({"sort": "B", "ascending": [True, False]}, "1 rule"),
        ({"sort": "B", "ascending": "yes"}, "True or False"),
        ({"sort": "B", "ascending": 1}, "True or False"),
        ({"sort": "B", "ascending": [1]}, "True or False"),
        ({"sort": {"term": "B"}, "ascending": True}, "ascending={'term': True}"),
        ({"sort": {"term": "B"}, "ascending": {"trem": True}}, "trem"),
        ({"sort": ("B", "ascending")}, "ascending=True"),
        ({"sort": ["B", "descending"]}, "ascending=False"),
        ({"levels": {"term": ["Rash"]}, "ascending": {"term": True}}, "levels="),
        ({"within": "body", "ascending": {"body": True}}, "sort="),
        ({"missing_first": "yes"}, "True or False"),
    ],
)
def test_what_does_not_work_says_what_to_write(said: Any, text: str) -> None:
    with pytest.raises(ts.InputError) as error:
        terms(**said)
    assert text.replace("\\", "") in str(error.value)


@pytest.mark.parametrize("name", ["bars", "butterfly", "dots", "radar", "heatmap"])
def test_figures(name: str) -> None:
    draw = getattr(STUDY.plot, name)

    def order(**said: Any) -> list[str]:
        found = draw(EVENTS, "term", **said).numbers
        column = next(c for c in found.columns if set(found[c]) >= {*PLACE})
        return [*dict.fromkeys(found[column])]

    assert order(sort="subjects", ascending=True) == terms(ascending=True)
    assert order(sort="alphabet", ascending=False)[0] == "Spot"
    assert order(sort=["B", "A"], ascending=[False, True])[:2] == ["Ache", "Itch"]


def test_the_effect_in_a_figure() -> None:
    def order(**said: Any) -> list[str]:
        plot = STUDY.plot.dots(EVENTS, "term", compare="A", **said)
        return [*dict.fromkeys(plot.numbers["event"])]

    assert order(sort="effect", ascending=True) == [
        "Rash", "Dizzy", "Spot", "Itch", "Ache",
    ]  # fmt: skip
    assert order(ascending=True) == order(sort="effect", ascending=True)
    assert order(sort="effect") == ["Ache", "Itch", "Dizzy", "Spot", "Rash"]
    with pytest.raises(ts.InputError, match="True or False"):
        order(ascending="up")


def test_heatmap_of_means_has_no_direction() -> None:
    with pytest.raises(ts.InputError, match="ascending="):
        ts.plot.heatmap(EVENTS, "id", rows="term", columns="body", ascending=True)
