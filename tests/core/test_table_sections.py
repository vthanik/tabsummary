"""What the sections of a table share: decimals, limits, and rows without a value.

Two laboratory tests at three visits, four subjects. Baseline has no change. The means
and standard deviations below are done by hand.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
from table_data import EVENTS, SUBJECTS, labels, row, rows, safety, stops

import tabsummary as ts

VALUES = {
    # test: visit -> the values of S01, S02 (Placebo), S05, S06 (Drug)
    "Calcium": {
        "Baseline": (2.31, 2.41, 2.25, 2.35),
        "Week 4": (2.33, 2.40, 2.20, 2.34),
        "Week 8": (2.61, 2.81, 2.75, 2.85),
    },
    "Protein": {
        "Baseline": (70.0, 74.0, 71.0, 69.0),
        "Week 4": (71.0, 76.0, 71.0, 70.0),
        "Week 8": (99.0, 95.0, 97.0, 90.0),
    },
}


def lab() -> pd.DataFrame:
    out = []
    for test, visits in VALUES.items():
        for number, (visit, values) in enumerate(visits.items()):
            for who, value, base in zip(
                ("S01", "S02", "S05", "S06"), values, visits["Baseline"], strict=True
            ):
                change = None if number == 0 else round(value - base, 2)
                out.append((who, test, visit, 4 * number, value, change))
    return pd.DataFrame(out, columns=["id", "test", "visit", "week", "value", "change"])


def labs(**words: Any) -> Any:
    said = {"row_groups": ["test", "visit"], "levels": {"visit": "week"}, **words}
    return safety().table(lab(), **said)


def test_the_visits_of_a_test_have_the_same_decimals() -> None:
    # Calcium has 2 decimals, the change at week 4 is 0.02, -0.01, -0.05, -0.01. Alone
    # it would get more decimals than the change at week 8.
    page = labs().add_summary("value", "change", stats="mean").pages[0]
    assert rows(page, "value") == [
        ["2.36", "2.30"], ["2.37", "2.27"], ["2.71", "2.80"],
        ["72.0", "70.0"], ["73.5", "70.5"], ["97.0", "93.5"],
    ]  # fmt: skip
    # a change has the decimals of its value
    assert rows(page, "change") == [
        ["0.01", "-0.03"], ["0.35", "0.50"], ["1.5", "0.5"], ["25.0", "23.5"],
    ]  # fmt: skip


def test_a_change_alone_has_the_same_decimals_at_all_visits() -> None:
    page = labs().add_summary("change", stats="mean").pages[0]
    cells = [cell for _, own in page.rows for cell in own if cell]
    assert {len(cell.split(".")[1]) for cell in cells[:4]} == {3}
    assert {len(cell.split(".")[1]) for cell in cells[4:]} == {1}


def test_one_section_for_each_test_keeps_its_own_decimals() -> None:
    page = (
        labs(row_groups="test", where={"visit": "Baseline"})
        .add_summary("value", stats="mean")
        .pages[0]
    )
    assert row(page, "Calcium") == ["2.36", "2.30"]
    assert row(page, "Protein") == ["72.0", "70.0"]


def test_the_visits_of_the_only_test_have_the_same_decimals() -> None:
    data = lab()[lambda d: d["test"] == "Protein"]
    data["value"] = data["value"] + 3  # 100 lies between two visits: 98 and 102
    page = (
        safety()
        .table(data, row_groups="visit", levels={"visit": "week"})
        .add_summary("value", stats="mean (sd)")
        .pages[0]
    )
    means = [cell.split(" ")[0] for _, cells in page.rows for cell in cells]
    assert {len(mean.split(".")[1]) for mean in means} == {1}


def test_a_value_that_is_never_measured_at_a_visit_has_no_row() -> None:
    classes = {"Up": ">0", "Not up": "<=0"}
    page = (
        labs(levels={"visit": "week", "change": classes}, denominator="with_value")
        .add_count("value", stats="n")
        .add_count("change", stats="n/N (%)")
        .pages[0]
    )
    # 2 tests with 2 visits after baseline, and nothing at baseline
    assert len(rows(page, "Up")) == len(rows(page, "Not up")) == 4
    assert rows(page, "Up")[0] == ["1/2 (50.0)", "0/2"]


def test_a_value_that_is_never_measured_at_a_visit_has_an_empty_cell() -> None:
    table = labs(columns="arm", variables_in_columns=True).add_summary(
        "value", "change", stats=["n", "mean"]
    )
    page = table.pages[0]
    assert rows(page, "n")[0] == ["2", "", "2", ""]
    assert rows(page, "Mean")[0] == ["2.36", "", "2.30", ""]
    assert rows(page, "n")[1] == ["2", "2", "2", "2"]


def test_a_named_row_for_missing_values_always_prints() -> None:
    classes = {"Up": ">0", "Not up": "<=0", "Missing": None}
    page = (
        labs(levels={"visit": "week", "change": classes}, denominator="with_record")
        .add_count("change", stats="n/N (%)")
        .pages[0]
    )
    assert rows(page, "Missing")[0] == ["2/2 (100)", "2/2 (100)"]
    assert len(rows(page, "Missing")) == 6


def test_a_visit_that_where_leaves_out_does_not_print() -> None:
    page = labs(where={"week": [0, 8]}).add_summary("value", stats="mean").pages[0]
    assert "Week 4" not in labels(page)
    assert "Week 8" in labels(page)
    # a visit that is named prints, also without a record
    words = {"row_groups": "visit", "levels": {"visit": ["Baseline", "Week 12"]}}
    page = labs(**words, where={"test": "Protein"}).add_count("value", stats="n")
    assert "Week 12" in labels(page.pages[0])


def test_a_value_of_nobody_in_the_row_step_prints_only_if_it_is_named() -> None:
    old = {"age": ">80"}  # S04 alone, a man from Asia
    page = safety().table().add_count("region", where=old).pages[0]
    assert labels(page) == ["Asia"]
    named = safety().table(levels={"region": ["Asia", "Europe"]})
    assert labels(named.add_count("region", where=old).pages[0]) == ["Asia", "Europe"]


def test_a_limit_belongs_to_the_term_and_not_to_the_severity_below_it() -> None:
    order = ["MILD", "MODERATE", "SEVERE"]
    table = safety().table(EVENTS, per_subject={"sev": order})
    page = table.add_count("sev", inside="term", at_least="40%").pages[0]
    # Placebo 4, Drug 5: Rash 1 and 2, Itching 2 and 0, Headache 2 and 3, Dizziness 1, 1
    assert row(page, "Rash") == ["1 (25.0)", "2 (40.0)"]
    assert row(page, "Itching") == ["2 (50.0)", "0"]
    # one severe Rash is 25 %, and it still prints
    assert rows(page, "SEVERE") == [["0", "1 (20.0)"], ["1 (25.0)", "0"]]
    assert "Dizziness" not in str(page.rows)


def test_a_number_in_a_message_has_no_quotes() -> None:
    data = EVENTS.assign(count=1)
    stops(
        lambda: safety().table(data, where={"count": 0}).add_count("term"),
        "count never holds 0. It holds 1.",
        r"'count': \[1, 0\]",
    )
    assert ts.subject_data(SUBJECTS, id="id", where={"sex": "F"}).n == 6


def test_cumulative_numbers_add_the_rows_above() -> None:
    people = pd.DataFrame(
        {
            "arm": ["A"] * 6 + ["B"] * 2,
            "month": ["Jan", "Jan", "Feb", "Mar", "Mar", None, "Feb", "Feb"],
        }
    )
    table = ts.table(
        people, one_row_per_subject=True, columns="arm", stats_in_columns=True,
        denominator="with_value",
        levels={"month": ["Jan", "Feb", "Mar"]},
    )  # fmt: skip
    counted = table.add_count("month", stats=["n", "cumulative n", "cumulative %"])
    page = counted.pages[0]
    assert row(page, "Jan") == ["2", "2", "40.0", "0", "0", "0"]
    assert row(page, "Feb") == ["1", "3", "60.0", "2", "2", "100"]
    assert row(page, "Mar") == ["2", "5", "100", "0", "2", "100"]


def test_a_subject_in_two_rows_counts_once_in_a_cumulative_number() -> None:
    table = (
        safety().table(EVENTS).add_count("term", stats="cumulative n (cumulative %)")
    )
    page = table.pages[0]
    # Dizziness S04, S07; Headache S01, S03, S05, S06, S07; Itching S02, S03; Rash
    assert [cells for _, cells in page.rows] == [
        ["1 (25.0)", "1 (20.0)"], ["3 (75.0)", "3 (60.0)"],
        ["4 (100)", "3 (60.0)"], ["4 (100)", "4 (80.0)"],
    ]  # fmt: skip


def test_cumulative_numbers_need_all_rows_and_one_100_percent() -> None:
    table = safety().table(EVENTS)
    stats = "cumulative %"
    stops(lambda: table.add_count(rows="Any event", stats=stats), "name one")
    stops(lambda: table.add_count("term", stats=stats, at_least=2), "at_least=")
    stops(
        lambda: table.add_count("term", stats=stats, denominator="row_total"),
        "same 100 %",
    )
