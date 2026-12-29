"""Adjusted p-values, Dunnett and Tukey, against SAS output and R.

``validation/expected/multiple.csv`` holds what must come out. See
``validation/derive/multiple.R`` for the sources.
"""

from __future__ import annotations

import csv
import functools
import math
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy import integrate, stats

from tabular_summary._errors import InputError
from tabular_summary.stat import multiple as M
from tabular_summary.stat._answer import Answer
from tabular_summary.stat.linear import linear
from tabular_summary.stat.numbers import t_test

ROOT = Path(__file__).parents[2] / "validation"
ROWS = list(csv.DictReader((ROOT / "expected/multiple.csv").read_text().splitlines()))


def example(name: str) -> list[dict[str, str]]:
    text = (ROOT / "sas/examples" / name / "data.csv").read_text()
    return list(csv.DictReader(text.splitlines()))


RAW = [float(r["p"]) for r in example("multtest_pvalues")]
FEW = [0.01, 0.02, 0.03, 0.5, 0.02, 0.0004, 0.049, 1]
CLOVER = {
    "3DOK1": [19.4, 32.6, 27.0, 32.1, 33.0],
    "3DOK5": [17.7, 24.8, 27.9, 25.2, 24.3],
    "3DOK4": [17.0, 19.4, 9.1, 11.9, 15.8],
    "3DOK7": [20.7, 21.0, 20.5, 18.8, 18.6],
    "3DOK13": [14.3, 14.4, 11.8, 11.6, 14.2],
    "COMPOS": [17.3, 19.4, 19.1, 16.9, 20.8],
}
BLOOD = {
    "A": [9.76, 8.80, 7.68, 9.36],
    "B": [12.80, 9.68, 12.16, 9.20, 10.55],
    "Control": [7.40, 8.50, 7.20, 8.24, 9.84, 8.32],
}
CALVES: dict[str, list[float]] = {}
for _row in example("npar1way_gossypol"):
    CALVES.setdefault(_row["dose"], []).append(float(_row["gain"]))

METHODS = ("bonferroni", "holm", "hochberg", "hommel", "fdr", "by", "sidak")
LOADINGS = {
    "even 3": [math.sqrt(0.5)] * 3,
    "uneven 4": [0.95, 0.3, 0.6, 0.8],
    "one 1": [0.7],
}


def adjusted(p: list[float], method: str) -> dict[str, float]:
    return {str(i): v for i, v in enumerate(M.adjust_p(p, method), 1)}


def compared(run: Callable[[float], list[Answer]], pairs: bool) -> dict[str, float]:
    out: dict[str, float] = {}
    for level in (0.95, 0.90):
        for a in run(level):
            name = str(a.more["group"])
            if pairs:
                name += f" {a.more['reference']}"
            for part in ("estimate", "std_error", "statistic", "p_value"):
                out[f"{name} {part}"] = getattr(a, part)
            assert a.conf_low is not None and a.conf_high is not None
            out[f"{name} low {level * 100:.0f}"] = a.conf_low
            out[f"{name} high {level * 100:.0f}"] = a.conf_high
            if level == 0.95:
                out["half_width"] = (a.conf_high - a.conf_low) / 2
    return out


def largest(name: str, df: float) -> dict[str, float]:
    return {
        "tail": M.largest_t_tail(2.2, df, LOADINGS[name]),
        "critical": M.largest_t_critical(0.95, df, LOADINGS[name]),
    }


def spread(count: int, df: float) -> dict[str, float]:
    return {
        "tail": M.range_tail(3.3, count, df),
        "critical": M.range_critical(0.95, count, df),
    }


def share(name: str) -> list[float]:
    n0 = len(BLOOD["Control"])
    return [math.sqrt(len(BLOOD[g]) / (len(BLOOD[g]) + n0)) for g in name]


