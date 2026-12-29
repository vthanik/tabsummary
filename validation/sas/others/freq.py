"""FREQ, STDRATE, MULTTEST and the shares of CAMIS in scipy and statsmodels."""

from __future__ import annotations

from functools import partial
from typing import Any

import numpy as np
import pandas as pd
from helpers import crossed, limits, one_by_one
from scipy import stats
from scipy.stats import contingency
from statsmodels.stats import contingency_tables as tables
from statsmodels.stats import inter_rater, multitest, proportion, rates

NOT_AVAILABLE = {
    "camis_two_shares": {
        "difference m*": "statsmodels stops with an error for this score interval: "
        "its search does not find the limit (see camis_cmh_two)"
    }
}
Found = dict[str, dict[str, float]]


def test(r: Any, name: str) -> dict[str, float]:
    p = r.pvalue if hasattr(r, "pvalue") else r[1]
    value = r.statistic if hasattr(r, "statistic") else r[0]
    return {name: float(value), f"{name} p": float(p)}


def named(found: Found, start: str) -> Found:
    return {k: {f"{start}{n}": v for n, v in x.items()} for k, x in found.items()}


def add(*parts: Found) -> Found:
    out: Found = {}
    for part in parts:
        for package, values in part.items():
            out.setdefault(package, {}).update(values)
    return out


def chi_squares(t: Any) -> Found:
    t = np.asarray(t).astype(int)
    chi = partial(contingency.chi2_contingency, t, correction=False)
    m = tables.Table(t, shift_zeros=False)
    line = m.test_ordinal_association()
    n = t.sum()
    found = {
        "scipy": {
            **test(chi(), "chi-square"),
            **test(chi(lambda_="log-likelihood"), "likelihood ratio"),
            "cramer v": float(contingency.association(t, method="cramer")),
            "phi": float((chi().statistic / n) ** 0.5),
            "contingency coefficient": float(
                contingency.association(t, method="pearson")
            ),
        },
        "statsmodels": {
            **test(m.test_nominal_association(), "chi-square"),
            "mantel-haenszel": float(line.zscore**2),
            "mantel-haenszel p": float(line.pvalue),
        },
    }
    if t.shape == (2, 2):
        fisher = {
            name: float(stats.fisher_exact(t.astype(int), side).pvalue)
            for name, side in (
                ("fisher left", "less"),
                ("fisher right", "greater"),
                ("fisher p", "two-sided"),
            )
        }
        h = stats.hypergeom(n, t[0].sum(), t[:, 0].sum())
        found["scipy"] |= {
            **test(contingency.chi2_contingency(t, correction=True), "corrected"),
            **fisher,
            "fisher table": float(h.pmf(t[0, 0])),
        }
    return found


def freq_cholesterol(d: Any) -> Found:
    out: dict[str, float] = {}
    people = one_by_one(d).status
    for start, missing in (("", False), ("with missing: ", True)):
        n = people.value_counts(sort=False, dropna=not missing)
        if missing:
            n = pd.concat([n[n.index.isna()], n[n.index.notna()]])
        found = {"n": n, "percent": 100 * n / n.sum(), "cumulative n": n.cumsum()}
        found["cumulative percent"] = 100 * n.cumsum() / n.sum()
        for word, values in found.items():
            for status, v in values.items():
                name = "missing" if pd.isna(status) else status
                out[f"{start}{name} {word}"] = float(v)
    return {"pandas": out}


def freq_summer(d: Any) -> Found:
    yes_no = ("yes", "no")
    names = ["internship", "enrollment", "count"]
    each = {
        g: crossed(d[d.gender == g], *names, yes_no, yes_no) for g in ("boys", "girls")
    }
    whole = chi_squares(crossed(d, *names, yes_no, yes_no))
    cmh = tables.StratifiedTable([*each.values()]).test_null_odds()
    return add(
        named(whole, "all: "),
        *(named(chi_squares(t), f"{g}: ") for g, t in each.items()),
        {"statsmodels": test(cmh, "cmh")},
    )


def freq_eyes_hair(d: Any) -> Found:
    t = crossed(d, "eyes", "hair", "count", d.eyes.unique(), d.hair.unique())
    found = chi_squares(t)
    for k in ("chi-square p", "likelihood ratio p"):
        found["scipy"][f"{k}, long"] = found["scipy"][k]
    return found


