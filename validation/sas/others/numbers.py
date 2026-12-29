"""TTEST, NPAR1WAY, CORR, UNIVARIATE, MEANS in scipy and statsmodels."""

from __future__ import annotations

from collections.abc import Iterable
from functools import partial
from typing import Any

import numpy as np
from helpers import limits, one_by_one
from scipy import stats
from statsmodels.stats import descriptivestats, oneway, weightstats

Found = dict[str, dict[str, float]]


def t(r: Any, name: str) -> dict[str, float]:
    return {f"{name} t": float(r.statistic), f"{name} p": float(r.pvalue)}


def one(x: Any, name: str) -> Found:
    d = weightstats.DescrStatsW(np.asarray(x, float))
    return {
        "scipy": {
            f"{name}mean": float(stats.tmean(x)),
            f"{name}sd": float(stats.tstd(x)),
            f"{name}se": float(stats.sem(x)),
        },
        "statsmodels": {f"{name}mean": d.mean, f"{name}se": d.std_mean},
    }


def join(*parts: Found) -> Found:
    out: Found = {}
    for part in parts:
        for package, values in part.items():
            out[package] = out.get(package, {}) | values
    return out


def two(x: Any, y: Any) -> Found:
    pooled, welch = stats.ttest_ind(x, y), stats.ttest_ind(x, y, equal_var=False)
    c = weightstats.CompareMeans.from_data(np.asarray(x, float), np.asarray(y, float))
    a, b = stats.tvar(x), stats.tvar(y)
    f, df = (a / b, (len(x), len(y))) if a > b else (b / a, (len(y), len(x)))
    sm_pooled, sm_welch = c.ttest_ind(), c.ttest_ind(usevar="unequal")
    return {
        "scipy": {
            **t(pooled, "pooled"),
            **t(welch, "welch"),
            "welch df": float(welch.df),
            **limits(tuple(pooled.confidence_interval()), "pooled"),
            **limits(tuple(welch.confidence_interval()), "welch"),
            "folded F p": min(1.0, 2 * float(stats.f.sf(f, df[0] - 1, df[1] - 1))),
        },
        "statsmodels": {
            "pooled se": float(c.std_meandiff_pooledvar),
            "pooled t": sm_pooled[0],
            "pooled p": sm_pooled[1],
            "welch t": sm_welch[0],
            "welch p": sm_welch[1],
            "welch df": sm_welch[2],
            **limits(c.tconfint_diff(), "pooled"),
            **limits(c.tconfint_diff(usevar="unequal"), "welch"),
        },
    }


def mean_limits(x: Any, name: str) -> Found:
    d = weightstats.DescrStatsW(np.asarray(x, float))
    ends = stats.t.interval(0.95, len(x) - 1, stats.tmean(x), stats.sem(x))
    return {
        "scipy": limits(ends, f"{name}mean"),
        "statsmodels": limits(d.tconfint_mean(), f"{name}mean"),
    }


def ttest_two_groups(d: Any) -> Found:
    f, m = (d.score[d.group == g] for g in "fm")
    return join(
        one(f, "f "),
        one(m, "m "),
        mean_limits(f, "f "),
        mean_limits(m, "m "),
        two(f, m),
    )


def ttest_graze(d: Any) -> Found:
    a, b = (d.gain[d.group == g] for g in ("continuous", "controlled"))
    return join(
        one(a, "continuous "),
        one(b, "controlled "),
        mean_limits(a, "continuous "),
        mean_limits(b, "controlled "),
        two(a, b),
    )


def alone(x: Any, center: float, side: str = "two-sided") -> Found:
    r = stats.ttest_1samp(x, center, alternative=side)
    name = "p" if side == "two-sided" else "p, greater"
    return join(one(x, ""), {"scipy": {"t": float(r.statistic), name: float(r.pvalue)}})


def ttest_one_group(d: Any) -> Found:
    return alone(d.time, 80, "greater")


def ttest_reading(d: Any) -> Found:
    x = d.score.repeat(d["count"])
    return join(alone(x, 30), mean_limits(x, ""))


def ttest_paired(d: Any) -> Found:
    r = stats.ttest_rel(d.before, d.after)
    w = weightstats.DescrStatsW(d.before - d.after)
    return {
        "scipy": {
            "t": float(r.statistic),
            "p": float(r.pvalue),
            "df": float(r.df),
            **limits(tuple(r.confidence_interval())),
        },
        "statsmodels": {
            "difference": float(w.mean),
            "se": float(w.std_mean),
            **limits(w.tconfint_mean()),
        },
    }


