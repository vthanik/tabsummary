"""PROC CORR."""

from __future__ import annotations

from typing import Any

from helpers import limits

import tabular_summary as ts

PAIRS = (("weight", "oxygen"), ("weight", "runtime"), ("oxygen", "runtime"))


def corr_fitness(d: Any) -> dict[str, float]:
    out = {}
    for method in ("pearson", "spearman", "kendall"):
        for a, b in PAIRS:
            r = ts.stat.correlation(d[a], d[b], method)
            out |= {f"{method} {a} {b}": r.estimate, f"{method} {a} {b} p": r.p_value}
    return out


def corr_fisher(d: Any) -> dict[str, float]:
    out = {}
    for a, b in PAIRS:
        r = ts.stat.correlation(d[a], d[b])
        name = f"{a} {b}"
        out |= {
            f"{name} estimate": r.more["adjusted"],
            f"{name} p": fisher_p(d[a], d[b]),
        }
        out |= limits(r, name)
    return out


def fisher_p(x: Any, y: Any) -> float:
    """The p-value of Fisher's z, which SAS prints here, not the one of t.

    ``correlation`` gives the t test. The interval has the same z inside: its p-value
    is where the interval touches 0. SAS leaves out the bias in this test.
    """
    from scipy import optimize

    side = "conf_low" if ts.stat.correlation(x, y).estimate > 0 else "conf_high"

    def end(level: float) -> float:
        return float(
            getattr(
                ts.stat.correlation(x, y, bias_adjusted=False, confidence=level), side
            )
        )

    if end(1 - 1e-5) * end(0.5) > 0:
        return 0.0
    return 1 - float(optimize.brentq(end, 1e-6, 1 - 1e-6, xtol=1e-14))


def corr_iris(d: Any) -> dict[str, float]:
    out = {}
    for a in ("petal_length", "petal_width"):
        for b in ("sepal_length", "sepal_width"):
            r = ts.stat.correlation(d[a], d[b])
            name = f"{a} {b}".replace("_", " ")
            out |= {name: r.estimate, f"{name} p": r.p_value}
    for a in ("petal_length", "petal_width", "sepal_length", "sepal_width"):
        name = a.replace("_", " ")
        out |= {f"{name} mean": ts.stat.mean(d[a]), f"{name} sd": ts.stat.sd(d[a])}
    return out
