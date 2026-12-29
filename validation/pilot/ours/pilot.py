"""The tables of the public CDISC pilot study, with this package."""

from __future__ import annotations

from typing import Any

import numpy as np
from helpers import limits, p

import tabular_summary as ts

ARMS = ("placebo", "low", "high")
SIZE = {"placebo": 86, "low": 84, "high": 84}
FIRST = {"arm": "placebo"}


def by_arm(d: Any, total: bool = True) -> dict[str, Any]:
    return {a: d[d.arm == a] for a in ARMS} | ({"total": d} if total else {})


def percent(k: float, n: float) -> float:
    return 100 * ts.stat.proportion(k, n).estimate


def crossed(d: Any, column: str) -> np.ndarray:
    levels = sorted(d[column].dropna().unique())
    return np.array(
        [[(d[column][d.arm == a] == v).sum() for a in ARMS] for v in levels]
    )


def pilot_disposition(d: Any) -> dict[str, float]:
    s, out = ts.stat, {}
    for name, x in (
        ("Efficacy", d.EFFFL == "Y"),
        ("Complete Week 24", d.COMP24FL == "Y"),
        ("Adverse Event", d.DCREASCD == "Adverse Event"),
        ("Lack of Efficacy", d.DCREASCD == "Lack of Efficacy"),
    ):
        y = d.assign(x=x)
        for arm, g in by_arm(y).items():
            out[f"{name}: {arm} percent"] = percent(g.x.sum(), len(g))
        if name != "Efficacy":
            name = name.replace("Complete ", "Completed ")
            out[f"{name}: p"] = s.fisher(crossed(y, "x")).p_value
    return out


MEASURED = {
    "Age (y)": "AGE",
    "MMSE": "MMSETOT",
    "Duration of disease": "DURDIS",
    "Years of education": "EDUCLVL",
    "Baseline weight(kg)": "WEIGHTBL",
    "Baseline height(cm)": "HEIGHTBL",
    "Baseline BMI": "BMIBL",
}
GROUPED = {
    "Age (y)": ("AGEGR1", {"<65": "<65 yrs", "65-80": "65-80 yrs", ">80": ">80 yrs"}),
    "Sex": ("SEX", {"M": "Male", "F": "Female"}),
    "Race (Origin)": (
        "race",
        {
            "Caucasian": "Caucasian",
            "African": "African Descent",
            "Hispanic": "Hispanic",
            "Other": "Other",
        },
    ),
    "Duration of disease": ("DURDSGR1", {"<12": "<12 months", ">=12": ">=12 months"}),
    "Baseline BMI": ("BMIBLGR1", {"<25": "<25", "25-<30": "25-<30", ">=30": ">=30"}),
}


def pilot_demographics(d: Any) -> dict[str, float]:
    s, out = ts.stat, {}
    for name, column in MEASURED.items():
        x = {a: g[column].dropna() for a, g in by_arm(d).items()}
        for arm, v in x.items():
            out |= {f"{name}: {arm} {k}": f for k, f in numbers(v).items()}
        out[f"{name}: p"] = s.anova({a: x[a] for a in ARMS}).p_value
    for name, (column, levels) in GROUPED.items():
        p = s.chi_square(crossed(d, column)).p_value
        first = next(iter(levels.values()))
        out[f"{name}: p" if column in ("SEX", "race") else f"{name} {first}: p"] = p
        for arm, g in by_arm(d).items():
            x = g[column].dropna()
            for level, label in levels.items():
                # Of a share below 1% the report prints only "<1%".
                if label != "Other" or arm == "high":
                    out[f"{name} {label}: {arm} percent"] = percent(
                        (x == level).sum(), len(x)
                    )
    return out


def numbers(x: Any) -> dict[str, float]:
    s = ts.stat
    return {
        "n": s.n(x), "mean": s.mean(x), "sd": s.sd(x), "median": s.median(x),
        "min": s.smallest(x), "max": s.largest(x),
    }  # fmt: skip


def differences(m: Any, name: str) -> dict[str, float]:
    out = {}
    for a in m.compare_means("arm", reference="placebo"):
        out |= line(a, f"{name}: {a.level} - placebo")
    last = next(a for a in m.compare_means("arm", reference="low") if a.level == "high")
    return out | line(last, f"{name}: high - low")


def line(a: Any, name: str) -> dict[str, float]:
    return {
        name: a.estimate, f"{name} se": a.std_error, f"{name} p": a.p_value,
        **limits(a, name),
    }  # fmt: skip


def covariance_analysis(
    d: Any, y: str, name: str, base: bool = True
) -> dict[str, float]:
    d = d.assign(site=d.SITEGR1.astype(str))
    more = ["site", *(["BASE"] if base else [])]
    m = ts.stat.linear(d[y], d, ["arm", *more], reference=FIRST, means="arm")
    line_up = ts.stat.linear(d[y], d, ["dose", *more])
    dose = next(a for a in line_up.estimates if a.column == "dose")
    return differences(m, name) | {f"{name}: dose p": dose.p_value}


def blocks(d: Any, name: str, **columns: str) -> dict[str, float]:
    return {
        f"{name} {block}: {arm} {k}": v
        for block, column in columns.items()
        for arm, g in by_arm(d, total=False).items()
        for k, v in numbers(g[column]).items()
    }


