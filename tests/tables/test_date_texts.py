"""Dates that are text: complete, incomplete, or no valid date."""

from __future__ import annotations

import datetime as dt
import re

import pandas as pd
import polars as pl
import pytest

import tabsummary as ts
from tabsummary._date_texts import COMPLETE, INCOMPLETE, WRONG, form_of, forms_of

FORMS = {
    # SDTM IG 3.2, 4.1.4.2: cut off at the right
    "2003-12-15T13:14:17": (COMPLETE, "Date and time"),
    "2003-12-15T13:14": (COMPLETE, "Date and time"),
    "2003-12-15T13": (COMPLETE, "Date and time"),
    "2003-12-15": (COMPLETE, "Date"),
    "2003-12": (INCOMPLETE, "Day missing"),
    "2003": (INCOMPLETE, "Month and day missing"),
    # the same section: a hyphen for a part in the middle
    "2003-12-15T-:15": (INCOMPLETE, "Part of the time missing"),
    "2003-12-15T13:-:17": (INCOMPLETE, "Part of the time missing"),
    "2003---15": (INCOMPLETE, "Month missing"),
    "--12-15": (INCOMPLETE, "Year missing"),
    "-----T07:15": (INCOMPLETE, "Time without a date"),
    # the same section: between two dates
    "2003-12-15T10:00/2003-12-15T10:30": (INCOMPLETE, "Interval"),
    "2003-01-01/2003-06-30": (INCOMPLETE, "Interval"),
    "2003-12-15T10:00/P3D": (INCOMPLETE, "Interval"),
    # ADaM IG 1.3, table 3.1.3.1
    "----15": (INCOMPLETE, "Year missing"),
    # seen in data, and readable
    "2003-12-15 13:14": (COMPLETE, "Date and time"),
    "2003-12-15T13:14Z": (COMPLETE, "Date and time"),
    "2003-12-15T13:14+05:30": (COMPLETE, "Date and time"),
    "2004-02-29": (COMPLETE, "Date"),
    # no such day or time
    "2003-02-29": (WRONG, "impossible"),
    "--02-30": (WRONG, "impossible"),
    "2003-13-01": (WRONG, "impossible"),
    "2003-13": (WRONG, "impossible"),
    "2003-12-15T24:00": (WRONG, "impossible"),
    "2003-12-15T13:60": (WRONG, "impossible"),
    "2003-02-30/2003-03-01": (WRONG, "impossible"),
    # another way to write a date
    "20031215": (WRONG, "other format"),
    "12DEC2003": (WRONG, "other format"),
    "12-Dec-2003": (WRONG, "other format"),
    "12/15/2003": (WRONG, "other format"),
    "15.12.2003": (WRONG, "other format"),
    "2003-1-5": (WRONG, "other format"),
    " 2003-12-15": (WRONG, "other format"),
    # nothing that a date can be
    "UNK": (WRONG, "no date"),
    "2003-UN-15": (WRONG, "no date"),
    "2003-12-": (WRONG, "no date"),
    "2003--": (WRONG, "no date"),
    "2003-12T13:14": (WRONG, "no date"),
    "2003-12-15T": (WRONG, "no date"),
    "12345678": (WRONG, "no date"),
    "P3D": (WRONG, "no date"),
}


@pytest.mark.parametrize("text", FORMS)
def test_the_form_of_a_date(text: str) -> None:
    found = form_of(text)
    assert (found.state, found.name) == FORMS[text]


def test_an_incomplete_date_lasts_as_long_as_it_can() -> None:
    found = form_of("2004-02")
    assert found.first == dt.datetime(2004, 2, 1)
    assert found.last == dt.datetime(2004, 2, 29, 23, 59, 59)
    assert form_of("2003").last == dt.datetime(2003, 12, 31, 23, 59, 59)
    assert form_of("--12-15").first is None


