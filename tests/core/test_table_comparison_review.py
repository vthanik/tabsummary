"""``.add_comparison()``: faults that a review found, each red before its repair.

The expected numbers come from scipy and statsmodels, or are counted by hand here.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.stats.proportion import confint_proportions_2indep
from table_data import InputError, only_page, row, rows, stops

import tabsummary as ts
from tabsummary._print import is_change

ARMS = ["Placebo", "Low", "High"]


def trial(size: int = 300, seed: int = 7) -> pd.DataFrame:
    """Made-up subjects with a grade from 1 to 3, a change and an answer."""
    r = np.random.default_rng(seed)
    return pd.DataFrame(
        {
            "id": range(size),
            "arm": r.choice(ARMS, size),
            "sex": r.choice(["F", "M"], size),
            "site": r.choice(["A", "B", "C"], size),
            "grade": r.integers(1, 4, size),
            "base": r.normal(80, 9, size).round(1),
            "chg": r.normal(0, 8, size).round(2),
            "resp": r.choice(["Y", "N"], size),
        }
    )


def of(data: pd.DataFrame, **words: Any) -> Any:
    levels = {"arm": [a for a in ARMS if (data["arm"] == a).any()], "grade": [1, 2, 3]}
    return ts.subject_data(data, **{"id": "id", "by": "arm", "levels": levels, **words})


def two_arms(**words: Any) -> pd.DataFrame:
    data = trial(**words)
    return data[data["arm"] != "Low"].reset_index(drop=True)


def values(table: Any, name: str = "p-value") -> pd.DataFrame:
    found = table.numbers
    return found[found["kind"] == name].reset_index(drop=True)


def notes(table: Any) -> list[str]:
    return list(only_page(table).notes)


# ---- one test for a row, whatever the page and the order of the parts


@pytest.mark.parametrize("counts_first", [True, False])
def test_the_ranks_test_the_numbers_of_the_table_on_every_page(
    counts_first: bool,
) -> None:
    data = trial()
    table = of(data).table(pages="sex")
    steps = [table.add_count("grade"), table.add_summary("chg", stats="median")]
    table = ts.concat(steps if counts_first else steps[::-1])
    found = values(table.add_comparison("p-value", tests="wilcoxon"))
    for sex in "FM":
        own = data[data["sex"] == sex]
        p = {
            "grade": stats.chi2_contingency(
                pd.crosstab(own["grade"], own["arm"]), correction=False
            ).pvalue,
            "chg": stats.kruskal(*[own[own["arm"] == a]["chg"] for a in ARMS]).pvalue,
        }
        for name, want in p.items():
            at = (found["page"] == f"sex: {sex}") & (found["column"] == name)
            assert found[at]["value"].item() == pytest.approx(want), (sex, name)


# ---- the p-value and the interval come from the same model


def test_one_subject_is_enough_for_the_p_value_of_the_model() -> None:
    r = np.random.default_rng(3)
    data = pd.DataFrame(
        {
            "id": range(26),
            "arm": ["Placebo"] * 15 + ["High"] * 10 + ["Low"],
            "base": r.normal(80, 10, 26).round(1),
        }
    )
    change = 0.3 * (data["base"] - 80) + (data["arm"] == "High") * 6
    data["chg"] = (change + r.normal(0, 7, 26)).round(2)
    table = of(data).table().add_summary("chg", stats="mean")
    table = table.add_comparison(
        "difference (ci)", "p-value", reference="Placebo", covariates="base"
    )
    model = smf.ols("chg ~ C(arm, Treatment('Placebo')) + base", data).fit()
    cells = row(only_page(table), "chg")[3:]
    for arm, effect, p in (("Low", *cells[:2]), ("High", *cells[2:])):
        name = f"C(arm, Treatment('Placebo'))[T.{arm}]"
        low, high = model.conf_int().loc[name]
        assert effect == f"{model.params[name]:.2f} ({low:.2f}, {high:.2f})"
        assert p == f"{model.pvalues[name]:.3f}"
    assert cells[1] == "0.379"


def test_one_subject_is_enough_for_the_p_value_inside_strata() -> None:
    """The strata stand in a linear model, and the interval comes from it too."""
    data = trial(40)
    first = data["id"] == data[data["arm"] == "Low"]["id"].iloc[0]
    data = data[(data["arm"] != "Low") | first]
    table = of(data).table().add_summary("chg", stats="mean")
    table = table.add_comparison("p-value", reference="Placebo", strata="sex")
    model = smf.ols("chg ~ C(arm, Treatment('Placebo')) + sex", data).fit()
    p = model.pvalues["C(arm, Treatment('Placebo'))[T.Low]"]
    assert row(only_page(table), "chg")[3] == f"{p:.3f}"


# ---- a model that a page or a section is too small for


def test_a_section_that_is_too_small_for_the_model_prints_ne() -> None:
    """In site C nobody has a value of base."""
    data = trial()
    data.loc[data["site"] == "C", "base"] = np.nan
    for words in ({"row_groups": "site"}, {"pages": "site"}):
        table = of(data).table(**words).add_summary("chg", stats="mean")
        table = table.add_comparison(
            "difference (ci)", "p-value", reference="Placebo", covariates="base"
        )
        found = [c[3:] for page in table.pages for c in rows(page, "chg")]
        assert found[2] == ["NE"] * 4
        assert all("NE" not in cells for cells in found[:2])


def test_a_model_that_works_on_no_page_stops() -> None:
    """The only subjects with a value of base have no change."""
    data = trial()
    data.loc[data["id"] % 2 == 0, "base"] = np.nan
    data.loc[data["id"] % 2 == 1, "chg"] = np.nan
    for words in ({"pages": "sex"}, {}):
        table = of(data).table(**words).add_summary("chg", stats="mean")
        for what in ("difference (ci)", "p-value", "adjusted mean"):
            made = table.add_comparison(what, reference="Placebo", covariates="base")
            stops(lambda made=made: made, "chg", "base", "covariates=")


# ---- wrong words stop, and the message says what to write


def test_one_name_in_a_list_is_the_name() -> None:
    table = of(trial()).table().add_summary("chg", stats="mean")
    one = table.add_comparison("difference (ci)", "p-value", reference=["Placebo"])
    text = table.add_comparison("difference (ci)", "p-value", reference="Placebo")
    assert str(one) == str(text)


@pytest.mark.parametrize(
    ("said", "word"),
    [
        ({"reference": ["Placebo", 3]}, "reference="),
        ({"reference": []}, "reference="),
        ({"reference": {"arm": "Placebo"}}, "reference="),
        ({"reference": 3}, "reference="),
        ({"groups": 3}, "groups="),
        ({"groups": {"arm": "High"}}, "groups="),
        ({"groups": [["High"]]}, "groups="),
    ],
)
def test_a_wrong_treatment_stops_and_names_the_argument(
    said: dict[str, Any], word: str
) -> None:
    table = of(trial()).table().add_summary("chg", stats="mean")
    with pytest.raises(InputError, match=rf"^add_comparison\(\): {word}"):
        table.add_comparison("p-value", **said)


def test_each_stops_where_it_can_do_nothing() -> None:
    table = of(trial()).table().add_summary("chg", stats="mean")
    for each in ("row", "variable"):
        made = table.add_comparison("p-value", each=each)
        stops(lambda made=made: made, "each=", r"add_count\(", "Leave each= out")
    assert "NE" not in str(table.add_count("sex").add_comparison("p-value", each="row"))


# ---- one p-value for a variable, inside the subjects


def answers(*pairs: tuple[str, str]) -> pd.DataFrame:
    """The answer with Placebo and with Drug, one pair for each subject."""
    return pd.DataFrame(
        [
            (f"S{i}", arm, one)
            for i, pair in enumerate(pairs)
            for arm, one in zip(("Placebo", "Drug"), pair, strict=True)
        ],
        columns=["id", "arm", "resp"],
    )


def crossover(data: pd.DataFrame, **words: Any) -> Any:
    arms = [a for a in ("Placebo", "Drug", "Other") if (data["arm"] == a).any()]
    people = ts.subject_data(
        data, id="id", by="arm", crossover=True, levels={"arm": arms}
    )
    return people.table(**words)


def test_one_p_value_for_a_variable_with_two_values_inside_the_subjects() -> None:
    """7 subjects changed from N to Y, and 2 from Y to N."""
    pairs = [("N", "Y")] * 7 + [("Y", "N")] * 2 + [("Y", "Y")] * 3
    table = crossover(answers(*pairs)).add_count("resp")
    page = only_page(
        table.add_comparison(
            "p-value", reference="Placebo", tests="mcnemar", each="variable"
        )
    )
    p = stats.chi2.sf((7 - 2) ** 2 / (7 + 2), 1)
    assert row(page, "resp")[-1] == f"{p:.3f}"
    assert [row(page, x)[-1] for x in "NY"] == ["", ""]
    assert "p-value: McNemar test." in page.notes


def test_more_values_inside_the_subjects_have_the_test_of_bowker() -> None:
    pairs = [("A", "B")] * 6 + [("B", "A")] * 1 + [("A", "C")] * 5 + [("C", "A")] * 2
    pairs += [("B", "C")] * 4 + [("C", "B")] * 3 + [("C", "C")] * 2
    table = crossover(answers(*pairs)).add_count("resp")
    page = only_page(
        table.add_comparison(
            "p-value", reference="Placebo", tests="mcnemar", each="variable"
        )
    )
    p = stats.chi2.sf(5**2 / 7 + 3**2 / 7 + 1 / 7, 3)
    assert row(page, "resp")[-1] == f"{p:.3f}"
    assert "owker" in " ".join(page.notes)


# ---- the interaction p-value says what it holds


def sites(*rows: tuple[str, str, int, int]) -> pd.DataFrame:
    """``("A", "Placebo", 30, 12)``: 12 of 30 answered."""
    found = [
        (site, arm, "Y" if i < hits else "N")
        for site, arm, size, hits in rows
        for i in range(size)
    ]
    data = pd.DataFrame(found, columns=["site", "arm", "resp"])
    return data.replace({"arm": {"Drug": "High"}}).reset_index(names="id")


FOUR_SITES = sites(
    ("A", "Placebo", 30, 12), ("A", "Drug", 30, 15), ("B", "Placebo", 30, 9),
    ("B", "Drug", 30, 18), ("C", "Placebo", 30, 0), ("C", "Drug", 30, 17),
    ("D", "Placebo", 30, 10),
)  # fmt: skip


def spread(effects: list[float], variances: list[float]) -> float:
    """The p-value of Cochran's Q."""
    e, w = np.array(effects), 1 / np.array(variances)
    q = (w * (e - (w * e).sum() / w.sum()) ** 2).sum()
    return float(stats.chi2.sf(q, len(e) - 1))


