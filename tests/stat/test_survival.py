"""Time to event. Values: validation/expected/survival.csv, from SAS and R."""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest

from tabsummary._errors import InputError
from tabsummary.stat import survival as sv
from tabsummary.stat._answer import Answer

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


LUNG, VET, BLADDER = data("lung"), data("veteran"), data("bladder")
RATS, METHADONE = data("exposed"), data("methadone")
ARM = LUNG["sex"] == 2
CELLS = {"squamous": 1, "small": 2, "adeno": 3, "large": 4}


def close(test: str, element: str, ours: float | None) -> None:
    value, tolerance = EXPECTED[test][element]
    assert ours == pytest.approx(value, abs=tolerance, nan_ok=True), (test, element)


def every(test: str, ours: dict[str, float | None]) -> None:
    """All values of the source, not only those that we thought of."""
    assert set(ours) == set(EXPECTED[test])
    for element, value in ours.items():
        close(test, element, value)


def three(a: Answer) -> dict[str, float | None]:
    return {"est": a.estimate, "low": a.conf_low, "high": a.conf_high}


# ---- Kaplan-Meier ----


@pytest.mark.parametrize("level", [0.95, 0.9])
@pytest.mark.parametrize("kind", ["log-log", "log", "plain"])
def test_curve_as_r(kind: str, level: float) -> None:
    c = sv.kaplan_meier(LUNG["time"], LUNG["event"], conf_type=kind, confidence=level)
    times = [5, 100, 365, 500, 883]
    ours: dict[str, float | None] = {}
    for t, a, n in zip(times, c.at(times), c.at_risk_at(times), strict=True):
        ours |= {f"surv {t}": a.estimate, f"std.err {t}": a.std_error}
        ours |= {f"lower {t}": a.conf_low, f"upper {t}": a.conf_high}
        ours[f"n.risk {t}"] = float(n)
        assert a.more["at_risk"] == n
    for p in (25, 50, 75):
        q = c.quantile(p / 100)
        ours |= {f"quantile {p}": q.estimate}
        ours |= {f"lower {p}": q.conf_low, f"upper {p}": q.conf_high}
    every(f"km {kind} {level}", ours)


def _rats(arm: int) -> sv.Curve:
    use = RATS["treatment"] == arm
    return sv.kaplan_meier(RATS["days"][use], RATS["status"][use])


def test_quartiles_as_printed_by_sas() -> None:
    """The placebo curve stands at 0.75 and at 0.5: SAS prints 207.5 and 235.5."""
    ours: dict[str, float | None] = {}
    for name, arm in (("drug", 1), ("placebo", 0)):
        for p in (25, 50, 75):
            q = _rats(arm).quantile(p / 100)
            ours[f"{name} {p}"] = q.estimate
            ours |= {f"{name} {p} low": q.conf_low, f"{name} {p} high": q.conf_high}
    every("exposed quantiles", ours)


def test_mean_as_printed_by_sas() -> None:
    drug = _rats(1).mean_until(355, bias_corrected=True)
    placebo = _rats(0).mean_until(323, bias_corrected=True)
    every(
        "exposed mean",
        {
            "drug": drug.estimate,
            "drug se": drug.std_error,
            "placebo": placebo.estimate,
            "placebo se": placebo.std_error,
        },
    )


def test_flat_at_a_half_in_spite_of_rounding() -> None:
    """The curve ends its fall at 0.5, but the computer has 0.4999999 or 0.50001."""
    missed = 0
    for n in range(4, 80, 2):
        # One censored after each event, so that the curve is a product of odd shares.
        half = n // 2
        time = np.r_[np.arange(1, half + 1), half + 5, half + 9 + np.arange(half - 1)]
        c = sv.kaplan_meier(time, np.ones(n))
        s = c.survival[c.time == half][0]
        missed += s != 0.5
        assert c.median().estimate == half + 2.5
    assert missed > 5


def test_flat_at_a_half_until_the_end_is_not_reached() -> None:
    c = sv.kaplan_meier([1, 2, 3, 4], [1, 1, 0, 0])
    assert math.isnan(c.median().estimate or 0)
    assert "does not fall" in str(c.median().note)


def test_start_and_columns_of_a_curve() -> None:
    c = sv.kaplan_meier([2, 2, 3, 5], [1, 0, 1, 0])
    assert c.time.tolist() == [0, 2, 3, 5]
    assert c.at_risk.tolist() == [4, 4, 2, 1]
    assert c.events.tolist() == [0, 1, 1, 0]
    assert c.censored.tolist() == [0, 1, 0, 1]
    assert c.survival.tolist() == [1, 0.75, 0.375, 0.375]
    assert (c.n, c.total_events) == (4, 2)
    x, y = c.steps()
    assert x.tolist() == [0, 2, 2, 3, 3, 5, 5]
    assert y.tolist() == [1, 1, 0.75, 0.75, 0.375, 0.375, 0.375]


def test_after_the_last_subject() -> None:
    censored = sv.kaplan_meier([1, 2], [1, 0])
    assert math.isnan(censored.at(2.1)[0].estimate or 0)
    assert censored.at(2)[0].estimate == 0.5
    died = sv.kaplan_meier([1, 2], [1, 1])
    assert died.at(9)[0].estimate == 0
    assert math.isnan(died.at(9)[0].conf_low or 0)
    assert died.at(0.5)[0].estimate == 1
    assert math.isnan(died.at(0.5)[0].conf_high or 0)
    assert died.at_risk_at([0, 1, 1.5, 2, 3]).tolist() == [2, 2, 1, 1, 0]


