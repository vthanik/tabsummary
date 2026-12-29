"""Models for counts against printed SAS output and R."""

from __future__ import annotations

import math

import pytest
from model_values import by_name, by_test, data, mirrored, one, printed, same

from tabular_summary._errors import InputError
from tabular_summary.stat.count import negative_binomial, poisson

MADE = data("made")
HOME = {"arm": "Placebo"}


def made(kind, **words):
    return kind(
        MADE["events"],
        MADE,
        ["arm", "age"],
        exposure=MADE["time"],
        **{"reference": HOME, **words},
    )


@pytest.mark.parametrize("confidence", [0.95, 0.90])
@pytest.mark.parametrize("kind", [poisson, negative_binomial])
def test_rates_as_r(kind, confidence: float) -> None:
    fit = made(kind, confidence=confidence)
    same(f"{fit.kind} {confidence:g}", by_name(fit.estimates))
    ratio = one(fit.ratios, "High")
    assert ratio.measure == "rate ratio"
    assert ratio.conf_high == pytest.approx(
        math.exp(one(fit.estimates, "High").conf_high)
    )


def test_poisson_tests_and_scale_as_r() -> None:
    fit = made(poisson, test="likelihood ratio")
    same("poisson lr", by_test(fit.tests))
    wide = made(poisson, scale="pearson")
    ours = {
        "loglik": fit.fit.log_likelihood,
        "pearson": fit.more["pearson"],
        "deviance": fit.more["deviance"],
    }
    ours |= {
        k.replace(" std", " scaled std"): v
        for k, v in by_name(wide.estimates, ("std_error",)).items()
    }
    same("poisson", ours)
    assert wide.more["scale"] ** 2 == pytest.approx(fit.more["pearson"] / 236)


def test_negative_binomial_dispersion_as_r() -> None:
    fit = made(negative_binomial, test="likelihood ratio")
    same(
        "negative binomial",
        {
            "k": fit.more["dispersion"],
            "k std_error": fit.more["dispersion_std_error"],
            "loglik": fit.fit.log_likelihood,
            "deviance": fit.more["deviance"],
            "arm lr": fit.tests[0].statistic,
        },
    )
    assert fit.fit.aic == pytest.approx(-2 * fit.fit.log_likelihood + 2 * 5)


def test_poisson_as_printed_by_sas() -> None:
    d = data("insure")
    words = {"exposure": d["n"], "reference": {"car": "small", "age": 2}}
    fit = poisson(d["c"], d, ["car", "age"], **words)
    ours = {
        "deviance": fit.more["deviance"],
        "pearson": fit.more["pearson"],
        "loglik": fit.fit.log_likelihood,
    }
    ours |= {"aic": fit.fit.aic, "bic": fit.fit.bic}
    for r in fit.estimates:
        name = "intercept" if r.column == "intercept" else str(r.level)
        ours |= {
            name: r.estimate,
            f"{name} std_error": r.std_error,
            f"{name} low": r.conf_low,
            f"{name} high": r.conf_high,
        }
    ratio = poisson(d["c"], d, ["car", "age"], test="likelihood ratio", **words)
    printed("insure", ours | {t.column: t.statistic for t in ratio.tests})


def test_negative_binomial_as_printed_by_sas() -> None:
    d = data("absent")
    fit = negative_binomial(
        d["days"], d, ["math", "prog"], reference={"prog": 1}, test="likelihood ratio"
    )
    ours = {
        "k": fit.more["dispersion"],
        "k std_error": fit.more["dispersion_std_error"],
        "pearson": fit.more["pearson"],
    }
    for r in fit.estimates:
        name = str(r.level or r.column)
        ours |= {name: r.estimate, f"{name} std_error": r.std_error}
    printed("absent", ours | {f"{t.column} lr": t.statistic for t in fit.tests})


