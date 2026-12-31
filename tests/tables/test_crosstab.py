"""``ts.crosstab``, also against the shift tables of the CDISC pilot study."""

from __future__ import annotations

import re
from functools import partial
from pathlib import Path
from typing import Any

import pandas as pd
import polars as pl
import pytest
from pilot import ARMS, pilot

import tabsummary as ts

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


def test_the_sum_stands_where_you_say() -> None:
    result = cross(
        highest="end", percent_of="start", total={"first column": "All"}, missing=False
    )
    assert [c.label for c in result._board.columns] == ["All", "L", "N", "H"] * 2
    assert rows(result) == [
        (0, "start", [""] * 8),
        (1, "L", ["1", "0", "1 (100)", "0", "0", "0", "0", "0"]),
        (1, "N", ["1", "0", "1 (100)", "0", "1", "1 (100)", "0", "0"]),
        (1, "H", ["0"] * 8),
    ]


def test_a_sum_that_is_its_own_100_percent_is_a_count() -> None:
    one = cross(highest="end", percent_of="end", total=True)
    assert one.cell("Total", "A | N") == "2"
    assert one.cell("N", "A | Total") == "1 (50.0)"
    both = cross(highest="end", percent_of="start", total=True).stats(["n", "%"])
    assert both.cell("Total", "A | N") == "2"
    assert rows(both)[2] == (2, "%", ["0", "100", "0", "0", "100", *["0"] * 5])


def test_a_first_row_of_sums_keeps_the_cumulative_counts() -> None:
    call = partial(cross, highest="end", missing=False)
    words = ["n", "cumulative n"]
    first = rows(call(total={"first row": "All"}).stats(words))
    last = rows(call(total={"last row": "All"}).stats(words))
    assert first[1:3] == last[-2:]
    assert first[3:] == last[1:-2]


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
    assert "Excluded: 2 subjects with missing values." in result.notes


def test_a_group_with_the_name_all_keeps_its_heading() -> None:
    result = cross(highest="end", missing=False, pool={"All": ["A", "B"]})
    above = [c.spanners for c in result._board.columns]
    assert above[-1] == ("All\nN = 5", "end, n (%)")
    assert cross(highest="end", by=None)._board.columns[0].spanners == ("end, n (%)",)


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
    assert board.columns[0].spanners == ("A\nN = 2", "Worst, n")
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
    rows = {"visit": [1, 2], "end": "!=H"}
    result = cross(where=rows, levels=levels, lowest="end")
    assert result.cell("Missing", "B | N") == "1 (33.3)"
    with pytest.raises(ts.InputError, match="the lowest value of 1 subject is not"):
        cross(where={"visit": [1, 2]}, levels=levels, lowest="end")
    one = LAB.assign(end=["N", "N", "X", "N", "N", "N"]).iloc[:4]
    assert (
        "Not shown: 1 subject with another value of end "
        "(X)." in cross(one, levels=levels).notes
    )


def test_the_notes_say_who_counts_and_what_100_percent_is() -> None:
    def notes(**options: Any) -> tuple[str, ...]:
        words = options.pop("words", "n (%)")
        table = cross(**options).stats(categories=words)
        return table.abbreviations(False).notes

    highest = "Each subject is counted once, at the highest value."
    assert notes(highest="end") == (
        highest,
        "Percentages are based on all subjects in the group.",
    )
    assert notes(highest="end", words="n") == (highest,)
    assert notes(lowest="end", within="visit", percent_of="known") == (
        "Each subject is counted once in each block, at the lowest value.",
        "Percentages are based on all subjects in the table with the same visit.",
    )
    # the label that you write, not the name of the column
    named = notes(within={"visit": "Study visit"}, percent_of="known")
    assert named[-1].endswith("with the same Study visit.")
    assert notes(highest="end", by=None, percent_of="start") == (
        highest,
        "Percentages are based on subjects with the same start.",
    )
    assert notes(highest="end", percent_of="row") == (
        highest,
        "Percentages are based on subjects with the same start.",
    )
    own = notes(highest="visit", columns={"end": "Highest value later"}, words="n")
    assert own == ("Each subject is counted once, at the highest value of visit.",)
    hidden = notes(highest="end", missing=False, words="n (ci)")
    assert hidden[2:] == (
        "Not shown: 2 subjects with missing values, included in the denominator.",
        "95% CI for percentages: Wilson.",
    )


