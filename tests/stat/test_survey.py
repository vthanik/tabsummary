"""Survey weights. Values: validation/expected/survey.csv, from SAS and R."""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest

from tabular_summary._errors import InputError
from tabular_summary.stat import survey as sv

ROOT = Path(__file__).parents[2] / "validation"
LEVELS = (0.95, 0.9)


def _expected() -> dict[str, dict[str, tuple[float, float]]]:
    out: dict[str, dict[str, tuple[float, float]]] = defaultdict(dict)
    with (ROOT / "expected/survey.csv").open() as f:
        for r in csv.DictReader(f):
            out[r["test"]][r["element"]] = float(r["value"]), float(r["tolerance"])
    return out


EXPECTED = _expected()


def data(name: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / f"data/survey_{name}.csv")


def every(test: str, ours: dict[str, float | None]) -> None:
    """All values of the source, not only those that we thought of."""
    assert set(ours) == set(EXPECTED[test])
    for element, value in ours.items():
        expected, tolerance = EXPECTED[test][element]
        assert value == pytest.approx(expected, abs=tolerance, rel=1e-13), element


SCHOOLS = {
    "apistrat": ("apistrat", "stype", None, None),
    "apistrat fpc": ("apistrat", "stype", None, "fpc"),
    "apiclus1": ("apiclus1", None, "dnum", None),
    "apiclus1 fpc": ("apiclus1", None, "dnum", "fpc"),
    "apiclus2 fpc": ("apiclus2", None, "dnum", "fpc1"),
}


def schools(name: str, **more: Any) -> tuple[pd.DataFrame, sv.SurveyDesign]:
    file, strata, clusters, total = SCHOOLS[name]
    d = data(file)
    return d, sv.survey_design(
        d["pw"],
        strata=None if strata is None else d[strata],
        clusters=None if clusters is None else d[clusters],
        total=None if total is None else d[total],
        **more,
    )


def nhanes(**more: Any) -> tuple[pd.DataFrame, sv.SurveyDesign]:
    d = data("nhanes")
    return d, sv.survey_design(d["wt"], d["stratum"], d["psu"], **more)


# ---- against R


def _numbers(x: Any, design: sv.SurveyDesign, where: Any) -> dict[str, float | None]:
    m, s = (f(x, design, where=where) for f in (sv.survey_mean, sv.survey_total))
    out: dict[str, float | None] = {
        "mean": m.estimate, "se": m.std_error, "total": s.estimate,
        "total se": s.std_error, "sd": sv.survey_sd(x, design, where), "df": m.df,
    }  # fmt: skip
    for level in LEVELS:
        m, s = (
            f(x, design, where=where, confidence=level)
            for f in (sv.survey_mean, sv.survey_total)
        )
        out |= {f"low {level}": m.conf_low, f"high {level}": m.conf_high}
        out |= {f"total low {level}": s.conf_low, f"total high {level}": s.conf_high}
        for method in ("step", "interpolated"):
            for p in (0.25, 0.5, 0.75):
                q = sv.survey_quantile(x, design, p, where, method, level)
                key = f"{method} {p}"
                out |= {f"{key} low {level}": q.conf_low}
                out |= {f"{key} high {level}": q.conf_high}
                out |= {f"{key} value": q.estimate}
                if level == 0.95:
                    out |= {f"{key} se": q.std_error}
    return out


@pytest.mark.parametrize("name", SCHOOLS)
def test_numbers(name: str) -> None:
    d, design = schools(name)
    every(f"numbers {name}", _numbers(d["api00"], design, None))
    column, value = ("awards", "Yes") if "strat" in name else ("stype", "E")
    inside = d[column] == value
    every(f"numbers {name} {value}", _numbers(d["api00"], design, inside))


def test_quantile_between_values() -> None:
    d, design = schools("apistrat")
    x = d["api00"] + np.arange(1, len(d) + 1) / 1e4
    every(
        "quantile single",
        {f"{p:g}": sv.survey_quantile(x, design, p).estimate
         for p in (0.1, 0.25, 0.5, 0.9)},
    )  # fmt: skip


def _share(event: Any, design: sv.SurveyDesign, where: Any = None) -> dict[str, Any]:
    a = sv.survey_proportion(event, design, where)
    out: dict[str, Any] = {"share": a.estimate, "se": a.std_error}
    for level in LEVELS:
        for method in ("wald", "logit", "exact", "wilson"):
            a = sv.survey_proportion(event, design, where, method, level)
            out[f"{method} low {level}"] = a.conf_low
            out[f"{method} high {level}"] = a.conf_high
    return out


