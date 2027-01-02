"""Every value of ``validation/expected/strata.csv``, and what must always hold."""

from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tabsummary._errors import InputError
from tabsummary.stat import shares, strata
from tabsummary.stat._answer import Answer

FILE = Path(__file__).parents[2] / "validation" / "expected" / "strata.csv"
with FILE.open(encoding="utf-8") as f:
    ROWS = list(csv.DictReader(f))

# SAS/STAT 15.4 manual, Example 47.9: skin response under calmness, fear, joy, sadness.
_SKIN = [
    [22.6, 23.1, 22.7, 22.5],
    [53.1, 57.6, 53.2, 53.7],
    [8.3, 10.5, 9.7, 10.8],
    [21.6, 23.6, 19.6, 21.1],
    [13.3, 11.9, 13.8, 13.7],
    [37.0, 54.6, 47.1, 39.2],
    [14.8, 21.0, 13.6, 13.7],
    [14.8, 20.3, 23.6, 16.3],
]
_VALUES = sorted({v for row in _SKIN for v in row})
FRIEDMAN = [[[int(v == w) for w in _VALUES] for v in row] for row in _SKIN]

# Analysis of Clinical Trials Using SAS (2005), Program 1.9.
DRUG = {
    1: "50 -100 -80 -57 -44 340 -100 -100 -25 -74 0 43 -100 -100 -100 -100 -63 -100 "
    "-100 -100 -100 -100 0 -100 -50 0 0 -83 369 -50 -33 -50 -33 -67 25 390 -50 0 -100",
    2: "-93 -55 -73 -25 31 8 -92 -91 -89 -67 -25 -61 -47 -75 -94 -100 -69 -92 -100 "
    "-35 -100 -82 -31 -29 -100 -14 -55 31 -40 -100 -82 131 -60",
    3: "-17 -13 -55 -85 -68 -87 -42 36 -44 -98 -75 -35 7 -57 -92 -78 -69 -21 -14",
}
PLACEBO = {
    1: "-86 -38 43 -100 289 0 -78 38 -80 -25 -100 -100 -50 25 -100 -100 -67 0 400 "
    "-100 -63 -70 -83 -67 -33 0 -13 -100 0 -3 -62 -29 -50 -100 0 -100 -60 -40 -44 -14",
    2: "-36 -77 -6 -85 29 -17 -53 18 -62 -93 64 -29 100 31 -6 -100 -30 11 -52 -55 "
    "-100 -82 -85 -36 -75 -8 -75 -42 122 -30 22 -82",
    3: "12 -68 -100 95 -43 -17 -87 -66 -8 64 61 -41 -73 -42 -32 12 -69 81 0 87",
}


def _long(by_stratum: dict[int, str]) -> tuple[list[int], list[int]]:
    pairs = [(int(v), s) for s, text in by_stratum.items() for v in text.split()]
    return [v for v, _ in pairs], [s for _, s in pairs]


SPACE = {name: getattr(strata, name) for name in strata.__all__} | {
    "FRIEDMAN": FRIEDMAN,
    "DRUG": _long(DRUG),
    "PLACEBO": _long(PLACEBO),
}


def pick(answer: Any, path: str) -> float:
    """``"more.weights.0"`` read from an answer."""
    for part in path.split("."):
        if isinstance(answer, Answer):
            answer = getattr(answer, part)
        else:
            answer = answer[int(part) if part.isdigit() else part]
    return float("nan" if answer is None else answer)


@pytest.mark.parametrize("row", ROWS, ids=lambda r: f"{r['test']}:{r['element']}")
def test_expected(row: dict[str, str]) -> None:
    value = float(row["value"]) if row["value"] not in ("NA", "") else math.nan
    got = pick(eval(row["test"], SPACE), row["element"])
    assert got == pytest.approx(value, abs=float(row["tolerance"]), rel=0, nan_ok=True)


def test_every_function_and_method_has_an_expected_value() -> None:
    calls = " ".join(r["test"] for r in ROWS)
    for name in strata.__all__:
        assert f"{name}(" in calls
    for method in [*strata._COMMON, *strata._KINDS, *strata._SCORES, "exact"]:
        if method not in ("mantel-haenszel", "any difference"):
            assert f"'{method}'" in calls


