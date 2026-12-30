"""Rank tests, against SAS output, R, and counting every possibility.

``validation/expected/ranks.csv`` holds what must come out. See
``validation/derive/ranks.R`` for the sources.
"""

from __future__ import annotations

import csv
import itertools
import math
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest

from tabsummary._errors import InputError
from tabsummary.stat import ranks as R
from tabsummary.stat._answer import Answer
from tabsummary.stat.numbers import read_groups

ROOT = Path(__file__).parents[2] / "validation"
ROWS = list(csv.DictReader((ROOT / "expected/ranks.csv").read_text().splitlines()))


def example(name: str) -> list[dict[str, str]]:
    text = (ROOT / "sas/examples" / name / "data.csv").read_text()
    return list(csv.DictReader(text.splitlines()))


def grouped(name: str, group: str, value: str) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for row in example(name):
        out.setdefault(row[group], []).append(float(row[value]))
    return out


def pair(name: str, one: str, two: str) -> tuple[list[float], list[float]]:
    rows = example(name)
    return [float(r[one]) for r in rows], [float(r[two]) for r in rows]


STIM_1 = [1.94] * 2 + [2.92] * 4 + [3.27] * 4 + [3.70] * 2 + [3.74]
STIM_2 = [3.27] * 3 + [3.70] * 2 + [3.74]
ACTIVE = [5] * 5 + [4] * 11 + [3] * 5 + [2] + [1] * 5
PLACEBO = [5] * 2 + [4] * 4 + [3] * 7 + [2] * 7 + [1] * 12
TALL = [1.1, 2.3, 3.7, 4.2, 5.9, 7.4, 8.8]
WIDE = [0.4, 1.9, 2.6, 3.1, 4.9, 5.2, 6.6, 9.3, 9.9]
CALVES = grouped("npar1way_gossypol", "dose", "gain")
DOSE = grouped("camis_jonckheere_dose", "group", "value")
STAY = grouped("camis_jonckheere_stay", "group", "value")
IRIS = grouped("camis_kruskal", "group", "value")
LARGE = pair("camis_signed_rank_large", "b", "a")
SMALL = pair("camis_signed_rank_small", "b", "a")
SCORES = pair("univariate_paired_scores", "post", "pre")
HEIGHTS = [
    64.1, 60.9, 64.1, 64.7, 66.7, 65.0, 63.7, 67.4, 64.9, 63.7, 64.0, 67.5, 62.8,
    63.9, 65.9, 62.3, 64.1, 60.6, 68.6, 68.6, 63.7, 63.0, 64.7, 68.2, 66.7, 62.8,
    64.0, 64.1, 62.1, 62.9, 62.7, 60.9, 61.6, 64.6, 65.7, 66.6, 66.7, 66.0, 68.5,
    64.4, 60.5, 63.0, 60.0, 61.6, 64.3, 60.2, 63.5, 64.7, 66.0, 65.1, 63.6, 62.0,
    63.6, 65.8, 66.0, 65.4, 63.5, 66.3, 66.2, 67.5, 65.8, 63.1, 65.8, 64.4, 64.0,
    64.9, 65.7, 61.0, 64.1, 65.5, 68.6, 66.6, 65.7, 65.1, 70.0,
]  # fmt: skip
EMOTION = np.array(
    [float(r["value"]) for r in example("freq_friedman")]
).reshape(8, 4)  # fmt: skip
BLOCKS = [[3, 1, 2, 2], [5, 5, 1, 4], [2, 2, 2, 7], [6, 1, 6, 8], [4, 4, 9, 2]]

