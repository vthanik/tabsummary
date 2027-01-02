"""``.add_missing()``: a column with the number of empty values.

Seven people, counted by hand: age is empty for 1 (A) and 7 (without a group), sex for 3
(B) and 4 (B), and nobody lacks a site.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from table_data import (
    EVENTS,
    VISITS,
    InputError,
    everything,
    labels,
    only_page,
    row,
    rows,
    safety,
    stops,
)

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": [1, 2, 3, 4, 5, 6, 7],
        "arm": ["A", "A", "B", "B", "B", "A", "C"],
        "age": [None, 61, 58, 70, 66, 49, None],
        "sex": ["F", "M", None, None, "F", "F", "M"],
        "site": ["X", "X", "X", "Y", "Y", "Y", "Y"],
        "start": pd.to_datetime(["2020-01-01", None, *["2020-02-01"] * 5]),
    }
)


def table(**words: Any) -> Any:
    return ts.table(PEOPLE, id="id", **{"columns": "arm", **words})


def missing(made: Any) -> dict[str, str]:
    """The first column, by the label of the row."""
    page = only_page(made)
    assert page.columns[0][-1] == "Missing"
    return {k: row(page, k)[0] for k in labels(page) if row(page, k)[0]}


def test_each_variable_has_one_number_over_all_columns() -> None:
    made = table(total=True).add_summary("age").add_count("sex", "site").add_missing()
    assert missing(made) == {"age": "2", "sex": "2", "site": "0"}


def test_the_place_of_the_step_does_not_matter() -> None:
    made = table().add_missing().add_summary("age", stats="mean").add_count("sex")
    assert missing(made) == {"age": "2", "sex": "2"}


def test_the_row_missing_does_not_print_a_second_time_and_100_percent_stays() -> None:
    plain = only_page(table().add_count("sex"))
    page = only_page(table().add_count("sex").add_missing())
    assert "Missing" in labels(plain)
    assert "Missing" not in labels(page)
    for value in ("F", "M"):  # B has three subjects, and one of them is a woman
        assert row(page, value)[1:] == row(plain, value)
    assert row(page, "F")[1:] == ["2 (66.7)", "1 (33.3)", "0"]


def test_the_subjects_with_a_value_are_100_percent_if_the_table_says_so() -> None:
    made = table(denominator="with_value").add_count("sex", stats="n/N (%)")
    page = only_page(made.add_missing())
    assert row(page, "F")[1:] == ["2/3 (66.7)", "1/1 (100)", "0/1"]
    assert row(page, "sex")[0] == "2"


def test_an_empty_value_that_the_user_names_keeps_its_row() -> None:
    levels = {"sex": {"Women": "F", "Men": "M", "Not known": None}}
    page = only_page(table(levels=levels).add_count("sex").add_missing())
    assert row(page, "Not known")[1:] == ["0", "2 (66.7)", "0"]


def test_a_group_that_the_table_leaves_out_is_not_counted() -> None:
    made = table(levels={"arm": ["A", "B"]}).add_summary("age").add_missing()
    assert missing(made) == {"age": "1"}


def test_where_of_a_row_chooses_whose_values_are_missing() -> None:
    made = table().add_summary("age", stats="mean", where={"site": "X"}).add_missing()
    assert missing(made) == {"age": "1"}
    made = table().add_summary("age", stats="mean", where={"age": ">60"}).add_missing()
    assert missing(made) == {"age": "2"}


def test_a_row_with_a_text_has_the_empty_values_of_its_condition() -> None:
    made = table().add_count(rows="Women", where={"sex": "F"}).add_missing()
    assert missing(made) == {"Women": "2"}


def test_a_row_of_everybody_has_no_number() -> None:
    made = table().add_count(rows="All").add_count("sex").add_missing()
    assert missing(made) == {"sex": "2"}


def test_a_heading_that_is_left_out_has_its_number_at_the_first_value() -> None:
    page = only_page(table().add_count("sex", label=False).add_missing())
    assert (row(page, "F")[0], row(page, "M")[0]) == ("2", "")


def test_dates_have_empty_values_too() -> None:
    made = table().add_summary("start", stats=["min", "max"]).add_missing()
    assert missing(made) == {"start": "1"}


def test_each_page_section_and_subgroup_has_its_own_number() -> None:
    pages = table(pages="site").add_summary("age", stats="mean").add_missing().pages
    assert [row(p, "age")[0] for p in pages] == ["1", "1"]
    for word in ("row_groups", "subgroups"):
        made = table(**{word: "site"}).add_count("sex").add_missing()
        found = [cells[0] for cells in rows(only_page(made), "sex")]
        assert found == [*["2"] * (word == "subgroups"), "1", "1"]


def test_each_block_has_its_own_number() -> None:
    age = table().add_summary("age", stats="mean")
    made = ts.concat({"One": age, "Two": table().add_count("sex")})
    assert missing(made.add_missing()) == {"age": "2", "sex": "2"}


def test_statistics_in_columns_have_the_number_before_them() -> None:
    made = table(columns="arm", stats_in_columns=True).add_summary(
        "age", stats=["n", "mean"]
    )
    assert missing(made.add_missing()) == {"age": "2"}


def test_a_step_that_goes_on_below_the_same_heading_has_no_second_number() -> None:
    made = table().add_summary("age", stats=["n", "mean"])
    made = made.add_summary("age", stats=["min", "max"]).add_missing()
    found = [cells[0] for _, cells in only_page(made).rows]
    assert found == ["2", "", "", "", ""]


def test_a_comparison_stands_behind_and_looks_at_the_same_values() -> None:
    plain = table(levels={"arm": ["A", "B"]}).add_count("sex")
    plain = plain.add_comparison("p-value")
    both = plain.add_missing()
    turned = table(levels={"arm": ["A", "B"]}).add_count("sex").add_missing()
    turned = turned.add_comparison("p-value")
    for made in (both, turned):
        page = only_page(made)
        assert [c[-1].split("\n")[0] for c in page.columns] == [
            "Missing", "A", "B", "p-value",
        ]  # fmt: skip
        assert row(page, "sex")[-1] == row(only_page(plain), "sex")[-1] != ""


def test_the_subjects_with_an_event_are_those_who_are_counted() -> None:
    """Everybody with an event has a weight. S09, who has none, is not in this row."""
    made = safety().table(EVENTS).add_summary("weight", stats="mean").add_missing()
    assert missing(made) == {"weight": "0"}
    assert "only the subjects with a record are counted" in everything(only_page(made))
    made = safety().table().add_summary("weight", stats="mean").add_missing()
    assert missing(made) == {"weight": "1"}


def test_the_number_can_be_explained_and_read() -> None:
    made = table().add_summary("age").add_missing("Is null")
    said = made.explain("age", "Is null")
    assert "Counts 2 subjects without a value of age." in str(said)
    assert [*said.records["id"]] == [1, 7]
    own = made.numbers.query("kind == 'missing'")
    assert [*own[["column", "statistic", "value", "denominator"]].iloc[0]] == [
        "age", "missing", 2, 7,
    ]  # fmt: skip


def test_rows_that_stand_for_no_single_column_stop() -> None:
    events = safety().table(EVENTS)
    stops(lambda: events.add_count("term").add_missing(), "term", "several values")
    stops(
        lambda: events.add_count(rows="Any", where={"serious": "Y"}).add_missing(),
        "serious", "several values",
    )  # fmt: skip
    values = safety().table(VISITS, row_groups=["param", "visit"])
    stops(lambda: values.add_summary("value").add_missing(), "value", '"missing"')
    both = {"sex": "F", "site": "X"}
    stops(lambda: table().add_count(rows="A", where=both).add_missing(), "sex and site")
    stops(lambda: table().add_count("site", inside="sex").add_missing(), "sex and site")


def test_places_without_a_right_number_stop() -> None:
    stops(
        lambda: table(variables_in_columns=True).add_summary("age").add_missing(),
        "variables_in_columns=True", 'stats=."missing"',
    )  # fmt: skip
    own: Any = {"data": EVENTS, "count_rows": True, "label": "Events"}
    rows = safety().table().add_count("sev", **own)
    stops(lambda: rows.add_missing(), "does not count subjects")
    finished = pd.DataFrame({"label": ["AUC"], "auc": [1.5]})
    step = ts.table().add_numbers(finished, rows="label", stats="{auc:.1f}")
    stops(lambda: step.add_missing(), "without data")
    inside = table(columns=False).add_numbers(finished, rows="label", stats="{auc:.1f}")
    stops(lambda: inside.add_missing(), "other rows")


@pytest.mark.parametrize("wrong", ["", " ", None, 5])
def test_the_heading_is_a_text(wrong: Any) -> None:
    with pytest.raises(InputError, match="write the label of the column"):
        table().add_missing(wrong)


def test_two_columns_with_one_name_stop() -> None:
    made = table().add_summary("age").add_missing("A")
    stops(lambda: made, "column 'A' already")
    stops(lambda: table().add_missing().add_missing("Is null"), "already")


def test_a_comparison_keeps_its_headings_beside_this_column() -> None:
    """Only a second comparison makes it say "adjusted for age" above its columns."""
    made = safety().table().add_summary("weight", stats="mean")
    made = made.add_comparison("difference (ci)", reference="Placebo", covariates="age")
    both = only_page(made.add_missing()).columns
    assert both[1:] == only_page(made).columns


def test_a_column_that_is_empty_for_everybody_keeps_its_row() -> None:
    data = PEOPLE.assign(nobody=None)
    made = ts.table(data, id="id", columns="arm").add_count("nobody")
    assert row(only_page(made.add_missing()), "nobody")[0] == "7"
    page = only_page(made.add_count("sex").add_missing())
    assert row(page, "nobody")[0] == "7"
    assert row(page, "sex")[0] == "2"


def test_subjects_are_counted_and_not_rows() -> None:
    events = pd.DataFrame({"id": [1, 3, 3, 3, 4], "term": "Rash"})
    made = ts.subject_data(PEOPLE, id="id", by="arm").table(events)
    page = only_page(made.add_count("sex").add_missing())
    assert row(page, "sex")[0] == "2"


def test_a_column_that_is_empty_in_these_rows_keeps_its_heading() -> None:
    """Nobody at age 58 or 70 in group B has a sex. Without the step nothing prints."""
    made = table().add_count("sex", where={"id": [3, 4]})
    assert row(only_page(made.add_missing()), "sex")[0] == "2"
    assert "sex" not in labels(only_page(made))
