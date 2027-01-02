"""``ts.STATS`` and the other words of the package: never a text, so a text is yours.

All numbers are counted by hand from `PEOPLE` and `EVENTS` below.
"""

from __future__ import annotations

import ast
import copy
import inspect
import pickle
import subprocess
import sys
from itertools import pairwise
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from table_data import InputError, heading, labels, only_page, row

import tabsummary as ts
from tabsummary import _package_words as words

NAMES = [
    "ALPHABET", "EVENTS", "FREQUENCY", "N", "NON_MISSING", "ROW", "START",
    "STATS", "VARIABLES", "WITH_RECORD",
]  # fmt: skip
PEOPLE = pd.DataFrame({
    "id": [1, 2, 3, 4], "arm": ["A", "A", "B", "B"], "age": [50, 60, 70, 80],
    "sex": ["F", "M", "M", None],
})  # fmt: skip
EVENTS = pd.DataFrame({
    "id": [1, 1, 2, 3], "arm": ["A", "A", "A", "B"], "visit": ["1", "1", "1", "1"],
    "term": ["Ache", "Rash", "Rash", "Rash"],
})  # fmt: skip


def people(**more: Any) -> Any:
    return ts.table(PEOPLE, **{"id": "id", "columns": "arm", **more})


def events(**more: Any) -> Any:
    return ts.subject_data(PEOPLE, id="id", by="arm").table(EVENTS, **more)


def heads(table: Any) -> list[str]:
    return [heading(c)[-1] for c in only_page(table).columns]


def stops(call: Any) -> str:
    with pytest.raises(InputError) as found:
        str(call())
    return str(found.value)


# ---- the words themselves


@pytest.mark.parametrize("name", NAMES)
def test_a_word_is_an_object_of_its_own(name: str) -> None:
    word = getattr(ts, name)
    assert repr(word) == str(word) == f"{word}" == f"ts.{name}"
    assert not isinstance(word, str)
    assert word != name and word != f"ts.{name}"
    assert copy.copy(word) is word and copy.deepcopy([word])[0] is word
    assert pickle.loads(pickle.dumps(word)) is word
    assert {word: 1}[word] == 1
    assert name in ts.__all__
    assert [n for n in NAMES if getattr(ts, n) == word] == [name]


def test_each_word_can_be_imported() -> None:
    code = f"from tabsummary import {', '.join(NAMES)}; print(STATS, [ROW])"
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert done.stdout.strip() == "ts.STATS [ts.ROW]"


def test_an_editor_shows_what_each_word_means() -> None:
    """An editor shows the text that stands below the name in the file."""
    lines = ast.parse(Path(str(words.__file__)).read_text(encoding="utf-8")).body
    told = {
        one.target.id: after.value.value
        for one, after in pairwise(lines)
        if isinstance(one, ast.AnnAssign) and isinstance(one.target, ast.Name)
        and isinstance(after, ast.Expr) and isinstance(after.value, ast.Constant)
    }  # fmt: skip
    for name in NAMES:
        assert f"=ts.{name}" in told[name] or f"ts.{name}]" in told[name]
        assert name in str(getattr(ts, name).__doc__)
    both = inspect.getdoc(type(ts.STATS)) or ""
    assert "import tabsummary as ts" in both and "from tabsummary import" in both


def test_the_defaults_are_words() -> None:
    for call in (ts.table, ts.SubjectData.table, ts.plot.bars, ts.plot.radar):
        assert inspect.signature(call).parameters["percent_of"].default is ts.N


# ---- what each of them does


def test_statistics_beside_each_other() -> None:
    table = people(columns=["arm", ts.STATS]).add_summary("age", stats=["n", "mean"])
    assert heads(table) == ["n", "Mean", "n", "Mean"]
    assert row(only_page(table), "age") == ["2", "55.0", "2", "75.0"]
    assert heads(people(columns=ts.STATS).add_summary("age", stats=["n", "mean"])) == [
        "n", "Mean",
    ]  # fmt: skip


def test_variables_beside_each_other() -> None:
    table = ts.table(PEOPLE, id=ts.ROW, columns=ts.VARIABLES)
    assert heads(table.add_summary("age", "id", stats="mean")) == ["age", "id"]


def test_the_most_frequent_first() -> None:
    table = events().add_count("term", sort=ts.FREQUENCY)
    assert labels(only_page(table))[-2:] == ["Rash", "Ache"]


@pytest.mark.parametrize(
    ("word", "cells"),
    [(ts.N, ["1 (50.0)", "0"]), (ts.NON_MISSING, ["1 (50.0)", "0"]),
     (ts.ROW, ["1 (100)", "0 (0.0)"]), (ts.WITH_RECORD, ["1 (50.0)", "0"])],
)  # fmt: skip
def test_what_100_percent_is(word: Any, cells: list[str]) -> None:
    for table in (
        people(percent_of=word).add_count("sex"),
        people().add_count("sex", percent_of=word),
    ):
        assert row(only_page(table), "F")[0] == cells[0]


def test_each_row_of_the_data_is_a_subject() -> None:
    table = ts.table(PEOPLE, id=ts.ROW, columns="arm").add_count("sex")
    assert row(only_page(table), "M") == ["1 (50.0)", "1 (50.0)"]
    study = ts.subject_data(PEOPLE, id=ts.ROW, by="arm")
    assert str(study.table().add_count("sex")) == str(table)
    said = stops(lambda: study.table(EVENTS))
    assert "the subject data have id=ts.ROW" in said


