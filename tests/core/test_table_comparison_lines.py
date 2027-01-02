"""``.add_comparison()``: lines that could change without a red test.

Each test belongs to one line that a review changed by hand, and no test saw it. The
expected numbers come from scipy and statsmodels, or from a formula written here.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
import pytest
import statsmodels.formula.api as smf
from scipy import stats
from table_data import InputError, labels, only_page, row, rows, stops
from test_table_comparison_review import (
    answers,
    crossover,
    notes,
    of,
    trial,
    two_arms,
    values,
)


def arms(data: pd.DataFrame, name: str = "chg") -> tuple[Any, Any]:
    high, low = (data[data["arm"] == a][name] for a in ("High", "Placebo"))
    return high, low


def limits(cell: str) -> list[float]:
    """The two numbers in brackets."""
    return [float(x) for x in cell.partition("(")[2].rstrip(")").split(",")]


# ---- the p-value belongs to the interval


def test_a_pooled_interval_has_the_p_value_of_one_variance() -> None:
    data = two_arms(size=40)
    table = of(data).table().add_summary("chg", stats="mean")
    made = table.add_comparison(
        "difference (pooled ci)", "p-value", reference="Placebo"
    )
    want = stats.ttest_ind(*arms(data), equal_var=True).pvalue
    assert values(made)["value"].item() == pytest.approx(want, rel=1e-9)
    assert want != pytest.approx(stats.ttest_ind(*arms(data), equal_var=False).pvalue)


def test_an_exact_interval_of_medians_has_the_exact_p_value() -> None:
    data = two_arms(size=30)
    data["chg"] = np.arange(len(data))[::-1] * 1.7 + data["arm"].eq("High") * 9.01
    table = of(data).table().add_summary("chg", stats="median")
    made = table.add_comparison("difference (exact ci)", "p-value", reference="Placebo")
    exact = stats.mannwhitneyu(*arms(data), method="exact").pvalue
    assert values(made)["value"].item() == pytest.approx(exact, rel=1e-9)
    normal = stats.mannwhitneyu(*arms(data), method="asymptotic").pvalue
    assert exact != pytest.approx(normal, rel=1e-3)


# ---- the level of an adjusted mean


def test_an_adjusted_mean_has_the_limits_of_its_level() -> None:
    data = two_arms()
    table = of(data).table().add_summary("chg", stats="mean")
    made = table.add_comparison(
        "adjusted mean (90% ci)", reference="Placebo", covariates="base"
    )
    model = smf.ols("chg ~ C(arm) + base", data).fit()
    at = pd.DataFrame({"arm": ["Placebo", "High"], "base": data["base"].mean()})
    want = model.get_prediction(at).conf_int(alpha=0.10)
    cells = row(only_page(made), "Adjusted mean (90% CI)")[:2]
    for cell, pair in zip(cells, want, strict=True):
        assert limits(cell) == pytest.approx(pair, abs=0.006)
    assert {*values(made, "adjusted mean")["confidence"].dropna()} == {0.90}


# ---- treatments of the same subjects


def test_each_answer_of_a_crossover_has_its_own_p_value() -> None:
    pairs = [("N", "Y")] * 7 + [("Y", "N")] * 2 + [("M", "Y")] * 3 + [("N", "N")] * 4
    table = crossover(answers(*pairs)).add_count("resp")
    page = only_page(
        table.add_comparison("p-value", reference="Placebo", tests="mcnemar")
    )
    # Changes to and from each answer, without a correction for continuity.
    for name, gone, come in (("M", 3, 0), ("N", 7, 2), ("Y", 2, 10)):
        p = stats.chi2.sf((gone - come) ** 2 / (gone + come), 1)
        assert row(page, name)[2] == f"{p:.3f}"


def crossed(size: int = 14) -> pd.DataFrame:
    r = np.random.default_rng(8)
    first = np.exp(r.normal(3, 0.4, size)).round(3)
    second = (first * np.exp(r.normal(0.2, 0.3, size))).round(3)
    return pd.DataFrame(
        {
            "id": [*range(size)] * 2, "arm": ["Placebo"] * size + ["Drug"] * size,
            "value": [*first, *second],
        }
    )  # fmt: skip


def test_a_signed_rank_test_can_be_named_for_a_column() -> None:
    data = crossed()
    table = crossover(data).add_summary("value", stats="mean")
    made = table.add_comparison(
        "p-value", reference="Placebo", tests={"value": "signed rank"}
    )
    gap = data["value"][14:].to_numpy() - data["value"][:14].to_numpy()
    want = stats.wilcoxon(gap, method="exact").pvalue
    assert values(made)["value"].item() == pytest.approx(want, rel=1e-9)


def test_a_paired_ratio_has_the_limits_of_its_level() -> None:
    data = crossed()
    table = crossover(data).add_summary("value", stats="geometric mean")
    made = table.add_comparison(
        "mean ratio (90% ci)", reference="Placebo", tests="paired t test"
    )
    logs = np.log(data["value"].to_numpy())
    found = stats.ttest_1samp(logs[14:] - logs[:14], 0).confidence_interval(0.90)
    cell = row(only_page(made), "value")[2]
    assert limits(cell) == pytest.approx([math.exp(x) for x in found], abs=0.006)


def test_one_pair_is_not_enough() -> None:
    data = crossed(1)
    table = crossover(data).add_summary("value", stats="mean")
    made = table.add_comparison(
        "difference (ci)", "p-value", reference="Placebo", tests="paired t test"
    )
    assert row(only_page(made), "value")[2:] == ["NE", "NE"]


def tango(come: int, gone: int, size: int, gap: float) -> float:
    """The score statistic of Tango (1998) for a true difference ``gap``."""
    a, c = 2 * size, -gone * gap * (1 - gap)
    b = -come - gone + (2 * size - come + gone) * gap
    share = (math.sqrt(b * b - 4 * a * c) - b) / (2 * a)
    spread = math.sqrt(size * (2 * share + gap * (1 - gap)))
    return (come - gone - size * gap) / spread


def test_a_tango_interval_of_pairs() -> None:
    pairs = [("N", "Y")] * 9 + [("Y", "N")] * 2 + [("Y", "Y")] * 5 + [("N", "N")] * 14
    table = crossover(answers(*pairs)).add_count("resp", where={"resp": "Y"})
    made = table.add_comparison(
        "difference (tango ci)", reference="Placebo", tests="mcnemar"
    )
    found = made.numbers.set_index("statistic")["value"]
    z = stats.norm.ppf(0.975)
    for end, want in (("low", z), ("high", -z)):
        gap = found[f"difference ci {end}"] / 100
        assert tango(9, 2, 30, gap) == pytest.approx(want, abs=1e-6)


def test_an_interval_of_pairs_has_no_strata() -> None:
    table = of(two_arms()).table().add_count("resp", where={"resp": "Y"})
    with pytest.raises(InputError, match=r"'tango' .* is no method .* with strata="):
        table.add_comparison("difference (tango ci)", reference="Placebo", strata="sex")


# ---- which test a row has


def test_a_test_can_be_named_for_one_value() -> None:
    data = two_arms(size=60)
    table = of(data).table().add_count("resp")
    made = table.add_comparison(
        "p-value", reference="Placebo", tests={"Y": "fisher"}, each="row"
    )
    counts = pd.crosstab(data["resp"], data["arm"])
    found = values(made).set_index("level")["value"]
    assert found["Y"] == pytest.approx(stats.fisher_exact(counts).pvalue)
    want = stats.chi2_contingency(counts, correction=False).pvalue
    assert found["N"] == pytest.approx(want)


# ---- the notes


def test_a_page_too_small_for_a_test_needs_no_note_of_its_own() -> None:
    data = two_arms()
    data["site"] = np.where(data.index == 0, "Z", data["site"])
    table = of(data).table(subgroups="site").add_summary("chg", stats="mean")
    made = table.add_comparison("p-value", reference="Placebo")
    assert rows(only_page(made), "chg")[-1][2] == "NE"
    assert [x for x in notes(made) if x.startswith("p-value")] == [
        "p-value: Welch t test."
    ]


def times(data: pd.DataFrame) -> Any:
    data = data.assign(time=data["base"].rank(), event=data["resp"].eq("Y").astype(int))
    return of(data).table().add_survival(
        time="time", event={"event": 1}, time_unit="days", stats="events"
    )


def test_a_stratified_test_says_so_once() -> None:
    made = times(two_arms()).add_comparison(
        "p-value", reference="Placebo", strata="sex"
    )
    assert "p-value: log-rank test, stratified by sex." in notes(made)


def test_a_log_rank_test_of_all_treatments_says_so_in_its_row() -> None:
    page = only_page(times(trial()).add_comparison("p-value"))
    assert "p-value, all groups" in labels(page)
    page = only_page(times(two_arms()).add_comparison("p-value"))
    assert "p-value, all groups" not in labels(page) and "p-value" in labels(page)


def test_few_expected_subjects_are_a_note() -> None:
    data = two_arms(size=24)
    data["resp"] = np.where(data.index < 3, "Y", "N")
    table = of(data).table().add_count("resp", where={"resp": "Y"})
    found = " ".join(notes(table.add_comparison("p-value", reference="Placebo")))
    assert "Y: more than 20% of the cells have an expected count below 5" in found
    many = of(two_arms()).table().add_count("resp", where={"resp": "Y"})
    assert "expected" not in " ".join(notes(many.add_comparison("p-value")))


@pytest.mark.parametrize(("data", "both"), [(two_arms(), False), (trial(), True)])
def test_the_interaction_names_its_two_groups_if_there_are_more(
    data: pd.DataFrame, both: bool
) -> None:
    table = of(data).table(subgroups="sex").add_summary("chg", stats="mean")
    made = table.add_comparison(
        "difference (ci)", "interaction p-value", reference="Placebo"
    )
    found = " ".join(notes(made))
    assert ("based on the two compared groups" in found) is both


def test_the_subgroup_can_stand_in_strata() -> None:
    """Inside the women there is nothing left of it, and the model has it anyway."""
    data = two_arms()
    data = data.assign(time=data["base"].rank(), event=data["resp"].eq("Y").astype(int))
    table = of(data).table(subgroups="sex").add_survival(
        time="time", event={"event": 1}, time_unit="days", stats="events"
    )
    words = ["hazard ratio (ci)", "interaction p-value"]
    found = [
        values(table.add_comparison(*words, reference="Placebo", **more), "interaction")
        for more in ({}, {"strata": "sex"})
    ]
    first, second = (one["value"].item() for one in found)
    assert 0 < first < 1 and second == pytest.approx(first)


def test_a_rank_test_of_terms_stops() -> None:
    table = of(two_arms()).table().add_count("resp", where={"resp": "Y"})
    made = table.add_comparison("p-value", reference="Placebo", tests="wilcoxon")
    stops(lambda: made, "'wilcoxon' fits no row")


# ---- notes of a few rows


def test_a_treatment_without_values_in_one_subgroup_is_named_there() -> None:
    data = trial()
    data = data[~(data["sex"].eq("F") & data["arm"].eq("High"))]
    table = of(data).table(subgroups="sex").add_summary("chg", stats="mean")
    found = notes(table.add_comparison("p-value"))
    assert "chg: excluded from the test (no values): High (sex: F)." in found


def test_a_number_that_can_be_a_class_has_one_note() -> None:
    data = two_arms()
    data["place"] = data["site"].map({"A": 701, "B": 702, "C": 703})
    table = of(data).table().add_summary("chg", stats="mean")
    found = notes(
        table.add_comparison("difference (ci)", reference="Placebo", covariates="place")
    )
    assert [one for one in found if "used as a number" in one] == [
        "place is used as a number. For classes name it in levels=."
    ]


def test_many_notes_about_excluded_subjects_become_one() -> None:
    """Of 8 subjects without a baseline, x1 is known for 8, x2 for 7 and so on."""
    data = two_arms()
    names = [f"x{i}" for i in range(1, 9)]
    for i, name in enumerate(names):
        data[name] = data["chg"].where(data.index >= i)
    data["base"] = data["base"].where(data.index >= 8)

    def excluded(*some: str) -> list[str]:
        table = of(data).table().add_summary(*some, stats="mean")
        made = table.add_comparison(
            "difference (ci)", reference="Placebo", covariates="base"
        )
        return [one for one in notes(made) if one.startswith("Excluded")]

    end = "with missing values."
    assert excluded("x1", "x8") == [
        f"Excluded from the model (x1): 8 subjects {end}",
        f"Excluded from the model (x8): 1 subject {end}",
    ]
    assert len(excluded(*names[:6])) == 6
    assert excluded(*names) == [
        f"Excluded from the model: 1 to 8 subjects, depending on the row, {end}"
    ]


def test_all_treatments_in_one_model_name_who_is_not_in_it() -> None:
    data = trial()
    data.loc[:4, "base"] = np.nan
    table = of(data).table().add_summary("chg", stats="mean")
    found = notes(table.add_comparison("p-value", covariates="base"))
    assert "Excluded from the model: 5 subjects with missing values." in found


def test_a_stratum_that_changes_names_both_values_in_their_order() -> None:
    people = two_arms(size=30)[["id", "arm"]]
    events = pd.DataFrame({"id": people["id"].repeat(2), "term": "Rash"})
    events["room"] = ["A", "B"] * len(people)
    table = of(people).table(events).add_count("term")
    made = table.add_comparison("difference (ci)", reference="Placebo", strata="room")
    stops(lambda: made, "room changes within a subject, from A to B")


def test_explain_takes_the_treatments_alone() -> None:
    """The heading begins with "Difference" here, to tell it from the odds ratio."""
    table = of(two_arms()).table().add_count("resp", where={"resp": "Y"})
    table = table.add_comparison(
        "difference (90% ci)", "odds ratio (ci)", reference="Placebo"
    )
    found = table.explain("Y", "High minus Placebo")
    assert found.text == table.explain("Y", "difference (90% ci)").text
