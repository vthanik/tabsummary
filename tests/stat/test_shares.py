"""Every value of ``validation/expected/shares.csv``, and what must always hold."""

from __future__ import annotations

import csv
import math
from itertools import product
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy import stats

from tabsummary._errors import InputError
from tabsummary.stat import shares
from tabsummary.stat._answer import Answer

FILE = Path(__file__).parents[2] / "validation" / "expected" / "shares.csv"
with FILE.open(encoding="utf-8") as f:
    ROWS = list(csv.DictReader(f))

# SAS/STAT 15.4 manual, Example 47.10: three drugs, 1 is favourable.
DRUGS = np.repeat(
    [[*d] for d in product((1, 0), repeat=3)], [6, 16, 2, 4, 2, 4, 6, 6], axis=0
).T
SPACE = {name: getattr(shares, name) for name in shares.__all__} | {"DRUGS": DRUGS}


def pick(answer: Any, path: str) -> float:
    """``"more.benefit.0"`` read from an answer."""
    for part in path.split("."):
        if isinstance(answer, Answer):
            answer = getattr(answer, part)
        elif isinstance(answer, dict) and part.isdigit():
            answer = list(answer.values())[int(part)]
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
    for name in shares.__all__:
        assert f"{name}(" in calls
    for name, methods in {
        "proportion": shares.SHARE_INTERVALS,
        "binomial_test": shares._BINOMIAL,
        "chi_square": shares._CHI,
        "risk_difference": shares._DIFFERENCE,
        "risk_ratio": shares._RATIO,
        "odds_ratio": shares._ODDS,
    }.items():
        own = " ".join(r["test"] for r in ROWS if r["test"].startswith(name + "("))
        assert [m for m in methods if f"'{m}'" not in own and m != "pearson"] == []


def test_catalogue_names_every_function_and_its_calls_run() -> None:
    assert sorted(e.name for e in shares.CATALOGUE) == sorted(shares.__all__)
    space = {
        "table": [[10, 4, 1], [5, 10, 12], [2, 4, 12]],
        "week_4": [1, 0, 1],
        "week_8": [1, 1, 1],
        "week_12": [0, 1, 1],
        "ts": type("ts", (), {"stat": shares}),
    }
    for entry in shares.CATALOGUE:
        assert isinstance(eval(entry.direct, space), Answer)


# ---- rules that always hold ----------------------------------------------

PAIRS = [([28, 12], [75, 75]), ([9, 3], [10, 10]), ([1, 6], [43, 29])]


@pytest.mark.parametrize("method", shares._DIFFERENCE)
@pytest.mark.parametrize("x, n", PAIRS)
def test_difference_swaps(x: list[int], n: list[int], method: str) -> None:
    a = shares.risk_difference(x, n, method)
    b = shares.risk_difference(x[::-1], n[::-1], method)
    assert a.estimate == pytest.approx(-b.estimate)
    assert a.conf_low == pytest.approx(-b.conf_high, abs=1e-8)
    assert a.conf_high == pytest.approx(-b.conf_low, abs=1e-8)
    if a.statistic is not None:
        assert a.statistic == pytest.approx(-b.statistic)
        assert a.p_value == pytest.approx(b.p_value)
    assert a.conf_low < a.estimate < a.conf_high


@pytest.mark.parametrize(
    "f, method",
    [(shares.risk_ratio, m) for m in shares._RATIO]
    + [(shares.odds_ratio, m) for m in shares._ODDS],
)
@pytest.mark.parametrize("x, n", PAIRS)
def test_ratio_swaps(f: Any, method: str, x: list[int], n: list[int]) -> None:
    a, b = f(x, n, method), f(x[::-1], n[::-1], method)
    assert a.estimate == pytest.approx(1 / b.estimate)
    assert a.conf_low == pytest.approx(1 / b.conf_high, rel=1e-8)
    assert a.conf_high == pytest.approx(1 / b.conf_low, rel=1e-8)
    assert a.p_value == pytest.approx(b.p_value)


