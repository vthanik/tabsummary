"""PROC GLM, PROC MIXED, PROC LOGISTIC and PROC GENMOD."""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

import pandas as pd
from helpers import limits, one_by_one, p

import tabular_summary as ts

ONLY_REML = "This package fits this model by restricted likelihood only (REML)"
INFORMATION = (
    "PROC GENMOD takes the error from the observed information, PROC LOGISTIC and this "
    "package from the expected one; logistic_cheese compares that one"
)
NOT_COMPARED = {
    "mixed_growth_un": {"*": ONLY_REML},
    "mixed_growth_cs": {"*": ONLY_REML},
    "glm_two_way": {
        "* p Tukey": "This package has Tukey for plain groups, not for adjusted means",
    },
    "logistic_pairs": {
        "mid-p": "SAS takes half of the chance of this result from the p-value; this "
        "package takes half of it from each of the two tails",
    },
    "genmod_icecream": {k: INFORMATION for k in ("* se", "* low", "* high", "* p")},
}


def line(a: Any, name: str, *parts: str) -> dict[str, float]:
    """One row of a model: the estimate, and what else you ask for."""
    every = {
        "se": a.std_error,
        "t": a.statistic,
        "p": a.p_value,
        "low": a.conf_low,
        "high": a.conf_high,
        "chi-square": (a.statistic or 0) ** 2,
    }
    return {name: a.estimate} | {f"{name} {k}": every[k] for k in parts}


def type3(m: Any, word: str = "F", names: Iterable[str] | None = None) -> dict:
    out = {}
    for t in m.tests:
        if names is None or t.column in names:
            out[f"type III {word} {t.column}"] = t.statistic
            out[f"type III p {t.column}"] = t.p_value
    return out


def whole(m: Any) -> dict[str, float]:
    return {
        "model F": m.overall_test.statistic,
        "model p": m.overall_test.p_value,
        "residual sd": m.more["residual_sd"],
        "R-square": m.more["r_squared"],
    }


# GLM


def glm_unbalanced(d: Any) -> dict[str, float]:
    s = ts.stat
    m, both, one = (s.linear(d.y, d, x) for x in (["a*b"], ["a", "b"], ["a"]))
    left = [x.more["residual_sum_of_squares"] for x in (both, one)]
    total = one.more["residual_sum_of_squares"] / (1 - one.more["r_squared"])
    out = whole(m) | type3(m)
    # Type I: how much each step takes away from what is left.
    for name, ss in (("a", total - left[1]), ("b", left[1] - left[0])):
        f = ss / m.more["residual_sd"] ** 2
        out |= {f"type I SS {name}": ss, f"type I F {name}": f}
        out[f"type I p {name}"] = f_tail(f, m.more["residual_df"])
    return out


def f_tail(f: float, df: float) -> float:
    from scipy import stats

    return float(stats.f.sf(f, 1, df))


def curve(d: Any, x: str, y: str, name: str) -> Any:
    data = {name: d[x], f"{name}2": d[x] ** 2}
    return ts.stat.linear(d[y], data, [name, f"{name}2"])


def glm_iron(d: Any) -> dict[str, float]:
    m = curve(d, "fe", "loss", "fe")
    out = whole(m) | line(m.estimates[0], "intercept", "se", "t")
    del out["model p"]
    for a in m.estimates[1:]:
        out |= line(a, a.column, "se", "t", "p")
    return out


def glm_mileage(d: Any) -> dict[str, float]:
    m = curve(d, "mph", "mpg", "mph")
    out = whole(m) | line(m.estimates[0], "intercept", "se", "p")
    for a in m.estimates[1:]:
        out |= line(a, a.column, "se", "t", "p")
    return out


def glm_two_way(d: Any) -> dict[str, float]:
    m = ts.stat.linear(
        d.y, d, ["drug*disease"], reference={"drug": 1, "disease": 1}, means="drug"
    )
    means = {f"drug {a.level} mean": a.estimate for a in m.means}
    return {"used": m.fit.rows_used, **whole(m), **type3(m), **means}