def test_curve_edges() -> None:
    empty = sv.kaplan_meier([], [])
    assert empty.n == 0
    assert math.isnan(empty.median().estimate or 0)
    assert math.isnan(empty.at(0)[0].estimate or 0)
    assert math.isnan(empty.mean_until(3).estimate or 0)
    one = sv.kaplan_meier([3], [1])
    assert one.median().estimate == 3
    assert math.isnan(one.median().conf_low or 0)
    assert math.isnan(one.median().conf_high or 0)
    none = sv.kaplan_meier([3, 4], [0, 0])
    assert none.survival.tolist() == [1, 1, 1]
    assert math.isnan(none.median().estimate or 0)
    assert none.mean_until(4).estimate == 4
    assert math.isnan(none.mean_until(4).std_error or 0)
    zero = sv.kaplan_meier([0, 0, 2], [1, 0, 1])
    assert zero.time.tolist() == [0, 0, 2]
    assert zero.at(0)[0].estimate == pytest.approx(2 / 3)
    assert zero.at_risk_at([0]).tolist() == [3]


def test_missing_and_wrong_input() -> None:
    c = sv.kaplan_meier([1, None, 3, 4], [1, 1, math.nan, 0])
    assert c.n == 2
    for time, event, word in (
        ([-1, 2], [1, 1], "negative"),
        ([1, 2], [1, 2], "event must be"),
        ([1, 2], [1], "different lengths"),
        ([1, math.inf], [1, 1], "infinite"),
    ):
        with pytest.raises(InputError, match=word):
            sv.kaplan_meier(time, event)
    with pytest.raises(InputError, match="log-log"):
        sv.kaplan_meier([1], [1], conf_type="loglog")
    with pytest.raises(InputError, match="quantile"):
        c.quantile(50)
    with pytest.raises(InputError, match="until="):
        c.mean_until(0)


def test_times_that_differ_by_rounding_are_ties() -> None:
    c = sv.kaplan_meier([0.1 + 0.2, 0.3, 1], [1, 1, 0])
    assert len(c.time) == 3
    assert c.events.tolist() == [0, 2, 0]


def test_follow_up() -> None:
    a = sv.follow_up(LUNG["time"], LUNG["event"])
    every(
        "follow-up",
        {"quantile 50": a.estimate, "lower 50": a.conf_low, "upper 50": a.conf_high},
    )
    assert a.more["q1"] < a.estimate < a.more["q3"]
    wide = sv.follow_up(LUNG["time"], LUNG["event"], confidence=0.8)
    assert wide.conf_low > a.conf_low  # type: ignore[operator]


# ---- Log-rank ----


def _all_weights(time: Any, event: Any, group: Any, strata: Any = None) -> dict:
    out = {}
    for m in sv.WEIGHTS:
        rho = 1 if m == "fleming-harrington" else 0
        a = sv.log_rank(time, event, group, strata=strata, method=m, rho=rho)
        out[m] = a.statistic
    return out


def test_log_rank_family_as_printed_by_sas() -> None:
    m = METHADONE
    every("methadone by clinic", _all_weights(m["time"], m["event"], m["clinic"]))
    dose = np.digitize(m["dose"], [50, 70.5])
    ours = _all_weights(m["time"], m["event"], dose, m["clinic"])
    every("methadone by dose, strata clinic", ours)


def test_variance_of_the_family_as_printed_by_sas() -> None:
    m = METHADONE
    for method in EXPECTED["methadone by clinic, variance"]:
        code = m["clinic"].astype(int) - 1
        u, v, _, _ = sv._weighted_ranks(m["time"], m["event"], code, 2, method, 1, 0)
        if method == "log-rank":
            assert u[0] == pytest.approx(31.092, abs=5.1e-4)
        close("methadone by clinic, variance", method, v[0, 0])


def test_other_log_rank_tests_printed_by_sas() -> None:
    r = RATS
    t = (r["days"], r["status"], r["treatment"])
    every(
        "exposed",
        {
            "log-rank": sv.log_rank(*t).statistic,
            "wilcoxon": sv.log_rank(*t, method="wilcoxon").statistic,
            "log-rank strata": sv.log_rank(*t, strata=r["female"]).statistic,
            "wilcoxon strata": sv.log_rank(
                *t, strata=r["female"], method="wilcoxon"
            ).statistic,
        },
    )
    v = VET
    every(
        "VALung",
        {
            m: sv.log_rank(v["time"], v["event"], v["cell"], method=m).statistic
            for m in ("log-rank", "wilcoxon")
        },
    )


