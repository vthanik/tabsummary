"""Steps of a table that change its look or stop: decimals, wrong names, at risk."""

from __future__ import annotations

from table_data import EVENTS, only_page, row, rows, safety, stops

import tabsummary as ts


def test_the_decimals_of_one_statistic() -> None:
    table = safety().table().add_summary("age", stats=["n", "mean (sd)"])
    # Placebo 60, 65, 70, 81: mean 69, sd 8.98; Drug 62, 71, 68, 55, 74: 66, 7.58
    assert row(only_page(table), "Mean (SD)") == ["69.0 (8.98)", "66.0 (7.58)"]
    changed = table.precision(mean=".0f", sd=".1f")
    assert row(only_page(changed), "Mean (SD)") == ["69 (9.0)", "66 (7.6)"]
    # the first table stays as it was
    assert row(only_page(table), "Mean (SD)") == ["69.0 (8.98)", "66.0 (7.58)"]


def test_the_decimals_of_one_row() -> None:
    table = safety().table().add_summary("age", "weight", stats="mean")
    page = only_page(table.precision(rows="weight", mean=".3f"))
    assert row(page, "age") == ["69.0", "66.0"]
    # 60.5, 72.1, 80.0, 65.3 and 90.1, 55.0, 61.3, 70.2
    assert row(page, "weight") == ["69.475", "69.150"]
    # a later step wins for its row, and the general one for all others
    page = only_page(table.precision(rows="weight", mean=".3f").precision(mean=".0f"))
    assert row(page, "age") == ["69", "66"]
    assert row(page, "weight") == ["69.475", "69.150"]


def test_the_decimals_of_one_section() -> None:
    table = safety().table(row_groups="sex").add_summary("age", stats="mean")
    page = only_page(table.precision(rows={"sex": "M"}, mean=".2f"))
    # F: 60, 65 and 62, 71, 68; M: 70, 81 and 55, 74
    assert rows(page, "age") == [["62.5", "67.0"], ["75.50", "64.50"]]


def test_decimals_of_a_row_that_does_not_exist_stop() -> None:
    table = safety().table().add_summary("age", stats="mean")
    stops(lambda: table.precision(rows="wieght", mean=".3f"), "no row fits")


def test_a_wrong_step_stops_and_names_the_right_one() -> None:
    table = safety().table(EVENTS)
    assert not hasattr(table, "footnote")
    for wrong, right in {
        "footnote": "add_footnote",
        "add_p": "add_comparison",
        "header": "column_headers",
        "adcount": "add_count",
    }.items():
        stops(lambda wrong=wrong: getattr(table, wrong), right)


def test_a_fault_inside_the_table_is_not_a_missing_step() -> None:
    class Broken(ts.Table):
        @property
        def pages(self) -> list[object]:
            raise AttributeError("the real reason")

    broken = object.__new__(Broken)
    try:
        _ = broken.pages
    except AttributeError as fault:
        assert str(fault) == "the real reason"


def test_a_subject_with_the_event_who_is_not_at_risk_is_said() -> None:
    page = only_page(
        safety()
        .table(EVENTS)
        .add_count(
            rows="Rash",
            where={"term": "Rash"},
            at_risk={"Rash": {"sex": "F"}},
            stats="n/N (%)",
        )
    )
    # Rash: S01 F, S05 F, S08 M. Women: 2 and 3.
    assert row(page, "Rash") == ["1/2 (50.0)", "1/3 (33.3)"]
    assert any("Rash: 1 subject with it is not at risk" in n for n in page.notes)
