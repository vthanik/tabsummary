"""A test that needs the order of the categories looks at all of them together."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from scipy import stats
from table_data import only_page, row, stops

import tabsummary as ts

DRAW = np.random.default_rng(11)
ARMS = ["Placebo", "Low", "High"]
PEOPLE = pd.DataFrame(
    {
        "id": range(150),
        "arm": [ARMS[i % 3] for i in range(150)],
        "site": DRAW.choice(["A", "B"], 150),
        "age": DRAW.integers(40, 80, 150),
    }
)
WORDS = {1: "better", 2: "same", 3: "worse", 4: "much worse"}
SCORES = pd.DataFrame(
    {
        "id": [*range(150)] * 2,
        "visit": ["Week 4"] * 150 + ["Week 8"] * 150,
        "score": DRAW.integers(1, 5, 300),
    }
)
SCORES["word"] = SCORES["score"].map(WORDS)
LAST = {"where": {"visit": "Week 8"}}
BOTH = SCORES[SCORES["visit"] == "Week 8"].merge(PEOPLE, on="id")
STUDY = ts.subject_data(PEOPLE, id="id", by="arm", levels={"arm": ARMS})


def counted(column: str = "score", **words: Any) -> Any:
    return STUDY.table(SCORES, **(LAST | words)).add_count(column)


def samples(data: pd.DataFrame = BOTH) -> list[pd.Series]:
    return [data[data["arm"] == arm]["score"] for arm in ARMS]


def row_means(data: pd.DataFrame, strata: str | None = None) -> float:
    """The test of SAS for row mean scores, written from its formula."""
    total, spread = np.zeros(2), np.zeros((2, 2))
    for _, own in data.groupby(strata) if strata else [("", data)]:
        y, many = own["score"], len(own)
        size = np.array([(own["arm"] == arm).sum() for arm in ARMS[:2]])
        sums = np.array([y[own["arm"] == arm].sum() for arm in ARMS[:2]])
        total += sums - size * y.mean()
        spread += y.var(ddof=1) * (np.diag(size) - np.outer(size, size) / many)
    return float(stats.chi2.sf(total @ np.linalg.solve(spread, total), 2))


def p_values(table: Any) -> pd.DataFrame:
    found = table.numbers
    return found[found["kind"] == "p-value"]


WHOLE = {
    "row means": row_means(BOTH),
    "kruskal-wallis": stats.kruskal(*samples()).pvalue,
    "wilcoxon": stats.kruskal(*samples()).pvalue,
}


@pytest.mark.parametrize("each", [{}, {"each": "variable"}])
@pytest.mark.parametrize("named", [False, "score", "Score"])
@pytest.mark.parametrize("test", WHOLE)
def test_a_column_of_the_records_gets_one_p_value(
    test: str, named: str | bool, each: dict[str, str]
) -> None:
    tests = {named: test} if named else test
    table = counted(labels={"score": "Score"})
    table = table.add_comparison("p-value", tests=tests, **each)
    found = p_values(table)
    assert found["value"].tolist() == [pytest.approx(WHOLE[test])]
    page = only_page(table)
    assert row(page, "Score")[-1] == f"{WHOLE[test]:.3f}"
    assert [row(page, text)[-1] for text in "1234"] == [""] * 4


def test_strata_and_pairs_of_treatments() -> None:
    table = counted().add_comparison("p-value", tests="row means", strata="site")
    want = row_means(BOTH, "site")
    assert p_values(table)["value"].tolist() == [pytest.approx(want)]
    table = counted().add_comparison("p-value", reference="Placebo", tests="wilcoxon")
    placebo, *others = samples()
    assert p_values(table)["value"].tolist() == [
        pytest.approx(stats.mannwhitneyu(one, placebo, method="asymptotic").pvalue)
        for one in others
    ]


def test_each_section_has_its_own_test() -> None:
    table = counted(where=None, row_groups="visit")
    table = table.add_comparison("p-value", tests="row means")
    every = SCORES.merge(PEOPLE, on="id")
    want = [row_means(own) for _, own in every.groupby("visit")]
    assert p_values(table)["value"].tolist() == [pytest.approx(p) for p in want]


@pytest.mark.parametrize("each", [{}, {"each": "row"}])
def test_the_ranks_of_the_numbers_leave_the_categories_alone(
    each: dict[str, str],
) -> None:
    """Then "wilcoxon" is the test of the age, and each score has its usual test."""
    table = counted().add_summary("age", stats="median")
    found = p_values(table.add_comparison("p-value", tests="wilcoxon", **each))
    ages = [PEOPLE[PEOPLE["arm"] == arm]["age"] for arm in ARMS]
    want = [
        stats.chi2_contingency(
            pd.crosstab(BOTH["arm"], BOTH["score"] == score), correction=False
        ).pvalue
        for score in range(1, 5)
    ]
    want.append(stats.kruskal(*ages).pvalue)
    assert found["value"].tolist() == [pytest.approx(p) for p in want]


@pytest.mark.parametrize("named", [False, True])
@pytest.mark.parametrize("test", WHOLE)
def test_each_row_stops_and_names_the_line(test: str, named: bool) -> None:
    tests = {"score": test} if named else test
    stops(
        lambda: counted().add_comparison("p-value", tests=tests, each="row"),
        f"'{test}' compares all categories of score in their order",
        "Leave each= out",
        rf'\.add_comparison\("p-value", tests=\{{"score": "{test}"\}}\)',
        "'chi-square', 'fisher', 'chi-square or fisher' and",
    )


def test_a_category_cannot_have_a_test_that_needs_all() -> None:
    made = counted().add_comparison("p-value", tests={"3": "row means"})
    stops(lambda: made, "'row means' does not fit 3", 'tests={"score": "row means"}')
    alone = STUDY.table().add_count(rows="Old", where={"age": ">60"})
    for test in WHOLE:
        made = alone.add_comparison("p-value", tests=test)
        stops(lambda made=made: made, "fits no row", "ordered categories")


def test_several_values_of_a_subject_have_no_common_test() -> None:
    made = counted("word", where=None).add_comparison("p-value", tests="row means")
    stops(lambda: made, "one value for each subject", "word has several",
          "per_subject= in table",
          "'chi-square', 'fisher', 'chi-square or fisher' and")  # fmt: skip


@pytest.mark.parametrize(
    "said", [{"tests": "row means"}, {"tests": "wilcoxon"},
             {"tests": {"word": "trend"}, "each": "variable", "strata": "site"}],
)  # fmt: skip
def test_text_needs_its_order(said: dict[str, Any]) -> None:
    """The alphabet is none, and a line to copy must not suggest it."""
    made = counted("word").add_comparison("p-value", **said)
    stops(lambda: made, "categories of word", r'levels=\{"word": \["<lowest>"',
          "'better', 'much worse', 'same', 'worse'",
          'Without an order write tests="chi-square"')  # fmt: skip


def test_the_order_of_text_comes_from_levels_or_from_the_column() -> None:
    levels = {"word": [*WORDS.values()]}
    table = counted("word", levels=levels).add_comparison("p-value", tests="row means")
    assert p_values(table)["value"].tolist() == [pytest.approx(WHOLE["row means"])]
    word = pd.Categorical(SCORES["word"], levels["word"], ordered=True)
    table = STUDY.table(SCORES.assign(word=word), **LAST).add_count("word")
    table = table.add_comparison("p-value", tests="wilcoxon")
    assert p_values(table)["value"].tolist() == [pytest.approx(WHOLE["wilcoxon"])]


def test_two_categories_need_no_order() -> None:
    table = STUDY.table().add_count("site")
    table = table.add_comparison("p-value", tests="kruskal-wallis")
    found = [PEOPLE[PEOPLE["arm"] == arm]["site"] == "B" for arm in ARMS]
    want = stats.kruskal(*found).pvalue
    assert p_values(table)["value"].tolist() == [pytest.approx(want)]
