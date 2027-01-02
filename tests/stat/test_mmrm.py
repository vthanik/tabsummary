"""Repeated measures (MMRM) against printed SAS output and R mmrm."""

from __future__ import annotations

import math
import random
import re
import time as clock
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from model_values import FIELDS, SAS, R, by_test, data, mirrored, one, printed, same

from tabsummary._errors import InputError, SummaryError
from tabsummary.stat.linear import linear
from tabsummary.stat.mmrm import COVARIANCES, mmrm

ADAS = data("adas_visits")
MODEL = ["arm*visit", "site", "base*visit"]
WORDS: dict = {
    "id": "id",
    "time": "visit",
    "means": "arm",
    "reference": {"arm": "Placebo", "site": 701},
}


def adas(**words):
    return mmrm(ADAS["change"], ADAS, MODEL, **{**WORDS, **words})


def as_r(fit) -> dict:
    ours = {"minus2": -2 * fit.fit.log_likelihood}
    for d in fit.differences:
        if d.reference != "Placebo":
            continue
        at = f" {d.at[0][1]}" if d.at else ""
        for f in (*FIELDS, "df"):
            ours[f"{d.level} - Placebo{at} {f}"] = getattr(d, f)
    return ours


def test_the_study_as_printed_by_sas() -> None:
    fit = adas()
    ours = {
        "minus2": -2 * fit.fit.log_likelihood,
        "aic": fit.fit.aic,
        "bic": fit.fit.bic,
        "null": fit.more["test_of_covariance"].statistic - 2 * fit.fit.log_likelihood,
        "covariance test": fit.more["test_of_covariance"].statistic,
    }
    ours |= {f"{c.time} {c.time2}": c.covariance for c in fit.covariance}
    for t in fit.tests:
        name = t.column
        ours |= {f"{name} F": t.statistic, f"{name} p": t.p_value, f"{name} df2": t.df2}
    for a, b in (("Placebo", "Low"), ("Placebo", "High"), ("Low", "High")):
        row = one(fit.compare_means("arm", reference=b), a)
        ours[f"{a} {b}"] = row.estimate
        for f in ("std_error", "df", "p_value", "conf_low", "conf_high"):
            ours[f"{a} {b} {f}"] = getattr(row, f)
    for level in ("Placebo", "Low", "High"):
        m = one(fit.means, level)
        ours[f"mean {level}"] = m.estimate
        for f in ("std_error", "df", "conf_low", "conf_high"):
            ours[f"mean {level} {f}"] = getattr(m, f)
    # 0.55625, on the border between two printed values.
    assert ours.pop("Placebo High p_value") == pytest.approx(0.5562, abs=1e-4)
    # The last step of SAS ends 3e-7 above the least value, so the covariances
    # differ in the last digits.
    assert ours.pop("minus2") == pytest.approx(3087.84303515, abs=1e-6)
    for c in fit.covariance:
        name = f"{c.time} {c.time2}"
        assert ours.pop(name) == pytest.approx(SAS["mmrm"][name][0], rel=5e-5)
    printed("mmrm", ours)
    assert len(ours) == 54
    assert fit.fit.subjects == len(set(ADAS["id"]))


@pytest.mark.parametrize("covariance", COVARIANCES)
def test_each_covariance_as_r(covariance: str) -> None:
    fit = adas(covariance=covariance)
    assert fit.tests[-1].column == "base*visit"  # visit:base in R
    ours = as_r(fit) | by_test(fit.tests) | by_test(fit.tests, "df2")
    ours = {k.replace("base:visit", "visit:base"): v for k, v in ours.items()}
    same(f"mmrm {covariance}", ours)
    fit = adas(covariance=covariance, df="satterthwaite")
    same(f"mmrm satterthwaite {covariance}", as_r(fit))


def test_ninety_percent_limits_as_r() -> None:
    same("mmrm 0.9", as_r(adas(confidence=0.90)))


def test_a_covariance_for_each_group_as_r() -> None:
    fit = adas(covariance="heterogeneous toeplitz", group="arm")
    same("mmrm by group", as_r(fit))
    assert {c.group for c in fit.covariance} == {"Placebo", "Low", "High"}
    assert fit.more["covariance_parameters"] == 15


