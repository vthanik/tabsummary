"""The tables of the CDISC pilot study with pandas, scipy and statsmodels."""

from __future__ import annotations

from typing import Any

import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

Found = dict[str, dict[str, float]]
ARMS = ("placebo", "low", "high")
SIZE = {"placebo": 86, "low": 84, "high": 84}
FISHER = "scipy has the exact test of Fisher only for two groups and two answers"
NOT_AVAILABLE = {
    "pilot_adas_mmrm": {
        "*": "statsmodels has no model of repeated visits with an unstructured "
        "covariance and these degrees of freedom"
    },
    "pilot_cibic_cmh": {
        "*: p": "statsmodels has this test only for two groups and two answers"
    },
    "pilot_disposition": {"*: p": FISHER},
    "pilot_lab_ranges": {"*": FISHER},
}


def numbers(x: Any, name: str) -> dict[str, float]:
    return {
        f"{name} {k}": float(x.agg(how))
        for k, how in (
            ("n", "count"), ("mean", "mean"), ("sd", "std"), ("median", "median"),
            ("min", "min"), ("max", "max"),
        )
    }  # fmt: skip


def pilot_disposition(d: Any) -> Found:
    out = {}
    for name, x in {
        "Efficacy": d.EFFFL == "Y",
        "Complete Week 24": d.COMP24FL == "Y",
        "Adverse Event": d.DCREASCD == "Adverse Event",
        "Lack of Efficacy": d.DCREASCD == "Lack of Efficacy",
    }.items():
        for arm in ARMS:
            out[f"{name}: {arm} percent"] = 100 * float(x[d.arm == arm].mean())
        out[f"{name}: total percent"] = 100 * float(x.mean())
    return {"pandas": out}


MEASURED = {
    "Age (y)": "AGE", "MMSE": "MMSETOT", "Duration of disease": "DURDIS",
    "Years of education": "EDUCLVL", "Baseline weight(kg)": "WEIGHTBL",
    "Baseline height(cm)": "HEIGHTBL", "Baseline BMI": "BMIBL",
}  # fmt: skip
GROUPED = {
    ("Age (y)", "AGEGR1"): {
        "<65": "<65 yrs", "65-80": "65-80 yrs", ">80": ">80 yrs"
    },
    ("Sex", "SEX"): {"M": "Male", "F": "Female"},
    ("Race (Origin)", "race"): {
        "Caucasian": "Caucasian", "African": "African Descent",
        "Hispanic": "Hispanic", "Other": "Other",
    },
    ("Duration of disease", "DURDSGR1"): {
        "<12": "<12 months", ">=12": ">=12 months"
    },
    ("Baseline BMI", "BMIBLGR1"): {"<25": "<25", "25-<30": "25-<30", ">=30": ">=30"},
}  # fmt: skip


def pilot_demographics(d: Any) -> Found:
    parts = {a: d[d.arm == a] for a in ARMS} | {"total": d}
    own: dict[str, float] = {}
    tests = {}
    for name, column in MEASURED.items():
        for arm, g in parts.items():
            own |= numbers(g[column], f"{name}: {arm}")
        x = [parts[a][column].dropna() for a in ARMS]
        tests[f"{name}: p"] = float(stats.f_oneway(*x).pvalue)
    for (name, column), levels in GROUPED.items():
        p = stats.chi2_contingency(pd.crosstab(d[column], d.arm), correction=False)
        one = f" {next(iter(levels.values()))}" if name in MEASURED else ""
        tests[f"{name}{one}: p"] = float(p.pvalue)
        for arm, g in parts.items():
            share = 100 * g[column].value_counts(normalize=True)
            for level, label in levels.items():
                if label != "Other" or arm == "high":
                    own[f"{name} {label}: {arm} percent"] = float(share[level])
    return {"pandas": own, "scipy": tests}