@pytest.mark.parametrize("name", ["apistrat", "apistrat fpc", "apiclus1"])
def test_share(name: str) -> None:
    d, design = schools(name)
    every(f"share {name}", _share(d["awards"] == "Yes", design))


def test_share_of_a_subgroup() -> None:
    d, design = schools("apiclus1")
    every("share apiclus1 E", _share(d["awards"] == "Yes", design, d["stype"] == "E"))


def test_share_of_nhanes() -> None:
    d, stay = nhanes(missing="stay")
    every("share nhanes", _share(d["high_chol"], stay))
    every("share nhanes race 2", _share(d["high_chol"], stay, d["race"] == 2))
    d, out = nhanes()
    every("share nhanes left out", _share(d["high_chol"], out))


@pytest.mark.parametrize("name", SCHOOLS)
def test_two_groups(name: str) -> None:
    d, design = schools(name)
    df = sv.survey_mean(d["api00"], design).df
    assert df is not None
    one, two = (schools(name, df=df - k)[1] for k in (1, 2))
    x, group, wide = d["api00"], d["awards"], d["sch_wide"] == "Yes"
    a = sv.survey_t_test(x, group, design, reference="No")
    share = sv.survey_risk_difference(wide, group, design, reference="No")
    rank = sv.survey_rank_test(x, group, design)
    out = {
        "difference": a.estimate, "se": a.std_error, "t": a.statistic, "p": a.p_value,
        "p, one df less": sv.survey_t_test(x, group, one, "No").p_value,
        "share difference": share.estimate, "share difference se": share.std_error,
        # The order of the names: "No" minus "Yes".
        "rank difference": -(rank.estimate or 0), "rank t": -(rank.statistic or 0),
        "rank p, one df less": sv.survey_rank_test(x, group, one).p_value,
        "anova F": sv.survey_anova(x, d["stype"], design).statistic,
        "anova p, two df less": sv.survey_anova(x, d["stype"], two).p_value,
        "kruskal F": sv.survey_rank_test(x, d["stype"], design).statistic,
        "kruskal p, two df less": sv.survey_rank_test(x, d["stype"], two).p_value,
    }  # fmt: skip
    for level in LEVELS:
        a = sv.survey_t_test(x, group, design, "No", confidence=level)
        out |= {f"low {level}": a.conf_low, f"high {level}": a.conf_high}
    every(f"two groups {name}", out)


def test_rank_test_of_the_r_package_itself() -> None:
    d, one = schools("apiclus1", df=13)
    two = schools("apiclus1", df=12)[1]
    a = sv.survey_rank_test(d["api00"], d["awards"], one)
    b = sv.survey_rank_test(d["api00"], d["stype"], two)
    s, design = schools("apistrat", df=196)
    c = sv.survey_rank_test(
        s["api00"] + np.arange(1, len(s) + 1) / 1e4, s["awards"], design
    )
    every(
        "svyranktest",
        {
            "apiclus1 t": -(a.statistic or 0), "apiclus1 p": a.p_value,
            "apiclus1 three F": b.statistic, "apiclus1 three p": b.p_value,
            "single t": -(c.statistic or 0), "single p": c.p_value,
        },
    )  # fmt: skip


def _chi(rows: Any, columns: Any, design: sv.SurveyDesign) -> dict[str, Any]:
    a = sv.survey_chi_square(rows, columns, design)
    b = sv.survey_chi_square(rows, columns, design, method="second order")
    return {
        "pearson": a.more["pearson"], "correction": a.more["design_correction"],
        "chi-square": a.more["chi_square"], "chi-square p": a.more["chi_square_p"],
        "F": a.statistic, "p": a.p_value, "second F": b.statistic, "second df": b.df,
        "second df2": b.df2, "second p": b.p_value,
    }  # fmt: skip


@pytest.mark.parametrize("name", SCHOOLS)
def test_chi_square(name: str) -> None:
    d, design = schools(name)
    every(f"chi {name} awards", _chi(d["stype"], d["awards"], design))
    every(f"chi {name} wide", _chi(d["sch_wide"], d["awards"], design))


def test_chi_square_of_nhanes() -> None:
    d, design = nhanes()
    every("chi nhanes", _chi(d["race"], d["high_chol"], design))


# ---- against the printed numbers of SAS


