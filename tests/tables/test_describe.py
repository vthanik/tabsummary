"""``ts.describe``: get to know a data frame, one column, or a column by group."""

from __future__ import annotations

import datetime as dt
import io
import re
import sys
import time
import tracemalloc
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from scipy import stats

import tabsummary as ts

ROWS: dict[str, list[Any]] = {
    "name": [f"p{i}" for i in range(1, 13)],
    "arm": ["A", "A", "A", "A", "A", "A", "B", "B", "B", "B", None, None],
    "weight": [60.5, 70, 65, 81, None, 62, 90, 77, 58, 66, 71, 83.25],
    "sex": ["F", "M", "F", "F", None, " ", "M", "M", "F", "F ", "F", "M"],
    "children": [0, 1, 2, 2, 0, 0, 1, 3, None, 0, 1, 2],
    "seen": [dt.date(2024, 3, d) for d in range(1, 12)] + [None],
    "smoker": [True, False, False, None, True, False] * 2,
    "empty": [None] * 12,
}
LIBRARIES = pytest.mark.parametrize("make", [pd.DataFrame, pl.DataFrame])


def text(*what: Any, **by: Any) -> str:
    return repr(ts.describe(*what, **by))


def records(frame: Any) -> list[dict[str, Any]]:
    """The rows of a pandas or a Polars frame, with ``None`` for every empty cell."""
    rows = frame.to_dicts() if hasattr(frame, "to_dicts") else frame.to_dict("records")
    return [{k: None if v is None or v != v else v for k, v in r.items()} for r in rows]


def row(found: Any, column: str, group: str | None = None) -> dict[str, Any]:
    (one,) = (
        r for r in records(found.frame)
        if (r["column"], r.get("group")) == (column, group)
    )
    return one


def finding(data: Any, column: str) -> str:
    """What "Look at" says about a column."""
    lines = text(data).split("Look at\n=======\n")
    if len(lines) == 1:
        return ""
    own = lines[1].split("\n\n")[0].splitlines()
    return "\n".join(
        x.split(column, 1)[1].strip() for x in own if x.split()[0] == column
    )


# ---- the whole table


@LIBRARIES
def test_every_column_has_its_own_details(make: Any) -> None:
    out = text(make(ROWS))
    assert out.startswith("12 rows, 8 variables, 0 duplicate rows")
    assert '"F " (1)' in out.split("\n\n")[1]  # Look at
    assert re.search(r"\nVariable +Type, missing +Summary\n-+\nname ", out)
    overview = out.split("\nVariable")[1].split("\n", 2)[2]
    blocks = {b.split()[0]: b for b in overview.split("\n\n")}
    assert [*blocks] == [*ROWS]
    assert re.search(r"mean \(SD\) +71\.3 \(10\.\d\)", blocks["weight"])
    assert re.search(r"min, median, max +58, 70, 90", blocks["weight"])
    assert "1 missing (8.3%)" in blocks["weight"]
    assert re.search(r"F +6 \( ?60\.0%\)", blocks["sex"])  # "F " is F
    assert "2 missing (16.7%)" in blocks["sex"]
    assert "1 of them empty text" in blocks["sex"]
    assert re.search(r"first, last +p1, p12 +all unique", blocks["name"])
    assert re.search(r"first, last +2024-03-01, 2024-03-11", blocks["seen"])
    assert "10 days" in blocks["seen"]
    assert "all missing" in blocks["empty"]
    assert "true/false" in blocks["smoker"] and "False" in blocks["smoker"]


def test_whole_numbers_with_few_values_show_statistics_and_counts() -> None:
    out = text(pd.DataFrame({"children": ROWS["children"]}))
    assert re.search(r"mean \(SD\) +1\.09 \(", out)
    assert re.search(r"0 +4 \(36\.4%\)", out) and re.search(r"3 +1 \( 9\.1%\)", out)
    assert out.index(" 0 ") < out.index(" 3 ")  # numbers stand in their own order


def test_pandas_and_polars_give_the_same() -> None:
    a, b = (ts.describe(make(ROWS)) for make in (pd.DataFrame, pl.DataFrame))
    assert repr(a) == repr(b)
    assert isinstance(a.frame, pd.DataFrame) and isinstance(b.frame, pl.DataFrame)
    for x, y in ((a.frame, b.frame), (a.counts, b.counts)):
        assert records(x) == records(y)


@pytest.mark.parametrize(
    ("count", "shown", "more"), [(10, 10, ""), (11, 5, "[6 more]")]
)
def test_ten_values_are_shown_and_of_eleven_the_five_most_frequent(
    count: int, shown: int, more: str
) -> None:
    values = [f"v{i}" for i in range(1, count + 1)] * 2 + ["v9"]
    out = text(pd.DataFrame({"x": values}))
    lines = [x for x in out.splitlines() if re.search(r" v\d+ ", x)]
    assert len(lines) == shown and more in out
    assert "v9" in lines[0] and "v1 " in lines[1]  # equal counts: 1, 2, 3, then 10