CASES: dict[str, Callable[[], Answer]] = {
    "wilcoxon arthritis": lambda: R.wilcoxon(ACTIVE, PLACEBO),
    "wilcoxon arthritis t": lambda: R.wilcoxon(ACTIVE, PLACEBO, "t"),
    "wilcoxon arthritis exact": lambda: R.wilcoxon(ACTIVE, PLACEBO, "exact"),
    "wilcoxon react plain": lambda: R.wilcoxon(STIM_2, STIM_1, correction=False),
    "wilcoxon react t plain": lambda: R.wilcoxon(STIM_2, STIM_1, "t", correction=False),
    "wilcoxon react exact": lambda: R.wilcoxon(STIM_2, STIM_1, "exact"),
    "wilcoxon tall exact": lambda: R.wilcoxon(TALL, WIDE, "exact"),
    "wilcoxon calves": lambda: R.wilcoxon(CALVES["0.04"], CALVES["0"]),
    "wilcoxon calves t": lambda: R.wilcoxon(CALVES["0.04"], CALVES["0"], "t"),
    "shift react 98": lambda: R.hodges_lehmann(STIM_2, STIM_1, confidence=0.98),
    "shift react exact 98": lambda: R.hodges_lehmann(STIM_2, STIM_1, "exact", 0.98),
    "shift tall 95": lambda: R.hodges_lehmann(TALL, WIDE),
    "shift tall 90": lambda: R.hodges_lehmann(TALL, WIDE, confidence=0.9),
    "shift tall exact 95": lambda: R.hodges_lehmann(TALL, WIDE, "exact"),
    "shift tall exact 90": lambda: R.hodges_lehmann(TALL, WIDE, "exact", 0.9),
    "kruskal arthritis": lambda: R.kruskal_wallis([ACTIVE, PLACEBO]),
    "kruskal calves": lambda: R.kruskal_wallis(CALVES),
    "kruskal iris": lambda: R.kruskal_wallis(IRIS),
    "median arthritis": lambda: R.median_test([ACTIVE, PLACEBO]),
    "median calves": lambda: R.median_test(CALVES),
    "van der waerden calves": lambda: R.van_der_waerden(CALVES),
    "jonckheere dose": lambda: R.jonckheere(DOSE),
    "jonckheere stay": lambda: R.jonckheere(STAY),
    "jonckheere tall": lambda: R.jonckheere([TALL, WIDE, [3.3, 6.1, 9.95, 12]]),
    "signed rank large": lambda: R.signed_rank(*LARGE),
    "signed rank large normal": lambda: R.signed_rank(
        LARGE[1], LARGE[0], method="normal"
    ),
    "signed rank small": lambda: R.signed_rank(*SMALL),
    "signed rank scores": lambda: R.signed_rank(*SCORES),
    "signed rank scores normal": lambda: R.signed_rank(*SCORES, method="normal"),
    "signed rank heights": lambda: R.signed_rank(HEIGHTS, center=66),
    "sign large": lambda: R.sign_test(*LARGE),
    "sign small": lambda: R.sign_test(*SMALL),
    "sign scores": lambda: R.sign_test(*SCORES),
    "sign heights": lambda: R.sign_test(HEIGHTS, center=66),
    "friedman emotion": lambda: R.friedman(EMOTION),
    "friedman ties": lambda: R.friedman(BLOCKS),
    "ks arthritis": lambda: R.ks_test(ACTIVE, PLACEBO),
    "ks arthritis exact": lambda: R.ks_test(ACTIVE, PLACEBO, "exact"),
    "ks tall exact": lambda: R.ks_test(TALL, WIDE, "exact"),
    "ansari tall": lambda: R.ansari_bradley(TALL, WIDE),
    "ansari react": lambda: R.ansari_bradley(STIM_1, STIM_2),
    "mood tall": lambda: R.mood_test(TALL, WIDE),
    "mood react": lambda: R.mood_test(STIM_1, STIM_2),
}


def read(answer: Answer, element: str) -> float:
    if element in answer.more:
        return float(answer.more[element])
    return float(getattr(answer, element))


@pytest.mark.parametrize(
    "row", ROWS, ids=[f"{r['test']}-{r['element']}-{r['source']}" for r in ROWS]
)
def test_expected(row: dict[str, str]) -> None:
    got = read(CASES[row["test"]](), row["element"])
    assert got == pytest.approx(
        float(row["value"]), rel=0, abs=float(row["tolerance"])
    ), row["citation"]


