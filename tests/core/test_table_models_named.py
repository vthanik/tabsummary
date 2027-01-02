"""``predictors={"Model 1": [...], "Model 2": [...]}``: the models of an article."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from table_data import only_page, row, stops
from test_table_model import BIRTH, BIRTH_BY_5, LOW, SCORES, check, headings, plain

import tabsummary as ts

MODELS = {"Model 1": ["smoke"], "Model 2": ["smoke", "age", "race"]}
SAID: dict[str, Any] = {"value": "score", "reference": {"arm": "Placebo"}}


def birth(data: Any = BIRTH_BY_5, **said: Any) -> Any:
    words = {**LOW, "predictors": MODELS, **said}
    return ts.table(data, one_row_per_subject=True).add_model("logistic", **words)


def linear(predictors: Any, data: Any = SCORES, **said: Any) -> Any:
    words = {**SAID, "stats": ["estimate (ci)", "p-value"], **said}
    return plain(data).add_model("linear", predictors=predictors, **words)


def test_both_models_of_r() -> None:
    made = birth()
    check(made, "model_tables", "birth alone smoke yes", "smoke", "yes",
          group="Model 1")  # fmt: skip
    for column, level in [("age", None), ("race", "black"), ("race", "other"),
                          ("smoke", "yes")]:  # fmt: skip
        name = f"birth {column} {level or ''}".strip()
        check(made, "model_tables", name, column, level, group="Model 2")


def test_a_predictor_that_a_model_does_not_have_is_empty() -> None:
    page = only_page(birth(stats="estimate"))
    assert headings(page) == ["Model 1 Odds ratio", "Model 2 Odds ratio"]
    assert [name for name, _ in page.rows] == [
        "smoke", "no", "yes", "age", "race", "black", "other", "white",
    ]  # fmt: skip
    assert row(page, "age")[0] == row(page, "white")[0] == ""
    assert all(row(page, "yes"))


def test_the_rows_follow_the_models() -> None:
    """In the order in which the predictors come up, also if no model has all."""
    page = only_page(linear({"A": ["weight"], "B": ["arm"], "C": ["arm", "weight"]}))
    assert [name for name, _ in page.rows] == ["weight", "arm", "Placebo", "Drug"]
    page = only_page(linear({"A": ["arm"], "B": ["weight"]}))
    assert [name for name, _ in page.rows] == ["arm", "Placebo", "Drug", "weight"]


def test_models_with_other_subjects_say_so() -> None:
    page = only_page(linear({"Model 1": ["arm"], "Model 2": ["arm", "weight"]}))
    assert (
        "The models do not have the same subjects: Model 1 9, Model 2 8, of 9 "
        "subjects. Missing values: weight (1)." in page.notes
    )


def test_show_names_the_others_of_each_model() -> None:
    page = only_page(linear(
        {"Model 1": "arm", "Model 2": ["arm", "weight"], "Model 3": ["weight", "arm"]},
        show="arm",
    ))  # fmt: skip
    assert [name for name, _ in page.rows] == ["arm", "Placebo", "Drug"]
    assert "Other terms in the model (Model 2): weight." in page.notes
    assert not [n for n in page.notes if "(Model 1)" in n]


def test_per_and_classes_belong_to_the_models_that_have_them() -> None:
    models = {"Model 1": ["smoke"], "Model 2": ["smoke", "age"], "Model 3": "ptl"}
    data = BIRTH.assign(ptl=BIRTH["ptl"].clip(upper=1))
    made = birth(data, predictors=models, per={"age": 5}, classes="ptl",
                 reference={"smoke": "no", "ptl": 0}, stats="estimate")  # fmt: skip
    names = [name for name, _ in only_page(made).rows]
    assert "age, per 5" in names
    assert names.count("ptl") == 1


def test_an_interaction_in_one_model_only() -> None:
    page = only_page(linear({"A": ["arm", "weight"], "B": ["arm*weight"]}))
    assert row(page, "Drug * weight")[0] == ""
    assert row(page, "Drug * weight")[2]
    notes = [n for n in page.notes if "interaction" in n]
    assert len(notes) == 1
    assert notes[0].startswith("B: arm * weight: interaction")


def test_the_model_for_visits() -> None:
    rng = np.random.default_rng(1)
    data = pd.concat([
        SCORES.assign(visit=v, score=rng.normal(size=len(SCORES))) for v in ("a", "b")
    ])  # fmt: skip
    made = plain(data).add_model(
        "mmrm", value="score", time="visit", reference={"arm": "Placebo"},
        predictors={"Model 1": ["arm*visit"], "Model 2": ["arm*visit", "age"]},
        classes=[], stats=["mean", "estimate"],
    )  # fmt: skip
    page = only_page(made)
    assert [name for name, _ in page.rows] == ["a", "Placebo", "Drug", "b",
                                              "Placebo", "Drug"]  # fmt: skip
    assert all(page.rows[2][1])
    assert "Model 2: Other terms in the model: age." in page.notes


def test_sites_of_one_model() -> None:
    """One level has no complete record in a model: its rows keep their order."""
    data = SCORES.assign(part=["a", "b", "c"] * 3)
    data["weight"] = data["weight"].where(data["part"] != "b")
    page = only_page(linear({"Model 1": ["part"], "Model 2": ["part", "weight"]},
                            data, reference={"part": "a"}))  # fmt: skip
    assert [name for name, _ in page.rows] == ["part", "a", "b", "c", "weight"]


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ({"predictors": {}}, ["predictors=: name the variables"]),
        ({"predictors": {"A": []}}, ["'A'", "no predictor"]),
        ({"predictors": {"": ["arm"]}}, ["name of each model"]),
        ({"predictors": {1: ["arm"]}}, ["name of each model"]),
        ({"predictors": {"A": ["arm"], "B": ["arn"]}}, ["no variable 'arn'"]),
        ({"predictors": {"A": ["arm"], "B": ["weight"]}, "show": "arm"},
         ["show=", "'B'"]),
        ({"predictors": {"A": ["arm"]}, "estimates": "crude"},
         ["estimates=", "predictors="]),
        ({"predictors": {"A": ["arm"]}, "reference": {"weight": 1}}, ["'weight'"]),
    ],
)  # fmt: skip
def test_wrong_words(said: dict[str, Any], words: list[str]) -> None:
    stops(lambda: linear(**said), *words)