def interaction(what: str, data: pd.DataFrame = FOUR_SITES, **said: Any) -> Any:
    table = of(data).table(subgroups="site").add_count("resp", where={"resp": "Y"})
    return only_page(
        table.add_comparison(what, "interaction p-value", reference="Placebo", **said)
    )


def test_subgroups_outside_the_interaction_test_are_named_with_the_reason() -> None:
    page = interaction("risk ratio (ci)")
    p = spread(
        [np.log((15 / 30) / (12 / 30)), np.log((18 / 30) / (9 / 30))],
        [1 / 15 + 1 / 12 - 2 / 30, 1 / 18 + 1 / 9 - 2 / 30],
    )
    assert row(page, "site")[-1] == f"{p:.3f}" == "0.272"
    assert (
        "Excluded from the interaction test: site C (0 with Placebo, so there is no "
        "ratio) and site D (no subjects with High)."
    ) in page.notes


def test_a_difference_keeps_the_subgroup_with_a_count_of_0() -> None:
    page = interaction("difference (ci)")
    pairs = [(12, 15), (9, 18), (0, 17)]
    p = spread(
        [(b - a) / 30 for a, b in pairs],
        [(a * (30 - a) + b * (30 - b)) / 30**3 for a, b in pairs],
    )
    assert row(page, "site")[-1] == f"{p:.3f}" == "0.009"
    note = "Excluded from the interaction test: site D (no subjects with High)."
    assert note in page.notes


