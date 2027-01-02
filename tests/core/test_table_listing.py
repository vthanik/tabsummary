"""``safety.listing()``: one line for each record, with the data of its subject.

From ``table_data.py``: serious are Rash of S01 (Placebo, 60) and Headache of S06
(Drug, 71). S10 is no safety subject.
"""

from __future__ import annotations

import re
from typing import Any

import pandas as pd
import polars as pl
import pytest
import tabreport as tr
from table_data import EVENTS, SUBJECTS, safety, stops

import tabsummary as ts

WORDS = {"labels": {"age": "Age (years)", "term": "Adverse event"}}


def cells(report: Any) -> list[list[str]]:
    frame = report.frame
    return [[str(x).strip() for x in row] for row in frame.to_numpy().tolist()]


def listed(**said: Any) -> Any:
    own: dict[str, Any] = {"columns": ["id", "age", "term"], "where": {"serious": "Y"}}
    return safety(**WORDS).listing(EVENTS, **(own | said))


def test_one_line_for_each_record_with_the_data_of_the_subject() -> None:
    report = listed()
    assert isinstance(report, tr.Report)
    assert cells(report) == [["S01", "60", "Rash"], ["S06", "71", "Headache"]]
    assert "Age (years)" in str(report) and "Adverse event" in str(report)


def test_all_records_in_the_order_of_the_data() -> None:
    found = cells(listed(where=None))
    assert len(found) == 14
    assert found[:3] == [["S01", "60", x] for x in ("Rash", "Rash", "Headache")]


def test_a_filter_on_the_subjects() -> None:
    found = cells(listed(where={"sex": "F", "sev": "SEVERE"}))
    assert [row[0] for row in found] == ["S01", "S06"]


def test_pages_come_in_the_order_of_the_levels() -> None:
    text = str(listed(pages="arm"))
    assert text.index("Placebo") < text.index("Drug")
    shuffled = safety(**WORDS).listing(
        EVENTS.iloc[::-1], columns=["id", "term"], pages="arm"
    )
    assert str(shuffled).index("Placebo") < str(shuffled).index("Drug")


def test_sections_have_a_column_each() -> None:
    report = listed(columns=["term", "sev"], sections=["arm", "id"], where=None)
    found = cells(report)
    assert found[0] == ["Placebo", "S01", "Rash", "MILD"]
    assert found[1] == ["", "", "Rash", "SEVERE"]
    above = report.section_labels(own_column=False)
    assert len(cells(above)) > len(found)


def test_the_words_of_levels_print() -> None:
    sexes = {"sex": {"Women": "F", "Men": "M"}}
    study = safety(levels={"arm": ["Placebo", "Drug"], **sexes})
    found = cells(study.listing(EVENTS, columns=["id", "sex"], where={"term": "Rash"}))
    assert [row[1] for row in found] == ["Women", "Women", "Women", "Men", "Men"]
    own = {"sev": {"Mild": "MILD"}}
    some = study.listing(EVENTS, columns=["id", "sev"], levels=own)
    assert {row[1] for row in cells(some)} == {"Mild", "SEVERE", "MODERATE"}


def test_numbers_and_dates_stay_what_they_are() -> None:
    days = EVENTS.assign(day=pd.Timestamp("2024-01-03"), dose=1.25)
    report = safety().listing(days, columns=["id", "day", "dose"])
    ours = tr.Theme().texts(dates="%d%b%Y").precision(".1f")
    assert cells(report.theme(ours))[0] == ["S01", "03Jan2024", "1.3"]


@pytest.mark.parametrize("read", [pd.DataFrame, pl.DataFrame])
def test_decimals_print_without_the_noise_of_the_computer(read: Any) -> None:
    """A difference of 150.3 and 150.2 is 0.10000000000002274 for the computer."""
    data = read({
        "id": ["S01", "S01", "S01", "S05"],
        "change": [150.3 - 150.2, 0.1 + 0.2 - 0.3, -2.5, None],
        "small": [3.2e-13, 1.5e-12, 2e-13, 4e-13],
        "large": [1234567890.125, 2.5, 3.0, 4.25],
        "ratio": [1 / 3, 0.5, 0.25, 2 / 3],
    })  # fmt: skip
    found = cells(safety().listing(data, columns=[*data.columns][1:]))
    by_column = [*zip(*found, strict=True)]
    assert by_column[0] == ("0.1", "0", "-2.5", "")
    assert [float(x) for x in by_column[1]] == [3.2e-13, 1.5e-12, 2e-13, 4e-13]
    assert by_column[2][0].replace(",", "") == "1234567890.125"
    assert by_column[3][0] == "0.333333333333"  # round it first for fewer


