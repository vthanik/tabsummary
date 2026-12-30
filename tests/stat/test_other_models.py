"""Emax, crossover and joined imputations against printed SAS output and R."""

from __future__ import annotations

import math

import numpy as np
import pytest
from model_values import SAS, data, one, printed, same

from tabsummary._errors import InputError, SummaryWarning
from tabsummary.stat.linear import linear
from tabsummary.stat.other_models import crossover, emax, pool_imputations

NAMES = {"E0": "e0", "Emax": "em", "ED50": "ed", "hill": "h"}


# ---- dose response -----------------------------------------------------------


@pytest.mark.parametrize(("name", "hill"), [("dose", False), ("curve", True)])
def test_emax_as_r(name: str, hill: bool) -> None:
    d = data(name)
    fit = emax(d["resp"], d["dose"], hill=hill, confidence=0.90)
    ours = {
        "loglik": fit.fit.log_likelihood,
        "at 2": fit.predict({"dose": [2]})[0].estimate,
    }
    for r in fit.estimates:
        n = NAMES[r.column]
        ours |= {
            f"{n} estimate": r.estimate,
            f"{n} std_error": r.std_error,
            f"{n} conf_low 0.9": r.conf_low,
        }
    same("emax hill" if hill else "emax", ours)
    assert fit.fit.converged and fit.notes == ()


def test_emax_of_an_exact_curve() -> None:
    dose = [0, 5, 10, 20, 40, 80]
    fit = emax(
        [
            1 + 8 * d / (12 + d) + e
            for d, e in zip(dose, (1e-9, -1e-9) * 3, strict=True)
        ],
        dose,
    )
    assert [r.estimate for r in fit.estimates] == pytest.approx([1, 8, 12], rel=1e-7)
    at_0, at_12 = fit.predict({"dose": [0, 12]})
    assert (at_0.estimate, at_12.estimate) == pytest.approx((1, 5), rel=1e-7)
    # The unit of the dose changes ED50 only.
    d = data("curve")
    a, b = emax(d["resp"], d["dose"]), emax(d["resp"], [x / 1000 for x in d["dose"]])
    assert b.estimates[2].estimate == pytest.approx(a.estimates[2].estimate / 1000)
    assert b.estimates[1].p_value == pytest.approx(a.estimates[1].p_value)


def test_doses_that_do_not_show_the_plateau() -> None:
    dose = [0, 0, 1, 1, 2, 2, 3, 3, 4, 4]
    fit = emax([d + (-1) ** i * 0.1 for i, d in enumerate(dose)], dose)
    assert "not estimable" in " ".join(fit.notes)
    assert all(math.isnan(r.conf_high) for r in fit.estimates)
    assert not fit.fit.converged


def test_emax_hard_cases() -> None:
    with pytest.raises(InputError, match="2 different doses"):
        emax([1, 2, 3], [0, 10, 10])
    with pytest.raises(InputError, match="at least 4"):
        emax([1, 2, 3], [0, 10, 20], hill=True)
    with pytest.raises(InputError, match="negative"):
        emax([1, 2, 3, 4], [-1, 0, 1, 2])
    d = data("curve")
    fit = emax([None, *d["resp"][1:]], d["dose"])
    assert fit.fit.rows_used == fit.fit.rows_read - 1


# ---- crossover ---------------------------------------------------------------


def auc(**words):
    d = data("auc")
    return crossover(
        d["auc"],
        d["product"],
        id=d["id"],
        period=d["period"],
        **{"reference": "R", **words},
    )