def test_the_joint_test_of_satterthwaite_as_r() -> None:
    fit = adas(df="satterthwaite")
    same(
        "mmrm satterthwaite",
        {"arm df2": fit.tests[0].df2, "arm type3": fit.tests[0].statistic},
        all_of=False,
    )


def test_satterthwaite_writes_the_joint_test_as_sas() -> None:
    """PROC MIXED DDFM=SATTERTHWAITE with ``class arm(ref='1') visit site``, run by us.

    The degrees of freedom depend on the reference: the named one, else the last level.
    """
    at = Path(__file__).parents[2] / "validation/runs/examples/run_models/data.csv"
    d = pd.read_csv(at)
    long = d.melt(["id", "trt", "site", "base", "days"], ["chg8", "chg16", "chg24"])
    long["visit"] = long["variable"].str[3:].astype(int)
    long = long[long["visit"] * 7 <= long["days"] + 28].dropna()
    for name in ("site", "trt"):
        long[name] = long[name].astype(int).astype(str)
    asked = {
        "predictors": ["trt*visit", "base*visit", "site"], "id": "id", "time": "visit",
        "df": "satterthwaite",
    }  # fmt: skip
    want = {
        "trt*visit": (132.721233738465, 0.20209316823012),
        "base*visit": (132.363671485503, 0.251359893),
        "site": (189.118515531269, 0.018825478),
    }
    fit = mmrm(long["value"], long, reference={"trt": "1"}, **asked)
    for t in fit.tests:
        if t.column in want:
            df, p = want[t.column]
            assert t.df2 == pytest.approx(df, rel=1e-7), t.column
            assert t.p_value == pytest.approx(p, rel=1e-7), t.column
    # Without a named reference the arm takes its last level too.
    fit = mmrm(long["value"], long, **asked)
    both = [t.df2 for t in fit.tests if t.column == "trt*visit"]
    assert both == [pytest.approx(133.022695032906, rel=1e-7)]


def test_nine_visits_and_250_subjects_as_r_and_fast() -> None:
    d = data("nine_visits")
    begin = clock.perf_counter()
    fit = mmrm(d["change"], d, MODEL, **(WORDS | {"reference": {"arm": "Placebo"}}))
    assert clock.perf_counter() - begin < 4
    assert fit.fit.subjects == 250
    assert fit.more["covariance_parameters"] == 45
    ours = as_r(fit)
    # R stops a little earlier. Our likelihood is the higher one.
    assert ours["minus2"] <= R["mmrm nine visits"]["minus2"][0] + 1e-9
    same("mmrm nine visits", ours, near_0=1e-4)


def test_the_search_goes_on_to_the_top() -> None:
    # It once stopped a step early here: 0.673490 where SAS 9.4 M9 gives 0.673487.
    folder = Path(__file__).parents[2] / "validation" / "sas" / "examples"
    d = pd.read_csv(folder / "camis_mmrm_kenward_roger" / "data.csv")
    fit = mmrm(
        d["fev1"], d, ["race", "arm", "arm*visit"], means="arm", id="id",
        time="visit", covariance="compound symmetry", df="between-within",
        levels={"arm": ["PBO", "TRT"], "visit": ["VIS1", "VIS2", "VIS3", "VIS4"]},
    )  # fmt: skip
    (all_visits,) = [x for x in fit.differences if not x.at]
    assert all_visits.std_error == pytest.approx(0.67348660163798, rel=5e-7)


def test_between_within() -> None:
    fit = adas(df="between-within", covariance="compound symmetry")
    subjects, rows = len(set(ADAS["id"])), len(ADAS["id"])
    # Between: arm 2, site 10, base 1 and the intercept. The rest is within.
    between = subjects - 14
    within = rows - subjects - (2 + 4 + 2)
    df = {t.column: t.df2 for t in fit.tests}
    assert df == {
        "arm": between,
        "visit": within,
        "arm*visit": within,
        "site": between,
        "base": between,
        "base*visit": within,
    }


