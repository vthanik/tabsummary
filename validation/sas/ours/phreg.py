"""PROC PHREG. SAS takes the ties of Breslow if nothing is said."""

from __future__ import annotations

import math
from typing import Any

from helpers import limits

import tabular_summary as ts

NOT_COMPARED = {
    "phreg_firth": {"*": "This package has no Firth correction for a Cox model"},
}


def whole(a: Any, name: str, ratio: bool = True) -> dict[str, float]:
    """One line of the table of a model: a row on the scale of the logarithm."""
    out = {
        f"{name} estimate": a.estimate,
        f"{name} se": a.std_error,
        f"{name} wald": (a.estimate / a.std_error) ** 2,
        f"{name} p": a.p_value,
    }
    return out | ({f"{name} hazard ratio": math.exp(a.estimate)} if ratio else {})


def phreg_rats(d: Any) -> dict[str, float]:
    m = ts.stat.cox(d.days, d.died, {"group": d.group}, ties="breslow")
    likelihood, score = (
        ts.stat.hazard_ratio(d.days, d.died, d.group, ties="breslow", test=t)
        for t in ("likelihood ratio", "score")
    )
    row = whole(m.estimates[0], "x")
    with_group = -2 * m.fit.log_likelihood
    return {
        "-2 log likelihood without": with_group + likelihood.statistic,
        "-2 log likelihood with": with_group,
        "likelihood ratio": likelihood.statistic,
        "likelihood ratio p": likelihood.p_value,
        "score": score.statistic,
        "score p": score.p_value,
        "wald": row["x wald"],
        "wald p": row["x p"],
        "estimate": row["x estimate"],
        "se": row["x se"],
        "hazard ratio": row["x hazard ratio"],
    }


def phreg_lung(d: Any) -> dict[str, float]:
    x = d.assign(
        test=(d.therapy == "test").astype(int), before=(d.prior > 0).astype(int)
    )
    model = ["karnofsky", "months", "age", "cell", "before", "test", "before:test"]
    large = {"cell": "large"}
    m = ts.stat.cox(x.days, x.died, x, model, reference=large, ties="breslow")
    out: dict[str, float] = {}
    for a in m.estimates:
        name = {"before": "prior", "before*test": "prior*test"}
        out |= whole(a, a.level or name.get(a.column, a.column), ratio=False)
    three = next(t for t in m.tests if t.column == "cell")
    out |= {"cell, 3 df": three.statistic, "cell, 3 df p": three.p_value}
    small = ts.stat.cox(
        x.days, x.died, x, ["karnofsky", "cell", "before", "test", "before:test"],
        reference=large, per={"karnofsky": 10}, ties="breslow",
    )  # fmt: skip
    for a in small.ratios:
        if a.column == "karnofsky":
            out["smaller model: karnofsky 10 hazard ratio"] = a.estimate
            out |= limits(a, "smaller model: karnofsky 10")
        elif a.level == "adeno" or a.column == "test":
            name = "adeno against large" if a.level else "test without prior"
            out[f"smaller model: {name}"] = a.estimate
            out |= limits(a, f"smaller model: {name}")
    return out


def phreg_fine_gray(d: Any) -> dict[str, float]:
    s, out = ts.stat, {}
    low, high = (d.disease == 2).astype(int), (d.disease == 3).astype(int)
    a = s.fine_gray(d.days, d.status, low, covariates={"high": high})
    b = s.fine_gray(d.days, d.status, high, covariates={"low": low})
    for r, name in ((a, "low risk"), (b, "high risk")):
        log, se = r.more["log_estimate"], r.more["log_std_error"]
        out |= {
            f"{name} estimate": log,
            f"{name} se": se,
            f"{name} wald": (log / se) ** 2,
            f"{name} p": r.p_value,
            f"{name} hazard ratio": r.estimate,
            **limits(r, name),
        }
    # With "high risk" as the group to divide by.
    c = s.fine_gray(d.days, d.status, low, covariates={"all": 1 - low - high})
    out |= {"low against high risk": c.estimate, **limits(c, "low against high risk")}
    # Both together: from the three single variances.
    x = [a.more["log_estimate"], b.more["log_estimate"]]
    v = [r.more["log_std_error"] ** 2 for r in (a, b, c)]
    between = (v[0] + v[1] - v[2]) / 2
    chi = (v[1] * x[0] ** 2 - 2 * between * x[0] * x[1] + v[0] * x[1] ** 2) / (
        v[0] * v[1] - between**2
    )
    out |= {"disease, 2 df": chi, "disease, 2 df p": math.exp(-chi / 2)}
    for kind, name in ((1, "relapse alone"), (2, "death alone")):
        data = {"low risk": low, "high risk": high}
        m = s.cox(d.days, d.status == kind, data, ties="breslow")
        for r in m.estimates:
            out |= {
                f"{name}: {r.column} estimate": r.estimate,
                f"{name}: {r.column} se": r.std_error,
                f"{name}: {r.column} p": r.p_value,
            }
    return out


def phreg_recurrent(d: Any) -> dict[str, float]:
    s, x = ts.stat, d[d.stop > d.start].reset_index(drop=True)
    names, out = ["treatment", "number", "size"], {}
    how = {"start": x.start, "ties": "breslow"}
    for a in s.cox(x.stop, x.event, x, names, **how).estimates:
        out |= whole(a, a.column)
    robust = s.cox(x.stop, x.event, x, names, robust=True, id=x.patient, **how)
    for a in robust.estimates:
        row = whole(a, f"{a.column} robust")
        out |= {k: v for k, v in row.items() if k.split()[-1] in ("se", "wald", "p")}
    for visit in range(1, 5):
        g = x[x.visit == visit].reset_index(drop=True)
        a = s.cox(g.stop - g.start, g.event, g, names, ties="breslow").estimates[0]
        name = f"treatment{visit} by visit, gap time"
        out |= {
            f"{name} estimate": a.estimate,
            f"{name} se": a.std_error,
            f"{name} p": a.p_value,
        }
    return out