def test_bioequivalence_as_r() -> None:
    fit = auc()
    ratio, wide = fit.ratios[0], auc(confidence=0.95).ratios[0]
    treatment, period = fit.estimates
    same(
        "crossover",
        {
            "ratio": ratio.estimate,
            "conf_low 0.9": ratio.conf_low,
            "conf_high 0.9": ratio.conf_high,
            "conf_low 0.95": wide.conf_low,
            "conf_high 0.95": wide.conf_high,
            "period": period.estimate,
            "std_error": treatment.std_error,
            "cv": fit.more["cv_within"],
            "cv from limits": fit.more["cv_within"],
            "sequence F": fit.tests[2].statistic,
        },
    )
    assert ratio.measure == "ratio of geometric means"
    assert fit.confidence == 0.90
    means = {m.level: m.estimate for m in fit.means}
    assert means["T"] / means["R"] == pytest.approx(ratio.estimate)


def test_a_difference_as_printed_by_sas() -> None:
    d = data("asthma")
    fit = crossover(
        d["pef"],
        d["drug"],
        id=d["id"],
        period=d["period"],
        reference="sal",
        log=False,
        confidence=0.95,
    )
    treatment, period = fit.estimates
    printed(
        "asthma",
        {
            "estimate": treatment.estimate,
            "low": treatment.conf_low,
            "high": treatment.conf_high,
            "t": treatment.statistic,
            "p": treatment.p_value,
            "df": treatment.df,
            "period": period.estimate,
            "period t": period.statistic,
            "period p": period.p_value,
        },
    )
    assert fit.ratios is None
    assert fit.differences == (treatment,)
    assert auc().differences is None


def test_the_means_are_those_of_the_full_model() -> None:
    d = data("asthma")
    fit = crossover(
        d["pef"], d["drug"], id=d["id"], period=d["period"], reference="sal", log=False
    )
    first = {
        i: g for i, g, p in zip(d["id"], d["drug"], d["period"], strict=True) if p == 1
    }
    d["order"] = [first[i] for i in d["id"]]
    cells = linear(d["pef"], d, ["order*period"], reference={"period": 1})
    mean = {
        (o, p): cells.predict({"order": [o], "period": [p]})[0].estimate
        for o in ("for", "sal")
        for p in (1, 2)
    }
    assert one(fit.means, "for").estimate == pytest.approx(
        (mean["for", 1] + mean["sal", 2]) / 2
    )
    assert one(fit.means, "sal").estimate == pytest.approx(
        (mean["sal", 1] + mean["for", 2]) / 2
    )


def test_the_other_reference_turns_the_ratio_round() -> None:
    a, b = auc().ratios[0], auc(reference="T").ratios[0]
    assert (b.estimate, b.conf_low, b.conf_high) == pytest.approx(
        (1 / a.estimate, 1 / a.conf_high, 1 / a.conf_low)
    )
    assert b.p_value == pytest.approx(a.p_value)


def test_a_subject_with_one_period_is_left_out_with_a_note() -> None:
    d = data("auc")
    d["auc"][0] = None
    fit = crossover(
        d["auc"], d["product"], id=d["id"], period=d["period"], reference="R"
    )
    keep = {k: v[2:] for k, v in d.items()}
    want = crossover(
        keep["auc"],
        keep["product"],
        id=keep["id"],
        period=keep["period"],
        reference="R",
    )
    assert fit.fit.subjects == 9
    assert "1 of 10 subjects" in fit.notes[0]
    assert fit.ratios[0].conf_low == pytest.approx(want.ratios[0].conf_low)


@pytest.mark.parametrize(
    ("change", "words"),
    [
        ({"auc": [0.0] * 20}, "log=False"),
        ({"product": list("TRS") * 6 + ["T", "R"]}, "two values of treatment"),
        ({"product": ["T"] * 10 + ["R"] * 10}, "same treatment"),
        ({"product": ["T", "R"] * 10}, "same order"),
        ({"period": [1, 1, 2, 2] * 5}, "two rows in one period"),
    ],
)
def test_crossover_errors(change: dict, words: str) -> None:
    d = data("auc") | change
    with pytest.raises(InputError, match=words):
        crossover(d["auc"], d["product"], id=d["id"], period=d["period"], reference="R")


# ---- imputed data ------------------------------------------------------------

Q, SE = [-1.2, -0.9, -1.4, -1.05, -1.31], [0.50, 0.52, 0.61, 0.49, 0.55]


