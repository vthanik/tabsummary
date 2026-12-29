"""Competing events. Values: validation/expected, from SAS and R.

``competing.csv`` holds what SAS prints in its manual and what R gives,
``sas_run.csv`` what our own run of SAS 9.4 gives.
"""

from __future__ import annotations

import csv
import math
import time as clock
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest

from tabular_summary._errors import InputError
from tabular_summary.stat import competing as cr
from tabular_summary.stat import survival as sv
from tabular_summary.stat._cox import fit_cox

ROOT = Path(__file__).parents[2] / "validation"


def _expected(name: str) -> dict[str, dict[str, tuple[float, float]]]:
    out: dict[str, dict[str, tuple[float, float]]] = defaultdict(dict)
    with (ROOT / f"expected/{name}.csv").open() as f:
        for r in csv.DictReader(f):
            out[r["test"]][r["element"]] = float(r["value"]), float(r["tolerance"])
    return out


EXPECTED = _expected("competing")
SAS_RUN = _expected("sas_run")


def data(name: str) -> dict[str, np.ndarray]:
    a = np.genfromtxt(ROOT / f"data/{name}.csv", delimiter=",", names=True)
    return {k: a[k] for k in a.dtype.names}


BMT, MGUS = data("bmt"), data("mgus")
BMT["quarter"] = np.ceil(BMT["days"] / 91)
BMT["apart"] = BMT["days"] + 0.25 * (BMT["status"] == 2)


def every(
    test: str,
    ours: dict[str, float | None],
    source: dict[str, dict[str, tuple[float, float]]] = EXPECTED,
) -> None:
    """All values of the source, not only those that we thought of."""
    assert set(ours) == set(source[test])
    for element, value in ours.items():
        expected, tolerance = source[test][element]
        assert value == pytest.approx(expected, abs=tolerance, nan_ok=True), element


# ---- Cumulative incidence ----


def test_incidence_as_sas_prints_it() -> None:
    curves = cr.cumulative_incidence(
        BMT["days"] / 365.25, BMT["status"], BMT["disease"].astype(int)
    )
    assert isinstance(curves, dict)
    when = (0.5, 1, 1.5, 2, 4)
    for g, curve in curves.items():
        ours = {}
        for t, a in zip(when, curve.at(when), strict=True):
            values = (a.estimate, a.std_error, a.conf_low, a.conf_high)
            for part, v in zip(("est", "se", "low", "high"), values, strict=True):
                ours[f"{part} {t:g}"] = v
        every(f"cif sas {g}", ours)


@pytest.mark.parametrize(
    ("name", "when"),
    [("apart", (100, 400, 2000)), ("days", (100, 400, 2000)), ("quarter", (1, 5, 20))],
)
def test_incidence_with_and_without_ties(name: str, when: tuple[int, ...]) -> None:
    ours = {}
    for cause in (1, 2):
        curves = cr.cumulative_incidence(
            BMT[name], BMT["status"], BMT["disease"].astype(int), cause=cause
        )
        assert isinstance(curves, dict)
        for g, curve in curves.items():
            for t, a in zip(when, curve.at(when), strict=True):
                ours[f"{g} {cause} est {t}"] = a.estimate
                ours[f"{g} {cause} se {t}"] = a.std_error
    every(f"cif {name}", ours)


@pytest.mark.parametrize("test", sorted(t for t in SAS_RUN if t.startswith("cif ")))
def test_incidence_as_our_run_of_sas_gives_it(test: str) -> None:
    """Quarters: many events of both kinds at one time. The aalen error was
    wrong there until 29 December 2026, by up to 0.0017."""
    _, name, error, cause = test.split()
    curves = cr.cumulative_incidence(
        BMT[name], BMT["status"], BMT["disease"].astype(int), int(cause), error=error
    )
    assert isinstance(curves, dict)
    when = (1, 5, 20) if name == "quarter" else (100, 400, 2000)
    ours: dict[str, float | None] = {}
    for g, curve in curves.items():
        for t, a in zip(when, curve.at(when), strict=True):
            ours[f"{g} est {t}"], ours[f"{g} se {t}"] = a.estimate, a.std_error
            ours[f"{g} low {t}"], ours[f"{g} high {t}"] = a.conf_low, a.conf_high
    every(test, ours, SAS_RUN)


