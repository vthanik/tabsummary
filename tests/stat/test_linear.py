"""Linear models against printed SAS output and R."""

from __future__ import annotations

import math
import random

import numpy as np
import pandas as pd
import pytest
from model_values import (
    as_emmeans,
    by_name,
    by_test,
    data,
    mirrored,
    one,
    printed,
    same,
)

from tabular_summary._errors import InputError
from tabular_summary.stat.linear import linear

MADE, WEEK24 = data("made"), data("adas_week24")
MODEL = ["arm*sex", "arm*age", "region"]
FIRST = {"arm": "Placebo", "sex": "F", "region": "East", "site": 701}


def pick(columns: dict, *names: str) -> dict:
    return {n: columns[n] for n in names}


@pytest.mark.parametrize("confidence", [0.95, 0.90])
def test_coefficients_as_r(confidence: float) -> None:
    fit = linear(
        MADE["score"],
        MADE,
        MODEL,
        reference=pick(FIRST, "arm", "sex", "region"),
        confidence=confidence,
    )
    same(f"linear {confidence:g}", by_name(fit.estimates))


def test_type_3_and_likelihood_as_r() -> None:
    fit = linear(MADE["score"], MADE, MODEL)
    likelihood = {
        "loglik": fit.fit.log_likelihood,
        "aic": fit.fit.aic,
        "bic": fit.fit.bic,
    }
    same("linear", by_test(fit.tests) | likelihood)


@pytest.mark.parametrize(
    ("test", "weights", "confidence"),
    [
        ("linear equal", "equal", 0.95),
        ("linear observed", "observed", 0.95),
        ("linear equal 0.9", "equal", 0.90),
    ],
)
def test_adjusted_means_as_r(test: str, weights: str, confidence: float) -> None:
    fit = linear(
        MADE["score"],
        MADE,
        MODEL,
        reference={"arm": "Placebo"},
        means="arm",
        weights=weights,
        confidence=confidence,
    )
    same(
        test,
        {
            k: v
            for k, v in as_emmeans(fit).items()
            if "Low - High" not in k and "High - Low" not in k
        },
    )


def test_the_ancova_of_a_study_as_printed_by_sas() -> None:
    fit = linear(
        WEEK24["change"],
        WEEK24,
        ["arm", "site", "base"],
        reference={"arm": "Placebo", "site": 701},
        means="arm",
        weights="observed",  # LSMEANS / OM
    )
    ours: dict = {"F model": fit.overall_test.statistic}
    ours["p model"] = fit.overall_test.p_value
    for t in fit.tests:
        ours[f"F {t.column}"], ours[f"p {t.column}"] = t.statistic, t.p_value
    for m in fit.means:
        ours[f"mean {m.level}"] = m.estimate
        ours[f"mean {m.level} std_error"] = m.std_error
        ours[f"mean {m.level} conf_low"] = m.conf_low
    for a, b in (("High", "Low"), ("High", "Placebo"), ("Low", "Placebo")):
        row = one(fit.compare_means("arm", reference=b), a)
        ours[f"{a} {b}"] = row.estimate
        for field in ("std_error", "p_value", "conf_low", "conf_high"):
            ours[f"{a} {b} {field}"] = getattr(row, field)
    ours["residual_sd"] = fit.more["residual_sd"]
    ours["r_squared"] = fit.more["r_squared"]
    printed("adas", ours)
    assert len(ours) == 34


def test_the_dose_as_a_number_as_printed_by_sas() -> None:
    fit = linear(
        WEEK24["change"], WEEK24, ["dose", "site", "base"], reference={"site": 701}
    )
    ours = {f"F {t.column}": t.statistic for t in fit.tests}
    printed("adas dose", ours | {"p dose": fit.tests[0].p_value})


def test_missing_outcomes_as_printed_by_sas() -> None:
    fit = linear(
        WEEK24["cibic"],
        WEEK24,
        ["arm", "site"],
        means="arm",
        weights="observed",
        reference={"site": 701, "arm": "Placebo"},
    )
    ours = {f"F {t.column}": t.statistic for t in fit.tests}
    for m in fit.means:
        ours[f"mean {m.level}"] = m.estimate
    for a, b in (("High", "Low"), ("High", "Placebo"), ("Low", "Placebo")):
        row = one(fit.compare_means("arm", reference=b), a)
        ours[f"{a} {b}"], ours[f"{a} {b} std_error"] = row.estimate, row.std_error
    printed("cibic", ours)
    assert fit.fit.rows_read == 234
    assert fit.fit.rows_used == sum(v is not None for v in WEEK24["cibic"])


