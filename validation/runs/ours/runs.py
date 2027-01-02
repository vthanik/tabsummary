"""Methods for which no manual prints an example: what our package gives.

SAS 9.4 ran on the same data. Its numbers stand in ``sas_run.csv``, its programs in
``validation/sas/programs``.
"""

from __future__ import annotations

import math
from typing import Any

from helpers import crossed, limits, one_by_one, p

import tabsummary as ts

NOT_COMPARED = {
    "run_heart_cholesterol": {
        "*orrected SS": "This package does not print the sum of squares",
    },
    "run_shares": {
        "* likelihood ratio *": "This package does not offer this interval",
        "* wald modified *": "This package does not offer this interval",
        "risk ratio exact *": "This package does not offer this interval",
    },
    "run_strata": {
        "newcombe, minimum risk weights *": "This package does not offer this interval",
    },
    "run_rate_strata": {
        "difference*": "This package has no common difference of rates over strata",
    },
    "run_curves": {
        "arcsine*": "This package does not offer this interval",
        "logit*": "This package does not offer this interval",
    },
    "run_survey": {
        "geometric mean*": "This package does not offer it for a survey",
        "likelihood ratio *": "This package does not offer this test for a survey",
        "wald *": "This package does not offer this test for a survey",
    },
}


def run_shares(d: Any) -> dict[str, float]:
    s, t = ts.stat, crossed(d, "arm", "event", "count", (1, 2), (1, 0))
    x, n = t[:, 0], t.sum(1)
    out = {}
    for name in ("wald", "wald corrected", "agresti-caffo", "hauck-anderson",
                 "miettinen-nurminen", "newcombe corrected", "exact"):  # fmt: skip
        out |= limits(s.risk_difference(x, n, name), f"difference {name}")
    out |= {"difference": s.risk_difference(x, n).estimate}
    out |= {"difference se": s.risk_difference(x, n, "wald").std_error}
    out |= {"risk ratio": s.risk_ratio(x, n).estimate}
    out |= limits(s.risk_ratio(x, n), "risk ratio wald")
    out |= limits(s.risk_ratio(x, n, "miettinen-nurminen"), "risk ratio score")
    out |= {"odds ratio": s.odds_ratio(x, n).estimate}
    for name, other in (("log", "wald"), ("exact", "exact"), ("mid-p", "mid-p"),
                        ("miettinen-nurminen", "score")):  # fmt: skip
        out |= limits(s.odds_ratio(x, n, name), f"odds ratio {other}")
    out |= {"barnard p": s.barnard(x, n).p_value, "fisher p": s.fisher(t).p_value}
    out |= p(s.chi_square(t), "pearson")
    out |= p(s.chi_square(t, method="likelihood ratio"), "likelihood ratio")
    out |= p(s.chi_square(t, method="corrected"), "corrected")
    a = s.risk_difference(x, n, "wald", not_worse_by=0.3, higher_is_better=True)
    out |= {"not worse by 0.3 p": a.p_value}
    a = s.risk_difference(x, n, "wald", equal_within=(-0.3, 0.3))
    return out | limits(a, "equal within 0.3") | {"equal within 0.3 p": a.p_value}


def run_strata(d: Any) -> dict[str, float]:
    s, out = ts.stat, {}
    tables = [
        crossed(g, "arm", "event", "count", (1, 2), (1, 0))
        for _, g in d.groupby("stratum")
    ]
    for name in ("mantel-haenszel", "minimum risk", "newcombe", "summary score"):
        a = s.common_risk_difference(tables, method=name)
        out |= {f"{name} difference": a.estimate, **limits(a, name)}
        if name != "newcombe":
            out |= p(a, f"{name} z")
    out |= p(s.cmh(tables), "cmh")
    a = s.common_odds_ratio(tables)
    out |= {"odds ratio": a.estimate, **limits(a, "odds ratio")}
    a = s.common_odds_ratio(tables, method="exact")
    out |= {"odds ratio exact p": a.p_value, **limits(a, "odds ratio exact")}
    a = s.common_risk_ratio(tables)
    out |= {"risk ratio": a.estimate, **limits(a, "risk ratio")}
    out |= p(s.breslow_day(tables), "tarone")
    out |= {"zelen p": s.zelen(tables).p_value}
    out |= {"mantel-fleiss": s.mantel_fleiss(tables).statistic}
    a = s.gail_simon(tables)
    return out | {"gail-simon": a.statistic, "gail-simon p": a.p_value}