@pytest.mark.parametrize("columns", [(), ("x",)])
def test_the_counts_the_rest_and_the_missing_add_up_to_all_rows(columns: Any) -> None:
    rng = np.random.default_rng(1)
    values = [f"v{i}" for i in rng.geometric(0.02, 5000)] + [None] * 77
    out = text(pd.DataFrame({"x": values}), *columns)
    found = [
        int(x.replace(",", "")) for x in re.findall(r"(?:v\d+|more\]) +([\d,]+)", out)
    ]
    assert len(found) == (51 if columns else 6)
    assert sum(found) + 77 == 5077


def test_repeated_rows_and_complete_rows() -> None:
    data = pd.DataFrame({"a": [1, 1, 1, 2, None], "b": ["x", "x", "x", "y", "z"]})
    first = text(data).splitlines()[0]
    assert first == (
        "5 rows, 2 variables, 2 duplicate rows, 4 complete rows"
    )


def test_a_column_that_only_numbers_the_rows_has_no_mean() -> None:
    data = pd.DataFrame({"patient_id": range(101, 131), "x": [1.5, 2.5, 3] * 10})
    out = text(data)
    assert "unique: patient_id" in out.splitlines()[0]
    assert re.search(r"first, last +101, 130 +all unique", out)
    assert row(ts.describe(data), "patient_id")["mean"] is None


def test_a_label_of_the_column_stands_below_its_name() -> None:
    data = pd.DataFrame({"bmi": [20.5, 30.1, 25]})
    data.attrs["labels"] = {"bmi": "Body mass index"}
    lines = text(data).splitlines()
    at = next(i for i, x in enumerate(lines) if x.startswith("bmi"))
    assert lines[at + 1].startswith("Body mass index")


# ---- one column in full


def test_one_column_shows_every_value_with_its_cumulative_percent() -> None:
    race = ["Black"] * 26 + ["Other"] * 67 + ["White"] * 96
    out = text(pd.DataFrame({"race": race}), "race")
    cells = [re.split(r" {2,}", x.strip())[:5] for x in out.splitlines()]
    assert ["n", "%", "Cumulative %"] in cells
    assert ["White", "96", "50.8", "50.8"] in [c[:4] for c in cells]
    assert ["Other", "67", "35.4", "86.2"] in [c[:4] for c in cells]
    assert ["Black", "26", "13.8", "100.0"] in [c[:4] for c in cells]
    assert out.startswith(
        "race (text)\n===========\n189 values, 0 missing, 3 distinct\n"
    )


def test_the_bars_go_before_a_name_is_cut() -> None:
    long = [f"Reason number {i}, written with many words {i}" for i in range(3)]
    data = pd.DataFrame({"a": long * 2, "b": ["x"] * 6})
    data["by"] = [f"A long name of a group {i}" for i in range(6)]
    out = text(data.assign(n=range(6)), "a")
    assert "█" in out
    out = text(data.assign(n=np.arange(6) / 3), "n", by="by")
    assert max(map(len, out.splitlines())) <= 100


def test_an_ordered_category_keeps_its_order() -> None:
    kind = pd.CategoricalDtype(["low", "middle", "high"], ordered=True)
    data = pd.DataFrame({"x": pd.Series(["high"] * 3 + ["low"], dtype=kind)})
    for out in (text(data), text(data, "x")):
        assert out.index("low ") < out.index("high ") and "middle" not in out


def test_one_column_of_numbers_agrees_with_the_statistics() -> None:
    x = np.random.default_rng(3).lognormal(3, 1, 200)
    found, s = row(ts.describe(pd.DataFrame({"x": x}), "x"), "x"), ts.stat
    want = {
        "n": 200, "mean": s.mean(x), "sd": s.sd(x), "median": s.median(x),
        "q1": s.q1(x), "q3": s.q3(x), "p5": s.quantile(x, 0.05), "iqr": s.iqr(x),
        "p95": s.quantile(x, 0.95), "min": x.min(), "max": x.max(), "cv": s.cv(x),
        "sum": s.total(x), "skewness": s.skewness(x), "kurtosis": s.kurtosis(x),
    }  # fmt: skip
    assert {k: found[k] for k in want} == pytest.approx(want)
    out = text(pd.DataFrame({"x": x}), "x")
    assert "pandas" not in out  # how quartiles are defined is in the guide
    assert "5 lowest" in out and "5 highest" in out
    assert found["kurtosis"] == pytest.approx(pd.Series(x).kurt())


def test_two_columns_are_each_shown_in_full() -> None:
    out = text(pd.DataFrame(ROWS), "weight", "sex")
    assert "5 lowest" in out and "Cumulative %" in out
    assert out == text(pd.DataFrame(ROWS), ["weight", "sex"])


