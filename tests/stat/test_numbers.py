"""Numbers of one column and tests for means, against SAS output and R.

``validation/expected/numbers.csv`` holds what must come out. See
``validation/derive/numbers.R`` for the sources.
"""

from __future__ import annotations

import csv
import math
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest

from tabular_summary._errors import InputError
from tabular_summary.stat import numbers as N
from tabular_summary.stat._answer import Answer

EXPECTED = Path(__file__).parents[2] / "validation/expected/numbers.csv"
ROWS = list(csv.DictReader(EXPECTED.read_text().splitlines()))


def floats(text: str) -> list[float]:
    return [float(v) for v in text.split()]


HEIGHTS = floats("""
    64.1 60.9 64.1 64.7 66.7 65.0 63.7 67.4 64.9 63.7 64.0 67.5 62.8 63.9 65.9 62.3
    64.1 60.6 68.6 68.6 63.7 63.0 64.7 68.2 66.7 62.8 64.0 64.1 62.1 62.9 62.7 60.9
    61.6 64.6 65.7 66.6 66.7 66.0 68.5 64.4 60.5 63.0 60.0 61.6 64.3 60.2 63.5 64.7
    66.0 65.1 63.6 62.0 63.6 65.8 66.0 65.4 63.5 66.3 66.2 67.5 65.8 63.1 65.8 64.4
    64.0 64.9 65.7 61.0 64.1 65.5 68.6 66.6 65.7 65.1 70.0""")
SYSTOLIC = floats("""
    120 96 100 120 140 120 165 110 119 125 133 108 110 130 120 134 118 122 122 122
    112 122""")
AIRCRAFT = floats("""
    -.00653 0.00141 -.00702 -.00734 -.00649 -.00601 -.00631 -.00148 -.00731 -.00764
    -.00275 -.00497 -.00741 -.00673 -.00573 -.00629 -.00671 -.00246 -.00222 -.00807
    -.00621 -.00785 -.00544 -.00511 -.00138 -.00609 0.00038 -.00758 -.00731
    -.00455""")
COURT = floats("43 90 84 87 116 95 86 99 93 92 121 71 66 98 79 102 60 112 105 98")
WOMEN = floats("75 76 80 77 80 77 73")
MEN = floats("82 80 85 85 78 87 82")
CONTROLLED = floats("45 62 96 128 120 99 28 50 109 115 39 96 87 100 76 80")
CONTINUOUS = floats("94 12 26 89 88 96 85 130 75 54 112 69 104 95 53 21")
BEFORE = floats("120 124 130 118 140 128 140 135 126 130 126 127")
AFTER = floats("128 131 131 127 132 125 141 137 118 132 129 135")
TEST_AUC = floats("""103.4 59.92 68.17 94.54 69.48 72.17 74.37 84.44 96.74 94.26
    48.52 95.68""")
REF_AUC = floats("""90.11 77.71 77.71 97.51 58.21 101.3 79.84 96.06 89.30 97.22
    61.62 85.80""")
