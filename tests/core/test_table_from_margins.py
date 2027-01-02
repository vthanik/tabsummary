"""Margins and all pairs of treatments, which only ``ts.stat`` has now.

The margins for means are written out by hand with the t distribution of scipy. The
pairs are those of ``TukeyHSD()`` and ``pairwise.t.test()`` of R for its own data sets
PlantGrowth and chickwts.
"""

from __future__ import annotations

from itertools import combinations
from typing import Any

import numpy as np
import pytest
from reference import LUNG
from scipy import stats

import tabsummary as ts

WOMEN, MEN = (LUNG[LUNG["sex"] == k]["age"] for k in (2, 1))


def welch() -> tuple[float, float, float]:
    """The difference, its standard error and the degrees of freedom, by hand."""
    a, b = WOMEN.var() / len(WOMEN), MEN.var() / len(MEN)
    df = (a + b) ** 2 / (a**2 / (len(WOMEN) - 1) + b**2 / (len(MEN) - 1))
    return WOMEN.mean() - MEN.mean(), float(np.sqrt(a + b)), df


@pytest.mark.parametrize("higher", [True, False])
def test_not_worse_by_2_years(higher: bool) -> None:
    gap, error, df = welch()
    found = ts.stat.t_test(WOMEN, MEN, not_worse_by=2, higher_is_better=higher)
    limit = -2 if higher else 2
    below = stats.t.cdf((gap - limit) / error, df)
    assert found.p_value == pytest.approx(1 - below if higher else below, rel=1e-9)
    assert found.method == "One-sided non-inferiority test, margin 2 (Welch t test)"


def test_equal_means_need_both_tests() -> None:
    gap, error, df = welch()
    found = ts.stat.t_test(WOMEN, MEN, equal_within=(-3, 1))
    sides = stats.t.sf((gap + 3) / error, df), stats.t.cdf((gap - 1) / error, df)
    assert found.p_value == pytest.approx(max(sides), rel=1e-9)
    assert found.confidence == 0.9
    inside = found.conf_low > -3 and found.conf_high < 1
    assert found.more["met"] == inside == (found.p_value < 0.05)


@pytest.mark.parametrize(
    ("words", "said"),
    [
        ({"not_worse_by": 2}, "higher_is_better=False"),
        ({"not_worse_by": 0, "higher_is_better": True}, "in the unit of the values"),
        ({"equal_within": (3, -3)}, "the lower one first"),
    ],
)
def test_a_margin_that_cannot_be_used(words: dict[str, Any], said: str) -> None:
    with pytest.raises(ts.InputError, match=said):
        ts.stat.t_test([1, 2], [2, 4], **words)
    with pytest.raises(ts.InputError, match="compare two variables"):
        ts.stat.t_test([1, 2, 4], equal_within=3)


# ---- all pairs

PLANTS = {
    "ctrl": [4.17, 5.58, 5.18, 6.11, 4.5, 4.61, 5.17, 4.53, 5.33, 5.14],
    "trt1": [4.81, 4.17, 4.41, 3.59, 5.87, 3.83, 6.03, 4.89, 4.32, 4.69],
    "trt2": [6.31, 5.12, 5.54, 5.5, 5.37, 5.29, 4.92, 6.15, 5.8, 5.26],
}
CHICKS = {
    "casein": [368, 390, 379, 260, 404, 318, 352, 359, 216, 222, 283, 332],
    "horsebean": [179, 160, 136, 227, 217, 168, 108, 124, 143, 140],
    "linseed": [309, 229, 181, 141, 260, 203, 148, 169, 213, 257, 244, 271],
    "meatmeal": [325, 257, 303, 315, 380, 153, 263, 242, 206, 344, 258],
    "soybean": [243, 230, 248, 327, 329, 250, 193, 271, 316, 267, 199, 171, 158, 248],
    "sunflower": [423, 340, 392, 339, 341, 226, 320, 295, 334, 322, 297, 318],
}


def test_tukey_of_r() -> None:
    """TukeyHSD(aov(weight ~ group, PlantGrowth))"""
    pairs = [*combinations(PLANTS, 2)]
    found = ts.stat.tukey(PLANTS)
    assert [one.p_value for one in found] == pytest.approx(
        [0.390871144, 0.197995991, 0.012006424], abs=1e-7
    )
    gaps = [np.mean(PLANTS[a]) - np.mean(PLANTS[b]) for a, b in pairs]
    assert [abs(one.estimate) for one in found] == pytest.approx([*map(abs, gaps)])


def test_holm_of_r() -> None:
    """pairwise.t.test(weight, feed, p.adjust.method = "holm")"""
    data = {
        "weight": [x for values in CHICKS.values() for x in values],
        "feed": [name for name, values in CHICKS.items() for _ in values],
    }
    raw: dict[frozenset[str], float] = {}
    for other in CHICKS:  # one error for all feeds
        fit = ts.stat.linear(data["weight"], {"feed": data["feed"]}, means="feed")
        for one in fit.compare_means("feed", reference=other):
            raw[frozenset((str(one.level), other))] = one.p_value
    assert len(raw) == 15
    found = dict(zip(raw, ts.stat.p_adjust(raw.values(), "holm"), strict=True))
    for pair, p in {
        ("linseed", "casein"): 1.6426784e-04, ("soybean", "linseed"): 0.51766174,
        ("sunflower", "meatmeal"): 0.13217739,
    }.items():  # fmt: skip
        assert found[frozenset(pair)] == pytest.approx(p, rel=1e-6)
