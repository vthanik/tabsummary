"""GLM, MIXED, LOGISTIC and GENMOD in statsmodels."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from helpers import one_by_one
from scipy import stats
from statsmodels.discrete.conditional_models import ConditionalLogit
from statsmodels.miscmodels.ordinal_model import OrderedModel
from statsmodels.stats.anova import anova_lm

Found = dict[str, dict[str, float]]
MMRM = (
    "statsmodels has no model of repeated visits with an unstructured covariance and "
    "these degrees of freedom"
)
PROFILE = "statsmodels has no profile likelihood interval"
EXPECTED = (
    "statsmodels takes this error from the observed information, PROC LOGISTIC and "
    "this package from the expected one"
)
NOT_AVAILABLE = {
    "mmrm_satterthwaite": {"*": MMRM},
    "camis_mmrm_kenward_roger": {"*": MMRM},
    "mmrm_structures": {"*": MMRM},
    "genmod_drug": {"* low": PROFILE, "* high": PROFILE},
    "logistic_cheese": {
        "* se": EXPECTED,
        "*chi-square additive*": EXPECTED,
        "additive * chi-square": EXPECTED,
        "proportional odds*": "statsmodels has no score test of proportional odds",
    },
    "logistic_roc": {
        "* area *": "scipy and statsmodels give no error of an area",
        "* - score *": "scipy and statsmodels do not compare two areas",
    },
}


def line(r: Any, contrast: Any, name: str) -> dict[str, float]:
    """One number of a model, everything that may be asked for it."""
    a = r.t_test(np.asarray(contrast, float))
    estimate, se = float(np.squeeze(a.effect)), float(np.squeeze(a.sd))
    low, high = np.squeeze(a.conf_int())
    return {
        name: estimate,
        f"{name} se": se,
        f"{name} t": estimate / se,
        f"{name} chi-square": (estimate / se) ** 2,
        f"{name} p": float(np.squeeze(a.pvalue)),
        f"{name} low": float(low),
        f"{name} high": float(high),
    }


def lines(r: Any, names: dict[str, str]) -> dict[str, float]:
    """The named coefficients, under the names that SAS has for them."""
    every, out = list(r.model.exog_names), {}
    for k, name in names.items():
        out |= line(r, np.eye(len(every))[every.index(k)], name)
    return out


def ratio(row: dict[str, float], name: str, new: str) -> dict[str, float]:
    return {
        f"{new}{k}": float(np.exp(row[f"{name}{k}"])) for k in ("", " low", " high")
    }


def keep(example: str, out: dict[str, float], *more: dict[str, float]) -> Found:
    """Only the numbers that SAS prints for this example."""
    from pathlib import Path

    path = Path(__file__).parents[1] / "examples" / example / "expected.csv"
    printed = set(pd.read_csv(path).element)
    for m in more:
        out = out | m
    return {"statsmodels": {k: float(v) for k, v in out.items() if k in printed}}


def whole(r: Any) -> dict[str, float]:
    return {
        "model F": r.fvalue,
        "model p": r.f_pvalue,
        "residual sd": r.mse_resid**0.5,
        "R-square": r.rsquared,
        "used": r.nobs,
        "residual variance": r.mse_resid,
    }


def anova(r: Any, names: dict[str, str], typ: int, word: str = "type III") -> dict:
    a, out = anova_lm(r, typ=typ), {}
    for k, name in names.items():
        out[f"{word} F {name}"] = a.loc[k, "F"]
        out[f"{word} p {name}"] = a.loc[k, "PR(>F)"]
        out[f"{word} SS {name}"] = a.loc[k, "sum_sq"]
    return out


def glm_unbalanced(d: Any) -> Found:
    r = smf.ols("y ~ C(a, Sum) * C(b, Sum)", d).fit()
    names = {"C(a, Sum)": "a", "C(b, Sum)": "b"}
    three = names | {"C(a, Sum):C(b, Sum)": "a*b"}
    return keep(
        "glm_unbalanced", whole(r), anova(r, three, 3), anova(r, names, 1, "type I")
    )


def glm_iron(d: Any) -> Found:
    r = smf.ols("loss ~ fe + I(fe ** 2)", d).fit()
    names = {"Intercept": "intercept", "fe": "fe", "I(fe ** 2)": "fe2"}
    return keep("glm_iron", whole(r), lines(r, names))


def glm_mileage(d: Any) -> Found:
    r = smf.ols("mpg ~ mph + I(mph ** 2)", d).fit()
    names = {"Intercept": "intercept", "mph": "mph", "I(mph ** 2)": "mph2"}
    return keep("glm_mileage", whole(r), lines(r, names))


def glm_two_way(d: Any) -> Found:
    r = smf.ols("y ~ C(drug, Sum) * C(disease, Sum)", d).fit()
    names = {
        "C(drug, Sum)": "drug",
        "C(disease, Sum)": "disease",
        "C(drug, Sum):C(disease, Sum)": "drug*disease",
    }
    # With contrasts that add up to 0, a mean is the constant and the drug's part.
    code = np.vstack([np.eye(3), -np.ones(3)])
    means = {
        f"drug {k + 1} mean": r.params.iloc[0] + code[k] @ r.params.iloc[1:4]
        for k in range(4)
    }
    return keep("glm_two_way", whole(r), anova(r, names, 3), means)


def glm_ancova(d: Any) -> Found:
    r = smf.ols("after ~ C(drug, Treatment('F')) + before", d).fit()
    a, b = (f"C(drug, Treatment('F'))[T.{g}]" for g in "AD")
    names = {"Intercept": "intercept", a: "A - F", b: "D - F", "before": "before"}
    mean = d.before.mean()
    rows = {"A mean": (1, 1, 0), "D mean": (1, 0, 1), "F mean": (1, 0, 0)}
    more: dict[str, float] = {}
    for name, x in rows.items():
        more |= line(r, [*x, mean], name)
    more |= line(r, [0, 1, -1, 0], "A - D")
    tests = {"C(drug, Treatment('F'))": "drug", "before": "before"}
    return keep("glm_ancova", whole(r), lines(r, names), anova(r, tests, 3), more)


def mixed_heights(d: Any) -> Found:
    r = smf.ols("height ~ C(gender, Sum) * C(family, Sum)", d).fit()
    names = {
        "C(gender, Sum)": "gender",
        "C(family, Sum)": "family",
        "C(gender, Sum):C(family, Sum)": "family*gender",
    }
    return keep("mixed_heights", whole(r), anova(r, names, 3))


def logit(formula: str, d: Any) -> Any:
    return smf.logit(formula, d).fit(disp=0, method="newton", tol=1e-12, maxiter=100)


def subjects(d: Any) -> Any:
    yes = d.drop(columns=["events", "n"]).assign(event=1, count=d.events)
    no = yes.assign(event=0, count=d.n - d.events)
    return one_by_one(pd.concat([yes, no], ignore_index=True))


def logistic_ingots(d: Any) -> Found:
    r = logit("event ~ heat * soak", subjects(d))
    names = {n: n for n in ("heat", "soak")} | {"heat:soak": "heat*soak"}
    return keep("logistic_ingots", lines(r, {"Intercept": "intercept"} | names))


def logistic_neuralgia(d: Any) -> Found:
    x = d.assign(well=(d.pain == "No").astype(int))
    r = logit("well ~ C(treatment, Treatment('P')) + C(sex, Treatment('M')) + age", x)
    out = lines(
        r,
        {
            "Intercept": "intercept",
            "C(treatment, Treatment('P'))[T.A]": "A - P",
            "C(treatment, Treatment('P'))[T.B]": "B - P",
            "C(sex, Treatment('M'))[T.F]": "F - M",
            "age": "age",
        },
    )
    out |= line(r, [0, 1, -1, 0, 0], "A - B")
    for a in ("A - P", "B - P", "A - B", "F - M"):
        out |= ratio(out, a, a.replace("-", "/"))
    out |= ratio(out, "age", "age ratio")
    both = r.wald_test(np.eye(5)[1:3], scalar=True)
    for name, k in (("sex", "F - M"), ("age", "age")):
        out[f"type III chi-square {name}"] = out[f"{k} chi-square"]
        out[f"type III p {name}"] = out[f"{k} p"]
    out["type III chi-square treatment"] = float(both.statistic)
    out["type III p treatment"] = float(both.pvalue)
    return keep("logistic_neuralgia", out)


def ordered(y: Any, order: list[Any], x: pd.DataFrame) -> tuple[Any, Any]:
    kind = pd.CategoricalDtype(order, ordered=True)
    model = OrderedModel(y.astype(kind), x.astype(float), distr="logit")
    r = model.fit(method="bfgs", disp=0, gtol=1e-9, maxiter=500)
    return r, model.transform_threshold_params(r.params)[1:-1]


def logistic_cheese(d: Any) -> Found:
    d = one_by_one(d)
    x = pd.DataFrame({k: d.additive == k for k in (1, 2, 3)})
    r, cuts = ordered(d.taste, sorted(d.taste.unique()), x)
    out = {f"additive {k}": -r.params[k] for k in (1, 2, 3)}
    out |= {f"intercept {k}": v for k, v in enumerate(cuts, 1)}
    return keep("logistic_cheese", out, {"-2 log likelihood": -2 * r.llf})


def genmod_icecream(d: Any) -> Found:
    d = one_by_one(d)
    x = pd.DataFrame({k: d.brand == k for k in ("ice1", "ice2")})
    r, cuts = ordered(d.taste, ["vb", "b", "m", "g", "vg"], x)
    one, two = r.params["ice1"], r.params["ice2"]
    out = {f"intercept {k}": -v for k, v in enumerate(reversed(cuts), 1)}
    out |= {
        "ice1 - ice3": one,
        "ice2 - ice3": two,
        "ice1 / ice3": np.exp(one),
        "ice2 / ice3": np.exp(two),
        "ice1 / ice2": np.exp(one - two),
    }
    return keep("genmod_icecream", out)


def logistic_pairs(d: Any) -> Found:
    m = ConditionalLogit(d.outcome, d[["gall"]].astype(float), groups=d.pair)
    r = m.fit(method="newton")
    r = m.fit(start_params=r.params, method="newton")  # fit() ignores tolerances
    low, high = np.squeeze(r.conf_int())
    b, se, p = (float(np.squeeze(x)) for x in (r.params, r.bse, r.pvalues))
    out = {
        "gall": b,
        "gall se": se,
        "gall wald chi-square": (b / se) ** 2,
        "gall wald p": p,
        "gall low": low,
        "gall high": high,
    }
    out |= {
        **ratio(out, "gall", "gall ratio"),
    }
    chi = 2 * (r.llf - m.loglike(np.zeros(1)))
    out["likelihood ratio chi-square"] = chi
    out["likelihood ratio p"] = float(stats.chi2.sf(chi, 1))
    wide = d.pivot(index="pair", columns="outcome", values="gall")
    up, down = int((wide[1] > wide[0]).sum()), int((wide[1] < wide[0]).sum())
    exact = stats.binomtest(up, up + down)
    ends = exact.proportion_ci()
    return keep("logistic_pairs", out) | {
        "scipy": {
            "exact p": float(exact.pvalue),
            "exact ratio low": float(ends.low / (1 - ends.low)),
            "exact ratio high": float(ends.high / (1 - ends.high)),
        }
    }


def logistic_roc(d: Any) -> Found:
    areas, out = {}, {}
    bad, good = d[d.outcome == 1], d[d.outcome == 0]
    for name in ("albumin", "protein", "score"):
        u = stats.mannwhitneyu(bad[name], good[name]).statistic
        areas[f"{name} area"] = float(u / (len(bad) * len(good)))
    for name in ("albumin", "protein"):
        areas[f"{name} - score"] = areas[f"{name} area"] - areas["score area"]
        r = logit(f"well ~ {name}", d.assign(well=1 - d.outcome))
        out |= lines(r, {name: f"{name} slope"})
    return keep("logistic_roc", out) | {"scipy": areas}


def glm(formula: str, d: Any, family: Any, **more: Any) -> Any:
    return smf.glm(formula, d, family=family, **more).fit(tol=1e-13, maxiter=200)


def genmod_insurance(d: Any) -> Found:
    r = glm(
        "claims ~ C(car, Treatment('small')) + C(age, Treatment(2))",
        d, sm.families.Poisson(), offset=np.log(d.policies),
    )  # fmt: skip
    names = {
        "Intercept": "intercept",
        "C(car, Treatment('small'))[T.large]": "large - small",
        "C(car, Treatment('small'))[T.medium]": "medium - small",
        "C(age, Treatment(2))[T.1]": "age 1 - 2",
    }
    more = {"log likelihood": r.llf, "AIC": r.aic}
    return keep("genmod_insurance", lines(r, names), more)


def genmod_drug(d: Any) -> Found:
    y = d.assign(none=d.n - d.events)
    r = glm("events + none ~ x + C(drug, Treatment('E'))", y, sm.families.Binomial())
    names = {f"C(drug, Treatment('E'))[T.{g}]": f"{g} - E" for g in "ABCD"}
    out = lines(r, {"Intercept": "intercept", "x": "x"} | names)
    out = {k: v for k, v in out.items() if k.split()[-1] not in ("low", "high")}
    return keep("genmod_drug", out, {"log likelihood of the counts": r.llf})


def polyps(example: str, r: Any, d: Any, more: dict[str, float]) -> Found:
    names = {
        "Intercept": "intercept",
        "C(treatment, Treatment('placebo'))[T.drug]": "drug - placebo",
        "age": "age",
    }
    out, pad = lines(r, names), [0] * (len(r.params) - 3)
    for name, x in (("drug", 1), ("placebo", 0)):
        out |= line(r, [1, x, d.age.mean(), *pad], f"{name} mean of the log")
    return keep(example, out, more)


POLYPS = "polyps ~ C(treatment, Treatment('placebo')) + age"


def camis_polyps_poisson(d: Any) -> Found:
    return polyps("camis_polyps_poisson", glm(POLYPS, d, sm.families.Poisson()), d, {})


def camis_polyps_negative_binomial(d: Any) -> Found:
    r = smf.negativebinomial(POLYPS, d).fit(
        disp=0, method="bfgs", gtol=1e-9, maxiter=1000
    )
    more = {"dispersion": r.params["alpha"]}
    return polyps("camis_polyps_negative_binomial", r, d, more)