def freq_heart(d: Any) -> Found:
    t = crossed(d, "exposure", "response", "count", (1, 0), (1, 0)).astype(int)
    m = tables.Table2x2(t, shift_zeros=False)
    other = tables.Table2x2(t[:, ::-1], shift_zeros=False)
    exact = contingency.odds_ratio(t, kind="conditional").confidence_interval()
    plain = contingency.odds_ratio(t, kind="sample")
    n = t.sum(1)
    found: Found = {
        "scipy": {
            "odds ratio": float(plain.statistic),
            **limits(tuple(plain.confidence_interval()), "odds ratio"),
            **limits(tuple(exact), "odds ratio exact"),
        },
        "statsmodels": {
            "odds ratio": m.oddsratio,
            **limits(m.oddsratio_confint(), "odds ratio"),
        },
    }
    for k, table, name in ((0, m, "risk ratio"), (1, other, "risk ratio of no")):
        r = contingency.relative_risk(t[0, k], n[0], t[1, k], n[1])
        found["scipy"] |= {
            name: float(r.relative_risk),
            **limits(tuple(r.confidence_interval()), name),
        }
        found["statsmodels"] |= {
            name: table.riskratio,
            **limits(table.riskratio_confint(), name),
        }
    return add(chi_squares(t), found)


def freq_goodness(d: Any) -> Found:
    out, hair = {}, ["fair", "red", "medium", "dark", "black"]
    for region, g in d.groupby("region"):
        counts = g.groupby("hair")["count"].sum().reindex(hair)
        expected = np.array([30, 12, 30, 25, 3]) / 100 * counts.sum()
        r = stats.chisquare(counts, expected)
        out[f"region {region} chi-square"] = float(r.statistic)
        out[f"region {region} p"] = float(r.pvalue)
    return {"scipy": out}


def freq_binomial(d: Any) -> Found:
    n = int(d["count"].sum())
    brown = int(d["count"][d.eyes == "brown"].sum())
    fair = int(d["count"][d.hair == "fair"].sum())
    both = stats.binomtest(brown, n, 0.5)
    ends = partial(both.proportion_ci, confidence_level=0.9)
    share = partial(proportion.proportion_confint, alpha=0.1)
    z = proportion.proportions_ztest(brown, n, 0.5, prop_var=0.5)
    p, low, high = proportion.proportions_ztost(fair, n, 0.18, 0.38)
    return {
        "scipy": {
            "brown": float(both.statistic),
            **limits(tuple(ends(method="exact")), "brown exact"),
            **limits(tuple(ends(method="wilson")), "brown wilson"),
        },
        "statsmodels": {
            "brown z": float(z[0]),
            "brown p": float(z[1]),
            **limits(share(brown, n, method="agresti_coull"), "brown agresti-coull"),
            **limits(share(brown, n, method="beta"), "brown exact"),
            **limits(share(brown, n, method="wilson"), "brown wilson"),
            **limits(share(fair, n), "fair wald", " 90%"),
            "fair p equivalence": float(p),
            "fair z lower": float(low[0]),
            "fair z upper": float(high[0]),
        },
    }


def stratified(each: list[Any]) -> dict[str, float]:
    s = tables.StratifiedTable(each)
    return {
        "odds": float(s.oddsratio_pooled),
        **limits(s.oddsratio_pooled_confint(), "odds"),
        "risk": float(s.riskratio_pooled),
        **test(s.test_equal_odds(), "homogeneity"),
        **test(s.test_null_odds(), "cmh"),
    }