def test_log_rank_as_r() -> None:
    v = (VET["time"], VET["event"], VET["cell"])
    ours: dict[str, float | None] = {}
    for rho, shown in ((0, "0"), (0.5, "0.5"), (1, "1")):
        how: dict[str, Any] = {"method": "fleming-harrington", "rho": rho}
        ours[f"rho {shown}"] = sv.log_rank(*v, **how).statistic
        ours[f"strata rho {shown}"] = sv.log_rank(
            *v, strata=VET["trt"], **how
        ).statistic
    a = sv.log_rank(*v)
    for i in range(4):
        ours[f"observed {i + 1}"] = a.more["observed"][i]
        ours[f"expected {i + 1}"] = a.more["expected"][i]
    ours["trend z"] = sv.log_rank(*v, trend=True).statistic
    one = sv.log_rank(LUNG["time"], LUNG["event"], ARM, alternative="less")
    ours |= {"one-sided z": one.statistic, "one-sided p": one.p_value}
    every("log-rank R", ours)
    assert a.df == 3


def test_gamma_looks_at_late_differences() -> None:
    """Two events: before the first one S is 1, so gamma=1 leaves only the second."""
    a = sv.log_rank(
        [1, 2, 3, 4], [1, 1, 0, 0], [0, 1, 0, 1], method="fleming-harrington", gamma=1
    )
    # At time 2: weight 1/4, 3 at risk, 2 of them in group 1, which has the event.
    u, var = 1 - 2 / 3, 2 / 3 * 1 / 3
    assert a.statistic == pytest.approx(u**2 / var)


def test_one_sided_and_trend_directions() -> None:
    t, d = LUNG["time"], LUNG["event"]
    words = np.where(ARM, "new", "old")
    less = sv.log_rank(t, d, words, reference="old", alternative="less")
    more = sv.log_rank(t, d, words, reference="new", alternative="less")
    assert less.p_value == pytest.approx(EXPECTED["log-rank R"]["one-sided p"][0])
    assert more.p_value == pytest.approx(1 - less.p_value)  # type: ignore[operator]
    greater = sv.log_rank(t, d, words, reference="old", alternative="greater")
    assert greater.p_value == pytest.approx(more.p_value)
    a = sv.log_rank(t, d, LUNG["ecog"], trend=True)
    b = sv.log_rank(t, d, -LUNG["ecog"], trend=True)
    assert a.statistic == pytest.approx(-b.statistic)  # type: ignore[operator]
    assert a.statistic > 2  # type: ignore[operator]
    c = sv.log_rank(t, d, LUNG["ecog"], trend=True, scores=[10, 20, 30, 40])
    assert c.statistic == pytest.approx(a.statistic)
    with pytest.raises(InputError, match="reference="):
        sv.log_rank(t, d, words, alternative="less")
    with pytest.raises(InputError, match="scores="):
        sv.log_rank(t, d, LUNG["ecog"], trend=True, scores=[1, 2])


def test_a_one_sided_test_names_its_groups() -> None:
    """Before, the groups were 0 and 1, whatever the user called them."""
    t, d = LUNG["time"], LUNG["event"]
    words = np.where(ARM, "new", "old")
    both = sv.log_rank(t, d, words).more
    events = dict(zip(both["groups"], both["observed"], strict=True))
    for reference, first in (("old", "new"), ("new", "old")):
        one = sv.log_rank(t, d, words, reference=reference, alternative="less")
        assert one.more["groups"] == [reference, first]
        assert one.more["observed"] == [events[reference], events[first]]
        assert f"{reference}, {first}" in repr(one)
    assert sv.log_rank(t, d, ARM, alternative="less").more["groups"] == [0, 1]
    alone = sv.log_rank([1, 2], [1, 1], ["a", "a"], reference="a", alternative="less")
    assert alone.more["observed"] == [2, 0] and np.isnan(alone.p_value or np.nan)


def test_log_rank_edges() -> None:
    for time, event, group in (
        ([], [], []),
        ([1, 2], [1, 1], [0, 0]),
        ([1, 2], [0, 0], [0, 1]),
        ([1], [1], [1]),
        ([2, 2], [1, 1], [0, 1]),
    ):
        a = sv.log_rank(time, event, group)
        assert math.isnan(a.p_value or 0)
        assert math.isnan(sv.log_rank(time, event, group, trend=True).p_value or 0)
        b = sv.log_rank(time, event, group, alternative="less")
        assert math.isnan(b.p_value or 0)
    # A group that is gone before the first event takes no degree of freedom.
    a = sv.log_rank([1, 1, 2, 3, 4, 5], [0, 0, 1, 1, 1, 0], list("ccabab"))
    assert a.df == 1
    with pytest.raises(InputError, match="fleming"):
        sv.log_rank([1, 2], [1, 1], [0, 1], rho=1)
    with pytest.raises(InputError, match="needs rho= or gamma="):
        sv.log_rank([1, 2], [1, 1], [0, 1], method="fleming-harrington")


def test_one_group_against_a_known_curve() -> None:
    a = sv.log_rank_one_sample(LUNG["time"], LUNG["event"], median=300)
    every(
        "one sample",
        {
            "observed": a.more["observed"],
            "expected": a.more["expected"],
            "chisq": (a.statistic or 0) ** 2,
        },
    )
    b = sv.log_rank_one_sample(
        LUNG["time"], LUNG["event"], cumulative_hazard=lambda t: math.log(2) * t / 300
    )
    assert b == a
    less = sv.log_rank_one_sample(
        LUNG["time"], LUNG["event"], median=100, alternative="less"
    )
    assert less.p_value < 0.001  # type: ignore[operator]
    with pytest.raises(InputError, match="one of the two"):
        sv.log_rank_one_sample([1], [1])
    assert math.isnan(sv.log_rank_one_sample([], [], median=3).p_value or 0)