def run_geometric(d: Any) -> dict[str, float]:
    s, out = ts.stat, {}
    r, t = (d[d["product"] == k].sort_values("id").auc for k in "RT")
    for name, x in (("R", r), ("T", t), ("all", d.auc)):
        a = s.geometric_mean_ci(x)
        out |= {f"{name} mean": a.estimate, **limits(a, name)}
        out |= {f"{name} cv": s.geometric_cv(x)}
    for name, how in (
        ("equal", {"equal_variances": True}),
        ("welch", {}),
    ):
        a = s.geometric_mean_ratio(r, t, **how)
        out |= {f"{name} ratio": a.estimate, **limits(a, name)}
        out |= p(a, f"{name} t")
    a = s.geometric_mean_ratio(t, r, paired=True)
    return out | {"paired ratio": a.estimate, **limits(a, "paired"), **p(a, "paired t")}


def run_survey(d: Any) -> dict[str, float]:
    s = ts.stat
    design = s.survey_design(d.weight, strata=d.grade, total=d.total)
    a = s.survey_mean(d.spending, design)
    out = {"mean": a.estimate, "se": a.std_error, **limits(a)}
    a = s.survey_total(d.spending, design)
    out |= {"total": a.estimate, "total se": a.std_error}
    for name, share in (("q1", 0.25), ("median", 0.5), ("q3", 0.75)):
        a = s.survey_quantile(d.spending, design, share)
        out |= {name: a.estimate, f"{name} se": a.std_error, **limits(a, name)}
    for name in ("first order", "second order"):
        out |= p(s.survey_chi_square(d.half, d.high, design, method=name), name)
    return out


def run_emax(d: Any) -> dict[str, float]:
    out = {}
    for name, hill in (("", False), ("hill: ", True)):
        a = ts.stat.emax(d.resp, d.dose, hill=hill)
        for word, x in zip(("e0", "emax", "ed50", "h"), a.estimates, strict=False):
            out |= {f"{name}{word}": x.estimate, f"{name}{word} se": x.std_error}
            out |= limits(x, f"{name}{word}")
    return out


def run_firth(d: Any) -> dict[str, float]:
    names, out = ["a", "b", "c", "x"], {}
    wald = ts.stat.logistic(d.event, d, names, method="firth")
    profile = ts.stat.logistic(d.event, d, names, method="firth", ci="profile")
    for name, a, b in zip(
        ("intercept", *names), wald.estimates, profile.estimates, strict=True
    ):
        out |= {name: a.estimate, f"{name} se": a.std_error, f"{name} p": a.p_value}
        out |= limits(a, f"{name} wald") | limits(b, f"{name} profile")
    return out


def run_rate_strata(d: Any) -> dict[str, float]:
    a, b = (g.sort_values("stratum") for _, g in d.groupby("arm"))
    events = list(zip(a.events, b.events, strict=True))
    years = list(zip(a.years, b.years, strict=True))
    r = ts.stat.stratified_rate_ratio(events, years)
    return {"ratio": r.estimate, **limits(r, "ratio"), **p(r, "ratio z")}


def run_changes(d: Any) -> dict[str, float]:
    a = ts.stat.equal_variances([d[d.g == 1].z, d[d.g == 2].z])
    out = {"folded f": a.statistic, "folded f p": a.p_value}
    a = ts.stat.sign_test(d.same)
    return out | {"sign p": a.p_value}


def run_curves(d: Any) -> dict[str, float]:
    out = {}
    for name in ("log-log", "log", "plain"):
        for arm, g in d.groupby("rx"):
            c = ts.stat.kaplan_meier(g.futime, g.fustat, conf_type=name)
            for q in (0.25, 0.5):
                out |= limits(c.quantile(q), f"{name}, arm {arm}, quantile {q}")
            for day in (431,) if arm == 1 else (365, 464):
                out |= limits(c.at([day])[0], f"{name}, arm {arm}, day {day}")
    # A limit that the curve does not reach is empty here, and empty in SAS.
    return {k: v for k, v in out.items() if not math.isnan(v)}


def run_van_elteren(d: Any) -> dict[str, float]:
    x, y = d[d.arm == "High"], d[d.arm == "Placebo"]
    a = ts.stat.van_elteren(x.change, y.change, x.site, y.site)
    return {"chi-square": a.statistic, "p": a.p_value}


