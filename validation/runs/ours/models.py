"""Models and adjusted means: the calls that a user writes.

One data set, the public CDISC pilot study with three groups, goes through
``.add_comparison(covariates=...)`` and every kind of model in ``ts.stat``. SAS and R
calculate the same.
"""

from __future__ import annotations

import math
import warnings
from collections.abc import Callable, Iterable
from typing import Any

import numpy as np
import pandas as pd
from helpers import limits

import tabsummary as ts

ARMS = {"Placebo": 1, "Low": 2, "High": 3}
NOT_COMPARED = {
    "run_models": {
        "ancova tukey: *": "This package has Tukey for plain groups, not for adjusted "
        "means",
    },
}


def rows(found: Iterable[Any], start: str, name: Callable[[Any], str] | None = None,
         *, p: bool = True) -> dict:  # fmt: skip
    """Estimate, interval and p-value of each row, by the name that a row gets."""
    out = {}
    for r in found:
        word = f"{start}: {(name or term)(r)}"
        out |= {word: r.estimate, **limits(r, word)}
        if p:
            out |= {f"{word} p": r.p_value}
        if r.std_error is not None:
            out |= {f"{word} se": r.std_error}
    return out


def term(r: Any) -> str:
    return f"{r.level} - {r.reference}" if r.reference else str(r.column)


def test_rows(fit: Any, start: str) -> dict:
    out = {}
    for r in fit.tests:
        out |= {f"{start}: test {r.column}": r.statistic}
        out |= {f"{start}: test {r.column} p": r.p_value}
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


WORDS = {"mean": "", "difference": "", "se": " se", "p": " p"}
WORDS |= {"mean ci low": " low", "mean ci high": " high"}
WORDS |= {"difference ci low": " low", "difference ci high": " high"}
"""The name of a statistic in ``.numbers``, and the end of our name for it."""


def covariance(d: pd.DataFrame) -> dict[str, float]:
    """Analysis of covariance: adjusted means, differences and Dunnett."""
    out: dict[str, float] = {}
    long = visits(d)
    levels = {"arm": list(ARMS), "site": sorted(d.site.dropna().unique())}
    subjects = ts.subject_data(d, id="id", by="arm", levels=levels)
    table = subjects.table(long, row_groups="visit").add_summary("change")
    how: dict[str, Any] = {"reference": "Placebo", "covariates": ["base", "site"]}
    plain = table.add_comparison(
        "adjusted mean (ci)", "adjusted mean (se)", "difference (ci)",
        "difference (se)", "p-value", **how,
    )  # fmt: skip
    dunnett = table.add_comparison(
        "adjusted mean (se)", "difference (ci)", "p-value", **how, p_adjust="dunnett"
    )
    for start, found in (("ancova", plain.numbers), ("dunnett", dunnett.numbers)):
        for r in found[found["kind"] != "summary"].itertuples():
            word = f"{r.within.split()[-1]} {r.group}"
            word += f" - {r.versus}" if r.versus else ""
            if start == "ancova":
                out[f"ancova: {word}{WORDS[r.statistic]}"] = r.value
            elif r.kind == "p-value":
                out[f"ancova dunnett: {word} p"] = r.value

    def fit(rows: pd.DataFrame, **more: Any) -> Any:
        """One visit, without the table."""
        return ts.stat.linear(
            rows["change"], rows, ["arm", "base", "site"], means="arm",
            reference={"arm": "Placebo"}, **more,
        )  # fmt: skip

    for visit, one in long.groupby("visit"):
        for r in fit(one, weights="observed").means:
            out[f"ancova observed: {visit} {r.level}"] = r.estimate
    last = long[long["visit"] == 24]
    two = last[last["arm"] != "High"]
    out |= test_rows(fit(last), "ancova 24")
    return out | rows(fit(two).differences, "ancova pairs")


FACTORS: dict[str, Any] = {
    "predictors": ["arm", "age", "sex"],
    "reference": {"arm": "Placebo", "sex": "F"},
}