def glm_ancova(d: Any) -> dict[str, float]:
    m = ts.stat.linear(
        d.after, d, ["drug", "before"], reference={"drug": "F"}, means="drug"
    )
    out = whole(m) | type3(m) | line(m.estimates[0], "intercept", "se")
    del out["model p"]
    for a in m.estimates[1:]:
        if a.level:
            out |= line(a, f"{a.level} - F", "se", "t", "p")
        else:
            out |= line(a, "before", "se", "t")
    for a in m.means:
        out |= line(a, f"{a.level} mean", "se")
    last = next(a for a in m.differences if a.reference != "F")
    return out | {"A - D p": last.p_value}


def glm_smell(d: Any) -> dict[str, float]:
    s, g = ts.stat, {k: x.smell for k, x in d.groupby("age_group")}
    f, w, even = s.anova(g), s.welch_anova(g), s.equal_variances(g, "levene")
    return {
        "F": f.statistic,
        "p": f.p_value,
        "Levene F": even.statistic,
        "Levene p": even.p_value,
        "Welch F": w.statistic,
        "Welch p": w.p_value,
        "Welch df2": w.df2,
    }


def mixed_heights(d: Any) -> dict[str, float]:
    m = ts.stat.linear(
        d.height, d, ["gender", "family", "gender*family"],
        reference={"family": 1, "gender": "F"},
    )  # fmt: skip
    out = {k.replace("gender*family", "family*gender"): v for k, v in type3(m).items()}
    return out | {"residual variance": m.more["residual_sd"] ** 2}


# MIXED


def visits(d: Any, df: str) -> Any:
    return ts.stat.mmrm(
        d.fev1, d, ["race", "sex", "arm*visit"], id="id", time="visit", means="arm",
        df=df, reference={"arm": "PBO"},
    )  # fmt: skip


def at_visits(m: Any) -> dict[str, float]:
    out = {}
    for a in m.means:
        if a.at:
            name = f"{a.level} {a.at[0][1]}"
            out |= {f"{name} mean": a.estimate, f"{name} se": a.std_error}
            out |= limits(a, name)
    for a in m.differences:
        if a.at:
            name = f"{a.at[0][1]} difference"
            out |= line(a, name, "se", "p", "low", "high") | {f"{name} df": a.df}
    for c in m.covariance:
        out[f"covariance {c.time[-1]}{c.time2[-1]}"] = c.covariance
    return out


def mmrm_satterthwaite(d: Any) -> dict[str, float]:
    m = visits(d, "satterthwaite")
    out = at_visits(m) | {"-2 log likelihood": -2 * m.fit.log_likelihood}
    tests = {
        k.replace("arm*visit", "visit*arm"): v
        for k, v in type3(m).items()
        if k not in ("type III p arm", "type III p visit", "type III p race")
    }
    return out | tests


def camis_mmrm_kenward_roger(d: Any) -> dict[str, float]:
    m = visits(d, "kenward-roger")
    out = at_visits(m)
    for a in m.means:
        if not a.at:
            out[f"{a.level} mean of the visits"] = a.estimate
    last = next(a for a in m.differences if not a.at)
    return out | line(last, "difference of the visits", "se", "low", "high")


def mmrm_structures(d: Any) -> dict[str, float]:
    out = {}
    for covariance, name in (
        ("ar(1)", "ar1"),
        ("compound symmetry", "cs"),
        ("toeplitz", "toeplitz"),
    ):
        m = ts.stat.mmrm(
            d.fev1,
            d,
            ["arm"],
            id="id",
            time="visit",
            covariance=covariance,
            levels={"visit": ["VIS1", "VIS2", "VIS3", "VIS4"]},
        )
        a = m.estimates[1]
        out |= {f"{name} df": a.df, f"{name} se linear": a.std_error}
    return out


# LOGISTIC