def ttest_bioequivalence(d: Any) -> Found:
    r = stats.ttest_rel(np.log(d.test), np.log(d.reference))
    out = {"ratio": float(stats.gmean(d.test / d.reference))}
    for level in (0.95, 0.90):
        ends = tuple(np.exp(tuple(r.confidence_interval(level))))
        out |= limits(ends, "ratio", f" {100 * level:.0f}%")
    return {"scipy": out}


def ttest_crossover(d: Any) -> Found:
    first, half = d["first"] == "for", (d.period1 - d.period2) / 2
    out: Found = {}
    for name, y in (("treatment", half[~first]), ("period", -half[~first])):
        both = two(half[first], y)
        for package, values in both.items():
            kept = {
                f"{name} {k}": v
                for k, v in values.items()
                if k not in ("folded F p", "pooled se")
                and not (name == "period" and k == "welch df")
            }
            out = join(out, {package: kept})
    return out


# NPAR1WAY


def groups(d: Any, by: str, value: str) -> dict[Any, Any]:
    return {k: g[value] for k, g in d.groupby(by, sort=False)}


def kruskal(g: Iterable[Any], name: str = "kruskal-wallis") -> dict[str, float]:
    r = stats.kruskal(*g)
    return {name: float(r.statistic), f"{name} p": float(r.pvalue)}


def rank_sum(x: Any, y: Any, correction: bool) -> float:
    r = stats.mannwhitneyu(x, y, use_continuity=correction, method="asymptotic")
    return float(r.pvalue)


def npar1way_arthritis(d: Any) -> Found:
    g = groups(one_by_one(d), "treatment", "response")
    a, b = g["Active"], g["Placebo"]
    return {"scipy": {"p": rank_sum(a, b, True), **kruskal(g.values())}}


def npar1way_edf(d: Any) -> Found:
    g = groups(one_by_one(d), "treatment", "response")
    r = stats.ks_2samp(g["Active"], g["Placebo"], method="asymp")
    return {"scipy": {"D": float(r.statistic)}}


def npar1way_exact(d: Any) -> Found:
    g = groups(d, "stimulant", "time")
    x, y = g[2].to_numpy(), g[1].to_numpy()

    def apart(a: Any, b: Any, axis: int) -> Any:
        return np.sum(a, axis=axis)

    # All ways to divide the ranks, also with equal values.
    r = stats.rankdata(np.concatenate([x, y]))
    test = stats.permutation_test(
        (r[: len(x)], r[len(x) :]), apart, n_resamples=np.inf, vectorized=True,
        alternative="greater",
    )  # fmt: skip
    return {
        "scipy": {
            "p": rank_sum(x, y, False),
            "exact p, one-sided": float(test.pvalue),
            **kruskal(g.values()),
        }
    }


def npar1way_two_doses(d: Any) -> Found:
    g = groups(d, "dose", "gain")
    f = stats.f_oneway(g[0], g[0.04])
    out = {"anova F": float(f.statistic), "anova p": float(f.pvalue)}
    return {"scipy": out | kruskal(g.values()) | {"p": rank_sum(g[0.04], g[0], True)}}


def npar1way_gossypol(d: Any) -> Found:
    g = groups(d, "dose", "gain")
    f = stats.f_oneway(*g.values())
    out = {"anova F": float(f.statistic), "anova p": float(f.pvalue)}
    return {"scipy": out | kruskal(g.values())}


def camis_kruskal(d: Any) -> Found:
    out = kruskal(groups(d, "group", "value").values())
    return {
        "scipy": {"chi-square": out["kruskal-wallis"], "p": out["kruskal-wallis p"]}
    }


def camis_birth_weight(d: Any) -> Found:
    g = groups(d, "group", "value")
    a, b = g["smoker"], g["non-smoker"]
    k = kruskal(g.values())
    return {
        "scipy": {
            "p corrected": rank_sum(a, b, True),
            "p": rank_sum(a, b, False),
            "kruskal-wallis chi-square": k["kruskal-wallis"],
            "kruskal-wallis p": k["kruskal-wallis p"],
        }
    }


def glm_smell(d: Any) -> Found:
    g = [x.smell.to_numpy() for _, x in d.groupby("age_group")]
    f, w = stats.f_oneway(*g), stats.f_oneway(*g, equal_var=False)
    s = oneway.anova_oneway(g, use_var="unequal")
    e = oneway.test_scale_oneway(g, method="equal", center="mean", transform="square")
    return {
        "scipy": {
            "F": float(f.statistic),
            "p": float(f.pvalue),
            "Welch F": float(w.statistic),
            "Welch p": float(w.pvalue),
        },
        "statsmodels": {
            "Welch F": s.statistic,
            "Welch df2": s.df_denom,
            "Welch p": s.pvalue,
            "Levene F": e.statistic,
            "Levene p": e.pvalue,
        },
    }


