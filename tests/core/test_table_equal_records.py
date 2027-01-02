"""The best value of a subject who has it several times: one of these records counts.

All expected numbers are those of data with one record for each subject.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from table_data import only_page

import tabsummary as ts

R = np.random.default_rng(1)
PEOPLE = pd.DataFrame({"id": range(40), "arm": ["A", "B"] * 20, "age": range(40, 80)})
ALL = PEOPLE[["id"]].merge(pd.DataFrame({"visit": [1, 2, 3]}), how="cross")
ALL["pain"] = R.integers(10, 14, len(ALL)).astype(float)
ALL["weight"] = 60 + ALL["id"] % 7 + ALL["id"] / 10
ALL["died"] = ALL["id"] % 3 // 2
ALL["lab"] = np.where(ALL["visit"] == 2, 1, 0)
BEST = ALL.sort_values("pain", ascending=False).drop_duplicates("id")
"""One record for each subject, with pandas."""
HIGHEST = {"pain": "highest"}


def table(data: pd.DataFrame, **words: Any) -> Any:
    return ts.subject_data(PEOPLE, id="id", by="arm").table(data, **words)


def linear(made: Any, *more: str, **words: Any) -> Any:
    return made.add_model(
        "linear", value="pain", predictors=["arm", "weight", *more], classes=["arm"],
        reference={"arm": "A"}, **words,
    )  # fmt: skip


def survival(made: Any, event: str = "died", **words: Any) -> Any:
    return made.add_survival(
        time="pain", time_unit="days", event={event: 1}, times=[11, 12], **words
    )


def test_several_records_have_the_best_value() -> None:
    best = ALL["pain"] == ALL.groupby("id")["pain"].transform("max")
    assert ALL[best].groupby("id").size().max() > 1


@pytest.mark.parametrize("step", [linear, survival])
def test_one_of_the_equal_records_counts(step: Any) -> None:
    want = only_page(step(table(BEST)))
    for made in (
        step(table(ALL), per_subject=HIGHEST),
        step(table(ALL, per_subject=HIGHEST)),
    ):
        page = only_page(made)
        assert page.rows == want.rows
        assert [*page.notes] == [*want.notes]


def test_a_comparison_counts_each_subject_once() -> None:
    made = [
        survival(one).add_comparison("hazard ratio (ci)", "p-value", reference="A")
        for one in (table(BEST), table(ALL, per_subject=HIGHEST))
    ]
    assert only_page(made[1]).rows == only_page(made[0]).rows


def test_a_variable_that_differs_in_these_records_stops() -> None:
    for make in (
        lambda: linear(table(ALL), "lab", per_subject=HIGHEST),
        lambda: survival(table(ALL), "lab", per_subject=HIGHEST),
    ):
        with pytest.raises(ts.InputError) as error:
            _ = make().pages
        said = str(error.value)
        assert "several records with the chosen value of pain" in said
        assert "lab differs in them" in said and "where=" in said


def test_without_per_subject_several_records_still_stop() -> None:
    for make in (linear, survival):
        with pytest.raises(ts.InputError, match="has 3"):
            _ = make(table(ALL)).pages