# ---- Restricted mean, difference at a time ----


def test_restricted_means_as_printed_by_sas() -> None:
    ours: dict[str, float | None] = {}
    lost: dict[str, float | None] = {}
    for name, code in CELLS.items():
        use = VET["cell"] == code
        c = sv.kaplan_meier(VET["time"][use], VET["event"][use])
        ours[name] = c.mean_until(186).estimate
        ours[f"{name} se"] = c.mean_until(186).std_error
        lost[name] = 90 - (c.mean_until(90).estimate or 0)
    for one, two in (("adeno", "large"), ("small", "squamous")):
        use = np.isin(VET["cell"], [CELLS[one], CELLS[two]])
        a = sv.rmst(
            VET["time"][use],
            VET["event"][use],
            np.where(VET["cell"][use] == CELLS[one], one, two),
            186,
            reference=two,
        )
        ours[f"{one} {two}"] = a.estimate
        ours[f"{one} {two} se"] = a.std_error
        ours[f"{one} {two} chisq"] = (a.statistic or 0) ** 2
    every("VALung rmst 186", ours)
    every("VALung rmtl 90", lost)


@pytest.mark.parametrize("level", [0.95, 0.9])
def test_rmst_and_difference_as_r(level: float) -> None:
    t = (LUNG["time"], LUNG["event"], ARM)
    ours: dict[str, float | None] = {}
    for m in ("difference", "ratio"):
        a = sv.rmst(*t, 500, measure=m, confidence=level)
        ours |= {f"{m} {k}": v for k, v in three(a).items()}
        ours[f"{m} p"] = a.p_value
    every(f"rmst {level}", ours)
    a = sv.survival_difference(*t, 365, confidence=level)
    every(f"difference 365 {level}", three(a) | {"se": a.std_error})


def test_swapping_the_groups() -> None:
    t, d = LUNG["time"], LUNG["event"]
    a, b = (sv.rmst(t, d, g, 500) for g in (ARM, ~ARM))
    assert a.estimate == pytest.approx(-(b.estimate or 0))
    assert a.conf_low == pytest.approx(-(b.conf_high or 0))
    a, b = (sv.rmst(t, d, g, 500, measure="ratio") for g in (ARM, ~ARM))
    assert (a.estimate or 0) * (b.estimate or 0) == pytest.approx(1)
    a, b = (sv.survival_difference(t, d, g, 365) for g in (ARM, ~ARM))
    assert a.estimate == pytest.approx(-(b.estimate or 0))
    a, b = (sv.hazard_ratio(t, d, g) for g in (ARM, ~ARM))
    assert (a.estimate or 0) * (b.estimate or 0) == pytest.approx(1)
    assert (a.conf_low or 0) * (b.conf_high or 0) == pytest.approx(1)
    a, b = (sv.win_ratio(g, [(t, d)]) for g in (ARM, ~ARM))
    assert (a.estimate or 0) * (b.estimate or 0) == pytest.approx(1)


def test_comparisons_that_cannot_be_estimated() -> None:
    t, d, g = [1, 2, 3, 4], [1, 0, 1, 1], [1, 1, 0, 0]
    a = sv.rmst(t, d, g, 3)
    assert math.isnan(a.estimate or 0)
    assert "until 3" in str(a.note)
    a = sv.survival_difference(t, d, g, 3)
    assert math.isnan(a.estimate or 0)
    # One group without an event until then counts, with a spread of 0.
    a = sv.survival_difference(
        [5, 5, 1, 2, 5, 5], [0] * 2 + [1] * 2 + [0] * 2, [1, 1, 0, 0, 0, 0], 3
    )
    assert a.std_error == pytest.approx(0.25)
    # No event at all until then: the difference is 0, without an interval.
    a = sv.survival_difference(t, d, g, 0.5)
    assert a.estimate == 0
    assert math.isnan(a.conf_low or 0)
    a = sv.rmst(t, d, g, 1)
    assert a.estimate == 0
    assert math.isnan(a.p_value or 0)
    a = sv.rmst([5, 5], [0, 0], [1, 1], 4, measure="ratio")
    assert math.isnan(a.estimate or 0)
    # One group without an event still has a known mean.
    a = sv.rmst([9, 9, 1, 2, 9], [0, 0, 1, 1, 0], [1, 1, 0, 0, 0], 9)
    assert a.estimate == pytest.approx(9 - (1 + 2 / 3 + 7 / 3))
    assert a.std_error > 0  # type: ignore[operator]


# ---- Hazard ratio ----


@pytest.mark.parametrize("level", [0.95, 0.9])
@pytest.mark.parametrize("name", ["efron", "breslow", "exact"])
def test_hazard_ratio_as_r(name: str, level: float) -> None:
    ties = {"exact": "discrete"}.get(name, name)  # R has another name for it.
    ours: dict[str, float | None] = {}
    for test in ("wald", "score", "likelihood ratio"):
        a = sv.hazard_ratio(
            LUNG["time"], LUNG["event"], ARM, ties=ties, test=test, confidence=level
        )
        ours |= three(a) | {test: a.p_value}
    every(f"hr {name} {level}", ours)


