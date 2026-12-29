"""Rates per person-time. Values: validation/expected/rates.csv, from SAS and R."""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest

from tabular_summary._errors import InputError
from tabular_summary.stat import rates as rt
from tabular_summary.stat._answer import Answer

ROOT = Path(__file__).parents[2] / "validation"
LEVELS = (0.95, 0.9)
CASES = {
    "a": ([28, 12], [310, 295]),
    "b": ([3, 11], [40.5, 80]),
    "c": ([0, 6], [50, 45]),
    "d": ([7, 0], [50, 45]),
    "e": ([450, 380], [1000, 1100]),
}


def _expected() -> dict[str, dict[str, tuple[float, float]]]:
    out: dict[str, dict[str, tuple[float, float]]] = defaultdict(dict)
    with (ROOT / "expected/rates.csv").open() as f:
        for r in csv.DictReader(f):
            out[r["test"]][r["element"]] = float(r["value"]), float(r["tolerance"])
    return out


EXPECTED = _expected()


def rows(name: str) -> list[dict[str, str]]:
    with (ROOT / f"data/{name}.csv").open() as f:
        return list(csv.DictReader(f))


def every(test: str, ours: dict[str, float | None]) -> None:
    """All values of the source, not only those that we thought of."""
    assert set(ours) == set(EXPECTED[test])
    for element, value in ours.items():
        expected, tolerance = EXPECTED[test][element]
        assert value == pytest.approx(
            expected, abs=tolerance, rel=1e-14, nan_ok=True
        ), element


def limits(key: str, a: Answer) -> dict[str, float | None]:
    return {f"{key} low": a.conf_low, f"{key} high": a.conf_high}


# ---- One rate ----


@pytest.mark.parametrize("method", ["exact", "byar", "log"])
def test_limits_of_a_rate(method: str) -> None:
    ours: dict[str, float | None] = {}
    for level in LEVELS:
        for d in (0, 1, 5, 28, 1200):
            if d or method != "log":
                a = rt.rate(d, 310, method=method, confidence=level)
                ours |= limits(f"{d} {level:g}", a)
    every(f"rate {method}", ours)


def test_rates_as_sas_prints_them() -> None:
    ours: dict[str, float | None] = {}
    for r in rows("florida_skin_cancer"):
        a = rt.rate(int(r["events"]), float(r["years"]), per=100_000, method="normal")
        ours |= limits(r["age"], a)
        ours |= {f"{r['age']} est": a.estimate, f"{r['age']} se": a.std_error}
    every("sas rate", ours)


def test_numbers_of_numpy_are_numbers() -> None:
    ten = np.int64(10)
    assert rt.rate(28, 310, per=ten) == rt.rate(28, 310, per=10)
    a = rt.poisson_test(28, 310, rate=ten)
    assert a.p_value == rt.poisson_test(28, 310, rate=10).p_value


def test_rate_says_what_it_is() -> None:
    a = rt.rate(28, 310)
    assert a.estimate == pytest.approx(2800 / 310)
    assert a.measure == "rate per 100"
    assert a.conf_method == "Exact Poisson"
    assert a.more == {"events": 28, "person_time": 310, "per": 100}
    assert rt.rate(28, 310, per=1).estimate == pytest.approx(28 / 310)


def test_rate_without_events_or_time() -> None:
    a = rt.rate(0, 50)
    assert (a.estimate, a.conf_low) == (0, 0)
    assert a.conf_high == pytest.approx(-100 * math.log(0.025) / 50)
    for method in ("normal", "log"):
        b = rt.rate(0, 50, method=method)
        assert b.estimate == 0
        assert math.isnan(b.conf_high or 0)
        assert "exact" in (b.note or "")
    none = rt.rate(0, 0)
    assert math.isnan(none.estimate or 0)
    assert none.note == "Not estimable: no time at risk."
    assert rt.rate(1, 10, method="normal").conf_low == 0
    assert rt.rate(1, 10, method="byar", confidence=0.999).conf_low == 0


