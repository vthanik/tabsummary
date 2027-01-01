"""The numbers in ``Fit.more`` that say how well a model fits, against SAS and R."""

from __future__ import annotations

import math
import pickle
from importlib import import_module
from typing import Any

import numpy as np
import pytest
from model_values import FULLER, data

from tabsummary.stat._fit import Fit
from tabsummary.stat.linear import linear
from tabsummary.stat.logistic import logistic

BIRTH, FITNESS, TWO_WAY = data("birth"), data("fitness"), data("two_way")
SLOPES = ["runtime", "age", "weight", "runpulse", "maxpulse", "restpulse"]
WHITE = {"race": "white"}
COUNTS = ("rows", "events", "expected_events", "no_events", "expected_no_events")


def check(test: str, ours: dict[str, Any], *, sas: bool = False) -> None:
    """Every number: the digits that SAS printed, or R to a share of 1e-6."""
    for name, value in ours.items():
        want, tolerance = FULLER[test][name]
        how = {"abs": tolerance, "rel": 0} if sas else {"rel": tolerance, "abs": 1e-9}
        assert value == pytest.approx(want, **how), f"{test}, {name}"


def birth(event: Any = None, predictors: Any = ("age", "race", "smoke")) -> Fit:
    event = BIRTH["low"] if event is None else event
    home = WHITE if "race" in predictors else None
    return logistic(event, BIRTH, predictors, reference=home)


# ---- linear models ----


def check_whole(fit: Fit, test: str, *, sas: bool = False) -> None:
    """The analysis of variance of the whole model, and how much it explains."""
    more, whole = fit.more, fit.overall_test
    rest, total = more["residual_sum_of_squares"], more["total_sum_of_squares"]
    ours = {
        "model ss": total - rest, "residual ss": rest, "total ss": total,
        "model df": whole.df, "residual df": more["residual_df"],
        "model f": whole.statistic,
    }  # fmt: skip
    ours |= {k: more[k] for k in ("r_squared", "adjusted_r_squared", "residual_sd")}
    known = {k: v for k, v in ours.items() if k in FULLER[test]}
    assert {"r_squared", "residual_sd"} <= {*known}
    check(test, known, sas=sas)


def test_how_much_a_linear_model_explains_as_printed_by_sas() -> None:
    """PROC GLM prints R-Square and Root MSE, PROC REG also Adj R-Sq."""
    check_whole(linear(FITNESS["oxygen"], FITNESS, SLOPES), "fitness", sas=True)
    assert "adjusted_r_squared" in FULLER["fitness"]
    how = {"reference": {"drug": 1, "disease": 1}}
    fit = linear(TWO_WAY["y"], TWO_WAY, ["drug*disease"], **how)
    check_whole(fit, "two way", sas=True)


def test_how_much_a_linear_model_explains_as_r() -> None:
    fit = linear(BIRTH["bwt"], BIRTH, ["age", "race", "smoke"], reference=WHITE)
    check_whole(fit, "birth fit")
    assert "adjusted_r_squared" in FULLER["birth fit"]


def test_type_3_sums_of_squares_as_printed_by_sas() -> None:
    how = {"reference": {"drug": 1, "disease": 1}}
    fit = linear(TWO_WAY["y"], TWO_WAY, ["drug*disease"], **how)
    sums = fit.more["sums_of_squares"]
    assert [*sums] == ["drug", "disease", "drug*disease"] == [*map(_name, fit.tests)]
    ours = {f"{k.replace('*', ':')} ss": v for k, v in sums.items()}
    for t in fit.tests:
        ours[f"{t.column.replace('*', ':')} ms"] = sums[t.column] / t.df
    check("two way", ours, sas=True)


def _name(row: Any) -> str:
    return str(row.column)


def test_sums_of_squares_as_r() -> None:
    fit = linear(BIRTH["bwt"], BIRTH, ["age", "race", "smoke"], reference=WHITE)
    sums = fit.more["sums_of_squares"]
    assert len(sums) == 3
    check("birth fit", {f"{k} ss": v for k, v in sums.items()})


def test_the_sum_of_squares_of_a_model_without_error() -> None:
    # y = 2 x: the squares around the mean of 5 are 9 + 1 + 1 + 9
    fit = linear([2.0, 4, 6, 8], {"x": [1.0, 2, 3, 4]})
    assert fit.more["sums_of_squares"] == pytest.approx({"x": 20})
    # No error, no F test. The predictor still has its one degree of freedom.
    assert [t.df for t in (*fit.tests, fit.overall_test)] == [1, 1]
    assert math.isnan(fit.tests[0].p_value)