def test_between_within_of_an_unstructured_covariance() -> None:
    """SAS: with TYPE=UN every row has the degrees of freedom between the subjects."""
    fit = adas(df="between-within", covariance="unstructured")
    between = len(set(ADAS["id"])) - 14
    assert {t.df2 for t in fit.tests} == {between}
    assert {d.df for d in fit.differences} == {between}


def test_one_visit_is_the_ancova() -> None:
    use = [v == 24 for v in ADAS["visit"]]
    d = {k: [v for v, u in zip(c, use, strict=True) if u] for k, c in ADAS.items()}
    a = mmrm(d["change"], d, ["arm", "site", "base"], **WORDS)
    b = linear(
        d["change"],
        d,
        ["arm", "site", "base"],
        means="arm",
        reference=WORDS["reference"],
    )
    for x, y in zip(a.differences, b.differences, strict=True):
        assert (x.estimate, x.std_error, x.df, x.p_value) == pytest.approx(
            (y.estimate, y.std_error, y.df, y.p_value), rel=1e-6
        )
    # Also with the visit in the model, although it has one level only.
    c = mmrm(d["change"], d, MODEL, **WORDS)
    assert one(c.differences, "High", "Placebo").estimate == pytest.approx(
        one(a.differences, "High", "Placebo").estimate, rel=1e-6
    )


def test_subjects_with_one_visit_still_count() -> None:
    ids = sorted(set(ADAS["id"]))
    few = set(ids[::3])
    seen: set = set()
    use = []
    for i in ADAS["id"]:
        use.append(i not in few or i not in seen)
        seen.add(i)
    d = {k: [v for v, u in zip(c, use, strict=True) if u] for k, c in ADAS.items()}
    fit = mmrm(d["change"], d, MODEL, **WORDS)
    assert fit.fit.subjects == len(ids)
    assert fit.fit.rows_used == sum(use)
    without = [i not in few for i in d["id"]]
    less = {k: [v for v, u in zip(c, without, strict=True) if u] for k, c in d.items()}
    small = mmrm(less["change"], less, MODEL, **WORDS)
    a = one(fit.differences, "High", "Placebo", visit=8)
    b = one(small.differences, "High", "Placebo", visit=8)
    assert a.std_error < b.std_error


def test_the_order_of_the_rows_does_not_matter() -> None:
    order = list(range(len(ADAS["id"])))
    random.Random(3).shuffle(order)
    d = {k: [v[i] for i in order] for k, v in ADAS.items()}
    a, b = adas(), mmrm(d["change"], d, MODEL, **WORDS)
    assert as_r(a) == pytest.approx(as_r(b), rel=1e-7)


def test_the_other_reference_flips_the_signs() -> None:
    a = adas()
    b = adas(reference={"arm": "High", "site": 701})
    mirrored(
        one(a.differences, "High", "Placebo", visit=24),
        one(b.differences, "Placebo", "High", visit=24),
    )
    mirrored(
        one(a.differences, "High", "Placebo"), one(b.differences, "Placebo", "High")
    )


def test_missing_values_take_out_the_visit_not_the_subject() -> None:
    d = {k: list(v) for k, v in ADAS.items()}
    d["change"][0] = None
    fit = mmrm(d["change"], d, MODEL, **WORDS)
    less = {k: v[1:] for k, v in ADAS.items()}
    want = mmrm(less["change"], less, MODEL, **WORDS)
    assert fit.fit.rows_used == fit.fit.rows_read - 1
    assert as_r(fit) == pytest.approx(as_r(want), rel=1e-7)


def test_your_own_contrast_over_visits() -> None:
    fit = adas()
    (row,) = fit.contrast(
        {("High", 24): 1, ("High", 16): 1, ("Placebo", 24): -1, ("Placebo", 16): -1},
        "arm*visit",
    )
    parts = [
        one(fit.differences, "High", "Placebo", visit=v).estimate for v in (16, 24)
    ]
    assert row.estimate == pytest.approx(sum(parts))
    assert 100 < row.df < 250