POINTS = floats("12 12 12 23 20 14 14 20 20 29 14 20 20 20")
SMELL = [
    floats("""1.381 1.322 1.162 1.275 1.381 1.275 1.322 1.492 1.322 1.381 1.162 1.013
    1.322 1.322 1.275 1.492 1.322 1.322 1.492 1.322 1.381 1.234 1.162 1.381 1.381
    1.381 1.322 1.381 1.322 1.381 1.275 1.492 1.275 1.322 1.275 1.381 1.234 1.105"""),
    floats("""1.234 1.234 1.381 1.322 1.492 1.234 1.381 1.381 1.492 1.492 1.275 1.492
    1.381 1.492 1.322 1.275 1.275 1.275 1.322 1.492 1.381 1.322 1.492 1.196 1.322
    1.275 1.234 1.322 1.098 1.322 1.381 1.275 1.492 1.492 1.381 1.196"""),
    floats("""1.381 1.381 1.492 1.492 1.492 1.098 1.492 1.381 1.234 1.234 1.129 1.069
    1.234 1.322 1.275 1.230 1.234 1.234 1.322 1.322 1.381"""),
    floats("""1.322 1.381 1.381 1.322 1.234 1.234 1.234 1.381 1.322 1.275 1.275 1.492
    1.234 1.098 1.322 1.129 0.687 1.322 1.322 1.234 1.129 1.492 0.810 1.234 1.381
    1.040 1.381 1.381 1.129 1.492 1.129 1.098 1.275 1.322 1.234 1.196 1.234 0.585
    0.785 1.275 1.322 0.712 0.810"""),
    floats("""1.322 1.234 1.381 1.275 1.275 1.322 1.162 0.909 0.502 1.234 1.322 1.196
    0.859 1.196 1.381 1.322 1.234 1.275 1.162 1.162 0.585 1.013 0.960 0.662 1.129
    0.531 1.162 0.737 1.098 1.162 1.040 0.558 0.960 1.098 0.884 1.162 1.098 0.859
    1.275 1.162 0.785 0.859"""),
]
FITNESS = np.array(
    floats("""
    89.47 44.609 11.37 75.07 45.313 10.07 85.84 54.297 8.65 68.15 59.571 8.17
    89.02 49.874 nan 77.45 44.811 11.63 75.98 45.681 11.95 81.19 49.091 10.85
    81.42 39.442 13.08 81.87 60.055 8.63 73.03 50.541 10.13 87.66 37.388 14.03
    66.45 44.754 11.12 79.15 47.273 10.60 83.12 51.855 10.33 81.42 49.156 8.95
    69.63 40.836 10.95 77.91 46.672 10.00 91.63 46.774 10.25 73.37 nan 10.08
    73.37 39.407 12.63 79.38 46.080 11.17 76.32 45.441 9.63 70.87 54.625 8.92
    67.25 45.118 11.08 91.63 39.203 12.88 73.71 45.790 10.47 59.08 50.545 9.93
    76.32 nan nan 61.24 47.920 11.50 82.78 47.467 10.50""")
).reshape(-1, 3)
WEIGHT, OXYGEN, RUNTIME = FITNESS.T
DOSE = np.repeat([0, 0, 1, 1, 2, 2, 3, 3, 4, 4], [26, 6, 26, 7, 23, 9, 18, 14, 9, 23])
ADVERSE = np.repeat([0, 1] * 5, [26, 6, 26, 7, 23, 9, 18, 14, 9, 23])


def ranks(size: int) -> dict[str, float]:
    return N.median_ci(np.arange(1, size + 1)).more


def table_p(kind: str, value: str, size: str) -> dict[str, float]:
    return {"p_value": getattr(N, f"_{kind}_p")(float(value), int(size))[0]}


