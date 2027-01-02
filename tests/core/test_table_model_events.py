"""``event=["RESP24", "REMIT24"]``: one model for each outcome of yes and no."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from table_data import only_page, stops
from test_table_model import BIRTH, BIRTH_BY_5, LOW, check, shown

import tabsummary as ts

LIGHT = BIRTH["bwt"] < 3000
DATA = BIRTH_BY_5.assign(
    small=np.where(LIGHT, "Y", "N"), low_yes=BIRTH["low"] == 1,
)  # fmt: skip
LABELS = {"low": "Low weight", "small": "Below 3 kg"}
REST = {k: v for k, v in LOW.items() if k != "event"}


def birth(event: Any, data: Any = DATA, **said: Any) -> Any:
    table = ts.table(data, one_row_per_subject=True, labels=LABELS)
    return table.add_model("logistic", event=event, **{**REST, **said})


def test_one_model_for_each() -> None:
    """The same as one step for each, with the names of the outcomes as headings."""
    one = birth(["low", "small"])
    each = birth({"low": 1}, label="Low weight").add_model(
        "logistic", event={"small": "Y"}, **REST, label="Below 3 kg"
    )
    assert str(one) == str(each)
    names = [name for name, _ in shown(only_page(one))]
    assert names[0] == "Low weight"
    assert "Below 3 kg" in names


@pytest.mark.parametrize(
    ("said", "rows"),
    [
        ({"predictors": "age", "per": {"age": 5}}, ["age, per 5"]),
        ({"predictors": "age"}, ["age"]),
        ({"predictors": ["age", "smoke"], "show": "age", "per": {"age": 5},
          "reference": {"smoke": "no"}}, ["age, per 5"]),
        ({"predictors": "smoke", "reference": {"smoke": "no"}},
         ["smoke", "yes", "no"]),
    ],
    ids=["per", "number", "show", "class"],
)  # fmt: skip
def test_a_single_predictor_has_its_name_below_each_outcome(
    said: dict[str, Any], rows: list[str]
) -> None:
    """A number alone says nothing: of which predictor, and for which increase?"""
    words = {"classes": [], "reference": None, "stats": "estimate", **said}
    names = [name for name, _ in shown(only_page(birth(["low", "small"], **words)))]
    assert sorted(names) == sorted(["Low weight", *rows, "Below 3 kg", *rows])
    assert names[:2] == ["Low weight", rows[0]]


def test_a_slope_of_logarithms_names_its_predictor() -> None:
    table = ts.table(DATA, one_row_per_subject=True).add_model(
        "linear", value=["bwt", "lwt"], predictors="age", per={"age": 5}, log=True,
        classes=[], stats="estimate",
    )  # fmt: skip
    names = [name for name, _ in shown(only_page(table))]
    assert names == ["bwt", "age, per 5", "lwt", "age, per 5"]


def test_the_numbers_of_r() -> None:
    made = birth(["small", "low"])
    for column, level in [("age", None), ("race", "black"), ("smoke", "yes")]:
        name = f"birth {column} {level or ''}".strip()
        check(made, "model_tables", name, column, level, group="Low weight")


@pytest.mark.parametrize(
    "values",
    [("Y", "N"), ("Yes", "No"), ("yes", "no"), (1, 0), (1.0, 0.0), (True, False)],
)
def test_what_means_yes(values: tuple[Any, Any]) -> None:
    data = DATA.assign(small=[values[0] if x else values[1] for x in LIGHT])
    assert str(birth("small", data)) == str(birth({"small": "Y"}))


def test_a_name_and_a_dictionary_together() -> None:
    data = DATA.assign(ht=BIRTH["ht"].map({1: "yes", 0: "no"}))
    made = birth(["small", {"low": 1}, {"ht": "yes"}], data)
    names = [name for name, line in shown(only_page(made)) if not any(line)]
    assert [n for n in names if n not in ("race", "smoke")] == [
        "Below 3 kg", "Low weight: 1", "ht: yes",
    ]  # fmt: skip


def test_each_model_has_its_own_subjects() -> None:
    first = np.arange(len(DATA)) < 9
    lost = DATA.assign(small=DATA["small"].where(~first))
    notes = only_page(birth(["low", "small"], lost)).notes
    assert (
        "Model (Below 3 kg): 180 of 189 subjects. Missing values: Below 3 kg (9)."
        in notes
    )
    assert not [n for n in notes if n.startswith("Model (Low")]


def test_crude_and_adjusted_for_each() -> None:
    made = birth(["low", "small"], estimates=["crude", "adjusted"], stats="estimate")
    names = [name for name, _ in shown(only_page(made))]
    assert names.count("race") == 2
    assert "Crude" in str(made)


@pytest.mark.parametrize(
    ("event", "words"),
    [
        ("status", ["'Alive' and 'Dead'", r"event=\{'status': "]),
        (["low", "status"], ["status", "'Alive'"]),
        (["low", "low"], ["low", "twice"]),
        (["low", 3], ["event=", "3"]),
        ([], ["needs event="]),
        ("lo", ["no variable 'lo'"]),
        ("never", ["never", "nobody has the event"]),
        ("code", ["1 and 2"]),
    ],
)
def test_wrong_words(event: Any, words: list[str]) -> None:
    data = DATA.assign(
        status=np.where(LIGHT, "Dead", "Alive"), never="N", code=LIGHT + 1
    )
    stops(lambda: birth(event, data), *words)


def test_no_label_for_several_outcomes_stops() -> None:
    stops(lambda: birth(["low", "small"], label=False), "label=False", "names")


def test_a_label_stands_above_all_outcomes() -> None:
    (top, cells), *rows = shown(only_page(birth(["low", "small"], label="A")))
    assert (top, {*cells}) == ("A", {""})
    assert rows == shown(only_page(birth(["low", "small"])))


def test_a_cox_model_needs_the_value() -> None:
    """In ADaM data 1 means "censored", so a name alone could be read upside down."""
    lung = pd.DataFrame({"id": range(4), "t": [1, 2, 3, 4], "CNSR": [1, 0, 0, 1],
                         "x": [1.5, 2.5, 2.25, 4.75]})  # fmt: skip
    for event in ("CNSR", ["CNSR"]):
        stops(
            lambda event=event: ts.table(lung, id="id").add_model(
                "cox", time="t", event=event, predictors="x"
            ),
            "the one for censored",
        )