def test_dates_are_counted_by_month_or_by_year() -> None:
    days = pd.date_range("2023-11-20", periods=100)
    out = text(pd.DataFrame({"day": days}), "day")
    assert re.search(r"2023-12 +31 +31\b", out) and "99 days" in out
    out = text(pd.DataFrame({"day": pd.date_range("2015-01-01", periods=3000)}), "day")
    assert re.search(r"2016 +366\b", out) and "2016-01" not in out


# ---- groups


def test_numbers_by_group_keep_the_rows_without_a_group() -> None:
    found = ts.describe(pd.DataFrame(ROWS), "weight", by="arm")
    out = repr(found)
    lines = [
        x.split()[0] for x in out.splitlines() if re.match(r"(A|B|\(missing\)) ", x)
    ]
    assert lines == ["A", "B", "(missing)"]
    assert sum(r["rows"] for r in records(found.frame)) == 12
    assert row(found, "weight", "A")["missing"] == 1
    want = pd.DataFrame(ROWS).groupby("arm").weight.agg(["mean", "std"])
    assert row(found, "weight", "B")["mean"] == pytest.approx(want.loc["B", "mean"])
    assert row(found, "weight", "B")["sd"] == pytest.approx(want.loc["B", "std"])


def test_text_by_group_stands_side_by_side_and_each_group_is_100_percent() -> None:
    found = ts.describe(pd.DataFrame(ROWS), "smoker", by="arm")
    out = repr(found)
    assert "100% is each group" in out
    line = next(x for x in out.splitlines() if x.startswith("False"))
    assert re.split(r" {2,}", line) == ["False", "3 (60.0)", "2 (66.7)", "1 (50.0)"]
    share: dict[Any, float] = {}
    for r in records(found.counts):
        if r["value"] is not None:
            share[r["group"]] = share.get(r["group"], 0) + r["percent"]
    assert share == pytest.approx({"A": 100, "B": 100, "(missing)": 100})


def test_whole_numbers_by_group_show_statistics_and_counts() -> None:
    out = text(pd.DataFrame(ROWS), "children", by="arm")
    assert "median" in out and re.search(r"^0 +3 \(50\.0\)", out, re.MULTILINE)


def test_two_columns_make_the_groups_and_all_columns_are_described() -> None:
    found = ts.describe(pd.DataFrame(ROWS), by=["arm", "smoker"])
    assert "A, True" in repr(found) and "A, (missing)" in repr(found)
    assert {r["column"] for r in records(found.frame)} == {*ROWS} - {"arm", "smoker"}


def test_many_groups_are_never_cut_out_of_the_middle() -> None:
    data = pd.DataFrame({"site": [f"Site number {i}" for i in range(30)] * 4})
    data["x"] = ["yes", "no"] * 60
    out = text(data, "x", by="site")
    assert max(map(len, out.splitlines())) <= 120
    assert all(f"Site number {i} " in out + " " for i in range(30))
    data = pd.DataFrame({"who": np.repeat(range(80), 3), "x": 1.5})
    found = ts.describe(data, "x", by="who")
    assert "[30 more groups]" in repr(found) and len(found.frame) == 80


# ---- how numbers are written


@pytest.mark.parametrize(
    ("values", "line"),
    [
        ([4393476, 4393477, 4393478.0], "4,393,476, 4,393,477, 4,393,478"),
        ([1000.01, 1000.02, 1000.03], "1000.01, 1000.02, 1000.03"),
        ([1 / 3, 2 / 3, 10 / 3], "0.333, 0.667, 3.33"),
        ([10 + 1e-5 / 3, 10 + 2e-5 / 3, 10 + 1e-5], "10.000003, 10.000007, 10.000010"),
        ([2015, 2016, 2019], "2015, 2016, 2019"),
        ([2**60, 2**60 + 1, 2**60 + 2], f"{2**60:,}"),
    ],
)  # fmt: skip
def test_ends_as_in_the_data_and_no_exponent(values: Any, line: str) -> None:
    out = text(pd.DataFrame({"x": values}))
    found = re.split(r" {2,}", next(x for x in out.splitlines() if "min, med" in x))[2]
    assert found.startswith(line) and "e+" not in out


def test_the_mean_is_as_exact_as_its_spread_needs() -> None:
    x = 100.2 + np.random.default_rng(1).normal(0, 0.05, 50)
    assert re.search(
        r"mean \(SD\) +100\.\d\d\d? \(0\.0\d+\)", text(pd.DataFrame({"x": x}))
    )


def test_a_share_that_is_nearly_nothing_and_a_line_break() -> None:
    values = ["yes"] * 4000 + ["a\nb"]
    out = text(pd.DataFrame({"x": values}))
    assert "<0.1%" in out and ">99.9%" in out and "a\\nb" in out


def test_long_words_are_cut_only_in_the_print() -> None:
    long = "word " * 30
    found = ts.describe(pd.DataFrame({"x": [long, long, "b"]}), "x")
    assert max(map(len, repr(found).splitlines())) < 130
    assert long.strip() in {r["value"] for r in records(found.counts)}


