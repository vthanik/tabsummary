"""The notes of a comparison name the rows that they are about, and all of them."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from table_data import only_page, stops

import tabsummary as ts

ARMS = ["Placebo", "Low", "High"]
DRAW = np.random.default_rng(3)
NAMES = [f"lab {i}" for i in range(7)]
PEOPLE = pd.DataFrame(
    {
        "id": range(90),
        "arm": [ARMS[i % 3] for i in range(90)],
        "sex": DRAW.choice([*"FM"], 90),
        "stage": DRAW.choice([*"abc"], 90),
        **{name: DRAW.normal(size=90) for name in NAMES},
    }
)
PEOPLE["not high"] = PEOPLE["lab 1"].where(PEOPLE["arm"] != "High")
STUDY = ts.subject_data(PEOPLE, id="id", by="arm", levels={"arm": ARMS})


def events(*everybody: str) -> pd.DataFrame:
    """A third of each treatment has t1, and everybody all other terms."""
    parts = [pd.DataFrame({"id": range(30), "term": "t1"})]
    parts += [pd.DataFrame({"id": range(90), "term": name}) for name in everybody]
    return pd.concat(parts)


def p_notes(table: Any) -> list[str]:
    return [x for x in only_page(table).notes if x.startswith("p-value")]


def means(*names: str, **words: Any) -> Any:
    return STUDY.table(**words).add_summary(*names, stats="mean (sd)")


# ---- which test belongs to which row


def test_many_rows_are_named_by_what_they_hold() -> None:
    table = means(*NAMES).add_count("sex", "stage").add_comparison("p-value")
    assert p_notes(table) == [
        "p-value: analysis of variance for all numeric variables.",
        "p-value: chi-square test for sex and stage.",
    ]


def test_all_rows_are_named_if_another_test_has_rows_of_the_same_kind() -> None:
    table = means(*NAMES).add_count("sex")
    table = table.add_comparison("p-value", tests={"lab 1": "wilcoxon"})
    assert p_notes(table) == [
        "p-value: analysis of variance for lab 0, lab 2, lab 3, lab 4, lab 5 and "
        "lab 6.",
        "p-value: Kruskal-Wallis test for lab 1.",
        "p-value: chi-square test for sex.",
    ]


def test_subjects_that_are_excluded_from_most_rows() -> None:
    data = PEOPLE.assign(base=PEOPLE["lab 0"].where(PEOPLE["id"] > 2))
    data["late"] = data["lab 1"].where(data["id"] > 20)
    study = ts.subject_data(data, id="id", by="arm", levels={"arm": ARMS})
    table = study.table().add_summary(*NAMES, "late", stats="mean (sd)")
    words = {"reference": "Placebo", "covariates": "base"}
    told = only_page(table.add_comparison("difference (ci)", **words)).notes
    assert (
        "Excluded from the model (all rows except late): 3 subjects with missing "
        "values." in told
    )


# ---- rows without a p-value


@pytest.mark.parametrize("to", [{}, {"reference": "Placebo"}])
def test_a_note_names_exactly_the_rows_without_a_p_value(to: dict[str, str]) -> None:
    table = STUDY.table(events("t2")).add_count(rows="Any").add_count("term")
    assert p_notes(table.add_comparison("p-value", **to)) == [
        "p-value: chi-square test.",
        "p-value: not estimable for Any and term, t2.",
    ]


def test_a_row_with_a_p_value_in_another_place_is_not_named() -> None:
    """Its cell says NE, and the abbreviation explains it."""
    table = means("not high", "lab 1").add_comparison("p-value", reference="Placebo")
    assert p_notes(table) == ["p-value: Welch t test."]
    assert "NE, not estimable" in str(table)


def test_many_rows_without_a_p_value() -> None:
    others = [f"all {i}" for i in range(7)]
    table = STUDY.table(events(*others)).add_count("term")
    assert p_notes(table.add_comparison("p-value"))[-1] == (
        "p-value: not estimable for all rows except term, t1."
    )
    more = [events(*others)]
    more += [pd.DataFrame({"id": range(30), "term": f"some {i}"}) for i in range(6)]
    table = STUDY.table(pd.concat(more)).add_count("term")
    page = only_page(table.add_comparison("p-value"))
    assert "p-value: not estimable where NE is printed." in page.notes
    empty = [label for label, cells in page.rows if cells[-1] == "NE"]
    assert empty == others


# ---- a correction that corrects nothing


def test_a_correction_needs_several_treatments() -> None:
    said = {"reference": "Placebo", "p_adjust": "holm"}
    words = ("only 'High' is compared with 'Placebo'", "Leave p_adjust= out")
    stops(lambda: means("lab 1").add_comparison("p-value", groups="High", **said),
          *words)  # fmt: skip
    two = ts.subject_data(PEOPLE, id="id", by="arm", where={"arm": ["Placebo", "High"]})
    table = two.table().add_count("sex")
    stops(lambda: table.add_comparison("p-value", **said), *words)
    both = means("lab 1").add_comparison("p-value", groups=["Low", "High"], **said)
    assert any("(Holm)" in note for note in only_page(both).notes)


def test_no_correction_is_claimed_if_nothing_was_tested() -> None:
    table = STUDY.table().add_count(rows="All")
    table = table.add_comparison("p-value", reference="Placebo", p_adjust="holm")
    assert only_page(table).notes[0] == "p-value: not estimable for All."
    assert not any("adjusted" in note for note in only_page(table).notes)
