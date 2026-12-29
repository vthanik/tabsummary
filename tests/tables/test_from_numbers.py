"""``ts.from_numbers``: finished numbers go into a table, and nothing is calculated."""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
import pytest
from reference import text

import tabular_summary as ts

QUARTILES = pd.DataFrame(
    {
        "quartile": ["Q1", "Median", "Q3"] * 2,
        "arm": ["Drug"] * 3 + ["Placebo"] * 3,
        "estimate": [4.1, 9.8, 17.2, 2.9, 6.4, 11.8],
        "low": [3.2, 8.1, 14.0, 2.2, 5.1, 9.9],
        "high": [5.3, 11.6, 21.5, 3.6, 7.9, 14.4],
    }
)
CELL = "{estimate:.2f} ({low:.2f}, {high:.2f})"
MODEL = pd.DataFrame(
    {"name": ["Age", "Sex"], "or": [1.2345, 0.8], "p": [0.0002, 0.31], "n": [90, 91]}
)


def quartiles(data: Any = QUARTILES, **more: Any) -> ts.Result:
    said = {"rows": ["quartile"], "columns": ["arm"]} | more
    return ts.from_numbers(data, **said)


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_the_table_of_the_plan(engine: str) -> None:
    data = QUARTILES if engine == "pandas" else pl.from_pandas(QUARTILES)
    table = quartiles(data).stats(CELL)
    assert text(table) == [
        ["Q1", "4.10 (3.20, 5.30)", "2.90 (2.20, 3.60)"],
        ["Median", "9.80 (8.10, 11.60)", "6.40 (5.10, 7.90)"],
        ["Q3", "17.20 (14.00, 21.50)", "11.80 (9.90, 14.40)"],
    ]
    assert [c.label for c in table._board.columns] == ["Drug", "Placebo"]
    assert type(table.numbers) is type(data)
    assert len(table.numbers) == 18
    assert len(table.rows_behind("Q3", "Drug")) == 1
    assert type(table.gt()).__name__ == "GT"
    assert table.notes == ("Abbreviations: Q1, first quartile; Q3, third quartile.",)


def test_without_columns_every_text_is_one() -> None:
    table = ts.from_numbers(MODEL, rows="name")
    assert text(table) == [
        ["Age", "1.23", "<0.001", "90"],
        ["Sex", "0.80", "0.310", "91"],
    ]
    chosen = table.stats(["Odds ratio: {or:.1f}", "p"])
    assert [c.label for c in chosen._board.columns] == ["Odds ratio", "p"]
    assert text(chosen)[0] == ["Age", "1.2", "<0.001"]


def test_several_lines_in_each_row() -> None:
    table = quartiles().stats(["Hours: {estimate}", "{low} to {high}"])
    assert text(table)[:3] == [
        ["Q1", "", ""], ["  Hours", "4.1", "2.9"],
        ["  low to high", "3.2 to 5.3", "2.2 to 3.6"],
    ]  # fmt: skip
    assert table.cell("Q3 > Hours", "Placebo") == "11.8"