def test_catalogue_names_every_function_and_its_calls_run() -> None:
    assert sorted(e.name for e in strata.CATALOGUE) == sorted(strata.__all__)
    space = {
        "high": [3, 4, 5, 8],
        "placebo": [2, 1, 6, 3],
        "high_site": ["a", "a", "b", "b"],
        "placebo_site": ["a", "a", "b", "b"],
        "ts": type("ts", (), {"stat": strata}),
    }
    for entry in strata.CATALOGUE:
        assert isinstance(eval(entry.direct, space), Answer)


# ---- rules that always hold ----------------------------------------------

X, N = [[4, 1], [21, 5], [11, 6]], [[17, 12], [94, 40], [43, 25]]
ONE_ARM_X, ONE_ARM_N = [*X, [3, 0], [0, 7]], [*N, [9, 0], [0, 20]]
EMPTY_X, EMPTY_N = [*X, [0, 0]], [*N, [0, 0]]
SWAP_X, SWAP_N = [r[::-1] for r in X], [r[::-1] for r in N]


@pytest.mark.parametrize("method", strata._COMMON)
def test_difference_swaps(method: str) -> None:
    a = strata.common_risk_difference(X, N, method)
    b = strata.common_risk_difference(SWAP_X, SWAP_N, method)
    assert a.estimate == pytest.approx(-b.estimate, abs=1e-9)
    assert a.conf_low == pytest.approx(-b.conf_high, abs=1e-8)
    assert a.conf_high == pytest.approx(-b.conf_low, abs=1e-8)
    assert a.conf_low < a.estimate < a.conf_high
    if a.statistic is not None:
        assert a.statistic == pytest.approx(-b.statistic, abs=1e-9)
        assert a.p_value == pytest.approx(b.p_value, abs=1e-9)


@pytest.mark.parametrize("method", [m for m in strata._COMMON if "minimum" not in m])
def test_difference_of_the_other_answer_flips(method: str) -> None:
    no = (np.array(N) - np.array(X)).tolist()
    a = strata.common_risk_difference(X, N, method)
    b = strata.common_risk_difference(no, N, method)
    assert a.estimate == pytest.approx(-b.estimate, abs=1e-9)
    assert a.conf_low == pytest.approx(-b.conf_high, abs=1e-8)


@pytest.mark.parametrize("method", strata._COMMON_ODDS)
def test_odds_ratio_swaps(method: str) -> None:
    a = strata.common_odds_ratio(X, N, method)
    b = strata.common_odds_ratio(SWAP_X, SWAP_N, method)
    assert a.estimate == pytest.approx(1 / b.estimate)
    assert a.conf_low == pytest.approx(1 / b.conf_high, rel=1e-8)
    assert a.p_value == pytest.approx(b.p_value)


def test_risk_ratio_swaps() -> None:
    a, b = strata.common_risk_ratio(X, N), strata.common_risk_ratio(SWAP_X, SWAP_N)
    assert a.estimate == pytest.approx(1 / b.estimate)
    assert a.conf_low == pytest.approx(1 / b.conf_high)


def _alike(a: Answer, b: Answer) -> None:
    for part in ("estimate", "std_error", "conf_low", "conf_high", "statistic"):
        u, v = getattr(a, part), getattr(b, part)
        assert (u is None) == (v is None), part
        assert u is None or u == pytest.approx(v, abs=1e-9, nan_ok=True), part
    assert a.p_value is None or a.p_value == pytest.approx(b.p_value, nan_ok=True)
    assert a.df == b.df


CALLS: dict[str, Any] = {
    **{
        f"difference {m}": (lambda x, n, m=m: strata.common_risk_difference(x, n, m))
        for m in strata._COMMON
    },
    "odds": strata.common_odds_ratio,
    "odds exact": lambda x, n: strata.common_odds_ratio(x, n, "exact"),
    "ratio": strata.common_risk_ratio,
    "cmh": strata.cmh,
    "cmh modridit": lambda x, n: strata.cmh(x, n, "row means", "modridit"),
    "breslow_day": strata.breslow_day,
    "zelen": strata.zelen,
    "gail_simon": strata.gail_simon,
    "mantel_fleiss": strata.mantel_fleiss,
}


@pytest.mark.parametrize("name", CALLS)
def test_a_stratum_with_one_group_has_weight_0_and_is_counted(name: str) -> None:
    a, b = CALLS[name](X, N), CALLS[name](ONE_ARM_X, ONE_ARM_N)
    _alike(a, b)
    assert "2 strata with only one group" in b.note
    assert b.n == a.n + 29