def test_hazard_ratio_as_printed_by_sas() -> None:
    d = data("rats")
    ours: dict[str, float | None] = {}
    for test in ("wald", "score", "likelihood ratio"):
        a = sv.hazard_ratio(
            d["days"], d["status"], d["group"], ties="breslow", test=test
        )
        ours[test] = a.statistic
    ours |= {"est": a.estimate, "coef": a.more["log_estimate"]}
    ours["se"] = a.more["log_std_error"]
    every("rats", ours)


def test_adjusted_hazard_ratio_as_r() -> None:
    for more in (LUNG["age"], {"age": LUNG["age"]}, LUNG["age"][:, None]):
        a = sv.hazard_ratio(
            LUNG["time"], LUNG["event"], ARM, covariates=more, strata=LUNG["ecog"]
        )
        every("hr adjusted", three(a))
    assert a.method == "Wald test, stratified Cox model, Efron method for ties"


def test_hazard_ratio_without_an_event_in_a_group() -> None:
    a = sv.hazard_ratio([1, 2, 3, 4, 5, 6], [1, 1, 1, 0, 0, 0], [0, 0, 0, 1, 1, 1])
    assert math.isnan(a.estimate or 0)
    assert math.isnan(a.conf_high or 0)
    assert math.isnan(a.p_value or 0)
    assert "no finite" in str(a.note)
    a = sv.hazard_ratio(
        [1, 2, 3, 4, 5, 6], [1, 1, 1, 0, 0, 0], [0, 0, 0, 1, 1, 1], test="score"
    )
    assert 0 < a.p_value < 0.1  # type: ignore[operator]


def test_labels_from_pandas_and_polars() -> None:
    words = np.where(ARM, "drug", "placebo").tolist()
    want = sv.hazard_ratio(LUNG["time"], LUNG["event"], ARM).estimate
    for f in (pd.DataFrame, pl.DataFrame):
        d = f({"t": LUNG["time"], "e": LUNG["event"] == 1, "g": words})
        a = sv.hazard_ratio(d["t"], d["e"], d["g"], reference="placebo")
        assert a.estimate == pytest.approx(want)
        assert a.more["compared"] == "drug against placebo"
    with pytest.raises(InputError, match="reference='placebo'"):
        sv.hazard_ratio(LUNG["time"], LUNG["event"], words)
    with pytest.raises(InputError, match="not in"):
        sv.hazard_ratio(LUNG["time"], LUNG["event"], words, reference="Placebo")
    with pytest.raises(InputError, match="two at a time"):
        sv.hazard_ratio([1, 2, 3], [1, 1, 1], list("abc"), reference="a")
    a = sv.hazard_ratio(
        [1, 2, 3, 4, 5], [1, 1, 1, 1, 1], ["b", None, "a", "b", "a"], reference="a"
    )
    assert a.n == 4


# ---- Proportional hazards ----


@pytest.mark.parametrize("how", ["km", "rank", "identity", "log"])
def test_proportional_hazards_as_r(how: str) -> None:
    x = {k: VET[k] for k in ("trt", "karno", "age")}
    a = sv.proportional_hazards(VET["time"], VET["event"], x, transform=how)
    ours = {k: v.statistic for k, v in zip(("1", "2", "3", "all"), a, strict=True)}
    every(f"zph {how}", ours)
    assert [v.df for v in a] == [1, 1, 1, 3]
    assert a[0].measure == "proportional hazards, trt"
    a = sv.proportional_hazards(
        VET["time"],
        VET["event"],
        [VET["trt"], VET["karno"]],
        strata=VET["cell"],
        ties="breslow",
        transform=how,
    )
    ours = {k: v.statistic for k, v in zip(("1", "2", "all"), a, strict=True)}
    every(f"zph strata {how}", ours)


def test_proportional_hazards_edges() -> None:
    one = sv.proportional_hazards(VET["time"], VET["event"], VET["karno"])
    assert len(one) == 2
    assert one[0].statistic == pytest.approx(one[1].statistic)
    none = sv.proportional_hazards([1, 2, 3], [0, 0, 0], [1, 0, 1])
    assert all(math.isnan(a.p_value or 0) for a in none)
    single = sv.proportional_hazards([1, 2, 3], [0, 1, 0], [1, 2, 5])
    assert all(math.isnan(a.p_value or 0) for a in single)
    with pytest.raises(InputError, match="log"):
        sv.proportional_hazards(
            [0, 2, 3, 4], [1, 1, 1, 1], [1, 3, 2, 4], transform="log"
        )


# ---- Life table ----


def test_life_table_as_printed_by_sas() -> None:
    fail = [456, 226, 152, 171, 135, 125, 83, 74, 51, 42, 43, 34, 18, 9, 6, 0]
    left = [0, 39, 22, 23, 24, 107, 133, 102, 68, 64, 45, 53, 33, 27, 23, 30]
    middle = np.arange(16) + 0.5
    table = sv.life_table(
        np.r_[middle, middle],
        np.r_[np.ones(16), np.zeros(16)],
        range(16),
        counts=[*fail, *left],
    )
    for element in EXPECTED["life table"]:
        name, row = element.split()
        close("life table", element, getattr(table, name)[int(row)])
    assert table.events.sum() == 1625
    assert table.end[-1] == math.inf