def test_every_case_has_an_expected_value() -> None:
    assert set(CASES) == {r["test"] for r in ROWS}


# ---- Exact tests against every possibility ----------------------------------


@pytest.mark.parametrize("seed", range(6))
def test_exact_tests_count_every_division(seed: int) -> None:
    rng = np.random.default_rng(seed)
    m, n = int(rng.integers(2, 6)), int(rng.integers(2, 6))
    joined = rng.integers(0, 5, m + n).astype(float)
    if joined.min() == joined.max():
        joined[0] += 1
    x, y = joined[:m], joined[m:]
    ranks = R._ranks(joined)
    centre = m * (m + n + 1) / 2
    seen, one_sided, distance = [], [], []
    d = R.ks_test(x, y).statistic or 0
    rest = set(range(m + n))
    for chosen in itertools.combinations(range(m + n), m):
        total = ranks[list(chosen)].sum() - centre
        seen.append(abs(total) >= abs(ranks[:m].sum() - centre) - 1e-9)
        up = ranks[:m].sum() > centre
        one_sided.append(
            total >= ranks[:m].sum() - centre - 1e-9
            if up
            else total <= ranks[:m].sum() - centre + 1e-9
        )
        other = joined[list(rest - set(chosen))]
        distance.append(
            (R.ks_test(joined[list(chosen)], other).statistic or 0) >= d - 1e-9
        )
    a = R.wilcoxon(x, y, "exact")
    assert a.p_value == pytest.approx(np.mean(seen))
    assert a.more["p_one_sided"] == pytest.approx(np.mean(one_sided))
    assert R.ks_test(x, y, "exact").p_value == pytest.approx(np.mean(distance))


def test_exact_signed_rank_counts_every_sign() -> None:
    d = np.array([1, -2, 2, 3, 3, -4, 5, 7, 7.5])
    ranks = R._ranks(np.abs(d))
    middle = ranks.sum() / 2
    seen = abs(ranks[d > 0].sum() - middle)
    count = [
        abs(ranks[np.array(s) == 1].sum() - middle) >= seen - 1e-9
        for s in itertools.product((0, 1), repeat=len(d))
    ]
    assert R.signed_rank(d).p_value == pytest.approx(np.mean(count))


def test_the_exact_interval_belongs_to_the_exact_test() -> None:
    """A shift just inside the interval is not rejected, one just outside is."""
    a = R.hodges_lehmann(TALL, WIDE, "exact")
    assert a.conf_low is not None and a.conf_high is not None
    for edge, inside in ((a.conf_low, 1e-6), (a.conf_high, -1e-6)):
        for step, rejected in ((inside, False), (-inside, True)):
            moved = np.array(TALL) - edge - step
            p = R.wilcoxon(moved, WIDE, "exact").p_value
            assert p is not None and (p <= 0.05) is rejected


@pytest.mark.parametrize("size", [21, 30, 1200])
def test_everybody_changes_by_the_same(size: int) -> None:
    """The t approximation divides by 0 here. All 2**size signs give the p-value."""
    for change in (1, -0.1):
        a = R.signed_rank([change] * size)
        assert a.p_value == pytest.approx(2.0 ** (1 - size))
        assert "Exact" in (a.method or "") and "equal" in (a.note or "")
        assert math.isnan(R.signed_rank([change] * size, method="t").p_value or 0)


def test_a_large_value_does_not_hide_the_small_changes() -> None:
    after = [1e10, 0.0002, 0.0004, 0.0003]
    before = [1e10 - 1, 0.0001, 0.0001, 0.0001]
    assert R.signed_rank(after, before).more["n_not_zero"] == 4
    assert R.sign_test(after, before).more["up"] == 4
    # The same change at another height is still the same change.
    a = R.signed_rank([1000.3, 0.6, 0.9], [1000.0, 0.3, 0.4])
    b = R.signed_rank([1, 1, 2])
    assert a.more == b.more
    a = R.signed_rank([1000.3, 0.3, 0.9], [1000.0, 0.6, 0.4])
    assert a.more["rank_sum_plus"] == 4.5


