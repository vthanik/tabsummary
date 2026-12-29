"""Another interval for the percents of a table."""

import pandas as pd
import pytest

import tabular_summary as ts
from tabular_summary import InputError

PEOPLE = pd.DataFrame(
    {
        "id": range(1, 21),
        "arm": ["A"] * 10 + ["B"] * 10,
        "sex": ["F"] * 3 + ["M"] * 7 + ["F"] * 10,
        "week": [1] * 20,
        "w": [1.0] * 20,
    }
)
EVENTS = pd.DataFrame({"id": [1, 1, 2, 3, 11], "term": ["Pain"] * 5})
# R: binom.test(3, 10)$conf.int, prop.test(3, 10, correct = FALSE)$conf.int
EXACT, WILSON = "3(6.7,65.2)", "3(10.8,60.3)"
CELL = "n (ci)"


def text(table):
    return str(table).replace(" ", "")  # numbers line up with spaces


def tables():
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    yield people.summary(["sex"])
    yield people.counts(EVENTS, {"term": "Term"})
    yield people.over_time(PEOPLE, "sex", time="week")
    yield ts.crosstab(PEOPLE, rows="arm", columns="sex", percent_of="arm")


@pytest.mark.parametrize("at", range(4))
def test_every_table_takes_the_interval_that_was_asked_for(at):
    table = list(tables())[at].stats(categories=CELL)
    assert WILSON in text(table)
    assert "95% CI for percentages: Wilson." in table.notes
    exact = table.stats(percent_ci="exact")
    assert EXACT in text(exact) and WILSON not in text(exact)
    assert "95% CI for percentages: Clopper-Pearson." in exact.notes
    assert "95% CI for percentages: Wilson." not in exact.notes
    low = exact.numbers[exact.numbers["statistic"] == "percent ci low"]
    assert set(low["method"]) == {"Clopper-Pearson"}
    assert low["value"].round(3).eq(6.674).any()


def test_the_last_one_wins_and_it_holds_for_all_tables_of_the_subjects():
    people = ts.subject_data(PEOPLE, id="id", by="arm").stats(percent_ci="exact")
    table = people.summary(["sex"]).stats(categories=CELL)
    assert EXACT in text(table)
    assert WILSON in text(table.stats(percent_ci="wilson"))


def test_an_unknown_interval_stops_and_lists_the_known_ones():
    with pytest.raises(InputError, match="percent_ci= must be one of 'wilson'"):
        ts.summary(PEOPLE, ["sex"], by="arm").stats(percent_ci="clopper")


def test_it_says_when_it_changes_nothing():
    with pytest.warns(UserWarning, match="percent_ci"):
        str(ts.summary(PEOPLE, ["sex"], by="arm").stats(percent_ci="exact"))


def test_a_weighted_table_has_its_own_interval():
    table = ts.summary(PEOPLE, ["sex"], by="arm", weights="w")
    with pytest.raises(InputError, match="survey"):
        str(table.stats(categories=CELL).stats(percent_ci="exact"))
