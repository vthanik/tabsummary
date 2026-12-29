"""The examples of R's own help pages, with this package."""

from __future__ import annotations

from typing import Any

import numpy as np
from helpers import crossed, limits

import tabular_summary as ts

NOT_COMPARED = {
    "mendel_binomial": {
        "p": "R adds up all results that are less likely than this one, PROC FREQ and "
        "this package take the smaller tail twice; this example compares that too"
    }
}


def test(a: Any, name: str = "", df: bool = True) -> dict[str, float]:
    start = f"{name} " if name else ""
    out = {f"{start}statistic": a.statistic, f"{start}p": a.p_value}
    return out | ({f"{start}df": a.df} if df else {})


def groups(d: Any, value: str, group: str) -> dict[Any, Any]:
    return {k: g[value] for k, g in d.groupby(group)}


def sleep_t_test(d: Any) -> dict[str, float]:
    x, y = groups(d, "extra", "group").values()
    a = ts.stat.t_test(x, y)
    b = ts.stat.t_test(x.to_numpy(), y.to_numpy(), paired=True)
    return {
        **test(a, "welch"),
        "difference": a.estimate,
        **limits(a, "welch"),
        **test(b, "paired"),
        "paired difference": b.estimate,
        **limits(b, "paired"),
    }


def mtcars_two_groups(d: Any) -> dict[str, float]:
    s, g = ts.stat, groups(d, "mpg", "am")
    x, y = g.values()
    a, w = s.t_test(x, y, equal_variances=True), s.wilcoxon(x, y)
    n = len(x)
    # R subtracts the smallest rank sum that is possible.
    return {
        **test(a, "pooled"),
        **limits(a, "pooled"),
        "rank sum W": w.more["rank_sum"] - n * (n + 1) / 2,
        "rank sum p": w.p_value,
        "variance p": s.equal_variances(g).p_value,
    }


def depression_signed_rank(d: Any) -> dict[str, float]:
    a, n = ts.stat.signed_rank(d.before, d.after), len(d)
    # SAS and this package give the distance to the middle, R the rank sum.
    return {"V": a.statistic + n * (n + 1) / 4, "p": a.p_value}


def airquality_kruskal(d: Any) -> dict[str, float]:
    return test(ts.stat.kruskal_wallis(groups(d, "Ozone", "Month")))


def rounding_friedman(d: Any) -> dict[str, float]:
    return test(ts.stat.friedman(d))


def insect_sprays(d: Any) -> dict[str, float]:
    s, g = ts.stat, groups(d, "count", "spray")
    return {
        **test(s.equal_variances(g, "bartlett"), "bartlett"),
        **test(s.welch_anova(g), "welch", df=False),
        **test(s.anova(g), "equal variances", df=False),
        **test(s.kruskal_wallis(g), "kruskal"),
    }


def plant_growth(d: Any) -> dict[str, float]:
    g = groups(d, "weight", "group")
    f = ts.stat.anova(g)
    out = {"F": f.statistic, "p": f.p_value}
    for a in ts.stat.tukey(g):
        one, two = a.more["group"], a.more["reference"]
        sign = 1 if one > two else -1
        ends = sorted((sign * a.conf_low, sign * a.conf_high))
        name = f"{max(one, two)}-{min(one, two)}"
        out |= {f"{name} difference": sign * a.estimate, f"{name} p Tukey": a.p_value}
        out |= limits(tuple(ends), name)
    return out


def warpbreaks_two_way(d: Any) -> dict[str, float]:
    m = ts.stat.linear(
        d.breaks, d, ["wool", "tension"], reference={"wool": "A", "tension": "L"}
    )
    out = {}
    for a in m.tests:
        out |= {f"{a.column} F": a.statistic, f"{a.column} p": a.p_value}
    for a in m.estimates[1:]:
        name = f"{a.level} - {a.reference}"
        out |= {name: a.estimate, f"{name} se": a.std_error}
    return out