CASES: dict[str, Callable[[], Any]] = {
    "systolic": lambda: N.calculate(SYSTOLIC, WORDS),
    "systolic mad scaled": lambda: {"value": N.mad(SYSTOLIC, scaled=True)},
    "aircraft": lambda: N.calculate(AIRCRAFT, WORDS),
    "heights": lambda: N.calculate(HEIGHTS, WORDS),
    "test auc": lambda: N.calculate(TEST_AUC, WORDS),
    "mean ci heights": lambda: N.mean_ci(HEIGHTS),
    "mean ci heights 90": lambda: N.mean_ci(HEIGHTS, 0.9),
    "sd ci heights": lambda: N.sd_ci(HEIGHTS),
    "sd ci heights 90": lambda: N.sd_ci(HEIGHTS, 0.9),
    "sd ci women": lambda: N.sd_ci(WOMEN),
    "sd ci court 90": lambda: N.sd_ci(COURT, 0.9),
    "median ci heights 90": lambda: N.median_ci(HEIGHTS, 0.9),
    "median ranks 500": lambda: ranks(500),
    "median ranks 100": lambda: ranks(100),
    "geometric mean ci auc 95": lambda: N.geometric_mean_ci(TEST_AUC),
    "geometric mean ci auc 90": lambda: N.geometric_mean_ci(TEST_AUC, 0.9),
    "t golf": lambda: N.t_test(WOMEN, MEN),
    "t golf 90": lambda: N.t_test(WOMEN, MEN, confidence=0.9),
    "t golf equal": lambda: N.t_test(WOMEN, MEN, equal_variances=True),
    "t golf equal 90": lambda: N.t_test(
        WOMEN, MEN, equal_variances=True, confidence=0.9
    ),
    "t graze": lambda: N.t_test(CONTINUOUS, CONTROLLED),
    "t graze equal": lambda: N.t_test(CONTINUOUS, CONTROLLED, equal_variances=True),
    "t pressure": lambda: N.t_test(BEFORE, AFTER, paired=True),
    "t pressure 90": lambda: N.t_test(BEFORE, AFTER, paired=True, confidence=0.9),
    "t court": lambda: N.t_test(COURT, mean=80, confidence=0.8),
    "ratio auc": lambda: N.geometric_mean_ratio(TEST_AUC, REF_AUC, paired=True),
    "ratio auc 90": lambda: N.geometric_mean_ratio(
        TEST_AUC, REF_AUC, paired=True, confidence=0.9
    ),
    "ratio auc 0.8": lambda: N.geometric_mean_ratio(
        TEST_AUC, REF_AUC, paired=True, ratio=0.8
    ),
    "ratio auc 1.25": lambda: N.geometric_mean_ratio(
        TEST_AUC, REF_AUC, paired=True, ratio=1.25
    ),
    "ratio auc unpaired 90": lambda: N.geometric_mean_ratio(
        TEST_AUC, REF_AUC, confidence=0.9
    ),
    "anova smell": lambda: N.anova(SMELL),
    "welch smell": lambda: N.welch_anova(SMELL),
    "levene smell": lambda: N.equal_variances(SMELL, "levene"),
    "levene absolute smell": lambda: N.equal_variances(SMELL, "levene absolute"),
    "brown-forsythe smell": lambda: N.equal_variances(SMELL, "brown-forsythe"),
    "bartlett smell": lambda: N.equal_variances(SMELL, "bartlett"),
    "folded f golf": lambda: N.equal_variances([WOMEN, MEN]),
    "folded f graze": lambda: N.equal_variances([CONTROLLED, CONTINUOUS]),
    "cohen golf 95": lambda: N.effect_size(WOMEN, MEN),
    "cohen golf 90": lambda: N.effect_size(WOMEN, MEN, confidence=0.9),
    "cohen graze": lambda: N.effect_size(CONTROLLED, CONTINUOUS),
    "hedges golf 95": lambda: N.effect_size(WOMEN, MEN, "hedges"),
    "hedges golf 90": lambda: N.effect_size(WOMEN, MEN, "hedges", 0.9),
    "glass golf 95": lambda: N.effect_size(WOMEN, MEN, "glass"),
    "glass golf 90": lambda: N.effect_size(WOMEN, MEN, "glass", 0.9),
    "smd golf": lambda: N.standardized_difference(WOMEN, MEN),
    "smd golf 95": lambda: N.standardized_difference(WOMEN, MEN),
    "smd golf 90": lambda: N.standardized_difference(WOMEN, MEN, 0.9),
    "smd shares 3": lambda: N.standardized_difference_shares([20, 45, 10], [35, 30, 5]),
    "smd shares 2": lambda: N.standardized_difference_shares([20, 55], [35, 35]),
    "pearson weight oxygen": lambda: N.correlation(WEIGHT, OXYGEN),
    "pearson weight runtime": lambda: N.correlation(WEIGHT, RUNTIME),
    "pearson oxygen runtime": lambda: N.correlation(OXYGEN, RUNTIME),
    "pearson plain 95": lambda: N.correlation(WEIGHT, OXYGEN, bias_adjusted=False),
    "pearson plain 90": lambda: N.correlation(
        WEIGHT, OXYGEN, bias_adjusted=False, confidence=0.9
    ),
    "spearman weight oxygen": lambda: N.correlation(WEIGHT, OXYGEN, "spearman"),
    "spearman weight runtime": lambda: N.correlation(WEIGHT, RUNTIME, "spearman"),
    "spearman oxygen runtime": lambda: N.correlation(OXYGEN, RUNTIME, "spearman"),
    "kendall weight oxygen": lambda: N.correlation(WEIGHT, OXYGEN, "kendall"),
    "kendall weight oxygen 95": lambda: N.correlation(WEIGHT, OXYGEN, "kendall"),
    "kendall weight oxygen 90": lambda: N.correlation(
        WEIGHT, OXYGEN, "kendall", confidence=0.9
    ),
    "kendall weight runtime": lambda: N.correlation(WEIGHT, RUNTIME, "kendall"),
    "kendall oxygen runtime": lambda: N.correlation(OXYGEN, RUNTIME, "kendall"),
    "kendall ties": lambda: N.correlation(SYSTOLIC[:-1], SYSTOLIC[1:], "kendall"),
    "kendall pain": lambda: N.correlation(ADVERSE, DOSE, "kendall"),
}
for short, x in {"aircraft": AIRCRAFT, "heights": HEIGHTS, "points": POINTS}.items():
    CASES[f"shapiro {short}"] = lambda x=x: N.normality(x)
    CASES[f"ks {short}"] = lambda x=x: N.normality(x, "kolmogorov-smirnov")
    CASES[f"cvm {short}"] = lambda x=x: N.normality(x, "cramer-von mises")
    CASES[f"ad {short}"] = lambda x=x: N.normality(x, "anderson-darling")
for name in {r["test"] for r in ROWS if r["test"][:4] in ("ks p", "cvm ", "ad p")}:
    kind, _, *rest = name.split()
    if len(rest) == 2:
        CASES[name] = lambda kind=kind, rest=rest: table_p(kind, rest[1], rest[0])
