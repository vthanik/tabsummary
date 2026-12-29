"""The examples of R's own help pages, in scipy, statsmodels and lifelines."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from helpers import crossed, limits
from lifelines import CoxPHFitter
from lifelines.statistics import multivariate_logrank_test
from scipy import stats
from scipy.stats import contingency
from statsmodels.duration.hazard_regression import PHReg
from statsmodels.duration.survfunc import CumIncidenceRight, SurvfuncRight, survdiff
from statsmodels.stats import contingency_tables as tables
from statsmodels.stats import multicomp, oneway, weightstats
from statsmodels.stats.anova import anova_lm

Found = dict[str, dict[str, float]]
ZPH = "lifelines has only an approximate form of this test"
NOT_AVAILABLE = {"lung_survival": {"proportional*": ZPH}}


def test(r: Any, name: str = "", df: float | None = None) -> dict[str, float]:
    start = f"{name} " if name else ""
    out = {f"{start}statistic": float(r[0]), f"{start}p": float(r[1])}
    return out | ({f"{start}df": float(df)} if df is not None else {})


def groups(d: Any, value: str, group: str) -> list[Any]:
    return [g[value].to_numpy(float) for _, g in d.groupby(group)]


def sleep_t_test(d: Any) -> Found:
    x, y = groups(d, "extra", "group")
    a, b = stats.ttest_ind(x, y, equal_var=False), stats.ttest_rel(x, y)
    c = weightstats.CompareMeans.from_data(x, y)
    t, p, df = c.ttest_ind(usevar="unequal")
    z = weightstats.DescrStatsW(x - y)
    return {
        "scipy": {
            **test(a, "welch", a.df),
            **limits(tuple(a.confidence_interval()), "welch"),
            **test(b, "paired", b.df),
            **limits(tuple(b.confidence_interval()), "paired"),
        },
        "statsmodels": {
            **test((t, p), "welch", df),
            **limits(c.tconfint_diff(usevar="unequal"), "welch"),
            **test(z.ttest_mean(), "paired"),
            **limits(z.tconfint_mean(), "paired"),
        },
    }


def mtcars_two_groups(d: Any) -> Found:
    x, y = groups(d, "mpg", "am")
    a, w = stats.ttest_ind(x, y), stats.mannwhitneyu(x, y, method="asymptotic")
    f = x.var(ddof=1) / y.var(ddof=1)
    tail = stats.f(len(x) - 1, len(y) - 1)
    return {
        "scipy": {
            **test(a, "pooled", a.df),
            **limits(tuple(a.confidence_interval()), "pooled"),
            "rank sum W": float(w.statistic),
            "rank sum p": float(w.pvalue),
            "variance p": float(2 * min(tail.cdf(f), tail.sf(f))),
        }
    }


def depression_signed_rank(d: Any) -> Found:
    r = stats.wilcoxon(d.before, d.after, alternative="two-sided", method="exact")
    v = stats.wilcoxon(d.before, d.after, alternative="greater", method="exact")
    return {"scipy": {"V": float(v.statistic), "p": float(r.pvalue)}}


def airquality_kruskal(d: Any) -> Found:
    return {"scipy": test(stats.kruskal(*groups(d, "Ozone", "Month")), df=4)}


def rounding_friedman(d: Any) -> Found:
    return {"scipy": test(stats.friedmanchisquare(*(d[c] for c in d)), df=2)}


def insect_sprays(d: Any) -> Found:
    g = groups(d, "count", "spray")
    w = oneway.anova_oneway(g, use_var="unequal")
    e = oneway.anova_oneway(g, use_var="equal")
    return {
        "scipy": {
            **test(stats.bartlett(*g), "bartlett", 5),
            **test(stats.f_oneway(*g), "equal variances"),
            **test(stats.kruskal(*g), "kruskal", 5),
        },
        "statsmodels": {
            **test((w.statistic, w.pvalue), "welch"),
            **test((e.statistic, e.pvalue), "equal variances"),
        },
    }


def plant_growth(d: Any) -> Found:
    g = groups(d, "weight", "group")
    f, r = stats.f_oneway(*g), stats.tukey_hsd(*g)
    ends = r.confidence_interval()
    out = {"F": float(f.statistic), "p": float(f.pvalue)}
    m = multicomp.pairwise_tukeyhsd(d.weight, d.group)
    other, names = {}, ["ctrl", "trt1", "trt2"]
    for k, (i, j) in enumerate(((1, 0), (2, 0), (2, 1))):
        name = f"{names[i]}-{names[j]}"
        out[f"{name} difference"] = float(r.statistic[i, j])
        out |= limits((float(ends.low[i, j]), float(ends.high[i, j])), name)
        out[f"{name} p Tukey"] = float(r.pvalue[i, j])
        other[f"{name} difference"] = float(m.meandiffs[k])
        other |= limits(tuple(float(v) for v in m.confint[k]), name)
        other[f"{name} p Tukey"] = float(m.pvalues[k])
    return {"scipy": out, "statsmodels": other}


def named(r: Any, names: list[str], *parts: str) -> dict[str, float]:
    every = {"": r.params, " se": r.bse, " p": r.pvalues}
    return {
        f"{n}{k}": float(v)
        for k in parts
        for n, v in zip(names, np.asarray(every[k]), strict=False)
    }


def warpbreaks_two_way(d: Any) -> Found:
    r = smf.ols("breaks ~ wool + C(tension, Treatment('L'))", d).fit()
    a = anova_lm(r)
    out = named(r, ["intercept", "B - A", "H - L", "M - L"], "", " se")
    del out["intercept"], out["intercept se"]
    for k, name in enumerate(("wool", "tension")):
        out |= {f"{name} F": float(a["F"].iloc[k])}
        out |= {f"{name} p": float(a["PR(>F)"].iloc[k])}
    return {"statsmodels": out}


def tooth_growth(d: Any) -> Found:
    r = smf.ols("len ~ supp * dose", d).fit()
    out = named(r, ["intercept", "VC - OJ", "dose", "VC*dose"], "", " se", " p")
    more = {"R-square": float(r.rsquared), "residual sd": float(r.mse_resid**0.5)}
    return {"statsmodels": out | more}


def tea_tasting(d: Any) -> Found:
    t = crossed(d, "guess", "truth", "count", "AB", "AB").astype(int)
    return {
        "scipy": {
            "p, one-sided": float(stats.fisher_exact(t, "greater").pvalue),
            "p": float(stats.fisher_exact(t).pvalue),
        }
    }


def party_gender(d: Any) -> Found:
    t = crossed(d, "gender", "party", "count", "AB", "ABC")
    r = tables.Table(t, shift_zeros=False).test_nominal_association()
    return {
        "scipy": test(contingency.chi2_contingency(t), df=2),
        "statsmodels": test((r.statistic, r.pvalue), df=r.df),
    }


def approval_mcnemar(d: Any) -> Found:
    t = crossed(d, "first", "second", "count", "AB", "AB")
    out = {}
    for name, correct in (("corrected", True), ("plain", False)):
        r = tables.mcnemar(t, exact=False, correction=correct)
        out |= test((r.statistic, r.pvalue), name)
    return {"statsmodels": out}


def admissions_cmh(d: Any) -> Found:
    names = ("Admitted", "Rejected"), ("Male", "Female")
    s = tables.StratifiedTable(
        [crossed(g, "admit", "gender", "count", *names) for _, g in d.groupby("dept")]
    )
    r = s.test_null_odds()
    return {
        "statsmodels": {
            **test((r.statistic, r.pvalue), df=1),
            "odds ratio": float(s.oddsratio_pooled),
            **limits(s.oddsratio_pooled_confint(), "odds ratio"),
        }
    }


def smokers_four_groups(d: Any) -> Found:
    t = np.column_stack([d.smokers, d.patients - d.smokers])
    return {"scipy": test(contingency.chi2_contingency(t), df=3)}


def mendel_binomial(d: Any) -> Found:
    r = stats.binomtest(int(d.events[0]), int(d.n[0]), 0.75)
    less = stats.binomtest(int(d.events[0]), int(d.n[0]), 0.75, "less").pvalue
    return {
        "scipy": {
            "share": float(r.statistic),
            "p": float(r.pvalue),
            "p, smaller tail twice": float(2 * less),
            **limits(tuple(r.proportion_ci()), "exact"),
        }
    }


def tuna_correlation(d: Any) -> Found:
    x, y = d.lightness, d.score
    r = stats.pearsonr(x, y)
    return {
        "scipy": {
            "pearson": float(r.statistic),
            "pearson p": float(r.pvalue),
            **limits(tuple(r.confidence_interval()), "pearson"),
            "kendall": float(stats.kendalltau(x, y).statistic),
            "spearman": float(stats.spearmanr(x, y).statistic),
        }
    }


def precipitation_normality(d: Any) -> Found:
    r, x = stats.shapiro(d.rain), d.rain
    q = np.quantile(x, [0.25, 0.5, 0.75], method="averaged_inverted_cdf")
    names = ("q1", "median", "q3")
    return {
        "scipy": {
            "shapiro-wilk W": float(r.statistic),
            "shapiro-wilk p": float(r.pvalue),
        },
        "numpy": {n: float(v) for n, v in zip(names, q, strict=True)},
    }


def dobson_poisson(d: Any) -> Found:
    r = smf.glm(
        "counts ~ C(outcome) + C(treatment)", d, family=sm.families.Poisson()
    ).fit(tol=1e-13)
    names = ["intercept", "outcome 2", "outcome 3", "treatment 2", "treatment 3"]
    out = named(r, names, "", " se")
    del out["treatment 2"], out["treatment 3"]  # They are 0.
    return {"statsmodels": out | {"log likelihood": float(r.llf)}}


def infert_logistic(d: Any) -> Found:
    r = smf.logit("case ~ spontaneous + induced", d.rename(columns={"case": "y"})
                  .assign(case=d.case)).fit(disp=0, tol=1e-12)  # fmt: skip
    names = ["spontaneous", "induced"]
    # The matched model is a Cox model with ties taken exactly: not in statsmodels.
    return {"statsmodels": named(r, ["intercept", *names], "", " se", " p")}


def cox(
    d: Any, time: str, event: str, names: list[str], strata: str | None = None
) -> Found:
    """Efron's ties, in both packages."""
    group = None if strata is None else d[strata].astype("category").cat.codes
    r = PHReg(
        d[time].to_numpy(float), d[names].to_numpy(float), d[event].to_numpy(int),
        ties="efron", strata=None if group is None else group.to_numpy(),
    ).fit(tol=1e-12)  # fmt: skip
    keep = [time, event, *names, *([strata] if strata else [])]
    f = CoxPHFitter().fit(
        d[keep], time, event, strata=[strata] if strata else None,
        fit_options={"precision": 1e-12},
    )  # fmt: skip
    one, two = named(r, names, "", " se", " p"), {}
    ends = np.exp(r.conf_int())
    for k, n in enumerate(names):
        one |= {f"{n} ratio": float(np.exp(r.params[k]))}
        one |= limits((float(ends[k][0]), float(ends[k][1])), f"{n} ratio")
        s = f.summary.loc[n]
        two |= {
            n: float(s["coef"]),
            f"{n} se": float(s["se(coef)"]),
            f"{n} p": float(s["p"]),
            f"{n} ratio": float(s["exp(coef)"]),
            f"{n} ratio low": float(s["exp(coef) lower 95%"]),
            f"{n} ratio high": float(s["exp(coef) upper 95%"]),
        }
    return {"statsmodels": one, "lifelines": two}


