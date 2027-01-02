"""``.numbers``: the column ``row`` says in which printed row a number stands.

All counts are made by hand from `table_data`.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
from table_data import EVENTS, SUBJECTS, safety

import tabsummary as ts

TREATED = SUBJECTS[SUBJECTS["safe"] == "Y"]
KEY = [
    "page", "kind", "row", "column", "level", "within", "group", "versus",
    "statistic",
]  # fmt: skip


def values(table: Any, row: str, statistic: str = "n", **where: Any) -> dict[str, Any]:
    """``{"Placebo": 2, "Drug": 3}``: one number of this row for each group."""
    found = table.numbers
    found = found[(found["row"] == row) & (found["statistic"] == statistic)]
    for name, value in where.items():
        found = found[found[name] == value]
    assert found["group"].is_unique, found
    return dict(zip(found["group"], found["value"], strict=True))


def rows(table: Any) -> list[str]:
    return [*dict.fromkeys(table.numbers["row"])]


def test_the_row_stands_behind_the_kind() -> None:
    table = safety().table().add_count("sex")
    assert [*table.numbers.columns][:4] == ["page", "kind", "row", "column"]


def test_two_parts_with_the_same_rows() -> None:
    own = {"Any event": {}, "Related": {"related": "RELATED"}}
    table = (
        safety()
        .table(EVENTS)
        .add_count(rows=own, label="All events")
        .add_count(rows=own, label="Serious events", where={"serious": "Y"})
    )
    assert rows(table) == [
        "All events > Any event", "All events > Related",
        "Serious events > Any event", "Serious events > Related",
    ]  # fmt: skip
    # Related: S01 | S05 S07 S08. Serious: S01 | S06, and of these only S01 is related.
    assert values(table, "All events > Related") == {"Placebo": 1, "Drug": 3}
    assert values(table, "Serious events > Any event") == {"Placebo": 1, "Drug": 1}
    assert values(table, "Serious events > Related") == {"Placebo": 1, "Drug": 0}


def test_two_blocks_of_one_column_with_another_where() -> None:
    table = (
        safety()
        .table(EVENTS)
        .add_count("term", rows="All")
        .add_count("term", rows="Severe", where={"sev": "SEVERE"})
    )
    # Rash: S01 | S05 S08. Severe is only the one of S01.
    assert values(table, "All > Rash") == {"Placebo": 1, "Drug": 2}
    assert values(table, "Severe > Rash") == {"Placebo": 1, "Drug": 0}


def test_sections_stand_before_the_row() -> None:
    table = safety().table(EVENTS, row_groups="class").add_count("term")
    # Headache: S01 S03 | S05 S06 S07.
    assert values(table, "Nervous system > Headache") == {"Placebo": 2, "Drug": 3}


def test_subgroups_stand_before_the_row() -> None:
    table = (
        safety()
        .table(subgroups="sex")
        .add_summary("age", stats=["n", "mean"])
        .add_count("race")
    )
    # Women 60 65 | 62 71 68, men 70 81 | 55 74.
    got = values(table, "sex > F > age > Mean", "mean")
    assert got == {"Placebo": 62.5, "Drug": 67.0}
    got = values(table, "sex > M > age > Mean", "mean")
    assert got == {"Placebo": 75.5, "Drug": 64.5}


def test_pages_have_a_column_of_their_own() -> None:
    table = safety().table(pages="sex").add_count("region")
    assert values(table, "Asia", page="sex: M") == {"Placebo": 2, "Drug": 1}


def test_survival_with_and_without_the_event() -> None:
    data = TREATED.assign(days=range(1, 10), event=[1, 1, 1, 0, 1, 0, 0, 0, 0])
    table = ts.table(data, id="id", columns="arm").add_survival(
        time="days", time_unit="days", event={"event": 1}, times=[2]
    )
    assert values(table, "Events, n (%)", "percent") == {"Placebo": 75, "Drug": 20}
    assert values(table, "Censored, n (%)", "percent") == {"Placebo": 25, "Drug": 80}
    # Two of the four on placebo had the event by day 2.
    at = next(one for one in rows(table) if one.endswith("At 2 days"))
    assert values(table, at, "event-free") == {"Placebo": 50, "Drug": 100}


OWN = pd.DataFrame(
    {
        "what": ["Cmax", "Cmax", "AUC", "AUC"],
        "day": ["Day 1", "Day 8"] * 2,
        "arm": ["Drug"] * 4,
        "mean": [1.0, 2.0, 3.0, 4.0],
    }
)


def test_add_numbers() -> None:
    table = ts.table().add_numbers(
        OWN, rows=["what", "day"], columns="arm", stats="{mean:.1f}"
    )
    assert values(table, "AUC > Day 8", "mean") == {"Drug": 4}


def test_add_model() -> None:
    table = ts.table(TREATED, id="id").add_model(
        "linear", value="age", predictors=["arm"], classes=["arm"],
        reference={"arm": "Placebo"}, stats=["mean", "estimate"],
    )  # fmt: skip
    found = table.numbers
    drug = found[found["row"] == "arm > Drug"].set_index("statistic")["value"]
    # Means 69 and 66.
    assert round(drug["mean"], 9) == 66
    assert round(drug["difference"], 9) == -3


def test_a_plain_and_an_adjusted_difference_in_one_row() -> None:
    table = safety().table().add_summary("age", stats="mean")
    table = table.add_comparison("difference (ci)", reference="Placebo")
    table = table.add_comparison(
        "difference (ci)", reference="Placebo", covariates="sex"
    )
    found = table.numbers
    found = found[found["kind"] == "comparison"]
    assert not found.duplicated(KEY).any()
    both = dict(zip(found["statistic"], found["value"], strict=True))
    # Women 62.5 and 67, men 75.5 and 64.5: the weights are 2 * 3 / 5 and 2 * 2 / 4.
    want = (1.2 * 4.5 + 1.0 * -11) / 2.2
    assert both["difference"] == -3
    assert round(both["difference, Adjusted for sex"] - want, 9) == 0


def test_two_levels_of_one_interval_keep_their_name() -> None:
    table = safety().table().add_summary("age", stats="mean")
    table = table.add_comparison(
        "difference (90% ci)", "difference (95% ci)", reference="Placebo"
    )
    found = table.numbers
    low = found[found["statistic"] == "difference ci low"]
    assert [*low["confidence"]] == [0.9, 0.95]


def test_the_row_is_called_as_it_prints() -> None:
    table = safety().table().add_summary("age", stats=["mean", "sd"]).add_count("sex")
    table = table.replace_text({"age": "Age (years)", "Mean": "Average"})
    assert values(table, "Age (years) > Average", "mean") == {"Placebo": 69, "Drug": 66}


def test_a_number_without_a_printed_row() -> None:
    """Rash and Headache reach half of a group. The rest is counted, and not printed."""
    table = safety().table(EVENTS).add_count("term", at_least="50%")
    found = table.numbers
    assert {*found[found["level"] == "Headache"]["row"]} == {"Headache"}
    assert {*found[found["level"] == "Dizziness"]["row"]} <= {""}


def test_each_row_can_be_explained_by_its_name() -> None:
    table = (
        safety()
        .table(EVENTS, row_groups="class", pages="sex")
        .add_count("term")
        .add_count(rows="Any event")
    )
    found = table.numbers
    for page, row, group, text in zip(
        found["page"], found["row"], found["group"], found["text"], strict=True
    ):
        said = table.explain(f"{page} > {row}", group).text.split("\n")[0]
        assert said.startswith(f"{page} > {row} | {group}: ")
        assert text in said


def test_the_kind_of_a_rate() -> None:
    data = SUBJECTS.assign(years=2.0)
    study = ts.subject_data(data, id="id", by="arm", where={"safe": "Y"})
    table = study.table(EVENTS).add_rate(
        count="events", time="years", time_unit="years", per="100 years",
        rows="Any event",
    )  # fmt: skip
    assert {*table.numbers["kind"]} == {"rate"}
    assert {*study.table(EVENTS).add_count("term").numbers["kind"]} == {"count"}


def test_polars() -> None:
    table = ts.table(pl.from_pandas(TREATED), id="id", columns="arm")
    found = table.add_count("sex").numbers
    found = found.filter(pl.col("row") == "F", pl.col("statistic") == "n")
    assert dict(found.select("group", "value").iter_rows()) == {"Placebo": 2, "Drug": 3}
