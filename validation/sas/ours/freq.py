"""PROC FREQ, and the comparisons of shares from CAMIS."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from helpers import crossed, limits, one_by_one, p

import tabular_summary as ts

SHARES = "This package has no {} interval of one share"
RATIOS = "This package has no likelihood ratio interval for this"
LOGIT = "This package has the Mantel-Haenszel ratio, not the one from joined logarithms"
SAS_EXACT = "This package has the exact p-value of Fisher, not of the chi-square value"
MEASURES = "This package gives {}, without this error and interval for a table"
NOT_COMPARED = {
    "freq_heart": {"chi-square exact p": SAS_EXACT},
    "freq_trend": {
        "trend exact p*": "This package gives the trend test without exact p-value",
        "pearson ?*": MEASURES.format("Pearson"),
        "spearman ?*": MEASURES.format("Spearman"),
    },
    "freq_migraine": {"* logit*": LOGIT},
    "camis_cmh_two": {"* logit*": LOGIT},
    "camis_one_share": {
        "likelihood ratio *": SHARES.format("likelihood ratio"),
        "logit *": SHARES.format("logit"),
    },
    "camis_two_shares": {
        "* likelihood ratio *": RATIOS,
        "odds ratio score *": "This package has the score interval of the odds ratio "
        "only with the correction of Miettinen and Nurminen",
    },
}


def chi_squares(t: Any, start: str = "") -> dict[str, float]:
    """What TABLES / CHISQ prints."""
    s = ts.stat
    of = {a.measure: a.estimate for a in s.association(t)}
    out = {
        **p(s.chi_square(t), "chi-square"),
        **p(s.chi_square(t, method="likelihood ratio"), "likelihood ratio"),
        **p(s.cmh([t], kind="correlation"), "mantel-haenszel"),
        "phi": of["phi"],
        "contingency coefficient": of["contingency coefficient"],
        "cramer v": of["Cramer's V"],
    }
    if np.shape(t) == (2, 2):
        f = s.fisher(t)
        out |= p(s.chi_square(t, method="corrected"), "corrected")
        out |= {
            "fisher left": f.more["less"],
            "fisher right": f.more["greater"],
            "fisher table": f.more["less"] + f.more["greater"] - 1,
            "fisher p": f.p_value,
        }
    return {f"{start}{k}": v for k, v in out.items()}


def freq_summer(d: Any) -> dict[str, float]:
    yes_no = ("yes", "no")

    def table(part: Any) -> Any:
        return crossed(part, "internship", "enrollment", "count", yes_no, yes_no)

    each = [table(d[d.gender == g]) for g in ("boys", "girls")]
    return {
        **chi_squares(table(d), "all: "),
        **chi_squares(each[0], "boys: "),
        **chi_squares(each[1], "girls: "),
        **p(ts.stat.cmh(each), "cmh"),
    }


def freq_cholesterol(d: Any) -> dict[str, float]:
    known, out = d[d.status.notna()], {}
    both = pd.concat([d[d.status.isna()], known]).fillna({"status": "missing"})
    for start, part in (("", known), ("with missing: ", both)):
        found = ts.stat.frequencies(part["count"]).more
        for word, values in found.items():
            each = zip(part.status, values, strict=True)
            out |= {f"{start}{status} {word}": v for status, v in each}
    return out


def freq_eyes_hair(d: Any) -> dict[str, float]:
    t = crossed(d, "eyes", "hair", "count", d.eyes.unique(), d.hair.unique())
    out = chi_squares(t)
    for k in ("chi-square p", "likelihood ratio p"):
        out[f"{k}, long"] = out[k]
    return out


def freq_heart(d: Any) -> dict[str, float]:
    s, t = ts.stat, crossed(d, "exposure", "response", "count", (1, 0), (1, 0))
    n = t.sum(1)
    yes, no = s.risk_ratio(t[:, 0], n), s.risk_ratio(t[:, 1], n)
    odds = s.odds_ratio(t[:, 0], n)
    return {
        **chi_squares(t),
        "odds ratio": odds.estimate,
        **limits(odds, "odds ratio"),
        **limits(s.odds_ratio(t[:, 0], n, "exact"), "odds ratio exact"),
        "risk ratio": yes.estimate,
        **limits(yes, "risk ratio"),
        "risk ratio of no": no.estimate,
        **limits(no, "risk ratio of no"),
    }


def freq_goodness(d: Any) -> dict[str, float]:
    out, hair = {}, ["fair", "red", "medium", "dark", "black"]
    for region, g in d.groupby("region"):
        counts = g.groupby("hair")["count"].sum().reindex(hair)
        n = counts.sum()
        for h, k in counts.items():
            share = ts.stat.proportion(k, n).estimate
            out[f"region {region} percent {h}"] = 100 * share
        test = ts.stat.goodness_of_fit(counts, [30, 12, 30, 25, 3])
        out |= {
            f"region {region} chi-square": test.statistic,
            f"region {region} p": test.p_value,
        }
    return out


def freq_binomial(d: Any) -> dict[str, float]:
    s, n = ts.stat, int(d["count"].sum())
    brown = int(d["count"][d.eyes == "brown"].sum())
    fair = int(d["count"][d.hair == "fair"].sum())
    test = s.binomial_test(brown, n, 0.5, "normal")
    wald = s.proportion(fair, n, "wald", 0.9)
    # The two one-sided tests of equivalence, with the error of the sample.
    z = [(wald.estimate - end) / wald.std_error for end in (0.18, 0.38)]
    return {
        "brown": s.proportion(brown, n).estimate,
        "brown se": s.proportion(brown, n, "wald").std_error,
        **limits(s.proportion(brown, n, "agresti-coull", 0.9), "brown agresti-coull"),
        **limits(s.proportion(brown, n, "exact", 0.9), "brown exact"),
        **limits(s.proportion(brown, n, "wilson", 0.9), "brown wilson"),
        "brown z": test.statistic,
        "brown p, one-sided": s.binomial_test(brown, n, 0.5, "normal", "less").p_value,
        "brown p": test.p_value,
        "fair": wald.estimate,
        "fair se": wald.std_error,
        **limits(wald, "fair wald", " 90%"),
        "fair z lower": z[0],
        "fair z upper": z[1],
        "fair p equivalence": 0.5 * math.erfc(min(z[0], -z[1]) / math.sqrt(2)),
    }


def freq_migraine(d: Any) -> dict[str, float]:
    s = ts.stat
    tables = [
        crossed(
            g,
            "treatment",
            "response",
            "count",
            ("Active", "Placebo"),
            ("Better", "Same"),
        )
        for _, g in d.groupby("gender")
    ]
    odds, risk = s.common_odds_ratio(tables), s.common_risk_ratio(tables)
    same = s.common_risk_ratio([t[:, ::-1] for t in tables])
    return {
        **p(s.cmh(tables), "cmh"),
        "odds ratio MH": odds.estimate,
        **limits(odds, "odds ratio MH"),
        "risk ratio MH": risk.estimate,
        **limits(risk, "risk ratio MH"),
        "risk ratio of same MH": same.estimate,
        **limits(same, "risk ratio of same MH"),
        **p(s.breslow_day(tables, tarone=False), "breslow-day"),
    }


def freq_trend(d: Any) -> dict[str, float]:
    doses = sorted(d.dose.unique())
    t = crossed(d, "dose", "adverse", "count", doses, ("No", "Yes"))
    # SAS looks at the first column, "No".
    trend = ts.stat.cochran_armitage(t[:, 0], t.sum(1), doses)
    long = one_by_one(d)
    yes = long.adverse == "Yes"
    out = {
        "trend z": trend.statistic,
        "trend p, one-sided": trend.p_value / 2,
        "trend p": trend.p_value,
        "pearson": ts.stat.correlation(long.dose, yes).estimate,
        "spearman": ts.stat.correlation(long.dose, yes, "spearman").estimate,
    }
    # In the manual the answer is the row and the dose the column.
    names = {
        "Somers' D (column | row)": "somers R given C",
        "Somers' D (row | column)": "somers C given R",
    }
    for a in ts.stat.association(t)[:5]:
        name = names.get(a.measure, a.measure)
        out |= {name: a.estimate, f"{name} se": a.std_error, **limits(a, name)}
    return out


def freq_friedman(d: Any) -> dict[str, float]:
    wide = d.pivot(index="subject", columns="emotion", values="value")
    groups = {k: g.value for k, g in d.groupby("emotion")}
    return {
        **p(ts.stat.friedman(wide), "friedman"),
        **p(ts.stat.kruskal_wallis(groups), "row mean scores without strata"),
    }


def freq_cochran_q(d: Any) -> dict[str, float]:
    s, w = ts.stat, one_by_one(d)
    yes = w == "F"
    out = p(s.cochran_q(yes.drug_a, yes.drug_b, yes.drug_c), "cochran Q")
    for k, name in (("F", "A favorable: "), ("U", "A unfavorable: ")):
        part = d[d.drug_a == k]
        t = crossed(part, "drug_b", "drug_c", "count", "FU", "FU")
        out |= p(s.mcnemar(t), f"{name}mcnemar") | kappa(t, name)
    for drug in "AC":
        x = yes[f"drug_{drug.lower()}"]
        share = s.proportion(x.sum(), len(x)).estimate
        out[f"{drug} percent favorable"] = 100 * share
    return out


def kappa(table: Any, start: str = "") -> dict[str, float]:
    k = ts.stat.kappa(table)
    out = {"kappa": k.estimate, "kappa se": k.std_error, **limits(k, "kappa")}
    return {f"{start}{name}": v for name, v in out.items()}


def freq_kappa(d: Any) -> dict[str, float]:
    words = ("terrible", "poor", "marginal", "clear")
    t = crossed(d, "first", "second", "count", words, words)
    k, w = ts.stat.kappa(t), ts.stat.kappa(t, weights="linear")
    return {
        **kappa(t),
        "z": k.statistic,
        "p": k.p_value,
        "se when kappa is 0": k.estimate / k.statistic,
        "weighted kappa": w.estimate,
        "weighted kappa se": w.std_error,
        **limits(w, "weighted kappa"),
    }


# CAMIS


def camis_one_share(d: Any) -> dict[str, float]:
    s, x, n = ts.stat, d.yes[0], d.n[0]
    test = s.binomial_test(x, n, 0.5, "normal")
    out = {
        "share": s.proportion(x, n).estimate,
        "share se": s.proportion(x, n, "wald").std_error,
        "z": test.statistic,
        "p": test.p_value,
    }
    for method in (
        "agresti-coull", "blaker", "exact", "jeffreys", "mid-p", "wald", "wilson",
        "wald corrected", "wilson corrected",
    ):  # fmt: skip
        out |= limits(s.proportion(x, n, method), method)
    return out


def camis_two_shares(d: Any) -> dict[str, float]:
    s, x, n = ts.stat, d.yes, d.n
    wald = s.risk_difference(x, n, "wald")
    out = {
        "difference": wald.estimate,
        "difference se": wald.std_error,
        "risk ratio": s.risk_ratio(x, n).estimate,
        "odds ratio": s.odds_ratio(x, n).estimate,
    }
    for method in (
        "wald", "wald corrected", "agresti-caffo", "hauck-anderson",
        "miettinen-nurminen", "mee", "newcombe", "newcombe corrected",
    ):  # fmt: skip
        out |= limits(s.risk_difference(x, n, method), f"difference {method}")
    out |= limits(s.risk_difference(x, n, "exact"), "difference exact score")
    for method, name in (
        ("log", "wald"),
        ("miettinen-nurminen",) * 2,
        ("koopman",) * 2,
    ):
        out |= limits(s.risk_ratio(x, n, method), f"risk ratio {name}")
    for method, name in (
        ("log", "wald"),
        ("exact",) * 2,
        ("mid-p",) * 2,
        ("miettinen-nurminen",) * 2,
    ):
        out |= limits(s.odds_ratio(x, n, method), f"odds ratio {name}")
    return out


def camis_strata_shares(d: Any) -> dict[str, float]:
    s = ts.stat
    a = [d[d.group == "active"], d[d.group == "placebo"]]
    x, n = [g.yes.to_list() for g in a], [g.n.to_list() for g in a]
    x, n = list(zip(*x, strict=True)), list(zip(*n, strict=True))
    mh, score, mn = (
        s.common_risk_difference(x, n, m)
        for m in ("mantel-haenszel", "summary score", "miettinen-nurminen")
    )
    name = "stratified miettinen-nurminen"
    return {
        "mantel-haenszel difference": mh.estimate,
        "mantel-haenszel se": mh.std_error,
        **limits(mh, "mantel-haenszel"),
        "summary score difference": score.estimate,
        "summary score se": score.std_error,
        **limits(score, "summary score"),
        **limits(s.common_risk_difference(x, n, "newcombe"), "newcombe"),
        f"{name} difference": mn.estimate,
        **limits(mn, name),
        f"{name} chi-square": mn.statistic**2,
        f"{name} p": mn.p_value,
    }


def pairs(d: Any) -> list[list[int]]:
    return [[d.yes_yes[0], d.yes_no[0]], [d.no_yes[0], d.no_no[0]]]


def camis_paired_shares(d: Any) -> dict[str, float]:
    wald, tango = (ts.stat.mcnemar(pairs(d), interval=m) for m in ("wald", "tango"))
    return {
        "difference": wald.estimate,
        "wald se": wald.std_error,
        **limits(wald, "wald"),
        **limits(tango, "score"),
    }


def camis_colds(d: Any) -> dict[str, float]:
    test = ts.stat.mcnemar(pairs(d))
    return {
        "mcnemar chi-square": test.statistic,
        "mcnemar p": test.p_value,
        **kappa(pairs(d)),
    }


def by_age(d: Any) -> dict[str, Any]:
    return {k: g[["female", "male"]].to_numpy() for k, g in d.groupby("age_group")}


def camis_cmh_three(d: Any) -> dict[str, float]:
    s, tables = ts.stat, list(by_age(d).values())
    out = {}
    for kind in ("correlation", "row means", "any difference"):
        a = s.cmh(tables, kind=kind)
        out |= {f"{kind} chi-square": a.statistic, f"{kind} p": a.p_value}
        if kind == "any difference":
            out[f"{kind} df"] = a.df
    return out


def camis_cmh_two(d: Any) -> dict[str, float]:
    s, tables = ts.stat, by_age(d)
    out = camis_cmh_three(d)
    del out["row means p"], out["any difference df"]
    each = list(tables.values())
    for a, name in (
        (s.common_odds_ratio(each), "odds ratio mantel-haenszel"),
        (s.common_risk_ratio(each), "risk ratio mantel-haenszel"),
    ):
        out |= {name: a.estimate, **limits(a, name)}
    b = s.breslow_day(each, tarone=False)
    out |= {"breslow-day chi-square": b.statistic, "breslow-day p": b.p_value}
    for age, t in tables.items():
        wald, mn = (
            s.risk_difference(t[:, 0], t.sum(1), m)
            for m in ("wald", "miettinen-nurminen")
        )
        out[f"{age} difference"] = wald.estimate
        out |= limits(wald, f"{age} difference wald")
        out |= limits(mn, f"{age} difference miettinen-nurminen")
    return out


def camis_jonckheere_dose(d: Any) -> dict[str, float]:
    a = ts.stat.jonckheere([g.value for _, g in d.groupby("group", sort=False)])
    return {"statistic": a.more["jt"], "z": a.statistic, "p": a.p_value}


def camis_jonckheere_stay(d: Any) -> dict[str, float]:
    out = camis_jonckheere_dose(d)
    return out | {"p one side": out["p"] / 2}
