"""``per={"age": 10}``: the estimate for an increase of 10."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from table_data import everything, only_page, row, stops
from test_table_model import BIRTH, LOW, LUNG, SCORES, check, number

import tabsummary as ts

SAID: dict[str, Any] = {"value": "score", "predictors": "weight"}


def linear(data: Any = SCORES, labels: Any = None, **said: Any) -> Any:
    words = {**SAID, "stats": ["estimate (ci)", "p-value"], **said}
    return ts.table(data, id="id", labels=labels).add_model("linear", **words)


def test_the_odds_ratio_of_r_for_five_years() -> None:
    made = ts.table(BIRTH, one_row_per_subject=True).add_model(
        "logistic", **LOW, per={"age": 5}
    )
    check(made, "model_tables", "birth age", "age", None, within="age per 5")
    check(made, "model_tables", "birth smoke yes", "smoke", "yes")
    assert "age, per 5" in [label for label, _ in only_page(made).rows]


def test_a_slope_by_least_squares() -> None:
    known = SCORES.dropna(subset=["weight"])
    slope = np.polyfit(known["weight"], known["score"], 1)[0]
    one, ten = linear(), linear(per={"weight": 10})
    assert number(one.numbers, "estimate", "weight", None) == pytest.approx(slope)

    def both(name: str) -> tuple[float, float]:
        ours = number(one.numbers, name, "weight", None)
        return ours, number(ten.numbers, name, "weight", None, "weight per 10")

    for name in ("estimate", "conf_low", "conf_high"):
        small, large = both(name)
        assert large == pytest.approx(10 * small)
    small, large = both("p_value")
    assert large == pytest.approx(small)
    assert {*ten.numbers["within"]} == {"weight per 10"}


@pytest.mark.parametrize(
    ("label", "amount", "printed"),
    [
        ("Weight (kg)", 10, "Weight (kg), per 10"),
        ("Weight, per 10 kg", 10, "Weight, per 10 kg"),
        ("Weight, per 10 kg", 100, "Weight, per 10 kg, per 100"),
        ("Weight (kg)", 0.5, "Weight (kg), per 0.5"),
        ("Weight (kg)", 1000000.0, "Weight (kg), per 1000000"),
    ],
)
def test_the_row_names_the_increase(label: str, amount: Any, printed: str) -> None:
    page = only_page(linear(labels={"weight": label}, per={"weight": amount}))
    assert [name for name, _ in page.rows] == [printed]


def test_the_notes_say_the_same_increase() -> None:
    both = {"predictors": ["arm", "weight"], "reference": {"arm": "Placebo"}}
    general = "Numeric predictors: change in the outcome per unit increase."
    assert general in everything(only_page(linear(**both)))
    assert "unit increase" not in everything(
        only_page(linear(**both, per={"weight": 10}))
    )
    page = only_page(linear(predictors=["age"], classes=[], per={"age": 10}))
    assert (
        "age is a number in the model: the estimate belongs to an increase of 10."
        in page.notes
    )
    page = only_page(linear(**{**both, "predictors": ["arm", "weight", "bmi"]},
                            data=SCORES.assign(bmi=np.arange(9) ** 2 / 7),
                            per={"weight": 10}))  # fmt: skip
    assert "bmi: change in the outcome per unit increase." in page.notes


def test_an_interaction_with_a_number() -> None:
    """3 kg more for each point: the difference of two slopes, times 10."""
    said = {"predictors": ["arm*weight"], "reference": {"arm": "Placebo"}}
    page = only_page(linear(**said, per={"weight": 10}, stats="estimate"))
    slopes = {
        arm: np.polyfit(own["weight"], own["score"], 1)[0]
        for arm, own in SCORES.dropna(subset=["weight"]).groupby("arm")
    }
    found = float(row(page, "Drug * weight, per 10")[0])
    assert found == pytest.approx(10 * (slopes["Drug"] - slopes["Placebo"]), abs=0.05)


def test_a_slope_of_logarithms() -> None:
    page = only_page(linear(log=True, per={"weight": 10}))
    assert (
        "Slope: the change of the logarithm of the value for the increase beside the "
        "name." in page.notes
    )


@pytest.mark.parametrize(
    ("per", "words"),
    [
        (10, ["per=", r"per=\{'weight': 10\}"]),
        ({"weigt": 10}, ["'weigt' is not one of the predictors", "weight"]),
        ({"arm": 10}, ["per=: arm is a class"]),
        ({"weight": 0}, ["above 0", "not 0"]),
        ({"weight": -1}, ["above 0"]),
        ({"weight": "10"}, ["above 0", "'10'"]),
        ({"weight": True}, ["above 0"]),
        ({"weight": float("nan")}, ["above 0"]),
        ({"age": 10}, ["per=: age does not print"]),
    ],
)
def test_wrong_words(per: Any, words: list[str]) -> None:
    said = {"predictors": ["arm", "weight", "age"], "classes": [],
            "reference": {"arm": "Placebo"}, "show": ["arm", "weight"]}  # fmt: skip
    stops(lambda: linear(**said, per=per), *words)
    with pytest.raises(ts.InputError):  # at the call
        linear(**said, per=per)


def test_a_hazard_ratio_of_r_for_ten_years() -> None:
    people = ts.table(
        LUNG, one_row_per_subject=True, levels={"sex": {"Men": 1, "Women": 2}}
    )
    made = people.add_model(
        "cox", time="time", event={"event": 1}, predictors=["sex", "age"],
        classes="sex", reference={"sex": "Men"}, per={"age": 10},
    )  # fmt: skip
    check(made, "model_tables", "lung age", "age", None, within="age per 10")
    check(made, "model_tables", "lung sex Women", "sex", "Women")