@pytest.mark.parametrize(
    "texts",
    [
        ["2003", "2004", "2005"],  # years, or numbers
        ["1001-01", "1002-01"],  # numbers of patients
        ["1234-56-78", "1234-56-79"],
        ["P3D", "P1W"],
        ["Headache", "2024-01-05", "Nausea"],  # mostly words
    ],
)
def test_other_texts_are_no_dates(texts: list[str]) -> None:
    assert forms_of(texts, [1] * len(texts)) is None


DATA = pd.DataFrame(
    {
        "who": [f"{i:03d}" for i in range(1, 14)],
        "start": [
            "2023-05-04", "2023-06-11", "2023-07-02T08:30", "2024-01-15", "2099-03-01",
            "2023-05-04", "2023-06", "2023", "2023---15", "2023-02-30", "12DEC2023",
            "UNK", None,
        ],
        "age": [50, 61, 58, 70, 44, 52, 66, 71, 49, 80, 77, 69, None],
    }
)  # fmt: skip


def lines(data: pd.DataFrame, name: str) -> dict[str, list[str]]:
    """The first word group of each line of ``ts.describe``, and the cells behind it."""
    text = repr(ts.describe(data, name))
    cells = [re.split(r" {2,}", x.strip()) for x in text.split("\n")]
    return {c[0]: c[1:] for c in cells}


def test_one_column_counts_every_form() -> None:
    found = lines(DATA, "start")
    assert found["first"] == ["2023-05-04"] and found["last"] == ["2099-03-01"]
    assert "complete dates only" in found["range"][0]
    assert found["Day missing"] == ["1", "8.3"]
    assert found["Month missing"] == ["1", "8.3"]
    for text in ("2023-02-30", "12DEC2023", "UNK"):
        assert found[f"Not a valid date: {text}"] == ["1", "8.3"]
    one = ts.describe(DATA).frame.set_index("column").loc["start"]
    assert (one["n"], one["incomplete"], one["not_valid"]) == (12, 3, 3)
    assert "3 rows are not a valid date" in repr(ts.describe(DATA))


@pytest.mark.parametrize(
    ("text", "want"),
    [("2023", "2023-05-04"), ("2023-04", "2023-04"), ("1900", "1900"),
     ("--01-01", "2023-05-04")],
)  # fmt: skip
def test_an_incomplete_date_is_the_first_only_if_that_is_certain(
    text: str, want: str
) -> None:
    data = pd.DataFrame({"d": ["2023-05-04", "2024-01-15", text]})
    assert ts.describe(data).frame["first"].tolist() == [want]


def test_many_wrong_texts_are_added_up() -> None:
    wrong = [f"1{i}DEC2023" for i in range(8)]
    found = lines(pd.DataFrame({"d": ["2024-01-05"] * 9 + wrong}), "d")
    assert found["[3 more]"] == ["3", "17.6"]


def test_times_of_day() -> None:
    clock = [dt.time(8, 30), dt.time(23, 50), None, dt.time(0, 10)]
    for data in (pd.DataFrame({"t": clock}), pl.DataFrame({"t": clock})):
        frame = ts.describe(data).frame
        assert (frame["first"][0], frame["last"][0]) == ("00:10:00", "23:50:00")
    text = ts.describe(pd.DataFrame({"t": ["08:30", "T07:10", "11:00"]})).frame
    assert (text["first"][0], text["last"][0]) == ("T07:10", "11:00")
    titre = ts.describe(pd.DataFrame({"t": ["1:40", "1:80"]})).frame
    assert titre["type"][0] == "text"


@pytest.mark.parametrize("text", ["9999", "9999-12"])
def test_the_last_year_of_the_calendar(text: str) -> None:
    """9999 stands for "no end" in many files, and the program crashed."""
    for make in (pd.DataFrame, pl.DataFrame):
        found = ts.describe(make({"end": [text, "2001-02-03", "2003-05-06"] * 4}))
        assert [*found.frame["last"]] == [text]
