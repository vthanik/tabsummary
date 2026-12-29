"""The Cox model against R. Values: validation/expected/survival.csv."""

from __future__ import annotations

import csv
import time as clock
from collections import defaultdict
from itertools import permutations
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tabular_summary import _errors
from tabular_summary.stat._cox import CoxFit, fit_cox

ROOT = Path(__file__).parents[2] / "validation"


def _expected() -> dict[str, dict[str, tuple[float, float]]]:
    out: dict[str, dict[str, tuple[float, float]]] = defaultdict(dict)
    with (ROOT / "expected/survival.csv").open() as f:
        for r in csv.DictReader(f):
            out[r["test"]][r["element"]] = float(r["value"]), float(r["tolerance"])
    return out


EXPECTED = _expected()


def data(name: str) -> dict[str, np.ndarray]:
    a = np.genfromtxt(ROOT / f"data/{name}.csv", delimiter=",", names=True)
    return {k: a[k] for k in a.dtype.names}


VET, HEART = data("veteran"), data("heart")
MONTH = np.ceil(VET["time"] / 30)


def check(test: str, fit: CoxFit) -> None:
    for name, (value, tolerance) in EXPECTED[test].items():
        i = [int(c) - 1 for c in name if c.isdigit()]
        ours = {
            "coef": lambda i=i: fit.coef[i[0]],
            "cov": lambda i=i: fit.cov[i[0], i[1]],
            "robust": lambda i=i: fit.robust_cov[i[0], i[1]],
            "loglik": lambda i=i: fit.loglik0 if i else fit.loglik,
            "score": lambda: fit.score_test,
        }[name.rstrip("0123456789")]()
        assert ours == pytest.approx(value, abs=1e-10, rel=tolerance), name
    assert fit.converged
    assert fit.note is None


def columns(d: dict[str, np.ndarray], *names: str) -> np.ndarray:
    return np.column_stack([d[n] for n in names])


@pytest.mark.parametrize("name", ["efron", "breslow", "exact"])
def test_as_r(name: str) -> None:
    ties = {"exact": "discrete"}.get(name, name)  # R has another name for it.
    v, h = VET, HEART
    x = columns(v, "trt", "karno", "age")
    check(f"cox veteran {name}", fit_cox(v["time"], v["event"], x, ties=ties))
    check(f"cox heavy ties {name}", fit_cox(MONTH, v["event"], x[:, :2], ties=ties))
    fit = fit_cox(MONTH, v["event"], x[:, :2], strata=v["cell"], ties=ties)
    check(f"cox strata {name}", fit)
    x = columns(h, "transplant", "age", "surgery")
    fit = fit_cox(h["stop"], h["event"], x, start=h["start"], ties=ties)
    check(f"cox intervals {name}", fit)


@pytest.mark.parametrize("ties", ["efron", "breslow"])
def test_robust_weights_offset(ties: str) -> None:
    v, h = VET, HEART
    x = columns(h, "transplant", "age")
    fit = fit_cox(
        h["stop"], h["event"], x, start=h["start"], ties=ties, cluster=h["id"]
    )
    check(f"cox cluster {ties}", fit)
    fit = fit_cox(
        MONTH,
        v["event"],
        columns(v, "trt", "karno"),
        strata=v["cell"],
        ties=ties,
        weights=1 + v["age"] % 3 / 2,
        offset=v["age"] / 100,
        cluster=v["age"],
    )
    check(f"cox weights {ties}", fit)


def test_tests_of_some_columns() -> None:
    want = EXPECTED["cox part"]
    fit = fit_cox(VET["time"], VET["event"], columns(VET, "trt", "karno", "age"))
    for name, ours in (
        ("wald", fit.wald([0])),
        ("score", fit.score([0])),
        ("likelihood ratio", fit.likelihood_ratio([0])),
    ):
        assert ours.statistic == pytest.approx(want[name][0], rel=1e-6), name
        assert ours.df == 1
        assert ours.method.lower() == f"{name} test"
    assert fit.score().statistic == pytest.approx(fit.score_test, rel=1e-9)
    both = fit.wald()
    assert both.df == 3
    b = fit.coef
    assert both.statistic == pytest.approx(b @ np.linalg.inv(fit.cov) @ b)


