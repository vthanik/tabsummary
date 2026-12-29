"""The Cox model with named predictors against R survival."""

from __future__ import annotations

import math

import numpy as np
import pytest
from model_values import by_name, data, mirrored, one, r_name, same

from tabular_summary._errors import InputError
from tabular_summary.stat.cox_model import cox

LUNG, HEART = data("lung"), data("heart")
HOME = {"sex": 1, "ecog": 0}


def lung(*predictors: str, **words):
    used = {k: v for k, v in HOME.items() if k in " ".join(predictors)}
    return cox(
        LUNG["time"], LUNG["event"], LUNG, predictors, **{"reference": used, **words}
    )


@pytest.mark.parametrize("confidence", [0.95, 0.90])
@pytest.mark.parametrize("name", ["efron", "breslow", "exact"])
def test_ties_and_an_interaction_as_r(name: str, confidence: float) -> None:
    ties = {"exact": "discrete"}.get(name, name)  # R has another name for it.
    fit = lung("sex*age", "ecog", ties=ties, confidence=confidence)
    ours = by_name(fit.estimates)
    same(f"cox {name} {confidence:g}", ours)
    same(f"cox {name}", {"loglik": fit.fit.log_likelihood})


def test_strata_and_profile_limits_as_r() -> None:
    fit = lung(
        "age", "ecog", strata="sex", test="likelihood ratio", reference={"ecog": 0}
    )
    ours = by_name(fit.estimates)
    ours |= {"ecog lr": fit.tests[1].statistic, "aic": fit.fit.aic, "bic": fit.fit.bic}
    for level in (0.95, 0.90):
        age = lung(
            "age",
            "ecog",
            strata="sex",
            ci="profile",
            confidence=level,
            reference={"ecog": 0},
        ).estimates[0]
        ours[f"age profile low {level:g}"] = age.conf_low
        ours[f"age profile high {level:g}"] = age.conf_high
    same("cox strata", ours)
    # A column does the same as its name.
    again = lung("age", "ecog", strata=LUNG["sex"], reference={"ecog": 0})
    assert by_name(again.estimates) == pytest.approx(by_name(fit.estimates))


def test_intervals_with_robust_errors_as_r() -> None:
    fit = cox(
        HEART["stop"],
        HEART["event"],
        HEART,
        ["age", "transplant"],
        start=HEART["start"],
        robust=True,
        id="id",
    )
    same("cox intervals", by_name(fit.estimates))
    assert fit.fit.subjects == len(set(HEART["id"])) < fit.fit.rows_used


def test_a_rare_level_with_a_finite_ratio_as_r() -> None:
    d = data("rare")
    fit = cox(d["time"], d["event"], d, ["a", "b", "c", "x"], strata="centre")
    same("cox rare", by_name(fit.estimates))
    assert fit.fit.converged and fit.notes == ()


def test_two_ratios_that_run_to_infinity_are_both_nan() -> None:
    d = data("rare2")
    fit = cox(d["time"], d["event"], d, ["a", "b", "c", "x"])
    a, b, c, x = fit.ratios
    assert all(math.isnan(r.estimate) and math.isnan(r.p_value) for r in (b, c))
    assert "Not estimable: b; c." in fit.notes[0]
    # The one with b has the first event of all, the one with c never has it. So
    # both say nothing about the others.
    use = [not (i or j) for i, j in zip(d["b"], d["c"], strict=True)]
    less = {k: [v for v, u in zip(col, use, strict=True) if u] for k, col in d.items()}
    want = cox(less["time"], less["event"], less, ["a", "x"])
    for one_, other in zip((a, x), want.ratios, strict=True):
        assert one_.estimate == pytest.approx(other.estimate, rel=1e-6)
        assert one_.conf_low == pytest.approx(other.conf_low, rel=1e-6)


def test_the_ratio_of_two_groups_by_hand() -> None:
    # One tie-free death per time: a at 1 and 3, b at 2, all censored at 4.
    # The partial likelihood is e/(2e+2) * 1/(e+2) * e/(e+1), e the ratio of a to b:
    # its slope is 0 where 2 - 2e/(e+1) - e/(e+2) = 0, so e^2 - e - 4 = 0.
    fit = cox([1, 3, 2, 4], [1, 1, 1, 0], {"arm": list("aabb")}, reference={"arm": "b"})
    e = fit.ratios[0].estimate
    assert fit.ratios[0].measure == "hazard ratio"
    assert e**2 - e - 4 == pytest.approx(0, abs=1e-7)
    assert fit.fit.events == 3


def test_the_other_reference_turns_the_ratio_round() -> None:
    a, b = lung("sex", "age"), lung("sex", "age", reference={"sex": 2})
    mirrored(a.estimates[0], b.estimates[0])
    pair = lung("ecog", means="ecog")
    assert one(pair.differences, 2, 1).estimate == pytest.approx(
        one(pair.ratios, 2).estimate / one(pair.ratios, 1).estimate
    )
    with pytest.raises(InputError, match="no adjusted means"):
        pair.adjusted_means("ecog")