def test_a_subgroup_without_spread_is_named() -> None:
    data = sites(
        ("A", "Placebo", 30, 12), ("A", "Drug", 30, 15), ("B", "Placebo", 30, 9),
        ("B", "Drug", 30, 18), ("C", "Placebo", 9, 0), ("C", "Drug", 8, 8),
    )  # fmt: skip
    said = " ".join(interaction("difference (ci)", data).notes)
    assert "site C (0% or 100% in both treatments, so there is no error)" in said


def test_a_model_names_the_subgroups_that_it_cannot_use_and_its_covariates() -> None:
    """Site C has no subject with High, and site D no value of base."""
    data = two_arms(size=400)
    data = data[(data["site"] != "C") | (data["arm"] != "High")]
    last = data.index[-40:]
    data.loc[last, "site"], data.loc[last, "base"] = "D", np.nan
    table = of(data).table(subgroups="site").add_summary("chg", stats="mean")
    page = only_page(
        table.add_comparison(
            "difference (ci)",
            "interaction p-value",
            reference="Placebo",
            covariates="base",
        )
    )
    data["both"] = ((data["site"] == "B") & (data["arm"] == "High")).astype(int)
    p = smf.ols("chg ~ arm + site + both + base", data.dropna()).fit().pvalues["both"]
    assert row(page, "site")[-1] == f"{p:.3f}"
    test = "F test, type 3, linear model, adjusted for base."
    assert f"Interaction p-value: {test}" in page.notes
    assert (
        "Excluded from the interaction test: site C (no subjects with High) and site D "
        "(no subjects with all values of the model)."
    ) in page.notes


def test_two_kinds_of_subgroups_have_a_note_each() -> None:
    """Inside the interaction with sex, sex is no covariate but a part of the test."""
    table = of(two_arms()).table(subgroups=["sex", "site"])
    table = table.add_summary("chg", stats="mean").add_comparison(
        "difference (ci)", "interaction p-value", reference="Placebo",
        covariates=["sex", "base"],
    )  # fmt: skip
    said = " ".join(notes(table))
    test = "F test, type 3, linear model, adjusted for"
    assert f"Interaction p-value, sex: {test} base." in said
    assert f"Interaction p-value, site: {test} sex and base." in said