def test_an_infinite_value_has_a_rank_too() -> None:
    a = R.signed_rank([1, 2, math.inf, math.inf], [0, 0, 0, math.inf])
    assert (a.more["n_not_zero"], a.p_value) == (3, 0.25)


def test_friedman_reads_every_kind_of_data_frame() -> None:
    columns = {"a": [1, 2, None, 5], "b": [1, 3, 4, 7]}
    want = R.friedman([[1, 1], [2, 3], [5, 7]])
    for frame in (
        pd.DataFrame(columns),
        pd.DataFrame(columns, dtype="Int64"),
        pl.DataFrame(columns),
    ):
        a = R.friedman(frame)
        assert (a.p_value, a.n) == (want.p_value, 3)


# ---- Rules that always hold -------------------------------------------------


@pytest.mark.parametrize("method", ["normal", "t"])
def test_swapping_flips_z(method: str) -> None:
    one, two = R.wilcoxon(TALL, WIDE, method), R.wilcoxon(WIDE, TALL, method)
    assert two.statistic == pytest.approx(-(one.statistic or 0))
    assert two.p_value == pytest.approx(one.p_value)
    assert (R.wilcoxon([4, 5, 6], [1, 2, 3], method).statistic or 0) > 0


def test_the_exact_shift_names_its_other_method() -> None:
    many = list(range(500))
    with pytest.raises(InputError, match='Write method="asymptotic"'):
        R.hodges_lehmann(many, many, "exact")
    with pytest.raises(InputError, match='Write method="normal"'):
        R.wilcoxon(many, many, "exact")


def test_swapping_does_not_change_the_exact_p() -> None:
    one, two = (
        R.wilcoxon(STIM_1, STIM_2, "exact"),
        R.wilcoxon(STIM_2, STIM_1, "exact"),
    )
    assert one.p_value == pytest.approx(two.p_value)
    assert one.more["p_one_sided"] == pytest.approx(two.more["p_one_sided"])


@pytest.mark.parametrize("method", ["asymptotic", "exact"])
def test_swapping_flips_the_shift(method: str) -> None:
    for x, y in ((TALL, WIDE), (STIM_1, STIM_2), (STIM_1, STIM_2[:5])):
        one, two = R.hodges_lehmann(x, y, method), R.hodges_lehmann(y, x, method)
        assert two.estimate == pytest.approx(-(one.estimate or 0))
        assert two.conf_low == pytest.approx(-(one.conf_high or 0))
        assert two.conf_high == pytest.approx(-(one.conf_low or 0))


def test_other_signs() -> None:
    assert (R.signed_rank([3, 4, 5, 6]).statistic or 0) > 0
    assert (R.sign_test([1, 2, 3], [2, 3, 4]).statistic or 0) < 0
    assert (R.jonckheere([[1, 2], [3, 4], [5, 6]]).statistic or 0) > 0
    assert (R.jonckheere([[5, 6], [3, 4], [1, 2]]).statistic or 0) < 0
    narrow, broad = [4, 5, 6, 5.5], [-9, 0, 11, 22]
    assert (R.mood_test(broad, narrow).statistic or 0) > 0
    assert (R.ansari_bradley(broad, narrow).statistic or 0) < 0
    assert R.median_test([[1, 2, 3], [4, 5, 6]]).more["z"] < 0


def test_more_confidence_gives_a_wider_interval() -> None:
    for method in ("asymptotic", "exact"):
        narrow = R.hodges_lehmann(CALVES["0.04"], CALVES["0"], method, 0.90)
        wide = R.hodges_lehmann(CALVES["0.04"], CALVES["0"], method, 0.99)
        assert wide.conf_low < narrow.conf_low < narrow.conf_high < wide.conf_high  # type: ignore[operator]