def test_discrete_ties_as_printed_by_sas() -> None:
    """PROC PHREG TIES=DISCRETE, up to 8 tied events in a stratum."""
    d = data("birthweight")
    x = columns(d, "weight", "smoke", "hypertension", "irritability")
    fit = fit_cox(2 - d["low"], d["low"], x, strata=d["age"], ties="discrete")
    ours = {f"coef{i + 1}": b for i, b in enumerate(fit.coef)}
    ours |= {f"se{i + 1}": s for i, s in enumerate(np.sqrt(np.diag(fit.cov)))}
    ours |= {
        "likelihood ratio": fit.likelihood_ratio().statistic,
        "score": fit.score_test,
        "wald": fit.wald().statistic,
        "loglik0": fit.loglik0,
    }
    assert set(ours) == set(EXPECTED["birthweight"])
    for name, value in ours.items():
        want, tolerance = EXPECTED["birthweight"][name]
        assert value == pytest.approx(want, abs=tolerance), name


def test_exact_ties_as_calculated_by_sas() -> None:
    """PROC PHREG TIES=EXACT, run on the pilot study: in days, and in months."""
    d = pd.read_csv(ROOT / "runs/examples/run_models/data.csv")
    d = d.dropna(subset=["days"])
    x = np.column_stack([d.trt == 2, d.trt == 3, d.age, d.sex == "M"]).astype(float)
    want = {
        1: ([1.1324879725869, 1.10754433029781, 0.01447899823717, 0.03339363168779],
            [0.23354921872684, 0.23582368413388, 0.01115592766024, 0.1700903723342],
            1386.30202059883, 1351.18747347348),
        30.4375: (None, None, 776.194400935203, 741.262418559241),
    }  # fmt: skip
    for days, (coef, se, before, after) in want.items():
        fit = fit_cox(np.ceil(d["days"] / days), d["stopped"], x, ties="exact")
        assert fit.converged
        assert -2 * fit.loglik0 == pytest.approx(before, rel=1e-12)
        assert -2 * fit.loglik == pytest.approx(after, rel=1e-12)
        if coef is not None:
            assert fit.coef == pytest.approx(coef, rel=1e-7)
            assert np.sqrt(np.diag(fit.cov)) == pytest.approx(se, rel=1e-7)


def test_exact_ties_are_the_mean_over_all_orders() -> None:
    """The definition, by hand: every order of the tied events is equally possible."""
    time = np.array([1, 1, 1, 2, 3, 3, 4, 4.0])
    event = np.array([1, 1, 1, 0, 1, 1, 1, 1.0])
    x = np.array([0.2, 1.0, -0.5, 0.7, 0.1, 0.9, 1.5, -0.3])
    beta = np.array([0.8])

    def chance(order: tuple[int, ...]) -> float:
        out, left = 1.0, list(range(8))
        for i in order:
            left = [j for j in left if time[j] >= time[i]]
            out *= np.exp(beta[0] * x[i]) / np.exp(beta[0] * x[left]).sum()
            left.remove(i)
        return out

    whole = sum(
        chance((*a, *b, *c))
        for a in permutations([0, 1, 2])
        for b in permutations([4, 5])
        for c in permutations([6, 7])
    )
    problem = fit_cox(time, event, x, ties="exact").problem
    loglik, slope, info = problem.evaluate(beta)
    assert loglik == pytest.approx(np.log(whole), abs=1e-12)
    h = 1e-5
    low, high = (problem.evaluate(beta + s) for s in (-h, h))
    assert slope[0] == pytest.approx((high[0] - low[0]) / (2 * h), rel=1e-7)
    assert info[0, 0] == pytest.approx((low[1][0] - high[1][0]) / (2 * h), rel=1e-7)