# ---- Look at: a planted mistake, and a clean twin that stays silent

CLEAN = {
    "two ways": ["Male", "Female", "Male", "Female", "Other"] * 4,
    "numbers": ["1.5", "2", "3.1", "4"] * 5,
    "dates": ["2023-01-05", "2023-02", "2024-02-29", "2023-11-30"] * 5,
    "codes": [1, 2, 3, 4] * 5,
    "words": ["yes", "no", "None", "Missing"] * 5,
}


@pytest.mark.parametrize(
    ("name", "wrong", "says"),
    [
        ("two ways", ["male", "MALE "], ["Male (8)", "male (1)", '"MALE " (1)']),
        ("numbers", ["<0.5", "<0.5"], ["2 rows are not a number: <0.5 (2)"]),
        ("dates", ["2023-02-30", "UNK"], ["not a valid date: 2023-02-30 (1), UNK (1)"]),
        ("codes", [99, 99], ["2 rows have 99, all others are 1 to 4"]),
        ("words", ["N/A", "null"], ["N/A (1), null (1)", "as text"]),
    ],
)
def test_look_at_finds_the_planted_mistake_and_nothing_else(
    name: str, wrong: list[Any], says: list[str]
) -> None:
    assert finding(pd.DataFrame({"x": CLEAN[name]}), "x") == ""
    data = pd.DataFrame({"x": CLEAN[name] + wrong, "y": range(22)})
    found = finding(data, "x")
    assert all(one in found for one in says), found
    assert finding(data, "y") == ""
    assert "Look at" in repr(ts.describe(data, "x"))


@pytest.mark.parametrize(
    "values",
    [
        [1, 2, 3, 4, 99] * 3 + [80, 60, 40],  # 99 lies among the others
        [1, 2, 3, 4] * 4 + [99],  # once is no code
        [95, 96, 97, 98, 99, 99, 99],
        [-9, -9, -8, -4, 0, 5, 9],
        [0.0, 99.0] * 10,  # only one other value: nothing says that 99 is odd
    ],
)
def test_a_code_needs_to_be_far_away_and_repeated(values: list[float]) -> None:
    assert finding(pd.DataFrame({"x": values}), "x") == ""


def test_microcytes_and_macrocytes_are_two_words() -> None:
    values = ["Microcytes", "Macrocytes"] * 20
    assert finding(pd.DataFrame({"x": values}), "x") == ""


# ---- odd data


def test_dates_as_text_are_read_and_numbers_of_patients_are_not() -> None:
    days = ["2023-01-05", "2023-02", "2023", "2024-02-29", None]
    found = ts.describe(
        pd.DataFrame({"day": days, "who": ["1015", "1016"] * 2 + ["1017"]})
    )
    one = row(found, "day")
    assert (one["type"], one["incomplete"], one["n"]) == ("date", 2, 4)
    assert (one["first"], one["last"]) == ("2023-01-05", "2024-02-29")
    assert row(found, "who")["type"] == "text"
    assert "2 incomplete" in repr(found)
    full = text(pd.DataFrame({"day": days}), "day")
    assert re.search(r"Day missing +1", full)
    assert re.search(r"Month and day missing +1", full)


def test_a_date_that_can_be_read_in_two_ways_is_never_guessed() -> None:
    found = ts.describe(pd.DataFrame({"day": ["01/02/2024", "02/03/2024"] * 3}))
    assert row(found, "day")["type"] == "text"


@LIBRARIES
def test_infinite_values_are_counted_apart(make: Any) -> None:
    data = make({"x": [1.5, 2.5, float("inf"), float("-inf"), float("nan"), 3.5]})
    found = ts.describe(data)
    one = row(found, "x")
    assert (one["n"], one["missing"], one["infinite"]) == (5, 1, 2)
    assert (one["mean"], one["max"]) == (2.5, 3.5)
    assert "2 infinite" in repr(found)


def test_lists_mixed_types_and_times() -> None:
    data = pd.DataFrame(
        {
            "tags": [[1], [2, 3], None, [1]],
            "mixed": [1, "two", 3.5, True],
            "clock": [dt.time(8, 30), dt.time(7), None, dt.time(23, 59)],
        }
    )
    out = text(data)
    assert "list" in out and "1 missing (25.0%)" in out
    assert re.search(r"number +2 \(50\.0%\)", out) and "true/false" in out
    assert re.search(r"first, last +07:00:00, 23:59:00", out)


def test_the_zero_of_a_sas_file_is_zero() -> None:
    out = text(pd.DataFrame({"x": [5.397605e-79, 1.5, 2.5]}))
    assert "0, 1.5, 2.5" in out