def test_one_note_counts_the_rows_that_missing_false_leaves_out() -> None:
    """A row that is empty on both sides counts once."""
    data = pd.DataFrame({"a": ["x", "y", None, None], "b": ["u", None, None, "u"]})

    def last(**options: Any) -> str:
        table = ts.crosstab(data, "a", "b", missing=False, **options)
        return table.abbreviations(False).notes[-1]

    assert last(percent_of="known") == "Excluded: 3 subjects with missing values."
    assert last(percent_of="row") == "Excluded: 3 subjects with missing values."
    assert last() == (
        "Not shown: 3 subjects with missing values, included in the denominator."
    )
    one = ts.crosstab(data[:2], "a", "b", missing=False, percent_of="known")
    assert one.notes[-1] == "Excluded: 1 subject with missing values."
    # With its own level, the empty value counts
    named = {"a": {"x": "x", "y": "y", "None": None}}
    assert last(levels=named, percent_of="known").startswith("Excluded: 2 subjects")
    whole = ts.crosstab(data, "a", "b", percent_of="known")
    assert whole.notes == ("Percentages are based on all subjects in the table.",)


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
        ({}, "highest='end', choose one with where={'visit': '1'}, or show each "),
        ({}, "in a block of its own, within='visit'."),
        ({"highest": "end", "levels": None}, "It holds 'H', 'L', 'N'. Write"),
        ({"highest": "end", "levels": None}, "levels={'end': [...]}, the lowest first"),
        ({"highest": "start"}, "start stands in the rows"),
        ({"rows": "end"}, "name the same column"),
        ({"rows": None}, 'rows="before"'),
        ({"percent_of": "begin"}, "'begin' does not fit"),
        ({"percent_of": "column"}, "'end' (the same column)"),
        ({"place": "under"}, "place= must be one of"),
        ({"highest": "end", "total": "N"}, "'N' is a value of end too"),
        ({"highest": "end", "total": {"left": "N"}}, "total=: 'left' is not a place"),
        ({"highest": "end", "total": {"first column": "H"}}, "'H' is a value of end"),
        ({"highest": "end", "total": {"last row": 1}}, "the name of the sum as text"),
        ({"within": "start"}, "in rows= and in within="),
        ({"columns": "endd"}, "Did you mean 'end'"),
    ],
)
def test_wrong_calls_say_what_to_write(options: Any, text: str) -> None:
    with pytest.raises(ts.InputError, match=re.escape(text)):
        cross(**options).cell("N")


def test_the_message_keeps_the_blocks_you_have() -> None:
    lab = pd.concat([LAB.assign(test="ALT"), LAB.assign(test="K")])
    with pytest.raises(ts.InputError, match=re.escape("within=['test', 'visit']")):
        cross(lab, within="test").cell("N")
    labels = [r[1] for r in rows(cross(lab, within=["test", "visit"], levels=None))]
    assert labels.count("1") == labels.count("2") == 2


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


def test_100_percent_of_a_block_names_all_its_columns() -> None:
    data = pd.DataFrame(
        {
            "who": [1, 2, 3, 1, 2],
            "test": ["K"] * 5,
            "week": [1, 1, 1, 2, 2],
            "before": [0, 0, 1, 0, None],
            "now": [0, 1, 1, 1, 1],
        }
    )

    def table(base: Any) -> ts.Result:
        return ts.crosstab(
            data, rows="before", columns="now", id="who", within=["test", "week"],
            percent_of=base,
        )  # fmt: skip

    both = table(["test", "week"])
    found = both.numbers.query("statistic == 'percent'")
    week_2 = found[found["within"].str.contains("week = 2")]
    # Two subjects have a row in week 2, one of them without a value before
    assert {*week_2["out_of"]} == {2}
    assert "row for the same test and week" in both.gt().as_raw_html()
    with pytest.raises(ts.InputError, match=r"percent_of=\['test', 'week'\]"):
        table("test")


def test_no_note_says_what_100_percent_is_if_a_column_shows_its_number() -> None:
    based = "Percentages are based on"
    for total in ({"first column": "n"}, {"last column": "All"}, True):
        for base in ("row", "start"):
            found = cross(highest="end", percent_of=base, total=total)
            assert based not in str(found.notes), (total, base)
    whole = cross(highest="end", percent_of="known", total=True)
    assert based not in str(whole.notes)  # the sum of both is 100%
    half = cross(highest="end", percent_of="known", total={"last column": "All"})
    assert based in str(half.notes)
    # the sum of the rows is not 100% of these cells
    assert based in str(
        cross(highest="end", percent_of="row", total={"last row": "All"}).notes
    )
    assert based in str(
        cross(highest="end", percent_of="end", total={"last column": "All"}).notes
    )
    assert based in str(cross(highest="end", percent_of="group", total=True).notes)


