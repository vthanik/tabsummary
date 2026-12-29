"""``ts.describe``: a line for each column of a table, whatever it holds."""

from __future__ import annotations

import datetime as dt
from typing import Any

import pandas as pd
import polars as pl
import pytest

import tabular_summary as ts

ROWS: dict[str, list[Any]] = {
    "who": ["p1", "p2", "p3", "p4", "p5", "p6"],
    "arm": ["A", "A", "A", "B", "B", "B"],
    "age": [60, 70, 65, 81, None, 62],
    "sex": ["F", "M", "F", "F", None, None],
    "seen": [dt.date(2024, 3, d) for d in (5, 1, 9, 20, 11)] + [None],
    "smoker": [True, False, False, None, True, False],
    "empty": [None] * 6,
}
DATA = pd.DataFrame(ROWS)


def lines(table: Any) -> dict[str, dict[str, str]]:
    return {r.label: r.cells for r in table._board.rows}


@pytest.mark.parametrize("make", [pd.DataFrame, pl.DataFrame])
def test_every_column_has_a_line_below_its_kind(make: Any):
    found = ts.describe(make(ROWS))
    assert [("  " * r.indent) + r.label for r in found._board.rows] == [
        "Rows: 6", "Columns: 7", "Numbers", "  age", "Categories", "  who", "  arm",
        "  sex", "  empty", "Dates", "  seen", "True or false", "  smoker",
    ]  # fmt: skip
    rows = lines(found)
    assert rows["age"] == {
        "n": "5", "Missing (missing %)": "1 (16.7)", "Mean (SD)": "67.6 (8.38)",
        "Min": "60", "Median (Q1, Q3)": "65.0 (62.0, 70.0)", "Max": "81",
        "Distinct": "5",
    }  # fmt: skip
    assert rows["sex"] == {
        "n": "4", "Missing (missing %)": "2 (33.3)", "Distinct": "2",
        "Most frequent": "F (3), M (1)",
    }  # fmt: skip
    assert rows["who"]["Most frequent"] == "all different"
    assert rows["who"]["Distinct"] == "6"  # an id is not left out
    assert (rows["seen"]["Min"], rows["seen"]["Max"]) == ("2024-03-01", "2024-03-20")
    assert rows["smoker"]["Most frequent"] == "No (3), Yes (2)"
    assert rows["empty"] == {
        "n": "0", "Missing (missing %)": "6 (100)", "Distinct": "0",
    }  # fmt: skip
    assert "Dates: min is the first, max the last." in found.notes


def test_the_table_of_missing_values():
    found = ts.describe(DATA, sort="missing", at_least=1)
    found = found.stats(["missing", "N", "missing %"])
    assert [*lines(found)] == [
        "Rows: 6", "Columns: 7", "empty", "sex", "age", "seen", "smoker",
    ]  # fmt: skip
    assert lines(found)["sex"] == {"Missing": "2", "N": "6", "Missing %": "33.3"}
    assert "Shown: columns with at least 1 missing value." in found.notes
    half = ts.describe(DATA, at_least="50%")
    assert [*lines(half)][2:] == ["Categories", "empty"]
    assert "Shown: columns with at least 50% missing values." in half.notes
    none = ts.describe(DATA, ["who"], at_least=1)
    assert [*lines(none)][2:] == ["No column has so many missing values"]


def test_groups_have_a_line_each_below_the_column():
    found = ts.describe(DATA, by="arm", total=True)
    rows = found._board.rows
    assert [r.label for r in rows[:5]] == [
        "Rows: 6", "A: 3", "B: 3", "Total: 6", "Columns: 7",
    ]  # fmt: skip
    at = next(i for i, r in enumerate(rows) if r.label == "sex")
    assert [(r.label, r.cells.get("Most frequent")) for r in rows[at : at + 4]] == [
        ("sex", None), ("A", "F (2), M (1)"), ("B", "F (1)"), ("Total", "F (3), M (1)"),
    ]  # fmt: skip
    assert found.cell("age > B", "Missing (missing %)") == "1 (33.3)"
    assert "Not described: arm, because by= makes the groups of it." in found.notes
    behind = found.rows_behind("age > B", "n")
    assert behind["who"].tolist() == ["p4", "p5", "p6"]


def test_only_some_columns_with_own_names():
    found = ts.describe(DATA, {"age": "Age (years)", "sex": "Sex"}, where={"arm": "A"})
    assert [*lines(found)] == [
        "Rows: 3", "Columns: 2 of 7", "Numbers", "Age (years)", "Categories", "Sex",
    ]  # fmt: skip
    one = ts.describe(DATA, ["age"], sort="alphabet")
    assert [*lines(one)] == ["Rows: 6", "Columns: 1 of 7", "age"]
    assert [*lines(ts.describe(DATA, sort="alphabet"))][2:5] == ["age", "arm", "empty"]


def test_the_words_of_stats_and_precision():
    found = ts.describe(DATA).stats(["n", "Average: mean", "p90", "mean (ci)", "min"])
    assert [c.label for c in found._board.columns] == [
        "n", "Average", "P90", "Mean (95% CI)", "Min",
    ]  # fmt: skip
    assert "95% CI of a mean: t interval." in found.notes
    assert found.precision(mean=".2f").cell("age", "Average") == "67.60"
    own = ts.describe(DATA).stats(["n", lambda x: x.max() - x.min()])
    assert own._board.rows[3].cells.popitem()[1] == "21.0"
    beside = ts.describe(DATA).stats("n").stats({"age": ["n", "mean"]})
    assert lines(beside)["age"] == {"n": "5", "Mean": "67.6"}
    assert lines(beside)["sex"] == {"n": "4"}