@pytest.mark.parametrize("test", sorted(t for t in SAS_RUN if t.startswith("gray ")))
def test_gray_as_our_run_of_sas_gives_it(test: str) -> None:
    _, name, cause = test.split()
    a = cr.gray_test(BMT[name], BMT["status"], BMT["disease"], cause=int(cause))
    every(test, {"statistic": a.statistic, "p": a.p_value}, SAS_RUN)


def test_without_competing_events_it_is_one_minus_kaplan_meier() -> None:
    t, d = MGUS["time"], (MGUS["kind"] == 2).astype(int)
    ours = cr.cumulative_incidence(t, d, error="delta", confidence=0.9)
    km = sv.kaplan_meier(t, d, confidence=0.9)
    assert isinstance(ours, cr.IncidenceCurve)
    assert isinstance(km, sv.Curve)
    for a, b in zip(ours.at([50, 100, 200]), km.at([50, 100, 200]), strict=True):
        assert a.estimate == pytest.approx(1 - b.estimate, abs=1e-12)
        assert a.std_error == pytest.approx(b.std_error, abs=1e-12)
        assert a.confidence == 0.9


def test_incidences_and_free_share_add_up_to_one() -> None:
    one = cr.cumulative_incidence(BMT["quarter"], BMT["status"])
    two = cr.cumulative_incidence(BMT["quarter"], BMT["status"], cause=2)
    assert isinstance(one, cr.IncidenceCurve)
    assert isinstance(two, cr.IncidenceCurve)
    assert one.incidence + two.incidence + one.free == pytest.approx(1, abs=1e-12)
    assert one.events == pytest.approx(two.competing)
    assert (one.n, one.total_events) == (137, int((BMT["status"] == 1).sum()))


def test_intervals_from_their_formulas() -> None:
    def at(kind: str, level: float) -> tuple[float, ...]:
        curve = cr.cumulative_incidence(
            BMT["days"], BMT["status"], conf_type=kind, confidence=level
        )
        assert isinstance(curve, cr.IncidenceCurve)
        a = curve.at(400)[0]
        assert a.conf_low is not None
        assert a.conf_high is not None
        return a.estimate, a.std_error or 0, a.conf_low, a.conf_high

    for level, z in ((0.95, 1.959963984540054), (0.9, 1.6448536269514722)):
        f, se, low, high = at("plain", level)
        assert (low, high) == pytest.approx((f - z * se, f + z * se), abs=1e-12)
        f, se, low, high = at("log", level)
        wide = math.exp(z * se / f)
        assert (low, high) == pytest.approx((f / wide, f * wide), abs=1e-12)
        f, se, low, high = at("log-log", level)
        wide = math.exp(z * se / (f * math.log(f)))
        assert (low, high) == pytest.approx((f ** (1 / wide), f**wide), abs=1e-12)


def test_delta_error_from_its_formula() -> None:
    curve = cr.cumulative_incidence(BMT["quarter"], BMT["status"], error="delta")
    assert isinstance(curve, cr.IncidenceCurve)
    f, y = curve.incidence, curve.at_risk
    d1, d = curve.events, curve.events + curve.competing
    last = 6
    total = 0.0
    for i in range(1, last + 1):
        s, gap = curve.free[i - 1], f[last] - f[i]
        total += gap**2 * d[i] / (y[i] * (y[i] - d[i]))
        total += s**2 * d1[i] * (y[i] - d1[i]) / y[i] ** 3
        total -= 2 * gap * s * d1[i] / y[i] ** 2
    assert curve.std_error[last] == pytest.approx(math.sqrt(total), abs=1e-12)


def test_labels_and_missing_values() -> None:
    names = np.array(["alive", "relapse", "death"], dtype=object)
    kind = names[BMT["status"].astype(int)]
    words = cr.cumulative_incidence(
        pd.Series(BMT["days"]), pl.Series(kind), cause="relapse", censored="alive"
    )
    codes = cr.cumulative_incidence(BMT["days"], BMT["status"])
    assert isinstance(words, cr.IncidenceCurve)
    assert isinstance(codes, cr.IncidenceCurve)
    assert words.incidence == pytest.approx(codes.incidence)
    more = cr.cumulative_incidence(
        [*BMT["days"], None, 50, 60],
        [*kind, "relapse", None, "relapse"],
        [*["all"] * 137, "all", "all", None],
        cause="relapse",
        censored="alive",
    )
    assert isinstance(more, dict)
    assert more["all"].n == 137
    assert more["all"].std_error == pytest.approx(codes.std_error)


