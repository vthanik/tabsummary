"""What people ask for in tables: one test for each wish."""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
import pytest

import tabsummary as ts

DATA = pd.DataFrame(
    {
        "id": range(12),
        "arm": ["Drug", "Placebo"] * 6,
        "age": [51.5, None, 63, 44, 66, 57.25, 70, 61, 48, 59, 65, 52],
        "bmi": [21.5, 24, 23, 24.5, 26, 27.25, 20, 21, 28, 29, 25, 22],
        "dose": ["0.5 mg", "1.5 mg", None] * 4,
        "sex": list("MFMFFMFMFMFM"),
    }
)


def table(**words: Any) -> Any:
    return ts.summary(DATA, ["age", "bmi", "sex"], by="arm", **words)


def labels(result: Any) -> list[str]:
    return [*result.frame["label"]]


# ---- the row of missing values


@pytest.mark.parametrize("stats", [None, ["n", "mean (sd)"], ["mean (sd)", "median"]])
@pytest.mark.parametrize("missing", [True, "Not known", ["age"]])
def test_who_asks_for_the_missing_row_gets_it(stats: Any, missing: Any) -> None:
    made = table(missing=missing)
    made = made if stats is None else made.stats(stats)
    label = missing if isinstance(missing, str) else "Missing"
    assert labels(made).count(label) == 1  # only age has a missing value
    assert made.cell(f"age > {label}", "Placebo") == "1"
    assert made.cell(f"age > {label}", "Drug") == "0"


def test_nobody_asks_and_n_says_it() -> None:
    for missing in (None, False, ["bmi"], ["sex"]):
        made = table(missing=missing)
        assert "Missing" not in labels(made)
        assert not any("missing" in note for note in made.notes)


def test_a_table_that_counts_the_missing_does_it_once() -> None:
    made = table(missing=True).stats(["n", "mean (sd)", "missing"])
    assert labels(made).count("Missing") == 2  # one for age and one for bmi


# ---- an own test


@pytest.mark.parametrize(
    ("result", "said"),
    [(None, "None"), ("x", "'x'"), (1.5, "1.5"), (-0.1, "-0.1"), ((1.2, 0.3), "0.3")],
)
def test_an_own_test_must_return_a_p_value(result: Any, said: str) -> None:
    def my_test(*_: Any) -> Any:
        return result

    with pytest.raises(ts.InputError, match=r"my test.*between 0 and 1") as error:
        table().p_values({"age": my_test})
    assert said in str(error.value)


def test_an_own_test_may_say_that_it_is_not_known() -> None:
    made = table().p_values(lambda *_: float("nan"))
    assert "0" not in "".join(made.frame[made.frame.columns[-1]])


# ---- no p-value for one column


def test_no_p_value_for_one_column() -> None:
    full, less = table().p_values(), table().p_values({"age": False})
    p = full.frame.columns[-1]
    was, now = full.frame[p], less.frame[p]
    assert was[0] != "" and now[0] == ""
    assert [*was[1:]] == [*now[1:]]
    assert {*less.tables["tests"]["column"]} == {"bmi", "sex"}


def test_a_column_without_a_test_does_not_count_in_a_correction() -> None:
    words: Any = {"correct_for": "bonferroni", "family": "rows"}
    two = ts.summary(DATA, ["bmi", "sex"], by="arm").p_values(**words)
    made = table().p_values({"age": False}, **words)
    p = made.frame.columns[-1]
    assert [x for x in made.frame[p] if x] == [x for x in two.frame[p] if x]


@pytest.mark.parametrize(
    "more",
    [
        {}, {"stars": True}, {"correct_for": "holm", "family": "rows"},
        {"letters": "tukey"},
    ],
)  # fmt: skip
def test_no_column_with_a_p_value_is_no_error(more: Any) -> None:
    off = table().p_values({"age": False, "bmi": False, "sex": False}, **more)
    assert str(off) == str(table())
    alone = ts.summary(DATA, "age", by="arm").compare()
    assert str(alone.p_values({"age": False})) == str(alone)


@pytest.mark.parametrize(
    ("result", "prints"),
    [(1.0000000000000002, ">0.999"), (-1e-17, "<0.001"), (1 + 1e-9, ">0.999")],
)
def test_an_own_test_may_miss_its_end_by_rounding(result: float, prints: str) -> None:
    one = ts.summary(DATA, "age", by="arm").stats("mean").p_values(lambda _: result)
    assert one.frame[one.frame.columns[-1]][0] == prints
    (p,) = (r["value"] for r in one._board.numbers if r["statistic"] == "p")
    assert 0 <= p <= 1