def lung_survival(d: Any) -> Found:
    out = cox(d, "time", "status", ["age", "sex"])
    for k, name in ((1, "men"), (2, "women")):
        x = d[d.sex == k]
        s = SurvfuncRight(x.time.to_numpy(float), x.status.to_numpy(int))
        for word, q in (("q25", 0.25), ("median", 0.5), ("q75", 0.75)):
            out["statsmodels"][f"{name}: {word}"] = float(s.quantile(q))
            ends = tuple(float(v) for v in s.quantile_ci(q, method="cloglog"))
            out["statsmodels"] |= limits(ends, f"{name}: {word}")
        if k == 1:
            at = int((s.surv_times <= 365).sum()) - 1
            out["statsmodels"] |= {
                "men: at 365 days": float(s.surv_prob[at]),
                "men: se at 365 days": float(s.surv_prob_se[at]),
            }
    a = multivariate_logrank_test(d.time, d.sex, d.status)
    b = survdiff(d.time.to_numpy(float), d.status.to_numpy(), d.sex.to_numpy())
    fh = multivariate_logrank_test(
        d.time, d.sex, d.status, weightings="fleming-harrington", p=1, q=0
    )
    out["lifelines"] |= {
        "log-rank": float(a.test_statistic),
        "log-rank p": float(a.p_value),
        "peto": float(fh.test_statistic),
    }
    out["statsmodels"] |= {"log-rank": float(b[0]), "log-rank p": float(b[1])}
    return out