def test_medians_have_no_interaction_test_and_the_message_offers_the_mean() -> None:
    table = of(trial()).table(subgroups="sex").add_summary("chg", stats="median")
    made = table.add_comparison(
        "difference (ci)", "interaction p-value", reference="Placebo"
    )
    stops(
        lambda: made, "interaction p-value", "median", "chg",
        r'\.add_summary\("chg", stats="mean"\)',
    )  # fmt: skip


# ---- a mean and a percentage in one table with covariates


def test_each_effect_stands_in_the_rows_that_can_have_it() -> None:
    data = two_arms()
    table = of(data).table().add_summary("chg", stats="mean")
    table = table.add_count("resp", where={"resp": "Y"})
    page = only_page(
        table.add_comparison(
            "difference (ci)", "odds ratio (ci)", "p-value", reference="Placebo",
            covariates="base",
        )
    )  # fmt: skip
    treated = (data["arm"] == "High").astype(float)
    x = sm.add_constant(pd.DataFrame({"arm": treated, "base": data["base"]}))
    means = sm.OLS(data["chg"], x).fit()
    odds = sm.Logit((data["resp"] == "Y").astype(float), x).fit(disp=0)
    low, high = means.conf_int().loc["arm"]
    assert row(page, "chg")[2:] == [
        f"{means.params['arm']:.2f} ({low:.2f}, {high:.2f})", "",
        f"{means.pvalues['arm']:.3f}",
    ]  # fmt: skip
    low, high = np.exp(odds.conf_int().loc["arm"])
    assert row(page, "Y")[2:] == [
        "", f"{np.exp(odds.params['arm']):.2f} ({low:.2f}, {high:.2f})",
        f"{odds.pvalues['arm']:.3f}",
    ]  # fmt: skip


def test_a_row_without_any_comparison_is_named() -> None:
    table = of(two_arms()).table().add_summary("chg", stats="mean")
    table = table.add_count("resp", where={"resp": "Y"})
    said = {"reference": "Placebo", "covariates": "base"}
    found = table.add_comparison("difference (ci)", **said)
    assert (
        "resp: not compared. With covariates a percentage has an odds ratio only."
    ) in notes(found)
    both = table.add_comparison("difference (ci)", "p-value", **said)
    assert not any("not compared" in note for note in notes(both))


def test_a_row_with_only_a_number_has_no_note_on_percentages() -> None:
    table = of(two_arms()).table().add_summary("chg", stats="mean")
    table = table.add_count("resp", where={"resp": "Y"}, stats="n")
    found = table.add_comparison(
        "difference (ci)", reference="Placebo", covariates="base"
    )
    assert not any("not compared" in note for note in notes(found))


def test_only_percentages_with_a_difference_and_covariates_stop() -> None:
    table = of(two_arms()).table().add_count("resp", where={"resp": "Y"})
    for what in ("difference (ci)", "risk ratio (ci)"):
        made = table.add_comparison(what, reference="Placebo", covariates="base")
        stops(lambda made=made: made, "covariates=", '"odds ratio \\(ci\\)"', "strata=")


# ---- messages with the line to write


def test_a_test_of_ranks_for_terms_names_a_test_that_fits() -> None:
    data = trial()
    terms = ["Rash", "Headache", "Nausea"] * 30
    events = pd.DataFrame({"id": range(90), "term": terms})
    table = of(data).table(events).add_count("term")
    made = table.add_comparison("p-value", reference="Placebo", tests="wilcoxon")
    stops(lambda: made, "ranks the categories of term", 'write tests="chi-square"')
    named = table.add_comparison(
        "p-value", reference="Placebo", tests={"Rash": "wilcoxon"}
    )
    stops(lambda: named, "'wilcoxon' does not fit Rash", "'fisher'")


@pytest.mark.parametrize("word", ["strata", "covariates"])
def test_a_column_without_values_stops_and_is_named(word: str) -> None:
    data = two_arms().assign(empty=np.nan)
    table = of(data).table().add_count("resp", where={"resp": "Y"})
    with pytest.raises(InputError, match=f"{word}=: empty has no values. Leave it out"):
        table.add_comparison("p-value", reference="Placebo", **{word: "empty"})


def test_strata_that_nobody_on_a_page_has_print_ne() -> None:
    data = two_arms()
    data["group"] = np.where(data["site"] == "C", None, data["sex"])
    table = of(data).table(pages="site").add_count("resp", where={"resp": "Y"})
    table = table.add_comparison(
        "odds ratio (ci)", "p-value", reference="Placebo", strata="group"
    )
    found = [row(page, "Y")[2:] for page in table.pages]
    assert found[2] == ["NE", "NE"] and "NE" not in found[0] + found[1]


