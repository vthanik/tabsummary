"""Tests that use the order of the values and not their size.

As the SAS procedures NPAR1WAY, UNIVARIATE and FREQ. Formulas: "SAS/STAT 15.1 User's
Guide", chapters NPAR1WAY and FREQ, and "Base SAS 9.4 Procedures Guide", UNIVARIATE.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Sequence
from typing import Any

import numpy as np
from numpy.typing import ArrayLike
from scipy import special

from .._errors import InputError, one_of
from ._answer import Answer
from ._catalogue import Entry
from ._input import Floats, confidence_level, numbers
from .numbers import Groups, finite, read_groups, read_pairs

__all__ = [
    "ansari_bradley",
    "friedman",
    "hodges_lehmann",
    "jonckheere",
    "kruskal_wallis",
    "ks_test",
    "median_test",
    "mood_test",
    "sign_test",
    "signed_rank",
    "van_der_waerden",
    "wilcoxon",
]

NAN = math.nan
EXACT_WORK = 5e9
"""An exact test with more steps than this would take many seconds, so it stops."""


# ---- Ranks and scores -------------------------------------------------------


def _blocks(values: Floats) -> tuple[Any, Floats]:
    """For each value the number of its block of equal values, and the block sizes."""
    _, block, size = np.unique(values, return_inverse=True, return_counts=True)
    return block, size.astype(np.float64)


def _scores(values: Floats, score: Callable[[Floats], Floats]) -> Floats:
    """The score of the place of each value. Equal values share their mean score."""
    block, size = _blocks(values)
    each = score(np.arange(1, len(values) + 1, dtype=np.float64))
    ends = np.cumsum(size).astype(np.int64)
    running = np.r_[0.0, np.cumsum(each)]
    mean: Floats = (running[ends] - running[ends - size.astype(np.int64)]) / size
    out: Floats = mean[block]
    return out


def _ranks(values: Floats) -> Floats:
    block, size = _blocks(values)
    mean: Floats = np.cumsum(size) - (size - 1) / 2
    out: Floats = mean[block]
    return out


def _normal_p(z: float) -> float:
    return 2 * float(special.ndtr(-abs(z)))


def _too_much(sizes: str, other: str) -> InputError:
    return InputError(
        f'method="exact" takes too long with {sizes} values. Write method="{other}". '
        "With so many values both give nearly the same."
    )


# ---- Two groups: rank sum ---------------------------------------------------


def _rank_sum_distribution(scores: Any, pick: int, other: str) -> tuple[Any, Floats]:
    """All sums that ``pick`` of the whole-number ``scores`` can have.

    With their probability when every choice is equally likely.

    The shift algorithm of Streitberg and Roehmel (1986): one score after the other
    either joins the sum or not.
    """
    lowest = int(scores.min())
    moved = scores - lowest
    unit = max(int(np.gcd.reduce(moved)), 1)
    moved = np.sort(moved // unit)
    top = int(moved[len(moved) - pick :].sum())
    if len(moved) * float(pick + 1) * (top + 1) > EXACT_WORK or len(moved) > 1000:
        raise _too_much(f"{pick} and {len(moved) - pick}", other)
    ways = np.zeros((pick + 1, top + 1))
    ways[0, 0] = 1
    for done, s in enumerate(moved.tolist()):
        # From the largest group down, so that a score is used once.
        for taken in range(min(done, pick - 1), -1, -1):
            ways[taken + 1, s:] += ways[taken, : top + 1 - s]
    sums = np.arange(top + 1) * unit + lowest * pick
    return sums, ways[pick] / ways[pick].sum()


def _rank_sum(a: Floats, b: Floats) -> dict[str, float]:
    ranks = _ranks(np.concatenate([a, b]))
    m, n, size = len(a), len(b), len(a) + len(b)
    first = float(ranks[:m].sum())
    spread = float(((ranks - (size + 1) / 2) ** 2).sum())
    return {
        "rank_sum": first,
        "rank_sum_2": size * (size + 1) / 2 - first,
        "expected": m * (size + 1) / 2,
        "sd": math.sqrt(m * n / (size * (size - 1)) * spread) if size > 1 else 0.0,
        "u": first - m * (m + 1) / 2,
    }


def wilcoxon(
    x: ArrayLike, y: ArrayLike, method: str = "normal", correction: bool = True
) -> Answer:
    """Compare two groups with the Wilcoxon rank sum test.

    Are the values of one group higher than those of the other?

    The same test is called Mann-Whitney U. As ``WILCOXON`` in PROC NPAR1WAY:

    - ``"normal"``: the normal approximation. The default.
    - ``"t"``: the same number, read from the t distribution. A larger p-value.
    - ``"exact"``: all ways to divide the values, also with equal values
      (``EXACT WILCOXON``). Always possible with 200 subjects in each group; with many
      more the function stops and says so.

    ``correction=False`` leaves out the continuity correction of the first two,
    ``CORRECT=NO`` in SAS and ``correct=FALSE`` in R.

    ``statistic`` is z, or the rank sum of the first group if exact. It is positive if
    the first group is higher. For the size of the difference: ``hodges_lehmann``.
    """
    one_of(method, ("normal", "exact", "t"), "method")
    a, b = numbers(x), numbers(y, "y")
    more: dict[str, Any] = dict(_rank_sum(a, b)) if len(a) and len(b) else {}
    size = len(a) + len(b)
    statistic = p = one = NAN
    df = None
    if more and more["sd"] > 0:
        apart = more["rank_sum"] - more["expected"]
        if method == "exact":
            statistic = more["rank_sum"]
            p, one = _exact_rank_sum(a, b)
        else:
            if correction and apart:
                apart -= math.copysign(0.5, apart)
            statistic = apart / more["sd"]
            if method == "t":
                df = size - 1
                one = float(special.stdtr(df, -abs(statistic)))
            else:
                one = float(special.ndtr(-abs(statistic)))
            p = min(1.0, 2 * one)
    more["p_one_sided"] = one
    name = "Wilcoxon rank sum test"
    if method == "t":
        name += " with the t distribution"
    if method != "exact" and not correction:
        name += ", no continuity correction"
    return Answer(
        "location shift", statistic=statistic, df=df, p_value=p, n=size, more=more,
        method=f"Exact {name}" if method == "exact" else name,
    )  # fmt: skip


def _exact_rank_sum(a: Floats, b: Floats) -> tuple[float, float]:
    """Two-sided and one-sided p-value."""
    twice = np.rint(2 * _ranks(np.concatenate([a, b]))).astype(np.int64)
    # The smaller group needs fewer steps, and gives the same p-value.
    swapped = len(b) < len(a)
    mine = twice[len(a) :] if swapped else twice[: len(a)]
    sums, share = _rank_sum_distribution(twice, len(mine), "normal")
    # Twice the rank sum minus twice its expected value, a whole number.
    centre = len(mine) * (len(twice) + 1)
    apart, seen = sums - centre, int(mine.sum()) - centre
    one = share[apart >= seen].sum() if seen > 0 else share[apart <= seen].sum()
    return min(1.0, float(share[np.abs(apart) >= abs(seen)].sum())), float(one)


def _kth_differences(a: Floats, b: Floats, places: Sequence[int]) -> list[float]:
    """The ``places``-th smallest (from 1) of all differences ``a - b``."""
    if len(a) * len(b) <= 4_000_000:
        every = np.subtract.outer(a, b).ravel()
        at = [k - 1 for k in places]
        every.partition(sorted(set(at)))
        return [float(every[k]) for k in at]
    a, b = np.sort(a), np.sort(b)

    def one(place: int) -> float:
        low, high = float(a[0] - b[-1]), float(a[-1] - b[0])
        while True:
            middle = (low + high) / 2
            if not low < middle < high or high - low < 1e-13 * (abs(low) + abs(high)):
                break
            if np.searchsorted(a, b + middle, "right").sum() >= place:
                high = middle
            else:
                low = middle
        # Give back a difference that really exists.
        spot = np.searchsorted(a, b + high)
        near = np.concatenate(
            [a[np.minimum(spot, len(a) - 1)] - b, a[np.maximum(spot - 1, 0)] - b]
        )
        return float(near[np.abs(near - high).argmin()])

    return [one(k) for k in places]


def hodges_lehmann(
    x: ArrayLike, y: ArrayLike, method: str = "asymptotic", confidence: float = 0.95
) -> Answer:
    """Estimate the shift between two groups (Hodges-Lehmann).

    First group minus second.

    The median of all differences between a value of the first group and one of the
    second. ``HL`` of PROC NPAR1WAY, which takes the larger group as reference; here
    it is always the second. The interval belongs to the Wilcoxon test:

    - ``"asymptotic"``: Moses, from the normal approximation. The default.
    - ``"exact"``: ``EXACT HL``, also with equal values. Always possible with 200
      subjects in each group; with many more the function stops and says so. It has no
      ``std_error``.
    """
    level = confidence_level(confidence)
    one_of(method, ("asymptotic", "exact"), "method")
    a, b = numbers(x), numbers(y, "y")
    pairs = len(a) * len(b)
    text = "Moses" if method == "asymptotic" else "exact"
    if not pairs:
        return Answer("location shift", NAN, NAN, NAN, NAN, level, text,
                      n=len(a) + len(b))  # fmt: skip
    places = [(pairs + 1) // 2, pairs // 2 + 1]
    sd = _rank_sum(a, b)["sd"]
    z = float(special.ndtri((1 + level) / 2))
    note = None
    limits: tuple[int, int] | None = None
    if sd > 0 and method == "asymptotic":
        low = math.floor(pairs / 2 - z * sd + 1e-9)
        limits = low, pairs + 1 - low
    elif sd > 0:
        limits = _exact_places(a, b, level)
    if limits and limits[0] < 1:
        limits = None
    if sd > 0 and not limits:
        note = "Too few values for a confidence interval for the shift."
    values = _kth_differences(a, b, [*places, *(limits or ())])
    low_end, high_end = values[2:] if limits else (NAN, NAN)
    return Answer(
        "location shift", (values[0] + values[1]) / 2,
        (high_end - low_end) / (2 * z) if method == "asymptotic" else None,
        low_end, high_end, level, text, n=len(a) + len(b), note=note,
        more={"midpoint": (low_end + high_end) / 2},
    )  # fmt: skip


def _exact_places(a: Floats, b: Floats, level: float) -> tuple[int, int] | None:
    """The places of the exact limits among the sorted differences.

    "Exact Confidence Limits" in the chapter NPAR1WAY; Randles and Wolfe (1979).
    """
    pairs = len(a) * len(b)
    twice = np.rint(2 * _ranks(np.concatenate([a, b]))).astype(np.int64)
    pick = min(len(a), len(b))
    sums, share = _rank_sum_distribution(twice, pick, "asymptotic")
    u = (sums - pick * (pick + 1)) / 2  # Mann-Whitney U of the smaller group
    if len(b) < len(a):
        u, share = pairs - u[::-1], share[::-1]
    tail = (1 - level) / 2 * (1 + 1e-12)
    possible = share > 0
    u, share = u[possible], share[possible]
    above = np.cumsum(share[::-1])[::-1] <= tail
    below = np.cumsum(share) <= tail
    if not above.any() or not below.any():
        return None
    high_u = math.ceil(u[above].min() - 1e-9)
    low_u = math.floor(u[below].max() + 1e-9)
    return pairs - high_u + 1, pairs - low_u


# ---- One group, or the same subjects twice ----------------------------------


def _changes(x: Any, y: Any, center: float) -> Floats:
    center = finite(center, "center")
    if y is None:
        a = numbers(x)
        b = np.full(len(a), center)
    else:
        a, b = read_pairs(x, y)
        b = b + center
    d: Floats = np.zeros(len(a))
    other = a != b
    d[other] = a[other] - b[other]
    # 3.3 - 3.0 and 0.6 - 0.3 differ in the last bit, but are the same change. Every
    # pair keeps 13 digits of its own: one large value must not hide small changes.
    size = np.maximum(np.abs(a), np.abs(b))
    usable = np.isfinite(size) & (size > 0)
    digits = np.zeros(len(a), dtype=np.int64)
    digits[usable] = 13 - np.ceil(np.log10(size[usable])).astype(np.int64)
    for keep in np.unique(digits[usable]).tolist():
        at = usable & (digits == keep)
        d[at] = np.round(d[at], keep)
    return d


_SIGNED = ("sas", "exact", "t", "normal")


def signed_rank(
    x: ArrayLike,
    y: ArrayLike | None = None,
    *,
    center: float = 0.0,
    method: str = "sas",
    correction: bool = True,
) -> Answer:
    """Test paired values for a change with the Wilcoxon signed rank test.

    It can also compare one group with the value ``center``.

    ``signed_rank(after, before)`` for the same subjects twice, ``signed_rank(x,
    center=66)`` for one group. Changes of 0 are excluded. As PROC UNIVARIATE:

    - ``"sas"``: exact up to 20 changes, above that ``"t"``. The default. If all changes
      are the same, t has no value, and the p-value is the exact one.
    - ``"exact"``: all ways to give the ranks a sign, also with equal values. Always
      possible with 200 changes; with 1,000 the function stops and says so.
    - ``"t"``: the t approximation of Iman (1974).
    - ``"normal"``: with continuity correction, as ``wilcox.test`` of R.

    ``statistic`` is S: the rank sum of the increases minus its expected value.
    """
    one_of(method, _SIGNED, "method")
    d = _changes(x, y, center)
    size = len(d)
    d = d[d != 0]
    k = len(d)
    text = "Wilcoxon signed rank test"
    if not k:
        return Answer("location", statistic=NAN, p_value=NAN, method=text, n=size,
                      more={"n_not_zero": 0})  # fmt: skip
    ranks = _ranks(np.abs(d))
    plus = float(ranks[d > 0].sum())
    s = plus - k * (k + 1) / 4
    more: dict[str, Any] = {"n_not_zero": k, "rank_sum_plus": plus}
    df = note = None
    if method == "sas":
        method = "exact" if k <= 20 else "t"
        if method == "t" and d.min() == d.max():
            method = "all the same"
    if method == "all the same":
        text = f"Exact {text}"
        p = math.ldexp(1.0, 1 - k)  # only "all up" and "all down" are as extreme
        note = "All changes are equal, so the exact p-value is given."
    elif method == "exact":
        text = f"Exact {text}"
        p = _exact_signed(ranks, d > 0)
    else:
        spread = float((ranks**2).sum()) / 4
        if method == "t":
            left = k * spread - s * s
            df = k - 1
            more["t"] = s * math.sqrt((k - 1) / left) if k > 1 and left > 0 else NAN
            p = 2 * float(special.stdtr(df, -abs(more["t"]))) if df else NAN
        else:
            moved = s - math.copysign(0.5, s) if correction and s else s
            more["z"] = moved / math.sqrt(spread)
            p = _normal_p(more["z"])
    return Answer("location", statistic=s, df=df, p_value=p, method=text, n=size,
                  note=note, more=more)  # fmt: skip


def _exact_signed(ranks: Floats, positive: Any) -> float:
    twice = np.rint(2 * ranks).astype(np.int64)
    top = int(twice.sum())
    if len(twice) * float(top) > EXACT_WORK / 5:
        raise _too_much(str(len(twice)), "t")
    share = np.zeros(top + 1)
    share[0] = 1
    for r in twice.tolist():
        half = share / 2
        share = half.copy()
        share[r:] += half[: top + 1 - r]
    # Twice the distance from the middle, a whole number.
    apart = np.abs(2 * np.arange(top + 1) - top)
    seen = abs(2 * int(twice[positive].sum()) - top)
    return min(1.0, float(share[apart >= seen].sum()))


def sign_test(
    x: ArrayLike, y: ArrayLike | None = None, *, center: float = 0.0
) -> Answer:
    """Test paired values for a change with the sign test.

    Did more subjects go up than down? The p-value is always exact.

    ``sign_test(after, before)``, or ``sign_test(x, center=66)``. Changes of 0 are
    excluded. ``statistic`` is M of PROC UNIVARIATE: half of (ups minus downs).
    """
    d = _changes(x, y, center)
    up, down = int((d > 0).sum()), int((d < 0).sum())
    k = up + down
    p = min(1.0, 2 * float(special.bdtr(min(up, down), k, 0.5))) if k else NAN
    return Answer(
        "location", statistic=(up - down) / 2 if k else NAN, p_value=p,
        method="Sign test", n=len(d), more={"up": up, "down": down},
    )  # fmt: skip


# ---- Several groups ---------------------------------------------------------


def _score_test(
    groups: Groups, score: Callable[[Floats, int], Floats], method: str
) -> Answer:
    """The one-way test of NPAR1WAY for any score of the places."""
    names, values = read_groups(groups)
    kept = [(k, v) for k, v in zip(names, values, strict=True) if len(v)]
    gone = [str(k) for k, v in zip(names, values, strict=True) if not len(v)]
    size = sum(len(v) for _, v in kept)
    chi = p = NAN
    more: dict[str, Any] = {}
    if len(kept) > 1:
        scores = _scores(np.concatenate([v for _, v in kept]), lambda r: score(r, size))
        middle = float(scores.mean())
        spread = float(((scores - middle) ** 2).sum()) / (size - 1)
        ends = np.cumsum([0] + [len(v) for _, v in kept])
        sums = np.add.reduceat(scores, ends[:-1])
        counts = np.diff(ends)
        more["scores"] = {k: float(s) for (k, _), s in zip(kept, sums, strict=True)}
        if spread > 1e-12 * max(1.0, middle * middle):
            chi = float(((sums - counts * middle) ** 2 / counts).sum()) / spread
            p = float(special.chdtrc(len(kept) - 1, chi))
            if len(kept) == 2:
                # For two groups NPAR1WAY also prints z. Positive: first is higher.
                more["z"] = math.copysign(math.sqrt(chi), sums[0] - counts[0] * middle)
    return Answer(
        "location", statistic=chi, df=len(kept) - 1 if len(kept) > 1 else NAN,
        p_value=p, method=method, n=size, more=more,
        note=f"Excluded (no values): {', '.join(gone)}." if gone else None,
    )  # fmt: skip


def kruskal_wallis(groups: Groups) -> Answer:
    """Compare several groups with the Kruskal-Wallis test.

    The Wilcoxon test for more than two groups.

    ``kruskal_wallis({"Placebo": [...], "Low": [...], "High": [...]})``.
    ``WILCOXON`` in PROC NPAR1WAY.
    """
    return _score_test(groups, lambda r, size: r, "Kruskal-Wallis test")


def median_test(groups: Groups) -> Answer:
    """Compare groups by the proportion of values above the common median.

    ``MEDIAN`` in PROC NPAR1WAY, for two groups or more (Brown-Mood).
    """
    return _score_test(
        groups, lambda r, size: (r > (size + 1) / 2).astype(np.float64), "Median test"
    )


def van_der_waerden(groups: Groups) -> Answer:
    """Compare several groups with the van der Waerden test.

    As Kruskal-Wallis, with normal scores: strong if the shape is nearly normal.

    ``VW`` in PROC NPAR1WAY.
    """

    def score(r: Floats, size: int) -> Floats:
        out: Floats = special.ndtri(r / (size + 1))
        return out

    return _score_test(groups, score, "Van der Waerden test")


def jonckheere(groups: Groups) -> Answer:
    """Test for a trend over ordered groups, such as doses (Jonckheere-Terpstra).

    Do the values rise or fall from group to group?

    Give the groups in their order: ``jonckheere([placebo, low, high])``. ``JT`` in
    PROC FREQ. ``statistic`` is z: positive if the values rise with the dose.
    """
    names, values = read_groups(groups)
    kept = [v for v in values if len(v)]
    gone = [str(k) for k, v in zip(names, values, strict=True) if not len(v)]
    size = sum(map(len, kept))
    more: dict[str, Any] = {}
    z = p = NAN
    if len(kept) > 1:
        seen = 0.0
        before = kept[0]
        for v in kept[1:]:
            earlier = np.sort(before)
            under = np.searchsorted(earlier, v, "left").sum()
            upto = np.searchsorted(earlier, v, "right").sum()
            seen += float(under + upto) / 2
            before = np.concatenate([before, v])
        sizes = np.array([len(v) for v in kept], dtype=np.float64)
        ties = _blocks(before)[1]
        expected = (size**2 - float((sizes**2).sum())) / 4
        spread = _jonckheere_variance(float(size), sizes, ties)
        more = {"jt": seen, "expected": expected, "sd": math.sqrt(max(spread, 0.0))}
        if len(ties) > 1:
            z = (seen - expected) / more["sd"]
            p = _normal_p(z)
    return Answer(
        "trend", statistic=z, p_value=p, method="Jonckheere-Terpstra test", n=size,
        more=more,
        note=f"Excluded (no values): {', '.join(gone)}." if gone else None,
    )  # fmt: skip


def _jonckheere_variance(size: float, sizes: Floats, ties: Floats) -> float:
    def five(k: Any) -> Any:
        return k * (k - 1) * (2 * k + 5)

    def three(k: Floats) -> float:
        return float((k * (k - 1) * (k - 2)).sum())

    def two(k: Floats) -> float:
        return float((k * (k - 1)).sum())

    out: float = (five(size) - float(five(sizes).sum()) - float(five(ties).sum())) / 72
    if size > 2:
        out += three(sizes) * three(ties) / (36 * size * (size - 1) * (size - 2))
    return out + two(sizes) * two(ties) / (8 * size * (size - 1))


def friedman(blocks: ArrayLike) -> Answer:
    """Compare several treatments in the same subjects with the Friedman test.

    One row for each subject, one column for each treatment:
    ``friedman([[23.1, 22.7, 22.5], [57.6, 53.2, 53.7], ...])``. A subject with a
    missing value is excluded. PROC FREQ ``CMH2 SCORES=RANK``.
    """
    if hasattr(blocks, "to_numpy"):
        blocks = blocks.to_numpy()
    if isinstance(blocks, np.ndarray) and blocks.dtype == object:
        blocks = blocks.tolist()  # so that the missing value of pandas is known
    several = isinstance(blocks, Iterable)
    rows = [
        numbers(row, "Each row", keep_missing=True)
        for row in (blocks if several else [])  # type: ignore[union-attr]
    ]
    widths = {len(r) for r in rows}
    if not several or len(widths) > 1 or (widths and max(widths) < 2):
        raise InputError(
            "friedman needs one row for each subject, with the same treatments in the "
            "same order: [[23.1, 22.7, 22.5], [57.6, 53.2, 53.7]]."
        )
    whole = [r for r in rows if not np.isnan(r).any()]
    b, k = len(whole), max(widths, default=0)
    chi = p = NAN
    more: dict[str, Any] = {}
    if whole:
        ranks = np.array([_ranks(r) for r in whole])
        sums = ranks.sum(axis=0)
        middle = (k + 1) / 2
        spread = float(((ranks - middle) ** 2).sum()) / (k - 1)
        more["mean_ranks"] = [float(s) / b for s in sums]
        if spread > 0:
            chi = float(((sums - b * middle) ** 2).sum()) / spread
            p = float(special.chdtrc(k - 1, chi))
    left = len(rows) - b
    return Answer(
        "location", statistic=chi, df=k - 1 if k else NAN, p_value=p, n=b, more=more,
        method="Friedman test",
        note=f"Excluded: {left} subject{'s' * (left != 1)} with incomplete data."
        if left else None,
    )  # fmt: skip


# ---- Two groups: shape and spread -------------------------------------------


def ks_test(x: ArrayLike, y: ArrayLike, method: str = "asymptotic") -> Answer:
    """Compare the distributions of two groups with the Kolmogorov-Smirnov test.

    ``statistic`` is D, the largest distance between the two cumulative curves.

    - ``method="asymptotic"``: ``EDF`` in PROC NPAR1WAY. The default.
    - ``method="exact"``: ``EXACT KS``, all ways to divide the values, also with equal
      values. For small groups.
    """
    one_of(method, ("asymptotic", "exact"), "method")
    a, b = np.sort(numbers(x)), np.sort(numbers(y, "y"))
    m, n = len(a), len(b)
    text = "Kolmogorov-Smirnov test"
    if not m or not n:
        return Answer("distribution", statistic=NAN, p_value=NAN, method=text,
                      n=m + n)  # fmt: skip
    points, size = np.unique(np.concatenate([a, b]), return_counts=True)
    # Whole numbers, so that equal distances are equal.
    apart = np.searchsorted(a, points, "right") * n
    apart = apart - np.searchsorted(b, points, "right") * m
    largest = int(np.abs(apart).max())
    d = largest / (m * n)
    ksa = d * math.sqrt(m * n / (m + n))
    if method == "exact":
        text = f"Exact {text}"
        p = _exact_ks(m, n, largest, np.cumsum(size)) if largest else 1.0
    else:
        p = float(special.kolmogorov(ksa))
    return Answer(
        "distribution", statistic=d, p_value=p, method=text, n=m + n,
        more={
            "ksa": ksa,
            "d_plus": max(int(apart.max()), 0) / (m * n),
            "d_minus": max(-int(apart.min()), 0) / (m * n),
        },
    )  # fmt: skip


def _exact_ks(m: int, n: int, limit: int, ends: Any) -> float:
    """The proportion of all orders of the groups whose distance reaches ``limit``.

    Walks through the joined sample. The state is how many of the first group have
    come. It is compared only where a block of equal values ends.
    """
    if m > n:
        m, n = n, m
    total = m + n
    if total * float(m) > 1e8:
        raise _too_much(f"{m} and {n}", "asymptotic")
    stops = set(ends.tolist())
    came = np.arange(m + 1)
    chance = np.zeros(m + 1)
    chance[0] = 1
    out = 0.0
    for step in range(total):
        up = chance * (m - came) / (total - step)
        chance = chance * (n - (step - came)) / (total - step)
        chance[1:] += up[:-1]
        if step + 1 in stops:
            over = np.abs(came * n - (step + 1 - came) * m) >= limit
            out += float(chance[over].sum())
            chance[over] = 0
    return min(1.0, out)


def _spread_test(
    x: Any, y: Any, score: Callable[[Floats, int], Floats], method: str
) -> Answer:
    a = _score_test([x, y], score, method)
    z = a.more.get("z", NAN)
    sums = a.more.get("scores", {})
    return a.with_(
        measure="spread", statistic=z, df=None, note=None,
        more={"score": sums.get(0, NAN), "score_2": sums.get(1, NAN)},
    )  # fmt: skip


def ansari_bradley(x: ArrayLike, y: ArrayLike) -> Answer:
    """Compare the spread of two groups with the Ansari-Bradley test.

    The test assumes that both groups have the same middle.

    ``AB`` in PROC NPAR1WAY. ``statistic`` is z. Values at the ends have low scores, so
    z is negative if the first group spreads more.
    """

    def score(r: Floats, size: int) -> Floats:
        return (size + 1) / 2 - np.abs(r - (size + 1) / 2)

    return _spread_test(x, y, score, "Ansari-Bradley test")


def mood_test(x: ArrayLike, y: ArrayLike) -> Answer:
    """Compare the spread of two groups with Mood's test.

    The test assumes that both groups have the same middle.

    ``MOOD`` in PROC NPAR1WAY. ``statistic`` is z, positive if the first group spreads
    more.
    """
    return _spread_test(x, y, lambda r, size: (r - (size + 1) / 2) ** 2, "Mood test")


# ---- Catalogue --------------------------------------------------------------

CATALOGUE: tuple[Entry, ...] = (
    Entry("Wilcoxon rank sum test",
          "Are the values in one group higher than in the other?",
          "ts.stat.wilcoxon(high, placebo)",
          '.add_comparison("p-value", tests="wilcoxon")',
          "PROC NPAR1WAY WILCOXON", "wilcox.test(x, y)",
          ("Mann-Whitney", "U test", "rank sum", "nonparametric", "median")),
    Entry("Hodges-Lehmann shift", "How large is the shift between two groups?",
          "ts.stat.hodges_lehmann(high, placebo)",
          '.add_comparison("median difference (ci)", reference="Placebo")',
          "PROC NPAR1WAY HL", "wilcox.test(x, y, conf.int = TRUE)",
          ("median difference", "Moses", "location shift")),
    Entry("Wilcoxon signed rank test",
          "Did the values change within the same subjects?",
          "ts.stat.signed_rank(after, before)", "", "PROC UNIVARIATE",
          "wilcox.test(x, y, paired = TRUE)", ("paired", "change from baseline")),
    Entry("Sign test", "Did more subjects increase than decrease?",
          "ts.stat.sign_test(after, before)", "", "PROC UNIVARIATE", "binom.test",
          ("paired",)),
    Entry("Kruskal-Wallis test", "Do the values differ between several groups?",
          "ts.stat.kruskal_wallis(groups)",
          '.add_comparison("p-value", tests="kruskal-wallis")',
          "PROC NPAR1WAY WILCOXON",
          "kruskal.test", ("rank ANOVA", "nonparametric")),
    Entry("Friedman test", "Do treatments differ within the same subjects?",
          "ts.stat.friedman(rows)", "", "PROC FREQ CMH2 SCORES=RANK",
          "friedman.test", ("repeated measures", "blocks", "crossover")),
    Entry("Jonckheere-Terpstra test", "Do the values increase with the dose?",
          "ts.stat.jonckheere([placebo, low, high])", "",
          "PROC FREQ JT", "clinfun::jonckheere.test", ("trend", "ordered", "dose")),
    Entry("Median test", "Do the groups have the same median?",
          "ts.stat.median_test(groups)", "", "PROC NPAR1WAY MEDIAN",
          "coin::median_test", ("Brown-Mood",)),
    Entry("Van der Waerden test",
          "Are the values in one group higher, using normal scores?",
          "ts.stat.van_der_waerden(groups)", "", "PROC NPAR1WAY VW",
          "coin::normal_test", ("normal scores",)),
    Entry("Kolmogorov-Smirnov test", "Do two groups have the same distribution?",
          "ts.stat.ks_test(high, placebo)", "", "PROC NPAR1WAY EDF", "ks.test",
          ("EDF", "cumulative distribution")),
    Entry("Ansari-Bradley test", "Do two groups have the same variability?",
          "ts.stat.ansari_bradley(high, placebo)", "", "PROC NPAR1WAY AB",
          "ansari.test", ("scale", "dispersion")),
    Entry("Mood test", "Do two groups have the same variability?",
          "ts.stat.mood_test(high, placebo)", "", "PROC NPAR1WAY MOOD",
          "mood.test", ("scale", "dispersion")),
)  # fmt: skip