def ovarian_survival(d: Any) -> Found:
    out = cox(d, "futime", "fustat", ["rx", "age"])
    a = multivariate_logrank_test(d.futime, d.rx, d.fustat)
    values = {"log-rank": float(a.test_statistic), "log-rank p": float(a.p_value)}
    out["lifelines"] |= values
    return out


def veteran_strata(d: Any) -> Found:
    out = cox(d, "time", "status", ["trt", "karno"], "celltype")
    a = survdiff(
        d.time.to_numpy(float), d.status.to_numpy(), d.trt.to_numpy(),
        strata=d.celltype.to_numpy(),
    )  # fmt: skip
    out["statsmodels"] |= {
        "log-rank, strata cell": float(a[0]),
        "log-rank, strata cell p": float(a[1]),
    }
    return out


def mgus2_competing(d: Any) -> Found:
    c = CumIncidenceRight(d.time.to_numpy(float), d.kind.to_numpy(int))
    out = {}
    for month in (60, 120, 240):
        k = int((c.times <= month).sum()) - 1
        out[f"disease at {month} months"] = float(c.cinc[0][k])
        out[f"death at {month} months"] = float(c.cinc[1][k])
    return {"statsmodels": out}


def heart_transplant(d: Any) -> Found:
    from lifelines import CoxTimeVaryingFitter

    names = ["age", "surgery", "transplant"]
    f = CoxTimeVaryingFitter().fit(
        d[["id", "start", "stop", "event", *names]], id_col="id", event_col="event",
        start_col="start", stop_col="stop", fit_options={"precision": 1e-12},
    )  # fmt: skip
    out: dict[str, float] = {}
    for n in names:
        s: pd.Series = f.summary.loc[n]
        out |= {
            n: float(s["coef"]),
            f"{n} se": float(s["se(coef)"]),
            f"{n} p": float(s["p"]),
            f"{n} ratio": float(s["exp(coef)"]),
            f"{n} ratio low": float(s["exp(coef) lower 95%"]),
            f"{n} ratio high": float(s["exp(coef) upper 95%"]),
        }
    return {"lifelines": out}
