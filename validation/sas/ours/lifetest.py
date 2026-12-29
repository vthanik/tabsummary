"""PROC LIFETEST."""

from __future__ import annotations

from itertools import combinations
from typing import Any

from helpers import limits, p

import tabular_summary as ts

CELLS = ("adeno", "large", "small", "squamous")
FLEMING = ((0, 1), (1, 0), (1, 1), (0.5, 0.5), (0.5, 2))
NOT_COMPARED = {
    "lifetest_rmst": {
        "test of all four*": "This package compares two groups with this test",
    },
    "lifetest_transplant": {
        "* against *": "For pairs SAS takes the variance of all three groups; this "
        "package compares the two groups alone",
    },
    "whas500_survival": {
        "maxcombo*": "This package has no MaxCombo test",
        "modestly weighted*": "This package has no modestly weighted test",
    },
}


def steps(c: Any, name: str) -> dict[str, float]:
    """The table of a curve: one line for each time with an event."""
    out = {}
    for k in range(1, len(c.time)):
        if c.events[k]:
            t = f"{c.time[k]:g}"
            out[f"{name}: survival at {t}"] = c.survival[k]
            out[f"{name}: left at {t}"] = c.at_risk[k] - c.events[k]
            if c.survival[k] > 0:
                out[f"{name}: se at {t}"] = c.std_error[k]
    return out


def quarters(c: Any, name: str) -> dict[str, float]:
    out = {}
    for word, q in (("q25", 0.25), ("median", 0.5), ("q75", 0.75)):
        a = c.quantile(q)
        out |= {f"{name}{word}": a.estimate, **limits(a, f"{name}{word}")}
    return out


def lifetest_rats(d: Any) -> dict[str, float]:
    s, out = ts.stat, {}
    for g, name in ((0, "placebo"), (1, "drug")):
        x = d[d.treatment == g]
        c = s.kaplan_meier(x.days, x.died)
        out |= steps(c, name) | quarters(c, f"{name}: ")
        mean = c.mean_until(x.days[x.died == 1].max(), bias_corrected=True)
        out |= {f"{name}: mean": mean.estimate, f"{name}: mean se": mean.std_error}
    x = d[d.treatment == 1]
    left = len(x) - x.died.sum()
    out |= {
        "drug: events": x.died.sum(),
        "drug: censored": left,
        "drug: percent censored": 100 * s.proportion(left, len(x)).estimate,
    }
    for method in ("log-rank", "wilcoxon"):
        a = s.log_rank(d.days, d.died, d.treatment, method=method)
        b = s.log_rank(d.days, d.died, d.treatment, method=method, strata=d.sex)
        out |= p(a, method) | p(b, f"{method}, strata sex")
    return out


def lifetest_lung(d: Any) -> dict[str, float]:
    s, out = ts.stat, {}
    for g in CELLS:
        x = d[d.cell == g]
        out |= steps(s.kaplan_meier(x.days, x.died), g)
    a = s.log_rank(d.days, d.died, d.cell)
    out |= p(a, "log-rank") | {"log-rank df": a.df}
    out |= p(s.log_rank(d.days, d.died, d.cell, method="wilcoxon"), "wilcoxon")
    both = zip(a.more["groups"], a.more["observed"], a.more["expected"], strict=True)
    out |= {f"log-rank statistic {g}": seen - e for g, seen, e in both}
    return out


def lifetest_rmst(d: Any) -> dict[str, float]:
    s, out = ts.stat, {}
    for g in CELLS:
        x = d[d.cell == g]
        c = s.kaplan_meier(x.days, x.died)
        whole, part = c.mean_until(186), c.mean_until(90)
        out |= {
            f"{g} rmst": whole.estimate,
            f"{g} rmst se": whole.std_error,
            f"{g} lost to 90": 90 - part.estimate,
            f"{g} lost to 90 se": part.std_error,
        }
    for a, b in combinations(CELLS, 2):
        x = d[d.cell.isin((a, b))]
        r, name = s.rmst(x.days, x.died, x.cell, 186, reference=b), f"{a}-{b}"
        out |= {
            f"{name} difference": r.estimate,
            f"{name} se": r.std_error,
            f"{name} chi-square": (r.estimate / r.std_error) ** 2,
            f"{name} p": r.p_value,
        }
    return out