def test_edges_of_the_curve() -> None:
    none = cr.cumulative_incidence([1, 2, 3], [0, 0, 2])
    assert isinstance(none, cr.IncidenceCurve)
    a = none.at(2)[0]
    assert a.estimate == 0
    assert math.isnan(a.conf_low or 0)
    assert a.note == "No events up to this time."
    everybody = cr.cumulative_incidence([1, 1, 1], [1, 1, 1])
    assert isinstance(everybody, cr.IncidenceCurve)
    assert everybody.at(9)[0].estimate == 1
    assert math.isnan(everybody.at(9)[0].conf_high or 0)
    one = cr.cumulative_incidence([5], [1])
    assert isinstance(one, cr.IncidenceCurve)
    assert one.at([4, 5])[1].estimate == 1
    empty = cr.cumulative_incidence([], [])
    assert isinstance(empty, cr.IncidenceCurve)
    assert (empty.n, math.isnan(empty.at(1)[0].estimate)) == (0, True)
    zero = cr.cumulative_incidence([0, 0, 1, 2], [1, 2, 1, 0])
    assert isinstance(zero, cr.IncidenceCurve)
    assert [a.estimate for a in zero.at([0, 1, 2])] == pytest.approx([0.25, 0.5, 0.5])
    after = zero.at(3)[0]
    assert math.isnan(after.estimate)
    assert after.note == "No subject was followed for that long."
    x, f = zero.steps()
    assert len(x) == len(f)
    assert f[-1] == 0.5


# ---- Gray's test ----


@pytest.mark.parametrize("name", ["days", "quarter"])
def test_gray(name: str) -> None:
    def gray(cause: int, **more: object) -> float | None:
        return cr.gray_test(
            BMT[name], BMT["status"], BMT["disease"], cause=cause, **more
        ).statistic

    ours = {}
    for cause in (1, 2):
        ours[f"cause {cause}"] = gray(cause)
        ours[f"strata cause {cause}"] = gray(cause, strata=BMT["male"])
        ours[f"rho cause {cause}"] = gray(cause, rho=1)
    every(f"gray {name}", ours)


def test_gray_with_two_and_with_many_groups() -> None:
    ours = {}
    for cause in (1, 2):
        for name, group in (("cause", "male"), ("decade cause", "decade")):
            a = cr.gray_test(MGUS["time"], MGUS["kind"], MGUS[group], cause=cause)
            assert a.df == len(np.unique(MGUS[group])) - 1
            ours[f"{name} {cause}"] = a.statistic
    every("gray mgus", ours)


def test_gray_as_sas_prints_it() -> None:
    a = cr.gray_test(BMT["days"], BMT["status"], BMT["disease"])
    s = cr.gray_test(BMT["days"], BMT["status"], BMT["disease"], strata=BMT["male"])
    every("gray sas", {"disease": a.statistic, "strata gender": s.statistic})
    # Printed: 0.0026 and 0.0028.
    assert (a.p_value, s.p_value) == pytest.approx((0.0026, 0.0028), abs=5.1e-5)
    assert (a.df, a.n) == (2, 137)


def test_gray_to_the_end_and_with_many_events_on_a_day() -> None:
    """The pooled incidence passes 1 at the end, or most of those at risk fail."""
    ours = {}
    for name, (time, kind, group) in {
        "to the end": (range(1, 21), "1" * 20, "11330030321002101220"),
        "same day": (
            [1] * 10 + [2] * 7 + [4] * 3, "22121122011221111122",
            "12313133203202102012",
        ),
        "few": ([1, 1, 1, 2, 2], "11111", "01112"),
    }.items():  # fmt: skip
        kinds, groups = [int(k) for k in kind], [int(g) for g in group]
        ours[name] = cr.gray_test(list(time), kinds, groups).statistic
    every("gray small", ours)


