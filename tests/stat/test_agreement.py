"""Every value of ``validation/expected/agreement.csv``, and what must always hold."""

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
from tabsummary.stat import agreement as ag
from tabsummary.stat import shares
from tabsummary.stat._answer import Answer

VALIDATION = Path(__file__).parents[2] / "validation"
with (VALIDATION / "expected" / "agreement.csv").open(encoding="utf-8") as f:
    ROWS = list(csv.DictReader(f))
with (VALIDATION / "sas/examples/logistic_roc/data.csv").open(encoding="utf-8") as f:
    MARKERS = [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]

SPACE = {name: getattr(ag, name) for name in ag.__all__} | {
    "SICK": [r["outcome"] for r in MARKERS],
    "ALBUMIN": [r["albumin"] for r in MARKERS],
    "PROTEIN": [r["protein"] for r in MARKERS],
    "SCORE": [r["score"] for r in MARKERS],
}


def pick(answer: Any, path: str) -> float:
    """``"2.more.best.0"`` read from an answer or a list of them."""
    for part in path.split("."):
        if isinstance(answer, Answer):
            answer = getattr(answer, part)
        else:
            answer = answer[int(part) if part.isdigit() else part]
    return float("nan" if answer is None else answer)


@pytest.mark.parametrize("row", ROWS, ids=lambda r: f"{r['test']}:{r['element']}")
def test_expected(row: dict[str, str]) -> None:
    got = pick(eval(row["test"], SPACE), row["element"])
    want = float(row["value"])
    assert got == pytest.approx(want, abs=float(row["tolerance"]), rel=0)


def test_every_function_and_choice_has_an_expected_value() -> None:
    calls = " ".join(r["test"] for r in ROWS)
    for name in ag.__all__:
        assert f"{name}(" in calls
    for weights in ag._WEIGHTS:
        assert f"'{weights}'" in calls


def test_catalogue_names_every_function_and_its_calls_run() -> None:
    assert sorted(e.name for e in ag.CATALOGUE) == sorted(ag.__all__)
    space = {
        "new": [3, 4, 5, 8],
        "old": [2, 1, 6, 3],
        "truth": [0, 1, 0, 1],
        "score": [2, 1, 6, 9],
        "ts": type("ts", (), {"stat": ag}),
    }
    for entry in ag.CATALOGUE:
        got = eval(entry.direct, space)
        answers = got if isinstance(got, list) else [got]
        assert all(isinstance(a, Answer) for a in answers)


def explained(got: Answer) -> None:
    """A missing number always comes with a note, and nothing has no width."""
    seen = (got.estimate, got.conf_low, got.conf_high, got.statistic, got.p_value)
    if any(v is not None and math.isnan(v) for v in seen):
        assert got.note, got
    if got.conf_low is not None and got.conf_low == got.conf_high:
        assert got.note, got
    if got.p_value is not None and not math.isnan(got.p_value):
        assert 0 <= got.p_value <= 1


# ---- kappa ---------------------------------------------------------------

TABLE = [[10, 4, 1], [5, 10, 12], [2, 4, 12]]


@pytest.mark.parametrize("weights", [None, "linear", "quadratic"])
def test_kappa_does_not_care_who_is_first(weights: str | None) -> None:
    a = ag.kappa(TABLE, weights)
    b = ag.kappa(np.transpose(TABLE), weights)
    c = ag.kappa(np.array(TABLE)[::-1, ::-1], weights)
    for other in (b, c):
        assert a.estimate == pytest.approx(other.estimate)
        assert a.std_error == pytest.approx(other.std_error)
        assert a.statistic == pytest.approx(other.statistic)