def test_life_table_edges() -> None:
    a = sv.life_table([1, 2, 2, 7], [1, 1, 0, 0], [2, 5])
    assert a.start.tolist() == [0, 2, 5]
    assert a.events.tolist() == [1, 1, 0]
    assert a.effective.tolist() == [4, 2.5, 0.5]
    assert sv.life_table([], [], [1]).survival[0] == 1
    with pytest.raises(InputError, match="breaks"):
        sv.life_table([1], [1], [3, 2])
    with pytest.raises(InputError, match="counts"):
        sv.life_table([1], [1], [3], counts=[-1])


# ---- Repeated events ----


def _bladder(*names: str) -> list[np.ndarray]:
    return [BLADDER[n] for n in names]


def test_mean_events_as_r() -> None:
    c = sv.mean_events(*_bladder("start", "stop", "event", "id"))
    ours: dict[str, float | None] = {}
    for t in (1, 6, 12, 30, 59):
        a = c.at(t)
        ours |= {f"mean {t}": a.estimate, f"se {t}": a.std_error}
        z = 1.959963984540054 * (a.std_error or 0) / (a.estimate or 1)
        assert a.conf_high == pytest.approx((a.estimate or 0) * math.exp(z))
    every("mean events", ours)
    narrow = sv.mean_events(*_bladder("start", "stop", "event", "id"), confidence=0.9)
    assert narrow.at(12).conf_low > c.at(12).conf_low  # type: ignore[operator]
    assert math.isnan(c.at(99).estimate or 0)


def test_mean_events_edges() -> None:
    none = sv.mean_events([0, 0], [3, 4], [0, 0], [1, 2])
    assert none.at(3).estimate == 0
    assert math.isnan(none.at(3).std_error or 0)
    assert math.isnan(sv.mean_events([], [], [], []).at(1).estimate or 0)
    with pytest.raises(InputError, match="overlap"):
        sv.mean_events([0, 2], [3, 4], [1, 0], [1, 1])
    with pytest.raises(InputError, match="before stop"):
        sv.mean_events([3], [3], [1], [1])


@pytest.mark.parametrize("level", [0.95, 0.9])
@pytest.mark.parametrize("ties", ["efron", "breslow"])
@pytest.mark.parametrize("method", ["lwyy", "andersen-gill"])
def test_recurrent_ratio_as_r(method: str, ties: str, level: float) -> None:
    a = sv.recurrent_ratio(
        *_bladder("start", "stop", "event"),
        BLADDER["rx"] == 2,
        BLADDER["id"],
        covariates=BLADDER["number"],
        method=method,
        ties=ties,
        confidence=level,
    )
    every(f"{method} {ties} {level}", three(a) | {"p": a.p_value})
    assert a.n == len(np.unique(BLADDER["id"]))


def test_recurrent_ratio_as_printed_by_sas() -> None:
    ours: dict[str, float | None] = {}
    for method, name in (("lwyy", "robust"), ("andersen-gill", "model")):
        a = sv.recurrent_ratio(
            *_bladder("start", "stop", "event"),
            BLADDER["rx"] == 2,
            BLADDER["id"],
            covariates=np.column_stack(_bladder("number", "size")),
            method=method,
            ties="breslow",
        )
        ours |= {f"se {name}": a.more["log_std_error"], f"p {name}": a.p_value}
    ours |= {"est": a.estimate, "coef": a.more["log_estimate"]}
    every("bladder", ours)


# ---- Win ratio ----


@pytest.mark.parametrize("level", [0.95, 0.9])
def test_win_ratio_as_r(level: float) -> None:
    ours: dict[str, float | None] = {}
    outcomes = [(LUNG["time"] + np.arange(1, 228) / 1000, LUNG["event"]), -LUNG["ecog"]]
    for m in ("ratio", "net benefit", "odds"):
        a = sv.win_ratio(ARM, outcomes, measure=m, confidence=level)
        ours |= {f"{m} {k}": v for k, v in three(a).items()}
    every(f"win {level}", ours)


def test_win_ratio_counts_by_hand() -> None:
    a = sv.win_ratio(
        [1, 1, 0, 0],
        [([5, 3, 4, 3], [0, 1, 1, 0]), [1, 2, 2, 2]],
    )
    # 5+ beats 4. 5+ and 3+: unknown, then 1 < 2 loses. 3 loses to 4 and to 3+.
    assert (a.more["wins"], a.more["losses"], a.more["ties"]) == (1, 3, 0)
    assert a.estimate == pytest.approx(1 / 3)
    tie = sv.win_ratio([1, 0], [[2, 2]], measure="odds")
    assert tie.estimate == 1
    assert math.isnan(tie.p_value or 0)


def test_win_ratio_edges() -> None:
    a = sv.win_ratio([1, 1], [[1, 2]])
    assert math.isnan(a.estimate or 0)
    a = sv.win_ratio([1, 0], [[1, 2]])
    assert a.estimate == 0
    assert math.isnan(a.conf_low or 0)
    a = sv.win_ratio([1, 0], [[2, 1]])
    assert math.isnan(a.estimate or 0)
    for bad in ([], [([1, 2],)], [([-1, 2], [1, 1])], [([1, 2], [1, 3])], [[1, 2, 3]]):
        with pytest.raises(InputError):
            sv.win_ratio([1, 0], bad)