WORDS = sorted(
    {r["element"] for r in ROWS if r["test"] in ("systolic", "aircraft", "test auc")}
)


def read(answer: Any, element: str) -> float:
    if isinstance(answer, dict):
        return float(answer[element])
    if element in answer.more:
        return float(answer.more[element])
    return float(getattr(answer, element))


@pytest.mark.parametrize(
    "row",
    ROWS,
    ids=[f"{r['test']}-{r['element']}-{r['source']}" for r in ROWS],
)
def test_expected(row: dict[str, str]) -> None:
    got = read(CASES[row["test"]](), row["element"])
    assert got == pytest.approx(
        float(row["value"]), rel=0, abs=float(row["tolerance"])
    ), row["citation"]


def test_every_case_has_an_expected_value() -> None:
    assert set(CASES) == {r["test"] for r in ROWS}


# ---- Rules that always hold -------------------------------------------------

BOTH_WAYS: list[Callable[[Any, Any], Answer]] = [
    N.t_test,
    lambda x, y: N.t_test(x, y, equal_variances=True),
    lambda x, y: N.t_test(x, y, paired=True),
    N.effect_size,
    lambda x, y: N.effect_size(x, y, "hedges"),
    N.standardized_difference,
]


@pytest.mark.parametrize("test", BOTH_WAYS)
def test_swapping_the_groups_flips_the_sign(test: Any) -> None:
    one, two = test(WOMEN, MEN), test(MEN, WOMEN)
    assert one.estimate < 0
    assert two.estimate == pytest.approx(-one.estimate)
    assert two.conf_low == pytest.approx(-one.conf_high)
    assert two.p_value == (one.p_value and pytest.approx(one.p_value))


@pytest.mark.parametrize("equal", [False, True])
def test_another_value_to_test_against(equal: bool) -> None:
    """The same as moving the first group by it. The interval does not move."""
    plain = N.t_test(WOMEN, MEN, equal_variances=equal)
    got = N.t_test(WOMEN, MEN, equal_variances=equal, mean=3)
    moved = N.t_test([v - 3 for v in WOMEN], MEN, equal_variances=equal)
    assert got.statistic == pytest.approx(moved.statistic)
    assert got.p_value == pytest.approx(moved.p_value)
    assert got.p_value != pytest.approx(plain.p_value)
    assert (got.estimate, got.conf_low) == (plain.estimate, plain.conf_low)
    ratio = N.geometric_mean_ratio(TEST_AUC, REF_AUC, ratio=0.8, equal_variances=equal)
    moved = N.geometric_mean_ratio(
        [v / 0.8 for v in TEST_AUC], REF_AUC, equal_variances=equal
    )
    assert ratio.p_value == pytest.approx(moved.p_value)


def test_mode() -> None:
    assert N.mode([4, 7, 7, 2]) == 7
    assert N.mode([5, 5, 3, 3, 9]) == 3
    assert math.isnan(N.mode([1, 2, 3]))


def test_swapping_turns_a_ratio_over() -> None:
    one = N.geometric_mean_ratio(TEST_AUC, REF_AUC)
    two = N.geometric_mean_ratio(REF_AUC, TEST_AUC)
    assert one.estimate is not None and one.estimate < 1
    assert two.estimate == pytest.approx(1 / one.estimate)
    assert one.conf_high is not None
    assert two.conf_low == pytest.approx(1 / one.conf_high)


@pytest.mark.parametrize(
    "of",
    [
        lambda c: N.mean_ci(HEIGHTS, c),
        lambda c: N.median_ci(HEIGHTS, c),
        lambda c: N.geometric_mean_ci(HEIGHTS, c),
        lambda c: N.sd_ci(HEIGHTS, c),
        lambda c: N.t_test(WOMEN, MEN, confidence=c),
        lambda c: N.t_test(WOMEN, MEN, paired=True, confidence=c),
        lambda c: N.geometric_mean_ratio(TEST_AUC, REF_AUC, confidence=c),
        lambda c: N.effect_size(WOMEN, MEN, confidence=c),
        lambda c: N.standardized_difference(WOMEN, MEN, c),
        lambda c: N.standardized_difference_shares([1, 9], [5, 5], c),
        lambda c: N.correlation(WEIGHT, OXYGEN, confidence=c),
        lambda c: N.correlation(WEIGHT, OXYGEN, "spearman", confidence=c),
        lambda c: N.correlation(WEIGHT, OXYGEN, "kendall", confidence=c),
    ],
)
def test_more_confidence_gives_a_wider_interval(of: Any) -> None:
    narrow, wide = of(0.90), of(0.99)
    assert wide.conf_low < narrow.conf_low < narrow.conf_high < wide.conf_high
    assert (narrow.confidence, wide.confidence) == (0.90, 0.99)


