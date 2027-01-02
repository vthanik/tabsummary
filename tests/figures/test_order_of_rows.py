"""``sort=``, ``ascending=`` and ``levels=``: the order of the rows of a figure.

Every expected order is written by hand or sorted by pandas, not by the package. What no
test here sees: that the figure reads well.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError

SUBJECTS = pd.DataFrame(
    {
        "id": ["1015", "1022", "1033", "1041", "1058", "1060"],
        "months": [3.0, 9.0, 5.0, 9.0, 1.0, 7.0],
        "change": [-10.0, 40.0, -60.0, 40.0, 5.0, -30.0],
        "best": ["SD", "PD", "PR", "SD", None, "CR"],
        "arm": ["Drug", "Placebo", "Drug", "Placebo", "Drug", "Drug"],
        "grade": ["Mild", "Severe", "Moderate", "Mild", "Severe", None],
        "seen": pd.to_datetime(
            ["2024-05-01", "2024-01-01", None, "2024-03-01", "2024-02-01", "2024-04-01"]
        ),
    }
)  # fmt: skip


def lanes(data: Any = SUBJECTS, **words: Any) -> Any:
    return ts.plot.swimmer(data, "months", **{"id": "id", **words})


def falls(data: Any = SUBJECTS, **words: Any) -> Any:
    return ts.plot.waterfall(data, "change", **{"id": "id", **words})


def order(plot: Any, panel: str = "") -> list[str]:
    """The subjects as they stand in the figure."""
    rows = plot.numbers
    rows = rows[rows["panel"] == panel]
    return [*dict.fromkeys(rows["subject"])]


BOTH = pytest.mark.parametrize("draw", [lanes, falls])


# ---- one row for each subject


def test_nothing_said_is_the_largest_first() -> None:
    assert order(lanes()) == ["1022", "1041", "1060", "1033", "1015", "1058"]
    assert order(falls()) == ["1022", "1041", "1058", "1015", "1060", "1033"]


def test_ascending_alone_turns_the_usual_order() -> None:
    assert order(lanes(ascending=True)) == [
        "1058", "1015", "1033", "1060", "1022", "1041",
    ]  # fmt: skip
    assert order(falls(ascending=True)) == [
        "1033", "1060", "1015", "1058", "1022", "1041",
    ]  # fmt: skip
    assert order(falls(ascending=False)) == order(falls())


def test_responses_have_their_own_order_and_ties_the_usual_one() -> None:
    assert order(lanes(sort_by="best")) == [
        "1060", "1033", "1041", "1015", "1022", "1058",
    ]  # fmt: skip
    # The two with SD: the highest bar first.
    assert order(falls(sort_by="best")) == [
        "1060", "1033", "1041", "1015", "1022", "1058",
    ]  # fmt: skip


@BOTH
def test_a_subject_without_a_value_stands_last_in_both_directions(draw: Any) -> None:
    down = draw(sort_by="best", ascending=False)
    assert order(draw(sort_by="best"))[-1] == order(down)[-1] == "1058"
    assert order(down)[0] == "1022"
    assert "1 subject with missing best stands last." in down.notes


@BOTH
def test_two_columns_each_with_a_direction(draw: Any) -> None:
    plot = draw(sort_by=["arm", "months"], ascending=[False, True])
    table = SUBJECTS.sort_values(
        ["arm", "months", "change"], ascending=[False, True, False]
    )
    assert order(plot) == [*table["id"]]


def test_levels_decide_the_order_of_a_column() -> None:
    plot = lanes(sort_by="best", levels={"best": ["PD", "SD", "PR", "CR"]})
    assert order(plot) == ["1022", "1041", "1015", "1033", "1060", "1058"]
    joined = {"best": {"Response": ["CR", "PR"], "None": ["SD", "PD"]}}
    assert order(lanes(sort_by="best", levels=joined)) == [
        "1060", "1033", "1022", "1041", "1015", "1058",
    ]  # fmt: skip
    plot = lanes(sort_by="best", levels={"best": ["PD", "CR"]})
    assert order(plot)[:2] == ["1022", "1060"]
    assert "4 subjects with missing or other values of best stand last." in plot.notes
    numbers = SUBJECTS.assign(stage=[1, 2, 3, 1, 2, 3])
    plot = lanes(numbers, sort_by="stage", levels={"stage": [3, 1, 2]})
    assert order(plot) == ["1060", "1033", "1041", "1015", "1022", "1058"]


def test_severity_dates_and_categories_in_their_order() -> None:
    assert order(lanes(sort_by="grade")) == [
        "1041", "1015", "1033", "1022", "1058", "1060",
    ]  # fmt: skip
    assert order(lanes(sort_by="seen")) == [
        "1022", "1058", "1041", "1060", "1015", "1033",
    ]  # fmt: skip
    kind = pd.CategoricalDtype(["Placebo", "Drug"], ordered=True)
    first = order(
        lanes(SUBJECTS.assign(arm=SUBJECTS["arm"].astype(kind)), sort_by="arm")
    )
    assert first[:2] == ["1022", "1041"]


@BOTH
def test_the_ids_from_a_to_z(draw: Any) -> None:
    up = order(draw(sort="alphabetical"))
    assert up == [*SUBJECTS["id"]]
    assert order(draw(sort="alphabetical", ascending=False)) == up[::-1]
    assert order(draw(sort_by="id")) == up


@BOTH
def test_the_order_in_each_panel_and_with_polars(draw: Any) -> None:
    plot = draw(pl.from_pandas(SUBJECTS), sort_by="months", panels="arm")
    rows = plot.numbers.to_pandas()
    drug = rows[rows["panel"] == "Drug"]["subject"]
    assert [*dict.fromkeys(drug)] == ["1058", "1015", "1033", "1060"]


def test_the_column_can_be_in_the_data_or_with_the_subjects() -> None:
    people = SUBJECTS[["id", "arm", "best"]]
    patients = ts.subject_data(people, id="id")
    long = SUBJECTS[["id", "change", "months"]]
    plot = patients.plot.waterfall(long, "change", sort_by=["best", "months"])
    assert order(plot) == ["1060", "1033", "1015", "1041", "1022", "1058"]


def test_an_order_over_several_pictures() -> None:
    plot = lanes(sort="alphabetical", per_page=2)
    first = plot._pages()[0]._spec.numbers
    assert [r["subject"] for r in first] == ["1015", "1022"]


def test_the_figure_shows_what_the_numbers_say() -> None:
    page = lanes(sort="alphabetical")._layout_of()
    names = [t for t in texts(page, "text_columns") if t.startswith("10")]
    assert names == [*SUBJECTS["id"]]
    assert not faults(page)


# ---- the subjects themselves in an order


@BOTH
def test_levels_with_the_ids_choose_the_subjects_and_their_order(draw: Any) -> None:
    plot = draw(levels={"id": ["1033", "1015", "1041"]})
    assert order(plot) == ["1033", "1015", "1041"]
    assert "3 subjects are not shown: not among those chosen." in plot.notes
    assert "3 subjects" in plot.alt
    every = draw(levels={"id": [*SUBJECTS["id"]][::-1]})
    assert order(every) == [*SUBJECTS["id"]][::-1]
    assert not any("chosen" in n for n in every.notes)


@BOTH
def test_a_dictionary_gives_the_subjects_other_names(draw: Any) -> None:
    plot = draw(levels={"id": {"Case 1": "1041", "Case 2": "1060"}})
    assert order(plot) == ["Case 1", "Case 2"]


def test_numbers_as_ids() -> None:
    data = SUBJECTS.assign(id=[int(v) for v in SUBJECTS["id"]])
    assert order(lanes(data, levels={"id": [1022, 1015]})) == ["1022", "1015"]
    # One that where= leaves out is no error: the same list serves both arms.
    plot = lanes(data, levels={"id": [1022, 1015]}, where={"arm": "Drug"})
    assert order(plot) == ["1015"]


def test_the_axis_fits_the_bars_that_are_shown() -> None:
    low = falls(levels={"id": ["1015", "1058"]})._layout_of().plots[0].y.scale.low
    assert -20 < low <= -10


@BOTH
@pytest.mark.parametrize(
    ("words", "says"),
    [
        (
            {"sort_by": "bset"},
            "sort_by=: there is no variable 'bset'. Did you mean 'best'",
        ),
        ({"sort": "descending"}, "ascending=False"),
        ({"sort_by": 5}, "sort_by=: write a variable"),
        ({"sort_by": []}, "sort_by=: write a variable"),
        ({"sort_by": {"best": "arm"}}, "sort_by=: write a variable"),
        ({"ascending": "yes"}, "ascending=: write True or False"),
        ({"ascending": [True, False]}, "one value for each"),
        ({"sort_by": ["best", "arm"], "ascending": True}, "one value for each"),
        ({"sort_by": "best", "levels": {"id": ["1015"]}}, "sort_by=: levels= says"),
        ({"ascending": True, "levels": {"id": ["1015"]}}, "ascending=: levels= says"),
        ({"levels": {"id": ["1015", "9999"]}}, "there is no id '9999'"),
        ({"levels": {"id": []}}, "list of subjects"),
        ({"levels": {"id": {"Both": ["1015", "1022"]}}}, "several subjects"),
        ({"order": "best"}, "Write sort="),
        ({"descending": True}, "Write ascending=False"),
    ],
)
def test_a_wrong_word_says_what_to_write(draw: Any, words: Any, says: str) -> None:
    with pytest.raises(InputError, match=says):
        draw(**words)


def test_two_values_of_a_subject_are_an_error() -> None:
    long = pd.concat([SUBJECTS, SUBJECTS.assign(best="CR")])
    patients = ts.subject_data(SUBJECTS[["id", "months"]], id="id")
    with pytest.raises(InputError, match="subject 1015 has two values of best, 'SD'"):
        patients.plot.swimmer(long, "months", sort_by="best")


# ---- combinations of sets

SETS = pd.DataFrame(
    [
        (i, s)
        for i, sets in enumerate(
            ["AB"] * 5 + ["A"] * 4 + ["ABC"] * 3 + ["C"] * 2 + ["B"] * 2 + ["BC"]
        )
        for s in sets
    ],
    columns=["id", "what"],
)


def kinds(**words: Any) -> list[tuple[str, int]]:
    rows = ts.plot.upset(SETS, "what", id="id", **words).numbers
    rows = rows[rows["part"] == "combination"]
    return [*zip(rows["sets"], rows["subjects"], strict=True)]


def test_combinations_by_their_size_or_the_number_of_sets() -> None:
    usual = [("Only A and B", 5), ("Only A", 4), ("A, B and C", 3), ("Only B", 2),
             ("Only C", 2), ("Only B and C", 1)]  # fmt: skip
    assert kinds() == kinds(sort="frequency") == kinds(ascending=False) == usual
    assert [n for _, n in kinds(ascending=True)] == [1, 2, 2, 3, 4, 5]
    one, two, three = [usual[i] for i in (1, 3, 4)], [usual[0], usual[5]], [usual[2]]
    assert kinds(sort="sets") == one + two + three
    assert kinds(sort="sets", ascending=False) == three + two + one
    both = kinds(sort=["sets", "frequency"], ascending=[True, True])
    assert both == [usual[3], usual[4], usual[1], usual[5], usual[0], usual[2]]


def test_most_chooses_the_largest_whatever_the_order() -> None:
    assert {n for _, n in kinds(top=2, ascending=True)} == {4, 5}
    assert [n for _, n in kinds(top=3, sort="sets")] == [4, 5, 3]
    with pytest.raises(InputError, match=r"sort=: 'degree' is not known. .*'sets'"):
        kinds(sort="degree")
    with pytest.raises(InputError, match="sort=: write 'frequency' or 'sets'"):
        kinds(sort=3)


def test_the_words_for_a_reader_who_cannot_see_the_combinations() -> None:
    assert "the largest first" in ts.plot.upset(SETS, "what", id="id").alt
    plot = ts.plot.upset(SETS, "what", id="id", sort="sets")
    assert "the largest first" not in plot.alt
    assert not faults(plot._layout_of())


# ---- patterns of missing values


def gaps(**words: Any) -> list[tuple[str, int]]:
    # 4 without a gap, 5 without b, 2 without a and b, 1 without a
    a = [1.0] * 9 + [np.nan] * 3
    b = [1.0] * 4 + [np.nan] * 7 + [1.0]
    data = pd.DataFrame({"id": range(12), "a": a, "b": b})
    rows = ts.plot.missing(data, ["a", "b"], id="id", **words).numbers
    rows = rows[rows["kind"] == "pattern"]
    return [*zip(rows["missing"], rows["n"], strict=True)]


def test_patterns_by_subjects_or_by_missing_values() -> None:
    usual = [("b", 5), ("none", 4), ("a, b", 2), ("a", 1)]
    assert gaps() == gaps(sort="frequency") == usual
    assert gaps(ascending=True) == usual[::-1]
    assert gaps(sort="missing") == [usual[1], usual[0], usual[3], usual[2]]
    assert gaps(sort="missing", ascending=False) == [
        usual[2], usual[0], usual[3], usual[1],
    ]  # fmt: skip
    # The row of the rare ones stays the last.
    assert gaps(top=2, ascending=True) == [
        ("none", 4), ("b", 5), ("other patterns", 3),
    ]  # fmt: skip
    with pytest.raises(InputError, match=r"sort=: 'n' is not known. .*'missing'"):
        gaps(sort="n")


# ---- the rows of one subject

EFFECTS = pd.DataFrame(
    {
        "id": 7,
        "term": ["Rash", "Cough", "Pain", "Rash", "Ache"],
        "first": [3, 9, 5, 20, 5],
        "last": [5, 12, 8, 25, 6],
        "bad": ["Mild", "Severe", "Moderate", "Severe", None],
    }
)
DRUGS = pd.DataFrame(
    {"id": 7, "term": ["Zinc", "Iron"], "first": [1, 4], "last": [9, 9]}
)
BARS = {"start": "first", "end": "last", "text": "term"}
TWO = {"Effects": {"data": EFFECTS, **BARS}, "Drugs": {"data": DRUGS, **BARS}}


def rows_of(bars: Any = BARS, **words: Any) -> list[str]:
    plot = ts.plot.timeline(EFFECTS, 7, id="id", bars=bars, **words)
    return [t for t in plot._spec.panels[0].columns[0].texts if t not in TWO]


def test_rows_of_a_subject_by_start_name_or_column() -> None:
    usual = ["Rash", "Pain", "Ache", "Cough"]
    assert rows_of() == rows_of(sort="start") == rows_of(ascending=True) == usual
    assert rows_of(ascending=False) == ["Cough", "Pain", "Ache", "Rash"]
    assert rows_of(sort="alphabetical") == ["Ache", "Cough", "Pain", "Rash"]
    assert rows_of(sort="alphabetical", ascending=False)[0] == "Rash"
    # Rash has a mild and a severe bar. The one that comes first decides.
    assert rows_of(sort_by="bad") == ["Rash", "Pain", "Cough", "Ache"]
    assert rows_of(sort_by="bad", ascending=False) == ["Rash", "Cough", "Pain", "Ache"]
    assert rows_of(sort_by=["bad", "term"], ascending=[False, True]) == [
        "Cough", "Rash", "Pain", "Ache",
    ]  # fmt: skip
    plot = ts.plot.timeline(EFFECTS, 7, id="id", bars=BARS, sort_by="bad")
    assert "1 row with missing bad stands last." in plot.notes


def test_a_rule_for_each_heading() -> None:
    assert rows_of(TWO, sort="alphabetical")[-2:] == ["Iron", "Zinc"]
    found = rows_of(TWO, sort_by={"Effects": "bad"}, ascending={"Effects": False})
    assert found == ["Rash", "Cough", "Pain", "Ache", "Zinc", "Iron"]
    with pytest.raises(
        InputError, match=r"'Drugs' have no .*sort_by=\{'Effects': 'bad'"
    ):
        rows_of(TWO, sort_by="bad")
    with pytest.raises(InputError, match="'Efects' is not one of the labels"):
        rows_of(TWO, sort_by={"Efects": "bad"})
    with pytest.raises(InputError, match="write the label here too"):
        rows_of(TWO, sort_by={"Effects": "bad"}, ascending=False)
    with pytest.raises(InputError, match="without a dictionary"):
        rows_of(sort_by={"Effects": "bad"})
    with pytest.raises(InputError, match=r"no variable 'bda'. Did you mean 'bad'"):
        rows_of(sort_by="bda")