def test_trend_reads_whole_numbers_of_numpy_in_a_list() -> None:
    dose = np.array([0, 10, 50])[np.arange(len(LUNG["time"])) % 3]
    right = sv.log_rank(LUNG["time"], LUNG["event"], dose, trend=True)
    ranks = sv.log_rank(LUNG["time"], LUNG["event"], dose, trend=True, scores=[1, 2, 3])
    assert right.statistic != pytest.approx(ranks.statistic)
    for same in (list(dose), pd.Series(list(dose), dtype=object)):
        ours = sv.log_rank(LUNG["time"], LUNG["event"], same, trend=True)
        assert ours.statistic == pytest.approx(right.statistic)
        assert ours.more["groups"] == [0, 10, 50]
        assert all(type(name) is int for name in ours.more["groups"])


def test_scores_without_trend_are_not_ignored() -> None:
    with pytest.raises(InputError, match="trend=True"):
        sv.log_rank([1, 2, 3, 4], [1, 1, 1, 1], [0, 1, 0, 1], scores=[1, 2])


def test_strata_of_two_columns_with_missing_values() -> None:
    time, event = LUNG["time"], LUNG["event"]
    a, b = np.arange(len(time)) % 2, np.arange(len(time)) % 3
    pairs = np.column_stack([a, b]).astype(object)
    pairs[:20, 0] = None
    pairs[20:30, 1] = float("nan")
    want = sv.hazard_ratio(
        time[30:], event[30:], ARM[30:], strata=np.column_stack([a, b])[30:]
    )
    frame = {"a": pairs[:, 0], "b": pairs[:, 1]}
    for strata in (
        pairs,
        [tuple(p) for p in pairs],
        pd.DataFrame(frame),
        pl.DataFrame({"a": [None] * 20 + a[20:].tolist(),
                      "b": b[:20].tolist() + [None] * 10 + b[30:].tolist()}),
    ):  # fmt: skip
        ours = sv.hazard_ratio(time, event, ARM, strata=strata)
        assert ours.n == want.n
        assert ours.estimate == pytest.approx(want.estimate)
    with pytest.raises(InputError, match="one label for each subject"):
        sv.hazard_ratio(time, event, ARM, strata=[a, b])


def test_covariates_as_a_data_frame() -> None:
    time, event = LUNG["time"], LUNG["event"]
    columns = {"age": LUNG["age"], "arm": ARM.astype(float)}
    want = sv.hazard_ratio(time, event, ARM, covariates=columns["age"])
    tests = sv.proportional_hazards(time, event, columns)
    for frame in (pd.DataFrame(columns), pl.DataFrame(columns)):
        ours = sv.hazard_ratio(time, event, ARM, covariates=frame[["age"]])
        assert ours.estimate == pytest.approx(want.estimate)
        for a, b in zip(
            sv.proportional_hazards(time, event, frame), tests, strict=True
        ):
            assert (a.measure, a.statistic) == (b.measure, pytest.approx(b.statistic))
    assert math.isnan(sv.proportional_hazards([], [], [])[-1].p_value or 0)


def test_rmst_against_a_group_without_an_event() -> None:
    """The spread of that group is 0, however the times add up."""
    rng = np.random.default_rng(0)
    for _ in range(40):
        quiet = np.sort(rng.uniform(0, 30, 25))
        time = np.r_[quiet, 5, 12, 20, 31]
        event = np.r_[np.zeros(25), 1, 1, 1, 0]
        group = np.r_[np.zeros(25), np.ones(4)]
        until = float(quiet[-1])
        alone = sv.kaplan_meier(time[25:], event[25:]).mean_until(until)
        for measure in ("difference", "ratio"):
            both = sv.rmst(time, event, group, until, measure=measure)
            assert math.isfinite(both.conf_low or math.nan)
        both = sv.rmst(time, event, group, until)
        assert both.std_error == pytest.approx(alone.std_error)


def test_large_data_is_fast() -> None:
    import time

    rng = np.random.default_rng(0)
    n = 100_000
    t, d, g = rng.exponential(size=n), rng.uniform(size=n) < 0.5, rng.integers(0, 2, n)
    begin = time.perf_counter()
    sv.kaplan_meier(t, d).median()
    sv.log_rank(t, d, g)
    sv.hazard_ratio(t, d, g)
    sv.rmst(t, d, g, 1)
    assert time.perf_counter() - begin < 6


@pytest.mark.parametrize("options", [{}, {"trend": True, "alternative": "less"}])
def test_log_rank_does_not_forget_a_reference(options: dict[str, Any]) -> None:
    with pytest.raises(InputError, match='belongs to alternative="less"'):
        sv.log_rank([1, 2, 3, 4], [1, 1, 1, 1], [1, 2, 1, 2], reference=1, **options)


@pytest.mark.parametrize("column", [list, pd.Series, lambda v: np.array(v, object)])
def test_a_missing_value_of_pandas_is_missing(column: Any) -> None:
    time, event = column([5, pd.NA, 1, 2, 4]), column([1, 1, 1, pd.NA, 1])
    curve = sv.kaplan_meier(time, event)
    assert curve.time.tolist() == [0, 1, 4, 5]
    np.testing.assert_allclose(curve.survival, [1, 2 / 3, 1 / 3, 0])


# ---- Quantiles of two curves ----