def test_a_level_without_events_has_no_ratio() -> None:
    event = [
        0 if g == 2 else e for g, e in zip(LUNG["ecog"], LUNG["event"], strict=True)
    ]
    fit = cox(LUNG["time"], event, LUNG, ["ecog", "age"], reference={"ecog": 0})
    gone = one(fit.ratios, 2)
    assert math.isnan(gone.estimate) and math.isnan(gone.conf_high)
    text = " ".join(fit.notes)
    assert "ecog 2" in text and "no" in text
    # The others are as if this level stood there with no weight: the estimate
    # comes from the same likelihood, with its coefficient at minus infinity.
    use = [g != 2 for g in LUNG["ecog"]]
    d = {k: [v for v, u in zip(c, use, strict=True) if u] for k, c in LUNG.items()}
    want = cox(d["time"], d["event"], d, ["ecog", "age"], reference={"ecog": 0})
    assert one(fit.ratios, 1).estimate == pytest.approx(
        one(want.ratios, 1).estimate, rel=1e-6
    )
    assert one(fit.estimates, 1).std_error == pytest.approx(
        one(want.estimates, 1).std_error, rel=1e-6
    )
    ratio = cox(
        LUNG["time"],
        event,
        LUNG,
        ["ecog", "age"],
        reference={"ecog": 0},
        test="likelihood ratio",
    )
    assert ratio.tests[0].df == 3 and ratio.tests[0].p_value < 1e-6


def test_no_events_in_the_reference_and_none_at_all() -> None:
    fit = cox([1, 2, 3, 4], [0, 0, 1, 1], {"arm": list("aabb")})
    assert math.isnan(fit.ratios[0].estimate)
    assert "reference" in " ".join(fit.notes)
    fit = cox([1, 2, 3, 4], [0, 0, 0, 0], {"arm": list("abab")})
    assert math.isnan(fit.ratios[0].estimate) and fit.fit.events == 0
    assert math.isnan(fit.overall_test.p_value)


def test_a_predictor_that_does_not_vary_within_a_stratum() -> None:
    d = LUNG | {"same": [1.0] * len(LUNG["sex"])}
    fit = cox(
        d["time"],
        d["event"],
        d,
        ["sex", "age", "same"],
        strata="sex",
        reference={"sex": 1},
    )
    assert math.isnan(one(fit.ratios, 2).estimate)
    assert math.isnan(fit.ratios[-1].estimate)
    text = " ".join(fit.notes)
    assert "sex" in text and "stratum" in text and "same" in text
    want = cox(d["time"], d["event"], d, ["age"], strata="sex")
    assert fit.ratios[1].estimate == pytest.approx(want.ratios[0].estimate)


def test_missing_values_take_out_the_row() -> None:
    d = LUNG | {"age": [None, *LUNG["age"][1:]]}
    time = [LUNG["time"][0], math.nan, *LUNG["time"][2:]]
    fit = cox(time, LUNG["event"], d, ["age"], strata="sex")
    less = {k: v[2:] for k, v in LUNG.items()}
    want = cox(less["time"], less["event"], less, ["age"], strata="sex")
    assert fit.fit.rows_used == len(LUNG["age"]) - 2
    assert fit.ratios[0].estimate == pytest.approx(want.ratios[0].estimate)
    # So does a missing stratum.
    fit = cox(
        LUNG["time"], LUNG["event"], LUNG, ["age"], strata=[None, "", *LUNG["sex"][2:]]
    )
    assert fit.fit.rows_used == len(LUNG["age"]) - 2
    assert fit.ratios[0].estimate == pytest.approx(want.ratios[0].estimate)


def test_order_scale_and_numpy_do_not_matter() -> None:
    order = np.random.default_rng(1).permutation(len(LUNG["age"]))
    d = {k: np.array(v)[order] for k, v in LUNG.items()}
    a = lung("sex", "age", per={"age": 10})
    b = cox(d["time"], d["event"], d, ["sex", "age"], reference={"sex": 1})
    assert a.ratios[1].level == "per 10"
    assert a.ratios[1].estimate == pytest.approx(b.ratios[1].estimate ** 10)
    assert {r_name(r) for r in b.estimates} == {"sex2", "age"}


@pytest.mark.parametrize(
    ("arguments", "words"),
    [
        ({"event": [2, 1, 1]}, "1 for the event"),
        ({"ties": "average"}, "'exact', 'discrete'"),
        ({"robust": True}, "id="),
        ({"strata": "centre"}, "centre"),
        ({"robust": True, "id": [1, 2, 3], "ci": "profile"}, "no likelihood"),
        ({"event": [1, 1]}, "has 2"),
    ],
)
def test_errors(arguments: dict, words: str) -> None:
    given = {"time": [1, 2, 3], "event": [1, 0, 1], "data": {"x": [1, 5, 3]}}
    with pytest.raises(InputError, match=words):
        cox(**given | arguments)