@pytest.mark.parametrize("method", shares._DIFFERENCE)
def test_wider_confidence_is_wider(method: str) -> None:
    got = [
        shares.risk_difference([7, 3], [20, 22], method, c) for c in (0.8, 0.9, 0.99)
    ]
    assert got[0].conf_low > got[1].conf_low > got[2].conf_low
    assert got[0].conf_high < got[1].conf_high < got[2].conf_high


@given(st.integers(1, 60), st.integers(1, 60), st.data())
@settings(max_examples=150, deadline=None)
def test_score_limits_are_where_the_test_says(n1: int, n2: int, data: Any) -> None:
    x1, x2 = data.draw(st.integers(0, n1)), data.draw(st.integers(0, n2))
    a = shares.risk_difference([x1, x2], [n1, n2], "miettinen-nurminen")
    assert -1 <= a.conf_low <= a.estimate <= a.conf_high <= 1
    for limit, z in ((a.conf_low, 1), (a.conf_high, -1)):
        if abs(limit) < 1:
            seen = shares._difference_score(x1, n1, x2, n2, limit, True)
            assert float(seen) == pytest.approx(z * 1.959963984540054, abs=1e-5)


@given(st.integers(0, 40), st.integers(1, 40), st.sampled_from([0.8, 0.95, 0.99]))
@settings(max_examples=100, deadline=None)
def test_blaker_is_inside_clopper_pearson(x: int, more: int, level: float) -> None:
    n = x + more
    wide = shares.proportion(x, n, "exact", level)
    tight = shares.proportion(x, n, "blaker", level)
    assert wide.conf_low - 1e-9 <= tight.conf_low <= tight.estimate
    assert tight.estimate <= tight.conf_high <= wide.conf_high + 1e-9


def test_difference_fit_is_the_maximum_of_the_likelihood() -> None:
    """The closed form against a search, for every small table."""
    grid = np.linspace(0, 1, 2001)
    for x1, x2 in product(range(5), range(4)):
        for d in (-0.6, -0.1, 0.0, 0.25, 0.7):
            q1, q2 = shares._difference_fit(
                np.array(x1 / 4), np.array(4.0), np.array(x2 / 3), np.array(3.0), d
            )
            p2 = grid[(grid + d >= 0) & (grid + d <= 1)]
            chance = stats.binom.pmf(x1, 4, np.clip(p2 + d, 0, 1))
            chance = chance * stats.binom.pmf(x2, 3, p2)
            mine = stats.binom.pmf(x1, 4, q1) * stats.binom.pmf(x2, 3, q2)
            assert mine >= chance.max() * (1 - 1e-9)


# ---- edges ---------------------------------------------------------------


@pytest.mark.parametrize("method", shares.SHARE_INTERVALS)
def test_proportion_edges(method: str) -> None:
    none, all_, empty = (
        shares.proportion(x, n, method) for x, n in ((0, 20), (20, 20), (0, 0))
    )
    assert math.isnan(empty.estimate) and math.isnan(empty.conf_low) and empty.note
    assert (none.estimate, all_.estimate) == (0, 1)
    if method == "wald":
        assert math.isnan(none.conf_high) and "wilson" in none.note
    else:
        assert none.conf_low == 0 < none.conf_high
        assert all_.conf_low < 1 == all_.conf_high


@pytest.mark.parametrize("method", shares._DIFFERENCE)
def test_difference_edges(method: str) -> None:
    empty = shares.risk_difference([0, 3], [0, 10], method)
    assert math.isnan(empty.estimate) and math.isnan(empty.conf_low) and empty.note
    for x in ([0, 0], [12, 15], [12, 0]):
        a = shares.risk_difference(x, [12, 15], method)
        assert a.estimate == x[0] / 12 - x[1] / 15
        if method == "wald":
            assert math.isnan(a.conf_low) and math.isnan(a.p_value) and a.note
        else:
            assert a.conf_low < a.conf_high
        if "corrected" in method and "wald" in method:
            assert a.note
    single = shares.risk_difference([1, 0], [1, 1], method)
    assert single.estimate == 1