def test_false_is_only_for_a_column() -> None:
    with pytest.raises(ts.InputError, match="there is no test False"):
        table().p_values(False)  # type: ignore[arg-type]


# ---- the decimal comma


def test_numbers_have_a_decimal_comma() -> None:
    made = table().compare("Placebo").p_values().texts(decimal_mark=",")
    plain = table().compare("Placebo").p_values()
    for name in plain.frame.columns[2:]:
        for old, new in zip(plain.frame[name], made.frame[name], strict=True):
            assert "." not in new
            assert new == old.replace(", ", "; ").replace(".", ",")
    assert made.cell("age > Min, Max", "Drug") == "48,0; 70,0"
    assert "label" in made.frame and labels(made) == labels(plain)
    assert [*made.numbers["value"].dropna()] == [*plain.numbers["value"].dropna()]


def test_the_texts_of_the_data_keep_their_points() -> None:
    data = DATA.assign(site=["01.101", "02.202"] * 6)
    made = ts.summary(data, ["dose", "age"], by="arm").texts(decimal_mark=",")
    assert {"0.5 mg", "1.5 mg"} <= {*labels(made)}
    for value, kept in (("site", "01.101"), ("bmi", "21,5")):
        rows = ts.listing(data, value, rows="id", within="site", columns="sex")
        printed = rows.texts(decimal_mark=",").frame.to_numpy().ravel()
        assert kept in printed and "01,101" not in printed and "21.5" not in printed


def test_notes_and_limits_get_the_comma_too() -> None:
    made = table().p_values(stars=True).texts(decimal_mark=",")
    said = " ".join(made.notes)
    assert "0,05" in said and "0.05" not in said


def test_own_texts_stay_as_they_are_written() -> None:
    made = table().texts({"Median": "Median (v1.2)"}, decimal_mark=",")
    assert "Median (v1.2)" in labels(made)
    assert made.cell("age > Median (v1.2)", "Drug").count(",") == 1


def test_the_comma_reaches_every_table_and_figure_of_a_study() -> None:
    study = ts.subject_data(DATA, id="id", by="arm").texts(decimal_mark=",")
    assert "," in study.summary(["bmi"]).cell("Mean (SD)", "Drug")
    both = ts.combine([study.summary(["bmi"]), study.summary(["age"])])
    assert "." not in "".join(both.frame.iloc[:, 2:].to_numpy().ravel())
    again = ts.combine([ts.summary(DATA, ["bmi"], by="arm")]).texts(decimal_mark=",")
    assert "." not in "".join(again.frame.iloc[:, 2:].to_numpy().ravel())
    plot = study.summary(["bmi"]).compare("Placebo", "difference").plot()
    page = plot._layout_of()
    printed = [
        "".join(r.text for r in t.line) for t in page.texts if t.part != "footnote"
    ]
    assert any("," in t for t in printed) and not any(
        "." in t for t in printed if any(c.isdigit() for c in t)
    )


def test_polars_and_pandas_say_the_same() -> None:
    made = [
        ts.summary(d, ["age"], by="arm", missing=True).texts(decimal_mark=",").frame
        for d in (DATA, pl.from_pandas(DATA))
    ]
    assert made[0].to_dict("list") == made[1].to_dict(as_series=False)


def test_a_wrong_decimal_mark() -> None:
    with pytest.raises(ts.InputError, match="decimal_mark"):
        table().texts(decimal_mark=";")  # type: ignore[arg-type]
    with pytest.raises(ts.InputError, match="write the text"):
        table().texts()


@pytest.mark.parametrize(
    ("text", "new"),
    [
        ("1,234.5 (0.12)", "1.234,5 (0,12)"),
        ("1.2, 3.4", "1,2; 3,4"),
        ("12, NE", "12; NE"),
        ("<0.001", "<0,001"),
        ("0.1, \N{MINUS SIGN}0.5", "0,1; \N{MINUS SIGN}0,5"),
        ("26.1.2", "26.1.2"),
        ("12 (13.9%)", "12 (13,9%)"),
        ("2024-01-05", "2024-01-05"),
    ],
)
def test_one_text(text: str, new: str) -> None:
    from tabsummary._print import with_comma

    assert with_comma(text) == new