def test_columns_above_and_rows_inside() -> None:
    two = pd.concat(
        [
            QUARTILES.assign(test="ALT", visit="W1"),
            QUARTILES.assign(test="AST", visit="W1"),
            QUARTILES.assign(test="AST", visit="W2", estimate=1000.5),
        ]
    )
    table = quartiles(two, rows=["test", "quartile"], columns=["visit", "arm"])
    table = table.stats("{estimate}")
    assert [c.spanners for c in table._board.columns] == [("W1",)] * 2 + [("W2",)] * 2
    assert text(table)[0] == ["ALT", "", "", "", ""]
    assert text(table)[1] == ["  Q1", "4.1", "2.9", "", ""]
    assert text(table)[5] == ["  Q1", "4.1", "2.9", "1000.5", "1000.5"]
    same = quartiles(two, within="test", columns=["visit", "arm"]).stats("{estimate}")
    assert text(same) == text(table)
    one = table.precision({"test": {"ALT": ".2f"}})
    assert text(one)[1][1] == "4.10"
    assert text(one)[5][1] == "4.1"
    few = two[~((two["test"] == "ALT") & (two["quartile"] == "Q1"))]
    few = few[~((few["visit"] == "W2") & (few["arm"] == "Drug"))]
    table = quartiles(few, rows=["test", "quartile"], columns=["visit", "arm"])
    assert [c.key for c in table._board.columns] == [
        "W1 | Drug", "W1 | Placebo", "W2 | Placebo",
    ]  # fmt: skip
    rows = [r[0] for r in text(table.stats("{estimate}"))]
    assert rows == ["ALT", "  Median", "  Q3", "AST", "  Median", "  Q3", "  Q1"]
    with pytest.raises(ts.InputError, match=r"3 rows .*Q1, Drug.* test and visit tell"):
        quartiles(two)


def test_order_and_names() -> None:
    levels = {"arm": {"Control": "Placebo", "New": "Drug"}, "quartile": ["Median"]}
    table = quartiles(levels=levels, labels={"low": "Lower"})
    assert [c.label for c in table._board.columns] == ["Control", "New"]
    assert [r[0] for r in text(table)] == ["Median", "  estimate", "  Lower", "  high"]
    assert table.notes == ("Excluded: 4 rows with another value of quartile.",)


def test_what_is_not_there() -> None:
    data = QUARTILES.copy()
    data.loc[2, "high"] = None
    data.loc[0, ["estimate", "low", "high"]] = None
    data = data.drop(index=4)
    found = {r[0]: r[1:] for r in text(quartiles(data).stats(CELL))}
    assert found["Q1"][0] == "NE"
    assert found["Q3"][0] == "17.20 (14.00, NE)"
    assert found["Median"][1] == ""  # no row in the data: the cell is empty
    again = quartiles(data).stats(CELL, no_value="-")
    assert text(again)[0][1] == "-"


def test_digits() -> None:
    table = quartiles().stats("{estimate} [{low:.0f}]")
    assert table.precision(".2f").cell("Q1", "Drug") == "4.10 [3]"
    assert table.precision({"estimate": ".3f"}).cell("Q1", "Drug") == "4.100 [3]"
    assert table.precision(estimate="data+1").cell("Q1", "Drug") == "4.10 [3]"
    with pytest.raises(ts.InputError, match=r"low is fixed at \.0f"):
        table.precision(low=".1f")
    exact = QUARTILES.assign(estimate=QUARTILES["estimate"] / 7)
    assert quartiles(exact).stats("{estimate}").cell("Q1", "Drug") == "0.59"


PK = pd.DataFrame(
    [["Cmax", "Low", 24, 41.2, 28.4, None], ["Cmax", "High", 23, 83.9, 31.0, None],
     ["tmax", "Low", 24, None, None, 2.0], ["tmax", "High", 23, None, None, 2.5]],
    columns=["Parameter", "arm", "n", "mean", "cv", "median"],
)  # fmt: skip
MEANS = ["n: {n}", "Geometric mean (CV%): {mean:.1f} ({cv:.1f})"]