@pytest.mark.parametrize("method", shares._RATIO)
def test_ratio_edges(method: str) -> None:
    score = method != "log"
    zero = shares.risk_ratio([0, 4], [20, 25], method)
    assert zero.estimate == 0
    assert (zero.conf_low == 0) is score
    assert (0 < zero.conf_high < 5) is score
    under = shares.risk_ratio([4, 0], [25, 20], method)
    assert math.isnan(under.estimate) and math.isnan(under.conf_high) and under.note
    assert (under.conf_low > 0) is score
    both = shares.risk_ratio([0, 0], [25, 20], method)
    assert math.isnan(both.estimate) and math.isnan(both.conf_low) and both.note
    full = shares.risk_ratio([25, 20], [25, 20], method)
    assert full.estimate == 1
    assert (full.conf_low < 1 < full.conf_high) is score
    assert math.isnan(shares.risk_ratio([0, 1], [0, 2], method).estimate)


@pytest.mark.parametrize("method", shares._ODDS)
def test_odds_edges(method: str) -> None:
    good = method != "log"
    zero = shares.odds_ratio([0, 4], [20, 25], method)
    assert zero.estimate == 0
    assert (zero.conf_low == 0 < zero.conf_high) is good
    under = shares.odds_ratio([20, 4], [20, 25], method)
    assert math.isnan(under.estimate) and math.isnan(under.conf_high) and under.note
    assert (under.conf_low > 1) is good
    for x in ([0, 0], [20, 25]):
        both = shares.odds_ratio(x, [20, 25], method)
        assert math.isnan(both.estimate) and math.isnan(both.conf_low) and both.note
    assert math.isnan(shares.odds_ratio([0, 1], [0, 2], method).estimate)


def test_number_needed_edges() -> None:
    a = shares.number_needed([28, 12], [75, 75])
    b = shares.number_needed([12, 28], [75, 75])
    c = shares.number_needed([12, 28], [75, 75], higher_is_better=False)
    assert (a.measure, c.measure) == ("number needed to treat",) * 2
    assert b.measure == "number needed to harm"
    assert a.estimate == b.estimate == c.estimate == pytest.approx(75 / 16)
    assert a.conf_low == pytest.approx(b.conf_low)
    crossing = shares.number_needed([30, 28], [100, 100])
    assert math.isnan(crossing.conf_low) and "infinity" in crossing.note
    assert crossing.more["benefit"][1] == math.inf
    assert math.isnan(shares.number_needed([5, 5], [10, 10]).estimate)
    assert math.isnan(shares.number_needed([0, 5], [0, 10]).conf_low)


def test_tables_edges() -> None:
    a = shares.chi_square([[3, 0, 9], [0, 0, 0], [8, 0, 2]])
    b = shares.chi_square([[3, 9], [8, 2]])
    assert (a.df, a.statistic) == (1, b.statistic)
    for f in (shares.chi_square, shares.fisher):
        for t in ([[0, 0], [0, 0]], [[3, 0], [5, 0]], [[3, 4], [0, 0]]):
            assert math.isnan(f(t).p_value) and f(t).note
        assert f([3, 8], [12, 10]).p_value == f([[3, 9], [8, 2]]).p_value
    assert shares.fisher([[1, 1], [1, 1]]).p_value == pytest.approx(1)
    # One cell of four is 25%: said. One of six is 17%: not, as in SAS.
    assert "25% of the cells" in shares.chi_square([[4, 8], [16, 90]]).note
    assert shares.chi_square([[4, 20, 60], [16, 60, 160]]).note is None


def test_fisher_is_the_same_in_every_order() -> None:
    t = np.array([[10, 4, 1, 0], [5, 10, 12, 2], [2, 4, 12, 5]])
    want = shares.fisher(t).p_value
    assert shares.fisher(t.T).p_value == pytest.approx(want, rel=1e-10)
    assert shares.fisher(t[::-1, [2, 0, 3, 1]]).p_value == pytest.approx(
        want, rel=1e-10
    )