CASES: dict[str, Callable[[], dict[str, float]]] = {
    "largest t of 5": lambda: {
        "tail": M.largest_t_tail(1, 40, [0.5, 0.51, 0.55, 0.45, 0.2])
    },
    "largest t blood": lambda: {
        "critical": M.largest_t_critical(0.95, 12, share("AB"))
    },
    "tukey clover": lambda: compared(functools.partial(M.tukey, CLOVER), True),
    "tukey calves": lambda: compared(functools.partial(M.tukey, CALVES), True),
    "tukey blood": lambda: compared(functools.partial(M.tukey, BLOOD), True),
    "dunnett blood": lambda: compared(
        lambda level: M.dunnett(BLOOD, "Control", level), False
    ),
    "dunnett clover": lambda: compared(
        lambda level: M.dunnett(CLOVER, "COMPOS", level), False
    ),
    "dunnett calves": lambda: compared(
        lambda level: M.dunnett(CALVES, "0", level), False
    ),
}
for _m in METHODS:
    CASES[f"adjust 24 {_m}"] = functools.partial(adjusted, RAW, _m)
    CASES[f"adjust 8 {_m}"] = functools.partial(adjusted, FEW, _m)
for _df in (3, 24, 300, math.inf):
    _name = f"{_df:g}".replace("inf", "Inf")
    for _k in (2, 3, 6, 20):
        CASES[f"range of {_k}, df {_name}"] = functools.partial(spread, _k, _df)
    for _l in LOADINGS:
        CASES[f"largest t {_l}, df {_name}"] = functools.partial(largest, _l, _df)


@functools.cache
def result(test: str) -> dict[str, float]:
    return CASES[test]()


@pytest.mark.parametrize(
    "row", ROWS, ids=[f"{r['test']}-{r['element']}-{r['source']}" for r in ROWS]
)
def test_expected(row: dict[str, str]) -> None:
    assert result(row["test"])[row["element"]] == pytest.approx(
        float(row["value"]), rel=0, abs=float(row["tolerance"])
    ), row["citation"]


def test_every_case_has_an_expected_value() -> None:
    assert set(CASES) == {r["test"] for r in ROWS}


# ---- Adjusted p-values ------------------------------------------------------


@pytest.mark.parametrize("method", METHODS)
def test_a_missing_p_value_stays_and_does_not_count(method: str) -> None:
    plain = M.adjust_p(FEW, method)
    got = M.adjust_p([math.nan, *FEW[:3], None, *FEW[3:]], method)
    assert math.isnan(got[0]) and math.isnan(got[4])
    assert got[1:4] + got[5:] == plain


@pytest.mark.parametrize("method", METHODS)
def test_the_order_of_the_input_is_kept(method: str) -> None:
    turned = M.adjust_p(FEW[::-1], method)[::-1]
    assert turned == pytest.approx(M.adjust_p(FEW, method))


@pytest.mark.parametrize("method", METHODS)
def test_edges_of_adjusted_p(method: str) -> None:
    assert M.adjust_p([], method) == []
    assert all(math.isnan(p) for p in M.adjust_p([None, math.nan], method))
    assert M.adjust_p([0.03], method) == pytest.approx([0.03])
    assert M.adjust_p([0.0, 1.0, 1.0], method) == pytest.approx([0, 1, 1])
    assert M.adjust_p([1e-60, 1.0], method)[0] > 0
    p = np.random.default_rng(1).uniform(size=60)
    for raw, fixed in zip(p, M.adjust_p(p, method), strict=True):
        assert raw <= fixed <= 1


def closed_test(p: list[float]) -> list[float]:
    """Hommel by its definition: Simes for every set that holds the hypothesis."""
    m = len(p)
    out = [0.0] * m
    for chosen in range(1, 2**m):
        members = [i for i in range(m) if chosen >> i & 1]
        ordered = sorted(p[i] for i in members)
        simes = min(len(ordered) * v / k for k, v in enumerate(ordered, 1))
        for i in members:
            out[i] = max(out[i], simes)
    return out


@pytest.mark.parametrize("seed", range(5))
def test_hommel_is_the_closed_simes_test(seed: int) -> None:
    p = [float(v) for v in np.random.default_rng(seed).uniform(size=7) ** 2]
    assert M.adjust_p(p, "hommel") == pytest.approx(closed_test(p))


def test_wrong_p_values_are_named() -> None:
    with pytest.raises(InputError, match="between 0 and 1"):
        M.adjust_p([0.1, 1.2])
    with pytest.raises(InputError, match="between 0 and 1"):
        M.adjust_p([-0.1])
    with pytest.raises(InputError, match="holm"):
        M.adjust_p([0.1], "hlom")


# ---- The two distributions --------------------------------------------------