def pilot_adas(d: Any) -> dict[str, float]:
    out, last = {}, d[d.AVISITN == 24]
    for name, x in (
        ("week 8", d[d.AVISITN == 8]),
        ("week 16", d[d.AVISITN == 16]),
        ("week 24", last),
        ("completers", last[(last.COMP24FL == "Y") & (last.carried == 0)]),
        ("men", last[last.SEX == "M"]),
        ("women", last[last.SEX == "F"]),
    ):
        out |= blocks(x, name, baseline="BASE", value="AVAL", change="CHG")
        out |= covariance_analysis(x, "CHG", name)
    return out


def pilot_cibic(d: Any) -> dict[str, float]:
    out = {}
    for week in (8, 16, 24):
        x, name = d[week == d.AVISITN], f"week {week}"
        out |= blocks(x, name, value="AVAL")
        out |= covariance_analysis(x, "AVAL", name, base=False)
    return out


def pilot_npix(d: Any) -> dict[str, float]:
    who = ["USUBJID", "arm", "dose", "SITEGR1"]
    first = d[d.AVISITN == 0].rename(columns={"AVAL": "BASE"})
    after = d[d.AVISITN > 0].groupby(who).AVAL.mean().reset_index()
    x = after.merge(first[["USUBJID", "BASE"]], on="USUBJID")
    out = blocks(first, "npi-x", baseline="BASE") | blocks(x, "npi-x", value="AVAL")
    return out | covariance_analysis(x, "AVAL", "npi-x")


def pilot_adas_mmrm(d: Any) -> dict[str, float]:
    x = d.assign(site=d.SITEGR1.astype(str), visit=d.AVISITN.astype(int).astype(str))
    m = ts.stat.mmrm(
        x.CHG, x, ["arm", "site", "visit", "arm*visit", "BASE", "BASE*visit"],
        id="USUBJID", time="visit", means="arm",
        reference=FIRST, levels={"visit": ["8", "16", "24"]},
    )  # fmt: skip
    out = {"-2 log likelihood": -2 * m.fit.log_likelihood}
    out |= {"AIC": m.fit.aic, "BIC": m.fit.bic}
    out |= p(m.more["test_of_covariance"], "test of the covariance")
    week = {"8": 1, "16": 2, "24": 3}
    for c in m.covariance:
        out[f"covariance {week[c.time]}{week[c.time2]}"] = c.covariance
    for t in m.tests:
        name = f"type III {{}} {t.column.replace('BASE', 'baseline')}"
        out |= {name.format("df"): t.df, name.format("df2"): t.df2}
        out |= {name.format("F"): t.statistic, name.format("p"): t.p_value}
    rows = [(f"{a.level} mean", a) for a in m.means if not a.at]
    for last in ("low", "high"):
        rows += [
            (f"{a.level} - {last}", a)
            for a in m.compare_means("arm", reference=last)
            if not a.at and ARMS.index(a.level) < ARMS.index(last)
        ]
    for name, a in rows:
        out |= {name: a.estimate, f"{name} se": a.std_error, f"{name} t": a.statistic}
        out |= {f"{name} p": a.p_value, **limits(a, name)}
    return out


WORDS = {
    2: "Moderate improvement",
    3: "Minimal improvement",
    4: "No Change",
    5: "Minimal worsening",
    6: "Moderate worsening",
}


def pilot_cibic_cmh(d: Any) -> dict[str, float]:
    out = {}
    for week in (8, 16, 24):
        x = d[week == d.AVISITN]
        each = [
            [[((g.arm == a) & (v == g.AVAL)).sum() for v in WORDS] for a in ARMS]
            for _, g in x.groupby("SITEGR1")
        ]
        # The report says only "CMH test". Its numbers are the line "Row Mean Scores
        # Differ" of PROC FREQ.
        out[f"week {week}: p"] = ts.stat.cmh(each, kind="row means").p_value
        for arm, g in by_arm(x, total=False).items():
            for v, word in WORDS.items():
                if k := (v == g.AVAL).sum():
                    name = f"week {week} {word}: {arm} percent"
                    out[name] = percent(k, len(g))
    return out


def pilot_adverse_events(d: Any) -> dict[str, float]:
    """The report cuts a long name after 40 letters of a class and 38 of a term."""
    d = d.assign(AEBODSYS=d.AEBODSYS.str[:40], AEDECOD=d.AEDECOD.str[:38])
    out = {}
    for start, x in (("", d), ("serious ", d[d.AESER == "Y"])):
        parts = [("class ANY BODY SYSTEM", x)]
        parts += [(f"class {k}", g) for k, g in x.groupby("AEBODSYS")]
        parts += [(f"term {k}", g) for k, g in x.groupby("AEDECOD")]
        for name, g in parts:
            k = {a: g.USUBJID[g.arm == a].nunique() for a in ARMS}
            for arm in ARMS:
                if k[arm]:
                    out[f"{start}{name}: {arm} percent"] = percent(k[arm], SIZE[arm])
            for arm in ("low", "high"):
                if k[arm] or k["placebo"]:
                    t = ts.stat.fisher(
                        [k[arm], k["placebo"]], [SIZE[arm], SIZE["placebo"]]
                    )
                    out[f"{start}{name}: {arm} p"] = t.p_value
    return out


def pilot_lab_ranges(d: Any) -> dict[str, float]:
    return {
        f"{k}: p": ts.stat.fisher(g[["low", "normal", "high"]].to_numpy()).p_value
        for k, g in d.groupby("test")
    }