@pytest.mark.parametrize("ties", ["efron", "breslow", "exact", "discrete"])
def test_no_event_in_one_group_has_no_estimate(ties: str) -> None:
    time = np.r_[1:21, 1:21]
    event = np.r_[np.ones(20), np.zeros(20)]
    group = np.r_[np.zeros(20), np.ones(20)]
    other = np.tile([1.0, 2.0, 4.0, 3.0], 10)
    fit = fit_cox(time, event, group, ties=ties)
    assert np.isnan(fit.coef[0])
    assert np.isnan(fit.cov[0, 0])
    assert not fit.converged
    assert "no finite estimate" in str(fit.note)
    # The likelihood has a limit: only the 20 with events are left at risk.
    limit = -np.log(np.arange(1, 21)).sum()
    assert fit.loglik == pytest.approx(limit, abs=1e-7)
    assert np.isnan(fit.wald().statistic)
    assert fit.score().statistic > 10
    # The other covariate keeps its estimate, that of the group with events.
    fit = fit_cox(time, event, np.column_stack([group, other]), ties=ties)
    alone = fit_cox(time[:20], event[:20], other[:20], ties=ties)
    assert np.isnan(fit.coef[0])
    assert fit.coef[1] == pytest.approx(alone.coef[0], abs=1e-6)
    assert fit.cov[1, 1] == pytest.approx(alone.cov[0, 0], abs=1e-6)


def test_very_large_but_finite_ratio_stays() -> None:
    time = np.r_[1:201, 1:201]
    event = np.r_[np.ones(200), np.zeros(199), 1]
    fit = fit_cox(time, event, np.r_[np.ones(200), np.zeros(200)])
    assert fit.converged
    assert 5 < fit.coef[0] < 20


def _trial(n: int = 300) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(1)
    x = np.column_stack([rng.integers(0, 2, n), rng.normal(size=n)])
    own = rng.exponential(np.exp(-x @ [0.4, 0.5]) * 10)
    lost = rng.exponential(20, n)
    return np.minimum(own, lost), (own <= lost).astype(float), x


@pytest.mark.parametrize("ties", ["efron", "breslow", "exact", "discrete"])
@pytest.mark.parametrize("far", [1e3, 1e7])
def test_a_subject_lost_before_the_first_event_changes_nothing(
    ties: str, far: float
) -> None:
    time, event, x = _trial()
    plain = fit_cox(time, event, x, ties=ties)
    more = fit_cox(
        np.r_[time, 1e-6], np.r_[event, 0], np.vstack([x, [1, far]]), ties=ties
    )
    assert more.note is None
    assert more.coef == pytest.approx(plain.coef, abs=1e-8)
    assert np.diag(more.cov) == pytest.approx(np.diag(plain.cov), abs=1e-8)


@pytest.mark.parametrize("far", [1e3, 1e6])
def test_a_shift_within_strata_changes_nothing(far: float) -> None:
    time, event, x = _trial()
    strata = np.arange(len(time)) % 3
    plain = fit_cox(time, event, x, strata=strata)
    x[:, 1] += far * strata
    moved = fit_cox(time, event, x, strata=strata)
    assert moved.note is None
    assert moved.coef == pytest.approx(plain.coef, abs=1e-7)
    # A covariate that is the same for a whole stratum tells nothing.
    fit = fit_cox(time, event, np.column_stack([x, strata * 0.1 + 0.7]), strata=strata)
    assert np.isnan(fit.coef[2])
    assert fit.coef[:2] == pytest.approx(plain.coef, abs=1e-7)


@pytest.mark.parametrize("ties", ["efron", "breslow"])
def test_late_entry_keeps_its_digits(ties: str) -> None:
    """A subject with a very large hazard enters after most of the events."""
    start = np.array([0.0, 0, 0, 2, 3, 6.5])
    time = np.array([1.0, 4, 5, 6, 7, 8])
    event = np.array([1.0, 1, 0, 1, 1, 0])
    x = np.array([[1.0], [0], [1], [2], [3], [50]])
    problem = fit_cox(time, event, x, start=start, ties=ties).problem
    beta = np.array([1.0])
    loglik, slope, info = 0.0, 0.0, 0.0
    for t, own in zip(time[event > 0], x[event > 0, 0], strict=True):
        here = x[(start < t) & (t <= time), 0]
        r = np.exp(here - here.max())
        mean = (r @ here) / r.sum()
        loglik += own - here.max() - np.log(r.sum())
        slope += own - mean
        info += (r @ (here - mean) ** 2) / r.sum()
    found = problem.evaluate(beta)
    assert found[0] == pytest.approx(loglik, abs=1e-9)
    assert found[1][0] == pytest.approx(slope, abs=1e-9)
    assert found[2][0, 0] == pytest.approx(info, abs=1e-9)