def test_an_empty_value_prints_nothing() -> None:
    found = cells(listed(columns=["id", "related"], where={"id": "S03"}))
    assert found == [["S03", ""], ["S03", "NOT RELATED"]]


def test_the_subjects_themselves() -> None:
    found = safety().listing(columns=["id", "stage"], where={"age": ">70"})
    assert cells(found) == [["S04", "III"], ["S06", "IV"], ["S09", "III"]]


def test_labels_of_the_call_win() -> None:
    assert "Event" in str(listed(labels={"term": "Event"}))


def test_the_theme_of_the_study_is_in_it() -> None:
    ours = tr.Theme().add_footnote("Source: the trial.")
    study = safety().theme(ours)
    report = study.listing(EVENTS, columns=["id", "term"])
    assert "Source: the trial." in str(report)
    assert "Source: the trial." in str(report.theme("journal"))


def test_the_theme_says_where_the_sections_stand() -> None:
    ours = tr.Theme().section_labels(own_column=False)
    words = {"columns": ["id", "term"], "sections": "arm"}
    above = safety().theme(ours).listing(EVENTS, **words)
    assert cells(above) == cells(
        safety().listing(EVENTS, **words).section_labels(own_column=False)
    )
    assert cells(above) != cells(safety().listing(EVENTS, **words))


def test_polars() -> None:
    people = pl.from_pandas(SUBJECTS)
    study = ts.subject_data(people, id="id", by="arm", where={"safe": "Y"})
    report = study.listing(
        pl.from_pandas(EVENTS), columns=["id", "age"], where={"serious": "Y"}
    )
    assert isinstance(report.frame, pl.DataFrame)
    assert report.frame.rows()[0][1].strip() == "60"


def test_no_record_prints_that() -> None:
    assert "No data" in str(listed(where={"age": ">100"}))


# ---- records of subjects that the study leaves out ---------------------------------

LEFT_OUT = "Only subjects with safe: Y. {} of other subjects {} not shown."


def test_a_footnote_counts_the_records_of_other_subjects() -> None:
    """S10 is no safety subject and has one event: a headache, mild, not serious."""
    said = LEFT_OUT.format("1 record", "is")
    assert said in str(listed(where=None))
    assert said in str(listed(where={"term": "Headache"}))
    assert said in str(listed(where={"sex": "F"}))  # S10 is a woman
    for where in ({"serious": "Y"}, {"sex": "M"}, {"term": "Rash"}):
        assert "Only subjects" not in str(listed(where=where))
    everybody = ts.subject_data(SUBJECTS, id="id")
    assert "Only subjects" not in str(everybody.listing(EVENTS, columns=["id"]))


def test_a_listing_of_the_subjects_themselves_has_no_such_footnote() -> None:
    assert "Only subjects" not in str(safety().listing(columns="id"))


# ---- the order of pages and sections -----------------------------------------------


def test_sections_stand_in_order_within_each_page() -> None:
    """The youngest is S08 with 55, on Drug. The page of Placebo comes first all the
    same. S10 is no safety subject."""
    for data in (EVENTS, EVENTS.iloc[::-1]):
        report = safety().listing(data, pages="arm", sections="age", columns=["id"])
        found = re.findall(r"Placebo|Drug|\b[5-8]\d\b", str(report))
        ages = ["60", "65", "70", "81"], ["55", "62", "68", "71"]
        assert found == ["Placebo", *ages[0], "Drug", *ages[1]]


def test_a_record_without_a_section_value_comes_last() -> None:
    """The race of S04 is empty. He has one event."""
    for data in (EVENTS, EVENTS.iloc[::-1]):
        found = cells(safety().listing(data, sections="race", columns=["id"]))
        assert found[-1][1] == "S04"