def test_no_rows_no_columns_and_one_value() -> None:
    data = pd.DataFrame(ROWS)
    assert "no rows" in text(data[:0])
    assert "no rows" in text(data[:0], "weight") and "no rows" in text(
        data[:0], by="arm"
    )
    assert "0 variables" in text(pd.DataFrame())
    assert len(ts.describe(data[:0]).frame) == 8 and not len(
        ts.describe(data[:0]).counts
    )
    out = text(pd.DataFrame({"x": [1.5]}))
    assert "mean (SD)" in out and "nan" not in out
    assert "nan" not in text(pd.DataFrame({"x": [1.5, None]}), "x")


@pytest.mark.parametrize("encoding", ["cp1252", "ascii", "utf-8"])
def test_every_console_can_write_it(encoding: str, monkeypatch: Any) -> None:
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding))
    data = pd.DataFrame(ROWS).assign(long=["a" * 90] * 6 + ["b"] * 6)
    for out in (text(data), text(data, *data), text(data, by="arm")):
        out.encode(encoding)


# ---- what comes back


def test_the_columns_are_always_the_same_and_group_only_with_by() -> None:
    data = pd.DataFrame(ROWS)
    frames = [
        ts.describe(data), ts.describe(data, "sex"), ts.describe(data, by="arm"),
        ts.describe(data[:0]), ts.describe(pl.DataFrame(ROWS), "weight", by="arm"),
    ]  # fmt: skip
    grouped = [frames[2], frames[4]]
    assert len({tuple(x.frame.columns) for x in frames if x not in grouped}) == 1
    assert len({tuple(x.counts.columns) for x in frames if x not in grouped}) == 1
    for x in grouped:  # and only these have groups
        assert [*x.frame.columns] == ["column", "group", *frames[0].frame.columns[1:]]
        assert [*x.counts.columns] == ["column", "group", *frames[0].counts.columns[1:]]
    assert "group" not in {*frames[0].frame.columns, *frames[0].counts.columns}


def test_the_counts_are_those_of_pandas() -> None:
    data = pd.DataFrame(ROWS)
    counts = ts.describe(data, "smoker").counts
    got = {r["value"]: r["n"] for r in records(counts)}
    want = data.smoker.value_counts(dropna=False)
    assert got == {"False": want[False], "True": want[True], None: 2}
    assert records(counts)[1]["cumulative_percent"] == 100


def test_it_is_a_table_in_a_notebook() -> None:
    html = ts.describe(pd.DataFrame({"x<b>": ["a & b", "c"]}))._repr_html_()
    assert "<table" in html and "x&lt;b&gt;" in html and "a &amp; b" in html


@pytest.mark.parametrize(
    ("ask", "say"),
    [
        (lambda d: ts.describe(d, "wieght"), "Did you mean 'weight'"),
        (lambda d: ts.describe(d, by="amr"), "Did you mean 'arm'"),
        (lambda d: ts.describe([1, 2]), "data frame"),
        (lambda d: ts.describe(d, by="tags"), "holds lists"),
        (lambda d: ts.describe(d, 3), "there is no variable 3"),
    ],
)
def test_what_does_not_fit_stops_with_help(ask: Any, say: str) -> None:
    data = pd.DataFrame(ROWS).assign(tags=[[1]] * 12)
    with pytest.raises(ts.InputError, match=say):
        ask(data)


def test_a_thousand_columns_are_all_there() -> None:
    data = pd.DataFrame({f"c{i}": [i, 1.5, 2] for i in range(1000)})
    out = text(data)
    assert all(f"\nc{i} " in out for i in range(1000))


def test_many_rows_are_described_at_once_and_with_little_memory() -> None:
    """A million rows took 12 seconds, and 13 times the memory of the data."""
    rng, n = np.random.default_rng(1), 200_000
    data: dict[str, Any] = {f"x{i}": rng.normal(size=n) for i in range(8)}
    data |= {f"k{i}": rng.integers(0, 50, n) for i in range(6)}
    data |= {
        f"t{i}": np.array(["a", "b", "c"])[rng.integers(0, 3, n)] for i in range(6)
    }
    for frame in (pd.DataFrame(data), pl.DataFrame(data)):
        start = time.perf_counter()
        repr(ts.describe(frame))
        assert time.perf_counter() - start < 10
    numbers = pd.DataFrame({k: v for k, v in data.items() if k[0] == "x"})
    more = pd.concat([numbers, numbers.add_prefix("y")], axis=1)
    used = []
    for frame in (numbers, more):
        tracemalloc.start()
        ts.describe(frame)
        used.append(tracemalloc.get_traced_memory()[1])
        tracemalloc.stop()
    assert used[1] < 1.3 * used[0]  # not twice as much for twice the columns


def test_counts_have_the_same_order_in_every_group() -> None:
    data = pd.DataFrame({"g": list("aaaaabbbbb"), "v": list("xxyyyxxxxy")})
    counts = ts.describe(data, "v", by="g").counts
    assert counts["value"].tolist() == ["x", "y", "x", "y"]
    assert counts["n"].tolist() == [2, 3, 4, 1]
    assert counts["cumulative_n"].tolist() == [2, 5, 4, 5]


