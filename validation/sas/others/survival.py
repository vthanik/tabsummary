"""LIFETEST and PHREG in lifelines and statsmodels."""

from __future__ import annotations

from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd
from helpers import limits
from lifelines import KaplanMeierFitter
from lifelines.statistics import multivariate_logrank_test
from lifelines.utils import restricted_mean_survival_time
from scipy import stats
from statsmodels.duration.hazard_regression import PHReg
from statsmodels.duration.survfunc import CumIncidenceRight, SurvfuncRight, survdiff

Found = dict[str, dict[str, float]]
CELLS = ("adeno", "large", "small", "squamous")
RMST = (
    "lifelines gives only how much the time to the event varies between subjects, "
    "not the error of the mean"
)
NOT_AVAILABLE = {
    "lifetest_rmst": {"* se": RMST, "* chi-square": RMST, "* p": RMST},
    "lifetest_life_table": {
        "*": "lifelines and statsmodels have no table with half of those who left"
    },
    "lifetest_competing": {
        "gray*": "lifelines and statsmodels have no test of Gray",
        "* low *": "statsmodels gives no limits for this curve; lifelines moves "
        "events of the same day apart at random",
        "* high *": "statsmodels gives no limits for this curve; lifelines moves "
        "events of the same day apart at random",
    },
    "whas500_survival": {
        "modified peto*": "lifelines and statsmodels have no modified Peto test",
        "maxcombo*": "lifelines and statsmodels have no MaxCombo test",
        "modestly weighted*": "lifelines and statsmodels have no such test",
    },
    "phreg_fine_gray": {
        "*": "lifelines and statsmodels have no model of Fine and Gray"
    },
}


def steps(time: Any, event: Any, name: str) -> Found:
    k = KaplanMeierFitter().fit(time, event)
    e = k.event_table[k.event_table.observed > 0]
    share = k.survival_function_.iloc[:, 0]
    s = SurvfuncRight(np.asarray(time, float), np.asarray(event, int))
    out: Found = {"lifelines": {}, "statsmodels": {}}
    for t in e.index:
        out["lifelines"] |= {
            f"{name}: survival at {t:g}": float(share[t]),
            f"{name}: left at {t:g}": float(e.at_risk[t] - e.observed[t]),
        }
    lines = zip(
        s.surv_times, s.surv_prob, s.surv_prob_se, s.n_risk, s.n_events, strict=True
    )
    for t, p, se, risk, died in lines:
        if died:
            out["statsmodels"] |= {
                f"{name}: survival at {t:g}": float(p),
                f"{name}: left at {t:g}": float(risk - died),
            }
            if p > 0:
                out["statsmodels"][f"{name}: se at {t:g}"] = float(se)
    return out


def quarters(time: Any, event: Any, name: str) -> dict[str, float]:
    s = SurvfuncRight(np.asarray(time, float), np.asarray(event, int))
    out = {}
    for word, q in (("q25", 0.25), ("median", 0.5), ("q75", 0.75)):
        out[f"{name}{word}"] = float(s.quantile(q))
        out |= limits(s.quantile_ci(q, method="cloglog"), f"{name}{word}")
    return {k: float(v) for k, v in out.items() if np.isfinite(v)}


def add(*parts: Found) -> Found:
    out: Found = {}
    for part in parts:
        for package, values in part.items():
            out.setdefault(package, {}).update(values)
    return out


def log_rank(time: Any, event: Any, group: Any, method: str = "log-rank") -> Found:
    """The same test in both packages, where both have it."""
    name = {
        "log-rank": (None, None),
        "wilcoxon": ("wilcoxon", "gb"),
        "tarone": ("tarone-ware", "tw"),
    }[method]
    a = multivariate_logrank_test(time, group, event, weightings=name[0])
    time, event = np.asarray(time, float), np.asarray(event, int)
    b = survdiff(time, event, np.asarray(group), weight_type=name[1])
    return {
        "lifelines": {method: float(a.test_statistic), f"{method} p": float(a.p_value)},
        "statsmodels": {method: float(b[0]), f"{method} p": float(b[1])},
    }


def lifetest_rats(d: Any) -> Found:
    parts = []
    for g, name in ((0, "placebo"), (1, "drug")):
        x = d[d.treatment == g]
        parts.append(steps(x.days, x.died, name))
        parts.append({"statsmodels": quarters(x.days, x.died, f"{name}: ")})
    strata: dict[str, float] = {}
    for method, short in (("log-rank", None), ("wilcoxon", "gb")):
        parts.append(log_rank(d.days, d.died, d.treatment, method))
        value, p = survdiff(
            d.days.to_numpy(float), d.died.to_numpy(), d.treatment.to_numpy(),
            weight_type=short, strata=d.sex.to_numpy(),
        )  # fmt: skip
        strata[f"{method}, strata sex"] = float(value)
        strata[f"{method}, strata sex p"] = float(p)
    return add(*parts, {"statsmodels": strata})