def test_other_cells_for_one_row() -> None:
    table = ts.from_numbers(PK, rows="Parameter", columns="arm").stats(MEANS)
    wanted = [
        ["Cmax", "", ""], ["  n", "24", "23"],
        ["  Geometric mean (CV%)", "41.2 (28.4)", "83.9 (31.0)"],
        ["tmax", "", ""], ["  n", "24", "23"], ["  Median", "2.0", "2.5"],
    ]  # fmt: skip
    own = {"Parameter": {"tmax": ["n: {n}", "Median: {median:.1f}"]}}
    assert text(table.stats(own)) == wanted
    # the last step wins, and it changes only what it names
    with pytest.warns(ts.SummaryWarning, match="comes after one for single columns"):
        again = table.stats(own).stats(MEANS)
    assert text(again) == text(table)
    # one cell for the whole table stands in the row, whatever its name
    whole = ts.from_numbers(PK, rows="Parameter", columns="arm").stats("Number: {n}")
    assert text(whole) == [["Cmax", "24", "23"], ["tmax", "24", "23"]]
    # one cell with a name of its own keeps the name, one without stands in the row
    one = table.stats({"Parameter": {"tmax": "Median: {median:.1f}"}})
    assert text(one)[3:] == [["tmax", "", ""], ["  Median", "2.0", "2.5"]]
    one = table.stats({"Parameter": {"tmax": "{median:.1f}"}})
    assert text(one)[3:] == [["tmax", "2.0", "2.5"]]
    # the levels above the rows work too
    inside = pd.concat([PK.assign(day="Day 1"), PK.assign(day="Day 2")])
    inside = ts.from_numbers(inside, rows="Parameter", columns="arm", within="day")
    table = inside.stats("{median}")
    table = table.stats({"day": {"Day 2": {"Parameter": {"tmax": "{median:.2f}"}}}})
    assert text(table)[-1] == ["  tmax", "2.00", "2.50"]


def test_other_cells_without_groups() -> None:
    low = PK[PK["arm"] == "Low"]
    table = ts.from_numbers(low, rows="Parameter").stats(MEANS)
    table = table.stats({"Parameter": {"tmax": ["n: {n}", "Median: {median:.1f}"]}})
    assert [c.label for c in table._board.columns] == [
        "n", "Geometric mean (CV%)", "Median",
    ]  # fmt: skip
    assert text(table) == [["Cmax", "24", "41.2 (28.4)", ""], ["tmax", "24", "", "2.0"]]


def test_two_columns_with_the_same_name() -> None:
    table = ts.from_numbers(MODEL, rows="name").stats(["{or:.1f}", "{or:.2f}"])
    assert [c.label for c in table._board.columns] == ["or", "or"]
    assert text(table)[1] == ["Sex", "0.8", "0.80"]


def test_digits_beside_a_cell_of_its_own() -> None:
    table = ts.from_numbers(PK, rows="Parameter", columns="arm").stats("{n:.1f}")
    table = table.stats({"Parameter": {"tmax": "{median} of {n}"}})
    assert table.precision(n=".2f").cell("tmax", "High") == "2.5 of 23.00"
    assert table.precision(n=".2f").cell("Cmax", "High") == "23.0"
    fixed = table.stats({"Parameter": {"tmax": "{n:.0f}"}})
    with pytest.raises(ts.InputError, match=r"n is fixed at \.[01]f"):
        fixed.precision(n=".2f")


def test_somebody_without_a_percent() -> None:
    data = pd.DataFrame({"row": ["a", "b"], "n": [1, 2], "percent": [0.0, None]})
    table = ts.from_numbers(data, rows="row").stats("{n} ({percent:.1f})")
    assert [r[1] for r in text(table)] == ["1 (0.0)", "2 (NE)"]


SETS = pd.DataFrame(
    [["Safety", None, "Drug", 96], ["Safety", None, "Placebo", 88],
     ["Safety", "Not treated", "Drug", 2], ["Safety", "Not treated", "Placebo", 0],
     ["Per protocol", None, "Drug", 84], ["Per protocol", None, "Placebo", 79]],
    columns=["set", "why", "arm", "n"],
)  # fmt: skip
SETS["percent"] = 100 * SETS["n"] / SETS["arm"].map({"Drug": 98, "Placebo": 90})
SHARES = "{n} ({percent:.1f})"