def tooth_growth(d: Any) -> dict[str, float]:
    x = {"vc": (d.supp == "VC").astype(int), "dose": d.dose}
    m = ts.stat.linear(d.len, x, ["vc", "dose", "vc:dose"])
    out = {"R-square": m.more["r_squared"], "residual sd": m.more["residual_sd"]}
    names = ("intercept", "VC - OJ", "dose", "VC*dose")
    for a, name in zip(m.estimates, names, strict=True):
        out |= {name: a.estimate, f"{name} se": a.std_error, f"{name} p": a.p_value}
    return out


def tea_tasting(d: Any) -> dict[str, float]:
    a = ts.stat.fisher(crossed(d, "guess", "truth", "count", "AB", "AB"))
    return {"p, one-sided": a.more["greater"], "p": a.p_value}


def job_satisfaction(d: Any) -> dict[str, float]:
    t = crossed(d, "income", "satisfaction", "count", "ABCD", "ABCD")
    return {"fisher p": ts.stat.fisher(t).p_value}


def party_gender(d: Any) -> dict[str, float]:
    return test(ts.stat.chi_square(crossed(d, "gender", "party", "count", "AB", "ABC")))


def approval_mcnemar(d: Any) -> dict[str, float]:
    t = crossed(d, "first", "second", "count", "AB", "AB")
    return {
        **test(ts.stat.mcnemar(t, "corrected"), "corrected", df=False),
        **test(ts.stat.mcnemar(t), "plain", df=False),
    }


def by_department(d: Any) -> list[np.ndarray]:
    names = ("Admitted", "Rejected"), ("Male", "Female")
    return [
        crossed(g, "admit", "gender", "count", *names) for _, g in d.groupby("dept")
    ]


def admissions_cmh(d: Any) -> dict[str, float]:
    tables = by_department(d)
    odds = ts.stat.common_odds_ratio(tables)
    return {
        **test(ts.stat.cmh(tables)),
        "odds ratio": odds.estimate,
        **limits(odds, "odds ratio"),
    }


def smokers_four_groups(d: Any) -> dict[str, float]:
    table = np.column_stack([d.smokers, d.patients - d.smokers])
    trend = ts.stat.cochran_armitage(d.smokers, d.patients)
    return {
        **test(ts.stat.chi_square(table)),
        "trend statistic": trend.statistic**2,
        "trend p": trend.p_value,
        "trend df": 1,
    }


def mendel_binomial(d: Any) -> dict[str, float]:
    x, n = int(d.events[0]), int(d.n[0])
    share = ts.stat.proportion(x, n, "exact")
    p = ts.stat.binomial_test(x, n, 0.75).p_value
    return {
        "share": share.estimate,
        "p, smaller tail twice": p,
        **limits(share, "exact"),
    }


def rates_two_groups(d: Any) -> dict[str, float]:
    a = ts.stat.rate_ratio(d.events, d.years, "exact")
    return {"rate ratio": a.estimate, **limits(a, "exact")}


def tuna_correlation(d: Any) -> dict[str, float]:
    s, x, y = ts.stat, d.lightness, d.score
    a = s.correlation(x, y, bias_adjusted=False)
    return {
        "pearson": a.estimate,
        "pearson p": a.p_value,
        **limits(a, "pearson"),
        "kendall": s.correlation(x, y, "kendall").estimate,
        "spearman": s.correlation(x, y, "spearman").estimate,
    }


def precipitation_normality(d: Any) -> dict[str, float]:
    s, x = ts.stat, d.rain
    a = s.normality(x)
    out = {"shapiro-wilk W": a.statistic, "shapiro-wilk p": a.p_value}
    return out | {"q1": s.q1(x), "median": s.median(x), "q3": s.q3(x)}


