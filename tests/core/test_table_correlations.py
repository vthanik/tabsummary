"""``ts.correlations``: each pair of columns against R, and equal to the heat map."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from reference import HOME

import tabsummary as ts
from tabsummary import InputError

PENGUINS = pd.read_csv(HOME.parent / "docs/examples/data/penguins.csv")
NAMES = {
    "bill_length": "Bill length", "bill_depth": "Bill depth",
    "flipper_length": "Flipper length", "body_mass": "Body mass",
}  # fmt: skip
ROWS = ["1. Bill length", "2. Bill depth", "3. Flipper length", "4. Body mass"]

# R 4.5, cor.test(row, column, method, exact = FALSE) of datasets::penguins. The
# interval is that of PROC CORR FISHER: atanh(r) - r / (2 (n - 1)) +- z / sqrt(n - 3).
# method, row, column, n, r, p, low, high, and low of the 90% interval
R = [
    ("pearson", "bill_depth", "bill_length", 342, -0.2350528704, 1.119662e-05,
     -0.3325006808, -0.1319617907, -0.3171927358),
    ("pearson", "flipper_length", "bill_length", 342, 0.6561813407, 1.743974e-43,
     0.5906507944, 0.7121664576, 0.6016819639),
    ("pearson", "flipper_length", "bill_depth", 342, -0.5838512165, 1.232734e-32,
     -0.6491801958, -0.5087035804, -0.6391681152),
    ("pearson", "body_mass", "bill_length", 342, 0.5951098244, 3.808283e-34,
     0.5213688674, 0.6590425030, 0.5337197580),
    ("pearson", "body_mass", "bill_depth", 342, -0.4719156212, 2.276941e-20,
     -0.5499367387, -0.3845508383, -0.5378859787),
    ("pearson", "body_mass", "flipper_length", 342, 0.8712017673, 4.370681e-107,
     0.8426710995, 0.8943436134, 0.8475616615),
    ("spearman", "bill_depth", "bill_length", 342, -0.2217491518, 3.511540e-05,
     -0.3199760776, -0.1181645686, -0.3045308158),
    ("spearman", "flipper_length", "bill_length", 342, 0.6727719416, 2.066936e-46,
     0.6096429467, 0.7264901900, 0.6202844902),
    ("spearman", "flipper_length", "bill_depth", 342, -0.5232674712, 1.961166e-25,
     -0.5957366111, -0.4411121483, -0.5845834935),
    ("spearman", "body_mass", "bill_length", 342, 0.5838003194, 1.251881e-32,
     0.5086463990, 0.6491355620, 0.5212222719),
    ("spearman", "body_mass", "bill_depth", 342, -0.4323722214, 5.187825e-17,
     -0.5143504730, -0.3414439021, -0.5016532320),
    ("spearman", "body_mass", "flipper_length", 342, 0.8399741230, 2.763219e-92,
     0.8052621365, 0.8683432564, 0.8111964060),
]  # fmt: skip
# The same with the first 200 values of bill_depth taken away.
GAPS = [
    ("bill_depth", "bill_length", 143, 0.4622739270),
    ("flipper_length", "bill_length", 342, 0.6561813407),
    ("flipper_length", "bill_depth", 143, -0.5475085404),
    ("body_mass", "bill_depth", 143, -0.5349549507),
]


def printed(table: Any) -> dict[str, list[str]]:
    """The cells of each row, from left to right."""
    (page,) = table._result
    keys = [c.key for c in page.board.columns]
    return {r.label: [r.cells.get(k, "") for k in keys] for r in page.board.rows}


def notes(table: Any) -> list[str]:
    return table.pages[0].notes


def numbers(table: Any) -> pd.DataFrame:
    """One row for each pair, one column for each statistic."""
    n = table.numbers
    n = n if isinstance(n, pd.DataFrame) else n.to_pandas()
    n = n[n["column"] != n["versus"]]
    return n.pivot(index=["column", "versus"], columns="statistic", values="value")


def show(data: Any = PENGUINS, columns: Any = (*NAMES,), **more: Any) -> Any:
    return ts.correlations(data, columns, labels=NAMES, **more)


def test_each_pair_once_below_the_diagonal() -> None:
    table = show()
    assert printed(table) == {
        ROWS[0]: ["1.00", "", "", ""],
        ROWS[1]: ["-0.24", "1.00", "", ""],
        ROWS[2]: ["0.66", "-0.58", "1.00", ""],
        ROWS[3]: ["0.60", "-0.47", "0.87", "1.00"],
    }
    assert notes(table) == [
        "Pearson correlation of 342 rows.",
        "Excluded: 2 rows with missing values.",
    ]


@pytest.mark.parametrize("engine", [pd.DataFrame, pl.from_pandas])
@pytest.mark.parametrize("want", R, ids=lambda w: " ".join(w[:3]))
def test_every_number_is_that_of_r(want: tuple[Any, ...], engine: Any) -> None:
    method, row, column, n, r, p, low, high, low_90 = want
    table = show(engine(PENGUINS), method=method, stats=["r (ci)", "p-value", "n"])
    one = numbers(table).loc[(row, column)]
    assert one["n"] == n
    assert one["r"] == pytest.approx(r, abs=1e-9)
    assert one["p"] == pytest.approx(p, rel=1e-4)
    assert (one["r ci low"], one["r ci high"]) == pytest.approx((low, high), abs=1e-9)
    less = numbers(show(method=method, stats="r (90% ci)")).loc[(row, column)]
    assert less["r ci low"] == pytest.approx(low_90, abs=1e-9)


@pytest.mark.parametrize("method", ["pearson", "spearman", "kendall"])
def test_the_table_and_the_heat_map_have_equal_numbers(method: str) -> None:
    data = PENGUINS.assign(bill_depth=PENGUINS["bill_depth"].where(lambda x: x > 15))
    ours = numbers(show(data, method=method, stats=["r (ci)", "p-value", "n"]))
    drawn = ts.plot.heatmap(data, [*NAMES], correlation=method).numbers
    drawn = drawn[drawn["row"] != drawn["column"]].set_index(["row", "column"])
    assert {*ours.index} == {*drawn.index}
    names = {"r": "value", "p": "p_value", "n": "n", "r ci low": "conf_low",
             "r ci high": "conf_high"}  # fmt: skip
    for name, theirs in names.items():
        assert (ours[name] == drawn.loc[ours.index, theirs]).all()


def test_the_other_half_and_both() -> None:
    upper = printed(show(triangle="upper"))
    assert upper[ROWS[0]] == ["1.00", "-0.24", "0.66", "0.60"]
    assert upper[ROWS[3]] == ["", "", "", "1.00"]
    both = printed(show(triangle="both"))
    assert both[ROWS[1]] == ["-0.24", "1.00", "-0.58", "-0.47"]
    assert [row[0] for row in both.values()] == both[ROWS[0]]


def test_the_interval_stands_beside_the_correlation() -> None:
    beside = show(stats="r (ci)")
    assert printed(beside)[ROWS[1]][:2] == ["-0.24 (-0.33, -0.13)", "1.00"]
    assert notes(beside)[2:] == [
        "Cells = r (95% CI).", "95% CI for correlations: Fisher z, bias adjusted.",
    ]  # fmt: skip
    assert "Cells = r (90% CI)." in notes(show(stats="r (90% ci)"))


def test_two_levels_each_have_their_own_limits() -> None:
    table = show(stats=["r (95% ci)", "r (90% ci)"])
    n = table.numbers
    n = n[(n["column"] == "bill_depth") & (n["statistic"] == "r ci low")]
    assert dict(zip(n["confidence"], n["value"], strict=True)) == pytest.approx(
        {0.95: -0.3325006808, 0.90: -0.3171927358}, abs=1e-9
    )


def test_a_list_gives_each_statistic_its_own_row() -> None:
    table = show(stats=["r", "ci", "p-value", "n"]).precision(r=".3f", p=".4f")
    rows = table._result[0].board.rows
    assert [r.label for r in rows[5:10]] == [ROWS[1], "r", "95% CI", "p-value", "n"]
    cells = [r.cells for r in rows[6:10]]
    assert [c.get("1") for c in cells] == [
        "-0.235", "(-0.333, -0.132)", "<0.0001", "342",
    ]  # fmt: skip
    assert [c.get("2", "") for c in cells] == ["1.000", "", "", "342"]
    assert printed(show(stats="{r:.3f}"))[ROWS[1]][0] == "-0.235"


def test_each_pair_uses_the_rows_that_have_both_values() -> None:
    data = PENGUINS.copy()
    data.loc[:199, "bill_depth"] = np.nan
    table = show(data, stats=["r", "n"])
    for row, column, n, r in GAPS:
        one = numbers(table).loc[(row, column)]
        assert (one["n"], one["r"]) == (n, pytest.approx(r, abs=1e-9))
    assert notes(table) == [
        "Pearson correlation of 143 to 342 rows: each pair uses the rows with both "
        "values.",
    ]
    assert len(show(data).explain("Bill depth", "1").records) == 143
    # One value is missing in each column, every time in another row
    other = pd.DataFrame(np.random.default_rng(1).normal(size=(9, 3)), columns=[*"abc"])
    other = other.mask(np.eye(9, 3, dtype=bool))
    found = ts.correlations(other, [*"abc"])
    assert notes(found) == [
        "Pearson correlation of 7 rows: each pair uses the rows with both values.",
    ]
    assert [*found.explain("b", "1").records.index] == [2, 3, 4, 5, 6, 7, 8]


def test_what_cannot_be_calculated_is_ne() -> None:
    data = pd.DataFrame(
        {"x": [1.0, 2, 4, 3], "y": [2.0, 1, 5, 4], "same": [7.0] * 4, "no": [None] * 4}
    )
    table = ts.correlations(data, [*data.columns], stats=["r (ci)", "p-value", "n"])
    assert "NE, not estimable" in notes(table)[-1]
    by_row = [[r.cells.get(k, "") for k in "1234"] for r in table._result[0].board.rows]
    assert by_row[9:12] == [
        ["NE", "NE", "NE", ""], ["NE", "NE", "", ""], ["4", "4", "4", ""],
    ]  # fmt: skip
    assert by_row[13:16] == [
        ["NE", "NE", "NE", "NE"], ["NE", "NE", "NE", ""], ["0", "0", "0", "0"],
    ]  # fmt: skip
    none = ts.correlations(data[:0], ["x", "y"])
    assert printed(none)["2. y"] == ["NE", "NE"]
    assert notes(none)[0] == "Pearson correlation of 0 rows."


def test_where_counts_only_these_rows() -> None:
    table = show(columns=["bill_length", "bill_depth"], where={"sex": "Male"})
    assert [*printed(table)] == ROWS[:2]
    assert notes(table)[0] == "Pearson correlation of 168 rows."


def test_the_look_and_the_report() -> None:
    table = show().title("Table 7", "Body measurements")
    assert printed(table.precision(r=".3f"))[ROWS[1]][0] == "-0.235"
    assert "Body measurements" in str(table)


@pytest.mark.parametrize(
    ("call", "said"),
    [
        (lambda: show(columns=["bill_length", "species"]),
         "species holds 'Adelie'.*Leave it out"),
        (lambda: show(columns="bill_length"), "two or more"),
        (lambda: show(columns=NAMES), "as a list.*labels="),
        (lambda: show(columns=["bill_length", "bill_dept"]),
         "Did you mean 'bill_depth'"),
        (lambda: show(method="pearsn"), "method="),
        (lambda: show(triangle="left"), "triangle="),
        (lambda: show(stats="mean (sd)"), "'mean'.*\"p-value\" or \"n\""),
        (lambda: show().add_count("sex"), "calculates nothing"),
    ],
)  # fmt: skip
def test_mistakes_stop_with_help(call: Any, said: str) -> None:
    with pytest.raises(InputError, match=f"(?s){said}"):
        call()