def test_nothing_left_beside_a_perfect_split_has_no_estimate() -> None:
    """The event splits perfectly by group. The other covariate then tells nothing."""
    time = [1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 5]
    event = [0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 1]
    group = [1, 1, 0, 1, 1, 1, 1, 1, 1, 0, 1, 0]
    strata = [0] * 7 + [1] * 5
    other = [-3.58, 1, -1.17, 0.35, 0.07, 1.7, 0.96, 0.78, 0.22, 0.21, 0.23, 0.48]
    fit = fit_cox(time, event, np.column_stack([group, other]), strata=strata)
    assert np.isnan(fit.coef).all()
    assert np.isnan(fit.cov).all()
    assert "no finite estimate" in str(fit.note)
    # The same with late entry.
    start = [1.935, 0, 0, 3.807, 0, 0, 0.325, 6.205]
    time = [2.1705, 3.0165, 5.052878, 18.98743, 7.810465, 0.000824, 2.831064, 9.283292]
    x = [
        [1, -1.27], [1, 0.25], [0, 1.07], [1, -0.96],
        [0, -0.52], [0, 0.09], [0, -0.02], [1, -0.32],
    ]  # fmt: skip
    event, strata = [1, 1, 0, 0, 0, 0, 0, 1], [0, 0, 0, 0, 1, 2, 2, 2]
    fit = fit_cox(time, event, x, start=start, strata=strata)
    assert np.isnan(fit.coef).all()


@pytest.mark.parametrize("ties", ["efron", "breslow", "exact", "discrete"])
def test_a_first_step_far_out_is_no_estimate(ties: str) -> None:
    """One subject of a rare level has the event first of all: no end to its hazard."""
    rng = np.random.default_rng(5)
    n = 150
    x = np.column_stack([rng.normal(size=n), np.zeros(n)])
    time, event = np.arange(1.0, n + 1), np.ones(n)
    x[0, 1] = 1
    fit = fit_cox(time, event, x, ties=ties)
    alone = fit_cox(time[1:], event[1:], x[1:, :1], ties=ties)
    assert np.isnan(fit.coef[1])
    assert np.isnan(fit.cov[1, 1])
    assert "no finite estimate" in str(fit.note)
    assert fit.coef[0] == pytest.approx(alone.coef[0], abs=1e-7)
    assert fit.cov[0, 0] == pytest.approx(alone.cov[0, 0], abs=1e-7)
    # The other way round, the same sum of two columns runs away: neither is known.
    x = np.column_stack([x[:, 0], x[:, 0] + x[:, 1]])
    assert np.isnan(fit_cox(time, event, x, ties=ties).coef).all()


def test_the_errors_beside_two_ratios_that_run_away_together() -> None:
    time = [
        19, 1, 17, 33, 1, 34, 3, 1, 7, 22, 19, 6, 31, 2, 9, 5, 11, 12, 1, 33, 7, 19,
        29, 19, 41,
    ]  # fmt: skip
    event = [
        0, 0, 0, 1, 1, 0, 0, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 1, 0,
    ]  # fmt: skip
    x = np.zeros((25, 4))
    x[[4, 18], 0] = x[[7, 13], 1] = x[[12, 19], 2] = 1
    x[:, 3] = [
        0.56, 0.67, -0.46, -0.59, 1.64, -0.07, -0.8, -1.27, 0.81, -1.19, -0.21,
        -1.98, -0.97, 1.02, 1.38, -1.4, -1.55, -2.42, -1.34, 0.08, -0.53, 1.59,
        1.03, -0.66, 1.04,
    ]  # fmt: skip
    fit = fit_cox(time, event, x)
    assert np.isnan(fit.coef[:2]).all()
    ours = [*fit.coef[2:], *np.sqrt(np.diag(fit.cov)[2:])]
    want = EXPECTED["cox two lost"]
    for value, name in zip(ours, ("coef c", "coef x", "se c", "se x"), strict=True):
        assert value == pytest.approx(want[name][0], abs=want[name][1]), name


