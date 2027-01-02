"""Faults that writing the guide found, each red before its repair."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from table_data import (
    EVENTS,
    SUBJECTS,
    InputError,
    full_rows,
    labels,
    only_page,
    safety,
    stops,
)

import tabsummary as ts

PEOPLE = pd.DataFrame({
    "id": range(1, 41), "arm": ["A", "B"] * 20,
    "site": ["X"] * 18 + ["Y"] * 18 + ["Z"] * 3 + [None],
    "age": [50 + (7 * i) % 23 for i in range(40)],
})  # fmt: skip


def notes(table: Any) -> list[str]:
    return [" ".join(str(note).split()) for note in only_page(table).notes]


def message(make: Any) -> str:
    with pytest.raises(InputError) as found:
        _ = make().pages
    return str(found.value)


def raw(cells: list[str]) -> list[str]:
    return [cell.replace("\u2007", " ").strip() for cell in cells]


# ---- 1. explain() takes what prints


def ages() -> Any:
    table = safety().table().add_summary("age", stats=["mean (sd)", "median"])
    return table.add_comparison("difference (ci)", reference="Placebo")


def test_explain_takes_a_heading_of_column_headings() -> None:
    table = ages().column_headers({"Drug": "81 mg"})
    found = table.explain("Median", "81 mg")
    assert found.text.startswith("Median | 81 mg: 68")
    assert (
        found.text.partition(": ")[2]
        == (ages().explain("Median", "Drug").text.partition(": ")[2])
    )
    assert table.explain("Median", "Drug").text == found.text
    table = ages().column_headers(n={"Drug": 72, "Placebo": 86})  # no headings
    assert table.explain("Median", "Drug").text.startswith("Median | Drug: 68")
    stops(lambda: table.explain("Median", "72"), "there is no column '72'")


def test_explain_takes_a_new_heading_above_others() -> None:
    table = safety().table(columns=["arm", "sex"]).add_summary("age", stats="mean")
    new = {"Active": {"Drug > F": "Women", "Drug > M": "Men"}}
    table = table.column_headers(new)
    old = table.explain("age", "Drug > F").text
    assert table.explain("age", "Active > Women").text == old
    assert table.explain("age", "Women").text == old


def test_explain_takes_the_texts_of_the_user() -> None:
    table = ages().replace_text({
        "Median": "Middle value", "Drug": "81 mg", "minus Placebo": "vs Placebo",
    })  # fmt: skip
    old = ages().explain("Median", "Drug").text.partition("\n")[2]
    assert table.explain("Middle value", "81 mg").text.partition("\n")[2] == old
    assert table.explain("Middle value", "Drug").text.partition("\n")[2] == old
    assert "Drug with Placebo" in table.explain("Mean (SD)", "81 mg vs Placebo").text


def test_explain_takes_a_changed_text_below_a_heading() -> None:
    table = safety().table().add_summary("age", "weight", stats=["mean", "median"])
    new = table.replace_text({"Median": "Middle value", "age": "Years"})
    old = table.explain("age > Median", "Drug").text.partition("\n")[2]
    for row in ("Years > Middle value", "age > Median"):
        found = new.explain(row, "Drug").text
        assert found.startswith("Years > Middle value | Drug: " * (row[0] == "Y"))
        assert found.partition("\n")[2] == old


def test_explain_reads_two_headings_that_changed_places_as_they_print() -> None:
    table = ages().column_headers({"Drug": "Placebo", "Placebo": "Drug"})
    assert "arm: Placebo" in table.explain("Median", "Drug").text


def test_explain_lists_the_headings_that_print() -> None:
    table = (
        ages()
        .column_headers({"Drug": "81 mg"})
        .replace_text({"Median": "Middle value"})
    )
    assert "'81 mg'" in message(lambda: table.explain("Middle value", "qqqq"))
    assert "Middle value" in message(lambda: table.explain("zzzz", "Placebo"))


# ---- 2. the column that splits the page or the section


@pytest.mark.parametrize("word", ["pages", "row_groups", "subgroups"])
def test_counting_the_column_that_splits_gives_one_row(word: str) -> None:
    table = safety().table(**{word: "sex"}).add_count("sex")
    found = [(r, raw(c)) for p in table.pages for r, c in p.rows]
    own = [(r, c) for r, c in found if "(N=" not in "".join(c) and any(c)]
    split = [one for one in own if one[1] in (["2 (100)", "3 (100)"],
                                              ["2 (100)", "2 (100)"])]  # fmt: skip
    assert [r for r, _ in split] == ["F", "M"]
    assert len(own) == (4 if word == "subgroups" else 2)
    assert str(table).count("\nM ") + str(table).count("\n  M ") >= 1


def test_every_section_prints_once() -> None:
    table = safety().table(row_groups="sex").add_count("sex").add_count("region")
    lines = [line.strip() for line in str(table).splitlines()]
    assert sum(line.startswith("F ") and "(N=" in line for line in lines) == 1
    assert sum(line.startswith("M ") and "(N=" in line for line in lines) == 1


# ---- 3, 4 and 10. the right reason, and names that a user can write


def test_precision_says_what_the_named_row_shows() -> None:
    table = safety().table().add_summary("age", stats=["mean", "sd"])
    said = message(lambda: table.precision(mean=".3f", rows="SD"))
    assert "these rows do not show mean" in said and "They show sd." in said
    assert "stats= already" not in said


def test_precision_still_says_that_the_cell_has_its_decimals() -> None:
    table = safety().table().add_summary("age", stats=["{mean:.1f}", "sd"])
    said = message(lambda: table.precision(mean=".3f", rows="Mean"))
    assert "stand in stats= already" in said


def test_precision_lists_only_rows_that_print() -> None:
    table = safety().table().add_summary("age", stats=["mean", "sd"])
    said = message(lambda: table.precision(".2f", rows="Foo"))
    assert "''" not in said and "All subjects" not in said
    assert "'Mean'" in said


def test_precision_of_a_column_says_how() -> None:
    table = safety().table().add_summary("weight")
    said = message(lambda: table.precision(weight=".2f"))
    assert "weight is a variable" in said
    assert '.precision(".2f", rows="weight")' in said


def test_precision_suggests_no_word_of_another_table() -> None:
    table = safety().table().add_summary("weight")
    said = message(lambda: table.precision(weighted=".2f"))
    assert "nweighted'" not in said.replace("'weighted'", "")


# ---- 6. nobody is missing


@pytest.mark.parametrize("text", ["missing (%)", "missing (missing %)"])
def test_nobody_missing_is_0_alone(text: str) -> None:
    table = safety().table().add_summary("weight", "age", stats=[text, "mean"])
    page = only_page(table)
    found = [raw(c) for r, c in page.rows if r == "Missing, n (%)"]
    assert found == [["0", "1 (20.0)"], ["0", "0"]]


def test_missing_with_own_decimals_is_0_alone_too() -> None:
    cell = "{missing} ({missing percent:.2f})"
    table = safety().table().add_summary("weight", stats=[cell, "mean"])
    assert raw(full_rows(only_page(table))[0]) == ["0", "1 (20.00)"]


# ---- 7. capitals


def test_a_column_in_other_capitals_is_suggested() -> None:
    stops(lambda: safety().table().add_summary("Age"), "Did you mean 'age'")
    stops(lambda: safety().table().add_count("SEX"), "Did you mean 'sex'")
    stops(lambda: safety().table().add_count("term"), r"give it to the table")


# ---- 8. a value that levels= leaves out


def model(**words: Any) -> Any:
    study = ts.subject_data(PEOPLE, id="id", by="arm")
    table = study.table(**words).add_summary("age", stats="mean")
    return table.add_comparison("difference (ci)", reference="A", covariates="site")


def excluded(table: Any) -> list[str]:
    return [note for note in notes(table) if note.startswith("Excluded")]


def test_a_value_outside_levels_is_not_called_missing() -> None:
    assert excluded(model()) == [
        "Excluded from the model: 1 subject with missing values."
    ]
    assert excluded(model(levels={"site": ["X", "Y"]})) == [
        "Excluded from the model: 1 subject with missing values.",
        "Excluded from the model: 3 subjects with another value of site (Z).",
    ]


def test_a_stratum_outside_levels_is_not_called_missing() -> None:
    study = ts.subject_data(PEOPLE, id="id", by="arm")
    table = study.table(levels={"site": ["X", "Y"]}).add_count(
        rows="Old", where={"age": ">=60"}
    )
    table = table.add_comparison("difference (ci)", reference="A", strata="site")
    assert excluded(table) == [
        "Excluded from the comparison: 1 subject with a missing stratum.",
        "Excluded from the comparison: 3 subjects with another value of site (Z).",
    ]


# ---- 9. a name stands above its own rows only


def test_a_column_of_numbers_has_its_name_above_its_own_rows() -> None:
    table = safety().table().add_summary("age", stats=["mean"])
    assert labels(only_page(table.add_count(rows="Anybody"))) == [
        "age", "Mean", "Anybody",
    ]  # fmt: skip
    assert labels(only_page(table)) == ["Mean"]  # alone, it heads the column


def test_the_terms_still_head_the_column_below_any_event() -> None:
    table = safety().table(EVENTS, labels={"term": "Preferred term"})
    table = table.add_count(rows="Any event").add_count("term")
    assert labels(only_page(table))[:2] == ["Any event", "Dizziness"]
    assert "Preferred term" in str(table)


# ---- 11. "!=" that lets empty values in


def test_where_of_the_table_says_that_it_counts_empty_values() -> None:
    table = safety().table(EVENTS, where={"related": "!=NOT RELATED"})
    said = "related: 1 record with a missing value is counted."
    assert notes(table.add_count(rows="Any")) == [said]
    clear = {"related": ["!=NOT RELATED", "not missing"]}
    assert notes(safety().table(EVENTS, where=clear).add_count(rows="Any")) == []


def test_where_beside_data_says_it_too() -> None:
    own: Any = {"data": EVENTS, "where": {"related": "!=NOT RELATED"}}
    table = safety().table().add_count(rows="Any", **own)
    assert notes(table) == ["related: 1 record with a missing value is counted."]


def test_where_of_the_subjects_says_it() -> None:
    study = safety(where={"safe": "Y", "race": "!=White"})
    said = "race: 1 subject with a missing value is counted."
    assert notes(study.table().add_count("sex")) == [said]
    assert notes(study.table(EVENTS).add_count(rows="Any")) == [said]
    # also if the condition leaves nobody out
    few = SUBJECTS[SUBJECTS["race"] != "White"]
    races = {"race": ["White", "Asian"]}
    rule = {"race": "!=White"}
    study = ts.subject_data(few, id="id", by="arm", where=rule, levels=races)
    assert notes(study.table().add_count("sex")) == [said]


def test_where_names_every_column_with_empty_values() -> None:
    empty = EVENTS.assign(sev=["", *EVENTS["sev"][1:]])
    rules = {"related": "!=NOT RELATED", "sev": "!=MODERATE"}
    table = safety().table(empty, where=rules).add_count(rows="Any")
    assert notes(table) == [
        "related: 1 record with a missing value is counted.",
        "sev: 1 record with a missing value is counted.",
    ]