def test_a_constant_an_empty_cell_and_a_repeated_predictor() -> None:
    d = ADAS | {"same": [2] * len(ADAS["id"]), "double": [2 * b for b in ADAS["base"]]}
    fit = mmrm(
        d["change"],
        d,
        ["arm*visit", "base", "same", "double"],
        **(WORDS | {"reference": {"arm": "Placebo"}}),
    )
    want = mmrm(
        d["change"],
        d,
        ["arm*visit", "base"],
        **(WORDS | {"reference": {"arm": "Placebo"}}),
    )
    a, b = (one(f.differences, "Low", "Placebo", visit=8) for f in (fit, want))
    assert (a.estimate, a.df) == pytest.approx((b.estimate, b.df), rel=1e-6)
    assert "same" in " ".join(fit.notes) and "double" in " ".join(fit.notes)

    use = [
        not (a == "High" and v == 24)
        for a, v in zip(ADAS["arm"], ADAS["visit"], strict=True)
    ]
    d = {k: [v for v, u in zip(c, use, strict=True) if u] for k, c in ADAS.items()}
    fit = mmrm(d["change"], d, ["arm*visit"], **(WORDS | {"reference": None}))
    assert math.isnan(one(fit.means, "High", visit=24).estimate)
    assert math.isnan(one(fit.means, "High").estimate)
    assert one(fit.means, "High", visit=16).std_error > 0
    assert "24" in " ".join(fit.notes)


def small(**words):
    """Six subjects at three visits."""
    rng = np.random.default_rng(5)
    d = {
        "id": [i for i in range(6) for _ in range(3)],
        "week": [1, 2, 3] * 6,
        "arm": [("a", "b")[i % 2] for i in range(6) for _ in range(3)],
        "y": list(rng.normal(size=18).round(3)),
    }
    d |= words.pop("data", {})
    return mmrm(
        d["y"],
        d,
        words.pop("predictors", ["arm", "week"]),
        **{"id": "id", "time": "week", **words},
    )


@pytest.mark.parametrize("place", range(7))
def test_if_it_does_not_converge_the_error_names_the_next_covariance(
    place: int,
) -> None:
    # Every visit of a subject is the same: all correlations are 1.
    y = [float(i * i) for i in range(6) for _ in range(3)]
    after = (*COVARIANCES, None)[place + 1]
    words = f"The next simpler one is covariance='{after}'" if after else "simplest"
    with pytest.raises(SummaryError, match=re.escape(words)):
        small(data={"y": y}, covariance=COVARIANCES[place])


@pytest.mark.parametrize(
    ("arguments", "words"),
    [
        ({"data": {"week": [1, 1, 3] * 6}}, "two rows at 1"),
        ({"covariance": "un"}, "unstructured"),
        ({"df": "kr"}, "kenward-roger"),
        ({"time": "visit"}, "week|variable"),
        ({"id": "subject"}, "subject"),
        (
            {
                "data": {"week": ["Week 1", "Week 2", "Week 10"] * 6},
                "covariance": "ar(1)",
            },
            "order of the visits",
        ),
        ({"data": {"id": [None, *([1] * 17)]}}, "missing"),
        ({"data": {"g": (["x", "y", "x"] * 6)}, "group": "g"}, "two groups"),
    ],
)
def test_errors_say_what_to_change(arguments: dict, words: str) -> None:
    with pytest.raises(InputError, match=words):
        small(**arguments)


def test_visits_that_nobody_has_together() -> None:
    d = {
        "id": list(range(12)),
        "week": [1, 2] * 6,
        "arm": list("aabb") * 3,
        "y": [float(v) for v in range(12)],
    }
    with pytest.raises(SummaryError, match="both 1 and 2"):
        mmrm(d["y"], d, ["arm"], id="id", time="week")


def test_week_10_comes_after_week_2() -> None:
    fit = small(data={"week": ["Week 1", "Week 10", "Week 2"] * 6})
    assert [r.level for r in fit.levels if r.column == "week"] == [
        "Week 1",
        "Week 2",
        "Week 10",
    ]