# CORR


PAIRS = (("weight", "oxygen"), ("weight", "runtime"), ("oxygen", "runtime"))


def corr_fitness(d: Any) -> Found:
    out = {}
    for a, b in PAIRS:
        x = d[[a, b]].dropna()
        for method, f in (
            ("pearson", stats.pearsonr),
            ("spearman", stats.spearmanr),
            ("kendall", partial(stats.kendalltau, method="asymptotic")),
        ):
            r = f(x[a], x[b])
            out |= {f"{method} {a} {b}": float(r.statistic)}
            out |= {f"{method} {a} {b} p": float(r.pvalue)}
    return {"scipy": out}


def corr_iris(d: Any) -> Found:
    out = {}
    for a in ("petal_length", "petal_width"):
        for b in ("sepal_length", "sepal_width"):
            x, name = d[[a, b]].dropna(), f"{a} {b}".replace("_", " ")
            r = stats.pearsonr(x[a], x[b])
            out |= {name: float(r.statistic), f"{name} p": float(r.pvalue)}
    return {"scipy": out}


# UNIVARIATE


def shape(x: Any, start: str = "") -> dict[str, float]:
    x = x.dropna()
    return {
        f"{start}mean": float(stats.tmean(x)),
        f"{start}sd": float(stats.tstd(x)),
        f"{start}variance": float(stats.tvar(x)),
        f"{start}median": float(np.median(x)),
        f"{start}mode": float(stats.mode(x).mode),
        f"{start}range": float(np.ptp(x)),
        f"{start}iqr": float(stats.iqr(x, interpolation="averaged_inverted_cdf")),
    }


def univariate_exam(d: Any) -> Found:
    return {"scipy": shape(d.score)}


def univariate_speed(d: Any) -> Found:
    x = d.speed.repeat(d["count"])
    return {
        "scipy": {
            "mean": float(stats.tmean(x)),
            "sd": float(stats.tstd(x)),
            "variance": float(stats.tvar(x)),
            "skewness": float(stats.skew(x, bias=False)),
            "kurtosis": float(stats.kurtosis(x, bias=False)),
            "cv": 100 * float(stats.variation(x, ddof=1)),
            "se": float(stats.sem(x)),
        }
    }


def univariate_pressure(d: Any) -> Found:
    out = shape(d.systolic, "systolic ") | shape(d.diastolic, "diastolic ")
    return {
        "scipy": out
        | {
            "trimmed mean 1": float(stats.trim_mean(d.systolic, 1 / 22)),
            "trimmed mean 3": float(stats.trim_mean(d.systolic, 3 / 22)),
            "MAD": float(stats.median_abs_deviation(d.systolic)),
        }
    }


def tests(x: Any, center: float = 0) -> Found:
    d = x - center
    r = stats.ttest_1samp(x, center)
    up, down = int((d > 0).sum()), int((d < 0).sum())
    m, p = descriptivestats.sign_test(x, center)
    return {
        "scipy": {
            "t": float(r.statistic),
            "t p": float(r.pvalue),
            "sign p": float(stats.binomtest(up, up + down).pvalue),
        },
        "statsmodels": {"sign M": float(m), "sign p": float(p)},
    }


def univariate_heights(d: Any) -> Found:
    x, w = d.height, weightstats.DescrStatsW(d.height)
    out = {
        k: v for k, v in shape(x).items() if k in ("mean", "sd", "variance", "median")
    }
    return join(
        {"scipy": out},
        mean_limits(x, ""),
        {"statsmodels": limits(w.tconfint_mean(0.1), "mean", " 90%")},
        tests(x, 66),
    )


def univariate_paired_scores(d: Any) -> Found:
    x = d.post - d.pre
    return join({"scipy": shape(x)}, tests(x))


def camis_signed_rank_small(d: Any) -> Found:
    x = d.b - d.a
    all_tests, out = tests(x)["scipy"], shape(x)
    return {
        "scipy": {
            "mean difference": out["mean"],
            "sd": out["sd"],
            "median": out["median"],
            **all_tests,
        }
    }


camis_signed_rank_large = camis_signed_rank_small


def means_grades(d: Any) -> Found:
    out = {
        "all mean": float(stats.tmean(d.score)),
        "all sd": float(stats.tstd(d.score)),
    }
    for (a, b), g in d.groupby(["status", "year"]):
        out[f"{a} {b} mean"] = float(stats.tmean(g.score))
        if len(g) > 1:
            out[f"{a} {b} sd"] = float(stats.tstd(g.score))
    return {"scipy": out}
