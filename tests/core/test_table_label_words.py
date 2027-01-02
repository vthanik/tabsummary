"""One word, label, for every text that names something."""

from __future__ import annotations

from typing import Any

import pytest
import tabreport as tr
from table_data import EVENTS, SUBJECTS

import tabsummary as ts
from tabsummary import InputError

SAFETY = ts.subject_data(SUBJECTS, id="id", by="arm", where={"safe": "Y"})


def ages() -> Any:
    return SAFETY.table().add_summary("age", stats="mean")


def visits() -> Any:
    table = SAFETY.table(EVENTS, sections="class")
    return table.add_count("term").add_count("sev")


def said(make: Any) -> str:
    with pytest.raises((InputError, AttributeError)) as found:
        repr(make())
    return str(found.value)


@pytest.mark.parametrize(
    ("make", "right"),
    [
        (lambda: ages().column_headings({"Drug": "D"}), ".column_labels()"),
        (lambda: visits().section_headings("column"), ".section_labels()"),
        (lambda: visits().row_group_labels(), ".section_labels()"),
        (lambda: ages().stub(), ".row_labels()"),
        (lambda: ages().stubhead("Age"), ".column_labels(row_labels="),
        (lambda: ages().cols_label(), ".column_labels()"),
        (lambda: ages().tab_spanner(), ".column_labels()"),
        (lambda: ages().header(), ".column_labels()"),
        (lambda: ages().row_labels("Age"), ".column_labels(row_labels="),
        (lambda: ages().row_labels(heading="Age"), ".column_labels(row_labels="),
        (lambda: ages().column_labels(headings={"Drug": "D"}), "labels="),
        (lambda: visits().section_labels("column"), "own_column=True"),
        (lambda: visits().section_labels(place="column"), "own_column=True"),
        (lambda: ages().no_data(column_headings=False), "column_labels="),
        (lambda: ages().borders("below headings"), "below column labels"),
        (lambda: ages().add_missing(heading="Empty"), 'label="Empty"'),
    ],
)
def test_the_old_word_stops_and_shows_the_new_one(make: Any, right: str) -> None:
    assert right in said(make)


def test_the_text_above_the_row_labels_is_a_column_label() -> None:
    text = repr(ages().column_labels(row_labels="Characteristic"))
    assert "Characteristic" in text


def test_a_column_label_and_the_text_above_the_rows_stand_in_one_step() -> None:
    table = SAFETY.table().add_summary("age", stats="mean").add_count("sex")
    table = table.level_labels(own_column=True)
    first = table.column_labels({"level": "Level"}, row_labels="Variable")
    other = table.column_labels({"level": "Level", "variable": "Variable"})
    assert repr(first) == repr(other)
    assert "Variable" in repr(first)


def test_sections_get_a_column_of_their_own() -> None:
    table = visits().section_labels(own_column=True)
    lines = repr(table).splitlines()
    assert any(one.startswith("Allergy") and "Rash" in one for one in lines) or any(
        one.startswith("Allergy") and "term" in one for one in lines
    )
    assert repr(visits().section_labels(own_column=["class"])) == repr(table)
    assert repr(visits().section_labels(own_column="class")) == repr(table)
    assert repr(table.section_labels(own_column=False)) == repr(visits())
    assert repr(table.section_labels(own_column=[])) == repr(visits())


def test_a_section_that_folds_is_no_section_of_the_report() -> None:
    """One row for each class: the class stands beside its numbers already."""
    table = SAFETY.table(EVENTS, sections="class").add_count(rows="Any event")
    for own in (True, "class", ["class"]):
        assert repr(table.section_labels(own_column=own)) == repr(table)


@pytest.mark.parametrize("own", [True, False, ["class"], "class", []])
def test_the_values_keep_their_column_beside_sections(own: Any) -> None:
    table = visits().level_labels(own_column=True).section_labels(own_column=own)
    lines = repr(table).splitlines()
    assert any("term" in one and "Itching" in one for one in lines), repr(table)
    aside = any("Allergy" in one and "term" in one for one in lines)
    assert aside == (own not in (False, []))


def test_a_theme_has_the_same_words() -> None:
    ours = tr.Theme().section_labels(own_column=True)
    lines = repr(visits().theme(ours)).splitlines()
    assert any(one.startswith("Allergy") and "term" in one for one in lines)


def test_the_column_of_empty_values_has_a_label() -> None:
    people = SUBJECTS[SUBJECTS["safe"] == "Y"]
    table = ts.table(people, id="id", columns="arm").add_summary("age", stats="mean")
    assert "Is null" in repr(table.add_missing(label="Is null"))
    assert "label of the column" in said(lambda: table.add_missing(label=""))
    message = said(lambda: table.add_missing("Drug"))
    assert "another label" in message


def test_explain_reads_the_new_label() -> None:
    table = ages().column_labels({"Drug": "New drug"})
    assert str(table.explain("age", "New drug")).startswith("age | New drug")
    assert "label" in said(lambda: table.explain("age"))


@pytest.mark.parametrize(
    "make",
    [
        lambda: ages().explain("age", 5),
        lambda: ages().explain("age"),
        lambda: SAFETY.table(total=5),
        lambda: SAFETY.table(EVENTS).add_count("term", stats="N"),
        lambda: ts.subject_data(SUBJECTS, id="id", by=["arm", "nothing"]),
    ],
)
def test_no_message_says_heading(make: Any) -> None:
    assert "heading" not in said(make)


def test_no_help_text_says_heading() -> None:
    names = [n for n in dir(ts.Table) if not n.startswith("_")]
    helps = {f"Table.{n}": getattr(ts.Table, n).__doc__ or "" for n in names}
    helps |= {n: getattr(ts, n).__doc__ or "" for n in ts.__all__}
    helps["SubjectData.table"] = ts.SubjectData.table.__doc__ or ""
    assert [k for k, v in helps.items() if "heading" in v.lower()] == []