@pytest.mark.parametrize("df", [1, 2, 5, 30, 400, 1e5, math.inf])
@pytest.mark.parametrize("loading", [0.01, 0.5, 0.95, 0.999])
def test_one_comparison_is_the_t_distribution(df: float, loading: float) -> None:
    for t in (0.01, 1.0, 2.5, 6.0):
        want = 2 * stats.t.sf(t, df) if df < math.inf else 2 * stats.norm.sf(t)
        got = M.largest_t_tail(t, df, [loading])
        assert got == pytest.approx(want, rel=1e-8, abs=1e-15)


@pytest.mark.parametrize("df", [1, 2, 5, 30, 400, 1e5, math.inf])
def test_the_range_of_two_is_the_t_distribution(df: float) -> None:
    for t in (0.01, 1.0, 2.5, 6.0):
        want = 2 * stats.t.sf(t, df) if df < math.inf else 2 * stats.norm.sf(t)
        got = M.range_tail(t * math.sqrt(2), 2, df)
        assert got == pytest.approx(want, rel=1e-8, abs=1e-15)


@pytest.mark.parametrize("count", [3, 10, 50])
@pytest.mark.parametrize("df", [1, 4, 60, 1000])
def test_the_range_against_scipy(count: int, df: int) -> None:
    for q in (1.5, 4.0, 7.0):
        want = float(stats.studentized_range.sf(q, count, df))
        assert M.range_tail(q, count, df) == pytest.approx(want, rel=1e-7, abs=1e-13)


@pytest.mark.parametrize("df", [1, 30])
def test_the_range_of_many_groups(df: int) -> None:
    for q in (2.0, 4.0, 8.0, 30.0):
        want = float(stats.studentized_range.sf(q, 1000, df))
        assert M.range_tail(q, 1000, df) == pytest.approx(want, abs=1e-7)


def test_many_groups_against_a_small_control() -> None:
    """With a known SD it is one integral over the value of the control."""
    share, size = 0.95, 40
    rest = math.sqrt(1 - share**2)

    def inside(z: float, t: float) -> float:
        low, high = (share * z - t) / rest, (share * z + t) / rest
        between = float(stats.norm.cdf(high) - stats.norm.cdf(low))
        return float(stats.norm.pdf(z)) * between**size

    for t in (0.5, 1.0, 2.5):
        want = 1 - integrate.quad(inside, -9, 9, (t,), epsabs=1e-12, limit=400)[0]
        got = M.largest_t_tail(t, math.inf, [share] * size)
        assert got == pytest.approx(want, abs=1e-10)


# ---- Groups whose differences are not a product of loadings ----------------

FULLER = list(csv.DictReader((ROOT / "expected/fuller.csv").read_text().splitlines()))


def models(name: str) -> Any:
    """The linear models of ``validation/derive/fuller.R``, and their groups."""
    if name == "drug":
        text = (ROOT / "data/models_two_way.csv").read_text()
        rows = [
            r for r in csv.DictReader(text.splitlines()) if r["y"] not in ("", "NA")
        ]
        x = {k: [r[k] for r in rows] for k in ("drug", "disease")}
        return linear([float(r["y"]) for r in rows], x, reference={"drug": "1"}), name
    rows = list(
        csv.DictReader((ROOT / "data/models_adas_week24.csv").read_text().splitlines())
    )
    if name == "six sites":
        few = {"701", "704", "708", "710", "716", "900"}
        rows = [r for r in rows if r["site"] in few]
    x = {k: [r[k] for r in rows] for k in ("arm", "site")}
    if name == "arm base":
        del x["site"]
    of = "site" if "sites" in name else "arm"
    home = {"arm": "Placebo"} | ({"site": "701"} if "site" in x else {})
    base = [float(r["base"]) for r in rows]
    fit = linear([float(r["change"]) for r in rows], x | {"base": base}, reference=home)
    return fit, of


@pytest.mark.parametrize("name", ["drug", "arm", "arm base", "six sites", "all sites"])
def test_adjusted_means_against_r(name: str) -> None:
    fit, of = models(name)
    dunnett = M.of_model(fit, of, home_of(of))
    pairs = M.pairs_of_model(fit, of)
    want = [r for r in FULLER if r["test"] == f"{name} dunnett"]
    assert len(want) == len(dunnett) >= 2
    for r in want:
        assert dunnett[r["element"]] == pytest.approx(
            float(r["value"]), abs=float(r["tolerance"])
        )
    want = [r for r in FULLER if r["test"] == f"{name} tukey"]
    assert len(want) == len(pairs) >= 3
    for r in want:
        got = pairs[frozenset(r["element"].split())]
        assert got == pytest.approx(float(r["value"]), abs=float(r["tolerance"]))