def test_one_rate_against_a_fixed_one() -> None:
    ours: dict[str, float | None] = {}
    for fixed in (5, 9, 15):
        for method in ("exact", "exact by likelihood", "mid-p"):
            a = rt.poisson_test(28, 310, fixed, method=method)
            ours[f"{fixed} {method}"] = a.p_value
        for side in ("greater", "less"):
            a = rt.poisson_test(28, 310, fixed, alternative=side)
            ours[f"{fixed} {side}"] = a.p_value
    many = rt.poisson_test(10_400, 1000, rate=1000, method="exact by likelihood")
    ours["10400 of 10000"] = many.p_value
    every("one group", ours)


def test_exact_test_agrees_with_the_exact_interval() -> None:
    a = rt.poisson_test(12, 200, rate=5, confidence=0.9)
    for limit in (a.conf_low, a.conf_high):
        assert limit is not None
        p = rt.poisson_test(12, 200, rate=limit).p_value
        assert p == pytest.approx(0.1, abs=1e-10)


def test_exact_test_edges() -> None:
    assert rt.poisson_test(0, 10, rate=20).p_value == pytest.approx(2 * math.exp(-2))
    assert math.isnan(rt.poisson_test(0, 0, rate=20).p_value or 0)
    assert rt.poisson_test(2, 10, rate=20).p_value == 1


# ---- Two rates ----


def test_ratio_given_the_total() -> None:
    ours: dict[str, dict[str, float | None]] = {"exact": {}, "mid-p": {}}
    for key, (x, t) in CASES.items():
        for level in LEVELS:
            k = f"{key} {level:g}"
            for method, into in ours.items():
                a = rt.rate_ratio(x, t, method, confidence=level)
                into |= limits(k, a)
                into[f"{k} p"] = a.p_value
            a = rt.rate_ratio(x, t, "exact by likelihood", confidence=level)
            assert limits(k, a) == limits(k, rt.rate_ratio(x, t, "exact", level))
            ours["exact"][f"{k} likelihood p"] = a.p_value
    for method, values in ours.items():
        every(f"ratio {method}", values)


def test_ratio_on_the_log_scale() -> None:
    ours: dict[str, float | None] = {}
    for key in "abe":
        for level in LEVELS:
            a = rt.rate_ratio(*CASES[key], confidence=level)
            k = f"{key} {level:g}"
            ours |= limits(k, a) | {f"{k} est": a.estimate, f"{k} p": a.p_value}
    every("ratio log", ours)


def test_ratios_as_sas_prints_them() -> None:
    ours: dict[str, float | None] = {}
    for r in rows("two_states"):
        a = rt.rate_ratio(
            [int(r["d1"]), int(r["d2"])], [float(r["t1"]), float(r["t2"])]
        )
        ours |= limits(r["group"], a) | {f"{r['group']} est": a.estimate}
    every("sas ratio", ours)


def test_difference() -> None:
    ours: dict[str, float | None] = {}
    for key, (x, t) in CASES.items():
        for level in LEVELS:
            a = rt.rate_difference(x, t, confidence=level)
            k = f"{key} {level:g}"
            ours |= limits(k, a) | {f"{k} p": a.p_value}
    every("difference", ours)


def test_normal_difference_from_its_formula() -> None:
    for level, z in ((0.95, 1.959963984540054), (0.9, 1.6448536269514722)):
        a = rt.rate_difference([28, 12], [310, 295], 1, "normal", level)
        gap, se = 28 / 310 - 12 / 295, math.sqrt(28 / 310**2 + 12 / 295**2)
        assert (a.estimate, a.std_error) == pytest.approx((gap, se))
        assert (a.conf_low, a.conf_high) == pytest.approx((gap - z * se, gap + z * se))
        assert a.p_value == pytest.approx(math.erfc(gap / se / math.sqrt(2)))


