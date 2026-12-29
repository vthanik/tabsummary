"""Models and adjusted means, taken from the tables that a user makes.

One data set, the public CDISC pilot study with three groups, goes through
``.compare(adjust=...)`` and every kind of ``ts.model``. SAS and R calculate the same.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pandas as pd
from helpers import limits

import tabular_summary as ts

ARMS = {"Placebo": 1, "Low": 2, "High": 3}


def rows(table: pd.DataFrame, start: str, name: Any, *, p: bool = True) -> dict:
    """Estimate, interval and p-value of each row, by the name that a row gets."""
    out = {}
    for r in table.to_dict("records"):
        word = f"{start}: {name(r)}"
        out |= {word: r["estimate"], f"{word} low": r["conf_low"]}
        out |= {f"{word} high": r["conf_high"]}
        if p:
            out |= {f"{word} p": r["p_value"]}
        if r.get("std_error") is not None and not pd.isna(r.get("std_error")):
            out |= {f"{word} se": r["std_error"]}
    return out


def pair(r: dict) -> str:
    return f"{r['level']} - {r['reference']}"


def term(r: dict) -> str:
    return pair(r) if r["reference"] else r["column"]


def test_rows(table: pd.DataFrame, start: str) -> dict:
    out = {}
    for r in table.to_dict("records"):
        out |= {f"{start}: test {r['column']}": r["statistic"]}
        out |= {f"{start}: test {r['column']} p": r["p_value"]}
    return out


def people(d: pd.DataFrame) -> pd.DataFrame:
    d = d.assign(site=d.site.map(lambda x: None if pd.isna(x) else f"{x:.0f}"))
    d["arm"] = d.trt.map({v: k for k, v in ARMS.items()})
    d["years"] = d.days / 365.25
    return d


def visits(d: pd.DataFrame) -> pd.DataFrame:
    same = ["id", "arm", "sex", "age", "site", "base", "days"]
    out = d.melt(same, ["chg8", "chg16", "chg24"], "visit", "change")
    return out.assign(visit=out.visit.str[3:].astype(int)).dropna(subset=["change"])


def covariance(d: pd.DataFrame) -> dict[str, float]:
    """Analysis of covariance: adjusted means, differences, Dunnett and Tukey."""
    out: dict[str, float] = {}
    subjects = ts.subject_data(d, id="id", by="arm", levels={"arm": list(ARMS)})
    table = subjects.over_time(visits(d), "change", time="visit")
    both = ["adjusted mean (ci)", "difference (ci)"]
    how: dict[str, Any] = {"adjust": ["base", "site"]}

    def of(r: dict) -> str:
        return f"{r['within'].split()[-1]} {r['group']} - {r['reference']}"

    one = table.compare("Placebo", both, **how)
    at = [8, 16, 24]
    means = one.tables["adjusted means"]
    for k, r in enumerate(means.to_dict("records")):
        word = f"ancova: {at[k // 3]} {r['level']}"
        out |= {word: r["estimate"], f"{word} se": r["std_error"]}
        out |= {f"{word} low": r["conf_low"], f"{word} high": r["conf_high"]}
    out |= rows(one.tables["comparisons"], "ancova", of)
    tests = one.tables["model tests"]
    last = tests.iloc[6:].assign(column=tests["term_column"])
    out |= test_rows(last, "ancova 24")
    seen = table.compare("Placebo", both, **how, weights="observed")
    for k, r in enumerate(seen.tables["adjusted means"].to_dict("records")):
        out[f"ancova observed: {at[k // 3]} {r['level']}"] = r["estimate"]
    for name, versus in (("dunnett", "Placebo"), ("tukey", "all pairs")):
        some = table.compare(versus, both, **how).p_values(correct_for=name)
        for r in some.tables["tests"].to_dict("records"):
            out[f"ancova {name}: {of(r)} p"] = r["p_corrected"]
    two = table.compare("Placebo", both, **how, use="compared groups")
    found = two.tables["comparisons"]
    found = found[(found["within"] == "visit = 24") & (found["group"] == "Low")]
    return out | rows(found.assign(level=found["group"]), "ancova pairs", pair)


FACTORS: dict[str, Any] = {
    "predictors": ["arm", "age", "sex"],
    "reference": {"arm": "Placebo", "sex": "F"},
}


def terms(m: Any, start: str, *, scale: str | None = None) -> dict[str, float]:
    """The coefficients of a model, and its ratios if ``scale`` names them."""

    found = m.tables["estimates"]
    out = rows(found[found["reference"].notna() | (found["column"] == "age")],
               start, term)  # fmt: skip
    if scale:
        out |= rows(m.tables[scale], f"{start} ratio", term, p=False)
    return out


def means(m: Any, start: str) -> dict[str, float]:
    found = m.tables["adjusted means"]
    return rows(found, f"{start} mean", lambda r: r["level"], p=False)


def differences(m: Any, start: str) -> dict[str, float]:
    return rows(m.tables["differences"], f"{start} difference", pair)


def linear(d: pd.DataFrame) -> dict[str, float]:
    outcome: dict[str, Any] = {"kind": "linear", "value": "chg24"}
    m = ts.model(
        d, **outcome, predictors=["arm", "base", "site"],
        reference={"arm": "Placebo"}, means="arm",
    )  # fmt: skip
    fit, tests = m.tables["fit"].iloc[0], m.tables["overall test"]
    out = {"linear: R-square": fit["r_squared"], "linear: root MSE": fit["residual_sd"]}
    out |= {"linear: F": tests["statistic"][0], "linear: F p": tests["p_value"][0]}
    for r in m.tables["tests"].to_dict("records"):
        out[f"linear: sum of squares {r['column']}"] = r["sum_of_squares"]
    m = ts.model(
        d, **outcome, predictors=["arm*sex", "base", "age"],
        reference={"arm": "Placebo", "sex": "F"}, means="arm",
    )  # fmt: skip
    out |= test_rows(m.tables["tests"], "interaction") | means(m, "interaction")
    out |= differences(m, "interaction")
    m = ts.model(d, **outcome, predictors=["base", "age"])
    found = m.tables["estimates"].iloc[1:]
    out |= {f"linear: vif {r['column']}": r["vif"] for r in found.to_dict("records")}
    return out | {"linear: adjusted R-square": m.tables["fit"]["adjusted_r_squared"][0]}


def groups(d: pd.DataFrame) -> dict[str, float]:
    """Plain groups: analysis of variance, Tukey, Dunnett and a rank test."""
    out: dict[str, float] = {}
    table = ts.summary(d, "chg24", by="arm", levels={"arm": list(ARMS)})
    for name, versus in (("dunnett", "Placebo"), ("tukey", "all pairs")):
        one = table.compare(versus, "difference (ci)", equal_variances=True)
        for r in one.p_values(correct_for=name).tables["tests"].to_dict("records"):
            word = f"groups {name}: {r['group']} - {r['reference']} p"
            out[word] = r["p_corrected"]
    r = table.p_values("anova").tables["tests"].iloc[0]
    out |= {"groups: F": r["statistic"], "groups: F p": r["p_value"]}
    for arm in ("Low", "High"):
        some = d[d["arm"].isin(["Placebo", arm])].assign(severity=d["severity"] + 0.0)
        x, y = (some[some["arm"] == a]["severity"] for a in (arm, "Placebo"))
        r = ts.stat.wilcoxon(x, y, correction=False)
        out[f"severity: {arm} - Placebo wilcoxon p"] = r.p_value
    return out


def logistic(d: pd.DataFrame) -> dict[str, float]:
    yes: dict[str, Any] = {"event": {"stopped": 1}, "means": "arm"}
    m = ts.model(d, kind="logistic", **yes, **FACTORS, alone=True)
    out = terms(m, "logistic", scale="odds ratios") | means(m, "logistic")
    out |= differences(m, "logistic") | test_rows(m.tables["tests"], "logistic")
    fit, fits = m.tables["fit"].iloc[0], m.tables["goodness of fit"].iloc[0]
    out |= {"logistic: AIC": fit["aic"], "logistic: SC": fit["bic"]}
    out |= {"logistic: c": fit["roc_area"], "logistic: R-square": fit["r_squared"]}
    out |= {"logistic: hosmer-lemeshow": fits["statistic"]}
    out |= {"logistic: hosmer-lemeshow p": fits["p_value"]}
    whole = m.tables["overall test"].iloc[0]
    out |= {"logistic: likelihood ratio": whole["statistic"]}

    out |= rows(m.tables["alone"], "logistic alone", term)
    m = ts.model(d, kind=ts.logistic(ci="profile"), **yes, **FACTORS)
    out |= rows(m.tables["odds ratios"], "logistic profile", term, p=False)
    m = ts.model(d, kind=ts.logistic(weights="observed"), **yes, **FACTORS)
    out |= means(m, "logistic observed")
    crossed = FACTORS | {"predictors": ["arm*sex", "age"]}
    m = ts.model(d, kind="logistic", event={"stopped": 1}, **crossed)
    return out | test_rows(m.tables["tests"], "logistic interaction")


def ordinal(d: pd.DataFrame) -> dict[str, float]:
    m = ts.model(d, kind="ordinal", value="severity", **FACTORS, means="arm")
    out = terms(m, "ordinal", scale="odds ratios") | differences(m, "ordinal")
    return out | test_rows(m.tables["tests"], "ordinal")


def cox(d: pd.DataFrame) -> dict[str, float]:
    time: dict[str, Any] = {"time": "days", "event": {"stopped": 1}, "means": "arm"}
    out: dict[str, float] = {}
    d = d.assign(months=np.ceil(d["days"] / 30.4375))
    for ties in ("efron", "breslow", "exact", "discrete", "months exact",
                 "months discrete"):  # fmt: skip
        when = {"time": "months"} if "months" in ties else {}
        m = ts.model(d, kind=ts.cox(ties=ties.split()[-1]), **time | when, **FACTORS)
        out |= terms(m, f"cox {ties}", scale="hazard ratios")
        out |= differences(m, f"cox {ties}")
        out |= test_rows(m.tables["tests"], f"cox {ties}")
    m = ts.model(d, kind=ts.cox(ci="profile"), **time, **FACTORS)
    out |= rows(m.tables["hazard ratios"], "cox profile", term, p=False)
    m = ts.model(
        d, kind="cox", **time, predictors=["arm", "age"], strata="sex",
        reference={"arm": "Placebo"},
    )  # fmt: skip
    return out | terms(m, "cox strata", scale="hazard ratios")


def counts(d: pd.DataFrame) -> dict[str, float]:
    known = d.dropna(subset=["years"])
    asked: dict[str, Any] = {"value": "events", "exposure": "years", "means": "arm"}
    out: dict[str, float] = {}
    for name, kind in (
        ("poisson", "poisson"),
        ("poisson pearson", ts.poisson(scale="pearson")),
        ("poisson deviance", ts.poisson(scale="deviance")),
        ("negative binomial", "negative binomial"),
    ):
        m = ts.model(known, kind=kind, **asked, **FACTORS)
        out |= terms(m, name) | means(m, name) | differences(m, name)
        out |= test_rows(m.tables["tests"], name)
    for name, kind in (("poisson", ts.poisson),
                       ("negative binomial", ts.negative_binomial)):  # fmt: skip
        m = ts.model(known, kind=kind(weights="observed"), **asked, **FACTORS)
        out |= means(m, f"{name} observed")
    return out


def repeated(d: pd.DataFrame) -> dict[str, float]:
    long = visits(d)
    long = long[long["visit"] * 7 <= long["days"] + 28]
    out: dict[str, float] = {}
    for name, df in (("kenward-roger", "kenward-roger"),
                     ("satterthwaite", "satterthwaite"),
                     ("between-within", "between-within")):  # fmt: skip
        m = ts.model(
            long, kind=ts.mmrm(df=df), value="change", time="visit", id="id",
            predictors=["arm*visit", "base*visit", "site"], means="arm",
            reference={"arm": "Placebo"},
        )  # fmt: skip

        def at(r: dict) -> str:
            return str(r["at"]).split()[-1]

        named = [m.tables[k] for k in ("adjusted means", "differences")]
        each, gaps = (t[t["at"].notna()] for t in named)

        out |= rows(each, f"mmrm {name} mean",
                    lambda r: f"{at(r)} {r['level']}", p=False)  # fmt: skip
        out |= rows(gaps, f"mmrm {name} difference",
                    lambda r: f"{at(r)} {pair(r)}")  # fmt: skip
        out |= test_rows(m.tables["tests"], f"mmrm {name}")
    return out


def small(d: pd.DataFrame) -> dict[str, float]:
    """Exact limits of a rate, and the posterior of a proportion."""
    out: dict[str, float] = {}
    for arm, one in d.groupby("arm"):
        x, n = int(one["stopped"].sum()), len(one)
        rate = ts.stat.rate(x, one["years"].sum(), per=1)
        out |= {f"rate {arm}": rate.estimate, **limits(rate, f"rate {arm}")}
        a = ts.stat.beta_posterior(x, n, above=0.5)
        out |= {f"posterior {arm}": a.estimate, **limits(a, f"posterior {arm}")}
        out |= {f"posterior {arm} above": a.more["above"][0.5]}
    for method in ("pearson", "spearman"):
        table = ts.correlations(d, ["base", "age", "chg24"], method=method)
        for r in table.tables["correlations"].to_dict("records"):
            word = f"{method}: {r['versus']} and {r['column']}"
            out |= {word: r["r"], f"{word} p": r["p_value"]}
            out |= {f"{word} low": r["conf_low"], f"{word} high": r["conf_high"]}
    return out


def run_models(d: pd.DataFrame) -> dict[str, float]:
    d = people(d)
    out: dict[str, float] = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for part in (covariance, linear, groups, logistic, ordinal, cox, counts,
                     repeated, small):  # fmt: skip
            out |= part(d)
    return {k: v for k, v in out.items() if v is not None and not pd.isna(v)}


def run_crossover(d: pd.DataFrame) -> dict[str, float]:
    out: dict[str, float] = {}
    for value in ("AUC", "CMAX"):
        m = ts.model(
            d, kind=ts.linear(log=True), value=value, means="TREATMENT",
            predictors=["SUBJECT", "PERIOD", "TREATMENT"], confidence=0.90,
            reference={"TREATMENT": "Reference"},
        )  # fmt: skip
        out |= means(m, value) | differences(m, value)
    return out