def test_a_trend_test_of_more_than_yes_or_no_names_the_column() -> None:
    table = of(trial()).table().add_count("grade")
    table = table.add_count("resp", where={"resp": "Y"})
    made = table.add_comparison("p-value", tests="trend")
    line = 'tests={"grade": "row means"}'
    stops(lambda: made, "yes or no", "grade has 3 values", line)
    right = table.add_comparison("p-value", tests={"grade": "row means"})
    assert any("ow means" in note for note in notes(right))


def test_a_standardized_difference_with_covariates_says_what_to_write() -> None:
    table = of(two_arms()).table().add_summary("chg", stats="mean")
    said = {"reference": "Placebo", "covariates": "base"}
    made = table.add_comparison("standardized difference", **said)
    stops(lambda: made, "standardized difference", "covariates=", r"\.add_comparison\(")


# ---- a statistic below another one is the same measure


def test_a_confidence_interval_below_a_percentage_is_not_compared_again() -> None:
    table = of(two_arms()).table()
    table = table.add_count("sex", stats=["n (%)", "percent ci"])
    table = table.add_count(rows="Yes", where={"resp": "Y"}, stats=["n (%)", "ci"])
    table = table.add_summary("chg", stats=["mean", "ci"])
    page = only_page(
        table.add_comparison(
            "difference (ci)", "p-value", reference="Placebo", each="row"
        )
    )
    assert [own[2:] for own in rows(page, "95% CI")] == [["", ""]] * 4
    assert all(all(own[2:]) for own in rows(page, "n (%)"))
    assert all(row(page, "Mean")[2:])


# ---- the cap of a wide interval is for ratios


def test_a_difference_of_rates_prints_the_real_limits() -> None:
    people = pd.DataFrame(
        {"id": [*"abcd"], "arm": ["Placebo"] * 2 + ["High"] * 2, "days": [4, 5, 2, 4]}
    )
    events = pd.DataFrame({"id": [*"aab", *"cccccddddddd"], "term": "Fall"})
    table = of(people).table(events).add_rate(
        "term", count="events", time="days", time_unit="days", per="1000 days",
        stats="rate",
    )  # fmt: skip
    made = table.add_comparison("rate difference (ci)", reference="Placebo")
    shown = row(only_page(made), "Fall")[2]
    assert shown.startswith("1666.67 (") and ">" not in shown  # 12 / 6 - 3 / 9
    wide = table.add_comparison("rate ratio (ci)", reference="Placebo")
    assert row(only_page(wide), "Fall")[2].startswith("6.00 (")


# ---- a number that can be a class


def test_a_covariate_with_few_whole_numbers_is_named_in_a_note() -> None:
    data = two_arms()
    data["place"] = data["site"].map({"A": 701, "B": 702, "C": 703})
    said = {"reference": "Placebo", "covariates": ["base", "place"]}
    table = of(data).table().add_summary("chg", stats="mean")
    found = [n for n in notes(table.add_comparison("p-value", **said)) if "number" in n]
    assert found == ["place is used as a number. For classes name it in levels=."]
    named = of(data, levels={"arm": ["Placebo", "High"], "place": [701, 702, 703]})
    table = named.table().add_summary("chg", stats="mean")
    assert "number" not in " ".join(notes(table.add_comparison("p-value", **said)))


# ---- the note of a Cox model


def test_the_note_of_a_cox_model_with_covariates_names_ties_and_interval() -> None:
    data = two_arms().assign(
        time=lambda d: d["base"].rank(), event=lambda d: d["resp"].eq("Y").astype(int)
    )
    table = (
        of(data).table().add_survival(time="time", event={"event": 1}, time_unit="days")
    )
    said = {"reference": "Placebo", "covariates": "chg"}
    text = "Hazard ratio: Cox model with chg, Efron method for ties, "
    made = table.add_comparison("hazard ratio (ci)", **said)
    assert text + "Wald interval." in notes(made)
    made = table.add_comparison("hazard ratio (ci)", strata="sex", **said)
    assert text + "stratified by sex, Wald interval." in notes(made)


# ---- .explain() of a comparison


def test_explain_names_the_row_of_a_comparison() -> None:
    table = of(two_arms()).table().add_count("grade").add_summary("chg", stats="mean")
    table = table.add_count(rows="Yes", where={"resp": "Y"})
    table = table.add_comparison("difference (ci)", reference="Placebo")
    for name, said in {"2": "grade: 2", "chg": "chg", "Yes": "Yes"}.items():
        text = table.explain(name, "High minus Placebo").text
        assert f"Compares High with Placebo: {said}." in text, text


