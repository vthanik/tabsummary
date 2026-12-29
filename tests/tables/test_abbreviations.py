"""The last footnote explains the abbreviations of a table."""

from __future__ import annotations

import pandas as pd
import pytest

import tabular_summary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(8),
        "arm": list("ABABABAB"),
        "age": [50, 61, 58, 49, 70, 66, 52, 57],
        "sex": list("FMFMFFMM"),
        "country": ["SE", "UK"] * 4,
    }
)
EVENTS = pd.DataFrame(
    {"id": [0, 0, 1, 3], "term": ["Headache", "Nausea", "Headache", "Rash"]}
)


def people() -> ts.SubjectData:
    return ts.subject_data(PEOPLE, id="id", by="arm")


def last(table: ts.Result) -> str:
    return table.notes[-1]


def test_they_stand_last_from_a_to_z() -> None:
    table = people().summary(["age"]).compare("A")
    assert last(table) == (
        "Abbreviations: CI, confidence interval; n, number of subjects with a value; "
        "N, number of subjects in the group; SD, standard deviation."
    )
    assert sum(note.startswith("Abbreviations") for note in table.notes) == 1
    assert last(table) in table.gt().as_raw_html().replace("\n", " ")
    assert "Abbreviations: CI" in str(table)


def test_only_those_that_print() -> None:
    assert "SD" not in last(people().summary("age").stats("median"))
    assert "Q1, first quartile; Q3, third quartile" in last(
        people().summary("age").stats("median (q1, q3)")
    )


def test_n_says_what_it_counts() -> None:
    def n(table: ts.Result) -> str:
        parts = last(table).removeprefix("Abbreviations: ").rstrip(".").split("; ")
        return dict(part.split(", ", 1) for part in parts)["n"]

    s = people()
    assert n(s.summary("age")) == "number of subjects with a value"
    assert n(s.summary("sex")) == "number of subjects in the category"
    both = "number of subjects with a value, or in the category"
    assert n(s.summary(["age", "sex"])) == both
    events = s.counts(EVENTS, {"term": "Term, n (%)"})
    assert n(events) == "number of subjects in the category"


def test_n_is_explained_only_if_it_prints() -> None:
    """The N of a heading is no n."""
    assert last(people().counts(EVENTS, {"term": "Term"})) == (
        "Abbreviations: N, number of subjects in the group."
    )


def test_a_value_of_the_data_is_no_abbreviation() -> None:
    """SE is Sweden here."""
    assert "SE" not in last(people().summary("country"))
    by_country = ts.summary(PEOPLE, "age", by="country").stats("median")
    assert "standard error" not in last(by_country)


def test_what_cannot_be_estimated_is_explained_there_too() -> None:
    one = ts.summary(PEOPLE.head(3), "age", by="arm").stats("mean (sd)")
    assert "NE, not estimable" in last(one)
    dash = one.stats(no_value="-")
    assert "- = not estimable." in dash.notes
    assert "NE" not in last(dash)


def test_own_abbreviations_are_added_replaced_and_left_out() -> None:
    table = people().summary({"age": "Age at ICF"})
    more = table.abbreviations({"ICF": "informed consent form", "SD": "spread"})
    assert "; ICF, " in last(more) or ": ICF, informed consent form" in last(more)
    assert "SD, spread" in last(more)
    assert "N, " not in last(table.abbreviations({"N": None}))
    assert not table.abbreviations(False).notes
    assert table.abbreviations(False).abbreviations().notes == table.notes


def test_a_value_can_be_explained_if_you_say_so() -> None:
    table = people().summary("country").abbreviations({"SE": "Sweden"})
    assert "SE, Sweden" in last(table)


def test_subject_data_says_it_for_all_tables_that_need_it() -> None:
    s = people().abbreviations({"ICF": "informed consent form"})
    assert "ICF" in last(s.summary({"age": "Age at ICF"}))
    assert "ICF" not in last(s.summary("sex"))


def test_a_combined_table_has_one_line() -> None:
    s = people()
    both = ts.combine([s.summary({"age": "Age at ICF"}), s.summary("sex")])
    assert sum(note.startswith("Abbreviations") for note in both.notes) == 1
    assert "n, number of subjects; N," in last(both)
    more = both.abbreviations({"ICF": "informed consent form"})
    assert "ICF, informed" in last(more)
    assert not both.abbreviations(False).notes
    with pytest.raises(ts.InputError, match="not in these tables"):
        both.abbreviations({"XYZ": "nothing"})


def test_mistakes_stop_with_help() -> None:
    table = people().summary("age")
    with pytest.raises(ts.InputError, match="'AE' is not in this table"):
        table.abbreviations({"AE": "adverse event"})
    for wrong in ("AE", {}, {"": "x"}, {"SD": 3}):
        with pytest.raises(ts.InputError, match="abbreviations"):
            table.abbreviations(wrong)  # type: ignore[arg-type]