def test_equal_changes_are_equal_ranks() -> None:
    # 3.3 - 3.0 is not 0.6 - 0.3 on a computer.
    assert 3.3 - 3.0 != 0.6 - 0.3
    a = R.signed_rank([3.3, 0.3, 9], [3.0, 0.6, 1])
    assert a.more["rank_sum_plus"] == 4.5
    assert R.signed_rank([0.3, 2], [0.1 + 0.2, 1]).more["n_not_zero"] == 1


def test_the_rule_of_sas_for_the_signed_rank_test() -> None:
    d = np.arange(1, 21) - 5.5
    assert R.signed_rank(d).p_value == R.signed_rank(d, method="exact").p_value
    d = np.arange(1, 22) - 5.5
    assert R.signed_rank(d).p_value == R.signed_rank(d, method="t").p_value
    assert "Exact" not in (R.signed_rank(d).method or "")


# ---- Hard cases -------------------------------------------------------------

ODD: list[tuple[list[Any], list[Any]]] = [
    ([], []),
    ([], [1, 2, 3]),
    ([5, 5, 5], [5, 5, 5]),
    ([None], [1, 2]),
]
TWO: list[Callable[[Any, Any], Answer]] = [
    R.wilcoxon,
    lambda x, y: R.wilcoxon(x, y, "exact"),
    lambda x, y: R.wilcoxon(x, y, "t"),
    lambda x, y: R.kruskal_wallis([x, y]),
    lambda x, y: R.median_test([x, y]),
    lambda x, y: R.van_der_waerden([x, y]),
    lambda x, y: R.jonckheere([x, y]),
    R.ansari_bradley,
    R.mood_test,
]


@pytest.mark.parametrize("test", TWO)
@pytest.mark.parametrize(("x", "y"), ODD)
def test_odd_data_give_nan(test: Any, x: list[Any], y: list[Any]) -> None:
    a = test(x, y)
    assert math.isnan(a.p_value) and math.isnan(a.statistic)


@pytest.mark.parametrize("test", [*TWO, R.ks_test, R.hodges_lehmann])
def test_one_value_in_each_group(test: Any) -> None:
    a = test([1], [2])
    p = a.p_value
    assert p is None or 0 <= p <= 1 or math.isnan(p)


def test_odd_data_and_the_shift() -> None:
    for method in ("asymptotic", "exact"):
        for x, y in ODD:
            a = R.hodges_lehmann(x, y, method)
            assert math.isnan(a.conf_low or 0) and math.isnan(a.conf_high or 0)
        a = R.hodges_lehmann([1, 2], [3, 5], method)
        assert a.estimate == -2.5
        assert math.isnan(a.conf_low or 0) and "Too few" in (a.note or "")
    assert R.hodges_lehmann([5, 5], [5, 5]).estimate == 0


def test_odd_data_and_ks() -> None:
    assert math.isnan(R.ks_test([], [1]).p_value or 0)
    for method in ("asymptotic", "exact"):
        assert R.ks_test([5, 5], [5, 5, 5], method).p_value == 1


@pytest.mark.parametrize("method", ["sas", "exact", "t", "normal"])
def test_odd_data_and_one_group(method: str) -> None:
    for x in ([], [None], [0, 0]):
        a = R.signed_rank(x, method=method)
        assert math.isnan(a.p_value or 0)
    a = R.signed_rank([4], method=method)
    assert a.p_value is not None
    assert math.isnan(a.p_value) or a.p_value == 1 or method == "normal"
    assert math.isnan(R.sign_test([0, 0]).p_value or 0)
    assert R.sign_test([1]).p_value == 1


def test_friedman_leaves_out_incomplete_subjects() -> None:
    a = R.friedman([*EMOTION.tolist(), [1, None, 2, 3]])
    assert a.p_value == R.friedman(EMOTION).p_value
    assert (a.n, a.note) == (8, "Excluded: 1 subject with incomplete data.")
    assert math.isnan(R.friedman([[1, 1], [2, 2]]).p_value or 0)
    assert math.isnan(R.friedman([[None, 1]]).p_value or 0)
    assert math.isnan(R.friedman([]).p_value or 0)