def lifetest_lung(d: Any) -> Found:
    each = [steps(d.days[d.cell == g], d.died[d.cell == g], g) for g in CELLS]
    tests = [log_rank(d.days, d.died, d.cell, m) for m in ("log-rank", "wilcoxon")]
    return add(*each, *tests)


def lifetest_rmst(d: Any) -> Found:
    out, means = {}, {}
    for g in CELLS:
        x = d[d.cell == g]
        k = KaplanMeierFitter().fit(x.days, x.died)
        means[g] = float(restricted_mean_survival_time(k, 186))
        out[f"{g} rmst"] = means[g]
        out[f"{g} lost to 90"] = 90 - float(restricted_mean_survival_time(k, 90))
    for a, b in combinations(CELLS, 2):
        out[f"{a}-{b} difference"] = means[a] - means[b]
    return {"lifelines": out}


def lifetest_competing(d: Any) -> Found:
    out: dict[str, float] = {}
    names = {1: "ALL", 2: "low risk", 3: "high risk"}
    for g, name in names.items():
        x = d[d.disease == g]
        c = CumIncidenceRight(x.days.to_numpy(float) / 365.25, x.status.to_numpy(int))
        for year in (0.5, 1, 1.5, 2, 4, 6):
            if name == "ALL" and year == 6:
                continue
            k = int((c.times <= year).sum()) - 1
            out[f"{name} at {year:g} years"] = float(c.cinc[0][k])
            out[f"{name} se at {year:g} years"] = float(c.cinc_se[0][k])
    return {"statsmodels": out}


def lifetest_transplant(d: Any) -> Found:
    return log_rank(d.days, (d.status > 0).astype(int), d.disease)


def cox(time: Any, event: Any, x: pd.DataFrame, **more: Any) -> Any:
    model = PHReg(
        np.asarray(time, float), x.to_numpy(float), np.asarray(event, int),
        ties="breslow", **more,
    )  # fmt: skip
    return model


def whole(r: Any, k: int, name: str, ratio: bool = True) -> dict[str, float]:
    estimate, se = float(r.params[k]), float(r.bse[k])
    out = {
        f"{name} estimate": estimate,
        f"{name} se": se,
        f"{name} wald": (estimate / se) ** 2,
        f"{name} p": float(r.pvalues[k]),
    }
    return out | ({f"{name} hazard ratio": float(np.exp(estimate))} if ratio else {})


def whas500_survival(d: Any) -> Found:
    years, no = (d.lenfol / 365.25).round(2), d.afb == 0
    s = SurvfuncRight(years[no].to_numpy(), d.fstat[no].to_numpy(int))
    out = quarters(years[no], d.fstat[no], "no ")
    for unseen in ("no median high", "no q75 high"):
        out.pop(unseen, None)  # SAS prints a point: the curve does not go so far.
    k = KaplanMeierFitter().fit(years[no], d.fstat[no])
    lines = {}
    for name, t in (("1 year", 1), ("3 years", 3), ("5 years", 5)):
        at = int((s.surv_times <= t).sum()) - 1
        out |= {
            f"no at {name}": float(s.surv_prob[at]),
            f"no at {name} se": float(s.surv_prob_se[at]),
        }
        lines[f"no at {name}"] = float(k.predict(t))
    weighted = {
        f"fleming {p:g} {q:g}": {"weightings": "fleming-harrington", "p": p, "q": q}
        for p, q in ((0, 1), (1, 0), (1, 1), (0.5, 0.5), (0.5, 2))
    }
    for name, weight in {"peto": {"weightings": "peto"}, **weighted}.items():
        r = multivariate_logrank_test(d.lenfol, d.afb, d.fstat, **weight)
        lines |= {name: float(r.test_statistic), f"{name} p": float(r.p_value)}
    r = cox(d.lenfol, d.fstat, pd.DataFrame({"no": 1 - d.afb})).fit()
    row = whole(r, 0, "x")
    out |= {
        "log hazard ratio": row["x estimate"],
        "log hazard ratio se": row["x se"],
        "hazard ratio": row["x hazard ratio"],
        **limits(tuple(float(v) for v in np.exp(r.conf_int()[0])), "hazard ratio"),
        "hazard ratio chi-square": row["x wald"],
        "hazard ratio p": row["x p"],
    }
    in_days = [
        {
            p: {f"{k.replace(m, m + ' in days')}": x for k, x in v.items()}
            for p, v in log_rank(d.lenfol, d.fstat, d.afb, m).items()
        }
        for m in ("log-rank", "wilcoxon")
    ]
    return add(
        {"lifelines": lines, "statsmodels": out},
        log_rank(years, d.fstat, d.afb),
        log_rank(years, d.fstat, d.afb, "wilcoxon"),
        log_rank(d.lenfol, d.fstat, d.afb, "tarone"),
        *in_days,
    )