@given(st.lists(st.integers(0, 5), min_size=6, max_size=6))
@settings(max_examples=60, deadline=None)
def test_fisher_against_every_table(cells: list[int]) -> None:
    """2 by 3 tables, all tables with the same margins listed by hand."""
    t = np.array(cells).reshape(2, 3)
    if (t.sum(0) == 0).any() or (t.sum(1) == 0).any():
        return
    lf = np.vectorize(math.lgamma)
    n, columns = t.sum(), t.sum(0)
    fixed = lf(t.sum(1) + 1).sum() + lf(columns + 1).sum() - math.lgamma(n + 1)
    chances = []
    for top in product(*(range(c + 1) for c in columns)):
        if sum(top) == t[0].sum():
            full = np.array([top, columns - top])
            chances.append(math.exp(fixed - lf(full + 1).sum()))
    seen = math.exp(fixed - lf(t + 1).sum())
    want = sum(c for c in chances if c <= seen * (1 + 1e-7))
    assert shares.fisher(t).p_value == pytest.approx(want, rel=1e-9)


def test_fisher_stops_a_table_that_is_too_large() -> None:
    with pytest.raises(InputError, match="too large"):
        shares.fisher(np.full((5, 5), 40), limit=100_000)


def test_exact_tests_are_never_above_fisher() -> None:
    for x1, x2 in product(range(0, 9, 2), range(0, 11, 2)):
        a = shares.boschloo([x1, x2], [8, 10])
        assert a.p_value <= a.more["fisher_p"] + 1e-12
        flipped = shares.barnard([x2, x1], [10, 8])
        want = shares.barnard([x1, x2], [8, 10])
        assert flipped.p_value == pytest.approx(want.p_value, abs=1e-9)
        assert flipped.statistic == pytest.approx(-want.statistic)
    for f in (shares.barnard, shares.boschloo):
        assert f([0, 0], [8, 10]).p_value == pytest.approx(1)
        assert math.isnan(f([0, 3], [0, 10]).p_value)


def test_margins() -> None:
    f = shares.risk_difference
    a = f([56, 48], [70, 80], not_worse_by=0.1, higher_is_better=True)
    assert a.more["met"] and a.p_value < 0.025 and a.confidence == 0.95
    b = f([56, 48], [70, 80], not_worse_by=0.1, higher_is_better=False)
    assert not b.more["met"] and b.p_value > 0.9
    c = f([300, 340], [1000, 1050], equal_within=0.1)
    assert c.confidence == 0.90 and c.more["margins"] == (-0.1, 0.1)
    assert c.more["met"] and c.p_value < 0.05
    d = f([300, 340], [1000, 1050], equal_within=(-0.01, 0.1), confidence=0.95)
    assert not d.more["met"] and d.confidence == 0.95 and d.p_value > 0.05


@pytest.mark.parametrize("method", shares._DIFFERENCE)
@pytest.mark.parametrize("margin", [0.02, 0.08, 0.15, 0.3])
def test_margin_p_agrees_with_the_interval(method: str, margin: float) -> None:
    a = shares.risk_difference(
        [20, 22], [40, 42], method, not_worse_by=margin, higher_is_better=True
    )
    assert (a.p_value < 0.025) is a.more["met"]


@pytest.mark.parametrize(
    "arguments, text",
    [
        ({"not_worse_by": 0.1}, "what is good"),
        ({"not_worse_by": 10, "higher_is_better": True}, "percentage points"),
        ({"higher_is_better": True}, "needs not_worse_by"),
        ({"equal_within": (0.1, -0.1)}, "lower"),
        ({"equal_within": "x"}, "pair"),
        ({"equal_within": 0.1, "not_worse_by": 0.1}, "not both"),
        ({"method": "wilson"}, "newcombe"),
        ({"confidence": 95}, "0.95"),
    ],
)
def test_difference_errors(arguments: dict[str, Any], text: str) -> None:
    with pytest.raises(InputError, match=text):
        shares.risk_difference([1, 2], [10, 10], **arguments)