def test_type_3_of_an_unbalanced_table_as_printed_by_sas() -> None:
    d = data("two_way")
    fit = linear(
        d["y"], d, ["drug*disease"], means="drug", reference={"drug": 1, "disease": 1}
    )
    ours = {f"F {t.column}": t.statistic for t in fit.tests}
    mse = fit.more["residual_sd"] ** 2
    ours |= {f"SS {t.column}": t.statistic * t.df * mse for t in fit.tests}
    ours |= {f"p {t.column}": t.p_value for t in fit.tests[1:]}
    ours |= {f"mean {m.level}": m.estimate for m in fit.means}
    printed("two way", ours)


def test_ancova_as_printed_by_sas() -> None:
    d = data("drug_test")
    fit = linear(d["post"], d, ["drug", "pre"], reference={"drug": "F"}, means="drug")
    ours = {f"F {t.column}": t.statistic for t in fit.tests}
    ours["p drug"] = fit.tests[0].p_value
    for r in fit.estimates:
        name = "intercept" if r.column == "intercept" else r.level or r.column
        ours[name], ours[f"{name} std_error"] = r.estimate, r.std_error
    for m in fit.means:
        ours[f"mean {m.level}"] = m.estimate
        ours[f"mean {m.level} std_error"] = m.std_error
    for a, b in ("DA", "AF", "DF"):
        row = one(fit.compare_means("drug", reference=b), a)
        ours[f"{a} {b} p_value"] = row.p_value
    printed("ancova", ours)


def test_type_3_with_empty_cells_as_sas_defines_it() -> None:
    d = data("empty_cells")
    fit = linear(
        d["score"], d, ["arm*region", "age"], means="arm", reference={"arm": "Placebo"}
    )
    same("linear empty cells", by_test(fit.tests) | by_test(fit.tests, "df"))
    # LSMEANS writes Non-est for an arm with an empty cell.
    assert math.isnan(one(fit.means, "High").estimate)
    assert math.isnan(one(fit.means, "Low").std_error)
    assert one(fit.means, "Placebo").std_error > 0
    assert math.isnan(one(fit.differences, "High", "Placebo").p_value)
    text = " ".join(fit.notes)
    assert "arm" in text and "High" in text and "West" in text


def test_the_other_reference_flips_the_signs() -> None:
    def fit(reference: str):
        return linear(
            MADE["score"],
            MADE,
            ["arm", "age"],
            means="arm",
            reference={"arm": reference},
        )

    a, b = fit("Placebo"), fit("High")
    mirrored(one(a.estimates, "High"), one(b.estimates, "Placebo"))
    mirrored(
        one(a.differences, "High", "Placebo"), one(b.differences, "Placebo", "High")
    )
    assert [t.statistic for t in a.tests] == pytest.approx(
        [t.statistic for t in b.tests]
    )


def test_the_order_of_the_rows_and_the_kind_of_table_do_not_matter() -> None:
    order = list(range(len(MADE["score"])))
    random.Random(1).shuffle(order)
    mixed = pd.DataFrame(MADE).iloc[order]
    a = linear(MADE["score"], MADE, MODEL, reference={"arm": "Placebo"})
    b = linear(mixed["score"], mixed, MODEL, reference={"arm": "Placebo"})
    assert by_name(a.estimates) == pytest.approx(by_name(b.estimates), rel=1e-9)


def test_per_changes_the_unit_only() -> None:
    one_year = linear(MADE["score"], MADE, ["age"]).estimates[1]
    ten = linear(MADE["score"], MADE, ["age"], per={"age": 10}).estimates[1]
    assert (one_year.level, ten.level) == (None, "per 10")
    assert ten.estimate == pytest.approx(10 * one_year.estimate)
    assert ten.conf_low == pytest.approx(10 * one_year.conf_low)
    assert ten.p_value == pytest.approx(one_year.p_value)


def test_a_missing_value_takes_out_its_row() -> None:
    holes = {k: list(v) for k, v in MADE.items()}
    holes["age"][0] = None
    holes["arm"][1] = ""
    holes["score"][2] = math.nan
    fit = linear(holes["score"], holes, ["arm", "age"])
    less = {k: v[3:] for k, v in MADE.items()}
    want = linear(less["score"], less, ["arm", "age"])
    assert (fit.fit.rows_read, fit.fit.rows_used) == (240, 237)
    assert by_name(fit.estimates) == pytest.approx(by_name(want.estimates))


