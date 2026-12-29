"""Logistic and ordinal regression against printed SAS output and R."""

from __future__ import annotations

import math

import numpy as np
import pytest
from model_values import (
    R,
    by_name,
    by_test,
    data,
    mirrored,
    one,
    printed,
    r_name,
    same,
)

from tabular_summary._errors import InputError
from tabular_summary.stat.logistic import logistic, ordinal

BIRTH = data("birth")
MODEL = ["race", "smoke", "age", "lwt"]
HOME = {"race": "white", "smoke": "no"}
# Nobody of race other has the event.
ZERO = [
    0 if r == "other" else e for r, e in zip(BIRTH["race"], BIRTH["low"], strict=True)
]


@pytest.mark.parametrize("confidence", [0.95, 0.90])
def test_odds_as_r(confidence: float) -> None:
    fit = logistic(BIRTH["low"], BIRTH, MODEL, reference=HOME, confidence=confidence)
    same(f"logistic wald {confidence:g}", by_name(fit.estimates))
    for log, ratio in zip(fit.estimates[1:], fit.ratios, strict=True):
        assert ratio.estimate == pytest.approx(math.exp(log.estimate))
        assert ratio.conf_low == pytest.approx(math.exp(log.conf_low))
        assert ratio.conf_high == pytest.approx(math.exp(log.conf_high))
        assert (ratio.std_error, ratio.measure) == (None, "odds ratio")
        assert ratio.p_value == log.p_value


@pytest.mark.parametrize("confidence", [0.95, 0.90])
def test_profile_limits_as_r(confidence: float) -> None:
    fit = logistic(
        BIRTH["low"], BIRTH, MODEL, reference=HOME, ci="profile", confidence=confidence
    )
    same(
        f"logistic profile {confidence:g}",
        by_name(fit.estimates[1:], ("conf_low", "conf_high")),
    )
    assert {r.conf_method for r in fit.estimates} == {"Profile likelihood"}


def test_shares_and_likelihood_as_r() -> None:
    fit = logistic(BIRTH["low"], BIRTH, MODEL, reference=HOME, means="race")
    ours = {"loglik": fit.fit.log_likelihood, "aic": fit.fit.aic, "bic": fit.fit.bic}
    for m in fit.means:
        ours[f"mean {m.level}"] = m.estimate
        ours[f"mean {m.level} std_error"] = m.std_error
        ours[f"mean {m.level} conf_low"] = m.conf_low
    same("logistic", ours)
    assert fit.fit.events == sum(BIRTH["low"])


@pytest.mark.parametrize(
    ("test", "words"), [("wald", "wald"), ("lr", "likelihood ratio")]
)
def test_type_3_as_r(test: str, words: str) -> None:
    fit = logistic(BIRTH["low"], BIRTH, MODEL, test=words)
    same(f"logistic {test}", by_test(fit.tests))
    assert [t.df for t in fit.tests] == [2, 1, 1, 1]


@pytest.mark.parametrize("confidence", [0.95, 0.90])
def test_firth_as_r(confidence: float) -> None:
    fit = logistic(
        ZERO,
        BIRTH,
        MODEL,
        reference=HOME,
        method="firth",
        ci="profile",
        confidence=confidence,
    )
    same(f"firth {confidence:g}", by_name(fit.estimates))
    assert fit.notes == ()