RISK = {1: "ALL", 2: "low risk", 3: "high risk"}


def lifetest_competing(d: Any) -> dict[str, float]:
    s, group = ts.stat, d.disease.map(RISK)
    curves = s.cumulative_incidence(d.days / 365.25, d.status, group)
    out: dict[str, float] = {}
    for name, c in curves.items():
        for year in (0.5, 1, 1.5, 2, 4, 6):
            if name == "ALL" and year == 6:
                continue  # Nobody was followed for so long.
            k = int((c.time <= year).sum()) - 1
            text = f"{name} {{}}at {year:g} years"
            out |= {
                text.format(""): c.incidence[k],
                text.format("se "): c.std_error[k],
            }
            if c.incidence[k] > 0:
                out |= {
                    text.format("low "): c.conf_low[k],
                    text.format("high "): c.conf_high[k],
                }
    test = s.gray_test(d.days, d.status, group)
    return out | p(test, "gray") | {"gray df": test.df}


def lifetest_transplant(d: Any) -> dict[str, float]:
    return p(ts.stat.log_rank(d.days, d.status > 0, d.disease), "log-rank")


def lifetest_life_table(d: Any) -> dict[str, float]:
    s, out = ts.stat, {}
    # Two lines for each year: those who died and those who left.
    time = [y + 0.5 for y in d.year] * 2
    event = [1] * len(d) + [0] * len(d)
    t = s.life_table(time, event, range(16), counts=[*d.died, *d.withdrawn])
    for k in range(15):
        out |= {
            f"year {k} at risk": t.effective[k],
            f"year {k} share": t.failure[k],
            f"year {k} survival at start": t.survival[k],
        }
        if k:
            out[f"year {k} survival se"] = t.std_error[k]
    return out


def whas500_survival(d: Any) -> dict[str, float]:
    s, years = ts.stat, (d.lenfol / 365.25).round(2)
    no = d.afb == 0
    c = s.kaplan_meier(years[no], d.fstat[no])
    out = quarters(c, "no ")
    for unseen in ("no median high", "no q75 high"):
        del out[unseen]  # The curve does not go so far down; SAS prints a point.
    for t, a in zip(("1 year", "3 years", "5 years"), c.at([1, 3, 5]), strict=True):
        out |= {f"no at {t}": a.estimate, f"no at {t} se": a.std_error}
    for method in ("log-rank", "wilcoxon"):
        out |= p(s.log_rank(years, d.fstat, d.afb, method=method), method)
    ratio = s.hazard_ratio(d.lenfol, d.fstat, 1 - d.afb, ties="breslow")
    out |= {
        "log hazard ratio": ratio.more["log_estimate"],
        "log hazard ratio se": ratio.more["log_std_error"],
        "hazard ratio": ratio.estimate,
        **limits(ratio, "hazard ratio"),
        "hazard ratio chi-square": ratio.statistic,
        "hazard ratio p": ratio.p_value,
    }

    def test(name: str, method: str, **more: float) -> dict[str, float]:
        return p(s.log_rank(d.lenfol, d.fstat, d.afb, method=method, **more), name)

    out |= test("log-rank in days", "log-rank") | test("wilcoxon in days", "wilcoxon")
    out |= test("tarone", "tarone-ware") | test("peto", "peto")
    out |= test("modified peto", "modified peto")
    for rho, gamma in FLEMING:
        name = f"fleming {rho:g} {gamma:g}"
        out |= test(name, "fleming-harrington", rho=rho, gamma=gamma)
    return out