def test_score_limits_are_where_the_score_says_so() -> None:
    """Small, large and extreme counts: the test at each limit gives 1.96."""
    rng = np.random.default_rng(3)
    for _ in range(200):
        d = rng.integers(0, 10 ** rng.integers(1, 6), 2).astype(float)
        t = 10 ** rng.uniform(-2, 6, 2)
        a = rt.rate_difference(d, t, per=1)
        for limit, z in ((a.conf_low, 1.95996398), (a.conf_high, -1.95996398)):
            assert limit is not None
            assert rt._rate_score(d, t, limit) == pytest.approx(z, abs=1e-6), (d, t)


@pytest.mark.parametrize("method", ["log", "exact", "exact by likelihood", "mid-p"])
def test_swapped_groups_give_the_inverse(method: str) -> None:
    a = rt.rate_ratio([28, 12], [310, 295], method, 0.9)
    b = rt.rate_ratio([12, 28], [295, 310], method, 0.9)
    assert a.estimate == pytest.approx(1 / (b.estimate or 0))
    assert a.conf_low == pytest.approx(1 / (b.conf_high or 0))
    assert a.conf_high == pytest.approx(1 / (b.conf_low or 0))
    assert a.p_value == pytest.approx(b.p_value)


@pytest.mark.parametrize("method", ["miettinen-nurminen", "normal"])
def test_swapped_groups_change_the_sign(method: str) -> None:
    a = rt.rate_difference([28, 12], [310, 295], method=method)
    b = rt.rate_difference([12, 28], [295, 310], method=method)
    assert a.estimate == pytest.approx(-(b.estimate or 0))
    assert a.conf_low == pytest.approx(-(b.conf_high or 0))
    assert a.p_value == pytest.approx(b.p_value)


def test_groups_without_events() -> None:
    zero = rt.rate_ratio([0, 6], [50, 45])
    assert zero.estimate == 0
    assert math.isnan(zero.conf_high or 0)
    assert "exact" in (zero.note or "")
    open_end = rt.rate_ratio([7, 0], [50, 45], "exact")
    assert math.isnan(open_end.estimate or 0)
    assert open_end.conf_high == math.inf
    assert open_end.note == "The second group has no events."
    for method in ("log", "exact", "mid-p", "exact by likelihood"):
        for x, t in (([0, 0], [5, 6]), ([1, 1], [0, 6])):
            a = rt.rate_ratio(x, t, method)
            assert math.isnan(a.estimate or 0)
            assert math.isnan(a.conf_low or 0)
            assert a.note
    none = rt.rate_difference([0, 0], [50, 45])
    assert (none.estimate, none.p_value) == (0, 1)
    # Without events the limits are z^2 / T of the group that they are about.
    assert none.conf_high == pytest.approx(100 * 3.841458820694124 / 50)
    assert none.conf_low == pytest.approx(-100 * 3.841458820694124 / 45)
    flat = rt.rate_difference([0, 0], [50, 45], method="normal")
    assert math.isnan(flat.conf_low or 0)
    assert math.isnan(rt.rate_difference([0, 1], [0, 45]).estimate or 0)


# ---- Strata ----


def test_strata() -> None:
    table = rows("rate_strata")
    d = [[int(r["d1"]), int(r["d2"])] for r in table]
    t = [[float(r["t1"]), float(r["t2"])] for r in table]
    ours: dict[str, float | None] = {}
    for level in LEVELS:
        a = rt.stratified_rate_ratio(d, t, confidence=level)
        ours |= limits(f"{level:g}", a) | {
            f"{level:g} est": a.estimate,
            f"{level:g} se": a.more["log_std_error"],
            f"{level:g} z": a.statistic,
            f"{level:g} p": a.p_value,
        }
    every("strata", ours)
    swap = rt.stratified_rate_ratio(np.array(d)[:, ::-1], np.array(t)[:, ::-1])
    assert swap.estimate == pytest.approx(1 / (a.estimate or 0))