def test_what_cannot_be_estimated_is_nan_and_named() -> None:
    d = MADE | {
        "one": ["yes"] * 240,
        "same": [5.0] * 240,
        "months": [12 * a for a in MADE["age"]],
    }
    fit = linear(d["score"], d, ["arm", "one", "same", "age", "months"])
    want = linear(d["score"], d, ["arm"])
    rows = {r.column: r for r in fit.estimates}
    for name in ("same", "age", "months"):
        assert math.isnan(rows[name].estimate), name
        assert math.isnan(rows[name].p_value), name
        assert name in " ".join(fit.notes)
    assert "one" in " ".join(fit.notes)
    # The arms are as if age stood there once.
    want = linear(d["score"], d, ["arm", "age"])
    assert one(fit.estimates, "Low").estimate == pytest.approx(
        one(want.estimates, "Low").estimate
    )


def test_a_year_as_a_covariate_does_no_harm() -> None:
    far = MADE | {"age": [a + 1e6 for a in MADE["age"]]}
    a = linear(MADE["score"], MADE, ["arm", "age"])
    b = linear(far["score"], far, ["arm", "age"])
    assert b.estimates[-1].estimate == pytest.approx(a.estimates[-1].estimate, 1e-8)
    assert b.estimates[-1].std_error == pytest.approx(a.estimates[-1].std_error, 1e-8)


def test_your_own_contrast() -> None:
    fit = linear(MADE["score"], MADE, ["arm*sex"], means="arm")
    (row,) = fit.contrast(
        {"High": 0.5, "Low": 0.5, "Placebo": -1}, "arm", label="any dose"
    )
    mean = {m.level: m.estimate for m in fit.means}
    assert row.level == "any dose"
    assert row.estimate == pytest.approx(
        (mean["High"] + mean["Low"]) / 2 - mean["Placebo"]
    )
    (pair,) = fit.contrast({"High": 1, "Placebo": -1}, "arm")
    assert pair.std_error == pytest.approx(
        one(fit.compare_means("arm", reference="Placebo"), "High").std_error
    )


def test_predict_gives_the_mean_of_new_rows() -> None:
    d = {"dose": [0, 1, 2, 3], "y": [1.0, 2.0, 2.0, 3.0]}
    # By hand: y = 1.1 + 0.6 dose, residual variance 0.1, x mean 1.5, Sxx 5.
    fit = linear(d["y"], d, ["dose"])
    row, gone = fit.predict({"dose": [4, None]})
    assert row.estimate == pytest.approx(3.5)
    assert row.std_error == pytest.approx(math.sqrt(0.1 * (1 / 4 + 2.5**2 / 5)))
    assert math.isnan(gone.estimate)


def test_nothing_left_to_estimate_the_error() -> None:
    fit = linear([1.0, 2.0], {"x": [0, 1]}, ["x"])
    assert fit.estimates[1].estimate == pytest.approx(1)
    assert math.isnan(fit.estimates[1].p_value)
    assert math.isnan(fit.estimates[1].conf_low)
    assert "no degrees of freedom are left for the error" in fit.notes[-1]


def test_without_predictors_it_is_the_mean() -> None:
    fit = linear([1, 2, 3, 6], {"x": [0, 0, 0, 0]}, [])
    assert fit.estimates[0].estimate == pytest.approx(3)
    assert fit.estimates[0].std_error == pytest.approx(math.sqrt(14 / 3 / 4))
    assert fit.tests == ()


@pytest.mark.parametrize(
    ("arguments", "words"),
    [
        ({"predictors": ["amr"]}, "arm"),
        ({"reference": {"arm": "placbo"}}, "Placebo"),
        ({"reference": {"region": "East"}}, "not a predictor"),
        ({"means": "sex"}, "sex"),
        ({"means": "age"}, "number"),
        ({"weights": "even"}, "equal"),
        ({"per": {"age": 0}}, "per="),
        ({"levels": {"arm": ["Placebo", "Low"]}}, "High"),
        ({"confidence": 95}, "0.95"),
    ],
)
def test_errors_say_what_to_change(arguments: dict, words: str) -> None:
    given = {"predictors": ["arm", "age"], **arguments}
    with pytest.raises(InputError, match=words):
        linear(MADE["score"], MADE, **given)


def test_columns_of_different_length() -> None:
    with pytest.raises(InputError, match="239"):
        linear(MADE["score"][1:], MADE, ["arm"])
    with pytest.raises(InputError, match="missing"):
        linear([None, None], {"x": [1, 2]}, ["x"])