def test_an_interval_and_its_p_value_agree() -> None:
    a = N.t_test(WOMEN, MEN)
    assert a.p_value is not None
    edge = N.t_test(WOMEN, MEN, confidence=1 - a.p_value)
    assert edge.conf_high == pytest.approx(0, abs=1e-9)


def test_calculate_gives_the_same_as_the_single_functions() -> None:
    singles = {
        "n": N.n, "missing": N.missing, "mean": N.mean, "sd": N.sd, "se": N.se,
        "variance": N.variance, "sum": N.total, "median": N.median, "q1": N.q1,
        "q3": N.q3, "iqr": N.iqr, "min": N.smallest, "max": N.largest,
        "range": N.value_range, "cv": N.cv, "mad": N.mad, "mode": N.mode,
        "trimmed mean": N.trimmed_mean, "geometric mean": N.geometric_mean,
        "geometric sd": N.geometric_sd, "geometric se": N.geometric_se,
        "geometric cv": N.geometric_cv, "skewness": N.skewness,
        "kurtosis": N.kurtosis,
    }  # fmt: skip
    intervals = {
        "mean ci": N.mean_ci, "median ci": N.median_ci, "sd ci": N.sd_ci,
        "geometric mean ci": N.geometric_mean_ci,
    }  # fmt: skip
    x = [*SYSTOLIC, None]
    every = N.describe(x, 0.9)
    assert list(every) == list(N.WORDS)
    for word, value in every.items():
        if word in singles:
            assert singles[word](x) == value, word
        elif word in intervals:
            a = intervals[word](x, 0.9)
            assert (a.conf_low, a.conf_high) == value, word
        else:
            assert N.quantile(x, float(word[1:]) / 100) == value, word
    assert every["missing"] == 1


def test_the_quantile_tolerance() -> None:
    # 0.07 * 100 is 7.000000000000001 on a computer; the answer lies between two.
    assert 0.07 * 100 != 7
    assert N.quantile(range(1, 101), 0.07) == 7.5
    assert N.calculate(range(1, 101), ["p7"]) == {"p7": 7.5}
    assert N.quantile([3, 1, 2], 0) == 1
    assert N.quantile([3, 1, 2], 1) == 3


def test_quantiles_against_whole_numbers() -> None:
    for size in range(1, 60):
        x = np.arange(1, size + 1)
        for percent in range(101):
            whole, rest = divmod(size * percent, 100)
            low, high = max(whole, 1), min(whole + 1, size)
            want = high if rest else (low + high) / 2
            assert N.quantile(x, percent / 100) == want


def test_the_interval_of_the_median_covers_enough() -> None:
    from scipy.stats import binom

    for size in range(6, 80):
        more = N.median_ci(np.arange(size), 0.95).more
        low, high = more["rank_low"], more["rank_high"]
        covered = sum(binom.pmf(k, size, 0.5) for k in range(low, high))
        assert covered == pytest.approx(more["coverage"])
        assert covered >= 0.95
        shorter = [
            sum(binom.pmf(k, size, 0.5) for k in range(at, at + high - low - 1))
            for at in range(1, size)
        ]
        assert max(shorter) < 0.95


def test_label_of() -> None:
    assert N.label_of("sd") == "SD"
    assert [N.label_of(p) for p in ("p1", "p2.5", "p11", "p22", "p33", "p97.5")] == [
        "1st percentile",
        "2.5th percentile",
        "11th percentile",
        "22nd percentile",
        "33rd percentile",
        "97.5th percentile",
    ]
    with pytest.raises(InputError, match="no statistic 'p101'"):
        N.label_of("p101")


# ---- Hard cases -------------------------------------------------------------


@pytest.mark.parametrize("x", [[], [None], [5], [5, 5, 5], [0.1] * 7, [0, 0], [-1, 2]])
def test_describe_does_not_crash(x: list[Any]) -> None:
    got = N.describe(x)
    clean = [v for v in x if v is not None]
    assert got["n"] == len(clean)
    if len(clean) and len(set(clean)) == 1:
        assert got["mean"] == clean[0]
        assert got["geometric mean"] == (clean[0] if clean[0] > 0 else pytest.approx(
            math.nan, nan_ok=True))  # fmt: skip
        low, high = got["mean ci"]  # type: ignore[misc]
        assert math.isnan(low) and math.isnan(high)
    if len(clean) > 1 and len(set(clean)) == 1:
        assert got["sd"] == 0
    if len(clean) == 1:
        assert math.isnan(got["sd"])  # type: ignore[arg-type]