def test_variance_inflation_as_printed_by_sas() -> None:
    fit = linear(FITNESS["oxygen"], FITNESS, SLOPES)
    found = fit.more["variance_inflation"]
    assert [*found] == SLOPES
    check("fitness vif", found, sas=True)


def test_a_category_has_one_variance_inflation_as_r() -> None:
    how = {"reference": WHITE, "per": {"age": 5}}
    fit = linear(BIRTH["bwt"], BIRTH, ["age", "race", "smoke"], **how)
    found = fit.more["variance_inflation"]
    assert [*found] == ["age", "race", "smoke"]
    check("birth vif", found)
    how = {"reference": {"drug": 1, "disease": 1}}
    found = linear(TWO_WAY["y"], TWO_WAY, ["drug", "disease"], **how).more
    assert len(found["variance_inflation"]) == 2
    check("two way vif", found["variance_inflation"])


def test_a_predictor_that_says_the_same_as_another_has_no_inflation() -> None:
    columns = {"age": FITNESS["age"], "twice": [2 * x for x in FITNESS["age"]]}
    columns["weight"] = FITNESS["weight"]
    found = linear(FITNESS["oxygen"], columns).more["variance_inflation"]
    assert math.isnan(found["age"]) and math.isnan(found["twice"])
    # Without the copy it is the squared correlation of the two that are left
    r = np.corrcoef(FITNESS["age"], FITNESS["weight"])[0, 1]
    assert found["weight"] == pytest.approx(1 / (1 - r * r))


def test_variance_inflation_without_or_with_one_predictor() -> None:
    assert linear([1.0, 2, 4], {}, []).more["variance_inflation"] == {}
    fit = linear([1.0, 2, 4, 4], {"x": [1.0, 2, 3, 4], "same": [5.0] * 4})
    found = fit.more["variance_inflation"]
    assert found["x"] == pytest.approx(1)
    assert math.isnan(found["same"])


# ---- logistic models ----


def hosmer(fit: Fit) -> dict[str, float]:
    test = fit.more["hosmer_lemeshow"]
    return {"statistic": test.statistic, "df": test.df, "p_value": test.p_value}


def check_groups(fit: Fit, test: str, **how: Any) -> None:
    groups = fit.more["hosmer_lemeshow_groups"]
    assert [g.group for g in groups] == [*range(1, len(groups) + 1)]
    want = FULLER[f"{test} groups"]
    kinds = [k for k in COUNTS if f"{k} 1" in want]  # R has no columns for "no"
    assert len(kinds) >= 3 and len(want) == len(kinds) * len(groups)
    ours = {f"{k} {g.group}": getattr(g, k) for g in groups for k in kinds}
    check(f"{test} groups", ours, **how)
    for g in groups:
        assert g.events + g.no_events == g.rows
        assert g.expected_events + g.expected_no_events == pytest.approx(g.rows)


def test_hosmer_lemeshow_and_roc_area_as_printed_by_sas() -> None:
    d = data("remission")
    fit = logistic(d["remiss"], d, ["cell", "li", "temp"])
    check("remission", hosmer(fit) | {"roc_area": fit.more["roc_area"]}, sas=True)
    check_groups(fit, "remission", sas=True)


@pytest.mark.parametrize(
    ("name", "answer", "predictors", "test"),
    [
        ("remission", "remiss", ["cell", "li", "temp"], "remission R"),
        ("birth", "low", ["age", "race", "smoke"], "birth logistic"),
        ("birth", "low", ["race", "smoke"], "birth ties"),
        ("disease", "sick", ["age"], "disease R"),
    ],
)
def test_hosmer_lemeshow_and_roc_area_as_r(
    name: str, answer: str, predictors: list[str], test: str
) -> None:
    d = data(name)
    fit = logistic(d[answer], d, predictors)
    area = {k: fit.more[k] for k in ("roc_area", "r_squared")}
    check(test, hosmer(fit) | area)
    check_groups(fit, test)


def test_the_order_of_the_rows_does_not_change_the_groups() -> None:
    order = np.random.default_rng(1).permutation(len(BIRTH["low"]))
    mixed = {k: [v[i] for i in order] for k, v in BIRTH.items()}
    fit = logistic(mixed["low"], mixed, ["race", "smoke"], reference=WHITE)
    check("birth ties", hosmer(fit))
    check_groups(fit, "birth ties")