def test_explain_takes_the_words_of_the_printed_heading() -> None:
    table = of(two_arms()).table().add_count("resp", where={"resp": "Y"})
    table = table.add_comparison("risk ratio (ci)", "p-value", reference="Placebo")
    found = table.explain("Y", "High against Placebo > risk ratio (ci)").text
    for name in ("Risk ratio High / Placebo (95% CI)", "Risk ratio High / Placebo"):
        assert table.explain("Y", name).text == found
    stops(lambda: table.explain("Y", "Risk ratio"), "no column 'Risk ratio'")
    three = of(trial()).table().add_count("resp", where={"resp": "Y"})
    three = three.add_comparison("difference (ci)", "p-value", reference="Placebo")
    low = three.explain("Y", "Low against Placebo > p-value").text
    assert "Compares Low with Placebo" in low
    stops(lambda: three.explain("Y", "p-value"), "several columns 'p-value'")


# ---- rates


def events_of(*counts: tuple[str, int, int]) -> Any:
    """Falls in four subjects of each treatment: treatment, events, days of each."""
    arms = [arm for arm, _, _ in counts]
    people = pd.DataFrame(
        [(f"{arm}{i}", arm, days) for arm, _, days in counts for i in range(4)],
        columns=["id", "arm", "days"],
    )
    falls = [f"{arm}{i % 4}" for arm, events, _ in counts for i in range(events)]
    data = ts.subject_data(people, id="id", by="arm", levels={"arm": arms})
    return data.table(pd.DataFrame({"id": falls, "term": "Fall"})).add_rate(
        "term", count="events", time="days", time_unit="days", per="100 days",
        stats="rate",
    )  # fmt: skip


def test_the_note_of_an_exact_test_of_rates_says_how_the_tails_are_counted() -> None:
    table = events_of(("Placebo", 3, 100), ("High", 12, 50))
    table = table.add_comparison("p-value", reference="Placebo")
    # High has 200 of the 600 days, so a third of the 15 events are expected there.
    want = 2 * stats.binom.sf(11, 15, 200 / 600)
    assert values(table)["value"].item() == pytest.approx(want)
    text = "p-value: exact Poisson test, twice the smaller tail."
    assert text in notes(table)


def test_a_treatment_without_events_is_named() -> None:
    table = events_of(("Placebo", 0, 100), ("High", 12, 50))
    table = table.add_comparison("rate ratio (exact ci)", reference="Placebo")
    said = " ".join(notes(table))
    assert "term, Fall: no events with Placebo." in said and "group" not in said


# ---- several columns of one measure


def t_limits(data: pd.DataFrame, level: float) -> str:
    high, low = (data[data["arm"] == a]["chg"] for a in ("High", "Placebo"))
    found = stats.ttest_ind(high, low, equal_var=False).confidence_interval(level)
    return f"({found.low:.2f}, {found.high:.2f})"


def test_each_column_has_the_interval_of_its_heading() -> None:
    data = two_arms()
    table = of(data).table().add_summary("chg", stats="mean")
    want = [t_limits(data, level) for level in (0.90, 0.95, 0.99)]
    words = ["difference (90% ci)", "difference (ci)", "difference (99% ci)"]
    beside = table.add_comparison(*words, reference="Placebo")
    behind = table
    for word in words:
        behind = behind.add_comparison(word, reference="Placebo")
    for made, before in ((beside, "Difference "), (behind, "")):
        cells = row(only_page(made), "chg")[2:]
        assert [one[one.index("(") :] for one in cells] == want
        text = made.explain("chg", f"{before}High minus Placebo (99% CI)").text
        assert want[2] in text


def test_two_methods_of_a_percentage_have_two_intervals() -> None:
    data = two_arms()
    table = of(data).table().add_count("resp", where={"resp": "Y"})
    made = table.add_comparison(
        "difference (90% wald ci)", "difference (95% newcombe ci)", reference="Placebo"
    )
    wald, newcombe = row(only_page(made), "Y")[2:]
    n, x = data["arm"].value_counts(), data[data["resp"] == "Y"]["arm"].value_counts()
    said = (x["High"], n["High"], x["Placebo"], n["Placebo"])
    for cell, method, alpha in ((wald, "wald", 0.1), (newcombe, "newcomb", 0.05)):
        low, high = confint_proportions_2indep(*said, method=method, alpha=alpha)
        assert cell.endswith(f"({100 * low:.1f}, {100 * high:.1f})")


# ---- the method of a standard error, and of an exact test by likelihood


def test_a_standard_error_names_how_it_is_made() -> None:
    table = of(two_arms()).table().add_summary("chg", stats="mean")
    table = table.add_count("resp", where={"resp": "Y"})
    found = notes(table.add_comparison("difference (se)", reference="Placebo"))
    assert found == [
        "Difference in means: standard error with unequal variances.",
        "Difference in proportions (percentage points): unpooled standard error.",
    ]