def test_an_empty_group_is_left_out_and_named() -> None:
    a = R.kruskal_wallis({"A": TALL, "B": [], "C": WIDE})
    assert a.p_value == R.kruskal_wallis([TALL, WIDE]).p_value
    assert (a.df, a.note) == (1, "Excluded (no values): B.")
    b = R.jonckheere({"A": TALL, "B": [], "C": WIDE})
    assert b.p_value == R.jonckheere([TALL, WIDE]).p_value
    assert b.note == a.note


def test_two_groups_agree() -> None:
    z = R.wilcoxon(ACTIVE, PLACEBO, correction=False)
    assert R.kruskal_wallis([ACTIVE, PLACEBO]).p_value == pytest.approx(z.p_value)
    # The trend over two groups is the same test, with the later group first.
    j = R.jonckheere([PLACEBO, ACTIVE])
    assert j.statistic == pytest.approx(z.statistic)


@pytest.mark.parametrize(
    ("call", "says"),
    [
        (lambda: R.wilcoxon([1], [2], "asymptotic"), "method= must be one of"),
        (lambda: R.hodges_lehmann([1], [2], "normal"), "method= must be one of"),
        (lambda: R.hodges_lehmann([1], [2], confidence=95), "confidence= is a share"),
        (lambda: R.signed_rank([1], method="a"), "method= must be one of"),
        (lambda: R.ks_test([1], [2], "a"), "method= must be one of"),
        (lambda: R.signed_rank([1, 2], [1]), "x has 2 values and y has 1"),
        (lambda: R.friedman([[1, 2], [1, 2, 3]]), "one row for each subject"),
        (lambda: R.friedman(5), "one row for each subject"),
        (lambda: R.signed_rank([1, 2], center=math.nan), "center= is a number"),
        (lambda: R.sign_test([1, 2], center="66"), "center= is a number, not '66'"),
        (lambda: R.kruskal_wallis([[1, 2]]), "two or more groups"),
        (
            lambda: R.wilcoxon(range(900), range(900), "exact"),
            "900 and 900 values. Write method=\"normal\"",
        ),
        (lambda: R.signed_rank(range(1, 5000), method="exact"), 'method="t"'),
        (lambda: R.ks_test(range(20000), range(9, 20009), "exact"), '"asymptotic"'),
    ],
)  # fmt: skip
def test_errors_help(call: Callable[[], Any], says: str) -> None:
    with pytest.raises(InputError, match=says):
        call()


def test_large_data() -> None:
    rng = np.random.default_rng(5)
    x, y = rng.normal(1, 1, 100_000).round(3), rng.normal(0, 1, 100_000).round(3)
    start = time.perf_counter()
    R.wilcoxon(x, y)
    R.kruskal_wallis([x, y])
    R.jonckheere([x, y])
    R.ks_test(x, y)
    assert time.perf_counter() - start < 1
    start = time.perf_counter()
    a = R.hodges_lehmann(x, y)
    assert time.perf_counter() - start < 5
    assert a.conf_low is not None and a.conf_high is not None
    assert a.conf_low < 1 < a.conf_high


def test_the_large_shift_is_the_same_as_the_small_way() -> None:
    rng = np.random.default_rng(5)
    x, y = rng.normal(1, 1, 2500).round(2), rng.normal(0, 1, 2000).round(2)
    places = [1, 17, 2_000_000, 2_500_000, 2_500_001, 5_000_000]
    every = np.sort(np.subtract.outer(x, y).ravel())
    got = R._kth_differences(x, y, places)
    assert got == pytest.approx([every[k - 1] for k in places], abs=1e-12)


def test_groups_without_names_are_called_by_place() -> None:
    assert read_groups([[1], [2]])[0] == [0, 1]


def test_exports_and_catalogue() -> None:
    calls = " ".join(e.direct for e in R.CATALOGUE)
    for name in R.__all__:
        assert f"ts.stat.{name}(" in calls, name
