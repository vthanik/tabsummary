"""Comparisons in each subgroup, and whether the effect depends on the subgroup.

The values are those of ``validation/derive/tables.R``: the lung cancer data in two
halves of age, and the study of Alzheimer's disease in two kinds of sites.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
import pytest
from reference import ADAS, ARMS, LUNG, SEX, expected
from table_data import only_page, row, stops
from test_table_comparison_r import check, close, number, p_of

import tabsummary as ts

HALVES = (("old = No", "FALSE"), ("old = Yes", "TRUE"))
SHARES = LUNG.assign(good=(LUNG["ecog"] <= 1).astype(int), late=LUNG["time"] > 200)


def lung(data: pd.DataFrame = SHARES, subgroup: str = "old", **words: Any) -> Any:
    data = data.assign(who=range(len(data)))
    return ts.table(
        data, id="who", columns="sex", levels=SEX, subgroups=subgroup, **words
    )


def curves(data: pd.DataFrame = SHARES) -> Any:
    return lung(data).add_survival(
        time="time", time_unit="days", event={"event": 1}, stats="events"
    )


def good(data: pd.DataFrame = SHARES, subgroup: str = "old") -> Any:
    return lung(data, subgroup).add_count(rows="Good", where={"good": 1})


def times(data: pd.DataFrame = SHARES, stats: str = "mean (sd)") -> Any:
    return lung(data).add_summary("time", stats=stats)


def adas(data: pd.DataFrame = ADAS) -> Any:
    large = data["site"].isin([701, 710])
    data = data.assign(large=large, who=range(len(data)))
    table = ts.table(
        data, id="who", columns="arm", subgroups="large", levels={"arm": ARMS}
    )
    return table.add_summary("change", stats="mean (sd)")


def interaction(table: Any, test: str, group: str = "Women") -> None:
    ours = number(table, "p", kind="interaction", group=group)
    close(ours, *expected("tables", test)["p_value"], test)


def halves(table: Any, measure: str, test: str, p: str = "p_value") -> None:
    """The effect of each half, its interval and its p-value."""
    for within, old in HALVES:
        part = Part(table, within)
        check(part, measure, f"{test} {old}")
        close(p_of(part), *expected("tables", f"{test} {old}")[p], within)


class Part:
    """The numbers of one subgroup."""

    def __init__(self, table: Any, within: str) -> None:
        found = table.numbers
        found = found if isinstance(found, pd.DataFrame) else found.to_pandas()
        self.numbers = found[found["within"] == within]
        assert len(self.numbers)


# ---- each half by itself


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_hazard_ratios_in_each_half(engine: str) -> None:
    data = SHARES.assign(who=range(len(SHARES)))
    frame = data if engine == "pandas" else pl.from_pandas(data)
    table = ts.table(frame, id="who", columns="sex", levels=SEX, subgroups="old")
    table = table.add_survival(
        time="time", time_unit="days", event={"event": 1}, stats="events"
    )
    table = table.add_comparison(
        "hazard ratio (ci)", "p-value", reference="Men", tests="wald"
    )
    halves(table, "hazard ratio", "subgroup old")
    for within, old in HALVES:
        want = expected("tables", f"subgroup old {old}")
        for group in ("Men", "Women"):
            found = Part(table, within).numbers
            found = found[(found["statistic"] == "events") & (found["group"] == group)]
            assert found["count"].tolist() == [want[f"events {group}"][0]]
            assert found["denominator"].tolist() == [want[f"n {group}"][0]]


def test_strata_in_each_half() -> None:
    def table(**words: Any) -> Any:
        return curves().add_comparison(
            "hazard ratio (ci)",
            "p-value",
            reference="Men",
            strata=["ecog", "part"],
            **words,
        )

    halves(table(tests="wald"), "hazard ratio", "subgroup strata")
    halves(table(), "hazard ratio", "subgroup strata", "log-rank")


def test_covariates_in_each_half() -> None:
    ratio = good().add_comparison(
        "odds ratio (ci)", "p-value", reference="Men", covariates=["late", "age"]
    )
    halves(ratio, "odds ratio", "subgroup odds ratio")
    mean = times().add_comparison(
        "difference (ci)", "p-value", reference="Men", covariates="age"
    )
    halves(mean, "difference", "subgroup mean")


# ---- is the effect the same in both halves?


def test_interaction_in_a_cox_model_a_linear_and_a_logistic_model() -> None:
    both = {"reference": "Men"}
    interaction(
        curves().add_comparison("hazard ratio (ci)", "interaction p-value", **both),
        "interaction cox",
    )
    interaction(
        times().add_comparison("difference (ci)", "interaction p-value", **both),
        "interaction linear",
    )
    interaction(
        good().add_comparison("odds ratio (ci)", "interaction p-value", **both),
        "interaction logistic",
    )


def test_interaction_with_covariates() -> None:
    said = {"reference": "Men", "covariates": ["late", "age"]}
    table = good().add_comparison("odds ratio (ci)", "interaction p-value", **said)
    interaction(table, "interaction logistic adjust")
    table = times(stats="geometric mean").add_comparison(
        "mean ratio (ci)", "interaction p-value", reference="Men", covariates="age"
    )
    interaction(table, "interaction mean ratio")


@pytest.mark.parametrize("measure", ["difference", "ratio"])
def test_are_the_percentages_further_apart_than_chance(measure: str) -> None:
    word = "difference (ci)" if measure == "difference" else "risk ratio (ci)"
    table = good(subgroup="part").add_comparison(
        word, "interaction p-value", reference="Men"
    )
    interaction(table, f"interaction risk {measure}")
    assert any("homogeneity" in note for note in only_page(table).notes)


def test_three_treatments_have_one_test_for_each_pair() -> None:
    table = adas().add_comparison(
        "difference (ci)", "p-value", "interaction p-value", reference="Placebo",
        covariates="base",
    )  # fmt: skip
    for group in ("Low", "High"):
        found = table.numbers
        found = found[(found["group"] == group) & (found["within"] == "large = Yes")]
        part = type("Part", (), {"numbers": found})
        check(part, "difference", f"subgroup arms {group}")
        close(p_of(part), *expected("tables", f"subgroup arms {group}")["p_value"], "")
        interaction(table, f"interaction arms {group}", group)


# ---- parts that say little


def test_a_part_without_events_stays_in_the_table() -> None:
    data = SHARES.assign(event=SHARES["event"].where(SHARES["old"], 0))
    table = curves(data).add_comparison(
        "hazard ratio (ci)", "p-value", "interaction p-value", reference="Men"
    )
    halves_p = Part(table, "old = Yes")
    check(halves_p, "hazard ratio", "subgroup old TRUE")
    young = Part(table, "old = No").numbers
    assert young.loc[young["statistic"] == "hazard ratio", "value"].isna().all()
    assert "NE" in " ".join(" ".join(c) for _, c in only_page(table).rows)


def test_a_part_without_the_reference_stays_in_the_table() -> None:
    data = SHARES.assign(few=SHARES["old"].map({True: "many", False: "few"}))
    data.loc[data.index[data["sex"] == 2][:4], "few"] = "women"
    table = lung(data, "few").add_summary("time", stats="mean (sd)")
    table = table.add_comparison("difference (ci)", "p-value", reference="Men",
                                 covariates="age")  # fmt: skip
    for within, lost in (("few = women", True), ("few = many", False)):
        found = Part(table, within).numbers
        value = found.loc[found["statistic"] == "difference", "value"]
        assert bool(value.isna().all()) is lost, within


def test_a_part_without_a_complete_row_for_the_model() -> None:
    data = SHARES.assign(age=SHARES["age"].where(SHARES["old"]))
    table = times(data).add_comparison(
        "difference (ci)",
        "p-value",
        "interaction p-value",
        reference="Men",
        covariates="age",
    )
    check(Part(table, "old = Yes"), "difference", "subgroup mean TRUE")
    young = Part(table, "old = No").numbers
    assert young.loc[young["statistic"] == "difference", "value"].isna().all()
    assert row(only_page(table), "old")[-1] == "NE"


def test_an_interaction_that_no_model_can_estimate() -> None:
    """Women have one kind of age here: nothing separates sex from sex * old."""
    data = SHARES[(SHARES["sex"] == 1) | ~SHARES["old"]]
    table = times(data).add_comparison(
        "difference (ci)", "p-value", "interaction p-value", reference="Men"
    )
    assert row(only_page(table), "old")[-1] == "NE"


def test_a_treatment_without_a_complete_row_leaves_the_others_alone() -> None:
    data = ADAS.assign(base=ADAS["base"].where(ADAS["arm"] != "Low"))
    table = adas(data).add_comparison(
        "difference (ci)", "interaction p-value", reference="Placebo", covariates="base"
    )
    interaction(table, "interaction arms High", "High")
    ours = table.numbers
    low = ours[(ours["kind"] == "interaction") & (ours["group"] == "Low")]
    assert low["value"].isna().all()


def test_parts_that_say_nothing_about_equal_ratios() -> None:
    """Nobody is good in part a, so it has no ratio. The others decide alone."""
    none = SHARES.assign(good=SHARES["good"].where(SHARES["part"] != "a", 0))

    def p(data: pd.DataFrame) -> float:
        table = good(data, "part").add_comparison(
            "risk ratio (ci)", "interaction p-value", reference="Men"
        )
        return number(table, "p", kind="interaction")

    assert p(none) == pytest.approx(p(none[none["part"] != "a"]), abs=1e-12)


def test_subjects_without_a_subgroup_stand_apart_and_out_of_the_test() -> None:
    data = SHARES.assign(old=SHARES["old"].map({True: "yes", False: "no"}))
    data.loc[[0, 1], "old"] = None
    word = ("hazard ratio (ci)", "interaction p-value")
    table = curves(data).add_comparison(*word, reference="Men")
    found = Part(table, "old = Missing").numbers
    found = found[found["statistic"] == "events"]
    assert found["denominator"].tolist() == [2, 0]
    known = curves(data.iloc[2:]).add_comparison(*word, reference="Men")
    ours = [number(t, "p", kind="interaction") for t in (table, known)]
    assert ours[0] == pytest.approx(ours[1], abs=1e-9)


# ---- questions without an answer


def test_strata_and_an_interaction_of_percentages_need_an_odds_ratio() -> None:
    table = good()
    stops(lambda: table.add_comparison(
        "risk ratio (ci)", "interaction p-value", reference="Men", strata="ecog"),
        "odds ratio")  # fmt: skip


# ---- the same questions, asked of the model itself


@pytest.mark.parametrize(
    ("terms", "ties", "test"),
    [
        (["sex*old"], "efron", "interaction cox"),
        (["sex*old"], "breslow", "interaction breslow"),
        (["sex*old", "old*age"], "efron", "interaction slope"),
    ],
)
def test_the_interaction_of_a_cox_model(terms: Any, ties: str, test: str) -> None:
    data = {
        "sex": LUNG["sex"].map({1: "Men", 2: "Women"}),
        "old": LUNG["old"].map({True: "yes", False: "no"}),
        "age": LUNG["age"],
    }
    fit = ts.stat.cox(LUNG["time"], LUNG["event"], data, terms, ties=ties)
    (found,) = [t for t in fit.tests if {"sex", "old"} == {*t.column.split("*")}]
    close(found.p_value, *expected("tables", test)["p_value"], test)


def test_a_slope_of_its_own_in_each_half() -> None:
    """One hazard ratio for each half, with age as a line in that half only."""
    for old, name in ((False, "FALSE"), (True, "TRUE")):
        data = SHARES[SHARES["old"] == old].reset_index(drop=True)
        table = curves(data.assign(old="one")).add_comparison(
            "hazard ratio (ci)",
            "p-value",
            reference="Men",
            covariates="age",
            tests="wald",
        )
        part = Part(table, "")
        check(part, "hazard ratio", f"subgroup slope {name}")
        close(p_of(part), *expected("tables", f"subgroup slope {name}")["p_value"], "")