def test_an_exact_interval_by_likelihood_has_the_p_value_of_poisson_test() -> None:
    table = events_of(("Placebo", 3, 100), ("High", 12, 50))
    made = table.add_comparison(
        "rate ratio (exact by likelihood ci)", "p-value", reference="Placebo"
    )
    # All results of 15 events that are not more likely than 12 with High.
    each = stats.binom.pmf(np.arange(16), 15, 200 / 600)
    want = each[each <= each[12] * (1 + 1e-9)].sum()
    assert values(made)["value"].item() == pytest.approx(want)
    assert "p-value: exact Poisson test by likelihood." in notes(made)


# ---- messages about columns and tests


def test_explain_names_the_row_that_holds_the_p_value() -> None:
    table = of(two_arms()).table().add_count("sex").add_comparison("p-value")
    stops(lambda: table.explain("F", "p-value"), "'F' has no value", "'sex'")


def test_a_test_of_another_kind_of_row_says_what_it_needs() -> None:
    table = of(two_arms()).table().add_count("resp", where={"resp": "Y"})
    made = table.add_comparison("p-value", tests="log-rank")
    stops(lambda: made, "'log-rank' fits no row", r"\.add_survival\(\)")
    made = table.add_comparison("p-value", tests="t test")
    stops(lambda: made, "'t test' fits no row", r"\.add_summary\(\)")


# ---- notes that say what they are about


def test_the_note_of_a_test_names_the_term_of_tests() -> None:
    data = two_arms()
    terms = ["Rash", "Headache", "Nausea"] * 40
    events = pd.DataFrame({"id": data["id"][:120].to_numpy(), "term": terms})
    table = of(data).table(events).add_count("term")
    found = notes(
        table.add_comparison("p-value", reference="Placebo", tests={"Rash": "fisher"})
    )
    assert "p-value: Fisher exact test for Rash." in found
    assert "p-value: chi-square test for the other rows of term." in found


def test_a_missing_value_is_not_a_missing_treatment() -> None:
    first = [5, 6, 7, 5, 6, 8, 7, 6, None, None]
    second = [6, 8, 7, 7, 6, 9, 9, 6, 7, 8]
    data = pd.DataFrame(
        {
            "id": [*range(10), *range(10), 10], "value": [*first, *second, 4],
            "arm": ["Placebo"] * 10 + ["Drug"] * 11,
        }
    )  # fmt: skip
    table = crossover(data).add_summary("value", stats="mean")
    found = notes(
        table.add_comparison(
            "difference (ci)", reference="Placebo", tests="paired t test"
        )
    )
    assert (
        "Excluded from the comparison: 2 subjects without a value in one of the two "
        "treatments and 1 subject with one of the two treatments only."
    ) in found


def test_excluded_subjects_name_the_row_and_the_treatments() -> None:
    ids = {"Placebo": range(12), "Drug": range(10), "Other": range(7)}
    data = pd.DataFrame([(i, arm) for arm, own in ids.items() for i in own],
                        columns=["id", "arm"])  # fmt: skip
    r = np.random.default_rng(4)
    data["one"], data["two"] = r.normal(size=(2, len(data))).round(2)
    table = crossover(data).add_summary("one", "two", stats="mean")
    found = notes(
        table.add_comparison(
            "difference (ci)", reference="Placebo", tests="paired t test"
        )
    )
    end = "with one of the two treatments only."
    assert [one for one in found if one.startswith("Excluded")] == [
        f"Excluded from the comparison (Drug with Placebo): 2 subjects {end}",
        f"Excluded from the comparison (Other with Placebo): 5 subjects {end}",
    ]
    data.loc[data["id"].eq(0) & data["arm"].eq("Drug"), "one"] = np.nan
    table = crossover(data).add_summary("one", "two", stats="mean")
    found = notes(
        table.add_comparison(
            "difference (ci)", reference="Placebo", tests="paired t test"
        )
    )
    lost = "1 subject without a value in one of the two treatments and"
    assert [one for one in found if one.startswith("Excluded")] == [
        "Excluded from the comparison (one, Drug with Placebo): "
        f"{lost} 2 subjects {end}",
        f"Excluded from the comparison (Other with Placebo): 5 subjects {end}",
        f"Excluded from the comparison (two, Drug with Placebo): 2 subjects {end}",
    ]