def test_small_things_are_said_correctly() -> None:
    two = ts.describe(pd.DataFrame({"v": [1.5, 2.5, None]}), "v")
    assert "2 lowest" in str(two) and "2 highest" in str(two)
    words = ts.describe(pd.DataFrame({"v": ["a", "b", "N/A"]}))
    assert '1 row says "no value" as text' in str(words)


# ---- found by an independent review


def test_later_changes_of_the_data_do_not_change_the_result() -> None:
    data = pd.DataFrame({"x": [1, None, 3]})
    found = ts.describe(data, "x")
    data["x"] = data["x"].fillna(0)
    assert "2 values, 1 missing" in str(found)
    del data["x"]
    assert found.frame["missing"].tolist() == [1]
    assert found.counts["n"].tolist() == [1, 1, 1]


def test_words_among_dates_do_not_hide_the_dates() -> None:
    days = ["2024-01-01"] * 6 + ["2024-02-01"] * 4
    data = pd.DataFrame({"d": [*days, "UNK", "unknown", "tbd", "later"]})
    assert "2024-01-01, 2024-02-01" in str(ts.describe(data))
    assert ts.describe(data).frame["last"].tolist() == ["2024-02-01"]


@pytest.mark.parametrize(
    "values",
    [
        [0.1 + 0.2, 0.3, 0.3],
        [2**53 + 1, 2**53 + 3, 2**53 + 5],
        [1.7976e308, 1.7e308],
        [10**400, 1, 2],
    ],
)
def test_extreme_numbers_do_not_stop_the_other_columns(values: list[Any]) -> None:
    column: Any = pd.Series(values, dtype=object if max(values) > 1e308 else None)
    data = pd.DataFrame({"x": column, "other": range(5, 5 + len(values))})
    for by in ((), "other"):
        assert "other" in str(ts.describe(data, by=by))
    assert str(ts.describe(data, "x"))


def test_the_last_of_many_ids_is_the_last_number() -> None:
    data = pd.DataFrame({"id": [f"S-{i}" for i in range(1, 10_002)]})
    assert "S-1, S-10001" in str(ts.describe(data))


def test_long_arrays_in_cells_are_compared_in_full() -> None:
    a = np.zeros(2000)
    b = a.copy()
    b[1000] = 1e-12
    cells = pd.Series([a, b, a.copy()], dtype=object)
    assert "1 duplicate row," in str(ts.describe(pd.DataFrame({"v": cells})))


def test_an_extreme_is_a_value_of_the_data() -> None:
    share = ts.describe(pd.DataFrame({"p": [0.123456, 0.5, 0.99996, 0.2]}))
    assert "0.99996" in str(share) and "1.00" not in str(share)
    full = ts.describe(pd.DataFrame({"p": [0.123456, 0.5, 99.99999, 0.1 + 0.2]}), "p")
    assert "99.99999, 0.5, 0.3, 0.123456" in str(full)


def test_groups_show_infinite_and_wrong_values() -> None:
    data = pd.DataFrame(
        {
            "x": [1, 2, 3, np.inf],
            "d": ["2024-01-01", "2024-01-05", "2024-02-30", "2024-01-09"],
            "g": list("aabb"),
        }
    )
    assert "infinite" in str(ts.describe(data, "x", by="g"))
    assert "infinite" not in str(ts.describe(data[:3], "x", by="g"))
    dates = str(ts.describe(data, "d", by="g"))
    assert "not valid" in dates.split("d by g")[1]
    assert "incomplete" not in dates


@pytest.mark.parametrize("odd", ["02139", ".05", "1e-5", "+7"])
def test_other_ways_to_write_a_number_are_numbers(odd: str) -> None:
    data = pd.DataFrame({"v": ["90210", "60601", "73301", "30301"] * 5 + [odd]})
    assert "Look at" not in str(ts.describe(data))


def test_cumulative_percent_of_a_long_ordered_category() -> None:
    levels = [f"L{i:02}" for i in range(60)]
    values = pd.Categorical([levels[0], *levels[1:] * 2], levels, ordered=True)
    found = ts.describe(pd.DataFrame({"v": values}), "v")
    lines = str(found).splitlines()
    second = next(line for line in lines if line.startswith("L01")).split()
    assert float(second[3]) == pytest.approx(
        found.counts["cumulative_percent"][1], abs=0.05
    )
    assert "[10 more]" in str(found)


def test_the_rest_has_no_bar_that_hides_the_others() -> None:
    data = pd.DataFrame({"v": ["a"] * 4 + [f"b{i}" for i in range(60)]})
    for found in (ts.describe(data), ts.describe(data, "v")):
        lines = str(found).splitlines()
        assert "█" * 12 in next(x for x in lines if re.search(r"\ba  ", x))
        assert "█" not in next(x for x in lines if " more]" in x)