def home_of(of: str) -> str:
    return {"drug": "1", "arm": "Placebo", "site": "701"}[of]


@pytest.mark.parametrize("df", [1, 3, 39, 41, 500, math.inf])
@pytest.mark.parametrize("n", [[5, 5, 5], [40, 3, 9, 12, 2, 30]])
def test_unadjusted_means_have_one_factor(df: float, n: list[int]) -> None:
    """The general integral and the one of `largest_t_tail` are two calculations."""
    own = 1 / np.array(n[1:])
    cov = np.diag(own) + 1 / n[0]
    loadings = [math.sqrt(k / (k + n[0])) for k in n[1:]]
    ts = [0.02, -1.0, 2.5, 8.0]
    want = [M.largest_t_tail(abs(t), df, loadings) for t in ts]
    # The guess of the own part changes the way, not the number
    for guess in (own, own * np.linspace(1, 1.3, len(own))):
        got = M.largest_t_tails(ts, df, 7 * cov, guess)
        assert got == pytest.approx(want, abs=1e-9)


def test_one_difference_with_a_covariate_is_the_t_distribution() -> None:
    for df in (1, 6, 90):
        got = M.largest_t_tails([0.5, 2.0, 5.0], df, np.array([[3.0]]), np.ones(1))
        want = [2 * stats.t.sf(t, df) for t in (0.5, 2.0, 5.0)]
        assert got == pytest.approx(want, abs=1e-9)


def test_the_general_integral_at_the_edges() -> None:
    cov = np.array([[2.0, 0.3, 0.9], [0.3, 1.0, -0.2], [0.9, -0.2, 1.5]])
    out = M.largest_t_tails([0.0, math.inf, math.nan, 2.0], 12, cov, np.ones(3))
    assert out[:2] == [1.0, 0.0] and math.isnan(out[2])
    # Bounds of any correlation: one comparison, and Bonferroni
    one = 2 * float(stats.t.sf(2, 12))
    assert one < out[3] < 3 * one
    with pytest.raises(InputError, match="sum of others"):
        M.largest_t_tails([1.0], 12, np.ones((2, 2)), np.ones(2))


def test_too_many_factors_stop_with_help() -> None:
    noise = np.random.default_rng(1).normal(size=(12, 12))
    with pytest.raises(InputError, match=r'too long.*correct_for="holm"'):
        M.largest_t_tails([1.0], 40, noise @ noise.T, np.ones(12))


def test_the_distributions_at_the_edges() -> None:
    tails: list[Callable[[float], float]] = [
        lambda t: M.largest_t_tail(t, 10, [0.7, 0.7]),
        lambda t: M.range_tail(t, 3, 10),
    ]
    for tail in tails:
        assert tail(0) == tail(-1) == 1
        assert tail(1e-9) == pytest.approx(1)
        assert 0 <= tail(1e6) < 1e-30
        assert math.isnan(tail(math.nan))
        points = [tail(t) for t in np.linspace(0.1, 12, 40)]
        assert points == sorted(points, reverse=True)


def test_more_comparisons_need_more() -> None:
    """Between no correction and Bonferroni."""
    for count in (2, 5, 12):
        p = M.largest_t_tail(2.6, 20, [math.sqrt(0.5)] * count)
        one = 2 * float(stats.t.sf(2.6, 20))
        assert one < p < count * one


# ---- Dunnett and Tukey ------------------------------------------------------


def both(level: float = 0.95) -> list[Answer]:
    return M.dunnett(BLOOD, "Control", level) + M.tukey(BLOOD, level)


def test_two_groups_are_the_usual_t_test() -> None:
    x, y = BLOOD["A"], BLOOD["Control"]
    want = t_test(x, y, equal_variances=True)
    for got in (M.dunnett([y, x], 0)[0], M.tukey([x, y])[0]):
        for part in ("estimate", "std_error", "statistic", "df", "p_value"):
            assert getattr(got, part) == pytest.approx(getattr(want, part), rel=1e-9)
        assert got.conf_low == pytest.approx(want.conf_low, rel=1e-8)
        assert got.conf_high == pytest.approx(want.conf_high, rel=1e-8)


