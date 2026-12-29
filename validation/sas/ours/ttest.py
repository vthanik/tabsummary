"""PROC TTEST."""

from __future__ import annotations

import math
from typing import Any

from helpers import limits, p

import tabular_summary as ts


def t(a: Any, name: str = "", tail: str = "") -> dict[str, float]:
    start = f"{name} " if name else ""
    return {f"{start}t{tail}": a.statistic, f"{start}p{tail}": a.p_value}


def one(x: Any, name: str = "") -> dict[str, float]:
    """Mean, SD, SE and the interval of the SD."""
    s, start = ts.stat, f"{name} " if name else ""
    return {
        f"{start}mean": s.mean(x),
        f"{start}sd": s.sd(x),
        f"{start}se": s.se(x),
        **limits(s.sd_ci(x), f"{start}sd"),
    }


def two(x: Any, y: Any) -> dict[str, float]:
    s = ts.stat
    pooled, welch = s.t_test(x, y, equal_variances=True), s.t_test(x, y)
    return {
        "difference": pooled.estimate,
        "pooled sd": pooled.std_error / math.sqrt(1 / len(x) + 1 / len(y)),
        "pooled se": pooled.std_error,
        **limits(pooled, "pooled"),
        **limits(welch, "welch"),
        **t(pooled, "pooled"),
        "welch df": welch.df,
        **t(welch, "welch"),
        **p(s.equal_variances([x, y]), "folded F"),
    }


def ttest_two_groups(d: Any) -> dict[str, float]:
    f, m = (d.score[d.group == g] for g in "fm")
    out = {**one(f, "f"), **one(m, "m"), **two(f, m)}
    out |= {"pooled df": ts.stat.t_test(f, m, equal_variances=True).df}
    out |= {"welch se": ts.stat.t_test(f, m).std_error}
    return (
        out
        | limits(ts.stat.mean_ci(f), "f mean")
        | limits(ts.stat.mean_ci(m), "m mean")
    )


def ttest_graze(d: Any) -> dict[str, float]:
    a, b = (d.gain[d.group == g] for g in ("continuous", "controlled"))
    return {
        **one(a, "continuous"),
        **one(b, "controlled"),
        **limits(ts.stat.mean_ci(a), "continuous mean"),
        **limits(ts.stat.mean_ci(b), "controlled mean"),
        **two(a, b),
    }


def ttest_one_group(d: Any) -> dict[str, float]:
    s, x = ts.stat, d.time
    test = s.t_test(x, mean=80)
    return {
        "n": s.n(x),
        **one(x),
        **limits(s.sd_ci(x, 0.9), "sd"),
        "min": s.smallest(x),
        "max": s.largest(x),
        # One side of 90% is the lower end of the interval of 80%.
        "mean low, one-sided 90%": s.mean_ci(x, 0.8).conf_low,
        "df": test.df,
        "t": test.statistic,
        "p, greater": test.p_value / 2,
    }


def ttest_reading(d: Any) -> dict[str, float]:
    s, x = ts.stat, d.score.repeat(d["count"])
    test = s.t_test(x, mean=30)
    out = {"n": s.n(x), "min": s.smallest(x), "max": s.largest(x), "df": test.df}
    return out | one(x) | limits(s.mean_ci(x), "mean") | t(test)


def ttest_paired(d: Any) -> dict[str, float]:
    s = ts.stat
    a = s.t_test(d.before, d.after, paired=True)
    change = d.before - d.after
    return {
        "n": a.n,
        "difference": a.estimate,
        "sd": s.sd(change),
        "se": a.std_error,
        "df": a.df,
        **limits(a),
        **limits(s.sd_ci(change), "sd"),
        **t(a),
    }


def ttest_bioequivalence(d: Any) -> dict[str, float]:
    s, ratio = ts.stat, d.test / d.reference
    a, b = (
        s.geometric_mean_ratio(d.test, d.reference, paired=True, confidence=c)
        for c in (0.95, 0.90)
    )
    spread = [
        math.sqrt(math.expm1(v**2))
        for v in limits(s.sd_ci(ratio.map(math.log))).values()
    ]
    return {
        "n": a.n,
        "ratio": a.estimate,
        "cv": a.more["cv"] / 100,
        "min ratio": s.smallest(ratio),
        "max ratio": s.largest(ratio),
        **limits(a, "ratio", " 95%"),
        **limits(b, "ratio", " 90%"),
        "cv low": spread[0],
        "cv high": spread[1],
    }


def ttest_crossover(d: Any) -> dict[str, float]:
    """Half the change of one order against half the change of the other order."""
    s = ts.stat
    first = d["first"] == "for"
    half = (d.period1 - d.period2) / 2
    a, b = half[first], half[~first]
    out: dict[str, float] = {}
    for name, x, y in (("treatment", a, b), ("period", a, -b)):
        pooled, welch = s.t_test(x, y, equal_variances=True), s.t_test(x, y)
        out |= {f"{name} difference": pooled.estimate}
        out |= limits(pooled, f"{name} pooled") | limits(welch, f"{name} welch")
        out |= t(pooled, f"{name} pooled") | t(welch, f"{name} welch")
        if name == "treatment":
            out |= {
                "treatment pooled se": pooled.std_error,
                "treatment welch se": welch.std_error,
                "treatment welch df": welch.df,
                "pooled sd": pooled.std_error / math.sqrt(1 / len(a) + 1 / len(b)),
            }
    return out