@pytest.mark.parametrize("name", CALLS)
def test_an_empty_stratum_changes_nothing(name: str) -> None:
    a, b = CALLS[name](X, N), CALLS[name](EMPTY_X, EMPTY_N)
    _alike(a, b)
    assert a.note == b.note


@pytest.mark.parametrize("name", CALLS)
@pytest.mark.parametrize(
    "x, n",
    [
        ([[0, 0], [0, 0]], [[10, 12], [20, 18]]),
        ([[10, 12], [20, 18]], [[10, 12], [20, 18]]),
        ([[0, 3], [0, 2]], [[10, 12], [20, 18]]),
        ([[10, 3], [20, 2]], [[10, 12], [20, 18]]),
        ([[10, 0], [20, 0]], [[10, 12], [20, 18]]),
        ([[0, 0], [5, 2]], [[10, 12], [20, 18]]),
        ([[3, 0]], [[10, 0]]),
        ([[0, 0]], [[0, 0]]),
        ([[1, 0]], [[1, 1]]),
        ([[1, 0], [0, 1]], [[1, 1], [1, 1]]),
    ],
)
@pytest.mark.filterwarnings("error")
def test_extreme_counts_do_not_crash_and_missing_numbers_are_explained(
    name: str, x: list[list[int]], n: list[list[int]]
) -> None:
    got = CALLS[name](x, n)
    seen = (got.estimate, got.conf_low, got.conf_high, got.statistic, got.p_value)
    if any(v is not None and math.isnan(v) for v in seen):
        assert got.note
    if got.conf_low == got.conf_high == 0:
        assert got.note
    if got.p_value is not None and not math.isnan(got.p_value):
        assert 0 <= got.p_value <= 1


@pytest.mark.parametrize(
    "method", ["miettinen-nurminen", "miettinen-nurminen cmh weights", "newcombe"]
)
def test_no_events_still_has_an_interval(method: str) -> None:
    got = strata.common_risk_difference([[0, 0], [0, 0]], [[10, 12], [20, 18]], method)
    assert got.estimate == 0
    assert -0.2 < got.conf_low < -0.05 < 0.05 < got.conf_high < 0.2


def test_no_events_wald_like_methods_say_so() -> None:
    got = strata.common_risk_difference([[0, 0], [0, 0]], [[10, 12], [20, 18]])
    assert math.isnan(got.conf_low) and "newcombe" in got.note


@pytest.mark.parametrize(
    "method", ["miettinen-nurminen", "miettinen-nurminen cmh weights", "newcombe"]
)
def test_one_stratum_is_the_plain_method(method: str) -> None:
    plain = method.replace(" cmh weights", "")
    a = strata.common_risk_difference([[28, 12]], [[75, 71]], method)
    b = shares.risk_difference([28, 12], [75, 71], plain)
    assert a.estimate == pytest.approx(b.estimate)
    assert a.conf_low == pytest.approx(b.conf_low, abs=1e-8)
    assert a.conf_high == pytest.approx(b.conf_high, abs=1e-8)


def test_one_stratum_exact_odds_ratio_is_fisher() -> None:
    a = strata.common_odds_ratio([[28, 12]], [[75, 71]], "exact")
    b = shares.odds_ratio([28, 12], [75, 71], "exact")
    assert (a.conf_low, a.conf_high) == pytest.approx((b.conf_low, b.conf_high))
    assert a.p_value == pytest.approx(shares.fisher([28, 12], [75, 71]).p_value)


@pytest.mark.parametrize("method", strata._COMMON)
def test_margin_agrees_with_the_interval(method: str) -> None:
    ends = strata.common_risk_difference(X, N, method)
    for step, below in ((-0.001, False), (0.001, True)):
        got = strata.common_risk_difference(
            X, N, method, not_worse_by=-(ends.conf_low + step), higher_is_better=True
        )
        assert (got.p_value < 0.025) is (not below)
        assert (got.conf_low, got.conf_high) == (ends.conf_low, ends.conf_high)
    same = strata.common_risk_difference(X, N, method, equal_within=0.2)
    assert same.confidence == 0.90
    inside = same.conf_low > -0.2 and same.conf_high < 0.2
    assert (same.p_value < 0.05) is inside


