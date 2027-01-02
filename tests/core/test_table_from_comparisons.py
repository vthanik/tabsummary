"""Differences, ratios and p-values: what the tests of the tables before this one knew.

Values of R come from ``validation/derive/tables.R``, ``fuller.R`` and ``models_r.R``,
those of SAS from printed output and from our run of SAS (``validation/sas``). Others
are counted here by hand, with pandas or with scipy.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
import pytest
from reference import ADAS, ARMS, LUNG, SEX, expected
from scipy import stats
from table_data import only_page, row, share_of, stops
from test_table_comparison_r import (
    BETTER,
    PARTS,
    SHARES,
    adas,
    better,
    check,
    close,
    curves,
    good,
    lung,
    means,
    number,
    p_of,
)

import tabsummary as ts

ONE = {"kind": "comparison"}


def sites(data: pd.DataFrame = ADAS) -> pd.DataFrame:
    return data.assign(site=data["site"].astype(str), who=range(len(data)))


def notes(table: Any) -> list[str]:
    return list(only_page(table).notes)


# ---- yes and no, R


@pytest.mark.parametrize(
    ("test", "measure", "word"),
    [
        ("difference newcombe", "difference", "difference (newcombe ci)"),
        ("difference wald", "difference", "difference (wald ci)"),
        ("risk ratio", "risk ratio", "risk ratio (ci)"),
    ],
)
def test_percentages_of_r(test: str, measure: str, word: str) -> None:
    """``validation/derive/tables.R``, the lung cancer data."""
    check(good().add_comparison(word, reference="Men"), measure, test)


def test_the_exact_odds_ratio_has_the_limits_and_the_p_value_of_fisher() -> None:
    """``fisher.test()`` of R."""
    table = good().add_comparison(
        "odds ratio (exact ci)", "p-value", reference="Men", tests="fisher"
    )
    want = expected("tables", "fisher")
    for name in ("conf_low", "conf_high"):
        close(number(table, f"odds ratio{PARTS[name]}", **ONE), *want[name], name)
    close(p_of(table), *want["p_value"], "p")


def levels_of_ecog() -> Any:
    data = LUNG.assign(who=range(len(LUNG)))
    levels = SEX | {"ecog": [0, 1, 2, 3]}
    return ts.table(data, id="who", columns="sex", levels=levels).add_count("ecog")


def test_more_p_values_of_r() -> None:
    """``mantelhaen.test()``, exact and for a trend, on lung cancer and ADAS-Cog."""
    two = {"strata": "part"}
    for made, test in (
        (levels_of_ecog().add_comparison("p-value", **two), "cmh levels"),
        (good().add_comparison("p-value", reference="Men", tests="fisher", **two),
         "fisher strata"),
        (better().add_comparison("p-value", tests="trend", strata="site"),
         "trend strata"),
        (means().add_comparison("p-value", tests="wilcoxon", **two), "van elteren"),
        (adas().add_comparison("p-value", tests="anova"), "anova"),
        (means().add_comparison("p-value", tests="anova"), "t test equal variances"),
    ):  # fmt: skip
        close(p_of(made), *expected("tables", test)["p_value"], test)


def test_two_treatments_need_no_to_for_the_exact_test_in_strata() -> None:
    table = good().add_comparison("p-value", tests="fisher", strata="part")
    close(p_of(table), *expected("tables", "fisher strata")["p_value"], "fisher")
    assert not any("confidence limit" in note for note in notes(table))


def test_the_exact_test_in_strata_says_what_it_can_compare() -> None:
    table = levels_of_ecog().add_comparison("p-value", tests="fisher", strata="part")
    stops(lambda: table, "two treatments and two values", "here are 2 treatments",
          'tests="chi-square"')  # fmt: skip


def test_the_wilcoxon_test_of_ordered_classes() -> None:
    """R: ``wilcox.test(ecog ~ sex, exact = FALSE)``, ``kruskal.test()``."""
    made = levels_of_ecog().add_comparison("p-value", tests="wilcoxon")
    assert p_of(made) == pytest.approx(0.780425103865)
    assert "p-value: Wilcoxon rank sum test." in notes(made)
    size = pd.cut(ADAS["change"], [-100, 0, 5, 100], labels=["worse", "same", "up"])
    data = ADAS.assign(size=size.astype(str), who=range(len(ADAS)))
    levels = {"arm": ARMS, "size": ["worse", "same", "up"]}
    three = ts.table(data, id="who", columns="arm", levels=levels).add_count("size")
    made = three.add_comparison("p-value", tests="kruskal-wallis")
    assert p_of(made) == pytest.approx(0.335690971)


def test_the_row_means_test_of_sas_and_by_hand() -> None:
    """CIBIC+ of the pilot study: PROC FREQ / CMH prints 0.6180 in the sites."""
    data = sites(ADAS.dropna(subset=["cibic"]))
    levels = {"arm": ARMS, "cibic": sorted(data["cibic"].unique())}
    table = ts.table(data, id="who", columns="arm", levels=levels).add_count("cibic")
    strata = table.add_comparison("p-value", tests="row means", strata="site")
    assert round(p_of(strata), 4) == 0.6180
    # without strata: n - 1 times the part of the squares between the treatments
    y, groups = data["cibic"], data.groupby("arm")["cibic"]
    between = (groups.size() * (groups.mean() - y.mean()) ** 2).sum()
    chi = (len(y) - 1) * between / ((y - y.mean()) ** 2).sum()
    made = table.add_comparison("p-value", tests="row means")
    assert p_of(made) == pytest.approx(stats.chi2.sf(chi, 2))


# ---- means, R and SAS


@pytest.mark.parametrize(
    ("test", "measure", "stats_", "said"),
    [
        ("strata lung", "difference", "mean (sd)", {"strata": ["part"]}),
        ("ancova lung", "difference", "mean (sd)", {"covariates": ["age"]}),
        ("mean ratio adjust", "mean ratio", "geometric mean", {"covariates": ["age"]}),
    ],
)
def test_means_of_a_model_of_r(
    test: str, measure: str, stats_: str, said: dict[str, Any]
) -> None:
    """``lm()`` and ``emmeans()``: the effect, its p-value and the means behind it."""
    words = [f"{measure} (ci)", "p-value"]
    if measure == "difference":
        words.insert(0, "adjusted mean (se)")
    table = means(stats_).add_comparison(*words, reference="Men", **said)
    check(table, measure, test)
    want = expected("tables", test)
    close(p_of(table), *want["p_value"], test)
    for group in SEX["sex"] if measure == "difference" else ():
        where = {"kind": "adjusted mean", "group": group}
        close(number(table, "mean", **where), *want[f"mean {group}"], group)
        close(number(table, "se", **where), *want[f"se {group}"], group)


def test_standard_errors_of_r() -> None:
    """R: ``t.test(age ~ sex)$stderr`` and ``sqrt(sum(p * (1 - p) / n))``."""
    table = lung().add_summary("age", stats="mean (sd)").add_count("old")
    made = table.add_comparison("difference (se)", reference="Men")
    of_age = number(made, "se", column="age", **ONE)
    of_old = number(made, "se", column="old", level="Yes", **ONE)
    assert (of_age, of_old) == pytest.approx((1.21789758593, 6.63640671306))
    page = only_page(made)
    assert row(page, "Yes")[-1].replace(" ", "") == "-12.2(6.64)"


def test_the_adjusted_means_of_r() -> None:
    """R: ``predict(lm(change ~ arm + base), interval = "confidence")`` at the mean
    of ``base``, and the errors of ``summary()``."""
    table = adas().add_comparison(
        "difference (se)",
        "adjusted mean (ci)",
        reference="Placebo",
        covariates=["base"],
    )
    assert only_page(table).rows[-1][1] == [
        "2.6 (1.4, 3.7)", "2.0 (0.9, 3.2)", "1.4 (0.2, 2.6)", "-0.5 (0.83)",
        "-1.1 (0.86)",
    ]  # fmt: skip
    low = number(table, "mean ci low", kind="adjusted mean", group="High")
    assert low == pytest.approx(0.218461040687)


def test_the_covariance_analysis_of_the_pilot_study_is_that_of_sas() -> None:
    """ADAS-Cog at week 24, PROC GLM with site and baseline."""
    table = adas().add_comparison(
        "difference (se)", "difference (ci)", "p-value", reference="Placebo",
        strata=["site"], covariates=["base"],
    )  # fmt: skip
    want = expected("models_sas", "adas")
    for group in ("Low", "High"):
        where = {"group": group, **ONE}
        found = table.numbers
        own = found[(found["kind"] == "comparison") & (found["group"] == group)]
        assert own[own["statistic"] == "difference"]["value"].nunique() == 1
        estimate = own[own["statistic"] == "difference"]["value"].iloc[0]
        close(estimate, *want[f"{group} Placebo"], group)
        close(number(table, "se", **where), *want[f"{group} Placebo std_error"], "se")
        for name in ("conf_low", "conf_high"):
            ours = number(table, f"difference{PARTS[name]}", **where)
            close(ours, *want[f"{group} Placebo {name}"], name)
        close(p_of(table, group=group), *want[f"{group} Placebo p_value"], "p")


DUNNETT: list[tuple[str, Any, str, list[str], dict[str, Any]]] = [
    ("arm base", "arm", "Placebo", ["Low", "High"], {"covariates": ["base"]}),
    ("arm", "arm", "Placebo", ["Low", "High"],
     {"covariates": ["base"], "strata": "site"}),
    ("six sites", "site", "701", ["704", "708", "710", "716", "900"],
     {"covariates": ["base", "arm"]}),
]  # fmt: skip


@pytest.mark.parametrize(
    ("name", "column", "to", "others", "said"), DUNNETT, ids=[x[0] for x in DUNNETT]
)
def test_dunnett_of_adjusted_means(
    name: str, column: str, to: str, others: list[str], said: dict[str, Any]
) -> None:
    """``glht(mcp(arm = "Dunnett"))`` of R, in ``validation/derive/fuller.R``."""
    data = sites()
    data = data[data[column].isin([to, *others])]
    table = ts.table(data, id="who", columns=column, levels={column: [to, *others]})
    table = table.add_summary("change", stats="mean (sd)")
    made = table.add_comparison("p-value", reference=to, p_adjust="dunnett", **said)
    want = expected("fuller", f"{name} dunnett")
    assert {*want} == {*others}
    for group in others:
        close(p_of(made, group=group), *want[group], group)
    assert any(n.startswith("p-value: analysis of covariance") for n in notes(made))
    assert any("multiple comparisons of the groups (Dunnett)" in n for n in notes(made))


def test_dunnett_of_geometric_means_is_calculated_on_logarithms() -> None:
    """exp(change / 20) has the p-values of the change itself."""
    data = sites(ADAS.assign(size=np.exp(ADAS["change"] / 20)))
    table = ts.table(data, id="who", columns="arm", levels={"arm": ARMS})
    for said in ({}, {"covariates": ["base"]}, {"strata": "site"}):
        plain = table.add_summary("change", stats="mean (sd)").add_comparison(
            "difference (ci)",
            "p-value",
            reference="Placebo",
            p_adjust="dunnett",
            **said,
        )
        logs = table.add_summary("size", stats="geometric mean").add_comparison(
            "mean ratio (ci)",
            "p-value",
            reference="Placebo",
            p_adjust="dunnett",
            **said,
        )
        for group in ("Low", "High"):
            want = p_of(plain, group=group)
            assert p_of(logs, group=group) == pytest.approx(want, rel=1e-7)


def test_a_treatment_without_values_is_not_counted_in_dunnett() -> None:
    """One treatment is left beside Placebo, so nothing is corrected."""
    said: dict[str, Any] = {"reference": "Placebo", "covariates": ["base"]}
    lost = ADAS.assign(change=ADAS["change"].where(ADAS["arm"] != "Low"))
    two = adas(data=ADAS[ADAS["arm"] != "Low"]).add_comparison("p-value", **said)
    made = adas(data=lost).add_comparison("p-value", p_adjust="dunnett", **said)
    assert p_of(made, group="High") == pytest.approx(p_of(two, group="High"))


@pytest.mark.parametrize("test", ["wilcoxon", lambda groups: 0.5])
def test_dunnett_is_for_tests_of_means(test: Any) -> None:
    stops(
        lambda: adas().add_comparison(
            "p-value", reference="Placebo", tests=test, p_adjust="dunnett"
        ),
        "dunnett",
        "means",
    )


# ---- the test belongs to the measure beside it


def doses() -> pd.DataFrame:
    groups = {"A": [1.0, 2, 4, 9, 30], "B": [3.0, 8, 9, 20, 90], "C": [2.0, 7, 7, 40]}
    rows = [(group, value) for group, own in groups.items() for value in own]
    return pd.DataFrame(rows, columns=["group", "level"])


def dosed(data: pd.DataFrame, stats_: Any) -> Any:
    who = data.assign(who=range(len(data)))
    return ts.table(who, id="who", columns="group").add_summary("level", stats=stats_)


@pytest.mark.parametrize(
    "cell", ["geometric mean", ["mean", "geometric mean"], ["geometric mean", "median"]]
)
def test_the_p_value_of_a_mean_ratio_is_the_one_of_its_interval(cell: Any) -> None:
    """scipy: the Welch test of the logarithms, not that of the values."""
    data = doses().query("group != 'C'")
    x, y = (data.loc[data["group"] == g, "level"] for g in "BA")
    made = dosed(data, cell).add_comparison("mean ratio (ci)", "p-value", reference="A")
    want = stats.ttest_ind(np.log(x), np.log(y), equal_var=False).pvalue
    assert abs(want - stats.ttest_ind(x, y, equal_var=False).pvalue) > 0.05
    found = made.numbers.query("statistic == 'p'")["value"].dropna()
    assert list(found) == [pytest.approx(want)]
    assert "p-value: Welch t test on the log scale." in notes(made)


def test_geometric_means_alone_are_tested_on_logarithms() -> None:
    data = doses()
    groups = [own["level"] for _, own in data.groupby("group")]
    made = dosed(data, "geometric mean").add_comparison("p-value")
    want = stats.f_oneway(*map(np.log, groups)).pvalue
    assert p_of(made) == pytest.approx(want)
    assert "p-value: analysis of variance on the log scale." in notes(made)
    named = dosed(data, "geometric mean").add_comparison("p-value", tests="anova")
    assert p_of(named) == pytest.approx(stats.f_oneway(*groups).pvalue)
    # 0 has no logarithm, so there is no geometric mean and no p-value
    zero = data.assign(level=data["level"].where(data["level"] > 1, 0))
    made = dosed(zero, "geometric mean").add_comparison("p-value")
    assert row(only_page(made), only_page(made).rows[-1][0])[-1] == "NE"


def test_the_difference_of_medians_has_the_rank_test_of_r() -> None:
    """R: ``wilcox.test(age ~ sex, exact = FALSE)`` 0.0549, ``t.test()`` 0.0619."""
    age = lung().add_summary("age", stats=["mean (sd)", "median"])
    median = age.add_comparison("median difference (ci)", "p-value", reference="Men")
    assert p_of(median) == pytest.approx(0.0549162608415)
    assert "p-value: Wilcoxon rank sum test." in notes(median)
    mean = lung().add_summary("age", stats="mean (sd)")
    mean = mean.add_comparison("difference (ci)", "p-value", reference="Men")
    assert round(p_of(mean), 5) == 0.06187
    chosen = age.add_comparison(
        "median difference (ci)", "p-value", reference="Men", tests="t test"
    )
    assert p_of(chosen) == pytest.approx(p_of(mean))


def test_all_treatments_stand_in_the_model_or_only_two() -> None:
    """``groups=`` names who is compared. The model still holds all treatments."""
    said: dict[str, Any] = {"reference": "Placebo", "covariates": ["base"]}
    all_of_them = adas().add_comparison("difference (se)", **said)
    some = adas().add_comparison("difference (se)", groups=["High"], **said)
    assert number(some, "se", **ONE) == pytest.approx(
        number(all_of_them, "se", group="High", **ONE)
    )
    alone = adas(data=ADAS[ADAS["arm"] != "Low"]).add_comparison(
        "difference (se)", **said
    )
    gap = abs(number(alone, "se", group="High", **ONE) - number(some, "se", **ONE))
    assert gap > 1e-3


# ---- curves, R


def test_a_cox_model_with_two_strata_of_r() -> None:
    table = curves().add_comparison(
        "hazard ratio (ci)",
        reference="Men",
        covariates=["age"],
        strata=["ecog", "part"],
    )
    check(table, "hazard ratio", "hazard ratio two strata")


@pytest.mark.parametrize("test", ["wilcoxon", "tarone-ware", "peto"])
def test_other_weights_of_the_log_rank_test(test: str) -> None:
    """`tests/stat/test_survival.py` compares the function itself with R and SAS."""
    table = curves().add_comparison("p-value", tests=test, strata="ecog")
    want = ts.stat.log_rank(
        LUNG["time"], LUNG["event"], LUNG["sex"], strata=LUNG["ecog"], method=test
    )
    assert p_of(table) == pytest.approx(want.p_value)


def test_the_time_of_a_difference_is_in_the_unit_that_prints() -> None:
    """12 months are 365.25 days."""
    said: dict[str, Any] = {
        "time": "time", "time_unit": "days", "event": {"event": 1},
        "stats": "events (%)",
    }  # fmt: skip
    days = lung().add_survival(**said)
    days = days.add_comparison("difference at 365.25 (ci)", reference="Men")
    months = lung().add_survival(**said, display_unit="months")
    months = months.add_comparison("difference at 12 (ci)", reference="Men")
    for ending in PARTS.values():
        name = f"difference at{ending}"
        assert number(days, name, **ONE) == pytest.approx(number(months, name, **ONE))


# ---- a group with nothing to compare


@pytest.mark.parametrize("word", ["risk ratio (ci)", "difference (ci)"])
def test_a_percentage_of_nobody_has_no_effect(word: str) -> None:
    known = BETTER[BETTER["better"].notna()]
    levels = {"arm": [*ARMS, "Other"]}
    table = ts.table(known.assign(who=range(len(known))), id="who", columns="arm",
                     levels=levels)  # fmt: skip
    table = table.add_count(rows="Better", where={"better": True})
    made = table.add_comparison(word, "p-value", reference="Placebo")
    measure = word.removesuffix(" (ci)")
    assert math.isnan(number(made, measure, group="Other", **ONE))
    assert not math.isnan(number(made, measure, group="High", **ONE))


@pytest.mark.parametrize("value", [0, 1])
def test_nobody_or_everybody_has_it(value: int) -> None:
    data = pd.DataFrame({"g": list("AAABBB"), "y": [value] * 6})
    table = ts.table(data, one_row_per_subject=True, columns="g", levels={"y": [0, 1]})
    table = table.add_count(rows="Yes", where={"y": 1})
    made = table.add_comparison("difference (ci)", "odds ratio (ci)", reference="A")
    assert number(made, "difference", **ONE) == 0
    assert math.isnan(number(made, "odds ratio", **ONE))
    assert "NE, not estimable" in notes(made)[-1]


def small(g: str, y: list[float], stats_: str = "mean (sd)", **words: Any) -> Any:
    data = pd.DataFrame({"g": [*g], "y": y})
    table = ts.table(data, one_row_per_subject=True, columns="g", **words)
    return table.add_summary("y", stats=stats_)


def test_equal_values_and_one_subject_have_no_p_value() -> None:
    equal = small("AAABBB", [2.0] * 6)
    made = equal.add_comparison("difference (ci)", "p-value", reference="A")
    assert only_page(made).rows[-1][1][-1] == "NE"
    assert "NE, not estimable" in notes(made)[-1]
    one = small("AAAB", [1.0, 2.0, 4.0, 3.0], levels={"g": ["A", "B", "C"]})
    made = one.add_comparison("difference (ci)", "p-value", reference="A")
    found = made.numbers
    assert found[found["statistic"] == "p"]["value"].isna().all()


def test_ties_only_have_no_rank_test() -> None:
    made = small("AABB", [1.0] * 4, "median").add_comparison("p-value")
    p = p_of(made)
    assert math.isnan(p) or p == 1


def test_a_covariate_that_one_treatment_does_not_have() -> None:
    """Low has no baseline value, so the model is the one of the two others."""
    said: dict[str, Any] = {"reference": "Placebo", "covariates": "base"}
    lost = ADAS.assign(base=ADAS["base"].where(ADAS["arm"] != "Low"))
    made = adas(data=lost).add_comparison("difference (ci)", **said)
    two = adas(data=ADAS[ADAS["arm"] != "Low"])
    two = two.add_comparison("difference (ci)", **said)
    assert math.isnan(number(made, "difference", group="Low", **ONE))
    assert number(made, "difference", group="High", **ONE) == pytest.approx(
        number(two, "difference", group="High", **ONE)
    )
    assert "NE, not estimable" in notes(made)[-1]


# ---- subjects without a record

PEOPLE = pd.DataFrame({
    "id": range(1, 13), "g": list("AAAAAABBBBBB"), "site": [1, 1, 1, 2, 2, 2] * 2,
    "age": [50, 60, 55, 40, 70, 66, 51, 61, 54, 41, 71, 65],
})  # fmt: skip
RECORDS = pd.DataFrame({
    "id": [1, 1, 2, 4, 7, 8, 8, 9, 10, 11], "what": list("xyxxxxxyxx"),
    "room": [1, 2, 1, 1, 1, 1, 1, 1, 1, 1],
})  # fmt: skip


def with_x(base: str) -> Any:
    people = ts.subject_data(PEOPLE, id="id", by="g")
    table = people.table(RECORDS, **share_of(base))
    return table.add_count(rows={"X": {"what": "x"}})


@pytest.mark.parametrize(
    ("base", "weights", "effects"),
    [
        # 100 % is who has a record. Site 1: 2/2 and 2/3, site 2: 1/1 and 2/2
        ("with_record", (2 * 3 / 5, 1 * 2 / 3), (2 / 3 - 1, 0)),
        # 100 % is everybody, three subjects in each cell: 2/3 and 2/3, 1/3 and 2/3
        ("column_n", (1.5, 1.5), (0, 1 / 3)),
    ],
)
def test_strata_hold_the_subjects_that_are_100_percent(
    base: str, weights: Any, effects: Any
) -> None:
    """The weights of Mantel and Haenszel, by hand."""
    made = with_x(base).add_comparison(
        "difference (ci)", reference="A", strata=["site"]
    )
    want = 100 * np.average(effects, weights=weights)
    assert number(made, "difference", **ONE) == pytest.approx(want, abs=1e-9)


def test_a_model_holds_subjects_without_a_record() -> None:
    """The same as a flag for each of the twelve subjects."""
    said: dict[str, Any] = {"reference": "A", "covariates": ["age"]}
    made = with_x("column_n").add_comparison("odds ratio (ci)", **said)
    flag = PEOPLE.assign(x=PEOPLE["id"].isin([1, 2, 4, 7, 8, 10, 11]))
    own = ts.table(flag, id="id", columns="g").add_count(rows="X", where={"x": True})
    own = own.add_comparison("odds ratio (ci)", **said)
    for ending in PARTS.values():
        name = f"odds ratio{ending}"
        want = number(own, name, **ONE)
        assert number(made, name, **ONE) == pytest.approx(want, rel=1e-9)


def test_a_stratum_needs_one_value_for_each_subject() -> None:
    stops(
        lambda: with_x("column_n").add_comparison(
            "difference (ci)", reference="A", strata=["room"]
        ),
        "room",
        "from 1 to 2|1 and 2|1 to 2",
    )


# ---- a test of your own


def test_a_test_of_scipy_is_a_test() -> None:
    men, women = (SHARES[SHARES["sex"] == k]["time"] for k in (1, 2))

    def levene(groups: Any) -> float:
        return float(stats.levene(*groups).pvalue)

    made = means().add_comparison("p-value", tests={"time": levene})
    assert p_of(made) == pytest.approx(stats.levene(men, women).pvalue)
    assert "p-value: levene." in notes(made)
    answer: Callable[[Any], Any] = lambda groups: ts.stat.t_test(*groups)  # noqa: E731
    made = means().add_comparison("p-value", tests=answer)
    close(p_of(made), *expected("tables", "t test")["p_value"], "t test")


# ---- curves: medians and quartiles


def test_the_difference_of_two_median_times_of_r() -> None:
    """``validation/derive/survival.R``, "quantile difference"."""
    for name, level in (("median", "0.5"), ("q1", "0.25")):
        word = f"{name} difference"
        table = curves().add_comparison(f"{word} (ci)", reference="Men")
        want = expected("survival", f"quantile difference {level}")
        for ending, theirs in (("", "difference"), (" ci low", "low"),
                               (" ci high", "high")):  # fmt: skip
            close(number(table, f"{word}{ending}", **ONE), *want[theirs], theirs)
        table = curves().add_comparison(f"{word} (se)", reference="Men")
        close(number(table, "se", **ONE), *want["se"], "se")


def test_quartiles_that_are_not_reached_have_no_difference() -> None:
    rows = [(t, 1, "a") for t in range(1, 9)]
    rows += [(t, int(t < 6), "b") for t in range(3, 11)]
    data = pd.DataFrame(rows, columns=["months", "event", "arm"])
    table = ts.table(data, one_row_per_subject=True, columns="arm").add_survival(
        time="months", time_unit="months", event={"event": 1}, stats=["events (%)"]
    )
    made = table.add_comparison("q1 difference (ci)", reference="a")
    assert only_page(made).rows[-1][1][-1] == "2.0 (NE)"
    said = next(n for n in notes(made) if "third quartile" in n)
    assert said.startswith("Difference in first quartiles: the interval is unknown")
    none = table.add_comparison("median difference (ci)", reference="a")
    assert only_page(none).rows[-1][1][-1] == "NE"
    assert any("not reached in one" in n for n in notes(none))


def test_the_difference_at_a_time_of_r() -> None:
    """R: 52.65 - 33.85 = 18.8, with the error sqrt(4.367^2 + 5.974^2) = 7.40."""
    table = curves().add_comparison("difference at 365 (se)", reference="Men")
    assert only_page(table).rows[-1][1][-1] == "18.8 (7.40)"


def test_the_note_of_a_standard_error_has_no_empty_place() -> None:
    table = curves().add_comparison(
        "median difference (ci)", "median difference (se)", reference="Men"
    )
    assert not [n for n in notes(table) if ", :" in n]
    assert any(n.startswith("Difference in medians, SE: ") for n in notes(table))


@pytest.mark.parametrize("measure", ["odds ratio", "risk ratio"])
def test_a_ratio_has_no_standard_error_of_its_own(measure: str) -> None:
    stops(
        lambda: good().add_comparison(f"{measure} (se)", reference="Men"),
        rf"write '{measure} \(ci\)'\.$",  # and not the .tables of the old tables
    )