def subjects(d: Any) -> Any:
    """One row for each subject, where the data have events out of n."""
    yes = d.drop(columns=["events", "n"]).assign(event=1, count=d.events)
    no = yes.assign(event=0, count=d.n - d.events)
    return one_by_one(pd.concat([yes, no], ignore_index=True))


def logistic_ingots(d: Any) -> dict[str, float]:
    x = subjects(d)
    m = ts.stat.logistic(x.event, x, ["heat*soak"])
    out = {}
    for a in m.estimates:
        out |= line(a, a.column, "se", "chi-square", "p")
    return out


def logistic_neuralgia(d: Any) -> dict[str, float]:
    m = ts.stat.logistic(
        d.pain == "No", d, ["treatment", "sex", "age"],
        reference={"treatment": "P", "sex": "M"},
    )  # fmt: skip
    out = type3(m, "chi-square")
    for a in m.estimates:
        if a.column == "intercept":
            out |= line(a, "intercept", "se", "p")
        elif a.level:
            out |= line(a, f"{a.level} - {a.reference}", "se", "chi-square", "p")
        else:
            out |= line(a, "age", "se")
    pairs = [a for a in m.compare_means("treatment", reference="B") if a.level == "A"]
    for a in (*m.ratios, *pairs):
        name = f"{a.level} / {a.reference}" if a.level else "age ratio"
        out |= line(a, name, "low", "high")
    return out


def logistic_cheese(d: Any) -> dict[str, float]:
    """SAS asks for a lower taste, this package for a higher one: other sign."""
    x = one_by_one(d)
    m = ts.stat.ordinal(x.taste, x, ["additive"], reference={"additive": 4})
    test = m.more["proportional_odds"]
    out = {
        **p(test, "proportional odds chi-square"),
        "-2 log likelihood": -2 * m.fit.log_likelihood,
        "type III chi-square additive": m.tests[0].statistic,
    }
    out["proportional odds p"] = out.pop("proportional odds chi-square p")
    cuts = [a for a in m.estimates if a.column != "additive"]
    for k, a in enumerate(cuts, 1):
        out |= {f"intercept {k}": a.estimate, f"intercept {k} se": a.std_error}
    for a in m.estimates[len(cuts) :]:
        row = line(a, f"additive {a.level}", "se", "chi-square")
        row[f"additive {a.level}"] *= -1
        out |= row
    return out


def logistic_pairs(d: Any) -> dict[str, float]:
    """The conditional model of pairs is a Cox model with each pair as a stratum."""
    s, x = ts.stat, {"gall": d.gall}
    m = s.cox([1] * len(d), d.outcome, x, strata=d.pair, ties="discrete")
    score, likelihood = (
        s.hazard_ratio([1] * len(d), d.outcome, d.gall, strata=d.pair, ties="discrete",
                       test=t)
        for t in ("score", "likelihood ratio")
    )  # fmt: skip
    a, ratio = m.estimates[0], m.ratios[0]
    wide = d.pivot(index="pair", columns="outcome", values="gall")
    up, down = int((wide[1] > wide[0]).sum()), int((wide[1] < wide[0]).sum())
    exact = s.proportion(up, up + down, "exact")
    return {
        "gall": a.estimate,
        "gall se": a.std_error,
        "gall wald chi-square": a.statistic**2,
        "gall wald p": a.p_value,
        "score chi-square": score.statistic,
        "score p": score.p_value,
        "likelihood ratio chi-square": likelihood.statistic,
        "likelihood ratio p": likelihood.p_value,
        "gall ratio": ratio.estimate,
        **limits(ratio, "gall ratio"),
        "exact p": s.binomial_test(up, up + down).p_value,
        "exact ratio low": exact.conf_low / (1 - exact.conf_low),
        "exact ratio high": exact.conf_high / (1 - exact.conf_high),
    }


