"""``.add_comparison()``: who is compared with whom, where it stands, and what stops.

The small numbers come from `table_data.py` and are calculated here a second time, with
scipy or on paper. `test_table_comparison_r.py` has the numbers of SAS and R.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from reference import LUNG, SEX, expected
from scipy import stats
from table_data import (
    EVENTS,
    SUBJECTS,
    VISITS,
    InputError,
    content,
    everything,
    heading,
    only_page,
    row,
    rows,
    safety,
    stops,
)

import tabsummary as ts
from tabsummary import _compare

DIFFERENCE = "Drug\nminus Placebo\n(95% CI)"
AGE = {"Placebo": [60, 65, 70, 81], "Drug": [62, 71, 68, 55, 74]}


def ages(**words: Any) -> Any:
    return safety().table(**words).add_summary("age", stats="mean")


def compared(table: Any, *what: str, **said: Any) -> Any:
    asked = what or ("difference (ci)", "p-value")
    return only_page(table.add_comparison(*asked, **{"reference": "Placebo", **said}))


def welch(first: list[float], other: list[float], level: float = 0.95) -> list[str]:
    """The two cells: ``-3.0 (-16.8, 10.8)`` and ``0.613``."""
    found = stats.ttest_ind(first, other, equal_var=False)
    low, high = found.confidence_interval(level)
    gap = np.mean(first) - np.mean(other)
    return [f"{gap:.1f} ({low:.1f}, {high:.1f})", f"{found.pvalue:.3f}"]


# ---- Drug minus Placebo


def test_the_difference_is_drug_minus_placebo() -> None:
    page = compared(ages())
    assert row(page, "age")[2:] == welch(AGE["Drug"], AGE["Placebo"])
    assert page.columns[2] == (DIFFERENCE,)


def test_the_order_of_the_treatments_does_not_change_the_sign() -> None:
    turned = safety(levels={"arm": ["Drug", "Placebo"]}).table()
    page = compared(turned.add_summary("age", stats="mean"))
    assert row(page, "age")[2:] == welch(AGE["Drug"], AGE["Placebo"])
    page = compared(ages(), reference="Drug")
    assert row(page, "age")[2:] == welch(AGE["Placebo"], AGE["Drug"])
    assert page.columns[2] == ("Placebo\nminus Drug\n(95% CI)",)


@pytest.mark.parametrize(
    "what", ["difference (ci)", "mean ratio", "standardized difference"]
)
def test_an_effect_without_to_stops_and_names_a_treatment(what: str) -> None:
    stops(
        lambda: ages().add_comparison(what), what.split(" (")[0], 'reference="Placebo"'
    )


def test_a_p_value_without_to_compares_all_treatments() -> None:
    page = only_page(three().add_comparison("p-value"))
    f = stats.f_oneway(*DOSES.values()).pvalue
    assert row(page, "value") == ["5.0", "7.0", "9.5", f"{f:.3f}"]
    assert "p-value: analysis of variance." in page.notes


DOSES = {"Placebo": [3.0, 4, 6, 7], "Low": [5.0, 6, 8, 9], "High": [7.0, 9, 10, 12]}


def three(stat: str = "mean", **words: Any) -> Any:
    data = pd.DataFrame(
        [(arm, v) for arm, own in DOSES.items() for v in own], columns=["arm", "value"]
    ).reset_index(names="id")
    table = ts.table(data, id="id", columns="arm", levels={"arm": [*DOSES]}, **words)
    return table.add_summary("value", stats=stat)


# ---- one fixed test for each kind of row, named below the table


def test_each_kind_of_row_has_its_test_and_the_notes_name_it() -> None:
    table = safety().table().add_summary("age", stats="mean")
    page = compared(table.add_summary("weight", stats="median").add_count("sex"))
    notes = " ".join(page.notes)
    assert "p-value: Welch t test for age." in notes
    assert "p-value: Wilcoxon rank sum test for weight." in notes
    assert "p-value: chi-square test for sex." in notes
    p = stats.chi2_contingency([[2, 2], [3, 2]], correction=False).pvalue
    assert row(page, "sex")[-1] == f"{p:.3f}"


def test_a_median_has_the_difference_of_hodges_and_lehmann() -> None:
    page = compared(safety().table().add_summary("age", stats="median"))
    gaps = [a - b for a in AGE["Drug"] for b in AGE["Placebo"]]
    assert row(page, "age")[2].startswith(f"{np.median(gaps):.1f} (")
    assert "Hodges-Lehmann" in " ".join(page.notes)


def test_another_test_for_one_kind_of_row_or_one_column() -> None:
    table = ages().add_count("sex")
    page = compared(table, "p-value", tests="fisher")
    assert stats.fisher_exact([[2, 2], [3, 2]]).pvalue == pytest.approx(1)
    assert row(page, "sex")[-1] == ">0.999"
    assert "p-value: Welch t test for age." in page.notes
    ranks = compared(table, "p-value", tests={"age": "wilcoxon"})
    assert "p-value: Wilcoxon rank sum test for age." in ranks.notes
    assert "p-value: chi-square test for sex." in ranks.notes


def test_a_function_is_a_test() -> None:
    def levene(groups: Any) -> float:
        return float(stats.levene(*groups).pvalue)

    page = compared(ages(), "p-value", tests={"age": levene})
    want = stats.levene(AGE["Drug"], AGE["Placebo"]).pvalue
    assert row(page, "age")[-1] == f"{want:.3f}"
    assert "p-value: levene." in page.notes


# ---- zero in Placebo


@pytest.mark.parametrize("what", ["risk ratio (ci)", "odds ratio (ci)"])
def test_zero_in_placebo_has_no_ratio(what: str) -> None:
    """Itching: 2 of 4 against 0 of 5. With a hidden 0.5 there would be a number."""
    table = safety().table(EVENTS).add_count("term")
    page = compared(table, what, reference="Drug")
    assert row(page, "Itching")[2] == "NE"
    assert "Use method" not in everything(page)


# ---- a p-value for the variable, or for each row


def test_a_subject_variable_has_one_p_value_and_each_term_its_own() -> None:
    page = compared(safety().table().add_count("sex"))
    assert row(page, "sex")[-1] != ""
    assert [row(page, x)[-1] for x in "FM"] == ["", ""]
    page = compared(safety().table(EVENTS).add_count("term", inside="class"))
    p = stats.chi2_contingency([[2, 3], [1, 3]], correction=False).pvalue
    assert row(page, "Rash")[-1] == f"{p:.3f}"
    assert all(row(page, x)[-1] for x in ("Allergy", "Itching", "Headache"))


def test_each_row_and_each_variable_turn_it_round() -> None:
    page = compared(safety().table().add_count("sex"), each="row")
    p = stats.chi2_contingency([[2, 2], [3, 2]], correction=False).pvalue
    assert [row(page, x)[-1] for x in "FM"] == [f"{p:.3f}"] * 2
    assert not any(label.startswith("sex") for label, _ in page.rows)
    # One visit has one value of each subject.
    week = safety().table(VISITS, where={"param": "Weight", "visit": "Week 2"})
    page = compared(week.add_count("visit"), "p-value", each="row")
    assert row(page, "Week 2")[-1] != ""
    ae = safety().table(EVENTS).add_count("term")
    stops(
        lambda: ae.add_comparison("p-value", each="variable"),
        "term has several",
        "each=",
    )


def test_one_value_of_a_variable_is_compared_with_all_others() -> None:
    """A test of F alone would have nothing to compare."""
    table = safety().table().add_count("sex", where={"sex": "F"})
    page = compared(table, "p-value")
    p = stats.chi2_contingency([[2, 2], [3, 2]], correction=False).pvalue
    assert row(page, "F")[-1] == f"{p:.3f}"


# ---- inside each page, section and subgroup


WOMEN = welch([62, 71, 68], [60, 65])
MEN = welch([55, 74], [70, 81])


def test_each_section_has_its_own_comparison() -> None:
    page = compared(ages(row_groups="sex"))
    assert [cells[2:] for cells in rows(page, "age")] == [WOMEN, MEN]


def test_each_page_has_its_own_comparison() -> None:
    table = ages(pages="sex").add_comparison(
        "difference (ci)", "p-value", reference="Placebo"
    )
    assert [row(page, "age")[2:] for page in table.pages] == [WOMEN, MEN]


def test_each_subgroup_has_its_own_comparison() -> None:
    page = compared(ages(subgroups="sex"))
    everybody = welch(AGE["Drug"], AGE["Placebo"])
    assert [cells[2:] for cells in rows(page, "age")] == [everybody, WOMEN, MEN]


def test_a_subgroup_that_is_too_small_prints_ne() -> None:
    """Stage IV has three subjects with Drug and nobody with Placebo."""
    page = compared(ages(subgroups="stage"))
    assert rows(page, "age")[2][2:] == ["NE", "NE"]


def test_a_model_that_a_subgroup_is_too_small_for_prints_ne() -> None:
    page = compared(ages(subgroups="stage"), covariates="weight")
    assert rows(page, "age")[0][2:] == list(ancova("age", ["weight"], ["weight"]))
    assert rows(page, "age")[2][2:] == ["NE", "NE"]


def test_a_formula_that_stops_in_a_subgroup_does_not_stop_the_table(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """For all subjects the same message does stop it."""

    def broken(name: str, everywhere: bool = False) -> None:
        old = getattr(_compare, name)

        def new(first: Any, *said: Any) -> Any:
            ask = first if name == "_test" else said[0].ask  # the pair of an effect
            _, scope, _ = ask.about
            if scope or everywhere:
                raise InputError("Too few subjects.")
            return old(first, *said)

        monkeypatch.setattr(_compare, name, new)

    broken("_effect")
    broken("_test")
    page = compared(ages(subgroups="sex"))
    everybody = welch(AGE["Drug"], AGE["Placebo"])
    ne = ["NE", "NE"]
    assert [cells[2:] for cells in rows(page, "age")] == [everybody, ne, ne]
    broken("_test", everywhere=True)
    stops(lambda: ages(subgroups="sex").add_comparison("p-value"), "Too few")


def test_the_subgroup_is_no_covariate_inside_itself() -> None:
    """All women are women: nothing is left to adjust for, and the note says so."""
    page = compared(ages(subgroups="sex"), covariates="sex")
    everybody = list(ancova("age", ["sex"]))
    assert [cells[2:] for cells in rows(page, "age")] == [everybody, WOMEN, MEN]
    notes = " ".join(page.notes)
    assert "p-value, all subjects: analysis of covariance, adjusted for sex." in notes
    assert "p-value, subgroups of sex: Welch t test." in notes


def test_columns_inside_columns_are_compared_inside() -> None:
    page = compared(ages(columns=["sex", "arm"]))
    names = [heading(column) for column in page.columns]
    assert [name[0] for name in names] == ["F"] * 4 + ["M"] * 4
    cells = row(page, "age")
    assert (cells[2:4], cells[6:8]) == (WOMEN, MEN)


def test_sex_below_the_treatment() -> None:
    """Drug F against Placebo F: the comparisons stand behind the last treatment."""
    page = compared(ages(columns=["arm", "sex"]))
    assert row(page, "age")[4:] == WOMEN + MEN
    assert [heading(c)[0] for c in page.columns[4:]] == ["F", "F", "M", "M"]


# ---- a total and a class of classes


def test_a_total_takes_no_part() -> None:
    page = compared(ages(total="All"))
    assert row(page, "age")[:3] == ["69.0", "66.0", "67.3"]
    assert row(page, "age")[3:] == welch(AGE["Drug"], AGE["Placebo"])
    stops(
        lambda: ages(total="All").add_comparison("p-value", reference="All"),
        "takes no part",
    )


def test_a_column_that_holds_other_columns_takes_no_part() -> None:
    levels = {"arm": {"Placebo": "Placebo", "Drug": "Drug",
                      "Anybody": ["Placebo", "Drug"]}}  # fmt: skip
    table = safety(levels=levels).table().add_summary("age", stats="mean")
    page = compared(table)
    assert len(page.columns) == 5
    assert row(page, "age")[3:] == welch(AGE["Drug"], AGE["Placebo"])
    stops(
        lambda: table.add_comparison("p-value", reference="Placebo", groups="Anybody"),
        "groups=", "subjects of 'Placebo' too",
    )  # fmt: skip


def test_only_some_treatments() -> None:
    page = compared(three(), groups="High")
    assert len(page.columns) == 5
    assert row(page, "value")[3:] == welch(DOSES["High"], DOSES["Placebo"])
    page = only_page(three().add_comparison("p-value", groups=["Low", "High"]))
    assert row(page, "value")[3:] == welch(DOSES["Low"], DOSES["High"])[1:]


# ---- the interval stands in the word


def test_the_level_and_the_method_of_the_interval_stand_in_the_word() -> None:
    table = safety().table().add_count(rows="Women", where={"sex": "F"})
    page = compared(table, "difference (90% wald ci)")
    a, b = 3 / 5, 2 / 4
    half = stats.norm.ppf(0.95) * np.sqrt(a * (1 - a) / 5 + b * (1 - b) / 4)
    low, high = 100 * (a - b - half), 100 * (a - b + half)
    assert row(page, "Women")[2] == f"10.0 ({low:.1f}, {high:.1f})"
    assert page.columns[2][-1].endswith("(90% CI)")
    assert "Wald interval" in " ".join(page.notes)


def test_the_usual_interval_is_named() -> None:
    table = safety().table().add_count(rows="Women", where={"sex": "F"})
    assert "Newcombe interval" in " ".join(compared(table).notes)


def test_one_variance_for_both_treatments() -> None:
    page = compared(ages(), "difference (90% pooled ci)")
    found = stats.ttest_ind(AGE["Drug"], AGE["Placebo"]).confidence_interval(0.9)
    assert row(page, "age")[2] == f"-3.0 ({found[0]:.1f}, {found[1]:.1f})"


@pytest.mark.parametrize(
    ("word", "says"),
    [
        ("difference (newcomb ci)", "newcombe"),
        ("diffrence (ci)", "Did you mean 'difference'"),
        ("hazard (ci)", '"hazard ratio'),
        ("difference (ci, p)", '"p-value"'),
        ("difference at (ci)", "needs its time"),
        ("difference (200% ci)", "no level"),
        ("mean (ci)", "names no comparison"),
    ],
)
def test_a_wrong_word_shows_the_right_one(word: str, says: str) -> None:
    stops(lambda: ages().add_comparison(word, reference="Placebo"), says)


def test_a_method_that_fits_no_row_stops() -> None:
    stops(
        lambda: ages().add_comparison("difference (wald ci)", reference="Placebo"),
        "does not fit",
    )
    stops(lambda: ages().add_comparison("p-value", tests="fisher"), "fits no row")
    stops(lambda: ages().add_comparison("p-value", tests={"bmi": "anova"}), "bmi")


# ---- where the treatments stand


@pytest.mark.parametrize("word", ["pages", "row_groups", "subgroups"])
def test_the_treatment_must_stand_in_the_columns(word: str) -> None:
    table = safety().table(columns="sex", **{word: "arm"}).add_count("race")
    stops(
        lambda: table.add_comparison("p-value"),
        f"{word}=", "Move the treatment to the columns", 'columns="arm"',
    )  # fmt: skip


def test_a_table_without_treatments_stops() -> None:
    table = ts.table(SUBJECTS, id="id").add_summary("age")
    stops(lambda: table.add_comparison("p-value"), "no treatments", "columns=")
    stops(lambda: ages().add_comparison("p-value", reference="Plac"), "Placebo")


# ---- the order of the steps


def test_a_comparison_may_stand_before_the_rows() -> None:
    words = {"reference": "Placebo"}
    first = safety().table().add_comparison("difference (ci)", "p-value", **words)
    between = first.add_summary("age", stats="mean").add_count("sex")
    last = ages().add_count("sex")
    last = last.add_comparison("difference (ci)", "p-value", **words)
    assert content(between) == content(last)


def test_a_comparison_holds_for_all_blocks() -> None:
    table = ts.concat({
        "People": safety().table().add_summary("age", stats="mean"),
        "Events": safety().table(EVENTS).add_count("term"),
    })  # fmt: skip
    page = only_page(table.add_comparison("p-value", reference="Placebo"))
    assert row(page, "age")[-1] == welch(AGE["Drug"], AGE["Placebo"])[1]
    assert row(page, "Rash")[-1] != ""


# ---- several comparisons


def test_the_correction_covers_the_treatments_of_one_row() -> None:
    raw = [stats.ttest_ind(DOSES[d], DOSES["Placebo"], equal_var=False).pvalue
           for d in ("Low", "High")]  # fmt: skip
    small, large = sorted(raw)
    holm = {small: 2 * small, large: max(2 * small, large)}
    page = compared(three(), "p-value", p_adjust="holm")
    assert row(page, "value")[3:] == [f"{holm[p]:.3f}" for p in raw]
    note = next(n for n in page.notes if "multiple" in n)
    assert "groups in each row" in note and "Holm" in note
    stops(lambda: three().add_comparison("p-value", p_adjust="holm"), "reference=")
    stops(
        lambda: three().add_comparison(
            "p-value", reference="Placebo", p_adjust="tukey"
        ),
        "p_adjust=",
    )


def test_two_comparisons_stand_beside_each_other_with_a_heading() -> None:
    """The second one is adjusted. Each has its own numbers."""
    table = ages().add_comparison("difference (ci)", "p-value", reference="Placebo")
    page = compared(table, covariates="sex")
    cells = row(page, "age")
    assert cells[2:4] == welch(AGE["Drug"], AGE["Placebo"])
    assert cells[4:6] == list(ancova("age", ["sex"]))
    assert heading(page.columns[4])[0] == "Adjusted for sex"


def test_the_same_comparison_twice_stops() -> None:
    table = ages().add_comparison("p-value", reference="Placebo")
    stops(
        lambda: table.add_comparison("p-value", reference="Placebo"), "same|two columns"
    )
    stops(lambda: ages().add_comparison("difference (ci)", "difference (ci)",
                                        reference="Placebo"), "twice")  # fmt: skip


# ---- models and strata


def ancova(value: str, others: list[str], known: Any = ()) -> tuple[str, str]:
    """Least squares by hand: Drug minus Placebo, and its t test."""
    data = SUBJECTS[SUBJECTS["safe"] == "Y"].dropna(subset=[value, *known])
    x = [np.ones(len(data)), (data["arm"] == "Drug").to_numpy(float)]
    for name in others:
        own = data[name]
        x.append(
            own.to_numpy(float) if own.dtype != object
            else (own == own.iloc[0]).to_numpy(float)
        )  # fmt: skip
    a, y = np.column_stack(x), data[value].to_numpy(float)
    inverse = np.linalg.inv(a.T @ a)
    b = inverse @ a.T @ y
    df = len(y) - a.shape[1]
    error = np.sqrt(((y - a @ b) ** 2).sum() / df * inverse[1, 1])
    half = stats.t.ppf(0.975, df) * error
    p = 2 * stats.t.sf(abs(b[1] / error), df)
    return f"{b[1]:.1f} ({b[1] - half:.1f}, {b[1] + half:.1f})", f"{p:.3f}"


def test_covariates_make_a_linear_model() -> None:
    table = safety().table().add_summary("weight", stats="mean")
    page = compared(table, covariates=["age", "sex"])
    assert row(page, "weight")[2:] == [*ancova("weight", ["age", "sex"])]
    notes = " ".join(page.notes)
    assert "analysis of covariance" in notes and "adjusted for age and sex" in notes


def test_a_covariate_is_not_compared_itself() -> None:
    table = ages().add_summary("weight", stats="mean")
    page = compared(table, covariates="age")
    assert row(page, "age")[2:] == ["", ""]
    assert "age: not compared, because it is a covariate." in page.notes
    assert row(page, "weight")[2:] == [*ancova("weight", ["age"])]
    stops(lambda: ages().add_comparison("difference", reference="Placebo",
    covariates="age"),
          "age is a covariate", "covariates=")  # fmt: skip


def test_the_adjusted_mean_is_a_row_below_the_mean() -> None:
    """Without imbalance in the covariate it would be the mean itself."""
    table = safety().table().add_summary("weight", stats="mean (sd)")
    page = compared(table, "adjusted mean", "difference", covariates="age")
    data = SUBJECTS[SUBJECTS["safe"] == "Y"].dropna(subset=["weight"])
    a = np.column_stack([np.ones(len(data)), data["arm"] == "Drug", data["age"]])
    b = np.linalg.lstsq(a.astype(float), data["weight"], rcond=None)[0]
    middle = b[0] + b[2] * data["age"].mean()
    assert row(page, "Adjusted mean")[:3] == [
        f"{middle:.1f}", f"{middle + b[1]:.1f}", f"{b[1]:.1f}"
    ]  # fmt: skip
    stops(lambda: table.add_comparison("adjusted mean (se)", reference="Placebo"),
          "covariates=")  # fmt: skip


def test_strata_are_named_and_stand_in_the_model() -> None:
    table = safety().table().add_count(rows="Asian", where={"race": "Asian"})
    page = compared(table, "p-value", strata="sex")
    # expected and variance of Drug x Asian: (1 of 5, 3 Drug) in F, (2 of 4, 2) in M
    hits, mean = 2, 3 * 1 / 5 + 2 * 2 / 4
    spread = 3 * 2 * 1 * 4 / (25 * 4) + 2 * 2 * 2 * 2 / (16 * 3)
    p = stats.chi2.sf((hits - mean) ** 2 / spread, 1)
    assert row(page, "Asian")[-1] == f"{p:.3f}"
    assert "stratified by sex" in " ".join(page.notes)


def test_a_stratum_with_one_treatment_is_named() -> None:
    """Stage IV has nobody with Placebo, so it says nothing about the treatments."""
    table = safety().table().add_count(rows="Asian", where={"race": "Asian"})
    page = compared(table, "p-value", strata="stage")
    assert "Excluded: 1 stratum with only one group (weight 0)." in page.notes


def test_a_subject_without_a_stratum_is_named() -> None:
    """S04 has no race."""
    table = safety().table().add_count(rows="Women", where={"sex": "F"})
    page = compared(table, "p-value", strata="race")
    said = "Excluded from the comparison: 1 subject with a missing stratum."
    assert said in page.notes


@pytest.mark.parametrize(
    ("said", "says"),
    [
        ({"covariates": "arm"}, "treatment itself"),
        ({"strata": "sex", "covariates": ["sex"]}, "strata= and in covariates="),
        ({"tests": "paired t test"}, "two values of each subject"),
        ({"each": "rows"}, '"row"'),
        ({"p_adjust": "holmes"}, "there is no p_adjust='holmes'.*holm"),
    ],
)
def test_words_that_do_not_fit_stop(said: dict[str, Any], says: str) -> None:
    stops(lambda: ages().add_comparison("p-value", reference="Placebo", **said), says)


def test_a_wrong_column_stops_at_the_call() -> None:
    with pytest.raises(InputError, match="covariates=: there is no variable 'bmi'"):
        ages().add_comparison("p-value", covariates="bmi")


def test_the_standardized_difference() -> None:
    page = compared(ages(), "standardized difference")
    both = [np.var(AGE[arm], ddof=1) for arm in ("Drug", "Placebo")]
    assert row(page, "age")[2] == f"{-3 / np.sqrt(sum(both) / 2):.2f}"


# ---- crossover


def crossover() -> Any:
    """Six subjects, Drug and Placebo. S6 has only Placebo."""
    first = [12.0, 15, 11, 19, 14]
    other = [10.0, 11, 12, 13, 13, 20]
    data = pd.DataFrame(
        [(f"S{i}", "Drug", v) for i, v in enumerate(first, 1)]
        + [(f"S{i}", "Placebo", v) for i, v in enumerate(other, 1)],
        columns=["id", "arm", "value"],
    )
    people = ts.subject_data(data, id="id", by="arm", crossover=True)
    return people.table().add_summary("value", stats="mean"), first, other[:5]


def test_a_crossover_stops_until_a_paired_test_is_named() -> None:
    table, first, other = crossover()
    stops(lambda: table.add_comparison("p-value", reference="Placebo"),
          "crossover", 'tests="paired t test"')  # fmt: skip
    page = compared(table, tests="paired t test")
    found = stats.ttest_rel(first, other)
    low, high = found.confidence_interval()
    gap = np.mean(np.subtract(first, other))
    assert row(page, "value")[2:] == [
        f"{gap:.1f} ({low:.1f}, {high:.1f})", f"{found.pvalue:.3f}"
    ]  # fmt: skip
    notes = " ".join(page.notes)
    assert "1 subject with one of the two treatments" in notes
    assert "aired t test" in notes


# ---- the same subjects and the same 100 % as the cell


def test_a_comparison_uses_the_subjects_at_risk() -> None:
    """Only men are at risk: Itching has S03 of S03 and S04, and nobody of S08, S09."""
    table = safety().table(EVENTS)
    table = table.add_count("term", at_risk={"Itching": {"sex": "M"}}, stats="n/N (%)")
    page = compared(table)
    assert row(page, "Itching")[:2] == ["1/2 (50.0)", "0/2"]
    assert row(page, "Itching")[2].startswith("-50.0 (")
    p = stats.chi2_contingency([[1, 1], [0, 2]], correction=False).pvalue
    assert row(page, "Itching")[3] == f"{p:.3f}"


def test_a_comparison_uses_the_percentages_of_the_cell() -> None:
    """S04 has no race: 1 of 3 against 2 of 5."""
    table = safety().table().add_count("race", denominator="with_value")
    page = compared(table, "difference")
    assert row(page, "Asian")[2] == f"{100 * (2 / 5 - 1 / 3):.1f}"


def test_percentages_of_a_row_have_no_difference() -> None:
    """2 of 5 women have Placebo and 3 have Drug: the two add up to 100 %."""
    people = SUBJECTS[SUBJECTS["safe"] == "Y"]
    table = ts.table(people, id="id", columns="arm")
    table = table.add_count("sex", denominator="row_total")
    stops(lambda: table.add_comparison("difference (ci)", reference="Placebo"),
          'denominator="row_total"', "p-value")  # fmt: skip
    p = stats.chi2_contingency([[2, 2], [3, 2]], correction=False).pvalue
    assert row(compared(table, "p-value"), "sex")[-1] == f"{p:.3f}"


# ---- does the effect depend on a subgroup?


def curves(**words: Any) -> Any:
    data = LUNG.assign(who=range(len(LUNG)), old=LUNG["old"].map({True: 1, False: 0}))
    table = ts.table(data, id="who", columns="sex", levels=SEX, **words)
    return table.add_survival(
        time="time", time_unit="days", event={"event": 1}, stats=["events (%)"]
    )


def test_the_p_value_of_the_interaction_stands_beside_the_subgroup() -> None:
    page = only_page(curves(subgroups="old").add_comparison(
        "hazard ratio (ci)", "interaction p-value", reference="Men"))  # fmt: skip
    want = expected("tables", "interaction cox")["p_value"][0]
    assert row(page, "old")[-1] == f"{want:.3f}"
    assert "Interaction p-value" in " ".join(page.notes)
    stops(lambda: ages().add_comparison("interaction p-value", reference="Placebo"),
          "subgroups=")  # fmt: skip


# ---- survival: rows below, in the column of the treatment


def test_two_curves_are_compared_below_their_rows() -> None:
    page = only_page(curves().add_comparison(
        "hazard ratio (ci)", "p-value", reference="Men"))  # fmt: skip
    want = expected("tables", "hazard ratio")
    ratio = "{:.2f} ({:.2f}, {:.2f})".format(
        *(want[n][0] for n in ("estimate", "conf_low", "conf_high"))
    )
    assert len(page.columns) == 2
    labels = [label.strip() for label, _ in page.rows]
    at = labels.index("Compared with Men")
    assert labels[at + 1 :] == ["Hazard ratio (95% CI)", "p-value"]
    assert row(page, "Hazard ratio (95% CI)") == ["", ratio]
    p = expected("tables", "log-rank")["p_value"][0]
    assert row(page, "p-value") == ["", f"{p:.3f}"]


def test_two_comparisons_of_curves_have_a_heading_each() -> None:
    both = ("hazard ratio (ci)", "p-value")
    table = curves().add_comparison(*both, reference="Men")
    page = only_page(table.add_comparison(*both, reference="Men", strata="ecog"))
    labels = [label.strip() for label, _ in page.rows]
    assert "Compared with Men" in labels
    assert "Compared with Men, stratified by ecog" in labels
    p = [expected("tables", t)["p_value"][0] for t in ("log-rank", "log-rank strata")]
    assert [c[1] for c in rows(page, "p-value")] == [f"{x:.3f}" for x in p]
    stops(
        lambda: table.add_comparison("p-value", reference="Men"), "p-value", "two rows"
    )


def test_the_numbers_say_at_which_time_the_curves_differ() -> None:
    table = curves().add_comparison(
        "difference at 180 (ci)", "difference at 365 (ci)", reference="Men"
    )
    found = table.numbers
    found = found[found["statistic"] == "difference at"]
    assert [*found["level"]] == ["180", "365"]
    want = expected("tables", "difference at 365")["estimate"][0]
    assert found["value"].iloc[1] == pytest.approx(want, abs=1e-6)


# ---- rates


def visits_to_a_doctor(per: str = "100 days") -> Any:
    """3 events in 900 days with Placebo, 12 events in 600 days with Drug."""
    people = pd.DataFrame(
        {"id": [*"abcd"], "arm": ["Placebo"] * 2 + ["Drug"] * 2,
         "sex": ["M", "F"] * 2, "days": [400, 500, 200, 400]}
    )  # fmt: skip
    events = pd.DataFrame({"id": [*"aab", *"cccccddddddd"], "term": "Fall"})
    data = ts.subject_data(people, id="id", by="arm")
    return data.table(events).add_rate(
        "term", count="events", time="days", time_unit="days", per=per, stats="rate"
    )


def test_two_rates_are_compared() -> None:
    page = compared(
        visits_to_a_doctor(), "rate difference", "rate ratio (ci)", "p-value"
    )
    # 12 / 600 against 3 / 900: the ratio is 6, and 2 minus 1/3 for 100 days
    wide = np.exp(stats.norm.ppf(0.975) * np.sqrt(1 / 3 + 1 / 12))
    # of 15 events 40% are expected with Drug, as it has 600 of the 1500 days
    p = 2 * stats.binom.sf(11, 15, 600 / 1500)
    assert row(page, "Fall")[2:] == [
        "1.67", f"6.00 ({6 / wide:.2f}, {6 * wide:.2f})", f"{p:.3f}",
    ]  # fmt: skip
    assert "p-value: exact Poisson test, twice the smaller tail." in page.notes
    assert any("exact but the interval is not" in note for note in page.notes)


@pytest.mark.parametrize(
    ("per", "gap"), [("100 days", 5 / 3), ("2 years", 5 / 3 * 7.305)]
)
def test_the_difference_of_rates_has_the_unit_of_the_rates(
    per: str, gap: float
) -> None:
    table = visits_to_a_doctor(per).add_comparison(
        "rate difference", reference="Placebo"
    )
    found = table.numbers
    found = found[found["statistic"] == "rate difference"]["value"]
    assert [*found] == pytest.approx([gap])


def test_an_exact_interval_of_rates_agrees_with_the_test() -> None:
    page = compared(visits_to_a_doctor(), "rate ratio (exact ci)", "p-value")
    assert not any("interval is not" in note for note in page.notes)


def test_rates_have_no_strata() -> None:
    for what in ("p-value", "rate ratio (ci)"):
        table = visits_to_a_doctor()
        made = table.add_comparison(what, reference="Placebo", strata="sex")
        stops(lambda made=made: made, "cannot be adjusted", r"add_model.*exposure")


def test_only_the_rate_of_a_row_is_compared_as_a_rate() -> None:
    data = ts.subject_data(
        SUBJECTS.assign(days=100), id="id", by="arm", where={"safe": "Y"},
        levels={"arm": ["Placebo", "Drug"]},
    )  # fmt: skip
    made = data.table(EVENTS)
    made = made.add_rate(
        "term", count="subjects", time="days", time_unit="days", stats=["n (%)", "rate"]
    )
    page = compared(made, "difference", "rate ratio")
    share, rate = (rows(page, label)[0] for label in ("n (%)", "Rate"))
    assert share[2:] == ["-5.0", ""]
    assert rate[3] == f"{(1 / 5) / (1 / 4):.2f}"


# ---- for the reader


def test_explain_names_the_treatments_the_test_and_the_numbers() -> None:
    table = ages().add_comparison("difference (ci)", "p-value", reference="Placebo")
    said = str(table.explain("age", "Drug minus Placebo"))
    assert "Compares Drug with Placebo" in said
    assert "difference = -3" in said and "unequal variances" in said
    said = str(table.explain("age", "p-value"))
    assert "Compares Drug with Placebo" in said and "Welch t test" in said


@pytest.mark.parametrize("word", ["pval", "pvalue", "p_value", "P-value", "p"])
def test_each_usual_spelling_of_the_p_value_works(word: str) -> None:
    data = pd.DataFrame({"arm": list("aabb"), "x": [1.0, 2.0, 4.0, 6.0]})
    table = ts.table(data, one_row_per_subject=True, columns="arm").add_summary("x")
    said, usual = (table.add_comparison(w).numbers for w in (word, "p-value"))
    pd.testing.assert_frame_equal(said, usual)