@pytest.mark.parametrize("empty", [None, ""])
def test_rows_below_a_row_with_numbers(empty: Any) -> None:
    data = SETS.assign(why=SETS["why"].where(SETS["why"].notna(), empty))
    table = ts.from_numbers(data, rows=["set", "why"], columns="arm").stats(SHARES)
    assert text(table) == [
        ["Safety", "96 (98.0)", "88 (97.8)"],
        ["  Not treated", "2 (2.0)", "0"],
        ["Per protocol", "84 (85.7)", "79 (87.8)"],
    ]
    assert not table.notes
    assert table.rows_behind("Safety", "Drug")["n"].tolist() == [96]
    lines = table.stats(["n: {n}", "%: {percent:.0f}"])
    assert [r[0] for r in text(lines)][:6] == [
        "Safety", "  n", "  %", "  Not treated", "    n", "    %",
    ]  # fmt: skip


def test_an_empty_name_in_the_middle_is_left_out() -> None:
    data = pd.DataFrame(
        {
            "a": ["A", "A", "A", None],
            "b": [None, None, "B", "B"],
            "c": [None, "C", None, "C"],
            "n": [9, 5, 7, 6],
        }
    )
    table = ts.from_numbers(data, rows=["a", "b", "c"]).stats("{n}")
    assert text(table) == [["A", "9"], ["  B", "7"]]
    assert table.notes == (
        "Excluded: 1 row with missing a.",
        "Excluded: 1 row with missing b.",
    )


def test_the_n_of_the_groups() -> None:
    people = {"Placebo": 90, "Drug": 98}
    table = quartiles(group_n=people)
    assert {c.label: c.count for c in table._board.columns} == people
    assert "N = 98" in str(table)
    assert "N = 98" in table.gt().as_raw_html()
    # a group without an N has none, and the value of the data works as its name
    names = {"arm": {"New drug": "Drug", "Placebo": "Placebo"}}
    for key in ("Drug", "New drug"):
        table = quartiles(levels=names, group_n={key: 98})
        assert [c.count for c in table._board.columns] == [98, None]


def test_the_n_stands_with_the_first_of_two_columns() -> None:
    two = pd.concat([QUARTILES.assign(visit="W1"), QUARTILES.assign(visit="W2")])
    table = quartiles(two, columns=["arm", "visit"], group_n={"Drug": 98})
    assert [(c.key, c.spanners, c.count) for c in table._board.columns] == [
        ("Drug | W1", ("Drug\nN = 98",), None), ("Drug | W2", ("Drug\nN = 98",), None),
        ("Placebo | W1", ("Placebo",), None), ("Placebo | W2", ("Placebo",), None),
    ]  # fmt: skip


@pytest.mark.parametrize(
    ("cell", "wanted"),
    [
        ("{n} ({percent:.1f})", "0"),
        ("{n} ({percent:.1f}%)", "0"),
        ("{n} ({x:.1f}%)", "0"),
        ("{n} ({pct})", "0"),
        ("{n}/{N} ({percent:.1f})", "0/34"),
        ("{n} [{events}]", "0 [0]"),  # subjects and events: no percent
        ("{x:.1f} ({percent:.1f})", "0.0 (0.0)"),  # a mean, not a count
        ("{n} ({percent:.1f}) ({low:.1f}, {high:.1f})", "0 (0.0) (0.0, 10.3)"),
    ],
)
def test_nobody(cell: str, wanted: str) -> None:
    data = pd.DataFrame(
        {"row": ["a", "b"], "n": [0, 17], "N": [34, 34], "percent": [0.0, 50.0],
         "events": [0, 21], "low": [0.0, 34.1], "high": [10.3, 65.9],
         "x": [0.0, 0.5], "pct": [None, 50.0]}
    )  # fmt: skip
    table = ts.from_numbers(data, rows="row").stats(cell)
    assert text(table)[0] == ["a", wanted]
    changed = "none" if wanted in ("0", "0/34") else wanted
    assert text(table.stats(zero="none"))[0] == ["a", changed]
    assert text(table)[1][1].startswith(("17", "0.5"))