def logistic_roc(d: Any) -> dict[str, float]:
    s, out = ts.stat, {}
    for name in ("albumin", "protein", "score"):
        a = s.roc(d.outcome, d[name])
        out |= {f"{name} area": a.estimate, f"{name} area se": a.std_error}
        out |= limits(a, f"{name} area")
        if name == "score":
            continue
        b = s.compare_roc(d.outcome, d[name], d.score)
        out |= line(b, f"{name} - score", "se", "low", "high", "p")
        out[f"{name} - score chi-square"] = (b.estimate / b.std_error) ** 2
        m = s.logistic(d.outcome == 0, d, [name]).estimates[1]
        out |= line(m, f"{name} slope", "se")
    return out


# GENMOD


def genmod_insurance(d: Any) -> dict[str, float]:
    m = ts.stat.poisson(
        d.claims, d, ["car", "age"], exposure=d.policies,
        reference={"car": "small", "age": 2},
    )  # fmt: skip
    out = {"log likelihood": m.fit.log_likelihood, "AIC": m.fit.aic}
    out |= line(m.estimates[0], "intercept", "se", "low", "high")
    for a in m.estimates[1:]:
        name = "age 1 - 2" if a.column == "age" else f"{a.level} - small"
        out |= line(a, name, "se", "low", "high", "chi-square")
    return out


def genmod_drug(d: Any) -> dict[str, float]:
    x = subjects(d)
    m = ts.stat.logistic(
        x.event, x, ["x", "drug"], reference={"drug": "E"}, ci="profile"
    )
    out = {}
    for a in m.estimates:
        name = f"{a.level} - E" if a.level else a.column
        out |= line(a, name, "se", "low", "high")
        if a.column == "x":
            out["x p"] = a.p_value
    # The likelihood of the counts also has the number of ways to choose them.
    ways = sum(math.log(math.comb(n, k)) for n, k in zip(d.n, d.events, strict=True))
    return out | {"log likelihood of the counts": m.fit.log_likelihood + ways}


def genmod_icecream(d: Any) -> dict[str, float]:
    x = one_by_one(d)
    m = ts.stat.ordinal(
        x.taste, x, ["brand"], order=["vb", "b", "m", "g", "vg"],
        reference={"brand": "ice3"},
    )  # fmt: skip
    cuts = [a.estimate for a in m.estimates if a.column != "brand"]
    out = {f"intercept {k}": -v for k, v in enumerate(reversed(cuts), 1)}
    for a in (*m.estimates, *m.ratios):
        if a.column == "brand":
            sign = "/" if "ratio" in a.measure and "log" not in a.measure else "-"
            out[f"{a.level} {sign} ice3"] = a.estimate
    pair = [a for a in m.compare_means("brand", reference="ice2") if a.level == "ice1"]
    return out | {"ice1 / ice2": pair[0].estimate}


def polyps(m: Any) -> dict[str, float]:
    out = line(m.estimates[0], "intercept", "se", "low", "high")
    drug, age = m.estimates[1:]
    out |= line(drug, "drug - placebo", "se", "low", "high", "chi-square")
    out |= line(age, "age", "se", "low", "high", "chi-square")
    for a in m.means:
        # The mean is a rate; SAS prints its logarithm.
        width = math.log(a.conf_high / a.conf_low) / 2 / 1.959963984540054
        name = f"{a.level} mean of the log"
        out |= {name: math.log(a.estimate), f"{name} se": width}
    return out


def camis_polyps_poisson(d: Any) -> dict[str, float]:
    names = ["treatment", "age"]
    return polyps(
        ts.stat.poisson(
            d.polyps, d, names, reference={"treatment": "placebo"}, means="treatment"
        )
    )


def camis_polyps_negative_binomial(d: Any) -> dict[str, float]:
    names = ["treatment", "age"]
    m = ts.stat.negative_binomial(
        d.polyps, d, names, reference={"treatment": "placebo"}, means="treatment"
    )
    return polyps(m) | {
        "drug - placebo p": m.estimates[1].p_value,
        "age p": m.estimates[2].p_value,
        "dispersion": m.more["dispersion"],
    }