def _row(a: Any, name: str = "") -> dict[str, Any]:
    values = a.estimate, a.std_error, a.conf_low, a.conf_high
    return {
        f"{name} {k}".strip(): v
        for k, v in zip(("mean", "se", "low", "high"), values, strict=True)
    }


def test_sas_simple_sample() -> None:
    d = data("icecream")
    design = sv.survey_design([1] * len(d), total=4000)
    less = d["spending"] < 10
    every(
        "ice cream simple",
        _row(sv.survey_mean(d["spending"], design))
        | _row(sv.survey_proportion(less, design), "less"),
    )


def test_sas_strata_and_clusters() -> None:
    d = data("icecream")
    design = sv.survey_design(d["weight"], d["grade"], total=d["total"])
    less = d["spending"] < 10
    every(
        "ice cream strata",
        _row(sv.survey_mean(d["spending"], design))
        | _row(sv.survey_proportion(less, design), "less")
        | _row(sv.survey_proportion(~less, design), "more"),
    )
    d = data("icecream_groups")
    design = sv.survey_design(d["weight"], d["grade"], d["study_group"], d["total"])
    every(
        "ice cream clusters",
        _row(sv.survey_mean(d["spending"], design))
        | _row(sv.survey_proportion(d["spending"] < 10, design), "less"),
    )


def _with_total(x: Any, design: sv.SurveyDesign, where: Any = None) -> dict[str, Any]:
    m, s = (f(x, design, where) for f in (sv.survey_mean, sv.survey_total))
    return {
        "mean": m.estimate, "se": m.std_error, "total": s.estimate,
        "total se": s.std_error,
    }  # fmt: skip


def test_sas_missing_values_that_stay() -> None:
    d = data("icecream_missing")
    design = sv.survey_design(d["weight"], d["grade"], total=d["total"], missing="stay")
    every("ice cream missing", _with_total(d["spending"], design))
    out = sv.survey_design(d["weight"], d["grade"], total=d["total"])
    a = sv.survey_mean(d["spending"], out)
    stay = sv.survey_mean(d["spending"], design)
    assert a.estimate == stay.estimate
    # "slightly higher" with NOMCAR, says the manual.
    assert a.std_error is not None and stay.std_error is not None
    assert a.std_error < stay.std_error
    assert (a.df, stay.df) == (33 - 3, 40 - 3)


def test_sas_subgroups_that_are_strata() -> None:
    d = data("icecream_gender")
    design = sv.survey_design(d["weight"], d["grade"], total=d["total"])
    x, grade = d["spending"], d["grade"]
    out: dict[str, Any] = {}
    for g in (7, 8, 9):
        out |= _row(sv.survey_mean(x, design, grade == g), str(g))
    for sex in ("F", "M"):
        inside = (grade == 8) & (d["gender"] == sex)
        out |= _row(sv.survey_mean(x, design, inside), f"8 {sex}")
    for a, b in ((7, 8), (7, 9), (8, 9)):
        t = sv.survey_t_test(x, grade.where(grade.isin([a, b])), design, reference=b)
        out |= {f"{a} {b} difference": t.estimate, f"{a} {b} se": t.std_error}
    every("ice cream grades", out)


def test_sas_subgroups_of_companies() -> None:
    d = data("companies")
    design = sv.survey_design(d["weight"], total=800)
    out: dict[str, Any] = {}
    for one in ["all", *sorted(set(d["type"]))]:
        inside = None if one == "all" else d["type"] == one
        found = _with_total(d["asset"], design, inside)
        out |= {f"{one} {k}": v for k, v in found.items()}
    every("companies", out)


def test_sas_design_correction_from_its_printed_table() -> None:
    """The survey itself is not printed, but its percents and their errors are."""
    d = data("satisfaction_printed").set_index(["school", "response"])
    share, error = d["percent"] / 100, d["std_error"].fillna(0) / 100
    schools_ = ["Middle School", "High School"]
    answers = [a for a in d.loc["Total"].index if a != "Total"]
    p = share.unstack().loc[schools_, answers].to_numpy()

    def part(rows: list[str], columns: list[str]) -> float:
        at = [(r, c) for r in rows for c in columns]
        return float(sum(error[i] ** 2 / share[i] for i in at))

    k, n = 4, 1850
    whole = part(schools_, answers) - part(schools_, ["Total"])
    whole = (whole - part(["Total"], answers)) * (n - 1) / k
    tolerance = EXPECTED["satisfaction"]["correction"][1] + 5e-4
    assert whole == pytest.approx(
        EXPECTED["satisfaction"]["correction"][0], abs=tolerance
    )
    # The same from our function: a covariance with these errors on its diagonal.
    z = _covariance_of(error.unstack(), schools_, answers)
    assert sv._first_order(p, z, n) == pytest.approx(whole, rel=1e-4)
    expected = np.outer(p.sum(1), p.sum(0))
    pearson = n * ((p - expected) ** 2 / expected).sum()
    assert pearson == pytest.approx(EXPECTED["satisfaction"]["pearson"][0], abs=2e-3)