def test_own_weights_are_those_of_the_paper() -> None:
    """1 / (v / n1 + 1 / n2), v the ratio of the variances of the weighted shares."""
    s = strata._Two.read(X, N)
    w = strata._own_weights(s, 0.05)
    q1, q2 = shares._difference_fit(s.p1, s.n1, s.p2, s.n2, 0.05)
    r1, r2 = (w * q1).sum(), (w * q2).sum()
    want = 1 / (r1 * (1 - r1) / (r2 * (1 - r2)) / s.n1 + 1 / s.n2)
    assert w == pytest.approx(want / want.sum(), abs=1e-12)


def test_fixed_weights_are_reported() -> None:
    got = strata.common_risk_difference(X, N)
    want = np.array([a * b / (a + b) for a, b in N])
    assert got.more["weights"] == pytest.approx(want / want.sum())


@given(st.lists(st.tuples(*[st.integers(0, 15)] * 4), min_size=1, max_size=4))
@settings(max_examples=60, deadline=None)
def test_score_limits_hold_the_estimate(rows: list[tuple[int, ...]]) -> None:
    x = [[a, c] for a, _, c, _ in rows]
    n = [[a + b, c + d] for a, b, c, d in rows]
    for method in ("miettinen-nurminen", "miettinen-nurminen cmh weights"):
        got = strata.common_risk_difference(x, n, method)
        if not math.isnan(got.estimate):
            assert -1 <= got.conf_low <= got.estimate <= got.conf_high <= 1


# ---- cmh -----------------------------------------------------------------


def test_cmh_kinds_agree_for_two_groups_and_two_answers() -> None:
    a = strata.cmh(X, N)
    for kind in ("row means", "correlation"):
        assert strata.cmh(X, N, kind).statistic == pytest.approx(a.statistic)


def test_cmh_leaves_out_an_answer_that_nobody_gave() -> None:
    a = strata.cmh([[[7, 0, 9], [3, 0, 8]], [[12, 0, 3], [8, 0, 8]]])
    b = strata.cmh([[[7, 9], [3, 8]], [[12, 3], [8, 8]]])
    assert (a.statistic, a.df) == pytest.approx((b.statistic, b.df))


@pytest.mark.parametrize("tables", [[[[3, 4]]], [[[3], [4]]], [[[0, 0], [3, 4]]]])
def test_cmh_with_one_group_or_one_answer_is_not_estimable(tables: Any) -> None:
    got = strata.cmh(tables)
    assert math.isnan(got.p_value) and "only one group or one category" in got.note


def test_van_elteren_is_cmh_with_modified_ridits() -> None:
    drug, placebo = SPACE["DRUG"], SPACE["PLACEBO"]
    seen = sorted({*drug[0], *placebo[0]})
    tables = [
        [
            [sum(1 for a, b in zip(*g, strict=True) if (a, b) == (v, s)) for v in seen]
            for g in (drug, placebo)
        ]
        for s in (1, 2, 3)
    ]
    a = strata.van_elteren(drug[0], placebo[0], drug[1], placebo[1])
    b = strata.cmh(tables, kind="row means", scores="modridit")
    c = strata.cmh(tables, kind="correlation", scores="modridit")
    assert a.statistic == pytest.approx(b.statistic)
    assert c.statistic == pytest.approx(6.2505, abs=5.1e-5)  # printed by SAS there
    assert a.more["z"] < 0


def test_van_elteren_leaves_out_missing_values_and_strata_with_one_group() -> None:
    a = strata.van_elteren([3, 4, 6], [1, 5, 2], ["a", "b", "b"], ["a", "b", "b"])
    b = strata.van_elteren(
        [3, 4, None, 6, 9, 8],
        [1, 5, 2, 7],
        ["a", "b", "b", "b", "c", None],
        ["a", "b", "b", None],
    )
    assert b.statistic == pytest.approx(a.statistic)
    assert "1 stratum with only one group" in b.note and b.more["strata"] == 2


def test_van_elteren_all_equal() -> None:
    got = strata.van_elteren([1, 1], [1, 1], ["a", "a"], ["a", "a"])
    assert math.isnan(got.p_value) and got.note


# ---- the other tests of the strata ---------------------------------------


def test_equal_odds_ratios_give_a_large_p() -> None:
    tables = [[[20, 10], [10, 20]], [[40, 20], [20, 40]]]
    assert strata.breslow_day(tables).statistic == pytest.approx(0, abs=1e-12)
    assert strata.zelen(tables).p_value == pytest.approx(1)