def test_zero_and_below_have_no_geometric_mean() -> None:
    words = [w for w in N.WORDS if w.startswith("geometric") and w[-2:] != "ci"]
    for x in ([0, 1, 2], [-1, 1, 2]):
        assert all(math.isnan(v) for v in N.calculate(x, words).values())  # type: ignore[arg-type]
        a = N.geometric_mean_ratio(x, [1, 2, 3])
        assert math.isnan(a.estimate or 0) and a.note
        assert math.isnan(
            N.geometric_mean_ratio(x, [1, 2, 3], paired=True).estimate or 0
        )
        assert N.geometric_mean_ci(x).note


ODD: list[tuple[list[Any], list[Any]]] = [
    ([], []),
    ([], [1, 2, 3]),
    ([1], [2]),
    ([1], [2, 3, 4]),
    ([5, 5, 5], [5, 5, 5]),
    ([0.1] * 3, [0.3] * 3),
    ([None, None], [1, 2]),
]
TWO: list[Callable[[Any, Any], Answer]] = [
    N.t_test,
    lambda x, y: N.t_test(x, y, equal_variances=True),
    N.geometric_mean_ratio,
    lambda x, y: N.geometric_mean_ratio(x, y, equal_variances=True),
    N.effect_size,
    lambda x, y: N.effect_size(x, y, "hedges"),
    lambda x, y: N.effect_size(x, y, "glass"),
    N.standardized_difference,
    lambda x, y: N.anova([x, y]),
    lambda x, y: N.welch_anova([x, y]),
    lambda x, y: N.equal_variances([x, y]),
    lambda x, y: N.equal_variances([x, y], "levene"),
    lambda x, y: N.equal_variances([x, y], "levene absolute"),
    lambda x, y: N.equal_variances([x, y], "brown-forsythe"),
    lambda x, y: N.equal_variances([x, y], "bartlett"),
]


@pytest.mark.parametrize("test", TWO)
@pytest.mark.parametrize(("x", "y"), ODD)
def test_odd_data_give_nan(test: Any, x: list[Any], y: list[Any]) -> None:
    a = test(x, y)
    enough = len(x) == 1 and len(y) == 3
    if not enough:
        for value in (a.p_value, a.conf_low, a.conf_high, a.statistic):
            assert value is None or math.isnan(value)
    else:
        assert a.p_value is None or 0 <= a.p_value <= 1 or math.isnan(a.p_value)


PAIRED: list[Callable[[Any, Any], Answer]] = [
    lambda x, y: N.t_test(x, y, paired=True),
    N.correlation,
    lambda x, y: N.correlation(x, y, "spearman"),
    lambda x, y: N.correlation(x, y, "kendall"),
]


@pytest.mark.parametrize("test", PAIRED)
@pytest.mark.parametrize(
    ("x", "y"),
    [([], []), ([1], [2]), ([5, 5, 5], [5, 5, 5]), ([None, 1], [1, None])],
)
def test_odd_pairs_give_nan(test: Any, x: list[Any], y: list[Any]) -> None:
    a = test(x, y)
    assert math.isnan(a.p_value) and math.isnan(a.conf_low)


def test_perfect_correlation() -> None:
    for method in ("pearson", "spearman"):
        a = N.correlation([1, 2, 3, 4, 5], [2, 4, 6, 8, 10], method)
        assert (a.estimate, a.p_value) == (1, 0)
        assert math.isnan(a.conf_low or 0)
    assert N.correlation([1, 2, 3], [3, 2, 1], "kendall").estimate == pytest.approx(-1)
    assert N.correlation([1, 2], [3, 2], "kendall").estimate == pytest.approx(-1)


def test_kendall_against_counting_every_pair() -> None:
    rng = np.random.default_rng(7)
    for size in (2, 3, 9, 50):
        x = rng.integers(0, 6, size).astype(float)
        y = rng.integers(0, 4, size).astype(float)
        a, b, agree = N._agreement(x, y)
        by_hand = np.sign(a[:, None] - a) * np.sign(b[:, None] - b)
        assert (agree == by_hand.sum(1)).all()
        assert sorted(zip(a, b, strict=True)) == sorted(zip(x, y, strict=True))


def test_an_empty_group_is_left_out_and_named() -> None:
    with_empty = N.anova({"A": WOMEN, "B": [None], "C": MEN})
    without = N.anova({"A": WOMEN, "C": MEN})
    assert with_empty.p_value == without.p_value
    assert with_empty.df == 1
    assert with_empty.note == "Left out, because empty: B."
    assert list(with_empty.more["means"]) == ["A", "C"]