def _covariance_of(error: Any, rows: list[str], columns: list[str]) -> Any:
    """Any covariance with the right errors for the cells, rows and columns."""
    r, c = len(rows), len(columns)
    out = np.zeros((r * c, r * c))
    for i, a in enumerate(rows):
        for j, b in enumerate(columns):
            out[i * c + j, i * c + j] = error.loc[a, b] ** 2
    for i, a in enumerate(rows):  # what is missing for the row sums
        here = [i * c + j for j in range(c)]
        rest = error.loc[a, "Total"] ** 2 - out[np.ix_(here, here)].sum()
        out[here[0], here[1]] += rest / 2
        out[here[1], here[0]] += rest / 2
    for j, b in enumerate(columns):
        here = [i * c + j for i in range(r)]
        rest = error.loc["Total", b] ** 2 - out[np.ix_(here, here)].sum()
        out[here[0], here[1]] += rest / 2
        out[here[1], here[0]] += rest / 2
    return out


# ---- how it behaves


def test_first_minus_second() -> None:
    d, design = schools("apiclus1")
    for f, x in (
        (sv.survey_t_test, d["api00"]),
        (sv.survey_risk_difference, d["sch_wide"] == "Yes"),
    ):
        a = f(x, d["awards"], design, reference="No")
        b = f(x, d["awards"], design, reference="Yes")
        assert a.estimate == pytest.approx(-(b.estimate or 0))
        assert a.conf_low == pytest.approx(-(b.conf_high or 0))
        assert a.p_value == pytest.approx(b.p_value)
    yes = d["awards"] == "Yes"
    mean = [sv.survey_mean(d["api00"], design, w).estimate or 0 for w in (yes, ~yes)]
    a = sv.survey_t_test(d["api00"], d["awards"], design, reference="No")
    assert a.estimate == pytest.approx(mean[0] - mean[1])


def test_a_number_that_comes_again_in_another_stratum_is_another_cluster() -> None:
    d, design = nhanes()
    own = d["stratum"].astype(str) + "/" + d["psu"].astype(str)
    other = sv.survey_design(d["wt"], d["stratum"], own)
    a, b = (sv.survey_mean(d["race"], one) for one in (design, other))
    assert (a.std_error, a.df) == (b.std_error, b.df)
    assert a.df == 16


def test_all_rows_stay_for_a_subgroup() -> None:
    d, design = schools("apiclus1")
    inside = d["stype"] == "E"
    cut = d[inside]
    small = sv.survey_design(cut["pw"], clusters=cut["dnum"])
    a = sv.survey_mean(d["meals"], design, where=d["meals"] > 60)
    few = d[d["meals"] > 60]
    b = sv.survey_mean(few["meals"], sv.survey_design(few["pw"], clusters=few["dnum"]))
    assert a.estimate == b.estimate
    assert a.std_error != pytest.approx(b.std_error, rel=1e-4)
    assert a.df == 14 and b.df is not None and b.df < 14
    assert len(small) == inside.sum()


def test_rows_without_a_weight_are_left_out() -> None:
    d, design = schools("apiclus1")
    more = pd.concat([d, d.head(3).assign(pw=[0, np.nan, 0], api00=9999)])
    other = sv.survey_design(more["pw"], clusters=more["dnum"])
    assert sv.survey_mean(more["api00"], other) == sv.survey_mean(d["api00"], design)


def test_one_cluster_in_a_stratum() -> None:
    w, x = [1.0] * 5, [1, 2, 3, 5, 9]
    strata, clusters = ["a", "a", "a", "b", "b"], [1, 2, 3, 1, 1]
    design = sv.survey_design(w, strata, clusters, one_cluster="zero")
    assert (sv.survey_mean(x, design).std_error or 0) > 0
    with pytest.raises(InputError, match="Stratum 'b' has only one cluster"):
        sv.survey_mean(x, sv.survey_design(w, strata, clusters))
    # The whole stratum was drawn: nothing is unknown.
    total = sv.survey_design(w, strata, clusters, total=[9, 9, 9, 1, 1])
    assert (sv.survey_mean(x, total).std_error or 0) > 0


