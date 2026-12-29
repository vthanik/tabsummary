"""``ts.model(fit)``: models that statsmodels, lifelines or ``ts.stat`` fitted.

The numbers of the models themselves are checked against R in ``test_model.py``. Here:
is every number the one of the model that was handed over, and what stops.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
import pytest
from reference import ADAS, HOME, LUNG, line
from reference import text as printed

import tabular_summary as ts

BIRTH = pd.read_csv(HOME / "data/models_birth.csv")
smf = pytest.importorskip("statsmodels.formula.api")
sm = pytest.importorskip("statsmodels.api")


def birth(way: str = "low ~ age + race + smoke", **more: Any) -> Any:
    return smf.logit(way, BIRTH).fit(disp=0, **more)


def labels(table: ts.Result) -> list[str]:
    return [row[0] for row in printed(table)]


# ---- which numbers


def test_the_category_without_a_coefficient_is_the_reference() -> None:
    fit = birth()
    table = ts.model(fit, per={"age": 10})
    assert labels(table)[:4] == ["race", "  black", "  other", "  white"]
    found = table.tables["odds ratios"]
    white = line(found, level="white")
    assert white["reference"] == "black"
    assert white["estimate"] == pytest.approx(np.exp(fit.params["race[T.white]"]))
    age = line(found, column="age")
    limits = np.exp(10 * fit.conf_int().loc["age"])
    assert age["estimate"] == pytest.approx(np.exp(10 * fit.params["age"]))
    assert [age["conf_low"], age["conf_high"]] == pytest.approx([*limits])
    assert age["p_value"] == pytest.approx(fit.pvalues["age"])
    assert printed(ts.model(fit, reference={"race": "black"}, per={"age": 10})) == (
        printed(table)
    )


def test_rows_and_events_of_each_category() -> None:
    rows = {row[0].strip(): row[1:3] for row in printed(ts.model(birth()))}
    for race, own in BIRTH.groupby("race"):
        assert rows[str(race)] == [str(len(own)), str(own["low"].sum())]


def test_the_order_of_the_data_wins() -> None:
    order = ["white", "other", "black"]
    data = BIRTH.assign(race=pd.Categorical(BIRTH["race"], order))
    table = ts.model(smf.logit("low ~ race", data).fit(disp=0))
    assert labels(table) == ["race", *(f"  {x}" for x in order)]
    assert printed(table)[1][3] == "reference"


def test_a_model_without_its_data() -> None:
    """Columns of zeros and ones: the table knows the names, not the categories."""
    x = pd.DataFrame({"const": 1.0, "women": (LUNG["sex"] == 2).astype(float)})
    fit = sm.OLS(LUNG["time"].to_numpy(float), x).fit()
    table = ts.model(fit, confidence=0.9)
    row = line(table.tables["estimates"])
    men, women = (LUNG[LUNG["sex"] == k]["time"] for k in (1, 2))
    assert row["column"] == "women"
    assert row["estimate"] == pytest.approx(women.mean() - men.mean())
    low, high = fit.conf_int(0.1).loc["women"]
    assert (row["conf_low"], row["conf_high"]) == pytest.approx((low, high))
    assert "t confidence limits" in table.notes[0]


def test_events_of_a_hazard_model_are_those_of_its_status() -> None:
    fit = smf.phreg("time ~ C(sex) + age", LUNG, status=LUNG["event"]).fit()
    table = ts.model(fit)
    rows = {row[0].strip(): row[1:3] for row in printed(table)}
    assert rows["1"] == ["137", "111"]
    assert rows["2"] == ["90", "53"]
    assert rows["age"] == ["227", "164"]
    found = line(table.tables["hazard ratios"], column="sex")
    assert found["estimate"] == pytest.approx(np.exp(fit.params[0]))


def test_means_of_a_model_of_our_own() -> None:
    columns = {"arm": ADAS["arm"], "base": ADAS["base"]}
    fit = ts.stat.linear(ADAS["change"], columns, reference={"arm": "Placebo"})
    table = ts.model(fit, means="arm")
    cells = {row[0].strip(): row[2] for row in printed(table)}
    for one in fit.adjusted_means("arm"):
        want = f"{one.estimate:.2f} ({one.conf_low:.2f}, {one.conf_high:.2f})"
        assert cells[str(one.level)] == want


# ---- what the reader must know


def test_a_model_that_did_not_converge() -> None:
    x = pd.DataFrame({"const": 1, "x": [0, 0, 1, 1, 1, 0]})
    family = sm.families.Binomial()
    fit = sm.GLM([1, 0, 1, 0, 1, 1], x, family=family).fit(maxiter=1)
    said = "The model did not converge. Do not use these estimates."
    assert said in ts.model(fit).notes


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("steps", [1, 35])
def test_convergence_of_a_logit(steps: int) -> None:
    fit = birth("low ~ age", maxiter=steps)
    table = ts.model(fit)
    assert bool(line(table.tables["fit"])["converged"]) is (steps == 35)
    said = "The model did not converge. Do not use these estimates."
    assert (said in table.notes) is (steps == 1)


@pytest.mark.parametrize("how", ["two columns", "weights"])
def test_counts_of_a_model_of_grouped_data(how: str) -> None:
    family = sm.families.Binomial()
    if how == "two columns":  # 22 of 40 subjects with the event
        x = pd.DataFrame({"const": 1, "x": [0, 1, 0, 1]})
        y = np.array([[3, 7], [6, 4], [5, 5], [8, 2]])
        fit, want = sm.GLM(y, x, family=family).fit(), ["40", "22"]
    else:  # 9 of 20
        x = pd.DataFrame({"const": 1, "x": [0, 0, 1, 1]})
        fit = sm.GLM([1, 0, 1, 0], x, family=family, freq_weights=[3, 7, 6, 4]).fit()
        want = ["20", "9"]
    assert printed(ts.model(fit))[-1][1:3] == want


def test_the_note_names_the_test_that_was_asked_for() -> None:
    data = pd.DataFrame({"x": [1, 2, 3, 4, 5, 6, 7, 8], "e": [0, 0, 1, 0, 1, 1, 0, 1]})
    table = ts.model(data, kind="logistic", event={"e": 1}, predictors=["x"])
    assert "Wald tests, type 3" in table.p_values().notes[-1]
    said = (
        "p-value in each row: Wald test. Overall p-value: likelihood ratio test, type "
        "3."
    )
    assert table.p_values("likelihood ratio").notes[-1].endswith(said)
    how = ts.logistic(test="likelihood ratio")
    alike = ts.model(data, kind=how, event={"e": 1}, predictors=["x"])
    each = "Wald confidence limits. p-value in each row: Wald test."
    assert alike.notes[-1].endswith(each)
    assert alike.p_values().notes[-1].endswith(said)
    assert "Wald confidence limits" in table.p_values("likelihood ratio").notes[-1]


def test_categories_of_grouped_data_count_subjects() -> None:
    data = pd.DataFrame({"arm": ["A", "A", "B", "B"], "e": [1, 0, 1, 0]})
    fit = smf.glm(
        "e ~ arm", data, family=sm.families.Binomial(), freq_weights=[3, 7, 6, 4]
    ).fit()
    rows = [
        line[1:3] for line in printed(ts.model(fit)) if line[0].strip() in ("A", "B")
    ]
    assert rows == [["10", "3"], ["10", "6"]]


def test_a_model_without_convergence_says_nothing_about_it() -> None:
    data = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0], "y": [1.1, 1.9, 3.2, 3.9]})
    fit = smf.ols("y ~ x", data).fit()
    assert line(ts.model(fit).tables["fit"])["converged"] is None


@pytest.mark.parametrize("how", ["probit", "cloglog"])
def test_another_link_has_no_odds_ratios(how: str) -> None:
    data = pd.DataFrame({"x": [1, 2, 3, 4, 5, 6, 7, 8], "e": [0, 0, 1, 0, 1, 1, 0, 1]})
    if how == "probit":
        fit, said = smf.probit("e ~ x", data).fit(disp=0), "no odds ratios"
    else:
        family = sm.families.Binomial(sm.families.links.CLogLog())
        fit, said = smf.glm("e ~ x", data, family=family).fit(), "link CLogLog"
    with pytest.raises(ts.InputError, match=said):
        ts.model(fit, kind="logistic")


# ---- what stops


@pytest.mark.parametrize(
    ("said", "message"),
    [
        ({"event": {"low": 1}}, "event=: this model is fitted already"),
        ({"kind": "logit"}, "kind= must be one of"),
        ({"per": {"race": 5}}, "per= is for numbers, and race is a category"),
        ({"per": {"ages": 5}}, "'ages' is not one of the predictors. Did you mean"),
        ({"reference": {"race": "white"}}, "'white' has a coefficient of its own"),
        ({"reference": {"age": 20}}, "age is a number in this model"),
    ],
)
def test_words_that_do_not_fit(said: dict[str, Any], message: str) -> None:
    with pytest.raises(ts.InputError, match=message):
        ts.model(birth(), **said)


def test_models_that_cannot_be_read() -> None:
    lifelines = pytest.importorskip("lifelines")
    data = BIRTH.assign(code=BIRTH["race"].astype("category").cat.codes)
    many = smf.mnlogit("code ~ age", data).fit(disp=0)
    for fit, more, message in [
        (smf.logit("low ~ age", BIRTH), {}, r"not fitted yet. Write .fit\(\)"),
        (lifelines.CoxPHFitter(), {}, r"not fitted yet. Write fitter.fit"),
        (lifelines.KaplanMeierFitter(), {}, "CoxPHFitter of lifelines, not 'Kaplan"),
        (3, {}, "a fitted model of statsmodels, lifelines or ts.stat, not 'int'"),
        (many, {}, "does not know this model, MNLogit"),
        (many, {"kind": "logistic"}, "one outcome, not several"),
    ]:
        with pytest.raises(ts.InputError, match=message):
            ts.model(fit, **more)


def test_words_that_do_not_fit_a_model_of_our_own() -> None:
    fit = ts.stat.linear(ADAS["change"], {"base": ADAS["base"]})
    with pytest.raises(ts.InputError, match=r"belong into the call of ts\.stat"):
        ts.model(fit, per={"base": 5})
    with pytest.raises(ts.InputError, match="this model has 95% intervals"):
        ts.model(fit, confidence=0.9)
    fit = ts.stat.cox(
        LUNG["time"], LUNG["event"], LUNG[["sex"]], levels={"sex": [1, 2]}
    )
    with pytest.raises(ts.InputError, match=r"means=.*'cox'.*\.compare_means\('sex'\)"):
        ts.model(fit, means="sex")


def test_lifelines_knows_the_category_without_a_coefficient() -> None:
    lifelines = pytest.importorskip("lifelines")
    data = LUNG[["time", "event", "age", "sex", "part"]]
    fit = lifelines.CoxPHFitter().fit(
        data, "time", "event", formula="age + C(sex) + C(part, contr.treatment('b'))"
    )
    table = ts.model(fit)
    rows = {r[0].strip(): r[3] for r in printed(table)}
    assert [r[0] for r in printed(table)] == [
        "age", "sex", "  1", "  2", "part", "  a", "  b", "  c",
    ]  # fmt: skip
    assert rows["1"] == rows["b"] == "reference"
    found = table.tables["hazard ratios"]
    assert line(found, level="2")["reference"] == "1"
    assert line(found, level="c")["reference"] == "b"
    plain = lifelines.CoxPHFitter().fit(data[["time", "event", "age"]], "time", "event")
    assert [r[0] for r in printed(ts.model(plain))] == ["age"]


def test_a_model_of_statsmodels_brings_its_r_squared() -> None:
    fit = smf.ols("change ~ base + C(arm)", ADAS).fit()
    row = line(ts.model(fit).tables["fit"])
    assert row["r_squared"] == pytest.approx(fit.rsquared)
    assert row["adjusted_r_squared"] == pytest.approx(fit.rsquared_adj)
    assert row["residual_sd"] == pytest.approx(math.sqrt(fit.mse_resid))
    family = sm.families.Binomial()
    grouped = smf.glm("low ~ age", BIRTH, family=family).fit()
    for logit in (birth("low ~ age"), grouped):
        row = line(ts.model(logit).tables["fit"])
        want = 1 - math.exp(2 * (logit.llnull - logit.llf) / 189)
        assert row["r_squared"] == pytest.approx(want)
        assert pd.isna(row["residual_sd"])


def test_a_model_of_ts_stat_has_the_tables_of_ts_model() -> None:
    columns = {"base": ADAS["base"], "arm": ADAS["arm"]}
    ours = ts.model(ADAS, kind="linear", value="change", predictors=["base", "arm"])
    fitted = ts.model(ts.stat.linear(ADAS["change"], columns))
    assert "vif" in fitted.tables["estimates"]
    for name in ("estimates", "tests", "overall test", "fit"):
        pd.testing.assert_frame_equal(fitted.tables[name], ours.tables[name])
    low = ts.stat.logistic(BIRTH["low"], {"age": BIRTH["age"]})
    ours = ts.model(BIRTH, kind="logistic", event={"low": 1}, predictors=["age"])
    for name in ("fit", "goodness of fit", "goodness of fit groups"):
        pd.testing.assert_frame_equal(ts.model(low).tables[name], ours.tables[name])