def test_anova_of_two_groups_is_the_t_test() -> None:
    assert N.anova([WOMEN, MEN]).p_value == pytest.approx(
        N.t_test(WOMEN, MEN, equal_variances=True).p_value
    )
    assert N.welch_anova([WOMEN, MEN]).p_value == pytest.approx(
        N.t_test(WOMEN, MEN).p_value
    )


def test_pairs_with_a_missing_value_are_dropped() -> None:
    a = N.t_test([*AFTER, None, 7], [*BEFORE, 3, None], paired=True)
    b = N.t_test(AFTER, BEFORE, paired=True)
    assert a == b


def test_the_end_of_the_table_is_said() -> None:
    assert "below 0.005" in (N.normality(AIRCRAFT, "anderson-darling").note or "")
    a = N.normality(HEIGHTS, "anderson-darling")
    assert a.p_value == 0.25 and "above 0.25" in (a.note or "")


def test_normality_with_much_data() -> None:
    x = np.random.default_rng(1).normal(size=6000)
    a = N.normality(x)
    assert a.p_value is not None and a.p_value > 0.01
    assert "5000" in (a.note or "")


def test_shares_of_categories() -> None:
    same = N.standardized_difference_shares([10, 20, 0], [20, 40, 0])
    assert same.estimate == 0
    apart = N.standardized_difference_shares([10, 0], [0, 10])
    assert math.isnan(apart.estimate or 0)
    none = N.standardized_difference_shares([0, 0], [3, 4])
    assert math.isnan(none.estimate or 0)
    split = N.standardized_difference_shares([5, 5, 0], [0, 0, 10])
    assert math.isnan(split.estimate or 0)
    a = N.standardized_difference_shares([20, 55], [35, 35])
    b = N.standardized_difference_shares([35, 35], [20, 55])
    assert a.estimate == pytest.approx(-(b.estimate or 0))


def test_effect_size_of_a_large_and_a_strong_study() -> None:
    rng = np.random.default_rng(3)
    x, y = rng.normal(1, 1, 40_000), rng.normal(0, 1, 40_000)
    a = N.effect_size(x, y)
    assert a.estimate is not None and a.conf_low is not None
    error = math.sqrt(2 / 40_000 + a.estimate**2 / (4 * 40_000))
    assert a.conf_low == pytest.approx(a.estimate - 1.959964 * error, abs=1e-5)


def test_equal_changes_are_no_test() -> None:
    """3.3 - 3.0 and 0.6 - 0.3 differ in the last bit. That is no spread."""
    for x, y in (
        ([1.1, 2.2, 3.3], [1.0, 2.1, 3.2]),
        ([3.3, 0.6, 5.3], [3.0, 0.3, 5.0]),
    ):
        a = N.t_test(x, y, paired=True)
        assert math.isnan(a.p_value or 0) and math.isnan(a.conf_low or 0)
        assert a.estimate == pytest.approx(x[0] - y[0])
    a = N.geometric_mean_ratio([2, 4, 6, 10], [1, 2, 3, 5], paired=True)
    assert math.isnan(a.p_value or 0) and a.estimate == pytest.approx(2)
    # A small spread that is real stays.
    a = N.t_test([1.1, 2.2, 3.3 + 1e-12], [1.0, 2.1, 3.2], paired=True)
    assert a.p_value is not None and a.p_value < 0.001
    a = N.t_test([1e9, 0.1, 0.2, 0.4], [1e9, 0.1, 0.2, 0.4 - 1e-8], paired=True)
    assert a.p_value is not None and a.p_value > 0.3


@pytest.mark.parametrize("method", ["levene", "levene absolute", "brown-forsythe"])
def test_equal_distances_are_no_test(method: str) -> None:
    """In every group all values lie equally far from the middle."""
    for groups in (
        [[1.1, 2.3], [0.7, 3.9]],
        [[0.1, 0.3] * 5, [0.1, 0.7] * 5, [0.2, 0.9] * 4],
    ):
        a = N.equal_variances(groups, method)
        assert math.isnan(a.p_value or 0) and math.isnan(a.statistic or 0)


def test_very_large_values_do_not_crash() -> None:
    x, y = np.array([3.1, 2.2, 4.7, 3.3]), np.array([1.0, 2.5, 0.7])
    big, small = N.t_test(x * 1e100, y * 1e100), N.t_test(x, y)
    assert (big.df, big.p_value) == pytest.approx((small.df, small.p_value))
    N.equal_variances([x * 1e100, y * 1e100], "levene")
    a = N.geometric_mean_ci([1, 10], confidence=0.999)
    assert (a.conf_low, a.conf_high) == (pytest.approx(0, abs=1e-300), math.inf)
    N.describe([1e-60, 5, 1e300])
    N.geometric_mean_ratio([1e-9, 10], [1, 2e9], confidence=0.999)