def test_numpy_columns() -> None:
    x = {"age": np.array(MADE["age"]), "arm": np.array(MADE["arm"])}
    a = linear(np.array(MADE["score"]), x, ["arm", "age"])
    b = linear(MADE["score"], MADE, ["arm", "age"])
    assert by_name(a.estimates) == pytest.approx(by_name(b.estimates))
    assert type(a.estimates[1].level) is str


def test_the_longley_data_as_certified_by_nist() -> None:
    """https://www.itl.nist.gov/div898/strd/lls/data/LINKS/DATA/Longley.dat, a
    data set made to break least squares."""
    d = data("longley")
    units = {
        "GNP.deflator": 1,
        "GNP": 1000,
        "Unemployed": 10,
        "Armed.Forces": 10,
        "Population": 1000,
        "Year": 1,
        "Employed": 1000,
    }
    d = {k: [v * u for v in d[k]] for k, u in units.items()}
    fit = linear(d.pop("Employed"), d)
    want = [
        (-3482258.63459582, 890420.383607373),
        (15.0618722713733, 84.9149257747669),
        (-0.0358191792925910, 0.0334910077722432),
        (-2.02022980381683, 0.488399681651699),
        (-1.03322686717359, 0.214274163161675),
        (-0.0511041056535807, 0.226073200069370),
        (1829.15146461355, 455.478499142212),
    ]
    for row, (estimate, error) in zip(fit.estimates, want, strict=True):
        assert row.estimate == pytest.approx(estimate, rel=1e-8), row.column
        assert row.std_error == pytest.approx(error, rel=1e-8), row.column
    assert fit.more["residual_sd"] == pytest.approx(304.854073561965, rel=1e-8)
    assert fit.more["r_squared"] == pytest.approx(0.995479004577296, rel=1e-12)
    assert fit.overall_test.statistic == pytest.approx(330.285339234588, rel=1e-8)


# Two treatments in the same 12 subjects. Expected values: R 4.5,
# m <- lm(log(auc) ~ subj + period + trt)
# emmeans(m, "trt", type = "response", level = 0.9), and pairs() of it.
CROSSOVER = pd.DataFrame(
    {
        "subj": [f"S{i:02d}" for i in range(1, 13) for _ in "12"],
        "period": ["P1", "P2"] * 12,
        "trt": ["Ref", "Test", "Test", "Ref"] * 6,
        "auc": [
            63.06, 70.1, 49.81, 47.39, 92.87, 91.82, 76.96, 69.82, 132.34, 127.62,
            98.68, 91.74, 35.75, 37.15, 68.25, 60.41, 101.43, 166.44, 128.22, 136.8,
            61.16, 65, 70.49, 54.36,
        ],
    }
)  # fmt: skip


def test_a_model_of_logarithms_shows_geometric_means_and_their_ratio_as_r() -> None:
    fit = linear(
        CROSSOVER["auc"], CROSSOVER, ["subj", "period", "trt"],
        reference={"trt": "Ref"}, confidence=0.9, log=True,
    )  # fmt: skip
    means = {r.level: r for r in fit.adjusted_means("trt")}
    want = {
        "Ref": (73.14099, 2.350682, 69.00219, 77.52805),
        "Test": (80.76534, 2.595722, 76.19510, 85.60971),
    }
    keys = ("estimate", "std_error", "conf_low", "conf_high")
    for level, numbers in want.items():
        assert [getattr(means[level], k) for k in keys] == pytest.approx(
            numbers, rel=1e-6
        )
    assert fit.ratios is not None
    (pair,) = fit.compare_means("trt", reference="Ref")
    for ratio in (fit.ratios[-1], pair):
        assert (ratio.level, ratio.measure) == ("Test", "mean ratio")
        found = [ratio.estimate, ratio.conf_low, ratio.conf_high, ratio.p_value]
        assert found == pytest.approx([1.104242, 1.016922, 1.19906, 0.05409], rel=1e-4)
    tests = [row.statistic for row in fit.tests]
    assert tests == pytest.approx([26.9279, 0.0449, 4.7596], rel=2e-3)


@pytest.mark.parametrize("bad", [0.0, -1.0])
def test_a_value_of_zero_has_no_logarithm(bad: float) -> None:
    values = CROSSOVER["auc"].where(CROSSOVER.index != 3, bad)
    with pytest.raises(InputError, match="Values of 0 or less: 1"):
        linear(values, CROSSOVER, ["trt"], log=True)