def terms(fit: Any, start: str, *, ratios: bool = False) -> dict[str, float]:
    """The coefficients of a model, and its ratios if you ask for them."""
    own = [r for r in fit.estimates if r.reference or r.column == "age"]
    out = rows(own, start)
    return out | (rows(fit.ratios, f"{start} ratio", p=False) if ratios else {})


def means(fit: Any, start: str) -> dict[str, float]:
    return rows(fit.means, f"{start} mean", lambda r: r.level, p=False)


def differences(fit: Any, start: str) -> dict[str, float]:
    return rows(fit.differences, f"{start} difference")


def linear(d: pd.DataFrame) -> dict[str, float]:
    def fit(predictors: list[str], **more: Any) -> Any:
        return ts.stat.linear(d["chg24"], d, predictors, **more)

    m = fit(["arm", "base", "site"], reference={"arm": "Placebo"})
    out = {"linear: R-square": m.more["r_squared"]}
    out |= {"linear: root MSE": m.more["residual_sd"]}
    out |= {"linear: F": m.overall_test.statistic}
    out |= {"linear: F p": m.overall_test.p_value}
    for name, squares in m.more["sums_of_squares"].items():
        out[f"linear: sum of squares {name}"] = squares
    first = {"arm": "Placebo", "sex": "F"}
    m = fit(["arm*sex", "base", "age"], reference=first, means="arm")
    out |= test_rows(m, "interaction") | means(m, "interaction")
    out |= differences(m, "interaction")
    m = fit(["base", "age"])
    for name, factor in m.more["variance_inflation"].items():
        out[f"linear: vif {name}"] = factor
    return out | {"linear: adjusted R-square": m.more["adjusted_r_squared"]}


def groups(d: pd.DataFrame) -> dict[str, float]:
    """Plain groups: analysis of variance, Tukey, Dunnett and a rank test."""
    out: dict[str, float] = {}
    s = ts.stat
    change = {arm: d[d["arm"] == arm]["chg24"].dropna() for arm in reversed(ARMS)}
    found = {"dunnett": s.dunnett(change, "Placebo"), "tukey": s.tukey(change)}
    for name, pairs in found.items():
        for a in pairs:
            pair = f"{a.more['group']} - {a.more['reference']}"
            out[f"groups {name}: {pair} p"] = a.p_value
    f = s.anova(change)
    out |= {"groups: F": f.statistic, "groups: F p": f.p_value}
    for arm in ("Low", "High"):
        x, y = (d[d["arm"] == a]["severity"] for a in (arm, "Placebo"))
        r = s.wilcoxon(x, y, correction=False)
        out[f"severity: {arm} - Placebo wilcoxon p"] = r.p_value
    return out


def logistic(d: pd.DataFrame) -> dict[str, float]:
    def fit(**more: Any) -> Any:
        return ts.stat.logistic(d["stopped"] == 1, d, **FACTORS | more)

    m = fit(means="arm")
    out = terms(m, "logistic", ratios=True) | means(m, "logistic")
    out |= differences(m, "logistic") | test_rows(m, "logistic")
    out |= {"logistic: AIC": m.fit.aic, "logistic: SC": m.fit.bic}
    out |= {"logistic: c": m.more["roc_area"]}
    out |= {"logistic: R-square": m.more["r_squared"]}
    lack = m.more["hosmer_lemeshow"]
    out |= {"logistic: hosmer-lemeshow": lack.statistic}
    out |= {"logistic: hosmer-lemeshow p": lack.p_value}
    out |= {"logistic: likelihood ratio": m.overall_test.statistic}
    for name in FACTORS["predictors"]:
        home = {k: v for k, v in FACTORS["reference"].items() if k == name}
        alone = fit(predictors=[name], reference=home)
        out |= rows(alone.ratios, "logistic alone")
    out |= rows(fit(ci="profile").ratios, "logistic profile", p=False)
    out |= means(fit(weights="observed", means="arm"), "logistic observed")
    crossed = fit(predictors=["arm*sex", "age"])
    return out | test_rows(crossed, "logistic interaction")


def ordinal(d: pd.DataFrame) -> dict[str, float]:
    m = ts.stat.ordinal(d["severity"], d, **FACTORS, means="arm")
    out = terms(m, "ordinal", ratios=True) | differences(m, "ordinal")
    return out | test_rows(m, "ordinal")


