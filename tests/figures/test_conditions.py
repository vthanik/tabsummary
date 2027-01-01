"""``where=``: a value that nobody has stops, unless ``levels=`` names it."""

import warnings

import pandas as pd
import pytest

import tabsummary as ts
from tabsummary import InputError

ARMS = ["Placebo", "Low", "High"]
PEOPLE = pd.DataFrame(
    {
        "id": range(30), "arm": [ARMS[i % 3] for i in range(30)],
        "sex": ["F" if i % 2 else "M" for i in range(30)],
        "region": ["Asia"] * 15 + ["Europe"] * 15,
        "age": [40 + 7 * i % 41 for i in range(30)],
        "days": [5 + 11 * i % 97 for i in range(30)],
        "ongoing": ["Y" if i % 5 == 0 else "N" for i in range(30)],
    }
)  # fmt: skip
EVENTS = pd.DataFrame(
    [(i, t, "Mild") for i in range(1, 30, 2) for t in ("Rash", "Cough") if i < 28],
    columns=["id", "term", "grade"],
)
"""Only F has events."""
SAID = {"id": "id", "by": "arm", "levels": {"arm": ARMS}}


def box(**more):
    return ts.plot.boxplot(PEOPLE, "age", **{**SAID, **more})


def test_a_value_that_nobody_has_stops_and_shows_the_values():
    with pytest.raises(InputError, match=r"where=: sex never holds 'Female'") as said:
        box(where={"sex": "Female"})
    assert "It holds 'F', 'M'." in str(said.value)
    assert "levels={'sex': ['F', 'M', 'Female']}" in str(said.value)


def test_one_wrong_value_in_a_list_stops_too():
    with pytest.raises(InputError, match="region never holds 'Afrika'"):
        box(where={"region": ["Asia", "Afrika"]})


def test_levels_may_name_a_value_that_nobody_has_yet():
    plot = box(
        where={"region": ["Asia", "Africa"]},
        levels={"arm": ARMS, "region": ["Asia", "Europe", "Africa"]},
    )
    assert int(plot.numbers["n"].sum()) == 15


def test_a_group_of_levels_names_its_values():
    levels = {"arm": ARMS, "region": {"South": ["Africa", "Australia"]}}
    plot = box(where={"region": ["Asia", "Africa"]}, levels=levels)
    assert int(plot.numbers["n"].sum()) == 15


def test_two_conditions_that_nobody_fulfils_together_are_no_typing_mistake():
    few = PEOPLE[~((PEOPLE.sex == "F") & (PEOPLE.region == "Asia"))]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            ts.plot.boxplot(few, "age", where={"sex": "F", "region": "Asia"}, **SAID)
        except InputError as said:
            assert "never holds" not in str(said)


def test_a_value_that_only_the_subjects_have_is_no_typing_mistake():
    study = ts.subject_data(PEOPLE, **SAID)
    events = EVENTS.merge(PEOPLE[["id", "sex"]], on="id")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            study.plot.bars(events, "term", where={"sex": "M"})
        except InputError as said:
            assert "never holds" not in str(said)
    with pytest.raises(InputError, match="sex never holds 'X'"):
        study.plot.bars(events, "term", where={"sex": "X"})


def test_the_levels_of_the_study_count_too():
    levels = {"arm": ARMS, "region": ["Asia", "Europe", "Africa"]}
    study = ts.subject_data(PEOPLE, **{**SAID, "levels": levels})
    plot = study.plot.boxplot("age", where={"region": ["Asia", "Africa"]})
    assert int(plot.numbers["n"].sum()) == 15


def test_a_condition_inside_a_part_is_read_as_strictly():
    marks = {"Ongoing": {"where": {"ongoing": "Yes"}, "day": "days"}}
    with pytest.raises(InputError, match=r"marks=: ongoing never holds 'Yes'"):
        ts.plot.swimmer(PEOPLE, "days", id="id", marks=marks)


def test_a_page_without_the_value_is_no_mistake():
    data = PEOPLE[(PEOPLE.region == "Asia") | (PEOPLE.sex == "F")]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        plot = ts.plot.boxplot(data, "age", pages="region", where={"sex": "M"}, **SAID)
    assert [p.page for p in (one._spec for one in plot._pages())] == [
        {"region": ("region", "Asia")}
    ]


def test_a_number_that_never_occurs_stops_and_a_limit_does_not():
    with pytest.raises(InputError, match="age never holds 999"):
        box(where={"age": 999})
    assert int(box(where={"age": ">=60"}).numbers["n"].sum()) == int(
        (PEOPLE.age >= 60).sum()
    )