@pytest.mark.parametrize("word", ["sort", "order", "sort_by", "order_by"])
def test_who_wants_another_order_reads_to_sort_the_data(word: str) -> None:
    stops(lambda: listed(**{word: "day"}), word, "[Ss]ort the data first", "day")


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ({"columns": None}, ["columns=", "id"]),
        ({"columns": ["id", "trem"]}, ["trem", "term"]),
        ({"columns": ["id", "id"]}, ["twice"]),
        ({"sections": "id"}, ["id", "columns=", "sections="]),
        ({"pages": "amr"}, ["amr", "arm"]),
        ({"where": {"serius": "Y"}}, ["serius", "serious"]),
        ({"columns": {"id": "Patient"}}, ["labels="]),
        ({"columns": ["id", ts.STATS]}, ["name of a variable"]),
        ({"stats": "n"}, ["stats"]),
    ],
)
def test_likely_mistakes_stop(said: Any, words: list[str]) -> None:
    with pytest.raises((ts.InputError, TypeError)) as found:
        str(listed(**said))
    assert all(word in str(found.value) for word in words), str(found.value)


def test_it_needs_to_know_whose_record_it_is() -> None:
    people = ts.subject_data(SUBJECTS, id=ts.ROW)
    stops(lambda: people.listing(EVENTS, columns=["term"]), "id=ts.ROW")


# ---- several variables in one column -------------------------------------------


def test_a_list_in_a_list_is_one_column() -> None:
    report = listed(columns=["id", ["term", "sev"], ["age", "sex"]])
    assert cells(report)[0] == ["S01", "Rash/ SEVERE", "60/ F"]
    text = str(report)
    assert "Adverse event/" in text and "Age (years)/" in text


def test_sections_of_several_variables() -> None:
    report = listed(
        columns=["term"], sections=[["arm", "id"], ["age", "sex"]], where=None
    )
    found = cells(report)
    assert found[0] == ["Placebo/ S01", "60/ F", "Rash"]
    assert found[1] == ["", "", "Rash"]
    first = [row[0] for row in found if row[0]]
    assert first[1].startswith("Placebo/ S0") and first[-1].startswith("Drug/")


def test_an_empty_line_between_records_of_several_lines() -> None:
    def gaps(report: Any) -> int:
        return str(report).strip().split("\n").count("")

    where = {"id": "S01"}
    report = listed(columns=["id", ["term", "sev"]], where=where)
    assert gaps(report) == 2 and gaps(report.blank_lines(visible=False)) == 0
    # One line for each record needs no gap.
    assert gaps(listed(columns=["term"], sections=[["arm", "id"]], where=where)) == 0


def test_the_words_of_levels_and_dates_in_one_column() -> None:
    days = EVENTS.assign(day=pd.Timestamp("2024-01-03"))
    report = safety().listing(
        days,
        columns=[["id", "sex"], ["day", "related"]],
        levels={"sex": {"Women": "F", "Men": "M"}},
        where={"id": "S03"},
    )
    found = cells(report.texts(dates="%d%b%Y"))
    assert found[0] == ["S03/ Men", "03Jan2024/"]
    assert found[1] == ["S03/ Men", "03Jan2024/ NOT RELATED"]


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ({"columns": ["id", ["term", "trem"]]}, ["trem", "term"]),
        ({"columns": ["id", ["term", "id"]]}, ["twice"]),
        ({"columns": ["id", []]}, ["empty list"]),
        ({"columns": ["term", ["sev", ["id"]]]}, ["list"]),
        ({"pages": [["arm", "sex"]]}, ["pages=['arm', 'sex']"]),
    ],
)
def test_mistakes_in_a_list_in_a_list(said: Any, words: list[str]) -> None:
    with pytest.raises(ts.InputError) as found:
        str(listed(**said))
    assert all(word in str(found.value) for word in words), str(found.value)


def test_no_record_with_several_variables_in_one_column() -> None:
    text = str(listed(columns=["id", ["term", "sev"]], where={"age": ">100"}))
    assert "No data" in text and "Adverse event/" in text


def test_a_section_without_any_value_is_named_if_records_have_several_lines() -> None:
    ids = ["A1", "A4"]
    people = pd.DataFrame({"id": ids, "age": [70, None], "arm": ["Drug", None]})
    events = pd.DataFrame({"id": ids, "term": ["Rash", "Itch"], "day": [3, 9]})
    study = ts.subject_data(people, id="id")
    for first in (["age", "arm"], "arm"):
        made = study.listing(events, columns=[["term", "day"]], sections=[first, "id"])
        assert "\nMissing  A4  Itch/" in str(made)