def test_the_adjusted_rate_is_for_one_unit_of_time() -> None:
    d = {"arm": ["a", "a", "b", "b"]}
    fit = poisson([2, 4, 1, 2], d, exposure=[1, 2, 2, 4], means="arm")
    assert [m.estimate for m in fit.means] == pytest.approx([6 / 3, 3 / 6])
    assert fit.ratios[0].estimate == pytest.approx(0.25)
    # The error of the logarithm is the root of 1/6 + 1/3.
    assert fit.estimates[1].std_error == pytest.approx(math.sqrt(1 / 6 + 1 / 3))
    assert fit.predict({"arm": ["b"]})[0].estimate == pytest.approx(0.5)


@pytest.mark.parametrize("kind", [poisson, negative_binomial])
def test_a_group_without_events_has_no_ratio(kind) -> None:
    events = [
        0 if a == "High" else e
        for a, e in zip(MADE["arm"], MADE["events"], strict=True)
    ]
    fit = kind(events, MADE, ["arm", "age"], exposure=MADE["time"], reference=HOME)
    row = one(fit.ratios, "High")
    assert math.isnan(row.estimate) and math.isnan(row.conf_high)
    assert "arm 'High' has no events." in fit.notes
    use = [a != "High" for a in MADE["arm"]]
    d = {k: [v for v, u in zip(c, use, strict=True) if u] for k, c in MADE.items()}
    want = kind(d["events"], d, ["arm", "age"], exposure=d["time"], reference=HOME)
    assert one(fit.ratios, "Low").estimate == pytest.approx(
        one(want.ratios, "Low").estimate, rel=1e-6
    )
    back = kind(events, MADE, ["arm", "age"], reference={"arm": "High"})
    assert all(math.isnan(r.estimate) for r in back.ratios if r.column == "arm")
    assert "It is the reference" in " ".join(back.notes)


@pytest.mark.parametrize("kind", [poisson, negative_binomial])
def test_no_events_at_all(kind) -> None:
    fit = kind([0, 0, 0, 0], {"arm": list("aabb")}, means="arm")
    assert all(math.isnan(r.estimate) for r in (*fit.ratios, *fit.means))
    assert fit.fit.events == 0


def test_without_extra_spread_it_is_the_poisson_model() -> None:
    d = {"arm": list("aaabbb")}
    a = negative_binomial([2, 2, 2, 3, 3, 3], d)
    b = poisson([2, 2, 2, 3, 3, 3], d)
    assert a.more["dispersion"] == 0
    assert "Poisson" in " ".join(a.notes)
    assert a.ratios[0].conf_low == pytest.approx(b.ratios[0].conf_low)


@pytest.mark.parametrize("kind", [poisson, negative_binomial])
def test_the_other_reference_turns_the_ratio_round(kind) -> None:
    a, b = made(kind), made(kind, reference={"arm": "High"})
    mirrored(one(a.estimates, "High"), one(b.estimates, "Placebo"))


def test_missing_values_one_level_and_a_constant() -> None:
    d = MADE | {"one": ["x"] * 240, "same": [1.0] * 240}
    fit = poisson(
        [None, *MADE["events"][1:]],
        d,
        ["arm", "one", "same"],
        exposure=[1, None, *MADE["time"][2:]],
    )
    less = {k: v[2:] for k, v in MADE.items()}
    want = poisson(less["events"], less, ["arm"], exposure=less["time"])
    assert fit.fit.rows_used == 238
    assert one(fit.ratios, "Low").estimate == pytest.approx(
        one(want.ratios, "Low").estimate
    )
    assert "same" in " ".join(fit.notes)


@pytest.mark.parametrize(
    ("arguments", "words"),
    [
        ({"events": [1.5, 2]}, "whole"),
        ({"events": [-1, 2]}, "whole"),
        ({"exposure": [0, 1]}, "more than 0"),
        ({"exposure": [1]}, "exposure has 1"),
        ({"scale": "chi"}, "pearson"),
    ],
)
def test_errors(arguments: dict, words: str) -> None:
    with pytest.raises(InputError, match=words):
        poisson(**{"events": [1, 2], "data": {"x": [1, 2]}} | arguments)