def test_a_thin_split_is_climbed_to_its_end() -> None:
    """Three covariates order the events perfectly, by a small margin."""
    time = np.array([0.7, 1.5, 29.4, 0.8, 1.4, 10.3, 11.2, 23.1])
    event = np.array([1, 0, 0, 0, 0, 0, 0, 1])
    x = [
        [1, -0.38, 1], [0, 0.28, 1], [0, -1.28, 1], [1, -0.2, 0],
        [0, 0.44, 0], [1, -0.19, 0], [0, 0.21, 0], [0, -1.07, 0],
    ]  # fmt: skip
    # Along this direction every event has the highest value of those at risk, so the
    # likelihood comes as near to 1 as one likes.
    along = np.array(x) @ [1, 1, 0.2]
    for i in np.flatnonzero(event):
        others = (time >= time[i]) & (np.arange(8) != i)
        assert along[i] > along[others].max() + 0.005
    fit = fit_cox(time, event, x)
    assert np.isnan(fit.coef).all()
    assert fit.loglik == pytest.approx(0, abs=0.1)


def test_no_robust_error_without_any_spread() -> None:
    """All events on one day: every residual is 0, which is not a perfect estimate."""
    fit = fit_cox([3] * 8, [1] * 8, [0, 1] * 4, ties="breslow", cluster=range(8))
    assert fit.coef[0] == pytest.approx(0, abs=1e-12)
    assert np.isnan(fit.robust_cov[0, 0])  # type: ignore[index]
    assert np.isnan(fit.wald().p_value)  # type: ignore[arg-type]


def test_constant_and_repeated_columns() -> None:
    x = columns(VET, "karno", "karno", "age")
    x[:, 1] = 2 * x[:, 0] + 1
    x = np.column_stack([np.ones(len(x)), x])
    fit = fit_cox(VET["time"], VET["event"], x)
    alone = fit_cox(VET["time"], VET["event"], columns(VET, "karno", "age"))
    assert np.isnan(fit.coef[[0, 2]]).all()
    assert fit.coef[[1, 3]] == pytest.approx(alone.coef)
    assert "constant or a combination" in str(fit.note)
    assert not fit.converged


def test_nothing_to_estimate() -> None:
    fit = fit_cox([1, 2, 3], [0, 0, 0], [0, 1, 1])
    assert np.isnan(fit.coef).all()
    assert fit.events == 0
    fit = fit_cox([1], [1], [1])
    assert np.isnan(fit.coef).all()
    fit = fit_cox([], [], np.zeros((0, 1)))
    assert np.isnan(fit.coef).all()
    assert np.isnan(fit.likelihood_ratio().p_value)
    # All tied, and everybody has the event: the exact likelihood is flat.
    fit = fit_cox([2, 2, 2], [1, 1, 1], [0, 1, 1], ties="exact")
    assert np.isnan(fit.coef).all()


def test_order_and_scale_do_not_matter() -> None:
    x = columns(VET, "trt", "karno")
    a = fit_cox(MONTH, VET["event"], x)
    p = np.random.default_rng(0).permutation(len(x))
    b = fit_cox(MONTH[p], VET["event"][p], x[p] * [1, 1e6] + 1e9, cluster=p)
    assert b.coef * [1, 1e6] == pytest.approx(a.coef, rel=1e-6)
    # Swapping the groups turns the sign.
    c = fit_cox(MONTH, VET["event"], x * [-1, 1])
    assert c.coef[0] == pytest.approx(-a.coef[0])