def freq_migraine(d: Any) -> Found:
    each = [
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
    s = stratified(each)
    same = tables.StratifiedTable([t[:, ::-1] for t in each]).riskratio_pooled
    return {
        "statsmodels": {
            "cmh": s["cmh"],
            "cmh p": s["cmh p"],
            "odds ratio MH": s["odds"],
            "odds ratio MH low": s["odds low"],
            "odds ratio MH high": s["odds high"],
            "risk ratio MH": s["risk"],
            "risk ratio of same MH": float(same),
            "breslow-day": s["homogeneity"],
            "breslow-day p": s["homogeneity p"],
        }
    }


def freq_trend(d: Any) -> Found:
    long = one_by_one(d)
    yes = (long.adverse == "Yes").astype(int)
    t = crossed(d, "dose", "adverse", "count", sorted(d.dose.unique()), ("No", "Yes"))
    t = t.astype(int)
    return {
        "scipy": {
            "tau-b": float(stats.kendalltau(long.dose, yes, variant="b").statistic),
            "tau-c": float(stats.kendalltau(long.dose, yes, variant="c").statistic),
            "somers R given C": float(stats.somersd(t).statistic),
            "somers C given R": float(stats.somersd(t.T).statistic),
            "pearson": float(stats.pearsonr(long.dose, yes).statistic),
            "spearman": float(stats.spearmanr(long.dose, yes).statistic),
        }
    }


def freq_friedman(d: Any) -> Found:
    wide = d.pivot(index="subject", columns="emotion", values="value")
    columns = [wide[c] for c in wide]
    return {
        "scipy": {
            **test(stats.friedmanchisquare(*columns), "friedman"),
            **test(stats.kruskal(*columns), "row mean scores without strata"),
        }
    }


def kappa(t: Any, start: str = "", name: str = "kappa", wt: Any = None) -> Any:
    k = inter_rater.cohens_kappa(np.asarray(t, float), wt=wt)
    return k, {
        f"{start}{name}": float(k.kappa),
        f"{start}{name} se": float(k.std_kappa),
        f"{start}{name} low": float(k.kappa_low),
        f"{start}{name} high": float(k.kappa_upp),
    }


def mcnemar(t: Any, name: str) -> dict[str, float]:
    return test(tables.mcnemar(t, exact=False, correction=False), name)


def freq_cochran_q(d: Any) -> Found:
    yes = (one_by_one(d) == "F").astype(int)
    q = tables.cochrans_q(yes[["drug_a", "drug_b", "drug_c"]])
    out = test(q, "cochran Q")
    for k, name in (("F", "A favorable: "), ("U", "A unfavorable: ")):
        t = crossed(d[d.drug_a == k], "drug_b", "drug_c", "count", "FU", "FU")
        out |= mcnemar(t, f"{name}mcnemar") | kappa(t, name)[1]
    return {"statsmodels": out}


def freq_kappa(d: Any) -> Found:
    words = ("terrible", "poor", "marginal", "clear")
    t = crossed(d, "first", "second", "count", words, words)
    k, plain = kappa(t)
    weighted = kappa(t, name="weighted kappa", wt="linear")[1]
    null = {
        "z": float(k.z_value),
        "p": float(k.pvalue_two_sided),
        "se when kappa is 0": float(k.std_kappa0),
    }
    return {"statsmodels": plain | weighted | null}


def camis_one_share(d: Any) -> Found:
    x, n = int(d.yes[0]), int(d.n[0])
    b = stats.binomtest(x, n, 0.5)
    share = partial(proportion.proportion_confint, x, n)
    s = test(proportion.proportions_ztest(x, n, 0.5, prop_var=0.5), "z")
    return {
        "scipy": {
            "share": float(b.statistic),
            **limits(tuple(b.proportion_ci(method="exact")), "exact"),
            **limits(tuple(b.proportion_ci(method="wilson")), "wilson"),
            **limits(tuple(b.proportion_ci(method="wilsoncc")), "wilson corrected"),
        },
        "statsmodels": {
            "z": s["z"],
            "p": s["z p"],
            **limits(share(method="normal"), "wald"),
            **limits(share(method="agresti_coull"), "agresti-coull"),
            **limits(share(method="beta"), "exact"),
            **limits(share(method="wilson"), "wilson"),
            **limits(share(method="jeffreys"), "jeffreys"),
        },
    }


def camis_two_shares(d: Any) -> Found:
    (x, y), (n, m) = d.yes, d.n
    two = partial(proportion.confint_proportions_2indep, x, n, y, m)
    t = np.array([[x, n - x], [y, m - y]])
    risk = contingency.relative_risk(x, n, y, m)
    odds = contingency.odds_ratio(t, kind="sample")
    exact = contingency.odds_ratio(t, kind="conditional").confidence_interval()
    table = tables.Table2x2(t, shift_zeros=False)
    out: dict[str, float] = {
        "risk ratio": float(table.riskratio),
        "odds ratio": float(table.oddsratio),
    }
    for compare, method, correction, name in (
        ("diff", "wald", False, "difference wald"),
        ("diff", "agresti-caffo", False, "difference agresti-caffo"),
        ("diff", "newcomb", False, "difference newcombe"),
        ("ratio", "log", False, "risk ratio wald"),
        ("ratio", "score", False, "risk ratio koopman"),
        ("ratio", "score", True, "risk ratio miettinen-nurminen"),
        ("odds-ratio", "logit", False, "odds ratio wald"),
        ("odds-ratio", "score", False, "odds ratio score"),
        ("odds-ratio", "score", True, "odds ratio miettinen-nurminen"),
    ):
        ends = two(method=method, compare=compare, correction=correction)
        out |= limits(tuple(float(v) for v in ends), name)
    return {
        "scipy": {
            "risk ratio": float(risk.relative_risk),
            **limits(tuple(risk.confidence_interval()), "risk ratio wald"),
            "odds ratio": float(odds.statistic),
            **limits(tuple(odds.confidence_interval()), "odds ratio wald"),
            **limits(tuple(exact), "odds ratio exact"),
        },
        "statsmodels": out,
    }


def camis_colds(d: Any) -> Found:
    t = np.array([[d.yes_yes[0], d.yes_no[0]], [d.no_yes[0], d.no_no[0]]])
    r = mcnemar(t, "x")
    out = {"mcnemar chi-square": r["x"], "mcnemar p": r["x p"]}
    return {"statsmodels": out | kappa(t)[1]}


def camis_cmh_two(d: Any) -> Found:
    by_age = {k: g[["female", "male"]].to_numpy() for k, g in d.groupby("age_group")}
    s = stratified(list(by_age.values()))
    out = {f"{kind} chi-square": s["cmh"] for kind in (
        "correlation", "row means", "any difference"
    )}  # fmt: skip
    out |= {f"{kind} p": s["cmh p"] for kind in ("correlation", "any difference")}
    name = "odds ratio mantel-haenszel"
    out |= {
        name: s["odds"],
        f"{name} low": s["odds low"],
        f"{name} high": s["odds high"],
        "risk ratio mantel-haenszel": s["risk"],
        "breslow-day chi-square": s["homogeneity"],
        "breslow-day p": s["homogeneity p"],
    }
    for age, t in by_age.items():
        (x, _), (y, _) = t
        n, m = t.sum(1)
        two = partial(proportion.confint_proportions_2indep, x, n, y, m)
        out |= limits(two(method="wald"), f"{age} difference wald")
        name = f"{age} difference miettinen-nurminen"
        out |= limits(two(method="score", correction=True), name)
    return {"statsmodels": {k: float(v) for k, v in out.items()}}


# STDRATE and MULTTEST


def stdrate_florida(d: Any) -> Found:
    out = {}
    for x in d[d.events > 0].itertuples():
        ends = rates.confint_poisson(x.events, x.years, method="wald")
        out |= limits(tuple(float(v) * 100_000 for v in ends), x.age)
    return {"statsmodels": out}


def stdrate_two_states(d: Any) -> Found:
    out = {}
    for (sex, age), g in d.groupby(["sex", "age"]):
        g = g.set_index("state")
        a, b = g.loc["Alaska"], g.loc["Florida"]
        ends = rates.confint_poisson_2indep(
            a.events, a.years, b.events, b.years, method="wald-log"
        )
        out |= limits(tuple(float(v) for v in ends), f"{sex} {age} ratio")
    return {"statsmodels": out}


def stdrate_school(d: Any) -> Found:
    a, b, out = d[d.smoking == "No"], d[d.smoking == "Yes"], {}
    each = zip(a.cases, a.children, b.cases, b.children, strict=True)
    for k, (x, n, y, m) in enumerate(each, 1):
        ends = proportion.confint_proportions_2indep(x, n, y, m, method="wald")
        out |= limits(tuple(float(v) for v in ends), f"stratum{k} difference")
    return {"statsmodels": out}


def multtest_pvalues(d: Any) -> Found:
    out = {}
    for method, name in (
        ("holm", "Holm"),
        ("simes-hochberg", "Hochberg"),
        ("fdr_bh", "false discovery"),
    ):
        p = multitest.multipletests(d.p, method=method)[1]
        out |= {f"test {t} {name}": float(v) for t, v in zip(d.test, p, strict=True)}
    fdr = stats.false_discovery_control(d.p)
    return {
        "scipy": {
            f"test {t} false discovery": float(v)
            for t, v in zip(d.test, fdr, strict=True)
        },
        "statsmodels": out,
    }


def multtest_trend(d: Any) -> Found:
    out, doses = {}, sorted(d.dose.unique())
    n = d.groupby("dose").size()
    for k in range(1, 11):
        x = d.groupby("dose")[f"effect{k}"].sum()
        t = np.array([[x[g], n[g] - x[g]] for g in doses])
        m = tables.Table(t, shift_zeros=False)
        r = m.test_ordinal_association(row_scores=np.array(doses, float))
        out[f"effect {k} p"] = float(r.pvalue)
    return {"statsmodels": out}
