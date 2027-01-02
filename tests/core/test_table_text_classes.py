"""Text in a model: classes, or numbers that were read as text?

The same rule holds for ``predictors=`` of a model and ``covariates=`` of a comparison.
"""

from __future__ import annotations

import ast
import datetime as dt
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from table_data import only_page, stops

import tabsummary as ts

MEASURED = [
    ["<0.5", "1.2", "3.4"],
    [">100", "7"],
    ["<5", "7"],
    ["< 0,5", "1,2", "3a"],
    ["\u2264 0.5", "2", "3a"],
    ["<5", "3", "4"],  # the limit does not stand beside them
    ["0", "1", ">=3"],  # a gap: 2 is missing
    ["<1", "1", "3", ">3"],
    ["<2", "3", "4"],  # 2 is missing
    ["1", "2", ">3"],  # 3 is missing
    ["0.5", "1", ">=1.5"],  # no whole numbers
    ["<0.5", "0.5", ">1", "hemolyzed"],
]
"""A limit beside numbers, also among few different values."""
NUMBERS = [
    ["1", "2"],
    ["1", "2", "3", "4a"],  # exactly three of four
    ["0", "7,5", "12,5"],  # a decimal comma
    ["0", "1", "2", ">=3"],
]
"""Nearly all are numbers."""
CLASSES = [
    ["<65", "65 to 74", ">=75"],
    ["<65", ">=65"],
    ["1", "2", "3a"],
    ["0", "1+", "2+", "3+"],
    ["0", "1", ">=2"],
    ["1", "2", ">2"],
    ["<1", "1", "2"],
    ["0", "1-2", ">2"],
    ["0", "1 to 5", ">10"],
    ["0", "1 to <5", ">=5"],
    ["0", "1\u20132", "\u22653"],
    ["0", "<5", ">=5"],
    ["low", "high"],
]