def test_other_errors() -> None:
    for call, text in (
        (lambda: shares.proportion([1, 2], [3, 4]), "one group"),
        (lambda: shares.risk_difference([1], [3]), "Two groups"),
        (lambda: shares.risk_difference([4, 1], [3, 3]), "whole numbers"),
        (lambda: shares.risk_difference([1, 1], [2000, 2000], "exact"), "too large"),
        (lambda: shares.barnard([1, 1], [2000, 2000]), "too large"),
        (lambda: shares.chi_square([1, 2]), "rows and columns"),
        (lambda: shares.chi_square([[1, 2], [3]]), "different lengths"),
        (lambda: shares.chi_square([[1, -2], [3, 1]]), "counts"),
        (lambda: shares.chi_square(np.ones((2, 3)), method="corrected"), "2 by 2"),
        (lambda: shares.goodness_of_fit([1, 2], [0.5, 0.6]), "add up"),
        (lambda: shares.goodness_of_fit([1, 2], [0, 1]), "above 0"),
        (lambda: shares.goodness_of_fit([1, 2], [1]), "2 counts"),
        (lambda: shares.goodness_of_fit([1, 0.5]), "whole numbers"),
        (lambda: shares.binomial_test(1, 2, 25), "between 0 and 1"),
        (lambda: shares.cochran_armitage([1, 2], [3, 3], [1]), "scores"),
        (lambda: shares.mcnemar(np.ones((3, 3))), "2 rows"),
        (lambda: shares.bowker(np.ones((2, 3))), "as many rows"),
        (lambda: shares.cochran_q([1, 0]), "two or more"),
        (lambda: shares.cochran_q([1, 0], [1]), "each subject"),
        (lambda: shares.cochran_q([1, 0], [1, 2]), "0 .no. and 1"),
    ):
        with pytest.raises(InputError, match=text):
            call()


# ---- pairs and trend -----------------------------------------------------


def test_pairs_edges() -> None:
    for method, interval in product(shares._MCNEMAR, shares._PAIRED):
        none = shares.mcnemar([[0, 0], [0, 0]], method, interval=interval)
        assert math.isnan(none.estimate) and math.isnan(none.p_value)
        same = shares.mcnemar([[5, 0], [0, 7]], method, interval=interval)
        assert same.estimate == 0
        assert same.p_value == 1 if method == "exact" else math.isnan(same.p_value)
        if interval == "wald":
            assert math.isnan(same.conf_low) and same.note
        else:
            assert same.conf_low <= 0 <= same.conf_high
        one = shares.mcnemar([[0, 9], [0, 0]], method, interval=interval)
        assert one.estimate == 1
        a = shares.mcnemar([[30, 12], [5, 40]], method, interval=interval)
        b = shares.mcnemar([[30, 5], [12, 40]], method, interval=interval)
        assert a.conf_low == pytest.approx(-b.conf_high, abs=1e-9)
        assert a.p_value == b.p_value


def test_bowker_and_q_edges() -> None:
    sparse = shares.bowker([[5, 2, 0], [6, 4, 0], [0, 0, 9]])
    assert (sparse.df, sparse.more["df_used"], sparse.statistic) == (3, 1, 2.0)
    assert "2 pairs" in sparse.note
    assert math.isnan(shares.bowker(np.eye(3)).p_value)
    two = shares.bowker([[30, 12], [5, 40]])
    assert two.statistic == shares.mcnemar([[30, 12], [5, 40]]).statistic
    first = [1] * 42 + [0] * 45
    second = [1] * 30 + [0] * 12 + [1] * 5 + [0] * 40
    q = shares.cochran_q(first, second)
    assert q.statistic == pytest.approx(two.statistic) and q.n == 87
    missing = shares.cochran_q([*first, None], [*second, 1])
    assert missing.statistic == q.statistic and missing.n == 87
    assert math.isnan(shares.cochran_q([1, 1], [1, 1]).p_value)
    assert math.isnan(shares.cochran_q([None], [1]).p_value)