def test_each_row_is_an_event() -> None:
    table = events().add_count("term", id=ts.ROW, data=EVENTS, label="Events")
    assert row(only_page(table), "Rash") == ["2 (66.7)", "1 (100)"]


def test_numbers_that_are_ready() -> None:
    assert ts.table(columns=ts.STATS) is not None
    assert "only columns=ts.STATS" in stops(lambda: ts.table(columns="arm"))


# ---- the old text


@pytest.mark.parametrize(
    ("call", "word"),
    [
        (lambda: people(columns=["arm", "statistics"]), "ts.STATS"),
        (lambda: people(columns="STATS"), "ts.STATS"),
        (lambda: people(columns=["arm", "ts.STATS"]), "ts.STATS"),
        (lambda: people(columns="variables"), "ts.VARIABLES"),
        (lambda: ts.table(columns="statistics"), "ts.STATS"),
        (lambda: people(percent_of="N"), "ts.N"),
        (lambda: people(percent_of="row"), "ts.ROW"),
        (lambda: people(percent_of="non-missing"), "ts.NON_MISSING"),
        (lambda: people(percent_of="with a record"), "ts.WITH_RECORD"),
        (lambda: people().add_count("sex", percent_of="N"), "ts.N"),
        (lambda: people().add_count("sex", percent_of="with_record"), "ts.WITH_RECORD"),
        (lambda: people().add_count("sex", sort="frequency"), "ts.FREQUENCY"),
        (lambda: people().add_count("sex", sort="subjects"), "ts.FREQUENCY"),
        (lambda: people(id="row"), "ts.ROW"),
        (lambda: ts.subject_data(PEOPLE, id="row"), "ts.ROW"),
        (lambda: events().add_count("term", id="row", data=EVENTS), "ts.ROW"),
    ],
)  # fmt: skip
def test_the_old_text_shows_the_new_word(call: Any, word: str) -> None:
    assert f"Did you mean {word}?" in stops(call)


def test_a_word_in_the_wrong_place() -> None:
    said = stops(lambda: people(percent_of=ts.STATS))
    assert "percent_of=: ts.STATS has no meaning here" in said
    assert "ts.N, ts.NON_MISSING, ts.WITH_RECORD, ts.ROW" in said
    for call in (
        lambda: people(columns=ts.ROW),
        lambda: people(id=ts.N),
        lambda: people().add_count("sex", sort=ts.ROW),
        lambda: people().add_count("sex", sort=ts.START),
        lambda: people().add_count("sex", percent_of=ts.FREQUENCY),
    ):
        assert "has no meaning here" in stops(call)
    assert "ts.STATS" in stops(lambda: people(sections=ts.STATS))


@pytest.mark.parametrize("old", ["events", "alphabet", "alphabetical"])
def test_an_old_text_in_sort_shows_the_word(old: str) -> None:
    """A label of the user wins."""
    for call in (
        lambda: events().add_count("term", sort=old),
        lambda: events().add_rate("term", count="events", time="age",
                                  time_unit="years", sort=old),
    ):  # fmt: skip
        word = "ts.EVENTS" if old == "events" else "ts.ALPHABET"
        assert f"Did you mean {word}?" in stops(call)
    swap = {"arm": {"B": old}}
    study = ts.subject_data(PEOPLE.replace(swap), id="id", by="arm")
    table = study.table(EVENTS.replace(swap).iloc[[0, 3]])
    assert labels(only_page(table.add_count("term")))[-2:] == ["Ache", "Rash"]
    made = table.add_count("term", sort=old)
    assert labels(only_page(made))[-2:] == ["Rash", "Ache"]


def test_a_word_twice() -> None:
    said = stops(lambda: people(columns=[ts.STATS, ts.STATS]))
    assert "ts.STATS is listed twice" in said


# ---- a variable of the data with such a name


def test_a_variable_with_the_name_of_a_word_is_the_variable() -> None:
    data = PEOPLE.rename(columns={"arm": "statistics"})
    table = ts.table(data, id="id", columns=["statistics", ts.STATS])
    made = table.add_summary("age", stats=["n", "mean"])
    assert row(only_page(made), "age") == ["2", "55.0", "2", "75.0"]
    data = PEOPLE.rename(columns={"arm": "variables"})
    made = ts.table(data, id="id", columns="variables").add_summary("age", stats="mean")
    assert row(only_page(made), "age") == ["55.0", "75.0"]


def test_a_variable_named_row_is_the_id() -> None:
    data = PEOPLE.assign(row=[1, 1, 2, 2]).drop(columns=["sex", "age", "id"])
    both = pd.concat([data, data])
    assert (
        only_page(ts.table(both, id="row", columns="arm").add_count("arm")) is not None
    )
    assert "N=1" in str(ts.table(both, id="row", columns="arm").add_count("arm"))
    assert "N=4" in str(ts.table(both, id=ts.ROW, columns="arm").add_count("arm"))


def test_a_variable_named_row_can_be_100_percent() -> None:
    data = PEOPLE.assign(row=["x", "x", "x", "y"])
    table = ts.table(data, id="id", columns=["arm", "row"], percent_of="row")
    assert "subjects with the same row" in str(table.add_count("sex"))


def test_a_treatment_named_frequency() -> None:
    data = EVENTS.assign(arm=EVENTS["arm"].replace({"B": "frequency"}))
    study = ts.subject_data(
        PEOPLE.assign(arm=["A", "A", "frequency", "frequency"]), id="id", by="arm"
    )
    table = study.table(data.iloc[[0, 3]]).add_count("term", sort="frequency")
    assert labels(only_page(table))[-2:] == ["Rash", "Ache"]
