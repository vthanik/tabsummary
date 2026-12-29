"""PROC NPAR1WAY, and the comparisons of ranks from CAMIS."""

from __future__ import annotations

from typing import Any

from helpers import limits, one_by_one, p

import tabular_summary as ts

OTHER = "This package has no test on Savage scores"
NOT_COMPARED = {
    "npar1way_savage": {"*": OTHER},
    "npar1way_gossypol": {
        "savage*": OTHER,
        "KS*": "This package compares two groups with this test, not five",
        "CM*": "This package has no test of Cramer and von Mises for groups",
    },
}


def groups(d: Any, by: str, value: str) -> dict[Any, Any]:
    return {k: g[value] for k, g in d.groupby(by, sort=False)}


def wilcoxon(x: Any, y: Any, correction: bool) -> dict[str, float]:
    z, t = (ts.stat.wilcoxon(x, y, m, correction) for m in ("normal", "t"))
    return {
        "z": z.statistic,
        "p, one-sided": z.more["p_one_sided"],
        "p": z.p_value,
        "t p, one-sided": t.more["p_one_sided"],
        "t p": t.p_value,
        **p(ts.stat.kruskal_wallis([x, y]), "kruskal-wallis"),
    }


def npar1way_arthritis(d: Any) -> dict[str, float]:
    g = groups(one_by_one(d), "treatment", "response")
    a, b = g["Active"], g["Placebo"]
    w, m = ts.stat.wilcoxon(a, b), ts.stat.median_test([a, b])
    return wilcoxon(a, b, correction=True) | {
        "rank sum active": w.more["rank_sum"],
        "rank sum placebo": ts.stat.wilcoxon(b, a).more["rank_sum"],
        "standard deviation of the rank sum": w.more["sd"],
        "median score active": m.more["scores"][0],
        "median z": m.more["z"],
        "median p, one-sided": m.p_value / 2,
        "median p": m.p_value,
        **p(m, "median chi-square"),
    }


def npar1way_edf(d: Any) -> dict[str, float]:
    g = groups(one_by_one(d), "treatment", "response")
    k = ts.stat.ks_test(g["Active"], g["Placebo"])
    n = k.n
    return {
        "D": k.statistic,
        "KSa": k.more["ksa"],
        "KS": k.more["ksa"] / n**0.5,
        "p": k.p_value,
    }


def npar1way_exact(d: Any) -> dict[str, float]:
    g = groups(d, "stimulant", "time")
    e = ts.stat.wilcoxon(g[2], g[1], "exact")
    return wilcoxon(g[2], g[1], correction=False) | {
        "rank sum": e.statistic,
        "exact p, one-sided": e.more["p_one_sided"],
        "exact p": e.p_value,
    }


def npar1way_two_doses(d: Any) -> dict[str, float]:
    g = groups(d, "dose", "gain")
    a, b = g[0.04], g[0]
    out = p(ts.stat.anova([b, a]), "anova F") | wilcoxon(a, b, correction=True)
    out["rank sum 0.04"] = ts.stat.wilcoxon(a, b).more["rank_sum"]
    out["anova p"] = out.pop("anova F p")
    return out


def npar1way_gossypol(d: Any) -> dict[str, float]:
    s, g = ts.stat, groups(d, "dose", "gain")
    f, k = s.anova(g), s.kruskal_wallis(g)
    sums = {f"rank sum {dose:g}": v for dose, v in k.more["scores"].items()}
    middle = s.mean(d.gain)
    among = sum(len(v) * (s.mean(v) - middle) ** 2 for v in g.values())
    return {
        "anova F": f.statistic,
        "anova p": f.p_value,
        "anova sum of squares among": among,
        "anova sum of squares within": among / f.df / f.statistic * f.df2,
        **sums,
        **p(k, "kruskal-wallis"),
        "kruskal-wallis df": k.df,
        **p(s.median_test(g), "median test"),
        **p(s.van_der_waerden(g), "van der waerden"),
    }


def npar1way_hodges_lehmann(d: Any) -> dict[str, float]:
    g = groups(d, "stimulant", "time")
    a, e = (
        ts.stat.hodges_lehmann(g[2], g[1], m, 0.98) for m in ("asymptotic", "exact")
    )
    return {
        "shift": a.estimate,
        "standard error": a.std_error,
        **limits(a, "", ", asymptotic"),
        **limits(e, "", ", exact"),
    }


def camis_kruskal(d: Any) -> dict[str, float]:
    k = ts.stat.kruskal_wallis(groups(d, "group", "value"))
    return {"chi-square": k.statistic, "df": k.df, "p": k.p_value}


def camis_birth_weight(d: Any) -> dict[str, float]:
    s, g = ts.stat, groups(d, "group", "value")
    a, b = g["smoker"], g["non-smoker"]
    fixed, plain = s.wilcoxon(a, b), s.wilcoxon(a, b, correction=False)
    k = s.kruskal_wallis(g)
    return {
        "rank sum smoker": fixed.more["rank_sum"],
        "z corrected": fixed.statistic,
        "p corrected": fixed.p_value,
        "z": plain.statistic,
        "p": plain.p_value,
        "p exact": s.wilcoxon(a, b, "exact").p_value,
        "kruskal-wallis chi-square": k.statistic,
        "kruskal-wallis p": k.p_value,
        "shift": s.hodges_lehmann(a, b).estimate,
        **limits(s.hodges_lehmann(a, b), "shift"),
        **limits(s.hodges_lehmann(a, b, "exact"), "shift exact"),
    }