def phreg_rats(d: Any) -> Found:
    model = cox(d.days, d.died, d[["group"]])
    r = model.fit()
    row, without = whole(r, 0, "x"), -2 * float(model.loglike(np.zeros(1)))
    ratio = without + 2 * float(r.llf)
    zero = np.zeros(1)
    score = model.score(zero)[0] ** 2 / -model.hessian(zero)[0, 0]
    return {
        "statsmodels": {
            "-2 log likelihood without": without,
            "-2 log likelihood with": -2 * float(r.llf),
            "likelihood ratio": ratio,
            "likelihood ratio p": float(stats.chi2.sf(ratio, 1)),
            "score": float(score),
            "score p": float(stats.chi2.sf(score, 1)),
            "wald": row["x wald"],
            "wald p": row["x p"],
            "estimate": row["x estimate"],
            "se": row["x se"],
            "hazard ratio": row["x hazard ratio"],
        }
    }


def phreg_lung(d: Any) -> Found:
    cells = {g: (d.cell == g).astype(int) for g in ("adeno", "small", "squamous")}
    test, prior = (d.therapy == "test").astype(int), (d.prior > 0).astype(int)
    more = {"prior": prior, "test": test, "prior*test": prior * test}
    x = pd.DataFrame(
        {"karnofsky": d.karnofsky, "months": d.months, "age": d.age, **cells, **more}
    )
    r = cox(d.days, d.died, x).fit()
    out: dict[str, float] = {}
    for k, name in enumerate(x):
        out |= whole(r, k, name, ratio=False)
    three = np.eye(len(x.columns))[3:6]
    b, v = three @ r.params, three @ r.cov_params() @ three.T
    chi = float(b @ np.linalg.solve(v, b))
    out |= {"cell, 3 df": chi, "cell, 3 df p": float(stats.chi2.sf(chi, 3))}
    y = x.drop(columns=["months", "age"])
    small = cox(d.days, d.died, y).fit()
    for column, by, name in (
        ("karnofsky", 10, "karnofsky 10 hazard ratio"),
        ("adeno", 1, "adeno against large"),
        ("test", 1, "test without prior"),
    ):
        k = list(y).index(column)
        out[f"smaller model: {name}"] = float(np.exp(by * small.params[k]))
        ends = tuple(float(v) for v in np.exp(by * small.conf_int()[k]))
        out |= limits(ends, f"smaller model: {name.removesuffix(' hazard ratio')}")
    return {"statsmodels": out}


def phreg_fine_gray(d: Any) -> Found:
    x = pd.DataFrame({"low risk": d.disease == 2, "high risk": d.disease == 3})
    out = {}
    for kind, name in ((1, "relapse alone"), (2, "death alone")):
        r = cox(d.days, d.status == kind, x).fit()
        for k, group in enumerate(x):
            row = whole(r, k, group)
            for part in ("estimate", "se", "p"):
                out[f"{name}: {group} {part}"] = row[f"{group} {part}"]
    return {"statsmodels": out}


def phreg_recurrent(d: Any) -> Found:
    x, names = d[d.stop > d.start], ["treatment", "number", "size"]
    # PHReg counts somebody at risk at the start itself, SAS and R only after it.
    # The months are whole numbers, so half a month later says what SAS and R do.
    model = cox(x.stop, x.event, x[names], entry=x.start.to_numpy(float) + 0.5)
    r, robust = model.fit(), model.fit(groups=x.patient.to_numpy())
    out: dict[str, float] = {}
    for k, name in enumerate(names):
        out |= whole(r, k, name)
        row = whole(robust, k, f"{name} robust")
        out |= {n: v for n, v in row.items() if n.split()[-1] in ("se", "wald", "p")}
    for visit in range(1, 5):
        g = x[x.visit == visit]
        row = whole(cox(g.stop - g.start, g.event, g[names]).fit(), 0, "x")
        for part in ("estimate", "se", "p"):
            out[f"treatment{visit} by visit, gap time {part}"] = row[f"x {part}"]
    return {"statsmodels": out}
