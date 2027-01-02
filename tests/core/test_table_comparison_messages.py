"""What ``add_comparison()`` says when its words do not fit the table, and its notes.

The expected numbers are counted by hand from the nine subjects of ``table_data``.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
import pytest
from table_data import EVENTS, SUBJECTS, only_page, row

import tabsummary as ts
from tabsummary import InputError

PEOPLE = SUBJECTS[SUBJECTS.safe == "Y"].assign(
    site=[*"XXYYXXYYY"],
    grade=[*"ABCABCABC"],
    base=[1.0, 3, 2, 5, 4, 6, 8, 7, 9],
    empty=None,
    months=[3, 6, 9, 12, 4, 8, 10, 11, 2],
    died=[1, 0, 1, 0, 1, 1, 0, 0, 1],
    years=[1.0, 2, 1, 2, 1, 2, 1, 2, 1],
)
RECORDS = EVENTS[EVENTS.id != "S10"]
THREE = PEOPLE.assign(arm=[*"AABBCCABC"])
PERIODS = pd.DataFrame(
    [
        (who, arm, value, "F" if who in "abc" else "M")
        for who, values in {"a": (1, 2, 3), "b": (2, 4, 4), "c": (3, 3, 6),
                            "d": (2, 5, 7)}.items()
        for arm, value in zip("ABC", values, strict=True)
    ],
    columns=["id", "arm", "value", "sex"],
)  # fmt: skip


def table(data: Any = PEOPLE, **words: Any) -> Any:
    return ts.table(data, **{"id": "id", "columns": "arm", **words})


def ages(data: Any = PEOPLE, stats: Any = None, **words: Any) -> Any:
    said = {} if stats is None else {"stats": stats}
    return table(data, **words).add_summary("age", **said)


def sexes(**words: Any) -> Any:
    return table(**words).add_count("sex")


def grades(**words: Any) -> Any:
    return table(**words).add_count("grade")


def deaths(data: Any = PEOPLE, times: Any = None, **words: Any) -> Any:
    more = {} if times is None else {"times": times}
    stats = ["median (ci)", *(["event-free (ci)"] if times else [])]
    return table(data, **words).add_survival(
        time="months", event={"died": 1}, time_unit="months", stats=stats, **more
    )


def timed(**words: Any) -> Any:
    return deaths(times=[6, 9], **words)


def rates(events: Any = RECORDS, people: Any = PEOPLE, **words: Any) -> Any:
    study = ts.subject_data(people, id="id", by="arm")
    return study.table(events, **words).add_rate(
        rows="Events", time="years", time_unit="years", count="events"
    )


def periods(**words: Any) -> Any:
    study = ts.subject_data(PERIODS, id="id", by="arm", crossover=True)
    return study.table(**words).add_summary("value")


def said_by(make: Any) -> str:
    """The message of the call, or of the first look at the table."""
    with pytest.raises(InputError) as found:
        _ = make().pages
    return str(found.value)


def stops(made: Any, comparisons: Any, words: Any, said: str) -> None:
    asked = [comparisons] if isinstance(comparisons, str) else comparisons
    words = {"reference": "Placebo"} | words
    words = {name: value for name, value in words.items() if value is not None}
    assert said in said_by(lambda: made().add_comparison(*asked, **words))


def two(values: Any) -> Any:
    return 1, 2


EACH = {"each": "variable", "reference": None}


@pytest.mark.parametrize(
    ("made", "words", "said"),
    [
        (ages, {"strata": 5}, "strata=: write the name of a variable or a list, not 5"),
        (ages, {"strata": "empty"}, "strata=: empty has no values. Leave it out"),
        (ages, {"groups": 5, "reference": None},
         "groups= names treatments as text, groups="),
        (ages, {"groups": "Drug", "reference": None},
        "one treatment alone has nobody beside"),
        (ages, {"strata": "site", "covariates": "site"}, "site is in strata= and in"),
        (ages, {"each": "x"}, "each= is \"row\" for a p-value in each row, or"),
        (ages, EACH, "this table has no rows of values, as add_count(\"sex\") gives"),
        (
            lambda: ages(columns="arm", variables_in_columns=True), {},
            'with variables_in_columns=True the numeric variables stand beside each',
        ),
        (ages, {"tests": "anovva"}, "there is no test 'anovva'. Did you mean 'anova'?"),
        (ages, {"tests": "pooled t test"}, "for 'pooled t test' write"),
        (ages, {"tests": {}}, 'tests={} is empty. Write {"age": "anova"}.'),
        (ages, {"tests": {5: "anova"}}, "tests= needs a variable, not 5."),
        (ages, {"tests": False}, "tests=False says nothing. Leave \"p-value\" out"),
        (ages, {"tests": ["anova", "wilcoxon"]}, "tests= has two tests for the same"),
        (ages, {"tests": {"agee": "anova"}}, "tests= names 'agee', and no row of this"),
        (ages, {"tests": "paired t test"}, "'paired t test' needs two values of each"),
        (sexes, {"tests": "anova"}, "the test 'anova' fits no row of this table"),
        (deaths, {"tests": "wald", "reference": None},
         "test of a hazard ratio, so it needs"),
        (
            ages, {"tests": "wilcoxon", "covariates": "base"},
            "'wilcoxon' cannot be adjusted. Leave the test out",
        ),
        (
            ages, {"tests": lambda values: 7},
            "test returned 7 for age. Return the p-value, a number between 0 and 1.",
        ),
        (ages, {"tests": two}, "two returned (1, 2) for age. Return the p-value"),
        (grades, {"tests": "wilcoxon", **EACH}, "ranks the categories of grade, so it"),
        (grades, {"covariates": "age", **EACH}, "covariates= needs yes or no, and"),
        (
            lambda: ages(PEOPLE[:3]), {"reference": None},
            "arm has only one treatment in this table, 'Placebo'. A comparison needs",
        ),
        (rates, {"reference": None},
         "a p-value of rates needs reference=, the treatment to compare"),
        (rates, {"strata": "site"}, "rates cannot be adjusted here. Write .add_model("),
    ],
)  # fmt: skip
def test_a_p_value(made: Any, words: Any, said: str) -> None:
    stops(made, "p-value", words, said)


@pytest.mark.parametrize(
    ("made", "comparison", "words", "said"),
    [
        (ages, 5, {}, 'write a comparison as text, "difference (ci)", not 5.'),
        (ages, [], {}, "say what to compare, for example .add_comparison("),
        (ages, ["difference (ci)"] * 2, {}, "'difference (ci)' is listed twice."),
        (ages, "difference (p-value)", {}, "asks for a p-value too. It has a column"),
        (ages, "difference (20% ci)", {}, "20% in 'difference (20% ci)' is no level"),
        (ages, "difference (foo)", {}, "'(foo)' in 'difference (foo)' is not clear."),
        (ages, "difference (foo ci)", {}, "'foo' in 'difference (foo ci)' is no"),
        (
            ages, "standardized difference (exact ci)", {},
            'This interval has only one: write "standardized difference (ci)".',
        ),
        (ages, "difference (wald ci)", {}, "'wald' in 'difference (wald ci)' does not"),
        (sexes, "risk ratio (se)", {}, "belongs to its logarithm, so do not print it"),
        (ages, "difference (ci)", {"tests": "anova"}, "tests= is for p-values, and"),
        (ages, "adjusted mean", {}, 'an "adjusted mean" needs a model.'),
        (ages, "adjusted mean (sd)", {"covariates": "base"}, "has only its se and ci"),
        (sexes, "adjusted mean", {"covariates": "base"}, "this table shows no mean."),
        (
            lambda: ages(columns="arm", stats_in_columns=True), "adjusted mean",
            {"covariates": "base"},
            'an "adjusted mean" is a row, and with stats_in_columns=True',
        ),
        (
            ages, "difference (welch ci)", {"covariates": "base"},
            "the interval comes from the model, so 'welch' says nothing.",
        ),
        (
            ages, "standardized difference", {"strata": "site"},
            "a standardized difference is not adjusted, so it does not fit to strata=",
        ),
        (
            ages, "median difference (ci)", {"strata": "site"},
            "medians cannot be compared with strata=, covariates= or inside each",
        ),
        (ages, "mean ratio (ci)", {}, "stands beside the geometric mean, and this"),
        (sexes, "hazard ratio (ci)", {}, "'hazard ratio (ci)' does not fit this"),
        (
            lambda: sexes(denominator="row_total"), "difference (ci)", {},
            'with denominator="row_total" the percentages of a row add up over',
        ),
        (timed, "difference at (ci)", {}, "needs its time. Write \"difference at 12"),
        (
            timed, "difference at 6 (ci)", {"strata": "site"},
            "'difference at 6' works without strata= and covariates=.",
        ),
    ],
)  # fmt: skip
def test_a_difference(made: Any, comparison: Any, words: Any, said: str) -> None:
    stops(made, comparison if comparison != 5 else [5], words, said)


@pytest.mark.parametrize(
    ("made", "comparison", "said"),
    [
        (grades, "difference (ci)", "the table needs one row in each of them, and"),
        (deaths, "median difference (ci)", "and not from the median difference. Write"),
        (rates, "rate ratio (ci)", "and not from the rate ratio. Leave it out."),
        (
            lambda **words: ages(stats="median", **words), "median difference (ci)",
            'this row compares the median of age. Show its mean, .add_summary("age"',
        ),
    ],
)  # fmt: skip
def test_an_interaction(made: Any, comparison: str, said: str) -> None:
    stops(lambda: made(subgroups="sex"), [comparison, "interaction p-value"], {}, said)


@pytest.mark.parametrize(
    ("words", "said"),
    [
        ({"tests": None}, "'B' and 'A' share subjects, as in a crossover, so they"),
        ({"reference": None},
        "a paired test compares two treatments. Write reference=\"B\"."),
        ({"p_adjust": "dunnett"}, "needs separate treatments, and 'B' and 'A'"),
    ],
)  # fmt: skip
def test_treatments_that_share_subjects(words: Any, said: str) -> None:
    stops(
        periods, "p-value", {"reference": "A", "tests": "paired t test", **words}, said
    )


def test_percentages_of_shared_subjects_have_a_paired_test_of_their_own() -> None:
    words = {"reference": "A", "tests": "paired t test"}
    said = 'sex has no paired test. Add "mcnemar" to tests='
    stops(lambda: periods().add_count("sex"), "p-value", words, said)


def test_dunnett_is_for_means() -> None:
    words = {"reference": "A", "p_adjust": "dunnett"}
    said = 'p_adjust="dunnett" is for means: t tests, or a linear model with'
    stops(lambda: table(THREE).add_count("sex"), "p-value", words, said)


def test_dunnett_has_no_logarithm_of_zero() -> None:
    zero = THREE.assign(base=THREE.base - 1)
    made = table(zero).add_summary("base", stats="geometric mean")
    page = only_page(made.add_comparison("p-value", reference="A", p_adjust="dunnett"))
    assert row(page, "base")[0] == "NE"
    assert row(page, "base")[-1] == "NE"


def test_the_same_row_cannot_be_asked_for_twice() -> None:
    once = deaths().add_comparison("hazard ratio (ci)", reference="Placebo")
    said = said_by(
        lambda: once.add_comparison("hazard ratio (ci)", reference="Placebo")
    )
    assert "two rows would have the name 'Hazard ratio (95% CI)'." in said


def test_one_p_value_for_a_column_needs_one_value_for_each_subject() -> None:
    events = RECORDS.merge(PEOPLE[["id", "arm"]])
    made = table(events).add_count("sev")
    stops(lambda: made, "p-value", EACH, "needs one value for each subject, and sev")


def test_a_difference_of_the_survival_at_a_time() -> None:
    """Kaplan-Meier by hand: at 6 months 3/5 and 3/4, at 9 months 2/5 and 3/8.

    The variances at 6 months are 0.36 (1/20 + 1/12) and 0.5625 / 12, so the standard
    error is 30.80 and the interval -15 +- 1.96 * 30.80.
    """
    page = only_page(
        timed().add_comparison(
            "difference at 9 (ci)", "difference at 6 (ci)", reference="Placebo"
        )
    )
    assert row(page, "Difference at 9 (95% CI)")[0].startswith("2.5 (")
    assert row(page, "Difference at 6 (95% CI)")[0] == "-15.0 (-75.4, 45.4)"


def test_medians_are_not_compared_with_strata() -> None:
    made = ages(stats="median").add_comparison(
        "difference (ci)", reference="Placebo", strata="site"
    )
    page = only_page(made)
    assert row(page, "age") == ["68.0", "67.5"]
    assert "Medians: not compared." in page.notes


def test_percentages_of_a_row_are_compared_inside_a_treatment() -> None:
    """The treatment divides the total of the row here, so a difference has a sense."""
    made = grades(
        columns=["arm", "sex"], denominator="row_total", count_stats="n/N (%)"
    )
    page = only_page(made.add_comparison("difference", reference="Placebo"))
    assert row(page, "A")[:4] == ["1/1 (100)", "0/1", "1/2 (50.0)", "1/2 (50.0)"]
    assert row(page, "A")[4:] == ["50.0", "-50.0"]


def rate_notes(made: Any) -> list[str]:
    compared = made.add_comparison("rate ratio (ci)", "p-value", reference="Placebo")
    notes: list[str] = only_page(compared).notes
    return notes


def test_notes_of_rates_that_cannot_be_compared() -> None:
    notes = rate_notes(rates(RECORDS[RECORDS.id > "S04"]))
    assert (
        "Events: no events with Placebo, so the log method gives no interval." in notes
    )
    notes = rate_notes(rates(RECORDS[:0]))
    assert "Events: no events with Drug and Placebo." in notes
    years = PEOPLE.years.where(PEOPLE.arm == "Drug")
    notes = rate_notes(rates(people=PEOPLE.assign(years=years)))
    assert "Events: no time at risk with Placebo." in notes
    assert "Excluded from the rates: 4 subjects with missing years." in notes
    assert not any("=" in note and "window" in note for note in notes)


def test_an_own_test_without_a_result_prints_ne() -> None:
    made = ages().add_comparison("p-value", tests=lambda values: float("nan"))
    page = only_page(made)
    assert row(page, "Mean (SD)")[-1] == "NE"
    assert "p-value: user-defined test." in page.notes


def test_an_own_test_needs_two_subjects() -> None:
    made = ages(PEOPLE[3:6]).add_comparison("p-value", tests=two)
    page = only_page(made)
    assert row(page, "Mean (SD)")[-1] == "NE"
    assert "p-value: not estimable for age." in page.notes


@pytest.mark.parametrize(
    ("step", "comparison", "test", "said"),
    [
        (
            lambda t: t.add_count("sex"),
            "risk ratio (ci)",
            "mcnemar",
            'a risk ratio of treatments that share subjects is not known. Write "diff',
        ),
        (
            lambda t: t.add_summary("value"),
            "standardized difference",
            "paired t test",
            "a standardized difference of treatments that share subjects is not known.",
        ),
    ],
)
def test_what_is_not_known_for_shared_subjects(
    step: Any, comparison: str, test: str, said: str
) -> None:
    study = ts.subject_data(PERIODS, id="id", by="arm", crossover=True)
    words = {"reference": "A", "tests": test}
    stops(lambda: step(study.table()), comparison, words, said)


def test_a_paired_test_knows_no_strata() -> None:
    words = {"reference": "A", "tests": "paired t test", "strata": "sex"}
    stops(periods, "p-value", words, "compares inside each subject, and knows no str")


def test_a_p_value_that_no_row_can_have() -> None:
    words = {"reference": None, "tests": {"age": False}}
    stops(ages, "p-value", words, "no row of this table can be tested. Add subjects")


def test_a_model_has_no_logarithm_of_zero() -> None:
    made = table(PEOPLE.assign(base=PEOPLE.base - 1))
    made = made.add_summary("base", stats="geometric mean")
    words = {"covariates": "age"}
    said = "mean ratio: base has values of 0 or below, and they have no logarithm."
    stops(lambda: made, "mean ratio (ci)", words, said)


def test_dunnett_needs_one_model_for_all_treatments() -> None:
    """D shares a subject with B, so the model of C against A holds D, that of B not."""
    people = [f"{arm}{k}".lower() for arm in "ABCD" for k in range(1, 5)]
    people[12] = "b1"
    data = pd.DataFrame(
        {"id": people, "arm": [*"AAAABBBBCCCCDDDD"],
         "value": [1.0, 4, 2, 5, 7, 3, 6, 8, 2, 9, 4, 6, 5, 1, 7, 3],
         "age": range(40, 56)}
    )  # fmt: skip
    study = ts.subject_data(data, id="id", by="arm", crossover=True)
    words = {"reference": "A", "groups": ["B", "C"], "covariates": "age",
             "p_adjust": "dunnett"}  # fmt: skip
    made = study.table().add_summary("value")
    stops(lambda: made, "p-value", words, "needs one model with all treatments, and")


def test_a_second_comparison_stands_beside_the_first_below_its_heading() -> None:
    """Women 67.0 and 62.5 years, men 64.5 and 75.5."""
    made = ages(stats="mean", columns=["sex", "arm"])
    made = made.add_comparison("difference", reference="Placebo")
    page = only_page(made.add_comparison("p-value", reference="Placebo"))
    above = [column[0].split("\n")[0] for column in page.columns]
    assert above == ["F"] * 4 + ["M"] * 4
    assert row(page, "age")[:3] == ["67.0", "62.5", "4.5"]
    assert row(page, "age")[4:7] == ["64.5", "75.5", "-11.0"]


def test_two_comparisons_of_curves_share_a_row() -> None:
    """Each step fills the column of its own treatment."""
    ratio = "hazard ratio (ci)"
    made = deaths(THREE).add_comparison(ratio, reference="A", groups=["B"])
    both = only_page(made.add_comparison(ratio, reference="A", groups=["C"]))
    once = only_page(deaths(THREE).add_comparison(ratio, reference="A"))
    found = row(both, "Hazard ratio (95% CI)")
    assert [bool(text) for text in found] == [False, True, True]
    assert found == row(once, "Hazard ratio (95% CI)")


def test_explain_names_the_columns_that_a_difference_is_adjusted_for() -> None:
    made = ages().add_comparison(
        "difference (ci)", "adjusted mean", reference="Placebo", covariates="base"
    )
    text = made.explain("Adjusted mean", "Drug minus Placebo").text
    assert "Compares Drug with Placebo: age.\nAdjusted for base.\n" in text
    x = np.column_stack([np.ones(9), PEOPLE.arm == "Drug", PEOPLE.base]).astype(float)
    estimate = np.linalg.lstsq(x, PEOPLE.age.to_numpy(float), rcond=None)[0][1]
    assert f"difference = {estimate:.8f}"[:24] in text


def died_by_sex(data: Any, comparison: str) -> Any:
    made = table(data, subgroups="sex").add_count(rows="Died", where={"died": 1})
    return only_page(
        made.add_comparison(comparison, "interaction p-value", reference="Placebo")
    )


def test_an_interaction_of_percentages_by_hand() -> None:
    """Women 2/3 and 1/2, men 1/2 and 1/2: differences 1/6 and 0.

    Their variances are 2/27 + 1/8 and 1/4, so Q = (1/6)^2 / 0.449 = 0.0619.
    """
    page = died_by_sex(PEOPLE, "difference (ci)")
    p = math.erfc(math.sqrt((1 / 36) / (2 / 27 + 1 / 8 + 1 / 4) / 2))
    assert row(page, "sex")[-1] == f"{p:.3f}"


@pytest.mark.parametrize(
    ("comparison", "said"),
    [
        ("difference (ci)", "sex M (0% or 100% in both treatments, so there is no"),
        ("risk ratio (ci)", "sex M (0 with Drug and Placebo, so there is no ratio)."),
        ("odds ratio (ci)", "Died: in both groups, none or all of the subjects have"),
    ],
)
def test_an_interaction_needs_two_subgroups_with_an_effect(
    comparison: str, said: str
) -> None:
    """No man died."""
    page = died_by_sex(PEOPLE.assign(died=[1, 0, 0, 0, 1, 1, 0, 0, 0]), comparison)
    assert row(page, "sex")[-1] == "NE"
    assert said in " ".join(page.notes)


def test_one_subject_in_each_treatment_has_no_interval() -> None:
    """S04 and S05 are 81 and 62 years old."""
    made = ages(PEOPLE[3:5], stats=["mean", "median", "geometric mean"])
    made = made.add_comparison(
        "difference (ci)",
        "median difference (ci)",
        "mean ratio (ci)",
        "standardized difference (ci)",
        "p-value",
        reference="Placebo",
    )
    page = only_page(made)
    assert row(page, "Mean") == ["62.0", "81.0", "NE", "", "", "NE", "NE"]
    assert row(page, "Median") == ["62.0", "81.0", "", "NE", "", "", ""]
    assert row(page, "Geometric mean") == ["62.0", "81.0", "", "", "NE", "", ""]


def test_a_treatment_without_times_has_no_comparison() -> None:
    months = PEOPLE.months.where(PEOPLE.arm == "Drug")
    made = deaths(PEOPLE.assign(months=months), times=[6]).add_comparison(
        "difference at 6 (ci)",
        "median difference (ci)",
        "hazard ratio (ci)",
        "p-value",
        reference="Placebo",
    )
    page = only_page(made)
    assert [cells[0] for _, cells in page.rows[-4:]] == ["NE"] * 4
    assert "Percentages are based on subjects with a time. No time: 4 in Placebo." in (
        page.notes
    )


def test_precision_of_a_standard_error() -> None:
    """The root of 0.6 * 0.4 / 5 + 0.5 * 0.5 / 4 is 33.242 %."""
    made = sexes().add_comparison("difference (se)", reference="Placebo")
    page = only_page(made.precision(se=".3f"))
    assert row(page, "F")[-1] == "10.0 (33.242)"