def test_notes_tell_all_subjects_from_the_subgroups() -> None:
    data = two_arms()
    data.loc[:4, "base"] = np.nan
    table = of(data).table(subgroups="sex").add_summary("chg", stats="mean")
    found = notes(
        table.add_comparison(
            "difference (ci)",
            "p-value",
            reference="Placebo",
            covariates=["base", "sex"],
        )
    )
    way = "analysis of covariance"
    assert f"p-value, all subjects: {way}, adjusted for base and sex." in found
    assert f"p-value, subgroups of sex: {way}, adjusted for base." in found
    assert f"Difference in means, all subjects: {way} with base and sex." in found
    assert f"Difference in means, subgroups of sex: {way} with base." in found
    lost = data[data["base"].isna()]["sex"].value_counts()
    what = "with missing values."
    assert f"Excluded from the model (all subjects): 5 subjects {what}" in found
    for sex in "FM":
        word = "subject" + "s" * int(lost[sex] > 1)
        note = f"Excluded from the model (sex: {sex}): {lost[sex]} {word} {what}"
        assert note in found


def test_two_intervals_of_one_measure_have_two_notes() -> None:
    table = of(two_arms()).table().add_count("resp", where={"resp": "Y"})
    found = notes(
        table.add_comparison(
            "difference (90% wald ci)",
            "difference (95% newcombe ci)",
            reference="Placebo",
        )
    )
    what = "Difference in proportions (percentage points)"
    assert found[:2] == [
        f"{what}, 90% CI: Wald interval.", f"{what}, 95% CI: Newcombe interval."
    ]  # fmt: skip


def test_a_p_value_alone_names_who_is_not_in_the_model() -> None:
    data = two_arms()
    data.loc[:4, "base"] = np.nan
    table = of(data).table().add_summary("chg", stats="mean")
    found = notes(
        table.add_comparison("p-value", reference="Placebo", covariates="base")
    )
    assert "Excluded from the model: 5 subjects with missing values." in found


def test_a_subgroup_without_an_answer_is_named_without_advice() -> None:
    data = trial().assign(time=lambda d: d["base"].rank(), event=1)
    data.loc[data["site"].eq("B") & data["arm"].eq("Placebo"), "event"] = 0
    table = (
        of(data)
        .table(subgroups="site")
        .add_survival(time="time", event={"event": 1}, time_unit="days", stats="events")
    )
    said = {"reference": "Placebo"}
    found = " ".join(notes(table.add_comparison("hazard ratio (ci)", **said)))
    assert "Hazard ratio not estimable: no events in Placebo (site: B)." in found
    made = table.add_comparison("hazard ratio (ci)", covariates="base", **said)
    found = " ".join(notes(made))
    assert "arm 'Placebo' has no events." in found and "(site: B)." in found
    assert "reference=" not in found


# ---- as fast as it was, with the same answer


def baseline_known(value: Any, change: Any, subject: Any) -> bool:
    """`is_change()` in plain words, for values with one decimal."""
    known = {(s, round(v, 1)) for s, v in zip(subject, value, strict=True) if v == v}
    both = [
        (s, v, c) for s, v, c in zip(subject, value, change, strict=True)
        if v == v and c == c and c != 0
    ]  # fmt: skip
    for start in (lambda v, c: v - c, lambda v, c: v / (1 + c / 100)):
        found = [(s, round(start(v, c), 1)) for s, v, c in both]
        hits = [one in known or found.count(one) > 1 for one in found]
        if len(both) > 1 and np.mean(hits) >= 0.8:
            return True
    return False


def test_a_change_is_recognized_as_before() -> None:
    r, said = np.random.default_rng(2), []
    for size in range(4, 64):
        subject = r.integers(0, max(1, size // 4), size)
        start = r.normal(80, 9, size).round(1)[subject]
        change = r.normal(0, 3, size).round(1)
        other = r.random(size) < r.choice([0, 0.18, 0.25, 1])
        value = np.where(other, r.normal(80, 9, size), start + change).round(1)
        value[0] = np.nan
        said += is_change(value[None], change, subject).tolist()
        assert said[-1] == baseline_known(value, change, subject), size
    assert 10 < sum(said) < 50


def test_subjects_without_a_stratum_are_excluded_for_all_treatments() -> None:
    data = trial()
    data.loc[:3, "sex"] = None
    table = of(data).table().add_count("resp", where={"resp": "Y"})
    table = table.add_count("grade")
    note = "Excluded from the comparison: 4 subjects with a missing stratum."
    for words in (["difference (ci)"], ["p-value"], ["difference (ci)", "p-value"]):
        made = table.add_comparison(*words, reference="Placebo", strata="sex")
        assert [one for one in notes(made) if "stratum" in one] == [note], words
    only = of(data).table(pages="site").add_count("resp", where={"resp": "Y"})
    only = only.add_comparison("p-value", strata="sex")
    lost = data[:4].groupby("site").size()
    for page, site in zip(only.pages, "ABC", strict=True):
        found = [one for one in page.notes if "stratum" in one]
        count = int(lost.get(site, 0))
        word = "subject" + "s" * (count > 1)
        assert found == [note.replace("4 subjects", f"{count} {word}")] * (count > 0)