def dobson_poisson(d: Any) -> dict[str, float]:
    first = {"outcome": 1, "treatment": 1}
    x = d.astype({"outcome": str, "treatment": str})
    m = ts.stat.poisson(
        x.counts, x, ["outcome", "treatment"], reference={k: "1" for k in first}
    )
    out = {"log likelihood": m.fit.log_likelihood}
    for a in m.estimates:
        name = f"{a.column} {a.level}" if a.level else "intercept"
        out[f"{name} se"] = a.std_error
        if a.column != "treatment":  # They are 0: nothing to compare as a share.
            out[name] = a.estimate
    return out


def infert_logistic(d: Any) -> dict[str, float]:
    s, names, out = ts.stat, ["spontaneous", "induced"], {}
    for a in s.logistic(d.case, d, names).estimates:
        out |= {
            a.column: a.estimate,
            f"{a.column} se": a.std_error,
            f"{a.column} p": a.p_value,
        }
    one = [1] * len(d)
    for a in s.cox(one, d.case, d, names, strata=d.stratum, ties="discrete").estimates:
        out |= {f"matched {a.column}": a.estimate}
        out |= {f"matched {a.column} se": a.std_error}
    return out


def cox(m: Any) -> dict[str, float]:
    out = {}
    for a, r in zip(m.estimates, m.ratios, strict=True):
        n = a.column
        out |= {n: a.estimate, f"{n} se": a.std_error, f"{n} p": a.p_value}
        out |= {f"{n} ratio": r.estimate, **limits(r, f"{n} ratio")}
    return out


def lung_survival(d: Any) -> dict[str, float]:
    s, out = ts.stat, {}
    for k, name in ((1, "men"), (2, "women")):
        x = d[d.sex == k]
        c = s.kaplan_meier(x.time, x.status)
        for word, q in (("q25", 0.25), ("median", 0.5), ("q75", 0.75)):
            a = c.quantile(q)
            out |= {f"{name}: {word}": a.estimate, **limits(a, f"{name}: {word}")}
        if k == 1:
            year = c.at([365])[0]
            out |= {"men: at 365 days": year.estimate}
            out |= {"men: se at 365 days": year.std_error}
    a = s.log_rank(d.time, d.status, d.sex)
    peto = s.log_rank(
        d.time, d.status, d.sex, method="fleming-harrington", rho=1, gamma=0
    )
    names = ["age", "sex"]
    out |= {"log-rank": a.statistic, "log-rank p": a.p_value, "peto": peto.statistic}
    out |= cox(s.cox(d.time, d.status, d, names))
    tests = s.proportional_hazards(d.time, d.status, {n: d[n] for n in names})
    for t, n in zip(tests, names, strict=False):  # The last test is of all together.
        out[f"proportional {n} p"] = t.p_value
    return out


def ovarian_survival(d: Any) -> dict[str, float]:
    a = ts.stat.log_rank(d.futime, d.fustat, d.rx)
    return {
        "log-rank": a.statistic,
        "log-rank p": a.p_value,
        "expected 1": a.more["expected"][0],
        "expected 2": a.more["expected"][1],
        **cox(ts.stat.cox(d.futime, d.fustat, d, ["rx", "age"])),
    }


def veteran_strata(d: Any) -> dict[str, float]:
    how = {"strata": d.celltype}
    a = ts.stat.log_rank(d.time, d.status, d.trt, **how)
    return {
        "log-rank, strata cell": a.statistic,
        "log-rank, strata cell p": a.p_value,
        **cox(ts.stat.cox(d.time, d.status, d, ["trt", "karno"], **how)),
    }


def heart_transplant(d: Any) -> dict[str, float]:
    names = ["age", "surgery", "transplant"]
    return cox(ts.stat.cox(d.stop, d.event, d, names, start=d.start))


def mgus2_competing(d: Any) -> dict[str, float]:
    out = {}
    for cause, name in ((1, "disease"), (2, "death")):
        c = ts.stat.cumulative_incidence(d.time, d.kind, cause=cause)
        for month in (60, 120, 240):
            k = int((c.time <= month).sum()) - 1
            out[f"{name} at {month} months"] = c.incidence[k]
    return out
