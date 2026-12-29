"""``ts.crosstab``, also against the shift tables of the CDISC pilot study."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd
import polars as pl
import pytest
from pilot import ARMS, pilot

import tabular_summary as ts

LAB = pd.DataFrame(
    {
        "who": [1, 2, 3, 4, 4, 5],
        "arm": list("AABBBB"),
        "start": ["L", "N", "N", None, None, "N"],
        "end": ["N", "N", "L", "N", "H", None],
        "visit": [1, 1, 1, 1, 2, 1],
    }
)
ORDER = {"start": ["L", "N", "H"], "end": ["L", "N", "H"]}


def cross(data: Any = LAB, **options: Any) -> ts.Result:
    usual = {"rows": "start", "columns": "end", "id": "who", "by": "arm"}
    return ts.crosstab(data, **(usual | {"levels": ORDER} | options))


def rows(result: ts.Result) -> list[tuple[int, str, list[str]]]:
    board = result._board
    return [
        (r.indent, r.label, [r.cells.get(c.key, "") for c in board.columns])
        for r in board.rows
    ]


def test_each_subject_once_at_the_worst_value() -> None:
    result = cross(highest="end", total=True).stats("n")
    labels = [c.label for c in result._board.columns]
    assert labels == ["L", "N", "H", "Missing", "Total"] * 2
    assert rows(result) == [
        (0, "start", [""] * 10),
        (1, "L", ["0", "1", "0", "0", "1", "0", "0", "0", "0", "0"]),
        (1, "N", ["0", "1", "0", "0", "1", "1", "0", "0", "1", "2"]),
        (1, "H", ["0"] * 10),
        (1, "Missing", ["0", "0", "0", "0", "0", "0", "0", "1", "0", "1"]),
        (1, "Total", ["0", "2", "0", "0", "2", "1", "0", "1", "1", "3"]),
    ]


def test_a_mean_does_not_fit_a_table_of_counts() -> None:
    with pytest.warns(ts.SummaryWarning, match="has no columns of numbers"):
        cross(highest="end").stats("mean")


def test_the_lowest_value() -> None:
    result = cross(lowest="end").stats("n")
    assert result.cell("Missing", "B | N") == "1"
    assert result.cell("Missing", "B | H") == "0"


@pytest.mark.parametrize(
    ("base", "want"),
    [
        ("group", "1 (33.3)"),
        ("known", "1 (33.3)"),
        ("start", "1 (50.0)"),
        ("row", "1 (50.0)"),
        ("end", "1 (100)"),
    ],
)
def test_what_100_percent_is(base: str, want: str) -> None:
    assert cross(highest="end", percent_of=base).cell("N", "B | L") == want


def test_everybody_counts_in_the_group_but_only_the_known_in_the_table() -> None:
    options = {"highest": "end", "missing": False}
    assert cross(**options).cell("N", "B | L") == "1 (33.3)"
    result = cross(percent_of="known", **options)
    assert result.cell("N", "B | L") == "1 (100)"
    assert "start: 1 row without a value." in result.notes


def test_a_group_with_the_name_all_keeps_its_heading() -> None:
    result = cross(highest="end", missing=False, pool={"All": ["A", "B"]})
    above = [c.spanners for c in result._board.columns]
    assert above[-1] == ("All\nN = 5", "end")
    assert cross(highest="end", by=None)._board.columns[0].spanners == ("end",)


def test_groups_below_each_other() -> None:
    got = rows(cross(highest="end", missing=False, place="below").stats("n"))
    assert got == [
        (0, "start", ["", "", ""]),
        (1, "A (N = 2)", ["", "", ""]),
        (2, "L", ["0", "1", "0"]),
        (2, "N", ["0", "1", "0"]),
        (2, "H", ["0", "0", "0"]),
        (1, "B (N = 3)", ["", "", ""]),
        (2, "L", ["0", "0", "0"]),
        (2, "N", ["1", "0", "0"]),
        (2, "H", ["0", "0", "0"]),
    ]


def test_own_names_blocks_and_polars() -> None:
    both = pd.concat([LAB.assign(test="K"), LAB.assign(test="ALT", end="H")])
    result = cross(
        pl.from_pandas(both), rows={"start": "At the start"}, columns={"end": "Worst"},
        within="test", highest="end",
    ).stats("n")  # fmt: skip
    board = result._board
    assert board.stub == "At the start"
    assert board.columns[0].spanners == ("A\nN = 2", "Worst")
    assert result.cell("ALT > N", "A | H") == "1"
    assert result.cell("K > N", "A | H") == "0"


def test_a_crossover_has_a_worst_value_in_each_group() -> None:
    data = pd.DataFrame(
        {"who": [1, 1, 1, 1], "arm": list("AABB"), "start": ["N"] * 4,
         "end": ["H", "N", "N", "L"]}
    )  # fmt: skip
    result = cross(data, highest="end").stats("n")
    assert (result.cell("N", "A | H"), result.cell("N", "B | N")) == ("1", "1")


def test_values_that_are_not_shown_are_told() -> None:
    levels = {"start": ["L", "N"], "end": ["L", "N"]}
    result = cross(where={"visit": [1, 2]}, levels=levels, lowest="end")
    assert result.cell("Missing", "B | N") == "1 (33.3)"
    one = LAB.assign(end=["N", "N", "X", "N", "N", "N"]).iloc[:4]
    assert "end: 1 row not shown (X)." in cross(one, levels=levels).notes


def test_the_notes_say_who_counts_and_what_100_percent_is() -> None:
    def notes(**options: Any) -> tuple[str, ...]:
        words = options.pop("words", "n (%)")
        return cross(**options).stats(categories=words).notes

    highest = "Each subject counts once, at the highest value."
    assert notes(highest="end") == (highest, "100% is all subjects of the group.")
    assert notes(highest="end", words="n") == (highest,)
    assert notes(lowest="end", within="visit", percent_of="known") == (
        "Each subject counts once in a block, at the lowest value.",
        "100% is all subjects in the table.",
    )
    assert notes(highest="end", by=None, percent_of="start") == (
        highest,
        "100% is everybody with the same start.",
    )
    assert notes(highest="end", percent_of="row") == (
        highest,
        "100% is everybody with the same start.",
    )
    own = notes(highest="visit", columns={"end": "Highest value later"}, words="n")
    assert own == ("Each subject counts once, at the highest value of visit.",)
    hidden = notes(highest="end", missing=False, words="n (ci)")
    assert hidden[2:] == (
        "start: 1 row without a value.",
        "end: 1 row without a value.",
        "95% CI of a percent: Wilson.",
    )


def test_levels_that_never_occur_warn() -> None:
    with pytest.warns(ts.SummaryWarning, match="end holds none of the values"):
        cross(highest="end", levels={"end": ["LOW", "HIGH"]})


def test_no_rows_and_one_row() -> None:
    assert (
        cross(LAB.iloc[:0], levels={"arm": ["A", "B"]}).frame["label"][0] == "No values"
    )
    assert cross(LAB.iloc[:1], levels=None).cell("L", "A | N") == "1 (100)"


@pytest.mark.parametrize(
    ("options", "text"),
    [
        ({}, "Subject '4' has 2 rows"),
        ({}, "highest='end', or choose one with where={'visit': '2'}"),
        ({"highest": "end", "levels": None}, "It holds 'H', 'L', 'N'. Write"),
        ({"highest": "end", "levels": None}, "levels={'end': [...]}, the lowest first"),
        ({"highest": "start"}, "start stands in the rows"),
        ({"rows": "end"}, "name the same column"),
        ({"rows": None}, 'rows="before"'),
        ({"percent_of": "begin"}, "'begin' does not fit"),
        ({"percent_of": "column"}, "'end' (the same column)"),
        ({"place": "under"}, "place= must be one of"),
        ({"highest": "end", "total": "N"}, "'N' is a value of end too"),
        ({"within": "start"}, "in rows= and in within="),
        ({"columns": "endd"}, "Did you mean 'end'"),
    ],
)
def test_wrong_calls_say_what_to_write(options: Any, text: str) -> None:
    with pytest.raises(ts.InputError, match=re.escape(text)):
        cross(**options).cell("N")


def test_two_starts_of_one_subject_stop() -> None:
    lab = LAB.assign(end="N")
    lab.loc[4, "start"] = "H"
    with pytest.raises(ts.InputError, match=r"several start \(H, empty\)"):
        cross(lab, highest="end").cell("N")


# ---- the CDISC pilot study


def shift(within: Any, **options: Any) -> ts.Result:
    lab = pilot("adlbc")
    subjects = ts.subject_data(
        pilot("adsl"), id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}
    )
    order = {"Normal": "N", "High": "H"}
    return subjects.crosstab(
        lab, rows="BNRIND", columns="ANRIND", within=within, percent_of="BNRIND",
        levels={"BNRIND": order, "ANRIND": order}, total=True, **options,
    ).precision(percent=".0f")  # fmt: skip


def cells(result: ts.Result, where: str) -> list[list[str]]:
    """Normal and High at the start, for each group; as the report has it."""
    out = []
    for level in ("Total", "Normal", "High"):
        columns = [(arm, start) for arm in ARMS for start in ("Normal", "High")]
        out.append(
            [result.cell(f"{where} > {b}", f"{arm} | {level}") for arm, b in columns]
        )
    return [[x.split()[0] for x in out[0]], *out[1:]]


def test_shift_at_a_visit_as_in_the_report() -> None:
    result = shift(["PARAMCD", "AVISITN"], where={"PARAMCD": "ALT", "AVISITN": [4, 12]})
    # Table 14-6.04, alanine aminotransferase, week 4 and week 12
    assert cells(result, "ALT > 4") == [
        ["77", "2", "69", "1", "72", "0"],
        ["77 (100)", "1 (50)", "69 (100)", "0", "72 (100)", "0"],
        ["0", "1 (50)", "0", "1 (100)", "0", "0"],
    ]
    assert cells(result, "ALT > 12") == [
        ["66", "1", "49", "1", "50", "0"],
        ["65 (98)", "1 (100)", "48 (98)", "1 (100)", "49 (98)", "0"],
        ["1 (2)", "0", "1 (2)", "0", "1 (2)", "0"],
    ]


def test_shift_to_the_worst_value_as_in_the_report() -> None:
    result = shift(
        "PARAMCD", highest="ANRIND",
        where={"PARAMCD": ["ALT", "ALP", "AST", "CK"], "AVISITN": ">0, <=24"},
    )  # fmt: skip
    # Table 14-6.05, with the CMH test inside each start
    assert cells(result, "CK") == [
        ["84", "0", "79", "1", "77", "3"],
        ["77 (92)", "0", "74 (94)", "1 (100)", "72 (94)", "1 (33)"],
        ["7 (8)", "0", "5 (6)", "0", "5 (6)", "2 (67)"],
    ]
    tested = result.p_values(strata=["BNRIND"])
    column = tested._board.columns[-1].key
    found = {r.label: r.cells[column] for r in tested._board.rows if column in r.cells}
    assert sorted(found.values()) == ["0.611", "0.770", "0.811", "0.828"]