def test_trend_turns_with_the_scores() -> None:
    x, n = [6, 7, 9], [32, 33, 32]
    up = shares.cochran_armitage(x, n)
    down = shares.cochran_armitage(x[::-1], n[::-1])
    assert up.statistic > 0 and up.statistic == pytest.approx(-down.statistic)
    assert up.p_value == pytest.approx(down.p_value)
    for x in ([0, 0, 0], n):
        assert math.isnan(shares.cochran_armitage(x, n).p_value)
    assert math.isnan(shares.cochran_armitage([0], [0]).p_value)


# ---- posterior of a proportion ----


R_BETA = (
    0.352527999029,
    0.172276213632,
    0.567766093841,
    0.946029435731,
    0.695548138830,
)


def test_beta_posterior_as_scipy_and_r() -> None:
    a = shares.beta_posterior(7, 20, prior=(0.5, 0.5), above=[0.2, 0.3])
    after = stats.beta(7.5, 13.5)
    assert a.estimate == pytest.approx(after.mean())
    assert a.std_error == pytest.approx(after.std())
    assert (a.conf_low, a.conf_high) == pytest.approx(after.interval(0.95))
    # R: qbeta(c(.5, .025, .975), 7.5, 13.5); pbeta(c(.2, .3), 7.5, 13.5, lower = FALSE)
    assert a.more["median"] == pytest.approx(R_BETA[0], abs=1e-9)
    assert (a.conf_low, a.conf_high) == pytest.approx(R_BETA[1:3], abs=1e-9)
    assert list(a.more["above"]) == [0.2, 0.3]
    assert list(a.more["above"].values()) == pytest.approx(R_BETA[3:], abs=1e-9)
    assert a.note == (
        "Probability that the proportion is above 0.2: 0.9460; above 0.3: 0.6955."
    )
    assert (a.conf_method, a.n) == ("credible interval, beta prior (0.5, 0.5)", 20)
    assert a.more["posterior"] == (7.5, 13.5)


def test_beta_posterior_edges() -> None:
    # Without a subject the posterior is the prior: flat, so everything is known.
    a = shares.beta_posterior(0, 0, above=0.3)
    assert (a.estimate, a.conf_low, a.conf_high) == pytest.approx((0.5, 0.025, 0.975))
    assert a.more["above"] == {0.3: pytest.approx(0.7)}
    assert shares.beta_posterior(3, 10).note is None
    assert shares.beta_posterior(3, 10).more["above"] == {}
    narrow = shares.beta_posterior(3, 10, confidence=0.9)
    assert (narrow.conf_low or 0) > (shares.beta_posterior(3, 10).conf_low or 0)
    for prior in ((0, 1), (1,), 1, (1, "1"), (math.nan, 1)):
        with pytest.raises(InputError, match="prior="):
            shares.beta_posterior(3, 10, prior=prior)
    for above in (30, -0.1, "high", [], True):
        with pytest.raises(InputError, match="above="):
            shares.beta_posterior(3, 10, above=above)
    with pytest.raises(InputError, match="one group"):
        shares.beta_posterior([3, 4], [10, 10])


def size(value: Any) -> int:
    """The bytes of all arrays in it."""
    if isinstance(value, list | tuple):
        return sum(map(size, value))
    return value.nbytes if isinstance(value, np.ndarray) else 0


def test_an_exact_test_that_is_too_large_keeps_nothing_in_memory() -> None:
    """A notebook keeps the last error, and it kept the half-made tables too."""
    with pytest.raises(InputError, match="too large") as error:
        shares.fisher(np.full((5, 5), 160))
    held = 0
    for one in (error.value, error.value.__context__, error.value.__cause__):
        trace = one.__traceback__ if one else None
        while trace:
            held += sum(map(size, trace.tb_frame.f_locals.values()))
            trace = trace.tb_next
    assert held < 1_000_000