def test_gray_edges() -> None:
    nan = [
        cr.gray_test([], [], []),
        cr.gray_test([1, 2], [0, 2], ["A", "B"]),
        cr.gray_test([1, 2], [1, 1], ["A", "A"]),
        cr.gray_test([3], [1], ["A"]),
    ]
    for a in nan:
        assert math.isnan(a.p_value or 0)
    ties = cr.gray_test([1] * 6, [1, 1, 2, 1, 0, 0], list("AAABBB"))
    assert 0 < (ties.p_value or 0) < 1
    # 52 of 60 have the event on the first day: the variance is below 0 somewhere.
    time = [1] * 52 + [2] * 7 + [3]
    group = [0] * 12 + [1] * 13 + [2] * 16 + [3] * 11 + [0, 1, 1, 2, 2, 2, 3, 2]
    many = cr.gray_test(time, [1] * 60, group)
    assert math.isnan(many.p_value or 0)
    assert many.note == "Not estimable: too many events at the same time."
    # A group that nobody is in at the time of any event tells nothing.
    gone = cr.gray_test([1, 5, 6, 7, 8], [0, 1, 1, 2, 1], list("CABAB"))
    without = cr.gray_test([5, 6, 7, 8], [1, 1, 2, 1], list("ABAB"))
    assert gone.statistic == pytest.approx(without.statistic)
    assert gone.df == 1


# ---- Fine and Gray ----


def model(t: str, cause: int) -> dict[str, float | None]:
    if t == "mgus":
        time, kind = MGUS["time"], MGUS["kind"]
        x = np.column_stack([MGUS["male"], MGUS["age"]])
    else:
        time, kind = BMT[t], BMT["status"]
        x = np.column_stack([BMT["disease"] == 2, BMT["disease"] == 3]).astype(float)
    state = np.where(kind == 0, 0, np.where(kind == cause, 1, 2))
    coef, cov, note = cr._fit_subdistribution(time, state, x)
    assert note is None
    return {
        "coef1": coef[0],
        "coef2": coef[1],
        "se1": math.sqrt(cov[0, 0]),
        "se2": math.sqrt(cov[1, 1]),
    }


@pytest.mark.parametrize("cause", [1, 2])
@pytest.mark.parametrize("name", ["days", "quarter", "mgus"])
def test_fine_gray(name: str, cause: int) -> None:
    every(f"fine-gray {name} {cause}", model(name, cause))


def test_fine_gray_as_sas_prints_it() -> None:
    every("fine-gray sas", model("days", 1))


@pytest.mark.parametrize("level", [0.95, 0.9])
def test_ratio_and_its_interval(level: float) -> None:
    a = cr.fine_gray(MGUS["time"], MGUS["kind"], MGUS["male"], confidence=level)
    ours = {"est": a.estimate, "low": a.conf_low, "high": a.conf_high, "p": a.p_value}
    every(f"ratio {level:g}", ours)
    assert (a.n, a.more["events"]) == (1384, int((MGUS["kind"] == 1).sum()))


def test_covariates_change_the_ratio_as_in_the_model() -> None:
    a = cr.fine_gray(MGUS["time"], MGUS["kind"], MGUS["male"], covariates=MGUS["age"])
    assert math.log(a.estimate) == pytest.approx(
        EXPECTED["fine-gray mgus 1"]["coef1"][0], abs=1e-7
    )


def test_swapped_groups_give_the_inverse() -> None:
    sex = np.where(MGUS["male"] == 1, "M", "F")
    a = cr.fine_gray(MGUS["time"], MGUS["kind"], sex, reference="F", confidence=0.9)
    b = cr.fine_gray(MGUS["time"], MGUS["kind"], sex, reference="M", confidence=0.9)
    assert a.estimate == pytest.approx(1 / b.estimate)
    assert a.conf_low == pytest.approx(1 / (b.conf_high or 0))
    assert a.p_value == pytest.approx(b.p_value)


def test_without_competing_events_it_is_a_cox_model() -> None:
    t, d = MGUS["time"], (MGUS["kind"] == 2).astype(int)
    a = cr.fine_gray(t, d, MGUS["male"])
    b = fit_cox(t, d, MGUS["male"][:, None], ties="breslow", cluster=np.arange(len(t)))
    assert b.robust_cov is not None
    assert math.log(a.estimate) == pytest.approx(b.coef[0], abs=1e-9)
    assert a.statistic == pytest.approx(b.coef[0] ** 2 / b.robust_cov[0, 0], abs=1e-8)