def test_kappa_weights_are_equal_for_two_categories() -> None:
    a = ag.kappa([[20, 5], [7, 30]])
    for weights in ("linear", "quadratic"):
        assert ag.kappa([[20, 5], [7, 30]], weights).std_error == pytest.approx(
            a.std_error
        )


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize(
    "table, estimate, words",
    [
        ([[7, 0], [0, 9]], 1, "standard error is 0"),
        ([[0, 7], [7, 0]], -1, "standard error is 0"),
        ([[7, 0], [0, 0]], math.nan, "one category"),
        ([[0, 0], [0, 0]], math.nan, "empty"),
        ([[5]], math.nan, "one category"),
        ([[0, 7], [0, 0]], 0, "standard error is 0"),
    ],
)
def test_kappa_at_the_ends(table: Any, estimate: float, words: str) -> None:
    got = ag.kappa(table)
    assert got.estimate == pytest.approx(estimate, nan_ok=True)
    assert math.isnan(got.conf_low) and words in got.note
    explained(got)


# ---- icc -----------------------------------------------------------------

RATINGS = [[9, 2, 5, 8], [6, 1, 3, 2], [8, 4, 6, 8], [7, 1, 2, 6], [10, 5, 6, 9]]


def test_icc_consistency_forgives_a_rater_who_is_always_higher() -> None:
    higher = np.array(RATINGS) + np.array([0, 0, 30, 0])
    a, b = (ag.icc(r, 3) for r in (RATINGS, higher))
    assert a.estimate == pytest.approx(b.estimate)
    assert ag.icc(higher, 2).estimate < ag.icc(RATINGS, 2).estimate / 2


def test_icc_leaves_out_a_subject_with_a_missing_rating() -> None:
    got = ag.icc([*RATINGS, [3, None, 4, 4], [math.nan, 1, 1, 1]])
    assert got.estimate == pytest.approx(ag.icc(RATINGS).estimate)
    assert got.n == 5 and got.note.startswith("Excluded: 2 subjects with missing")


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize("model", [1, 2, 3])
@pytest.mark.parametrize("average", [False, True])
@pytest.mark.parametrize(
    "ratings",
    [
        [[1, 2]],
        [[1, 1], [1, 1], [1, 1]],
        [[1, 1], [2, 2], [3, 3]],
        [[0.1, 0.4], [0.2, 0.5], [0.3, 0.6]],
        [[1, 2], [2, 1], [1, 2], [2, 1]],
        [[None, 2], [1, None]],
    ],
)
def test_icc_extremes(ratings: Any, model: int, average: bool) -> None:
    explained(ag.icc(ratings, model, average))


def test_icc_of_equal_raters_is_1() -> None:
    for model in (1, 2, 3):
        got = ag.icc([[1, 1], [2, 2], [3, 3]], model)
        assert got.estimate == 1 and "interval is not estimable" in got.note


# ---- limits of agreement -------------------------------------------------

X, Y = [494, 395, 516, 434, 476], [512, 430, 520, 428, 500]


def test_bland_altman_swaps() -> None:
    a, b = ag.bland_altman(X, Y), ag.bland_altman(Y, X)
    assert a.estimate == pytest.approx(-b.estimate)
    assert a.conf_low == pytest.approx(-b.conf_high)
    assert a.statistic == pytest.approx(-b.statistic)
    assert a.more["lower"][0] == pytest.approx(-b.more["upper"][0])
    assert a.more["lower"][1] == pytest.approx(-b.more["upper"][2])


def test_bland_altman_leaves_out_half_a_pair() -> None:
    got = ag.bland_altman([*X, 1, None], [*Y, None, 7])
    assert got.estimate == pytest.approx(ag.bland_altman(X, Y).estimate)
    assert got.n == 5 and "2 pairs" in got.note


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize(
    "x, y",
    [([], []), ([1], [2]), ([1, 2], [1, 2]), ([0.1, 0.2], [0.4, 0.5]), ([None], [1])],
)
def test_bland_altman_extremes(x: list[Any], y: list[Any]) -> None:
    explained(ag.bland_altman(x, y))


# ---- association ---------------------------------------------------------


