"""A comparison of rows that are not there today prints what the table prints."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from scipy import stats
from table_data import stops

import tabsummary as ts

ARMS = ["Placebo", "Low", "High"]
DRAW = np.random.default_rng(5)
PEOPLE = pd.DataFrame(
    {
        "id": range(60),
        "arm": [ARMS[i % 3] for i in range(60)],
        "sex": [*"FM"] * 30,
        "age": DRAW.integers(40, 80, 60),
        "days": DRAW.integers(10, 90, 60),
    }
)
EVENTS = pd.DataFrame(
    {
        "id": [*range(0, 30), *range(40, 46)],
        "class": ["Skin"] * 30 + ["Head"] * 6,
        "term": ["Rash"] * 30 + ["Headache"] * 6,
    }
)
STUDY = ts.subject_data(PEOPLE, id="id", by="arm", levels={"arm": ARMS})
RARE = {"at_least": "90%"}
DIFF, P = "difference (ci)", "p-value"


def events(*names: str, rows: Any = None, data: Any = EVENTS, **words: Any) -> Any:
    table = STUDY.table(data, **words)
    return table.add_count(*(names or ("term",)), **(RARE if rows is None else rows))


def rates() -> Any:
    return STUDY.table(EVENTS).add_rate(
        "term", count="subjects", time="days", time_unit="days", **RARE
    )


TABLES = {
    "terms": events,
    "terms in classes": lambda: events(rows={"inside": "class", **RARE}),
    "no records": lambda: events(rows={}, data=EVENTS[:0]),
    "row_groups": lambda: events(row_groups="sex"),
    "sections of records": lambda: events(row_groups="class"),
    "pages": lambda: events(pages="class"),
    "a column of the subjects": lambda: STUDY.table().add_count("sex", **RARE),
    "two blocks": lambda: ts.concat({
        "Events": STUDY.table(EVENTS).add_count("term", **RARE),
        "People": STUDY.table().add_count("sex", **RARE),
    }),
    "subgroups": lambda: events(subgroups=["sex"]),
}  # fmt: skip
COMPARISONS: dict[str, tuple[tuple[str, ...], dict[str, Any]]] = {
    "difference": ((DIFF,), {"reference": "Placebo"}),
    "p": ((P,), {}),
    "all": ((DIFF, "odds ratio (ci)", P), {"reference": "Placebo", "p_adjust": "holm"}),
    "one pair": (
        (DIFF, P),
        {"reference": "Placebo", "groups": "High", "tests": "fisher"},
    ),
    "strata": (("risk ratio (ci)", P), {"reference": "Placebo", "strata": "sex"}),
    "own test": ((P,), {"tests": lambda values: 0.5}),
}


@pytest.mark.parametrize("words", COMPARISONS)
@pytest.mark.parametrize("name", TABLES)
def test_the_table_prints_as_without_the_comparison(name: str, words: str) -> None:
    asked, more = COMPARISONS[words]
    table = TABLES[name]()
    assert str(table.add_comparison(*asked, **more)) == str(table)


@pytest.mark.parametrize(
    ("table", "asked", "more"),
    [
        (rates, ("rate ratio (ci)", P), {"reference": "Placebo"}),
        (rates, (DIFF,), {"reference": "Placebo"}),
        (events, (P,), {"tests": {"term": "fisher"}}),
        (events, (P,), {"tests": {"Rash": "fisher"}}),
        (events, (P,), {"tests": "wilcoxon"}),
        (events, (P,), {"each": "row"}),
        (TABLES["subgroups"], (DIFF, "interaction p-value"), {"reference": "Placebo"}),
    ],
)
def test_other_words_wait_for_their_rows_too(table: Any, asked: Any, more: Any) -> None:
    assert str(table().add_comparison(*asked, **more)) == str(table())


@pytest.mark.parametrize(
    ("asked", "more", "said"),
    [
        (("hazard ratio (ci)",), {"reference": "Placebo"}, "does not fit this table"),
        ((P,), {"tests": "log-rank"}, "'log-rank' fits no row"),
        ((P,), {"tests": {"trem": "fisher"}}, "tests= names 'trem'"),
        (("adjusted mean",), {"covariates": "age"}, "this table shows no mean"),
    ],
)
def test_a_word_that_never_fits_still_stops(asked: Any, more: Any, said: str) -> None:
    stops(lambda: events().add_comparison(*asked, **more), said)


def test_the_rows_that_are_there_are_compared() -> None:
    """The ratio waits for an adverse event, and the age has its difference."""
    table = events().add_summary("age", stats="mean")
    table = table.add_comparison(
        "odds ratio (ci)", DIFF, reference="Placebo", groups="High"
    )
    found = table.numbers
    found = found[found["kind"] == "comparison"]
    own = PEOPLE[PEOPLE["id"].isin(EVENTS["id"])].groupby("arm")["age"].mean()
    want = own["High"] - own["Placebo"]
    assert found[found["statistic"] == "difference"]["value"].tolist() == [
        pytest.approx(want)
    ]
    assert "Odds ratio" not in str(table)


@pytest.mark.parametrize("words", [{"pages": "class"}, {"row_groups": "class"}])
def test_an_empty_page_has_the_columns_of_the_others(words: dict[str, str]) -> None:
    table = events(rows={"at_least": "40%"}, **words)
    table = table.add_comparison(DIFF, P, reference="Placebo")
    found = table.numbers
    found = found[found["kind"] == "p-value"]
    counts = [[10, 10], [10, 10]]
    p = stats.chi2_contingency(counts, correction=False).pvalue
    assert found["value"].tolist() == [pytest.approx(p)] * 2
    assert found["level"].tolist() == ["Rash"] * 2
    if "pages" in words:
        pages = [page.columns for page in table.pages]
        assert len(pages) == 2 and pages[0] == pages[1]
        assert str(table).count("No data") == 1