def test_a_small_last_group_joins_the_one_before() -> None:
    """SAS/STAT 15.1, LOGISTIC: "If the final group has frequency < F / (2G)"."""
    many = [4, 4, 4, 4, 4, 5, 5, 5, 4, 1]  # 40 rows: 4 for each group, at least 2
    x = np.repeat(np.arange(10), many)
    fit = logistic(np.arange(40) % 3 < 1 + x // 4, {"x": x})
    groups = fit.more["hosmer_lemeshow_groups"]
    assert [g.rows for g in groups] == [4, 4, 4, 4, 4, 5, 5, 5, 5]
    assert fit.more["hosmer_lemeshow"].df == 7


def test_two_groups_are_too_few_for_hosmer_and_lemeshow() -> None:
    fit = birth(predictors=["smoke"])
    test = fit.more["hosmer_lemeshow"]
    assert (test.df, len(fit.more["hosmer_lemeshow_groups"])) == (0, 2)
    assert math.isnan(test.statistic) and math.isnan(test.p_value)


@pytest.mark.parametrize("all_of", [0, 1])
def test_an_event_of_nobody_or_everybody_does_not_stop_the_fit(all_of: int) -> None:
    fit = birth([all_of] * 189)
    assert math.isnan(fit.more["roc_area"])
    assert math.isnan(fit.more["hosmer_lemeshow"].p_value)
    (group,) = fit.more["hosmer_lemeshow_groups"]
    assert (group.rows, group.events) == (189, 189 * all_of)


def test_goodness_of_fit_where_a_level_tells_the_event() -> None:
    """The rows without a finite coefficient count with their own outcome."""
    low = [
        0 if race == "black" else one
        for race, one in zip(BIRTH["race"], BIRTH["low"], strict=True)
    ]
    fit = birth(low)
    assert any("Not estimable: race 'black'" in text for text in fit.notes)
    groups = fit.more["hosmer_lemeshow_groups"]
    assert sum(g.rows for g in groups) == 189
    assert sum(g.expected_events for g in groups) == pytest.approx(sum(low))
    assert 0.5 < fit.more["roc_area"] < 1
    # A group with an expected number of 0 events has no share in the statistic
    assert groups[0].expected_events == 0
    assert 0 < fit.more["hosmer_lemeshow"].p_value < 1


def test_a_number_that_tells_the_event_gives_the_full_roc_area() -> None:
    fit = logistic([0, 0, 0, 1, 1, 1], {"x": [1, 2, 3, 4, 5, 6]})
    assert fit.more["roc_area"] == 1
    assert math.isnan(fit.more["hosmer_lemeshow"].p_value)


# ---- a number that takes time waits until somebody asks ----


def test_a_fit_does_not_wait_for_the_numbers_of_more(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[str] = []
    for home, name in (
        ("linear", "inflation"),
        ("linear", "sums_of_squares"),
        ("logistic", "roc_area"),
        ("logistic", "hosmer_lemeshow"),
    ):
        module = import_module(f"tabsummary.stat.{home}")
        own = getattr(module, name)

        def counted(*args: Any, own: Any = own, name: str = name) -> Any:
            asked.append(name)
            return own(*args)

        monkeypatch.setattr(module, name, counted)
    fits = [linear(FITNESS["oxygen"], FITNESS, SLOPES), birth()]
    assert asked == []
    for _ in range(2):
        fits[0].more["variance_inflation"]
        fits[1].more["roc_area"]
    assert asked == ["inflation", "roc_area"]


def test_more_reads_as_a_dictionary() -> None:
    more = linear(FITNESS["oxygen"], FITNESS, SLOPES, means=None).more
    assert {"r_squared", "sums_of_squares", "variance_inflation"} <= {*more}
    assert len(more) == len([*more]) == len(dict(more))
    assert more.get("no such number") is None and "no such number" not in more
    assert "'r_squared': 0.848" in repr(more)


def printed_lines(fit: Fit) -> dict[str, str]:
    lines = [line.split(maxsplit=1) for line in repr(fit).splitlines()]
    return {line[0]: line[1] for line in lines if len(line) == 2}


def test_a_printed_fit_shows_each_number_in_one_line() -> None:
    shown = printed_lines(birth())
    test = birth().more["hosmer_lemeshow"]
    want = f"{test.statistic:g} (df 8, p-value {test.p_value:g})"
    assert shown["hosmer_lemeshow"] == want
    assert shown["hosmer_lemeshow_groups"] == "Rows of 10"
    shown = printed_lines(birth(predictors=["smoke"]))
    assert shown["hosmer_lemeshow"] == "nan (df 0, p-value nan)"
    assert shown["hosmer_lemeshow_groups"] == "Rows of 2"


def test_a_linear_fit_can_be_sent_to_another_process() -> None:
    fit = linear(FITNESS["oxygen"], FITNESS, SLOPES)
    again = pickle.loads(pickle.dumps(fit))
    assert again.more["variance_inflation"] == fit.more["variance_inflation"]