def test_association_turns_with_the_order() -> None:
    table = np.array([[26, 26, 23], [6, 7, 9], [4, 15, 11]])
    a, b, t = (ag.association(v) for v in (table, table[::-1], table.T))
    for one, other in zip(a[:5], b[:5], strict=True):
        assert one.estimate == pytest.approx(-other.estimate)
        assert one.conf_low == pytest.approx(-other.conf_high)
    for one, other in zip(a[5:], b[5:], strict=True):
        assert one.estimate == pytest.approx(other.estimate)
    # Rows and columns change places: so do the two of Somers.
    assert a[3].estimate == pytest.approx(t[4].estimate)
    assert a[3].std_error == pytest.approx(t[4].std_error)
    assert a[1].std_error == pytest.approx(t[1].std_error)


def test_association_names_and_sign_of_phi() -> None:
    got = {a.measure: a for a in ag.association([[2, 9], [8, 3]])}
    assert list(got) == [*ag._RANK, *ag._CHI_BASED]
    assert got["phi"].estimate == pytest.approx(got["tau-b"].estimate)
    assert got["phi"].estimate == got["Cramer's V"].estimate < 0
    assert got["contingency coefficient"].estimate > 0


def test_association_ignores_an_answer_that_nobody_gave() -> None:
    a = ag.association([[5, 0, 3], [0, 0, 0], [2, 0, 9]])
    b = ag.association([[5, 3], [2, 9]])
    assert [v.estimate for v in a] == pytest.approx([v.estimate for v in b])


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize(
    "table",
    [
        [[7, 0], [0, 9]],
        [[1, 0], [0, 1]],
        [[1, 1], [1, 1]],
        [[3, 4]],
        [[3], [4]],
        [[0, 0], [0, 0]],
        [[5, 0], [3, 2]],
    ],
)
def test_association_extremes(table: Any) -> None:
    for got in ag.association(table):
        explained(got)


@given(st.lists(st.lists(st.integers(0, 6), min_size=3, max_size=3), min_size=2))
@settings(max_examples=60, deadline=None)
def test_association_stays_between_minus_1_and_1(table: list[list[int]]) -> None:
    for got in ag.association(table):
        if got.measure == "phi":  # above 1 is possible in a larger table
            continue
        assert math.isnan(got.estimate) or abs(got.estimate) <= 1 + 1e-9


# ---- yes or no -----------------------------------------------------------


def test_diagnostic_uses_the_method_that_was_asked_for() -> None:
    got = ag.diagnostic(18, 7, 3, 41, "exact", 0.9)
    want = shares.proportion(41, 48, "exact", 0.9)
    assert got[1].measure == "specificity"
    assert (got[1].conf_low, got[1].conf_high) == (want.conf_low, want.conf_high)
    assert got[5].confidence == 0.9
    assert got[5].p_value is None and got[5].statistic is None


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize(
    "four",
    [
        (0, 0, 0, 0),
        (5, 0, 0, 5),
        (0, 5, 5, 0),
        (5, 5, 0, 0),
        (0, 0, 5, 5),
        (5, 0, 2, 9),
    ],
)
def test_diagnostic_extremes(four: tuple[int, ...]) -> None:
    for got in ag.diagnostic(*four):
        explained(got)


def test_diagnostic_note_gives_a_call_that_works() -> None:
    note = ag.diagnostic(5, 2, 0, 9)[6].note
    call = note[note.index("risk_ratio(") :].rstrip(".")
    assert eval(call, {"risk_ratio": shares.risk_ratio}).conf_high > 0


# ---- roc -----------------------------------------------------------------


def test_roc_curve_and_best_cut_by_hand() -> None:
    got = ag.roc([1, 1, 0, 1, 0, 0], [9, 8, 7, 7, 3, 1])
    assert got.estimate == pytest.approx(8.5 / 9)
    assert got.more["cuts"].tolist() == [math.inf, 9, 8, 7, 3, 1]
    assert got.more["sensitivity"] == pytest.approx([0, 1 / 3, 2 / 3, 1, 1, 1])
    assert got.more["specificity"] == pytest.approx([1, 1, 1, 2 / 3, 1 / 3, 0])
    # 8 and 7 are equally good: the higher one.
    assert got.more["best"] == pytest.approx((8, 2 / 3, 1, 2 / 3))