def cox(d: pd.DataFrame) -> dict[str, float]:
    def fit(time: pd.Series = d["days"], **more: Any) -> Any:
        return ts.stat.cox(time, d["stopped"] == 1, d, **FACTORS | more)

    out: dict[str, float] = {}
    months = np.ceil(d["days"] / 30.4375)
    for ties in ("efron", "breslow", "exact", "discrete", "months exact",
                 "months discrete"):  # fmt: skip
        time = months if "months" in ties else d["days"]
        m = fit(time, ties=ties.split()[-1], means="arm")
        out |= terms(m, f"cox {ties}", ratios=True)
        out |= differences(m, f"cox {ties}") | test_rows(m, f"cox {ties}")
    out |= rows(fit(ci="profile").ratios, "cox profile", p=False)
    home = {"arm": "Placebo"}
    m = fit(predictors=["arm", "age"], strata=d["sex"], reference=home)
    return out | terms(m, "cox strata", ratios=True)


def counts(d: pd.DataFrame) -> dict[str, float]:
    known = d.dropna(subset=["years"])
    out: dict[str, float] = {}

    def fit(model: Any, **more: Any) -> Any:
        return model(
            known["events"], known, **FACTORS, exposure=known["years"], means="arm",
            **more,
        )  # fmt: skip

    s = ts.stat
    for name, model, how in (
        ("poisson", s.poisson, {}),
        ("poisson pearson", s.poisson, {"scale": "pearson"}),
        ("poisson deviance", s.poisson, {"scale": "deviance"}),
        ("negative binomial", s.negative_binomial, {}),
    ):
        m = fit(model, **how)
        out |= terms(m, name) | means(m, name) | differences(m, name)
        out |= test_rows(m, name)
        if not how:
            seen = fit(model, weights="observed")
            out |= means(seen, f"{name} observed")
    return out


def repeated(d: pd.DataFrame) -> dict[str, float]:
    long = visits(d)
    long = long[long["visit"] * 7 <= long["days"] + 28]
    out: dict[str, float] = {}

    def at(r: Any) -> str:
        return str(r.at[0][1])

    for df in ("kenward-roger", "satterthwaite", "between-within"):
        m = ts.stat.mmrm(
            long["change"], long, ["arm*visit", "base*visit", "site"], id="id",
            time="visit", df=df, means="arm", reference={"arm": "Placebo"},
        )  # fmt: skip
        each, gaps = ([r for r in some if r.at] for some in (m.means, m.differences))
        out |= rows(each, f"mmrm {df} mean", lambda r: f"{at(r)} {r.level}", p=False)
        out |= rows(gaps, f"mmrm {df} difference", lambda r: f"{at(r)} {term(r)}")
        out |= test_rows(m, f"mmrm {df}")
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
    names = ["base", "age", "chg24"]
    ends = {"r": "", "r ci low": " low", "r ci high": " high", "p": " p"}
    for method in ("pearson", "spearman"):
        table = ts.correlations(d, names, stats=["r (ci)", "p-value"], method=method)
        for r in table.numbers.query("column != versus").itertuples():
            out[f"{method}: {r.versus} and {r.column}{ends[r.statistic]}"] = r.value
    return out


def run_models(d: pd.DataFrame) -> dict[str, float]:
    d = people(d)
    out: dict[str, float] = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for part in (covariance, linear, groups, logistic, ordinal, cox, counts,
                     repeated, small):  # fmt: skip
            out |= part(d)
    return {k: v for k, v in out.items() if v is not None and not math.isnan(v)}


def run_crossover(d: pd.DataFrame) -> dict[str, float]:
    out: dict[str, float] = {}
    for value in ("AUC", "CMAX"):
        m = ts.stat.linear(
            d[value], d, ["SUBJECT", "PERIOD", "TREATMENT"], means="TREATMENT",
            reference={"TREATMENT": "Reference"}, log=True, confidence=0.90,
        )  # fmt: skip
        out |= means(m, value) | differences(m, value)
    return out