def test_different_groups_have_different_names() -> None:
    one = pd.DataFrame({"g": ["(missing)", None, "a"], "x": [1, 2, 3]})
    assert ts.describe(one, "x", by="g").frame["group"].nunique() == 3
    two = pd.DataFrame({"g": ["p, q", "p"], "h": ["r", "q, r"], "x": [1, 2]})
    assert ts.describe(two, "x", by=["g", "h"]).frame["group"].nunique() == 2


def test_two_codes_at_once_are_both_named() -> None:
    data = pd.DataFrame({"v": [1, 2, 3, 2, 1, 99, 99, -9, -9]})
    found = str(ts.describe(data))
    assert "2 rows have 99" in found and "2 rows have -9" in found
    assert "all others are 1 to 3" in found


@pytest.mark.parametrize("values", [[94, 95, 99, 99], [-8, -7.5, -9, -9]])
def test_a_code_near_the_other_values_is_no_alarm(values: list[float]) -> None:
    assert "Look at" not in str(ts.describe(pd.DataFrame({"v": values})))


def test_line_breaks_in_names_stay_in_one_line() -> None:
    data = pd.DataFrame({"a\nb": [1, 2], "g\nh": ["x", "y"]})
    assert "a\\nb by g\\nh" in str(ts.describe(data, "a\nb", by="g\nh"))
    assert "a\\nb: no rows" in str(ts.describe(data[:0], "a\nb"))


def test_by_takes_any_name_of_a_column() -> None:
    data: Any = pd.DataFrame({7: ["a", "b"], "x": [1, 2]})
    assert "a" in str(ts.describe(data, "x", by=7))  # type: ignore[arg-type]
    assert str(ts.describe(data, "x", by=None)) == str(ts.describe(data, "x"))  # type: ignore[arg-type]


def test_a_column_that_is_called_percent_keeps_its_empty_line() -> None:
    data = pd.DataFrame({"a": ["x", "y"], "Percent: b": ["x", "y"]})
    assert "\n\nPercent: b" in str(ts.describe(data, "a", "Percent: b"))


def test_the_name_of_a_column_is_a_heading() -> None:
    found = ts.describe(pd.DataFrame(ROWS), "weight", "smoker", by="arm")
    lines = repr(found).splitlines()
    for name in ("weight by arm (number)", "smoker by arm (true/false)"):
        assert lines[lines.index(name) + 1] == "=" * len(name)
    page = found._repr_html_()
    assert page.count('role="heading"') == 2
    assert "---" not in page


def test_the_line_below_a_heading_is_as_wide_as_the_name() -> None:
    first, second = repr(ts.describe(pd.DataFrame({"体重": [1.5, 2]}), "体重")).split(
        "\n"
    )[:2]
    assert first == "体重 (number)" and len(second) == len(first) + 2


# ---- is mean (SD) a fair summary?


def shape(values: Any) -> str:
    return finding(pd.DataFrame({"x": values}), "x")


def drawn(kind: str, n: int) -> Any:
    """Random values of a known shape."""
    rng = np.random.default_rng([n, *kind.encode()])
    normal = rng.normal(size=n)
    half = rng.random(n) < 0.5
    return {
        "normal": normal,
        "even": rng.random(n),
        "whole years": np.round(55 + 12 * normal),
        "inches in cm": np.round(np.round(67 + 4 * normal) * 2.54, 1),
        "one decimal": np.round(36.7 + 0.4 * normal, 1),
        "often tens": np.where(rng.random(n) < 0.3, 10 * np.round(13 + 1.7 * normal),
                               np.round(130 + 17 * normal)),
        "two peaks": normal + 4 * half,
        "zero for unknown": np.round(120 + 20 * normal) * (rng.random(n) > 0.07),
        "long tail": np.round(np.exp(2 + 0.9 * normal), 1),
        "long tail down": 100 - np.exp(2 + 0.9 * normal),
    }[kind]  # fmt: skip


@pytest.mark.parametrize("n", [20, 200, 1000, 20_000])
@pytest.mark.parametrize(
    "kind",
    ["normal", "even", "whole years", "inches in cm", "one decimal", "often tens"],
)
def test_one_peak_and_no_tail_is_silent_also_after_rounding(kind: str, n: int) -> None:
    """Hartigan's test alone calls every rounded column of 1,000 rows multimodal."""
    found = shape(drawn(kind, n))
    assert "peak" not in found and "skewed" not in found
    if n == 20_000 and kind in ("whole years", "inches in cm", "one decimal"):
        assert ts.stat.dip(drawn(kind, n)).p_value == 0.001


@pytest.mark.parametrize("n", [500, 20_000])
def test_each_shape_is_named_with_what_to_do(n: int) -> None:
    for kind in ("two peaks", "zero for unknown"):
        assert shape(drawn(kind, n)).startswith("more than one peak")
    up, down = (shape(drawn(k, n)) for k in ("long tail", "long tail down"))
    assert re.fullmatch(
        r"skewed, with [\d,]+ far outliers \(up to [\d.]+\): "
        r"median \(Q1, Q3\) describes it better than mean \(SD\)", up
    )  # fmt: skip
    assert "(down to -" in down