LEVELS = {"visit": ["VIS1", "VIS2", "VIS3", "VIS4"]}


def run_mmrm(d: Any) -> dict[str, float]:
    """Seven shapes of the covariance, and the between-within degrees of freedom."""
    out = {}
    for name in (
        "unstructured", "compound symmetry", "ar(1)", "toeplitz",
        "heterogeneous compound symmetry", "heterogeneous ar(1)",
        "heterogeneous toeplitz",
    ):  # fmt: skip
        how = {"id": "id", "time": "visit", "covariance": name, "levels": LEVELS}
        m = ts.stat.mmrm(d.fev1, d, ["arm"], **how)
        a = next(x for x in m.estimates if x.level == "TRT")
        out |= {f"{name}: arm": a.estimate, f"{name}: arm se": a.std_error}
        out |= {f"{name}: arm df": a.df}
        out |= {f"{name}: -2 log likelihood": -2 * m.fit.log_likelihood}
        if name in ("compound symmetry", "ar(1)"):
            m = ts.stat.mmrm(
                d.fev1, d, ["race", "arm", "arm*visit"], df="between-within",
                means="arm", **how,
            )  # fmt: skip
            for x in m.differences:
                where = x.at[0][1] if x.at else "all visits"
                out |= {f"{name}: between-within, {where} se": x.std_error}
                out |= {f"{name}: between-within, {where} df": x.df}
    return out


def run_heart_tables(d: Any) -> dict[str, float]:
    """One column in full, and every cell of a cross table with its margins."""
    d = one_by_one(d)
    out: dict[str, float] = {"missing": d.status.isna().sum()}
    for x in ts.describe(d, "status").counts.dropna(subset="value").itertuples():
        out |= {f"{x.value}: n": x.n, f"{x.value}: percent": x.percent}
    counts = d.status.value_counts().sort_index()
    found = ts.stat.frequencies(counts).more
    for word in ("cumulative n", "cumulative percent"):
        out |= {
            f"{level}: {word}": v
            for level, v in zip(counts.index, found[word], strict=True)
        }
    d = d.dropna(subset=["status"])
    table = ts.table(d, one_row_per_subject=True).add_count("sex", inside="status")
    for x in table.add_count("sex").add_count(rows="all").numbers.itertuples():
        row = (x.level, x.within.removeprefix("status = ") or "all")
        cell = ", ".join(row if x.column == "sex" else ("all", x.level))
        out[f"{cell}: {x.statistic}"] = x.value
    table = ts.table(d, one_row_per_subject=True, columns="status")
    for word, of in (("row percent", "row_total"), ("column percent", "column_n")):
        counted = table.add_count("sex", stats="%", denominator=of)
        for x in counted.numbers.itertuples():
            out[f"{x.level}, {x.group}: {word}"] = x.value
    return out


def run_heart_cholesterol(d: Any) -> dict[str, float]:
    """Every number of PROC UNIVARIATE, from ts.describe and ts.stat."""
    d = one_by_one(d)
    x = ts.describe(d, "cholesterol").frame.iloc[0]
    s, values = ts.stat, d.cholesterol
    out = {
        "N": x.n, "Sum Weights": x.n, "Mean": x["mean"], "Sum Observations": x["sum"],
        "Std Deviation": x.sd, "Variance": s.variance(values), "Skewness": x.skewness,
        "Kurtosis": x["kurtosis"], "Coeff Variation": x.cv,
        "Std Error Mean": s.se(values), "Median": x["median"],
        "Interquartile Range": x.iqr, "missing": x.missing,
        "missing percent": x.missing_percent,
        "quantile 0": x["min"], "quantile 100": x["max"],
    }  # fmt: skip
    for percent in (1, 5, 10, 25, 50, 75, 90, 95, 99):
        out[f"quantile {percent}"] = s.quantile(values.dropna(), percent / 100)
    ends = values.dropna().drop_duplicates()
    for end, rows in (("lowest", ends.nsmallest(5)), ("highest", ends.nlargest(5))):
        out |= {f"{end} {i}": v for i, v in enumerate(rows, 1)}
    out |= {"Mode": s.mode(values), "Range": s.value_range(values)}
    out["Student's t statistic"] = s.t_test(values).statistic
    out["Sign statistic"] = s.sign_test(values).statistic
    return out | {"Signed Rank statistic": s.signed_rank(values).statistic}
