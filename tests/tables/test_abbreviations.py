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


def test_a_table_explains_only_what_stands_in_place_of_a_value() -> None:
    table = people().summary(["age", "sex"]).compare("A")
    assert not any("Abbreviations" in note for note in table.notes)
    one = ts.summary(PEOPLE.head(3), "age", by="arm").stats("mean (sd)")
    assert one.notes == ("Abbreviations: NE, not estimable.",)
    assert one.stats(no_value="-").notes == ("- = not estimable.",)


def test_all_statistics_if_you_ask_for_them() -> None:
    more = people().summary(["age"]).compare("A").abbreviations()
    assert last(more) == (
        "Abbreviations: CI, confidence interval; SD, standard deviation."
    )
    assert last(more) in more.gt().as_raw_html().replace("\n", " ")
    assert "Abbreviations: CI" in str(more)


def test_only_those_that_print() -> None:
    age = people().summary("age")
    assert age.stats("median").abbreviations().notes == ()
    assert last(age.stats("median (q1, q3)").abbreviations()) == (
        "Abbreviations: Q1, first quartile; Q3, third quartile."
    )


def test_a_value_of_the_data_is_no_abbreviation() -> None:
    """SE is Sweden here."""
    assert not any(
        "standard error" in note
        for note in people().summary("country").abbreviations().notes
    )


def test_own_abbreviations_are_added_replaced_and_left_out() -> None:
    table = people().summary({"age": "Age at ICF"})
    own = {"ICF": "informed consent form"}
    assert last(table.abbreviations(own)) == (
        "Abbreviations: ICF, informed consent form."
    )
    both = table.abbreviations().abbreviations({"SD": "spread", **own})
    assert last(both) == "Abbreviations: ICF, informed consent form; SD, spread."
    assert table.abbreviations().abbreviations({"SD": None}).notes == ()
    counted = table.abbreviations({"n": "number", "N": "subjects treated"})
    assert last(counted) == "Abbreviations: n, number; N, subjects treated."
    assert table.abbreviations(own).abbreviations(False).notes == ()


def test_a_value_can_be_explained_if_you_say_so() -> None:
    table = people().summary("country").abbreviations({"SE": "Sweden"})
    assert "SE, Sweden" in last(table)


def test_subject_data_says_it_for_all_tables_that_need_it() -> None:
    s = people().abbreviations({"ICF": "informed consent form"})
    assert "ICF" in last(s.summary({"age": "Age at ICF"}))
    assert s.summary("sex").notes == ()


def test_a_combined_table_has_one_line() -> None:
    s = people()
    both = ts.combine([s.summary({"age": "Age at ICF"}), s.summary("age")])
    assert both.notes == ()
    more = both.abbreviations({"ICF": "informed consent form"})
    assert more.notes == ("Abbreviations: ICF, informed consent form.",)
    known = both.abbreviations()
    assert known.notes == ("Abbreviations: SD, standard deviation.",)
    assert not known.abbreviations(False).notes
    with pytest.raises(ts.InputError, match="not in these tables"):
        both.abbreviations({"XYZ": "nothing"})


def test_mistakes_stop_with_help() -> None:
    table = people().summary("age")
    with pytest.raises(ts.InputError, match="'AE' is not in this table"):
        table.abbreviations({"AE": "adverse event"})
    for wrong in ("AE", {}, {"": "x"}, {"SD": 3}):
        with pytest.raises(ts.InputError, match="abbreviations"):
            table.abbreviations(wrong)  # type: ignore[arg-type]
