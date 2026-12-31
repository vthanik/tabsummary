"""``ts.correlations``: each pair of columns against R, and equal to the heat map."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from reference import HOME

import tabsummary as ts
from tabsummary import InputError, SummaryWarning
from tabsummary._stars import note, stars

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
    keys = [c.key for c in table._board.columns]
    return {r.label: [r.cells.get(k, "") for k in keys] for r in table._board.rows}


def pairs(table: Any) -> pd.DataFrame:
    return table.tables["correlations"].set_index(["column", "versus"])


def test_the_table_that_was_approved() -> None:
    table = ts.correlations(PENGUINS, NAMES, stars=True)
    assert [*table.frame.columns][2:] == ["1", "2", "3", "4"]
    assert printed(table) == {
        ROWS[0]: ["1.00", "", "", ""],
        ROWS[1]: ["-0.24***", "1.00", "", ""],
        ROWS[2]: ["0.66***", "-0.58***", "1.00", ""],
        ROWS[3]: ["0.60***", "-0.47***", "0.87***", "1.00"],
    }
    assert table.notes == (
        "Pearson correlation of 342 subjects.",
        "Excluded: 2 subjects with missing values.",
        "* p < 0.05, ** p < 0.01, *** p < 0.001.",
    )
    assert table.cell("Body mass", "3") == "0.87***"
    plain = ts.correlations(PENGUINS, NAMES)
    assert plain.cell("4. Body mass", "3") == "0.87"
    assert not any("p <" in text for text in plain.notes)


@pytest.mark.parametrize("engine", [pd.DataFrame, pl.from_pandas])
@pytest.mark.parametrize("want", R, ids=lambda w: " ".join(w[:3]))
def test_every_number_is_that_of_r(want: tuple[Any, ...], engine: Any) -> None:
    method, row, column, n, r, p, low, high, low_90 = want
    table = ts.correlations(engine(PENGUINS), NAMES, method=method)
    found = table.tables["correlations"]
    found = found if engine is pd.DataFrame else found.to_pandas()
    one = found.set_index(["column", "versus"]).loc[(row, column)]
    assert one["n"] == n
    assert one["r"] == pytest.approx(r, abs=1e-9)
    assert one["p_value"] == pytest.approx(p, rel=1e-4)
    assert (one["conf_low"], one["conf_high"]) == pytest.approx((low, high), abs=1e-9)
    less = ts.correlations(PENGUINS, NAMES, method=method, confidence=0.90)
    assert pairs(less).loc[(row, column), "conf_low"] == pytest.approx(low_90, abs=1e-9)


@pytest.mark.parametrize("method", ["pearson", "spearman", "kendall"])
def test_the_table_and_the_heat_map_have_equal_numbers(method: str) -> None:
    data = PENGUINS.assign(bill_depth=PENGUINS["bill_depth"].where(lambda x: x > 15))
    table = ts.correlations(data, [*NAMES], method=method).stats(["r (ci)", "p", "n"])
    drawn = ts.plot.heatmap(data, [*NAMES], correlation=method).numbers
    drawn = drawn[drawn["row"] != drawn["column"]].set_index(["row", "column"])
    ours = pairs(table)
    assert {*ours.index} == {*drawn.index}
    long = table.numbers.set_index(["column", "versus", "statistic"])["value"]
    names = {"r": "value", "p": "p_value", "n": "n", "r ci low": "conf_low",
             "r ci high": "conf_high"}  # fmt: skip
    for pair in ours.index:
        for name, theirs in names.items():
            assert long[(*pair, name)] == drawn.loc[pair, theirs]
    for name, theirs in [("r", "value"), ("p_value", "p_value"), ("n", "n")]:
        assert (ours[name] == drawn.loc[ours.index, theirs]).all()


def test_the_other_half_and_both() -> None:
    upper = printed(ts.correlations(PENGUINS, NAMES, triangle="upper"))
    assert upper[ROWS[0]] == ["1.00", "-0.24", "0.66", "0.60"]
    assert upper[ROWS[3]] == ["", "", "", "1.00"]
    both = printed(ts.correlations(PENGUINS, NAMES, triangle="both"))
    assert both[ROWS[1]] == ["-0.24", "1.00", "-0.58", "-0.47"]
    assert [row[0] for row in both.values()] == both[ROWS[0]]


def test_what_stands_in_the_cells() -> None:
    table = ts.correlations(PENGUINS, NAMES)
    beside = table.stats("r (ci)")
    assert beside.cell("Bill depth", "1") == "-0.24 (-0.33, -0.13)"
    assert beside.cell("Bill depth", "2") == "1.00"
    assert "Cells = r (95% CI)." in beside.notes
    assert "95% CI for correlations: Fisher z, bias adjusted." in beside.notes
    assert "Cells" not in "".join(table.notes)
    less = ts.correlations(PENGUINS, NAMES, confidence=0.9).stats("r (ci)")
    assert "Cells = r (90% CI)." in less.notes
    below = table.stats(["r", "ci", "p", "n"]).precision(r=".3f", p=".4f")
    labels = [r.label for r in below._board.rows]
    assert labels[5:10] == [ROWS[1], "r", "95% CI", "p", "n"]
    rows = [r.cells for r in below._board.rows[6:10]]
    assert [r.get("1") for r in rows] == [
        "-0.235", "(-0.333, -0.132)", "<0.0001", "342",
    ]  # fmt: skip
    assert [r.get("2", "") for r in rows] == ["1.000", "", "", "342"]
    assert table.stats("{r:.3f}").cell("Bill depth", "1") == "-0.235"


def test_each_pair_uses_the_rows_that_have_both_values() -> None:
    data = PENGUINS.copy()
    data.loc[:199, "bill_depth"] = np.nan
    table = ts.correlations(data, NAMES)
    for row, column, n, r in GAPS:
        one = pairs(table).loc[(row, column)]
        assert (one["n"], one["r"]) == (n, pytest.approx(r, abs=1e-9))
    assert table.notes == (
        "Pearson correlation of 143 to 342 subjects: each pair uses the subjects with "
        "both values.",
    )
    assert len(table.rows_behind("Bill depth", "1")) == 143
    # One value is missing in each column, every time in another row
    other = pd.DataFrame(np.random.default_rng(1).normal(size=(9, 3)), columns=[*"abc"])
    other = other.mask(np.eye(9, 3, dtype=bool))
    found = ts.correlations(other, [*"abc"])
    assert found.notes == (
        "Pearson correlation of 7 subjects: each pair uses the subjects with both "
        "values.",
    )
    assert [*found.rows_behind("b", "1").index] == [2, 3, 4, 5, 6, 7, 8]


def test_what_cannot_be_calculated_is_ne() -> None:
    data = pd.DataFrame(
        {"x": [1.0, 2, 4, 3], "y": [2.0, 1, 5, 4], "same": [7.0] * 4, "no": [None] * 4}
    )
    cells = ["r (ci)", "p", "n"]
    table = ts.correlations(data, [*data.columns], stars=True).stats(cells)
    assert "NE, not estimable" in table.notes[-1]
    by_row = [[r.cells.get(k, "") for k in "1234"] for r in table._board.rows]
    assert by_row[9:12] == [
        ["NE", "NE", "NE", ""], ["NE", "NE", "", ""], ["4", "4", "4", ""],
    ]  # fmt: skip
    assert by_row[13:16] == [
        ["NE", "NE", "NE", "NE"], ["NE", "NE", "NE", ""], ["0", "0", "0", "0"],
    ]  # fmt: skip
    two = ts.correlations(data[:2], ["x", "y"]).stats(["r", "ci", "p"])
    assert [r.cells.get("1") for r in two._board.rows[4:]] == [
        None, "-1.00", "NE", "NE",
    ]  # fmt: skip
    none = ts.correlations(data[:0], ["x", "y"])
    assert none.cell("y", "1") == "NE"
    assert none.notes[0] == "Pearson correlation of 0 subjects."


def test_labels_where_and_the_subjects_of_a_study() -> None:
    men = {"sex": "Male"}
    table = ts.correlations(
        PENGUINS, ["bill_length", "bill_depth"], where=men, labels=NAMES
    )
    assert [*printed(table)] == ROWS[:2]
    assert table.notes[0] == "Pearson correlation of 168 subjects."
    people = PENGUINS.assign(id=range(len(PENGUINS)))
    arms = {"species": ["Adelie", "Gentoo"]}
    study = ts.subject_data(
        people, id="id", by="species", levels=arms, labels=NAMES
    ).stats("mean (sd)")
    own = study.correlations(["bill_length", "bill_depth"], stars=True, where=men)
    two = PENGUINS[PENGUINS["species"].isin(arms["species"])]
    same = ts.correlations(two, NAMES, where=men)
    assert own.cell("Bill depth", "1") == same.cell("Bill depth", "1") + "***"
    assert own.notes == (
        "Excluded: 34 subjects with another value of species.",
        "Pearson correlation of 134 subjects.",
        "* p < 0.05, ** p < 0.01, *** p < 0.001.",
    )


def test_two_tables_below_each_other() -> None:
    both = ts.combine({
        sex: ts.correlations(PENGUINS, NAMES, where={"sex": sex}, stars=True)
        for sex in ("Male", "Female")
    })  # fmt: skip
    assert [c.label for c in both._board.columns] == ["1", "2", "3", "4"]
    assert "Male: Pearson correlation of 168 subjects." in both.notes
    assert "* p < 0.05, ** p < 0.01, *** p < 0.001." in both.notes


@pytest.mark.parametrize(
    ("call", "said"),
    [
        (lambda: ts.correlations(PENGUINS, ["bill_length", "species"]),
         "species holds 'Adelie'.*Leave it out"),
        (lambda: ts.correlations(PENGUINS, "bill_length"), "two or more"),
        (lambda: ts.correlations(PENGUINS, ["bill_length", "bill_dept"]),
         "Did you mean 'bill_depth'"),
        (lambda: ts.correlations(PENGUINS, NAMES, method="pearsn"), "method="),
        (lambda: ts.correlations(PENGUINS, NAMES, triangle="left"), "triangle="),
        (lambda: ts.correlations(PENGUINS, NAMES, stars="yes"), "stars="),
        (lambda: ts.correlations(PENGUINS, NAMES).stats("mean (sd)"),
         "'mean'.*Use r, ci, p and n"),
        (lambda: ts.correlations(PENGUINS, NAMES).stats("ci"), "Write 'r ci'"),
        (lambda: ts.correlations(PENGUINS, NAMES, stars=True).stats("p"),
         "stars=True marks r"),
        (lambda: ts.correlations(PENGUINS, NAMES).p_values(), "stars=True"),
        (lambda: ts.correlations(PENGUINS, NAMES).plot(), "ts.plot.heatmap"),
        (lambda: ts.summary(PENGUINS, ["body_mass"]).stats("r"),
         "word of ts.correlations"),
        (lambda: ts.subject_data(PENGUINS.assign(id=PENGUINS.index), id="id")
         .correlations(NAMES, by="sex"), "where="),
    ],
)  # fmt: skip
def test_mistakes_stop_with_help(call: Any, said: str) -> None:
    with pytest.raises(InputError, match=f"(?s){said}"):
        call()


@pytest.mark.parametrize("wrong", [
    {"what": ".3f"},
    {"what": {"bill_depth": ".3f"}},
])  # fmt: skip
def test_precision_that_changes_nothing_says_what_to_write(
    wrong: dict[str, Any],
) -> None:
    table = ts.correlations(PENGUINS, NAMES)
    with pytest.warns(SummaryWarning, match=r'\.precision\(r="\.3f"\)'):
        table.precision(**wrong)
    changed = table.precision(r=".3f")
    assert changed.cell("2. Bill depth", "1") == "-0.235"


def test_stars() -> None:
    values = [0.0005, 0.001, 0.004, 0.01, 0.049, 0.05, float("nan")]
    assert [*map(stars, values)] == ["***", "**", "**", "*", "*", "", ""]
    assert stars(0.08, (0.1, 0.05)) == "*"
    assert note() == "* p < 0.05, ** p < 0.01, *** p < 0.001."