def data(values: list[str]) -> pd.DataFrame:
    many = np.arange(60)
    return pd.DataFrame({
        "id": many, "arm": np.where(many % 2, "Drug", "Placebo"),
        "score": many % 7 + many % 2,
        "lab": [values[i // 2 % len(values)] for i in many],
    })  # fmt: skip


def model(values: list[str], **said: Any) -> Any:
    return ts.table(data(values), id="id").add_model(
        "linear", value="score", predictors="lab", reference={"lab": values[0]}, **said
    )


def comparison(values: list[str], levels: Any = None) -> Any:
    table = ts.table(data(values), id="id", columns="arm", levels=levels)
    table = table.add_summary("score", stats="mean")
    return table.add_comparison("difference", reference="Placebo", covariates="lab")


BOTH = pytest.mark.parametrize("step", [model, comparison])


@BOTH
@pytest.mark.parametrize("values", MEASURED, ids=" ".join)
def test_a_limit_beside_numbers_stops(
    step: Callable[..., Any], values: list[str]
) -> None:
    limit = next(x for x in values if x[0] in "<>\u2264")
    stops(lambda: step(values), "lab is text", f"'{limit}'", "limit of a measurement")


@BOTH
@pytest.mark.parametrize("values", NUMBERS, ids=" ".join)
def test_a_text_of_numbers_stops(step: Callable[..., Any], values: list[str]) -> None:
    stops(lambda: step(values), "lab is text", "all its values are numbers")


@BOTH
@pytest.mark.parametrize("values", CLASSES, ids=" ".join)
def test_classes_go_on_working(step: Callable[..., Any], values: list[str]) -> None:
    assert only_page(step(values)).rows


def test_a_decimal_comma_is_named() -> None:
    """Also "7,5" is a number, so nobody says that it is none."""
    stops(
        lambda: model(["0", "7,5", "12,5"]),
        "all its values are numbers, and '7,5' and '12,5' have a comma. Is it",
        "For a number write a decimal point in place of the comma and make the "
        "variable numeric",
    )
    with pytest.raises(ts.InputError) as found:
        model(["0", "7,5", "9", "low"])
    assert "These are not: 'low', and '7,5' has a comma." in str(found.value)
    assert "For a number repair these values first" in str(found.value)


def test_nothing_is_to_repair_in_texts_that_are_numbers() -> None:
    with pytest.raises(ts.InputError) as found:
        model(["1", "2", "10"])
    assert str(found.value).endswith(
        "For a number make the variable numeric, such as .astype(float)."
    )


def test_the_word_for_a_class_runs() -> None:
    values = ["<0.5", "1.2", "3.4"]
    stops(lambda: model(values), r"classes=\['lab'\]")
    assert only_page(model(values, classes=["lab"])).rows
    stops(lambda: comparison(values), "covariates=",
          r"table\(\), levels=\{'lab': \['<0.5', '1.2', '3.4'\]\}")  # fmt: skip
    assert only_page(comparison(values, {"lab": values})).rows


def test_an_interaction_of_covariates() -> None:
    table = ts.table(data(["1", "2"]), id="id", columns="arm").add_summary("score")
    stops(
        lambda: table.add_comparison(
            "difference", reference="Placebo", covariates="arm*lab"
        ),
        "covariates=: lab is text",
    )


def test_a_date_is_no_covariate() -> None:
    days = [dt.date(2026, 1, 1 + i % 20) for i in range(60)]
    table = ts.table(data(["a"]).assign(day=days), id="id", columns="arm")
    table = table.add_summary("score")
    stops(
        lambda: table.add_comparison(
            "difference", reference="Placebo", covariates="day"
        ),
        "covariates=: day is a date",
    )


# ---- a column of categories is a class already


def typed(kind: str, values: list[Any]) -> Any:
    """The same data, with ``lab`` in a type for classes."""
    frame = data([str(x) for x in values])
    if kind == "pandas":
        return frame.assign(lab=pd.Categorical(frame["lab"]))
    if kind == "pandas, ordered":
        up = pd.Categorical(frame["lab"], [str(x) for x in values], ordered=True)
        return frame.assign(lab=up)
    if kind == "pandas, numbers":
        return frame.assign(lab=pd.Categorical(frame["lab"].astype(int)))
    other = pl.Categorical if kind == "polars" else pl.Enum([str(x) for x in values])
    return pl.from_pandas(frame).with_columns(pl.col("lab").cast(other))


KINDS = pytest.mark.parametrize(
    "kind",
    ["pandas", "pandas, ordered", "pandas, numbers", "polars", "polars, Enum"],
)


@KINDS
def test_categories_are_classes_in_a_model(kind: str) -> None:
    said = {"value": "score", "predictors": "lab"}
    new = ts.table(typed(kind, [1, 2, 3]), id="id").add_model(
        "linear", reference={"lab": 1 if "numbers" in kind else "1"}, **said
    )
    assert str(new) == str(model(["1", "2", "3"], classes=["lab"]))


@KINDS
def test_categories_are_classes_of_a_comparison(kind: str) -> None:
    """The middle class is far from the line, and the treatments differ in it."""
    many = np.arange(60)
    score = many % 7 + 9 * (many // 2 % 3 == 1)
    safe = np.where((many % 2 == 1) & (many // 2 % 3 == 1) & (many > 20), "N", "Y")

    def compare(frame: Any, levels: Any = None) -> str:
        if isinstance(frame, pl.DataFrame):
            new = frame.with_columns(score=pl.Series(score), safe=pl.Series(safe))
        else:
            new = frame.assign(score=score, safe=safe)
        people = ts.subject_data(new, id="id", by="arm", where={"safe": "Y"})
        table = people.table(levels=levels).add_summary("score", stats="mean")
        return str(
            table.add_comparison("difference", reference="Placebo", covariates="lab")
        )

    texts = data(["1", "2", "3"])
    numbers = texts.assign(lab=texts["lab"].astype(int))
    want = compare(texts, {"lab": ["1", "2", "3"]})
    assert compare(typed(kind, [1, 2, 3])) == want
    assert compare(numbers) != want


def test_the_order_of_the_categories_holds_for_columns_of_the_subjects() -> None:
    """The records have no column ``lab``: it comes from the subject data."""
    frame = data(["1", "2", "3"])
    frame["lab"] = pd.Categorical(frame["lab"].astype(int), [3, 1, 2], ordered=True)
    records = frame[["id", "score"]].rename(columns={"score": "value"})
    table = ts.subject_data(frame, id="id").table(records)
    table = table.add_model(
        "linear", value="value", predictors="lab", reference={"lab": 1}
    )
    names = [line.strip()[:1] for line in str(table).splitlines()]
    assert [x for x in names if x in "123" and x] == ["3", "1", "2"]


# ---- a mixed text that runs is named


MIXED = ["BLQ", "1.0", "0.5"]
SAYS = "lab is used as classes (0.5, 1.0 and BLQ)."


def test_a_text_with_numbers_says_that_it_is_used_as_classes() -> None:
    assert SAYS in only_page(comparison(MIXED)).notes
    numbers = {"value": "score", "predictors": ["lab", "arm"]}
    table = ts.table(data(MIXED), id="id")
    hidden = table.add_model("linear", show="arm", reference={"arm": "Drug"}, **numbers)
    assert SAYS in only_page(hidden).notes


def test_a_text_says_nothing_if_its_classes_are_known() -> None:
    """They print, the user listed them, or they hold no number."""
    for table in (
        model(MIXED),
        comparison(MIXED, {"lab": MIXED}),
        comparison(["low", "high"]),
        comparison(["<65", "65 to 74", ">=75"]),
    ):
        assert "used as classes" not in " ".join(only_page(table).notes)


# ---- the list that a message proposes


def proposed(values: list[str]) -> Any:
    with pytest.raises(ts.InputError) as found:
        comparison(values)
    said = str(found.value).split("levels=", 1)[1].split("}", 1)[0]
    return ast.literal_eval(said + "}")["lab"]


def test_the_proposed_order_is_that_of_the_numbers() -> None:
    assert proposed(["64", "101", "9", "-2", "58"]) == ["-2", "9", "58", "64", "101"]
    assert proposed([">100", "7", "<0.5"]) == ["<0.5", "7", ">100"]
    values = ["2", "1", "0"]
    assert only_page(comparison(values, {"lab": proposed(values)})).rows


def test_many_values_are_not_listed() -> None:
    many = [str(x) for x in range(11)]
    stops(lambda: comparison(many), "covariates=", 'astype\\("category"\\)',
          r"cast\(pl.Categorical\)")  # fmt: skip
    assert proposed(many[:10]) == many[:10]


# ---- who decides


def test_only_the_records_that_are_used_decide() -> None:
    def fit(values: list[str], excluded: list[str]) -> Any:
        frame = data(values)
        frame["visit"] = np.where(frame["lab"].isin(excluded), "Week 4", "Week 2")
        people = ts.subject_data(frame[["id", "arm"]], id="id")
        table = people.table(frame, where={"visit": "Week 2"})
        return table.add_model(
            "linear", value="score", predictors="lab", reference={"lab": "1"}
        )

    stops(lambda: fit(["1", "2", "3", "low", "high"], ["low", "high"]),
          "all its values are numbers")  # fmt: skip
    assert only_page(fit(["1", "2", "3", "4", "low"], ["2", "3", "4"])).rows


def test_levels_make_classes_of_a_text_for_a_model() -> None:
    table = ts.table(data(["1", "2"]), id="id", levels={"lab": ["1", "2"]})
    said = {"value": "score", "predictors": "lab", "reference": {"lab": "1"}}
    new = table.add_model("linear", **said)
    assert str(new) == str(model(["1", "2"], classes=["lab"]))