def test_far_outliers_follow_the_rule_of_tukey() -> None:
    """Q1 is 5.5 and Q3 is 15.5, so the limits are -24.5 and 45.5."""
    values = [*range(1, 21)]
    inside, outside = [*values[1:-1], -24.5, 45.5], [*values[1:-1], -24.6, 46]
    assert shape(inside) == ""
    assert shape(outside) == (
        "2 far outliers: 46 (1), -24.6 (1). Check if they are right"
    )
    assert shape([*values, 300]) == "1 far outlier: 300 (1). Check if it is right"
    assert shape([1, 2, 3, 4] * 5 + [99]).startswith("1 far outlier: 99 (1)")
    assert shape([*range(18), 300]) == ""  # 19 values are too few
    assert shape([5] * 18 + [1, 90]) == ""  # Q1 is Q3: no measure of far


def test_few_far_values_do_not_make_a_column_skewed() -> None:
    values = [*drawn("normal", 60), 300, 300.5]
    assert shape(values).startswith("2 far outliers: 300.5 (1), 300 (1)")


def test_outliers_against_the_tail_do_not_make_a_column_skewed() -> None:
    values = [*drawn("long tail", 500), *[-5000, -5001] * 10]
    assert re.match(r"\d+ far outliers: -5001 \(10\), -5000 \(10\), ", shape(values))


def test_small_rounded_columns_rarely_have_several_peaks() -> None:
    """The test without the spread says it of most of them."""
    rng = np.random.default_rng(4)
    drawn_ = [rng.poisson(8, 60).astype(float) for _ in range(200)]
    found = ["peak" in shape(x) for x in drawn_]
    alone = [(ts.stat.dip(x).p_value or 0) < 0.05 for x in drawn_]
    assert np.mean(found) <= 0.03 and np.mean(alone) > 0.5


def test_a_second_peak_at_one_value_is_found_among_many_rows() -> None:
    rng, n = np.random.default_rng(2), 50_000
    u = rng.random(n)
    others = np.where(u < 0.1, rng.uniform(20, 30, n), rng.normal(size=n))
    assert shape(np.where(u < 0.07, 8, others)).startswith("more than one peak")


def test_a_code_is_named_once_and_does_not_count_for_the_rest() -> None:
    found = text(pd.DataFrame({"x": [*range(1, 41), 999, 999]}))
    assert "2 rows have 999, all others are 1 to 40" in found
    assert "far outlier" not in found


def test_the_shape_is_that_of_all_rows_so_by_group_says_nothing() -> None:
    data = pd.DataFrame({"x": drawn("two peaks", 500), "g": ["a", "b"] * 250})
    assert "Look at" in text(data, "x") and "Look at" not in text(data, "x", by="g")


def test_ten_or_fewer_different_values_have_no_shape() -> None:
    data = [0] * 50 + [1] * 30 + [2] * 20 + [3] * 10
    assert shape(data) == ""
    assert shape([0.5, 1.5, 9.5] * 20) == ""


@pytest.mark.parametrize("size", [1e-300, 1, 1e300])
def test_the_unit_does_not_matter(size: float) -> None:
    assert shape(drawn("two peaks", 500) * size).startswith("more than one peak")
    assert shape(drawn("long tail", 500) * size).startswith("skewed")
    assert shape(drawn("normal", 500) * size) == ""


@pytest.mark.parametrize("far", [1e16, 1e17, 1e300])
def test_a_very_far_outlier_is_written_with_an_exponent(far):
    values = [*drawn("normal", 200), far]
    assert shape(values) == f"1 far outlier: {far:.15g} (1). Check if it is right"


def test_a_sentence_has_no_fifteen_digits():
    values = np.exp(2 + 0.9 * drawn("normal", 1000))
    found = re.search(r"up to ([\d.]+)\)", shape(values))
    assert found and len(found[1]) <= 5
    assert float(found[1]) == pytest.approx(values.max(), rel=0.01)


def quantiles(n):
    """A normal distribution without chance."""
    return stats.norm.ppf((np.arange(n) + 0.5) / n)


def test_the_limits_of_the_page():
    """Mean and median 0.2 IQR apart, and 0.1 without the far outliers."""
    assert shape(np.exp(0.5 * quantiles(400))).startswith("3 far outliers")  # 0.19
    assert shape(np.exp(0.6 * quantiles(400))).startswith("skewed")  # 0.24
    values = [*np.exp(0.2 * quantiles(400)), 100, 200]  # 0.075 without these two
    assert shape(values).startswith("2 far outliers")


def test_two_peaks_need_some_distance():
    near, apart = ([*quantiles(500), *(quantiles(500) + d)] for d in (3.2, 3.4))
    assert "peak" not in shape(near)
    assert shape(apart).startswith("more than one peak")