def test_order_of_rows_does_not_matter() -> None:
    mix = np.random.default_rng(1).permutation(len(MGUS["time"]))
    a = cr.fine_gray(MGUS["time"], MGUS["kind"], MGUS["male"])
    b = cr.fine_gray(MGUS["time"][mix], MGUS["kind"][mix], MGUS["male"][mix])
    assert a.conf_low == pytest.approx(b.conf_low, abs=1e-10)


def test_a_subject_lost_before_the_first_event_does_not_count() -> None:
    rng = np.random.default_rng(3)
    n = 200
    group, other = rng.integers(0, 2, n), rng.normal(size=n)
    time = rng.exponential(np.exp(-0.5 * other) * 10) + 1
    kind = rng.choice([0, 1, 2], n)
    plain = cr.fine_gray(time, kind, group, covariates=other)
    for far in (1e3, 1e7):
        more = cr.fine_gray(
            np.r_[time, 0.5],
            np.r_[kind, 0],
            np.r_[group, 1],
            covariates=np.r_[other, far],
        )
        assert more.note is None
        assert more.estimate == pytest.approx(plain.estimate, abs=1e-8)
        # The weights count one subject more, before anything happens.
        assert more.conf_low == pytest.approx(plain.conf_low, abs=1e-8)


def test_no_interval_without_any_spread() -> None:
    a = cr.fine_gray([3] * 8, [1] * 8, [0, 1] * 4)
    assert a.estimate == pytest.approx(1)
    assert math.isnan(a.conf_low or 0)
    assert math.isnan(a.p_value or 0)


def test_fine_gray_edges() -> None:
    cases = [
        ([], [], []),
        ([1, 2, 3], [0, 2, 0], [0, 1, 1]),
        ([4], [1], [1]),
        ([1, 2, 3], [1, 1, 1], [1, 1, 1]),
        ([1, 2, 3, 4], [1, 1, 0, 2], [1, 1, 0, 0]),
    ]
    for t, k, x in cases:
        a = cr.fine_gray(t, k, x)
        assert math.isnan(a.estimate), (t, k, x)
        assert math.isnan(a.p_value or 0)
        assert a.note
    ties = cr.fine_gray([1] * 6, [1, 1, 2, 1, 0, 0], [1, 1, 1, 0, 0, 0])
    assert ties.estimate == pytest.approx(2, abs=0.2)


# ---- Input ----


def test_wrong_input_says_what_to_do() -> None:
    with pytest.raises(InputError, match=r"negative|below 0"):
        cr.cumulative_incidence([-1, 2], [1, 0])
    with pytest.raises(InputError, match="log-log"):
        cr.cumulative_incidence([1, 2], [1, 0], conf_type="loglog")
    with pytest.raises(InputError, match="delta"):
        cr.cumulative_incidence([1, 2], [1, 0], error="klein")
    with pytest.raises(InputError, match="cause=1 is not in kind"):
        cr.cumulative_incidence([1, 2], ["a", "b"])
    with pytest.raises(InputError, match="censored=None"):
        cr.gray_test([1, 2], ["a", "b"], [1, 2], cause="a")
    with pytest.raises(InputError, match="must be different"):
        cr.gray_test([1, 2], [0, 1], [1, 2], cause=0)
    with pytest.raises(InputError, match="rho"):
        cr.gray_test([1, 2], [0, 1], [1, 2], rho=-1)
    with pytest.raises(InputError, match=r"0\.95"):
        cr.fine_gray([1, 2], [0, 1], [1, 0], confidence=95)


def test_many_rows_are_fast() -> None:
    rng = np.random.default_rng(2)
    n = 100_000
    t, k = rng.exponential(100, n), rng.integers(0, 3, n)
    arm = rng.integers(0, 2, n)
    begin = clock.perf_counter()
    cr.cumulative_incidence(t, k, arm)
    cr.gray_test(t, k, arm)
    cr.fine_gray(t, k, arm)
    assert clock.perf_counter() - begin < 10


def test_catalogue_names_every_function() -> None:
    text = " ".join(e.direct for e in cr.CATALOGUE)
    for name in cr.__all__:
        assert name == "IncidenceCurve" or f"ts.stat.{name}(" in text