def test_neuralgia_as_printed_by_sas() -> None:
    d = data("neuralgia")
    no_pain = [p == "No" for p in d["pain"]]
    full = logistic(no_pain, d, ["treatment*sex", "age", "duration"])
    ours = {t.column: t.statistic for t in full.tests}
    # SAS stops a step early: it prints 5.3104, and the end is 5.31045.
    assert ours.pop("sex") == pytest.approx(5.3104, abs=1e-4)
    printed("neuralgia full", ours | {f"{t.column} p": t.p_value for t in full.tests})

    fit = logistic(
        no_pain,
        d,
        ["treatment", "sex", "age"],
        means="treatment",
        reference={"treatment": "P", "sex": "M"},
    )
    ours = {t.column: t.statistic for t in fit.tests}
    for r in fit.estimates:
        name = r.column if r.level is None else r.level
        ours[f"{name} estimate"], ours[f"{name} std_error"] = r.estimate, r.std_error
    printed("neuralgia", ours)
    ab = one(fit.compare_means("treatment", reference="B"), "A")
    ratios = {
        "A B": ab,
        "A P": one(fit.ratios, "A"),
        "B P": one(fit.ratios, "B"),
        "F M": one(fit.ratios, "F"),
    }
    printed(
        "neuralgia",
        {
            f"{k} {w}": getattr(r, f)
            for k, r in ratios.items()
            for w, f in (
                ("ratio", "estimate"),
                ("low", "conf_low"),
                ("high", "conf_high"),
            )
        },
    )


@pytest.mark.parametrize("ci", ["wald", "profile"])
def test_a_level_without_events_has_no_odds_ratio(ci: str) -> None:
    fit = logistic(ZERO, BIRTH, MODEL, reference=HOME, means="race", ci=ci)
    names = [r for r in fit.estimates if r.level != "other"]
    if ci == "wald":
        same("logistic separated", by_name(names) | {"loglik": fit.fit.log_likelihood})
    else:
        assert names[1].estimate == pytest.approx(
            R["logistic separated"]["raceblack estimate"][0]
        )
    for row in (
        one(fit.estimates, "other"),
        one(fit.ratios, "other"),
        one(fit.differences, "other", "white"),
        one(fit.means, "other"),
    ):
        assert math.isnan(row.estimate)
        assert math.isnan(row.conf_low) and math.isnan(row.conf_high)
    text = " ".join(fit.notes)
    assert "race 'other': none of the subjects had the event." in text
    assert "firth" in text
    # The likelihood ratio test still has a value, the Wald test has none.
    assert math.isnan(fit.tests[0].p_value)
    ratio = logistic(ZERO, BIRTH, MODEL, test="likelihood ratio")
    without = logistic(ZERO, BIRTH, MODEL[1:])
    assert ratio.tests[0].df == 2
    assert ratio.tests[0].statistic == pytest.approx(
        2 * (ratio.fit.log_likelihood - without.fit.log_likelihood)
    )


def test_no_events_in_the_reference() -> None:
    fit = logistic(ZERO, BIRTH, ["race"], reference={"race": "other"}, means="race")
    assert all(math.isnan(r.estimate) for r in fit.ratios)
    assert "It is the reference" in " ".join(fit.notes)
    # The two others can still be compared.
    assert one(fit.differences, "white", "black").estimate == pytest.approx(
        1
        / one(
            logistic(ZERO, BIRTH, ["race"], reference={"race": "white"}).ratios, "black"
        ).estimate
    )


@pytest.mark.parametrize("value", [0, 1])
def test_nobody_or_everybody_has_the_event(value: int) -> None:
    fit = logistic([value] * 6, {"arm": list("aabbcc")}, ["arm"], means="arm")
    assert all(math.isnan(r.estimate) for r in (*fit.ratios, *fit.means))
    assert fit.fit.log_likelihood == pytest.approx(0)
    assert fit.notes


def test_a_number_that_tells_the_event_exactly() -> None:
    fit = logistic([0, 0, 0, 1, 1, 1], {"x": [1, 2, 3, 4, 5, 6]}, ["x"])
    assert math.isnan(fit.ratios[0].estimate)
    assert "separation" in " ".join(fit.notes)
    # One value on the border: still no finite slope.
    fit = logistic([0, 0, 0, 1, 1, 1], {"x": [1, 2, 3, 3, 5, 6]}, ["x"])
    assert math.isnan(fit.ratios[0].estimate)
    # And with one on the wrong side there is one.
    fit = logistic([0, 0, 1, 0, 1, 1], {"x": [1, 2, 3, 4, 5, 6]}, ["x"])
    assert 1 < fit.ratios[0].estimate < 20