def test_roc_turns_with_the_score_and_says_so() -> None:
    truth, score = SPACE["SICK"], np.array(SPACE["ALBUMIN"])
    a, b = ag.roc(truth, score), ag.roc(truth, -score)
    assert a.estimate == pytest.approx(1 - b.estimate)
    assert a.std_error == pytest.approx(b.std_error)
    assert a.statistic == pytest.approx(-b.statistic)
    assert (a.note is None) and "lower scores" in b.note


def test_roc_area_is_the_area_under_its_curve() -> None:
    got = ag.roc(SPACE["SICK"], SPACE["SCORE"])
    x, y = 1 - got.more["specificity"], got.more["sensitivity"]
    area = float((np.diff(x) * (y[1:] + y[:-1]) / 2).sum())
    assert got.estimate == pytest.approx(area)


def test_roc_limits_stay_inside_0_and_1() -> None:
    got = ag.roc([1, 1, 1, 0, 0, 0], [9, 8, 4, 5, 2, 1])
    assert got.conf_high == 1 and got.conf_low > 0


def test_compare_roc_swaps_and_leaves_out_missing() -> None:
    t, a, b = SPACE["SICK"], SPACE["ALBUMIN"], SPACE["SCORE"]
    one, other = ag.compare_roc(t, a, b), ag.compare_roc(t, b, a)
    assert one.estimate == pytest.approx(-other.estimate)
    assert one.conf_low == pytest.approx(-other.conf_high)
    assert one.p_value == pytest.approx(other.p_value)
    more = ag.compare_roc([*t, 1, 0], [*a, None, 3], [*b, 4, None])
    assert more.estimate == one.estimate
    assert more.n == len(t) and "2 subjects" in more.note


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize(
    "truth, score, words",
    [
        ([1, 1, 0, 0], [4, 3, 2, 1], "standard error is 0"),
        ([1, 1, 0, 0], [5, 5, 5, 5], "standard error is 0"),
        ([1, 1], [4, 3], "are required"),
        ([0, 0], [4, 3], "are required"),
        ([], [], "are required"),
        ([1, 0], [4, 3], "Two subjects"),
    ],
)
def test_roc_extremes(truth: list[int], score: list[int], words: str) -> None:
    for got in (ag.roc(truth, score), ag.compare_roc(truth, score, score)):
        explained(got)
        assert words in got.note


# ---- what is refused -----------------------------------------------------


@pytest.mark.parametrize(
    "call, words",
    [
        ("kappa([[1, 2, 3], [3, 4, 5]])", "as many rows as columns"),
        ("kappa([[1, 2], [3, 4]], 'cohen')", "linear"),
        ("kappa([[1, 2.5], [3, 4]])", "whole numbers"),
        ("icc([[1, 2], [3, 4]], 4)", "1, 2 or 3"),
        ("icc([[1], [3]])", "one variable for each rater"),
        ("icc([1, 3])", "ratings"),
        ("icc([[1, 2], [3]])", "one variable for each rater"),
        ("bland_altman([1, 2], [3])", "x 2, y 1"),
        ("bland_altman([1, 2], [3, 4], coverage=95)", "0.95"),
        ("association([[1, 2]], 95)", "0.95"),
        ("diagnostic(1, 2, 3, -4)", "0 or more"),
        ("diagnostic(1, 2, 3, 4, 'normal')", "wilson"),
        ("roc([1, 2, 0], [3, 4, 5])", "1 (or True)"),
        ("roc([1, 0], [3, 4, 5])", "score 3"),
        ("compare_roc([1, 0], [3, 4], [3])", "score_2 1"),
    ],
)
def test_refused(call: str, words: str) -> None:
    with pytest.raises(InputError) as e:
        eval(call, SPACE)
    assert words in str(e.value)
