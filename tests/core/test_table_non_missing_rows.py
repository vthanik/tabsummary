"""``denominator="with_value"`` for rows of ``rows=`` and ``where=``.

100 % is the subjects with a value in each column of the condition. All expected
numbers are counted with pandas, or by hand.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from table_data import n_percent, only_page, row, stops

import tabsummary as ts

KNOWN = "with_value"

# 2520 subjects: 78 with the disease, 1456 without it, and 986 nobody asked. Of the
# first 1534 the smoking of 34 is unknown.
WIDE = pd.DataFrame(
    {
        "com": [1.0] * 78 + [0.0] * 1456 + [None] * 986,
        "smoke": [1.0] * 30 + [None] * 34 + [0.0] * 2456,
        "arm": ["A", "B"] * 1260,
        "id": range(2520),
    }
)


def share(hit: pd.Series, known: pd.Series) -> str:
    count, whole = int((hit & known).sum()), int(known.sum())
    return n_percent(count, whole).replace(" ", f"/{whole} ", 1)


def table(**words: Any) -> Any:
    return ts.table(WIDE, id="id", count_stats="n/N (%)", **words)


@pytest.mark.parametrize(
    "step",
    [
        {"rows": {"Disease": {"com": 1}}},
        {"rows": "Disease", "where": {"com": 1}},
    ],
)
def test_a_row_with_a_condition_has_the_subjects_with_a_value_as_100_percent(
    step: dict[str, Any],
) -> None:
    for made in (
        table(denominator=KNOWN).add_count(**step),
        table().add_count(**step, denominator=KNOWN),
    ):
        page = only_page(made)
        assert row(page, "Disease") == ["78/1534 (5.1)"]  # not 78 of 2520, 3.1
        assert "Percentages: 100 % is the subjects with a value of com." in page.notes
        number = made.numbers.query("statistic == 'percent'").iloc[0]
        assert (number["count"], number["denominator"]) == (78, 1534)


def test_each_treatment_has_its_own_subjects_with_a_value() -> None:
    page = only_page(
        table(columns="arm", denominator=KNOWN).add_count(rows={"Disease": {"com": 1}})
    )
    hit, known = WIDE["com"] == 1, WIDE["com"].notna()
    want = [share(hit & (WIDE["arm"] == a), known & (WIDE["arm"] == a)) for a in "AB"]
    assert row(page, "Disease") == want


def test_every_column_of_the_condition_must_have_a_value() -> None:
    made = table(denominator=KNOWN).add_count(
        rows={"Both": {"com": 1, "smoke": 1}, "Disease": {"com": 1}}
    )
    page = only_page(made)
    hit = (WIDE["com"] == 1) & (WIDE["smoke"] == 1)
    both = WIDE["com"].notna() & WIDE["smoke"].notna()
    assert row(page, "Both") == [share(hit, both)] == ["30/1500 (2.0)"]
    assert row(page, "Disease") == ["78/1534 (5.1)"]
    said = [one for one in page.notes if "100 %" in one]
    assert said == [
        "Both: 100 % is the subjects with a value of com and smoke.",
        "Disease: 100 % is the subjects with a value of com.",
    ]


def test_the_where_of_the_call_belongs_to_the_condition() -> None:
    page = only_page(
        table().add_count(
            rows={"Disease": {"com": 1}}, where={"smoke": 0}, denominator=KNOWN
        )
    )
    hit = (WIDE["com"] == 1) & (WIDE["smoke"] == 0)
    both = WIDE["com"].notna() & WIDE["smoke"].notna()
    assert row(page, "Disease") == [share(hit, both)]


def test_a_row_without_a_condition_keeps_all_subjects() -> None:
    page = only_page(
        table(denominator=KNOWN).add_count(rows={"All": {}, "Disease": {"com": 1}})
    )
    assert row(page, "All") == ["2520/2520 (100)"]
    assert row(page, "Disease") == ["78/1534 (5.1)"]
    assert "Disease: 100 % is the subjects with a value of com." in page.notes
    stops(
        lambda: table().add_count(rows="All", denominator=KNOWN),
        "needs a variable or a condition",
    )


@pytest.mark.parametrize("want", ["!=1", None, ["!=1", "!=0"], [0, None]])
def test_a_condition_that_counts_empty_values_has_no_such_percentage(want: Any) -> None:
    for make in (
        lambda: table(denominator=KNOWN).add_count(rows={"No": {"com": want}}),
        lambda: table().add_count(rows="No", where={"com": want}, denominator=KNOWN),
    ):
        stops(make, "counts an empty value of com", 'denominator="column_n"')


def test_the_message_is_true_without_an_empty_value_too() -> None:
    """Nobody has an empty arm, so the message does not say that there is one."""
    made = table(denominator=KNOWN)
    with pytest.raises(ts.InputError, match="counts an empty value of arm") as error:
        _ = made.add_count(rows={"B": {"arm": "!=A"}}).pages
    assert "the empty values of arm" not in str(error.value)


def test_a_condition_without_the_empty_values_can_be_written() -> None:
    page = only_page(
        table(denominator=KNOWN).add_count(rows={"No": {"com": ["!=1", "not missing"]}})
    )
    assert row(page, "No") == ["1456/1534 (94.9)"]


def test_explain_says_whose_value_it_is() -> None:
    made = table(denominator=KNOWN).add_count(rows={"Disease": {"com": 1}})
    said = made.explain("Disease").text
    assert "100 % is 1534 subjects: the subjects with a value" in said
    assert "without a value of com" not in said


def test_a_comparison_takes_the_same_100_percent() -> None:
    made = (
        table(columns="arm", denominator=KNOWN)
        .add_count(rows={"Disease": {"com": 1}})
        .add_comparison("difference", reference="A")
    )
    own = WIDE[WIDE["com"].notna()].groupby("arm")["com"].mean()
    found = made.numbers.query("statistic == 'difference'")["value"].iloc[0]
    assert found == pytest.approx(100 * (own["B"] - own["A"]))


def test_a_rate_row_has_the_same_100_percent() -> None:
    people = pd.DataFrame(
        {
            "id": range(6), "days": 365.25,
            "fell": [1, 1, 0, 0, None, None],
        }
    )  # fmt: skip
    page = only_page(
        ts.table(people, id="id", denominator=KNOWN).add_rate(
            rows="Fell", where={"fell": 1}, count="subjects", time="days",
            time_unit="days", stats="n/N (%)",
        )
    )  # fmt: skip
    assert row(page, "Fell") == ["2/4 (50.0)"]


def test_the_value_of_a_visit_is_that_of_the_visit() -> None:
    visits = pd.DataFrame(
        {
            "id": [1, 2, 3, 4, 1, 2, 3, 4],
            "visit": ["Week 2"] * 4 + ["Week 4"] * 4,
            "pain": [1, 0, 0, None, 1, 1, None, None],
        }
    )
    made = ts.table(visits, id="id", row_groups="visit", denominator=KNOWN)
    page = only_page(made.add_count(rows={"Pain": {"pain": 1}}, stats="n/N (%)"))
    cells = [cell for _, own in page.rows for cell in own if cell]
    assert cells == ["1/3 (33.3)", "2/2 (100)"]


@pytest.mark.parametrize("rows", [3, 4])
def test_more_than_three_notes_are_one(rows: int) -> None:
    data = WIDE.assign(**{f"v{i}": WIDE["com"] for i in range(rows)})
    made = ts.table(data, id="id", denominator=KNOWN, labels={"v0": "Pain"})
    page = only_page(made.add_count(rows={f"R{i}": {f"v{i}": 1} for i in range(rows)}))
    said = "100 % is the subjects with a value of"
    assert page.notes == (
        ["Percentages: 100 % is the subjects with a value."] if rows > 3
        else [f"R0: {said} Pain.", f"R1: {said} v1.", f"R2: {said} v2."]
    )  # fmt: skip