def test_the_first_group_minus_the_second() -> None:
    a = M.dunnett({"low": [1, 2, 3], "none": [7, 8, 9.5]}, "none")[0]
    assert (a.estimate or 0) < 0 and (a.statistic or 0) < 0
    assert a.more["group"] == "low" and a.more["reference"] == "none"
    one = M.tukey({k: BLOOD[k] for k in ("A", "B", "Control")})
    two = M.tukey({k: BLOOD[k] for k in ("Control", "B", "A")})
    names = [(a.more["group"], a.more["reference"]) for a in one]
    assert names == [("A", "B"), ("A", "Control"), ("B", "Control")]
    for a, b in zip(one, two[::-1], strict=True):
        assert (b.more["reference"], b.more["group"]) == (
            a.more["group"],
            a.more["reference"],
        )
        assert b.estimate == pytest.approx(-(a.estimate or 0))
        assert b.conf_low == pytest.approx(-(a.conf_high or 0))
        assert b.p_value == pytest.approx(a.p_value)


def test_the_interval_belongs_to_the_test() -> None:
    """At the confidence 1 - p one limit is 0."""
    for i, a in enumerate(both()):
        assert a.p_value is not None
        edge = both(1 - a.p_value)[i]
        assert edge.conf_low is not None and edge.conf_high is not None
        nearest = min(abs(edge.conf_low), abs(edge.conf_high))
        assert nearest == pytest.approx(0, abs=1e-7)


def test_more_confidence_gives_a_wider_interval() -> None:
    for narrow, wide in zip(both(0.9), both(0.99), strict=True):
        assert wide.conf_low < narrow.conf_low < narrow.conf_high < wide.conf_high  # type: ignore[operator]


def test_the_same_numbers_every_time() -> None:
    assert both() == both()


def test_groups_without_values() -> None:
    """An empty group takes no part. Its own rows are missing."""
    groups = {"None": [], **BLOOD}
    first, *rest = M.dunnett(groups, "Control")
    assert math.isnan(first.estimate or 0) and math.isnan(first.p_value or 0)
    assert math.isnan(first.conf_low or 0)
    assert rest == M.dunnett(BLOOD, "Control")
    pairs = M.tukey(groups)
    assert all(math.isnan(a.p_value or 0) for a in pairs[:3])
    assert pairs[3:] == M.tukey(BLOOD)
    assert all(math.isnan(a.p_value or 0) for a in M.dunnett(groups, "None"))


@pytest.mark.parametrize(
    "groups",
    [
        [[], []],
        [[1], [2]],
        [[1], [2], [3]],
        [[3, 3, 3], [3, 3]],
        [[3, 3, 3], [4, 4]],
        [[math.nan, None], [1, 2, 3]],
    ],
)
def test_nothing_is_invented(groups: list[list[float]]) -> None:
    for a in M.dunnett(groups, 0) + M.tukey(groups):
        assert a.p_value is not None and math.isnan(a.p_value)
        assert a.conf_low is not None and math.isnan(a.conf_low)
        assert a.conf_high is not None and math.isnan(a.conf_high)


def test_one_value_in_a_group_is_enough() -> None:
    a = M.dunnett([[1, 2, 4], [9]], 0)[0]
    assert a.df == 2 and a.p_value is not None and 0 < a.p_value < 1


def test_very_different_sizes_do_not_crash() -> None:
    rng = np.random.default_rng(3)
    groups = [rng.normal(size=2), rng.normal(size=50_000), rng.normal(size=3)]
    for a in M.dunnett(groups, 0) + M.dunnett(groups, 1) + M.tukey(groups):
        assert a.p_value is not None and 0 <= a.p_value <= 1
        assert a.conf_low is not None and math.isfinite(a.conf_low)


def test_wrong_input_is_named() -> None:
    with pytest.raises(InputError, match="'Control'"):
        M.dunnett(BLOOD, "Placebo")
    with pytest.raises(InputError):
        M.dunnett(BLOOD, "Control", 95)
    with pytest.raises(InputError):
        M.tukey(BLOOD, 0)


def test_speed() -> None:
    rng = np.random.default_rng(2)
    groups = [rng.normal(size=100_000) for _ in range(6)]
    start = time.perf_counter()
    M.dunnett(groups, 0)
    M.tukey(groups)
    M.adjust_p(rng.uniform(size=1_000_000))
    assert time.perf_counter() - start < 2


def test_exports_and_catalogue() -> None:
    calls = " ".join(e.direct for e in M.CATALOGUE)
    for name in M.__all__:
        assert f"ts.stat.{name}(" in calls, name