@pytest.mark.parametrize(
    ("call", "message"),
    [
        (lambda: quartiles(rows=[]), "rows=: name the column"),
        (lambda: quartiles(rows=["quartil"]), "Did you mean 'quartile'"),
        (lambda: quartiles(columns="quartile"), "quartile can stand only once"),
        (lambda: quartiles().stats("estimat"), "names no column.*{estimate}.*Did you"),
        (lambda: quartiles().stats("{estimat}"), "no column 'estimat'.*Did you mean"),
        (lambda: quartiles().stats("{estimate"), "a brace has no partner"),
        (lambda: quartiles().stats("{estimate:2}"), "'2' is not a precision"),
        (lambda: quartiles().stats(), "write one text or a list"),
        (lambda: quartiles().stats(categories="n"), "categories= does not fit"),
        (lambda: quartiles().stats(zero=0), "0 must be a text"),
        (lambda: quartiles().stats({}), "says nothing"),
        (lambda: quartiles().stats({"quartile": {"Q1": "{lo}"}}), "no column 'lo'"),
        (lambda: quartiles().stats({"quartile": {"Q9": CELL}}), "never holds 'Q9'"),
        (
            lambda: quartiles().stats({"arm": {"Drug": CELL}}),
            "arm is not in rows= or within=.*'quartile'",
        ),
        (
            lambda: quartiles().stats({"estimate": "{estimate:.1f}"}),
            'write a value behind it, .stats\\({"quartile": {"Q1": ...}}\\)',
        ),
        (lambda: quartiles(group_n={"Drog": 9}), "group_n=.*'Drog'.*Did you mean"),
        (lambda: quartiles(group_n={"Drug": "9"}), "a whole number.*not '9'"),
        (lambda: quartiles(group_n={"Drug": 9.5}), "a whole number.*not 9.5"),
        (lambda: quartiles(group_n={"Drug": -1}), "a whole number.*not -1"),
        (lambda: quartiles(group_n=90), 'group_n={"Drug": 90}'),
        (
            lambda: ts.from_numbers(MODEL, rows="name", group_n={"a": 1}),
            "group_n= needs columns=",
        ),
        (lambda: quartiles().precision(lo=".1f"), "Did you mean 'low'"),
        (lambda: quartiles().compare("Placebo"), "these numbers are finished"),
        (lambda: quartiles().p_values(), "these numbers are finished"),
        (lambda: quartiles().subgroups("arm"), "these numbers are finished"),
        (lambda: quartiles(QUARTILES[["quartile", "arm"]]), "no column with numbers"),
    ],
)
def test_messages(call: Any, message: str) -> None:
    with pytest.raises(ts.InputError, match=message):
        call()


def test_a_note_tells_empty_cells_from_other_values() -> None:
    data = pd.concat([QUARTILES, QUARTILES.assign(arm=None).head(2)])
    table = quartiles(data, levels={"arm": ["Drug"]})
    assert table.notes[:-1] == (
        "Excluded: 2 rows with missing arm.",
        "Excluded: 3 rows with another value of arm.",
    )


def test_the_decimals_of_calculated_numbers() -> None:
    """A mean has as many decimals as the computer keeps. They are not those of the
    data, so data+1 is one more than the table prints by itself."""
    data = QUARTILES.assign(sd=QUARTILES["estimate"] / 7, low=[1.25, 3.75, 1.5] * 2)
    table = quartiles(data).stats("{sd}")
    assert table.cell("Q3", "Drug") == "2.46"
    assert table.precision(sd="data").cell("Q3", "Drug") == "2.46"
    assert table.precision(sd="data+2").cell("Q3", "Drug") == "2.4571"
    # decimals that somebody has written stay
    assert quartiles(data).stats("{low}").precision(low="data").cell("Q1", "Drug") == (
        "1.25"
    )