def test_zelen_too_large_says_what_to_use() -> None:
    with pytest.raises(InputError, match="breslow_day"):
        strata.zelen([[[90, 80], [70, 99]]] * 6, limit=1000)


def test_gail_simon_from_estimates_is_that_of_the_tables() -> None:
    s = strata._Two.read(X, N)
    a = strata.gail_simon(X, N)
    b = strata.gail_simon(estimates=[*s.d, math.nan], std_errors=[*np.sqrt(s.var), 1])
    assert a.more == pytest.approx(b.more)
    up = strata.gail_simon(estimates=[1, 2, 3], std_errors=[1, 1, 1])
    assert (up.statistic, up.p_value) == (0, 1)
    assert up.more["p_positive"] < 0.05 and up.more["p_negative"] == 1


def test_mantel_fleiss_says_when_it_is_too_small() -> None:
    small = strata.mantel_fleiss([[[2, 3], [1, 4]]])
    assert not small.more["enough"] and "exact" in small.note
    assert strata.mantel_fleiss(X, N).more["enough"]


def test_stratified_proportion_edges() -> None:
    none = strata.stratified_proportion([0, 0], [10, 20])
    assert none.estimate == 0 and none.conf_low == 0 and 0.05 < none.conf_high < 0.3
    everybody = strata.stratified_proportion([10, 20], [10, 20])
    assert everybody.conf_low == pytest.approx(1 - none.conf_high)
    one = strata.stratified_proportion([20], [50])
    assert one.conf_low == pytest.approx(shares.proportion(20, 50).conf_low)
    assert "no subjects" in strata.stratified_proportion([0], [0]).note
    empty = strata.stratified_proportion([4, 0], [10, 0], [1, 1])
    assert empty.estimate == pytest.approx(0.4)


# ---- what is refused -----------------------------------------------------


@pytest.mark.parametrize(
    "call, words",
    [
        ("cmh(3)", "list of tables"),
        ("cmh([])", "same size"),
        ("cmh([[[1, 2], [3, 4]], [[1, 2, 3], [3, 4, 5]]])", "same size"),
        ("cmh([[1, 2]], denominator=[[4, 5], [6, 7]])", "1 strata"),
        ("cmh([1, 2], denominator=[4, 5])", "one row for each stratum"),
        ("cmh([[1, 'a']], denominator=[[4, 5]])", "one row for each stratum"),
        ("cmh([[1, 2]], [[4, 5]], 'rows')", "any difference"),
        ("cmh([[1, 2]], [[4, 5]], scores='ranks')", "rank"),
        ("cmh([[1, 2]], [[4, 5]], 'correlation', row_scores=[1])", "need 2"),
        ("cmh([[1, 2]], [[4, 5]], scores='rank')", 'kind="row means"'),
        ("cmh([[1, 2]], [[4, 5]], row_scores=[1, 2])", 'kind="correlation"'),
        ("cmh([[1, 2]], [[4, 5]], column_scores=[1, 2])", 'kind="row means"'),
        ("cmh([[1, 2]], [[4, 5]], 'row means', row_scores=[1, 2])", "column_scores="),
        ("common_risk_ratio([[[1, 2, 3], [3, 4, 5]]])", "cmh()"),
        ("common_risk_difference([[1, 2]], [[4, 5]], 'mn')", "miettinen-nurminen"),
        ("common_odds_ratio([[1, 2]], [[4, 5]], 'wald')", "mantel-haenszel"),
        ("common_risk_difference([[1, 2]], [[4, 5]], confidence=95)", "0.95"),
        ("common_risk_difference([[1, 2]], [[4, 5]], not_worse_by=.1)", "higher"),
        ("stratified_proportion([1, 2], [4, 5], [1])", "for each stratum"),
        ("stratified_proportion([1, 2], [4, 5], [-1, 2])", "0 or more"),
        ("gail_simon()", "std_errors"),
        ("gail_simon([[[1, 2], [3, 4]]], estimates=[1])", "not both"),
        ("gail_simon(estimates=[1, 2], std_errors=[1])", "2 estimates"),
        ("van_elteren([1, 2], [3], ['a'], ['a'])", "x_strata has 1"),
        ("cmh([[5, 2]], [[4, 5]])", ""),
    ],
)
def test_refused(call: str, words: str) -> None:
    with pytest.raises(InputError) as e:
        eval(call, SPACE)
    assert words in str(e.value)
