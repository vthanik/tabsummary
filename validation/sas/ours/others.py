"""PROC STDRATE, PROC MIANALYZE and PROC MULTTEST."""

from __future__ import annotations

from typing import Any

from helpers import limits

import tabsummary as ts


def stdrate_florida(d: Any) -> dict[str, float]:
    s, per = ts.stat, 100_000
    out = {"all rate": s.rate(d.events.sum(), d.years.sum(), per).estimate}
    for x in d[d.events > 0].itertuples():
        a = s.rate(x.events, x.years, per, "normal")
        out |= {f"{x.age} rate": a.estimate, f"{x.age} se": a.std_error}
        out |= limits(a, x.age)
    return out


def stdrate_two_states(d: Any) -> dict[str, float]:
    out = {}
    for (sex, age), g in d.groupby(["sex", "age"]):
        g, name = g.set_index("state"), f"{sex} {age}"
        a, b = g.loc["Alaska"], g.loc["Florida"]
        r = ts.stat.rate_ratio([a.events, b.events], [a.years, b.years])
        for state, x in (("Alaska", a), ("Florida", b)):
            rate = ts.stat.rate(x.events, x.years, 1000).estimate
            out[f"{name} {state} rate"] = rate
        out |= {f"{name} ratio": r.estimate, **limits(r, f"{name} ratio")}
    return out


def stdrate_school(d: Any) -> dict[str, float]:
    s, out = ts.stat, {}
    a, b = d[d.smoking == "No"], d[d.smoking == "Yes"]
    x = list(zip(a.cases, b.cases, strict=True))
    n = list(zip(a.children, b.children, strict=True))
    for k, (events, denominator) in enumerate(zip(x, n, strict=True), 1):
        r, name = (
            s.risk_difference(events, denominator, "wald"),
            f"stratum{k} difference",
        )
        out |= {name: r.estimate, f"{name} se": r.std_error, **limits(r, name)}
    return out | {
        "common difference": s.common_risk_difference(x, n).estimate,
    }


SATO = "SAS takes the plain variance of each stratum here, this package the one of Sato"
NOT_COMPARED = {"stdrate_school": {"common difference ?*": SATO}}


def mianalyze_fitness(d: Any) -> dict[str, float]:
    """The manual prints the two parts of the variance, not the 25 estimates.

    So 25 estimates are made which have that mean and that variance between them.
    """
    out = {}
    for x in d.itertuples():
        m = x.sets
        steps = [k - (m - 1) / 2 for k in range(m)]
        scale = (x.between / (sum(v * v for v in steps) / (m - 1))) ** 0.5
        a = ts.stat.pool_imputations(
            [x.estimate + v * scale for v in steps],
            [x.within**0.5] * m,
            complete_df=x.df_complete,
        )
        out |= {
            f"{x.variable} total variance": a.std_error**2,
            f"{x.variable} df": a.df,
            f"{x.variable} se": a.std_error,
            **limits(a, x.variable),
        }
    return out


def multtest_pvalues(d: Any) -> dict[str, float]:
    out = {}
    for method, name in (
        ("holm", "Holm"),
        ("hochberg", "Hochberg"),
        ("fdr", "false discovery"),
    ):
        adjusted = ts.stat.p_adjust(d.p, method)
        out |= {f"test {t} {name}": v for t, v in zip(d.test, adjusted, strict=True)}
    return out


def multtest_trend(d: Any) -> dict[str, float]:
    """The trend with the variance for fixed margins: the line "correlation"."""
    out, doses = {}, sorted(d.dose.unique())
    n = d.groupby("dose").size()
    for k in range(1, 11):
        x = d.groupby("dose")[f"effect{k}"].sum()
        a = ts.stat.cmh(
            [[[x[g], n[g] - x[g]] for g in doses]], kind="correlation", row_scores=doses
        )
        out[f"effect {k} p"] = a.p_value
    return out