def test_strata_can_be_words_or_several_columns() -> None:
    x = columns(VET, "karno")
    words = [f"cell {int(c)}" for c in VET["cell"]]
    a = fit_cox(MONTH, VET["event"], x, strata=VET["cell"])
    b = fit_cox(MONTH, VET["event"], x, strata=words)
    pairs = np.column_stack([VET["cell"], VET["cell"] * 2])
    c = fit_cox(MONTH, VET["event"], x, strata=pairs)
    assert a.coef == pytest.approx(b.coef)
    assert a.coef == pytest.approx(c.coef)


@pytest.mark.parametrize(
    ("change", "word"),
    [
        ({"time": [-1, 2, 3]}, "negative"),
        ({"time": [np.nan, 2, 3]}, "missing"),
        ({"event": [0, 1, 2]}, "event must be"),
        ({"x": [1, 2]}, "same length"),
        ({"start": [0, 2, 1]}, "before"),
        ({"weights": [1, 1, -1]}, "weights"),
        ({"ties": "effron"}, "ties="),
        ({"ties": "exact", "cluster": [1, 2, 3]}, 'ties="exact" does not'),
        ({"ties": "discrete", "cluster": [1, 2, 3]}, 'ties="discrete" does not'),
        ({"strata": [1, 2]}, "strata"),
    ],
)
def test_wrong_input(change: dict[str, object], word: str) -> None:
    given = {"time": [1, 2, 3], "event": [1, 0, 1], "x": [0, 1, 0]} | change
    with pytest.raises(_errors.InputError, match=word):
        fit_cox(**given)  # type: ignore[arg-type]
    assert CoxFit


def test_speed() -> None:
    r = np.random.default_rng(1)
    n = 100_000
    x, t = r.normal(size=(n, 3)), np.round(r.exponential(size=n) * 300)
    begin = clock.perf_counter()
    fit_cox(t, r.uniform(size=n) < 0.6, x)
    assert clock.perf_counter() - begin < 3


def _slow_loglik(d: dict[str, np.ndarray], beta: float) -> float:
    """Efron's likelihood, written out event by event."""
    r = np.exp(beta * d["x"])
    out = 0.0
    for s in np.unique(d["s"]):
        for t in np.unique(d["t"][(d["s"] == s) & (d["e"] == 1)]):
            risk = (d["s"] == s) & (d["a"] < t) & (t <= d["t"])
            now = risk & (d["t"] == t) & (d["e"] == 1)
            m = now.sum()
            out += beta * d["x"][now].sum()
            for k in range(m):
                out -= np.log(r[risk].sum() - k / m * r[now].sum())
    return float(out)


@pytest.mark.parametrize("seed", range(6))
def test_against_the_formula_written_out(seed: int) -> None:
    rng = np.random.default_rng(seed)
    n = 40
    a = rng.integers(0, 4, n)
    d = {
        "a": a,
        "t": a + rng.integers(1, 6, n),
        "e": rng.integers(0, 2, n),
        "x": rng.normal(size=n),
        "s": rng.integers(0, 4, n),
    }
    # A stratum whose first subject leaves before its first event.
    d["t"][:2], d["a"][:2], d["e"][:2], d["s"][:2] = [1, 2], 0, [0, 1], 9
    fit = fit_cox(d["t"], d["e"], d["x"], start=d["a"], strata=d["s"], cluster=a)
    b, h = float(fit.coef[0]), 1e-4
    low, mid, high = (_slow_loglik(d, b + k * h) for k in (-1, 0, 1))
    assert fit.loglik == pytest.approx(mid, abs=1e-10)
    assert high - low == pytest.approx(0, abs=1e-9)
    assert -(h**2) / (high - 2 * mid + low) == pytest.approx(fit.cov[0, 0], rel=1e-4)
    # An offset that is the same in the whole stratum changes nothing.
    far = fit_cox(
        d["t"], d["e"], d["x"], start=d["a"], strata=d["s"], offset=d["s"] * 300.0
    )
    assert far.coef[0] == pytest.approx(b, abs=1e-9)
