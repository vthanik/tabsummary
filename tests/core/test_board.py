"""Cells and raw numbers, before they are a table."""

import datetime as dt
import math

import numpy as np
import pytest
from make import PEOPLE

import tabular_summary as ts
from tabular_summary import InputError
from tabular_summary._board import Board, Have, RowsBehind, columns_for
from tabular_summary._data import Data
from tabular_summary._groups import People
from tabular_summary._print import Places
from tabular_summary._steps import Look
from tabular_summary._words import read

BEHIND = RowsBehind(Data(PEOPLE), np.ones(8, bool), {"block": "First"})


def write(text, values=None, look=None, **have):
    board = Board(look or Look())
    cell = board.write(
        read(text, "percent"), Have(values or {}, **have), BEHIND, table="test"
    )
    return cell, board.numbers


def share(n, of):
    values = {"n": n, "N": of, "percent": 100 * n / of if of else None}
    return {"values": values | {"percent ci": (1.0, 2.0)}, "count": n, "out_of": of}


@pytest.mark.parametrize(
    ("text", "n", "of", "want"),
    [
        ("n (%)", 3, 86, "3 (3.5)"),
        ("n (%)", 0, 86, "0"),
        ("n (%)", 0, 0, "0"),
        ("n/N (%)", 0, 34, "0/34"),
        ("% (n/N)", 0, 34, "0 (0/34)"),
        ("n (ci)", 0, 34, "0 (1.0, 2.0)"),
        ("n", 0, 34, "0"),
        ("n (%)", 34, 34, "34 (100)"),
    ],
)
def test_a_share(text, n, of, want):
    assert write(text, **share(n, of))[0] == want


@pytest.mark.parametrize(
    ("text", "values", "want"),
    [
        ("mean (sd)", {"mean": 5.0, "sd": None}, "5.0 (NE)"),
        ("mean (sd)", {"mean": None, "sd": math.nan}, "NE"),
        ("min, max", {"min": dt.date(2024, 1, 2)}, "2024-01-02, NE"),
        ("mean", {"mean": math.inf}, "∞"),
        ("mean", {"mean": -math.inf}, "-∞"),
        ("mean", {"mean": "own text"}, "own text"),
        ("mean (ci)", {"mean": 5.0, "mean ci": (4.0, math.inf)}, "5.0 (4.0, ∞)"),
        ("mean (ci)", {"mean": 5.0, "mean ci": (None, None)}, "5.0 (NE)"),
        ("mean (ci)", {"mean": 5.0, "mean ci": (4.0, None)}, "5.0 (4.0, NE)"),
        (
            "mean (low to high)",
            {"mean": 5.0, "mean ci": (4.0, 6.0)},
            "5.0 (4.0 to 6.0)",
        ),
        ("mean (low to high)", {"mean": 5.0}, "5.0 (NE to NE)"),
        ("p", {"p": 0.00001}, "<0.001"),
        ("n", {"n": 12.0}, "12"),
    ],
)
def test_a_cell(text, values, want):
    assert write(text, values)[0] == want


def test_a_sign_behind_a_number():
    cell, _ = write("min, max", {"min": 1, "max": 9}, marks={"max": "+"})
    assert cell == "1, 9+"


def test_every_number_is_kept_with_its_method():
    _, numbers = write(
        "mean (ci)", {"mean": 1.25, "mean ci": (1.0, 1.5)}, places=Places(1, 2),
        methods={"mean ci": "t interval"}, confidence=0.95,
    )  # fmt: skip
    assert [(n["statistic"], n["value"], n["text"], n["method"]) for n in numbers] == [
        ("mean", 1.25, "1.25", None),
        ("mean ci low", 1.0, "1.00, 1.50", "t interval"),
        ("mean ci high", 1.5, "1.00, 1.50", "t interval"),
    ]
    assert [n["confidence"] for n in numbers] == [None, 0.95, 0.95]


def test_one_limit_keeps_one_number():
    _, numbers = write("low", {"percent ci": (1.0, 1.5)})
    assert [n["statistic"] for n in numbers] == ["percent ci low"]


def test_an_own_function_without_numbers_stops():
    board = Board(Look())
    with pytest.raises(InputError, match="needs a column of numbers, and sex is none"):
        board.write(read(len), Have({}), BEHIND, table="test", column="sex")


def test_a_note_stands_once():
    board = Board(Look())
    board.note("one")
    board.note("two")
    board.note("one")
    assert board.notes == ["one", "two"]


def test_what_the_rows_behind_have_in_common():
    sexes = PEOPLE["sex"].to_numpy()
    women = RowsBehind(Data(PEOPLE), sexes == "F", {"block": "First"})
    assert women.holds("sex", "F")
    assert not women.holds("sex", "M")
    assert not women.holds("arm", "A")  # both arms
    assert not women.holds("none", "A")
    assert women.holds("block", "First")
    assert (
        not women.holds("grade", "low") or PEOPLE["grade"][sexes == "F"].nunique() == 1
    )


def test_columns_with_and_without_groups():
    alone = People(Data(PEOPLE)).groups
    assert [(c.label, c.spanners) for c in columns_for(alone, {"All": 8})] == [
        ("All", ())
    ]
    inner = columns_for(alone, {"All": 8}, [("n", "n")])
    assert [(c.key, c.spanners) for c in inner] == [("All | n", ())]
    arms = People(Data(PEOPLE), by="arm").groups
    inner = columns_for(arms, {"A": 4, "B": 4}, [("n", "n"), ("x", "X")])
    assert [(c.key, c.label, c.spanners) for c in inner][:2] == [
        ("A | n", "n", ("A\nN = 4",)), ("A | x", "X", ("A\nN = 4",)),
    ]  # fmt: skip


def test_decimals_from_a_column_that_is_empty_or_absent():
    lab = PEOPLE.assign(digits=[1.0] * 4 + [None] * 4)
    found = ts.summary(lab, "weight", by="arm", within="arm").stats("mean")
    said = found.precision(data="digits")
    assert said.cell("A > Mean", "A") == "69.46"
    assert said.cell("B > Mean", "B") == found.cell("B > Mean", "B")
