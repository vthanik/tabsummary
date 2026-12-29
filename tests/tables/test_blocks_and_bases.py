"""What 100% is in a block, and which blocks print.

Every number is counted again with pandas.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

import tabular_summary as ts

TEN = pd.DataFrame({"id": range(1, 11), "arm": ["A"] * 6 + ["B"] * 4})
SHIFT = pd.DataFrame(
    {
        "id": range(1, 11),
        "base": ["G0"] * 5 + ["G1"] * 5,
        "to": ["G1"] * 2 + ["G0"] * 8,
        "test": ["K", "K", "K", "Na", "Na"] * 2,
    }
)


def ten(**more: Any) -> ts.SubjectData:
    return ts.subject_data(TEN, id="id", **more)


def share(rows: pd.DataFrame, of: pd.DataFrame) -> str:
    n, whole = rows["id"].nunique(), of["id"].nunique()
    if n == 0:
        return "0"
    return f"{n} (100)" if n == whole else f"{n} ({100 * n / whole:.1f})"


JOINED = {"base": {"Any": ["G0", "G1"], "G0": "G0"}}


@pytest.mark.parametrize("base", ["base", ["base"], ["base", "test"]])
def test_a_block_of_several_values_is_100_percent_as_a_whole(base: Any) -> None:
    """2 of 10 was 40.0: the base held only the values of the counted rows."""
    within = [base] if isinstance(base, str) else base
    table = ten().counts(
        SHIFT, flags={"To G1": {"to": "G1"}}, within=within, percent_of=base,
        levels={**JOINED, "test": {"Any test": ["K", "Na"]}},
    )  # fmt: skip
    row = "Any > To G1" if len(within) == 1 else "Any > Any test > To G1"
    assert table.cell(row, "All") == share(SHIFT[SHIFT["to"] == "G1"], SHIFT)
    assert table.cell(row, "All") == "2 (20.0)"


def test_the_same_with_a_column_of_rows_and_with_groups() -> None:
    table = ten(by="arm").counts(
        SHIFT, "to", within="base", percent_of="base", levels=JOINED
    )
    rows = SHIFT.merge(TEN)
    for arm, own in rows.groupby("arm"):
        for to, some in own.groupby("to"):
            assert table.cell(f"Any > {to}", str(arm)) == share(some, own)
    first = rows[(rows["base"] == "G0") & (rows["arm"] == "A")]
    assert table.cell("G0 > G1", "A") == share(first[first["to"] == "G1"], first)


def test_a_line_that_joins_values_is_the_base_of_the_lines_below_it() -> None:
    """The same defect without ``within=``: the outer column joins two values."""
    table = ten().counts(SHIFT, ["base", "to"], percent_of="base", levels=JOINED)
    assert table.cell("Any > G1", "All") == "2 (20.0)"
    assert table.cell("G0 > G1", "All") == "2 (40.0)"


def test_the_base_of_two_columns_when_one_makes_the_block() -> None:
    table = ten().counts(
        SHIFT, "to", within="base", percent_of=["base", "test"], levels=JOINED,
        where={"test": "K"},
    )  # fmt: skip
    k = SHIFT[SHIFT["test"] == "K"]
    assert table.cell("Any > G1", "All") == share(k[k["to"] == "G1"], k)


# ---- which blocks print

VISITS = pd.DataFrame(
    {
        "id": [1, 2, 1, 2],
        "visit": ["Base", "Base", "Day 1", "Day 1"],
        "time": ["pre", "pre", "1 h", "1 h"],
        "what": "x",
    }
)


def test_two_columns_make_only_the_blocks_that_the_data_have() -> None:
    """With a column of the subjects, "Base, 1 h" was printed too."""
    two = pd.DataFrame({"id": [1, 2, 3], "arm": ["P", "H", "L"]})
    subjects = ts.subject_data(two, id="id")
    table = subjects.counts(VISITS, "what", within=["visit", "time", "arm"])
    names = [row.block for row in table._board.rows if row.kind == "block"]
    found = {tuple(x.split(", ")[:2]) for x in names}
    assert found == {("visit = Base", "time = pre"), ("visit = Day 1", "time = 1 h")}
    # A group without a row in a real block still has its N
    assert any("arm = L" in name for name in names)


# ---- crosstab

TESTS = pd.DataFrame(
    {
        "id": [1, 2, 1, 2],
        "test": ["a"] * 4,
        "visit": ["w1", "w1", "w2", "w2"],
        "before": ["L", "H", "L", "H"],
        "after": ["H", "H", "L", "H"],
    }
)


def cross(**more: Any) -> ts.Result:
    return ts.crosstab(TESTS, rows="before", columns="after", id="id", **more)


@pytest.mark.parametrize("both", [["test", "visit"], ["visit", "test"]])
def test_a_step_after_a_table_of_two_columns_in_percent_of(both: list[str]) -> None:
    table = cross(within=["test", "visit"], percent_of=both)
    later = table.precision(percent=".0f")
    assert str(later.precision(percent=".1f")) == str(table)
    assert later.cell("a > w1 > H", "All | H") == "1 (50)"


def test_the_note_of_known_names_the_block() -> None:
    table = cross(within=["test", "visit"], percent_of="known")
    assert (
        "Percentages are based on all subjects in the table with the same test and "
        "visit." in table.notes
    )
    assert "Percentages are based on all subjects in the table." in (
        cross(where={"visit": "w1"}, percent_of="known").notes
    )