def test_the_other_reference_turns_the_odds_ratio_round() -> None:
    a = logistic(BIRTH["low"], BIRTH, MODEL, reference=HOME)
    b = logistic(BIRTH["low"], BIRTH, MODEL, reference=HOME | {"smoke": "yes"})
    mirrored(one(a.estimates, "yes"), one(b.estimates, "no"))
    assert one(a.ratios, "yes").conf_low == pytest.approx(
        1 / one(b.ratios, "no").conf_high
    )
    # The other event turns them round too.
    c = logistic([1 - e for e in BIRTH["low"]], BIRTH, MODEL, reference=HOME)
    assert one(c.ratios, "yes").estimate == pytest.approx(
        1 / one(a.ratios, "yes").estimate
    )


def test_missing_values_one_level_and_a_constant() -> None:
    d = BIRTH | {"one": ["x"] * 189, "same": [3] * 189}
    event = [None, *BIRTH["low"][1:]]
    fit = logistic(event, d, ["smoke", "one", "same"])
    want = logistic(BIRTH["low"][1:], {"smoke": BIRTH["smoke"][1:]}, ["smoke"])
    assert (fit.fit.rows_read, fit.fit.rows_used) == (189, 188)
    assert one(fit.ratios, "yes").estimate == pytest.approx(want.ratios[0].estimate)
    assert math.isnan(next(r for r in fit.ratios if r.column == "same").estimate)
    assert "same" in " ".join(fit.notes)


def test_an_empty_cell_in_an_interaction() -> None:
    use = [
        not (r == "other" and s == "yes")
        for r, s in zip(BIRTH["race"], BIRTH["smoke"], strict=True)
    ]
    d = {k: [v for v, u in zip(c, use, strict=True) if u] for k, c in BIRTH.items()}
    fit = logistic(d["low"], d, ["race*smoke"], reference=HOME)
    gone = [r for r in fit.estimates if r.levels == ("other", "yes")]
    assert len(gone) == 1 and math.isnan(gone[0].estimate)
    assert all(r.std_error < 5 for r in fit.estimates if r not in gone)
    assert "other" in " ".join(fit.notes)


def test_per() -> None:
    one_year = logistic(BIRTH["low"], BIRTH, ["age"]).ratios[0]
    ten = logistic(BIRTH["low"], BIRTH, ["age"], per={"age": 10}).ratios[0]
    assert ten.level == "per 10"
    assert ten.estimate == pytest.approx(one_year.estimate**10)


def test_predict_gives_shares_between_the_limits() -> None:
    fit = logistic(BIRTH["low"], BIRTH, ["race"])
    row = fit.predict({"race": ["black"]})[0]
    share = [
        e for e, r in zip(BIRTH["low"], BIRTH["race"], strict=True) if r == "black"
    ]
    assert row.estimate == pytest.approx(np.mean(share))
    assert 0 < row.conf_low < row.estimate < row.conf_high < 1


@pytest.mark.parametrize(
    ("arguments", "words"),
    [
        ({"event": [2, 0, 1]}, "1 for the event"),
        ({"ci": "exact"}, "profile"),
        ({"method": "exact"}, "firth"),
        ({"test": "score"}, "likelihood ratio"),
    ],
)
def test_errors(arguments: dict, words: str) -> None:
    with pytest.raises(InputError, match=words):
        logistic(**{"event": [1, 0, 1], "data": {"x": [1, 2, 3]}} | arguments)


# ---- ordered answers ---------------------------------------------------------