def test_a_column_of_numbers_named_in_levels_is_a_category():
    grades = pd.DataFrame({"grade": [1, 2, 2, 3, None]})
    assert "Mean (SD)" in lines(ts.describe(grades))["grade"]
    found = ts.describe(grades, levels={"grade": {"Low": 1, "High": [2, 3]}})
    assert lines(found)["grade"]["Most frequent"] == "High (3), Low (1)"
    part = ts.describe(grades, levels={"grade": {"Low": 1}})  # and nothing is lost
    assert lines(part)["grade"]["Most frequent"] == "2 (2), Low (1), 3 (1)"


def test_a_number_of_the_patient_is_not_measured():
    data = pd.DataFrame({"patient": range(101, 121), "week": [1, 2] * 10})
    rows = lines(ts.describe(data))
    assert rows["patient"]["Most frequent"] == "all different"
    assert "Mean (SD)" not in rows["patient"]


def test_long_and_many_values():
    data = pd.DataFrame(
        {"why": ["x" * 40, "b", "b", "c", "d"], "list": [[1], [2], 0, 0, None]}
    )
    rows = lines(ts.describe(data))
    assert rows["why"]["Most frequent"] == "b (2), c (1), d (1), ..."
    assert (
        lines(ts.describe(data[:3]))["why"]["Most frequent"]
        == f"b (2), {'x' * 29}… (1)"
    )
    assert rows["list"] == {"n": "4", "Missing (missing %)": "1 (20.0)"}


def test_the_tables_hold_numbers_that_are_not_rounded():
    found = ts.describe(DATA).tables
    assert [*found] == [
        "numbers", "percentiles", "extremes", "categories", "dates", "missing",
        "value counts",
    ]  # fmt: skip
    numbers = found["numbers"]
    assert [*numbers.columns] == [
        "column", "label", "group", "n", "missing", "missing_percent", "mean", "sd",
        "min", "q1", "median", "q3", "max", "sum", "se", "variance", "cv", "skewness",
        "kurtosis", "distinct",
    ]  # fmt: skip
    assert numbers["missing_percent"].tolist() == [pytest.approx(100 / 6)]
    assert found["missing"]["column"].tolist() == list(ROWS)
    assert found["dates"]["first"].tolist() == ["2024-03-01"]
    levels = found["value counts"]
    assert "who" not in set(levels["column"])  # another value in every row
    sex = levels[levels["column"] == "sex"]
    assert sex["level"].tolist() == ["F", "M", None]
    assert sex["n"].tolist() == [3, 1, 2]
    assert sex["percent"].tolist()[:2] == [75, 25]
    assert sex["cumulative_n"].tolist()[:2] == [3, 4]
    assert sex["cumulative_percent"].tolist()[:2] == [75, 100]
    assert "What it is" in repr(found) and "missing" in repr(found)
    assert "table" in ts.describe(DATA).numbers.columns  # one number in each row


def test_no_rows_at_all():
    found = ts.describe(DATA[:0])
    assert lines(found)["age"]["n"] == "0"
    assert ts.describe(pl.DataFrame({"a": []})).cell("a", "n") == "0"


def test_the_subjects_and_their_other_tables():
    effects = pd.DataFrame({"who": ["p1", "p1", "p5"], "term": ["Rash", "Itch", None]})
    study = (
        ts.subject_data(DATA, id="who", by="arm").stats("mean").precision(mean=".3f")
    )
    own = study.describe(["age"])
    assert own.cell("age > A", "Mean (SD)") == "65.000 (5.00)"  # the cells of describe
    other = study.describe(effects, sort="missing")
    assert [r.label for r in other._board.rows[:4]] == [
        "Rows: 3", "A: 2", "B: 1", "Columns: 2",
    ]  # fmt: skip
    assert other.cell("term > A", "Most frequent") == "all different"


@pytest.mark.parametrize(
    ("ask", "say"),
    [
        (lambda: ts.describe(DATA, sort="missng"), "missing"),
        (lambda: ts.describe(DATA).stats("n (%)"), r'describe\(data, "who"\)'),
        (lambda: ts.describe(DATA).stats(categories="n"), "each column has one line"),
        (lambda: ts.describe(DATA, ["sex"]).stats("mean"), "does not fit any"),
        (lambda: ts.describe(DATA).stats({"sex": "mean"}), "does not fit sex"),
        (lambda: ts.describe(DATA, by="arm").p_values(), "only looks"),
        (lambda: ts.describe(DATA, at_least="many"), "at_least="),
        (lambda: ts.describe(DATA, ["agee"]), "agee"),
        (lambda: ts.subject_data(DATA, id="who").describe(within="arm"), "by='arm'"),
    ],
)
def test_what_does_not_fit_stops_with_help(ask: Any, say: str):
    with pytest.raises(ts.InputError, match=say):
        _ = ask().frame


def test_it_prints_everywhere(tmp_path: Any):
    import tabular_report as tr

    found = ts.describe(DATA, by="arm")
    assert "F (2), M (1)" in repr(found)
    assert "F (2), M (1)" in found.gt().as_raw_html()
    assert "Column" in repr(found.headings("column"))
    path = tmp_path / "look.html"
    tr.Report(found).save(path)
    assert "all different" in path.read_text(encoding="utf-8")