@pytest.mark.parametrize("df", [80, None])
def test_pool_as_r(df: float | None) -> None:
    a = pool_imputations(Q, SE, complete_df=df)
    same(
        f"pool {df or 'Inf'}",
        {
            "estimate": a.estimate,
            "variance_total": a.more["variance_total"],
            "df": a.df,
            "relative_increase": a.more["relative_increase"],
        },
    )


@pytest.mark.parametrize("name", ["Oxygen", "RunTime", "RunPulse"])
def test_pool_as_printed_by_sas(name: str) -> None:
    """The five estimates are not printed, only their mean and variance. Any five
    numbers with these give the same answer."""
    want = {k.split()[1]: v[0] for k, v in SAS["fitness"].items() if k.startswith(name)}
    z = np.array([-2, -1, 0, 1, 2]) / math.sqrt(2.5)
    a = pool_imputations(
        want["mean"] + z * math.sqrt(want["between"]),
        [math.sqrt(want["within"])] * 5,
        complete_df=30,
    )
    ours = {
        "mean": a.estimate,
        "between": a.more["variance_between"],
        "within": a.more["variance_within"],
        "total": a.more["variance_total"],
        "increase": a.more["relative_increase"],
        "missing": a.more["fraction_missing"],
        "efficiency": a.more["relative_efficiency"],
        "std_error": a.std_error,
        "low": a.conf_low,
        "high": a.conf_high,
    }
    # "between" has four digits only, so the rest can move a little.
    for k, v in ours.items():
        expected, half_a_digit = SAS["fitness"][f"{name} {k}"]
        assert v == pytest.approx(expected, rel=2e-4, abs=half_a_digit), k
    assert a.df == pytest.approx(want["df"], abs=2e-3)


def test_pool_limits_and_ratio() -> None:
    from scipy import stats

    a = pool_imputations(Q, SE, complete_df=80, confidence=0.90)
    reach = stats.t.ppf(0.95, a.df) * a.std_error
    assert (a.conf_low, a.conf_high) == pytest.approx(
        (a.estimate - reach, a.estimate + reach)
    )
    r = pool_imputations(Q, SE, complete_df=80, confidence=0.90, ratio=True)
    assert (r.estimate, r.conf_low, r.std_error) == (
        pytest.approx(math.exp(a.estimate)),
        pytest.approx(math.exp(a.conf_low)),
        None,
    )
    assert r.p_value == a.p_value


def test_pool_takes_rows_of_models() -> None:
    d = data("made")
    fits = [
        linear(
            [s + i * (k % 3) for k, s in enumerate(d["score"])],
            d,
            ["arm", "age"],
            reference={"arm": "Placebo"},
            means="arm",
        )
        for i in range(3)
    ]
    rows = [one(f.differences, "High", "Placebo") for f in fits]
    a = pool_imputations(rows)
    b = pool_imputations(
        [r.estimate for r in rows], [r.std_error for r in rows], complete_df=236
    )
    assert (a.estimate, a.df, a.p_value) == (b.estimate, b.df, b.p_value)


def test_pool_hard_cases() -> None:
    same_ = pool_imputations([1.0, 1.0, 1.0], [0.5, 0.5, 0.5])
    assert same_.std_error == pytest.approx(0.5) and math.isinf(same_.df)
    assert same_.p_value == pytest.approx(0.0455, abs=1e-4)
    with pytest.raises(InputError, match="two"):
        pool_imputations([1.0], [0.5])
    with pytest.raises(InputError, match="2 estimates and 1"):
        pool_imputations([1.0, 2.0], [0.5])
    with pytest.raises(InputError, match="std_errors"):
        pool_imputations([1.0, 2.0])
    with pytest.warns(SummaryWarning, match="no estimate"):
        gone = pool_imputations([1.0, math.nan], [0.5, 0.5])
    assert math.isnan(gone.estimate) and math.isnan(gone.p_value)