def test_cheese_as_printed_by_sas() -> None:
    d = data("cheese")
    # SAS models the lower categories, so its signs are the other way round.
    fit = ordinal(
        d["rating"], d, ["additive"], reference={"additive": 4}, means="additive"
    )
    ours = {}
    for r in fit.estimates:
        if r.column == "threshold":
            k = r.level.split()[0]
            ours[f"cut {k}"], ours[f"cut {k} std_error"] = r.estimate, r.std_error
        else:
            ours[str(r.level)] = -r.estimate
            ours[f"{r.level} std_error"] = r.std_error
    row = one(fit.compare_means("additive", reference=1), 2)
    ours |= {
        "1 2 ratio": row.estimate,
        "1 2 low": row.conf_low,
        "1 2 high": row.conf_high,
    }
    ours |= {
        "aic": fit.fit.aic,
        "bic": fit.fit.bic,
        "lr": fit.overall_test.statistic,
        "score": fit.more["proportional_odds"].statistic,
        "score p": fit.more["proportional_odds"].p_value,
    }
    # SAS stops a step early: it prints 4.9645, and the top is at 4.96464 (R too).
    assert ours.pop("2") == pytest.approx(4.9645, abs=2e-4)
    printed("cheese", ours)
    assert fit.more["proportional_odds"].df == 21


def test_ordinal_as_r() -> None:
    d = data("wine")
    fit = ordinal(d["rating"], d, ["temp", "contact"], reference={"temp": "cold"})
    ours = {}
    for r in fit.estimates:
        if r.column == "threshold":
            k = int(r.level.split()[0])
            ours[f"{k}|{k + 1}"] = r.estimate
        else:
            ours[r_name(r)] = r.estimate
    ours["loglik"] = fit.fit.log_likelihood
    small = ordinal(
        d["rating"],
        d,
        ["temp", "contact"],
        reference={"temp": "cold"},
        ci="profile",
        test="likelihood ratio",
        confidence=0.90,
    )
    for r in small.ratios:
        ours[f"{r_name(r)} conf_low 0.9"] = math.log(r.conf_low)
        ours[f"{r_name(r)} conf_high 0.9"] = math.log(r.conf_high)
    ours |= {f"{t.column} lr": t.statistic for t in small.tests}
    shares = fit.predict({"temp": ["cold"], "contact": ["yes"]})
    ours |= {f"share {i}": r.estimate for i, r in enumerate(shares, 1)}
    same("ordinal", ours)
    assert sum(r.estimate for r in shares) == pytest.approx(1)


def test_words_need_an_order_and_it_gives_the_direction() -> None:
    words = [
        "Mild",
        "Moderate",
        "Severe",
        "Mild",
        "Severe",
        "Moderate",
        "Mild",
        "Severe",
    ]
    arm = {"arm": list("aabbabab")}
    with pytest.raises(InputError, match="order="):
        ordinal(words, arm)
    up = ordinal(words, arm, order=["Mild", "Moderate", "Severe"])
    down = ordinal(words, arm, order=["Severe", "Moderate", "Mild"])
    assert up.ratios[0].estimate == pytest.approx(1 / down.ratios[0].estimate)
    with pytest.raises(InputError, match="Severe"):
        ordinal(words, arm, order=["Mild", "Moderate"])


def test_two_categories_are_a_logistic_model() -> None:
    a = ordinal(BIRTH["low"], BIRTH, MODEL, reference=HOME)
    b = logistic(BIRTH["low"], BIRTH, MODEL, reference=HOME)
    assert by_name(a.ratios, ("estimate", "conf_low", "p_value")) == pytest.approx(
        by_name(b.ratios, ("estimate", "conf_low", "p_value")), rel=1e-6
    )


def test_ordinal_hard_cases() -> None:
    with pytest.raises(InputError, match="one category"):
        ordinal([1, 1, 1], {"x": [1, 2, 3]})
    fit = ordinal([1, 1, 2, 2, 3, 3], {"x": [1, 2, 3, 4, 5, 6]})
    assert not fit.fit.converged
    assert "No effect is estimable" in " ".join(fit.notes)
    assert all(math.isnan(r.estimate) for r in (*fit.estimates, *fit.ratios))
    d = data("wine")
    fit = ordinal([None, *d["rating"][1:]], d, ["temp"], order=[1, 2, 3, 4, 5, 6])
    assert fit.fit.rows_used == 71
    assert "6" in " ".join(fit.notes)