# Growth of tumors in mice, tables 5 and 6 of "Confidence intervals for the difference
# of median failure times applied to censored tumor growth delay data" (2017),
# https://pmc.ncbi.nlm.nih.gov/articles/PMC5621763/ : medians 24.9 and 8.7, difference
# 16.2, interval by the method of Kosorok 7.7 to 24.7.
CONTROL = [12.4, 7.8, 8.2, 15.1, 10.3, 7.5, 8.0, 9.2, 9.8, 7.2]
DRUG = [42, 29.1, 14.0, 24.9, 21, 42, 25.8, 19.1, 14.6, 23.5]
DRUG_EVENT = [0, 1, 1, 1, 0, 0, 1, 1, 1, 1]
TUMOR = ([*DRUG, *CONTROL], [*DRUG_EVENT, *[1] * 10], [1] * 10 + [0] * 10)


def test_difference_of_medians_as_published() -> None:
    a = sv.survival_quantile_difference(*TUMOR)
    assert round(a.estimate or 0, 1) == 16.2
    assert (round(a.conf_low or 0, 1), round(a.conf_high or 0, 1)) == (7.7, 24.7)
    assert (a.measure, a.conf_method, a.n) == ("difference in medians", "Kosorok", 20)
    assert (a.more["first"].estimate, a.more["second"].estimate) == (24.9, 8.7)
    other = sv.survival_quantile_difference(
        TUMOR[0], TUMOR[1], ["drug"] * 10 + ["water"] * 10, reference="drug"
    )
    assert other.estimate == pytest.approx(-(a.estimate or 0))
    assert other.conf_low == pytest.approx(-(a.conf_high or 0))
    assert other.std_error == a.std_error


@pytest.mark.parametrize("p", [0.25, 0.5])
def test_difference_of_quantiles_as_the_formula_in_r(p: float) -> None:
    a = sv.survival_quantile_difference(LUNG["time"], LUNG["event"], ARM, p)
    every(f"quantile difference {p}", {
        "difference": a.estimate, "se": a.std_error,
        "low": a.conf_low, "high": a.conf_high,
    })  # fmt: skip


def test_the_interval_of_a_quantile_difference_holds_what_it_promises() -> None:
    # Two exponential curves with medians 10 and 7, a fifth of the times censored.
    rng, hit, many = np.random.default_rng(5), 0, 1000
    for _ in range(many):
        t = np.r_[rng.exponential(10, 120), rng.exponential(7, 120)] / math.log(2)
        c = rng.exponential(50, 240)
        a = sv.survival_quantile_difference(
            np.minimum(t, c), t <= c, np.r_[np.ones(120), np.zeros(120)]
        )
        hit += (a.conf_low or 0) <= 3 <= (a.conf_high or 0)
    assert 0.93 <= hit / many <= 0.98


def test_a_quantile_difference_that_cannot_be_estimated() -> None:
    # Of the second group half have the event, so its third quartile is unknown.
    time, event = [1, 2, 3, 4, 5, 6, 7, 8], [1, 1, 1, 1, 1, 1, 0, 0]
    group = [1, 1, 1, 1, 0, 0, 0, 0]
    a = sv.survival_quantile_difference(time, event, group, 0.25)
    assert a.estimate == -4
    assert math.isnan(a.conf_low or 0)
    assert "window=" in (a.note or "")
    b = sv.survival_quantile_difference(time, event, group, 0.25, window=3)
    assert (b.conf_low or 0) < -4 < (b.conf_high or 0)
    c = sv.survival_quantile_difference(time, event, group, 0.75)
    assert math.isnan(c.estimate or 0)
    assert c.note == "Not reached in one group: its curve does not fall to this level."
    assert c.measure == "difference in times until 75%"
    for bad in (0, -1, math.nan, True, "wide"):
        with pytest.raises(InputError, match="window="):
            sv.survival_quantile_difference(time, event, group, window=bad)
    with pytest.raises(InputError, match="proportion"):
        sv.survival_quantile_difference(time, event, group, 50)


def test_the_curve_at_the_start_and_before_the_first_event() -> None:
    curve = sv.kaplan_meier([2, 3, 4], [1, 1, 0])
    start, before = curve.at([0, 1])
    assert (start.estimate, start.std_error) == (1, 0)
    assert (start.conf_low, start.conf_high) == (1, 1)
    # Later, a curve that is still at 1 is an estimate: it has no interval.
    assert before.std_error == 0
    assert math.isnan(before.conf_low or 0)


def test_life_table_with_intervals_closed_on_the_right() -> None:
    time, event = [0, 1, 2, 2, 5, 7], [1, 1, 1, 0, 1, 0]
    left = sv.life_table(time, event, [0, 2, 5])
    right = sv.life_table(time, event, [0, 2, 5], closed="right")
    # R: table(cut(time, c(0, 2, 5, Inf), right = TRUE, include.lowest = TRUE), event)
    assert left.events.tolist() == [2, 1, 1]
    assert left.censored.tolist() == [0, 1, 1]
    assert right.events.tolist() == [3, 1, 0]
    assert right.censored.tolist() == [1, 0, 1]
    assert right.at_risk.tolist() == [6, 2, 1]
    assert right.effective.tolist() == [5.5, 2, 0.5]
    with pytest.raises(InputError, match="'left', 'right'"):
        sv.life_table(time, event, [0, 2], closed="both")