@pytest.mark.parametrize(
    "x", [[], [3.0], [2.0] * 6, [None] * 6, [0] * 6, [1] * 6, [1, 0, 1, 0, 1, 1]]
)
def test_never_a_crash(x: list[Any]) -> None:
    design = sv.survey_design([1.5] * len(x))
    group = (["a", "b"] * 3)[: len(x)]
    for a in (
        sv.survey_mean(x, design), sv.survey_total(x, design),
        sv.survey_quantile(x, design), sv.survey_quantile(x, design, method="step"),
        sv.survey_rank_test(x, group, design), sv.survey_anova(x, group, design),
        sv.survey_chi_square(x, group, design),
        sv.survey_chi_square(x, group, design, method="second order"),
    ):  # fmt: skip
        assert a.p_value is None or math.isnan(a.p_value) or 0 <= a.p_value <= 1
    assert math.isnan(sv.survey_sd(x, design)) or sv.survey_sd(x, design) >= 0
    if len(x) == 6:
        sv.survey_t_test(x, group, design, reference="a")
    if set(x) <= {0, 1, None}:
        for method in ("wald", "logit", "exact", "wilson"):
            sv.survey_proportion(x, design, method=method)


def test_nobody_has_it() -> None:
    d, design = schools("apiclus1")
    a = sv.survey_proportion([0] * len(d), design, method="logit")
    assert a.estimate == 0 and math.isnan(a.conf_low or 0)
    assert a.note == "None of the subjects have it, so the interval is not estimable."


@pytest.mark.parametrize("make", [pd.Series, pl.Series, list, np.asarray])
def test_all_kinds_of_columns(make: Any) -> None:
    d, design = schools("apiclus1")
    other = sv.survey_design(make(d["pw"].tolist()), clusters=make(d["dnum"].tolist()))
    inside = make((d["stype"] == "E").tolist())
    a = sv.survey_mean(make(d["api00"].tolist()), other, where=inside)
    assert a == sv.survey_mean(d["api00"], design, where=d["stype"] == "E")


@pytest.mark.parametrize(
    ("call", "text"),
    [
        (lambda: sv.survey_design([1, -1]), "0 or more"),
        (lambda: sv.survey_design([1, 1], ["a"]), "strata has 1 rows"),
        (lambda: sv.survey_design([1, 1], ["a", None]), "no value in 1 rows"),
        (lambda: sv.survey_design([1, 1], total=1), "less than the 2 clusters"),
        (lambda: sv.survey_design([1, 1], total=[5, 6]), "one number for each"),
        (lambda: sv.survey_design([1, 1], missing="no"), "missing= must be one of"),
        (lambda: sv.survey_design([1, 1], df=0), "above 0"),
        (lambda: sv.survey_mean([1, 2], [1, 1]), "how the sample was drawn"),  # type: ignore[arg-type]
        (lambda: sv.survey_mean([1], sv.survey_design([1, 1])), "x has 1 rows"),
        (lambda: sv.survey_quantile([1, 2], sv.survey_design([1, 1]), 50), "between"),
        (lambda: sv.survey_proportion([1, 2], sv.survey_design([1, 1])), "yes or no"),
        (
            lambda: sv.survey_t_test([1, 2], ["a", "b"], sv.survey_design([1, 1])),
            "reference=",
        ),
    ],
)
def test_errors_say_what_to_write(call: Any, text: str) -> None:
    with pytest.raises(InputError, match=text):
        call()


def test_fast_enough() -> None:
    import time

    n = 100_000
    rng = np.random.default_rng(1)
    design = sv.survey_design(
        rng.uniform(1, 9, n), rng.integers(0, 50, n), rng.integers(0, 40, n)
    )
    x = rng.normal(size=n)
    start = time.perf_counter()
    sv.survey_mean(x, design)
    sv.survey_quantile(x, design)
    sv.survey_chi_square(x > 0, x > 1, design)
    assert time.perf_counter() - start < 2


def test_every_function_is_in_the_catalogue() -> None:
    said = " ".join(e.direct for e in sv.CATALOGUE)
    assert all(f"ts.stat.{name}(" in said for name in sv.__all__ if name[0] == "s")