def covariance_analysis(
    d: Any, y: str, name: str, base: str = " + BASE"
) -> dict[str, float]:
    out = {}
    for first, others in (("placebo", ("low", "high")), ("low", ("high",))):
        m = smf.ols(f"{y} ~ C(arm, Treatment('{first}')) + C(SITEGR1){base}", d).fit()
        for arm in others:
            row, pair = f"C(arm, Treatment('{first}'))[T.{arm}]", f"{arm} - {first}"
            low, high = m.conf_int().loc[row]
            out |= {
                f"{name}: {pair}": m.params[row], f"{name}: {pair} se": m.bse[row],
                f"{name}: {pair} p": m.pvalues[row],
                f"{name}: {pair} low": low, f"{name}: {pair} high": high,
            }  # fmt: skip
    m = smf.ols(f"{y} ~ dose + C(SITEGR1){base}", d).fit()
    return out | {f"{name}: dose p": m.pvalues["dose"]}


def blocks(d: Any, name: str, **columns: str) -> dict[str, float]:
    out = {}
    for block, column in columns.items():
        for arm, x in d.groupby("arm")[column]:
            out |= numbers(x, f"{name} {block}: {arm}")
    return out


def pilot_adas(d: Any) -> Found:
    last = d[d.AVISITN == 24]
    own: dict[str, float] = {}
    models: dict[str, float] = {}
    for name, x in {
        "week 8": d[d.AVISITN == 8],
        "week 16": d[d.AVISITN == 16],
        "week 24": last,
        "completers": last[(last.COMP24FL == "Y") & (last.carried == 0)],
        "men": last[last.SEX == "M"],
        "women": last[last.SEX == "F"],
    }.items():
        own |= blocks(x, name, baseline="BASE", value="AVAL", change="CHG")
        models |= covariance_analysis(x, "CHG", name)
    return {"pandas": own, "statsmodels": models}


def pilot_cibic(d: Any) -> Found:
    own: dict[str, float] = {}
    models: dict[str, float] = {}
    for week in (8, 16, 24):
        x = d[week == d.AVISITN]
        own |= blocks(x, f"week {week}", value="AVAL")
        models |= covariance_analysis(x, "AVAL", f"week {week}", base="")
    return {"pandas": own, "statsmodels": models}


def pilot_npix(d: Any) -> Found:
    first = d[d.AVISITN == 0].rename(columns={"AVAL": "BASE"})
    who = ["USUBJID", "arm", "dose", "SITEGR1"]
    after = d[d.AVISITN > 0].groupby(who, as_index=False).AVAL.mean()
    x = after.merge(first[["USUBJID", "BASE"]])
    own = blocks(first, "npi-x", baseline="BASE") | blocks(x, "npi-x", value="AVAL")
    return {"pandas": own, "statsmodels": covariance_analysis(x, "AVAL", "npi-x")}


def pilot_cibic_cmh(d: Any) -> Found:
    words = {
        2: "Moderate improvement", 3: "Minimal improvement", 4: "No Change",
        5: "Minimal worsening", 6: "Moderate worsening",
    }  # fmt: skip
    share = 100 * d.groupby(["AVISITN", "arm"]).AVAL.value_counts(normalize=True)
    return {
        "pandas": {
            f"week {week:.0f} {words[v]}: {arm} percent": float(x)
            for (week, arm, v), x in share.items()
        }
    }


def pilot_adverse_events(d: Any) -> Found:
    own, tests = {}, {}
    d = d.assign(
        any="class ANY BODY SYSTEM",
        system="class " + d.AEBODSYS.str[:40],
        term="term " + d.AEDECOD.str[:38],
    )
    for start, x in (("", d), ("serious ", d[d.AESER == "Y"])):
        for column in ("any", "system", "term"):
            count = x.groupby([column, "arm"]).USUBJID.nunique().unstack()
            count = count.reindex(columns=ARMS).fillna(0)
            for name, k in count.iterrows():
                for arm in ARMS:
                    if k[arm]:
                        own[f"{start}{name}: {arm} percent"] = 100 * k[arm] / SIZE[arm]
                for arm in ("low", "high"):
                    if k[arm] or k["placebo"]:
                        t = [[k[a], SIZE[a] - k[a]] for a in (arm, "placebo")]
                        p = float(stats.fisher_exact(t).pvalue)
                        tests[f"{start}{name}: {arm} p"] = p
    return {"pandas": own, "scipy": tests}