# ---- do the rows and the columns belong together?

DATA = Path(__file__).resolve().parents[2] / "docs" / "examples" / "data"
BIRTHS = pd.read_csv(DATA / "births.csv")
NAMES = {"race": "Race", "low_weight": "Low birth weight"}


def births(**options: Any) -> ts.Result:
    ask = {"rows": "race", "columns": "low_weight", "labels": NAMES}
    return ts.crosstab(BIRTHS, **ask, **options)


def test_without_groups_the_p_value_is_a_line_below_the_table() -> None:
    counts = pd.crosstab(BIRTHS["race"], BIRTHS["low_weight"]).to_numpy()
    result = births().p_values("fisher")
    p = ts.stat.fisher(counts).p_value
    assert f"Race and Low birth weight: Fisher exact test, p = {p:.3f}." in result.notes
    assert [c.role for c in result._board.columns if c.role == "p"] == []
    test = result.tables["tests"]
    assert test["p_value"].tolist() == [p] and test["method"][0] == "Fisher exact test"
    chi = ts.stat.chi_square(counts).p_value
    said = f"Race and Low birth weight: chi-square test, p = {chi:.3f}."
    assert said in births().p_values().notes
    like = births().p_values(method="likelihood ratio").notes
    assert any("ikelihood ratio" in note for note in like)


def test_the_test_leaves_out_sums_and_empty_cells() -> None:
    data = BIRTHS.assign(race=BIRTHS["race"].where(BIRTHS.index > 9))
    ask = {"rows": "race", "columns": "low_weight"}
    want = ts.crosstab(data.dropna(subset="race"), **ask).p_values().tables["tests"]
    found = ts.crosstab(data, **ask, total=True).p_values().tables["tests"]
    assert found["p_value"].tolist() == want["p_value"].tolist()


def test_a_very_small_p_value_of_a_table() -> None:
    data = pd.DataFrame({"a": ["x"] * 50 + ["y"] * 50, "b": ["u"] * 50 + ["v"] * 50})
    notes = ts.crosstab(data, "a", "b").p_values().notes
    assert "a and b: chi-square test, p < 0.001." in notes


def test_the_warning_on_small_counts_stays() -> None:
    data = pd.DataFrame({"a": list("xxxyyy"), "b": list("uuvvvv")})
    notes = " ".join(ts.crosstab(data, "a", "b").p_values().notes)
    assert "expected count below 5" in notes


@pytest.mark.parametrize(
    ("tests", "options", "says"),
    [
        ("trend", {}, r"ts.summary\(data, 'race', by='low_weight'\)"),
        ("t test", {}, "'chi-square' or 'fisher'"),
        (None, {"strata": ["smokes"]}, "strata= does not work"),
        (None, {"stars": True}, "stars="),
        (None, {"place": "below"}, "place="),
    ],
)
def test_what_a_table_without_groups_cannot_test(tests, options, says) -> None:
    with pytest.raises(ts.InputError, match=says):
        births().p_values(tests, **options)


def test_the_same_categories_twice_need_a_named_test() -> None:
    pairs = pd.DataFrame({"before": list("LLNNHH"), "after": list("LNNHHL")})
    table = ts.crosstab(pairs, rows="before", columns="after")
    with pytest.raises(ts.InputError, match="bowker"):
        table.p_values()
    two = pairs[pairs["before"].isin(["L", "N"]) & pairs["after"].isin(["L", "N"])]
    with pytest.raises(ts.InputError, match="mcnemar"):
        ts.crosstab(two, rows="before", columns="after").p_values()
    assert "before and after: chi-square test" in " ".join(
        table.p_values("chi-square").notes
    )


def test_a_test_for_each_block_needs_where() -> None:
    with pytest.raises(ts.InputError, match="where="):
        births(within="smokes").p_values()


def test_two_columns_of_yes_and_no_are_two_questions() -> None:
    data = pd.DataFrame({"smokes": [*"yynnyynn"] * 5, "ill": [*"ynynyyyn"] * 5})
    table = ts.crosstab(data, rows="smokes", columns="ill").p_values()
    assert any("chi-square" in note for note in table.notes)


def test_a_shift_table_without_every_grade_at_baseline() -> None:
    data = pd.DataFrame({"before": [0, 0, 2, 2] * 5, "after": [0, 1, 2, 2] * 5})
    with pytest.raises(ts.InputError, match="have the same categories"):
        str(ts.crosstab(data, rows="before", columns="after").p_values())