def test_strata_edges() -> None:
    whole = rt.stratified_rate_ratio([[8, 3], [20, 9]], [[90, 85], [220, 210]])
    more = rt.stratified_rate_ratio(
        [[8, 3], [20, 9], [4, 0]], [[90, 85], [220, 210], [30, 0]]
    )
    assert more.estimate == pytest.approx(whole.estimate)
    assert more.more["strata"] == 2
    none = rt.stratified_rate_ratio([[0, 0]], [[5, 5]])
    assert math.isnan(none.estimate or 0)
    zero = rt.stratified_rate_ratio([[0, 3]], [[5, 5]])
    assert zero.estimate == 0
    assert math.isnan(zero.conf_high or 0)
    assert zero.note == "One group has no events: the interval is not estimable."


# ---- Time at risk ----


def test_time_at_risk() -> None:
    # 1: event at 10. 2: none, 30 days. 3: event after the end. 4: on the last day.
    # 5: at time 0. 6: follow-up missing. 7: event missing in another way.
    first = [10, None, 50, 25, 0, 5, float("nan")]
    end = [40, 30, 20, 25, 12, None, 7]
    a = rt.time_at_risk(first, end)
    assert isinstance(a, rt.TimeAtRisk)
    assert (a.events, a.person_time, a.n, a.late) == (
        3,
        10 + 30 + 20 + 25 + 0 + 7,
        6,
        1,
    )
    assert a.time.tolist() == [10, 30, 20, 25, 0, 7]
    assert a.event.tolist() == [1, 0, 0, 1, 1, 0]
    r = a.rate(per=100)
    assert r.estimate == pytest.approx(300 / 92)
    assert r.n == 6


def test_time_at_risk_by_group_and_from_data_frames() -> None:
    first = pd.Series([10, None, 5, None])
    end = pl.Series([40, 30, 20, 8])
    out = rt.time_at_risk(first, end, group=["B", "A", "A", None])
    assert isinstance(out, dict)
    assert list(out) == ["A", "B"]
    assert (out["A"].events, out["A"].person_time) == (1, 35)
    assert (out["B"].events, out["B"].n) == (1, 1)
    empty = rt.time_at_risk([], [])
    assert isinstance(empty, rt.TimeAtRisk)
    assert empty.n == 0
    assert math.isnan(empty.rate().estimate or 0)


# ---- Input ----


def test_wrong_input_says_what_to_do() -> None:
    with pytest.raises(InputError, match="byar"):
        rt.rate(1, 2, method="Bayes")
    with pytest.raises(InputError, match="mid-p"):
        rt.rate_ratio([1, 2], [3, 4], "midp")
    with pytest.raises(InputError, match="normal"):
        rt.rate_difference([1, 2], [3, 4], method="wald")
    with pytest.raises(InputError, match="whole numbers"):
        rt.rate(1.5, 2)
    with pytest.raises(InputError, match="whole numbers"):
        rt.rate(-1, 2)
    with pytest.raises(InputError, match="person_time must be 0 or more"):
        rt.rate_ratio([1, 2], [-3, 4])
    with pytest.raises(InputError, match="two numbers"):
        rt.rate_ratio([1, 2, 3], [3, 4, 5])
    with pytest.raises(InputError, match="one number"):
        rt.rate([1, 2], [3, 4])
    with pytest.raises(InputError, match="per="):
        rt.rate(1, 2, per=0)
    with pytest.raises(InputError, match="rate="):
        rt.poisson_test(1, 2, rate=0)
    with pytest.raises(InputError, match="two-sided"):
        rt.poisson_test(1, 2, rate=1, alternative="both")
    with pytest.raises(InputError, match="each stratum"):
        rt.stratified_rate_ratio([1, 2], [3, 4])
    with pytest.raises(InputError, match="0 or more"):
        rt.time_at_risk([-1], [5])
    with pytest.raises(InputError, match="different lengths"):
        rt.time_at_risk([1, 2], [5])
    with pytest.raises(InputError, match="confidence"):
        rt.rate(1, 2, confidence=95)


def test_catalogue_names_every_function() -> None:
    text = " ".join(e.direct for e in rt.CATALOGUE)
    for name in rt.__all__:
        assert name == "TimeAtRisk" or f"ts.stat.{name}(" in text
