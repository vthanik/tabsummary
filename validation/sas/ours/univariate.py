"""PROC UNIVARIATE and PROC MEANS."""

from __future__ import annotations

from typing import Any

from helpers import limits, p

import tabular_summary as ts

ONLY_MEDIAN = "This package gives an interval for the median, not for other quantiles"
NOT_COMPARED = {
    "univariate_heights": {"q1 *": ONLY_MEDIAN, "q3 *": ONLY_MEDIAN},
}


def spread(x: Any, start: str = "") -> dict[str, float]:
    s = ts.stat
    return {
        f"{start}{k}": f(x)
        for k, f in {
            "mean": s.mean,
            "sd": s.sd,
            "median": s.median,
            "variance": s.variance,
            "mode": s.mode,
            "range": s.value_range,
            "iqr": s.iqr,
        }.items()
    }


def places(x: Any, start: str, which: tuple[int, ...]) -> dict[str, float]:
    return {f"{start}p{k}": ts.stat.quantile(x, k / 100) for k in which}


def univariate_belts(d: Any) -> dict[str, float]:
    s = ts.stat
    return {
        "strength mean": s.mean(d.strength),
        "width mean": s.mean(d.width),
        "strength sd": s.sd(d.strength),
        "strength max": s.largest(d.strength),
        "strength min": s.smallest(d.strength),
        **places(d.strength, "strength ", (95, 5, 20, 40)),
        **places(d.width, "width ", (20, 40)),
    }


def univariate_exam(d: Any) -> dict[str, float]:
    return spread(d.score)


def univariate_speed(d: Any) -> dict[str, float]:
    s, x = ts.stat, d.speed.repeat(d["count"])
    return {
        "n": s.n(x),
        "mean": s.mean(x),
        "sum": s.total(x),
        "sd": s.sd(x),
        "variance": s.variance(x),
        "skewness": s.skewness(x),
        "kurtosis": s.kurtosis(x),
        "cv": s.cv(x),
        "se": s.se(x),
    }


def univariate_pressure(d: Any) -> dict[str, float]:
    s, out = ts.stat, {}
    for name in ("systolic", "diastolic"):
        x, start = d[name], f"{name} "
        out |= spread(x, start) | places(x, start, (99, 95, 90, 50, 10, 5, 1))
        out |= {
            f"{start}max": s.largest(x),
            f"{start}min": s.smallest(x),
            f"{start}q1": s.q1(x),
            f"{start}q3": s.q3(x),
        }
    x = d.systolic
    return out | {
        # SAS takes away 1 or 3 values at each end; here it is a share of 22.
        "trimmed mean 1": s.trimmed_mean(x, 1 / 22),
        "trimmed mean 3": s.trimmed_mean(x, 3 / 22),
        "MAD": s.mad(x),
    }


def tests(x: Any, center: float = 0) -> dict[str, float]:
    s = ts.stat
    return {
        **p(s.t_test(x, mean=center), "t"),
        "sign M": s.sign_test(x, center=center).statistic,
        "sign p": s.sign_test(x, center=center).p_value,
        "signed rank S": s.signed_rank(x, center=center).statistic,
        "signed rank p": s.signed_rank(x, center=center).p_value,
    }


def univariate_heights(d: Any) -> dict[str, float]:
    s, x = ts.stat, d.height
    return {
        "mean": s.mean(x),
        "sd": s.sd(x),
        "variance": s.variance(x),
        "median": s.median(x),
        "q1": s.q1(x),
        "q3": s.q3(x),
        **places(x, "", (5, 95)),
        **limits(s.mean_ci(x), "mean"),
        **limits(s.sd_ci(x), "sd"),
        **limits(s.mean_ci(x, 0.9), "mean", " 90%"),
        **limits(s.sd_ci(x, 0.9), "sd", " 90%"),
        **limits(s.median_ci(x, 0.9), "median", " 90%"),
        **tests(x, 66),
    }


def univariate_paired_scores(d: Any) -> dict[str, float]:
    change = d.post - d.pre
    return spread(change) | tests(change)


def means_grades(d: Any) -> dict[str, float]:
    s = ts.stat
    out = {"all n": s.n(d.score)}
    groups = {"all": d.score}
    groups |= {f"{a} {b}": g.score for (a, b), g in d.groupby(["status", "year"])}
    for name, x in groups.items():
        out[f"{name} mean"] = s.mean(x)
        if name != "2 98":  # One grade only.
            out[f"{name} sd"] = s.sd(x)
        if name in ("all", "1 97"):
            out |= {f"{name} min": s.smallest(x), f"{name} max": s.largest(x)}
    return out


def camis_signed_rank_small(d: Any) -> dict[str, float]:
    x = d.b - d.a
    test, out = tests(x), spread(x)
    return {
        "mean difference": out["mean"],
        "sd": out["sd"],
        "median": out["median"],
        "q1": ts.stat.q1(x),
        "q3": ts.stat.q3(x),
        "t": test["t"],
        "t p": test["t p"],
        "signed rank": test["signed rank S"],
        "signed rank p": test["signed rank p"],
        "sign p": test["sign p"],
    }


camis_signed_rank_large = camis_signed_rank_small