def test_no_p_value_from_an_infinite_value() -> None:
    a = N.correlation([1, 2, math.inf], [1, 2, 3])
    assert math.isnan(a.p_value or 0)


# ---- Certified by NIST ------------------------------------------------------


@pytest.mark.parametrize(
    ("x", "mean", "sd"),
    [
        ([10000001, 10000003, 10000002], 10000002, 1),
        ([1.2, *[1.1, 1.3] * 500], 1.2, 0.1),
        ([1000000.2, *[1000000.1, 1000000.3] * 500], 1000000.2, 0.1),
        ([10000000.2, *[10000000.1, 10000000.3] * 500], 10000000.2, 0.1),
    ],
)
def test_nist_numacc(x: list[float], mean: float, sd: float) -> None:
    """NIST StRD, univariate summary, NumAcc1 to NumAcc4: certified values."""
    assert N.mean(x) == pytest.approx(mean, rel=1e-14)
    assert N.sd(x) == pytest.approx(sd, rel=1e-8)


# ---- What people type -------------------------------------------------------


def test_every_kind_of_column() -> None:
    want = N.describe([1.5, 2, 4])
    for x in (
        (1.5, None, 2, 4),
        np.array([1.5, np.nan, 2, 4]),
        pd.Series([1.5, None, 2, 4]),
        pd.Series([1.5, None, 2, 4], dtype="Float64"),
        pl.Series([1.5, None, 2, 4]),
    ):
        got = N.describe(x)
        assert got.pop("missing") == 1
        assert got == {k: v for k, v in want.items() if k != "missing"}


@pytest.mark.parametrize(
    ("call", "says"),
    [
        (lambda: N.calculate([1], ["avg"]), "no statistic 'avg'"),
        (lambda: N.calculate([1], ["geometric men"]), "Did you mean 'geometric mean'"),
        (lambda: N.calculate([1], ["p200"]), "no statistic 'p200'"),
        (lambda: N.quantile([1], 90), "share from 0 to 1, not 90"),
        (lambda: N.trimmed_mean([1], 0.6), "share from 0 to 0.5"),
        (lambda: N.mean_ci([1, 2], 95), "confidence= is a share"),
        (lambda: N.t_test([1, 2], paired=True), "needs two columns"),
        (lambda: N.t_test([1, 2], [1], paired=True), "x has 2 values and y has 1"),
        (lambda: N.geometric_mean_ratio([1], [1], ratio=0), "above 0"),
        (lambda: N.t_test([1, 2], mean="80"), "mean= is a number, not '80'"),
        (lambda: N.t_test([1, 2], mean=math.nan), "mean= is a number, not nan"),
        (lambda: N.equal_variances([[1], [2], [3]]), 'method="levene"'),
        (lambda: N.equal_variances([[1], [2]], "f"), "method= must be one of"),
        (lambda: N.normality([1], "sw"), "method= must be one of"),
        (lambda: N.effect_size([1], [2], "d"), "method= must be one of"),
        (lambda: N.correlation([1], [2], "tau"), "method= must be one of"),
        (lambda: N.anova("abc"), "several columns"),
        (lambda: N.anova(7), "several columns"),
        (lambda: N.anova([[1, 2]]), "two or more groups, not 1"),
        (lambda: N.standardized_difference_shares([1], [2]), "every category"),
        (lambda: N.standardized_difference_shares([1, 0.5], [2, 2]), "whole numbers"),
    ],
)
def test_errors_help(call: Callable[[], Any], says: str) -> None:
    with pytest.raises(InputError, match=says):
        call()


def test_one_word_alone() -> None:
    assert N.calculate([1, 2, 3], "mean") == {"mean": 2}


def test_exports_and_catalogue() -> None:
    assert all(hasattr(N, name) for name in N.__all__)
    calls = " ".join(e.direct for e in N.CATALOGUE)
    for name in set(N.__all__) - {"WORDS", "calculate", "describe", "label_of"}:
        if name != "standardized_difference_shares":
            assert f"ts.stat.{name}(" in calls, name


def test_speed() -> None:
    x = np.random.default_rng(1).normal(50, 10, 1_000_000)
    words = ["n", "missing", "mean", "sd", "median", "q1", "q3", "min", "max"]
    start = time.perf_counter()
    N.calculate(x, words)
    assert time.perf_counter() - start < 0.5
    a, b = x[:100_000], x[100_000:200_000]
    start = time.perf_counter()
    N.correlation(a, b, "kendall")
    assert time.perf_counter() - start < 2
