"""``.show_fit()``: a line below a regression table that says how well it fits."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from reference import ARMS, HOME, VISITS

import tabsummary as ts
from tabsummary import InputError

DATA = HOME.parent / "docs/examples/data"
BIRTHS = pd.read_csv(DATA / "births.csv")
LUNG = pd.read_csv(DATA / "lung.csv")
WEIGHT = {"kind": "linear", "value": "birth_weight"}
LOW = {"kind": "logistic", "event": {"low_weight": "yes"}}
DEATH = {"kind": "cox", "time": "days", "event": {"died": 1}}


def model(data: Any, how: dict[str, Any], **more: Any) -> Any:
    names = ["age", "sex"] if data is LUNG else ["age", "smokes"]
    return ts.model(data, **how, **({"predictors": names} | more))


def fit_of(table: Any) -> Any:
    return table.tables["fit"].iloc[0]


def test_nothing_is_shown_if_nobody_asks() -> None:
    assert not any("N = " in note for note in model(BIRTHS, WEIGHT).notes)


def test_each_kind_of_model_has_its_own_statistics() -> None:
    linear = model(BIRTHS, WEIGHT)
    own = fit_of(linear)
    assert linear.show_fit().notes[-1] == (
        f"N = 189; R\u00b2 = {own['r_squared']:.3f}; adjusted R\u00b2 = "
        f"{own['adjusted_r_squared']:.3f}."
    )
    logistic = model(BIRTHS, LOW)
    area = fit_of(logistic)["roc_area"]
    want = f"N = 189; events = 59; area under the ROC curve = {area:.3f}."
    assert logistic.show_fit().notes[-1] == want
    assert model(LUNG, DEATH).show_fit().notes[-1] == "N = 228; events = 165."


def test_a_mixed_model_counts_subjects_and_records() -> None:
    table = ts.model(
        VISITS, kind="mmrm", value="change", time="visit", id="id",
        predictors=["arm*visit", "base"], levels={"arm": ARMS},
        reference={"arm": "Placebo"},
    )  # fmt: skip
    own = fit_of(table)
    want = f"Subjects = {own['subjects']}; records = {own['rows_used']}."
    assert want in table.show_fit().notes


def test_the_statistics_can_be_chosen() -> None:
    table = model(BIRTHS, LOW)
    own = fit_of(table)
    note = table.show_fit(["n", "aic", "r_squared"]).notes[-1]
    assert note == (
        f"N = 189; AIC = {own['aic']:.1f}; Cox-Snell R\u00b2 = {own['r_squared']:.3f}."
    )
    assert table.show_fit("bic").notes[-1] == f"BIC = {own['bic']:.1f}."
    assert table.show_fit(["AIC"]).notes[-1].startswith("AIC = ")


def test_the_last_step_counts_and_false_removes_the_line() -> None:
    table = model(LUNG, DEATH)
    assert table.show_fit().show_fit(False).notes == table.notes
    twice = table.show_fit().show_fit("n").notes
    assert twice == (*table.notes, "N = 228.")


def test_with_alone_the_line_names_its_model() -> None:
    note = model(BIRTHS, LOW, alone=True).show_fit("n").notes[-1]
    assert note == "Model with all predictors: N = 189."


def test_the_line_stays_with_p_values_and_in_a_combined_table() -> None:
    table = model(LUNG, DEATH).show_fit()
    assert "N = 228; events = 165." in table.p_values().notes
    both = ts.combine({"Death": table, "Again": model(LUNG, DEATH)}, beside=True)
    assert "Death: N = 228; events = 165." in both.notes


def test_a_model_of_another_package() -> None:
    smf = pytest.importorskip("statsmodels.formula.api")
    found = smf.ols("birth_weight ~ age", BIRTHS).fit()
    note = ts.model(found).show_fit().notes[-1]
    assert note == (
        f"N = 189; R\u00b2 = {found.rsquared:.3f}; adjusted R\u00b2 = "
        f"{found.rsquared_adj:.3f}."
    )


@pytest.mark.parametrize(
    ("what", "says"),
    [
        ("r_squared", "a cox model has no 'r_squared'. It has n, events"),
        ("aics", "'aics' is not known. Did you mean 'aic'"),
        ([], "the list is empty"),
        (3, "write True, False or a list"),
    ],
)
def test_errors(what: Any, says: str) -> None:
    with pytest.raises(InputError, match=says):
        model(LUNG, DEATH).show_fit(what)


def test_only_a_model_has_a_fit() -> None:
    with pytest.raises(AttributeError, match=r"ts\.model"):
        ts.summary(BIRTHS, "age").show_fit()
