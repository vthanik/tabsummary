"""``label=`` in ``.add_survival()`` and ``.add_numbers()``.

The times are the ages of the subjects in ``table_data.py``, and stage IV is the event.
"""

from typing import Any

import pandas as pd
import pytest
from table_data import SUBJECTS, only_page, row, safety, stops
from test_table_label import printed

import tabsummary as ts

WAY: dict[str, Any] = {
    "time": "age", "time_unit": "days", "event": {"stage": "IV"},
    "stats": ["events (%)", "median", "min, max"],
}  # fmt: skip
OWN = pd.DataFrame(
    {"text": ["AUC", "AUC"], "arm": ["Placebo", "Drug"], "value": [9.64, 7.0]}
)
NUMBERS: dict[str, Any] = {"rows": "text", "columns": "arm", "stats": "{value:.1f}"}


def survival(**words: Any) -> Any:
    return safety().table(labels={"age": "From labels="}).add_survival(**WAY | words)


def test_the_label_stands_above_all_rows_with_the_unit() -> None:
    plain, named = survival(), survival(label="Overall survival")
    assert printed(named) == [
        "Overall survival, days", "  Events, n (%)", "  Median", "  Min, Max",
    ]  # fmt: skip
    assert "From labels=" in str(plain)
    assert "From labels=" not in str(named)
    below = [cells for _, cells in only_page(named).rows[1:]]
    assert below == [x for _, x in only_page(plain).rows if any(x)]
    assert printed(survival(label="Survival in days"))[0] == "Survival in days"


def test_one_statistic_stands_in_the_row_of_the_label() -> None:
    """As a text. In a list it has a row of its own below the label."""
    assert printed(survival(label="OS", stats="median")) == ["OS, days"]
    assert printed(survival(label="OS", stats=["median"])) == ["OS, days", "  Median"]
    assert printed(survival(label="OS", stats="events (%)")) == ["OS"]
    count = survival(label="OS", stats=["events (%)"])
    assert printed(count) == ["OS", "  Events, n (%)"]
    at = survival(label="OS", stats="event-free", times=[60])
    assert printed(at) == ["OS", "  Event-free, %", "    At 60 days"]


def test_without_a_line_each_time_says_its_unit() -> None:
    table = survival(label=False, stats=["events (%)", "median", "ci", "min, max"])
    assert [x for x in printed(table) if x] == [
        "Events, n (%)", "Median, days", "  95% CI", "Min, Max, days",
    ]  # fmt: skip
    assert "From labels=" not in str(table)
    assert printed(survival(label=False, stats="median")) == ["Median, days"]


def test_the_label_stands_above_the_sections_of_the_step() -> None:
    rows = ["    Events, n (%)", "    Median, days", "    Min, Max, days"]
    assert printed(survival(label="OS", row_groups="sex")) == [
        "OS", "  F", *rows, "", "  M", *rows,
    ]  # fmt: skip


def test_a_label_prints_as_the_text_of_a_block() -> None:
    words = {"times": [60], "stats": ["events (%)", "event-free", "at risk"]}
    block = ts.concat({"OS": survival(label=False, **words)})
    assert str(survival(label="OS", **words)) == str(block)


def test_a_column_for_each_statistic_and_the_label_names_the_row() -> None:
    table = safety().table(columns="arm", stats_in_columns=True)
    assert printed(table.add_survival(**WAY, label="OS")) == ["OS, days"]
    stops(lambda: table.add_survival(**WAY, label=False), "label=False", "column")


def test_two_endpoints_and_a_comparison() -> None:
    table = survival(label="PFS", stats="median")
    table = table.add_survival(**{**WAY, "stats": "median"}, label="OS")
    assert [x for x in printed(table) if x] == ["PFS, days", "OS, days"]
    compared = survival(label="OS", stats="median").add_comparison("p-value")
    plain = survival(stats="median").add_comparison("p-value")
    p = [only_page(x).rows[-1][1] for x in (compared, plain)]
    assert p[0] == p[1]


@pytest.mark.parametrize(
    ("words", "name"),
    [
        ({"stats": "events"}, "Deaths"),
        ({"stats": ["events", "censored"]}, "Deaths"),
        ({"stats": ["event-free"], "times": [60]}, "Deaths"),
        ({"stats": ["events", "median"]}, "Deaths, days"),
    ],
)
def test_a_note_names_the_rows_as_they_print(words: dict[str, Any], name: str) -> None:
    """A number of subjects has no unit, in the row and in the notes."""
    frame = SUBJECTS.assign(age=SUBJECTS["age"].where(SUBJECTS["id"] != "S01"))
    people = ts.subject_data(frame, id="id", by="arm", where={"safe": "Y"})
    table = people.table().add_survival(**WAY | {"stats": "median"}, label="OS")
    own = {**WAY, **words, "label": "Deaths"}
    test = {"OS, days": "log-rank", name: "wilcoxon"}
    table = table.add_survival(**own).add_comparison("p-value", tests=test)
    notes = "\n".join(only_page(table).notes)
    assert f"{name}: excluded: 1 subject with missing time" in notes
    assert "log-rank test for OS, days." in notes
    assert f"Wilcoxon test for {name}." in notes
    assert ("Deaths, days" in str(table)) == (name == "Deaths, days")


def test_columns_of_counts_have_no_unit_in_the_row() -> None:
    table = safety().table(columns="arm", stats_in_columns=True)
    words = WAY | {"stats": ["events", "censored"]}
    assert printed(table.add_survival(**words, label="Deaths")) == ["Deaths"]


@pytest.mark.parametrize("words", [{}, {"row_groups": "day"}])
def test_finished_numbers_below_a_label(words: dict[str, Any]) -> None:
    frame, way = OWN.assign(day="Day 1"), {**NUMBERS, **words}
    days = ["  Day 1", "    AUC"] if words else ["  AUC"]
    for start in (safety().table().add_count("sex"), ts.table()):
        table = start.add_numbers(frame, **way, label="Exposure")
        assert printed(table)[-len(days) - 1 :] == ["Exposure", *days]
        assert row(only_page(table), "AUC") == ["9.6", "7.0"]


def test_finished_numbers_have_no_line_to_leave_out() -> None:
    stops(lambda: ts.table().add_numbers(OWN, **NUMBERS, label=False), "label=False")
    stops(lambda: ts.table().add_numbers(OWN, **NUMBERS, label=""), "label=")
