"""``.add_survival()``: who had the event, medians, and the curve at some times.

The curves are small enough to calculate by hand (days in the data, months in print,
if a test says so):

    Placebo  2 event, 4 event, 5, 9 event     0.75 from 2, 0.5 from 4, 0 from 9
    Drug     3 event, 6, 8 event, 10, 12      0.8 from 3, 0.8 * 2/3 = 0.533 from 8
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from reference import LUNG, expected
from table_data import (
    SUBJECTS,
    cell,
    everything,
    heading,
    n_of,
    only_page,
    row,
    safety,
    stops,
)

import tabsummary as ts

DEATH = pd.DataFrame(
    [
        ("S01", "Death", 2, 0), ("S02", "Death", 4, 0), ("S03", "Death", 5, 1),
        ("S04", "Death", 9, 0), ("S05", "Death", 3, 0), ("S06", "Death", 6, 1),
        ("S07", "Death", 8, 0), ("S08", "Death", 10, 1), ("S09", "Death", 12, 1),
    ],
    columns=["id", "endpoint", "months", "censored"],
)  # fmt: skip
RELAPSE = DEATH.assign(endpoint="Relapse", months=DEATH["months"] / 2)
BOTH = pd.concat([DEATH, RELAPSE])
SAID = {"time": "months", "time_unit": "months", "event": {"censored": 0}}


def table(data: Any = DEATH, words: Any = None, **said: Any) -> Any:
    return safety().table(data, **(words or {})).add_survival(**{**SAID, **said})


MONTH = 365.25 / 12


def lines(page: Any) -> list[tuple[str, list[str]]]:
    return [(label.strip(), list(cells)) for label, cells in page.rows]


# ---- the rows


def test_the_default_rows() -> None:
    page = only_page(table(times=[4, 8]))
    # the limits by hand: S ** exp(+-1.96 * sqrt(sum of d / (n (n - d))) / -log(S))
    assert lines(page) == [
        ("Events, n (%)", ["3 (75.0)", "2 (40.0)"]),
        ("Censored, n (%)", ["1 (25.0)", "3 (60.0)"]),
        ("months", ["", ""]),
        ("Median (95% CI)", ["6.5 (2.0, 9.0)", "NE (3.0, NE)"]),
        ("Q1, Q3", ["3.0, 9.0", "8.0, NE"]),
        ("Event-free, % (95% CI)", ["", ""]),
        ("At 4 months", ["50.0 (5.8, 84.5)", "80.0 (20.4, 96.9)"]),
        ("At 8 months", ["50.0 (5.8, 84.5)", "53.3 (6.8, 86.3)"]),
    ]
    assert page.notes == [
        "Kaplan-Meier estimates with 95% CI (log-log method).",
        "Abbreviation: NE, not estimable.",
    ]


def test_after_the_last_follow_up_it_is_ne_or_0() -> None:
    """The last subject of Placebo has the event, at 9. That of Drug has none, at 12."""
    page = only_page(table(times=[9, 12, 13], stats=["event-free", "at risk"]))
    found = [cells for label, cells in lines(page) if label == "At 13 months"]
    assert found == [["0.0", "NE"], ["0", "0"]]
    first = [cells for label, cells in lines(page) if label == "At 12 months"]
    assert first == [["0.0", "53.3"], ["0", "1"]]


def test_an_interval_in_its_own_row_and_another_level() -> None:
    said = ["median", "ci", "q1", "90% ci", "event-free", "ci"]
    page = only_page(table(times=4, stats=said))
    shown = [label for label, _ in lines(page)]
    assert shown == [
        "months", "Median", "95% CI", "Q1", "90% CI", "Event-free, %", "At 4 months",
        "95% CI",
    ]  # fmt: skip
    assert lines(page)[2][1] == ["(2.0, 9.0)", "(3.0, NE)"]
    assert lines(page)[7][1] == ["(5.8, 84.5)", "(20.4, 96.9)"]
    assert "with 90% CI (log-log method) and 95% CI" in everything(page)


def test_range_events_so_far_and_who_is_at_risk() -> None:
    said = ["min, max", "at risk (cumulative events)"]
    page = only_page(table(times=[4, 6], stats=said))
    assert row(page, "Min, Max") == ["2, 9", "3, 12+"]
    # S02 has the event at 4 and is at risk just before; S06 leaves at 6
    assert row(page, "At 4 months") == ["3 (2)", "4 (1)"]
    assert row(page, "At 6 months") == ["1 (2)", "4 (1)"]
    assert "+ = censored observation." in page.notes


def test_mean_time_is_the_area_under_the_curve() -> None:
    page = only_page(table(stats=["mean time to 8", "follow-up"]))
    # Placebo 2 + 2 * 0.75 + 4 * 0.5 = 5.5, Drug 3 + 5 * 0.8 = 7
    assert row(page, "Mean time to 8 months") == ["5.5", "7.0"]


def test_one_statistic_stands_beside_the_name() -> None:
    made = table(stats="median (ci)")
    assert lines(only_page(made)) == [("months", ["6.5 (2.0, 9.0)", "NE (3.0, NE)"])]
    assert "Median (95% CI)" in repr(made)


def test_statistics_beside_each_other() -> None:
    words = {"columns": "arm", "stats_in_columns": True}
    page = only_page(table(words=words, times=[4, 8], stats=["at risk", "event-free"]))
    assert [heading(c) for c in page.columns] == [
        ("Placebo", "At risk"), ("Placebo", "Event-free, %"),
        ("Drug", "At risk"), ("Drug", "Event-free, %"),
    ]  # fmt: skip
    assert lines(page) == [
        ("At 4 months", ["3", "50.0", "4", "80.0"]),
        ("At 8 months", ["1", "50.0", "3", "53.3"]),
    ]


# ---- units


def test_at_12_months_when_the_data_are_in_days() -> None:
    """The old fault: 12 was read as 12 days."""
    data = DEATH.iloc[:4].assign(months=[61, 365, 366, 500], censored=[0, 0, 0, 1])
    page = only_page(
        ts.table(data, id="id").add_survival(
            time="months", time_unit="days", display_unit="months",
            event={"censored": 0},
            times=[2, 12], stats=["event-free", "at risk"],
        )
    )  # fmt: skip
    # 12 months are 365.25 days: S02 had the event, S03 not yet
    assert [c for label, c in lines(page) if label == "At 12 months"] == [
        ["50.0"], ["2"],
    ]  # fmt: skip
    assert "1 month = 30.4375 days." in page.notes


def test_a_time_that_falls_on_the_month_counts() -> None:
    data = DEATH.iloc[:4].assign(months=[1461, 1500, 1500, 1500])  # 48 months
    page = only_page(
        ts.table(data, id="id").add_survival(
            time="months", time_unit="days", display_unit="months",
            event={"censored": 0},
            times=48, stats=["event-free"],
        )
    )  # fmt: skip
    assert row(page, "At 48 months") == ["75.0"]


def test_the_same_numbers_in_days_and_months() -> None:
    days = DEATH.assign(days=DEATH["months"] * MONTH)
    said = {"times": [4, 8], "stats": ["median", "event-free"]}
    ours = only_page(
        table(days, time="days", time_unit="days", display_unit="months", **said)
    )
    theirs = only_page(table(**said))
    assert row(ours, "At 4 months") == row(theirs, "At 4 months")
    assert float(cell(ours, "Median", "Placebo")) == 6.5


# ---- sections, pages, subgroups


def test_a_section_for_each_endpoint() -> None:
    words = {"row_groups": "endpoint", "levels": {"endpoint": ["Relapse", "Death"]}}
    page = only_page(table(BOTH, words, stats=["events (%)", "median"]))
    assert lines(page) == [
        ("Relapse", ["", ""]),
        ("Events, n (%)", ["3 (75.0)", "2 (40.0)"]),
        ("months", ["", ""]),
        ("Median", ["3.25", "NE"]),
        ("Death", ["", ""]),
        ("Events, n (%)", ["3 (75.0)", "2 (40.0)"]),
        ("months", ["", ""]),
        ("Median", ["6.50", "NE"]),
    ]


def test_two_endpoints_in_one_column_stop() -> None:
    stops(lambda: table(BOTH), "S01", "2 times", "row_groups=")


def test_pages_and_subgroups_count_their_own_subjects() -> None:
    pages = table(words={"pages": "sex"}, stats=["events (%)", "median"]).pages
    assert [p.label for p in pages] == ["sex: F", "sex: M"]
    women, men = pages
    assert n_of(women) == {"Placebo": 2, "Drug": 3}
    # women: 2 and 4 with the event | 3 event, 6 censored, 8 event
    assert row(women, "Events") == ["2 (100)", "2 (66.7)"]
    assert row(women, "Median") == ["3", "8"]
    # men: 5 censored, 9 event | 10 and 12 censored
    assert row(men, "Events") == ["1 (50.0)", "0"]
    assert row(men, "Median") == ["9", "NE"]
    words = {"subgroups": "sex"}
    page = only_page(table(words=words, stats=["events (%)"]))
    assert [c for label, c in lines(page) if label.startswith("Events")] == [
        ["3 (75.0)", "2 (40.0)"], ["2 (100)", "2 (66.7)"], ["1 (50.0)", "0"],
    ]  # fmt: skip
    assert row(page, "F") == ["(N=2)", "(N=3)"]


def test_the_row_of_a_subgroup_holds_its_size_in_a_forest_table() -> None:
    page = only_page(table(words={"subgroups": "sex"}, stats="events/n"))
    assert lines(page) == [
        ("All subjects", ["3/4", "2/5"]),
        ("sex", ["", ""]),
        ("F", ["2/2", "2/3"]),
        ("M", ["1/2", "0/2"]),
    ]
    text = repr(table(words={"subgroups": "sex"}, stats="events/n"))
    assert "months  " in text and "Events/n" in text  # what is counted, and how


def test_without_its_size_a_subgroup_keeps_its_n() -> None:
    page = only_page(table(words={"subgroups": "sex"}, stats="events (%)"))
    assert row(page, "F") == ["(N=2)", "(N=3)"]
    assert [cells for label, cells in lines(page) if label == "months"] == [
        ["3 (75.0)", "2 (40.0)"], ["2 (100)", "2 (66.7)"], ["1 (50.0)", "0"],
    ]  # fmt: skip


def test_the_decimals_are_the_same_in_all_subgroups() -> None:
    """Only the men of Drug have a median between two months: 5 and 8 give 6.5."""
    data = DEATH.iloc[4:].assign(months=[3, 4, 8, 5, 8], censored=0)
    page = only_page(table(data, {"subgroups": "sex"}, stats=["median"]))
    drug = [cells[1] for label, cells in lines(page) if label == "Median"]
    assert drug == ["5.0", "4.0", "6.5"]


def test_beside_other_rows_it_has_a_heading() -> None:
    both = table(stats=["events (%)", "median"]).add_count("sex")
    page = only_page(both)
    assert [label for label, _ in lines(page)] == [
        "months", "Events, n (%)", "Median", "sex, n (%)", "F", "M",
    ]  # fmt: skip


def test_the_total_has_a_curve_of_its_own() -> None:
    page = only_page(table(words={"total": True}, times=5, stats=["event-free"]))
    # everybody: 2, 3, 4 with the event of 9 subjects
    assert cell(page, "At 5 months", "Total") == "66.7"


# ---- who is counted


def test_a_subject_without_a_time_is_in_n_and_not_in_the_percentage() -> None:
    page = only_page(table(DEATH.iloc[1:], stats=["events (%)", "events/N"]))
    assert n_of(page) == {"Placebo": 4, "Drug": 5}
    assert row(page, "Events") == ["2 (66.7)", "2 (40.0)"]
    assert row(page, "Events/N") == ["2/4", "2/5"]
    assert (
        "Percentages are based on subjects with a time. No time: 1 in Placebo."
        in page.notes
    )


def test_an_empty_time_and_an_empty_event_are_left_out() -> None:
    data = DEATH.astype({"months": float, "censored": float})
    data.loc[0, "months"] = None
    data.loc[4, "censored"] = None
    page = only_page(table(data))
    assert row(page, "Events") == ["2 (66.7)", "1 (25.0)"]
    assert "Excluded: 2 subjects with missing time or event status." in page.notes


def test_a_group_without_subjects() -> None:
    page = only_page(table(DEATH.iloc[4:], times=4))
    assert row(page, "Events")[0] == "0"
    assert row(page, "At 4 months")[0] == "NE"
    assert row(page, "Median (95% CI)")[0] == "NE"


def test_columns_of_the_subject_data() -> None:
    data = SUBJECTS.assign(**{"months": [*DEATH["months"], 1], "died": 1})
    study = ts.subject_data(data, id="id", by="arm", where={"safe": "Y"})
    said = {**SAID, "event": {"died": 1}}
    page = only_page(study.table().add_survival(**said, stats=["events (%)"]))
    assert row(page, "Events") == ["5 (100)", "4 (100)"]
    # the time in the records, the event in the subject data
    other = study.table(DEATH[["id", "censored"]]).add_survival(**said, times=4)
    assert row(only_page(other), "Events") == ["5 (100)", "4 (100)"]


def test_the_source_for_a_comparison() -> None:
    made = table(times=4, stats=["events (%)", "median", "event-free"])
    board = made._result[0].board
    full = [r for r in board.rows if any(r.cells.values())]
    assert [r.source.names for r in full] == [
        ("events", "percent"), ("median",), ("event-free",),
    ]  # fmt: skip
    assert full[2].source.level == "4"
    for column, months in zip(
        board.columns, [[2, 4, 5, 9], [3, 6, 8, 10, 12]], strict=True
    ):
        time, happened = full[0].source.of(column.group)
        assert sorted(time) == months
        assert happened.sum() == {4: 3, 5: 2}[len(months)]
        assert full[0].source.rows(column.group).sum() == len(months)


def test_the_source_of_a_section_holds_its_records_only() -> None:
    words = {"row_groups": "endpoint"}
    made = table(BOTH, words, stats="events (%)")
    rows_ = made._result[0].board.rows
    assert [r.label for r in rows_] == ["Death", "Relapse"]
    group = made._result[0].board.columns[0].group
    assert [sorted(r.source.of(group)[0]) for r in rows_] == [
        [2, 4, 5, 9], [1, 2, 2.5, 4.5],
    ]  # fmt: skip


def test_an_interval_alone_belongs_to_the_statistic_before_it() -> None:
    made = safety().table().add_summary("age", stats=["n", "median", "ci", "mean"])
    found = [(r.label, r.indent) for r in made._result[0].board.rows]
    assert found == [("n", 0), ("Median", 0), ("95% CI", 1), ("Mean", 0)]
    names = {one["statistic"] for one in made._result[0].board.numbers}
    assert "median ci low" in names and "mean ci low" not in names


def test_explain_shows_the_records() -> None:
    made = table(stats=["events (%)", "median"], words={"subgroups": "sex"})
    said = made.explain("M > months > Median", "Placebo")
    assert "Uses the time of 2 subjects" in str(said)
    assert "1 subject with the event, 1 without. N is 2." in str(said)
    assert sorted(said.records["id"]) == ["S03", "S04"]


def test_precision_of_the_rows() -> None:
    made = table(stats=["median", "q1"]).precision(rows="Median", median=".3f")
    page = only_page(made)
    assert row(page, "Median") == ["6.500", "NE"]
    assert row(page, "Q1") == ["3.0", "8.0"]


# ---- wrong words


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ({"time": None}, ['time="days"']),
        ({"time_unit": None}, ['time_unit="days"']),
        ({"time_unit": "cycles", "display_unit": "months"}, ["cycles", "months"]),
        ({"event": None}, ["event="]),
        ({"event": "censored"}, ["censored holds 0 and 1", "not the one for"]),
        ({"event": {"gone": 1}}, ["gone"]),
        ({"times": [-1]}, ["negative"]),
        ({"times": 4, "stats": "median"}, ["times=", "event-free"]),
        ({"stats": "event-free"}, [r"times=\[6, 12\]"]),
        ({"stats": "mean (sd)"}, ["mean", "events"]),
        ({"stats": "median (se)"}, [r"event-free \(se\)"]),
        ({"stats": "events, median"}, ["two rows"]),
        ({"stats": "mean time"}, ["mean time to 12"]),
        ({"time": "endpoint"}, ["endpoint"]),
    ],
)
def test_a_wrong_word_stops(said: dict[str, Any], words: list[str]) -> None:
    stops(lambda: table(**said), *words)


def test_a_time_below_0_and_only_events_stop() -> None:
    stops(lambda: table(DEATH.assign(months=-1)), "negative")
    data = DEATH.astype({"censored": float}).replace({"censored": {1.0: None}})
    stops(lambda: table(data), "empty")


# ---- R


def lung(**said: Any) -> pd.DataFrame:
    """The numbers of the lung cancer data."""
    words = {"time": "time", "time_unit": "days", "event": {"event": 1}}
    columns = said.pop("columns", False)
    levels = {"sex": {"Men": 1, "Women": 2}}
    made = ts.table(LUNG, one_row_per_subject=True, columns=columns, levels=levels)
    out: pd.DataFrame = made.add_survival(**words, **said).numbers
    return out.fillna({"level": ""})


def number(found: pd.DataFrame, statistic: str, level: Any = "", **where: str) -> float:
    own = found[(found["statistic"] == statistic) & (found["level"] == str(level))]
    for name, value in where.items():
        own = own[own[name] == value]
    assert own["value"].nunique() == 1, f"{statistic} at {level}: {len(own)} numbers"
    return float(own["value"].iloc[0])


@pytest.mark.parametrize("level", [0.95, 0.9])
def test_the_curve_and_quartiles_of_r(level: float) -> None:
    """``survfit(conf.type = "log-log")``."""
    want = expected("survival", f"km log-log {level:g}")
    ci = f"{100 * level:g}% ci"
    cells = [f"{word} ({ci})" for word in ("q1", "median", "q3")]
    found = lung(
        times=[5, 100, 365, 500, 883],
        stats=[*cells, f"event-free ({ci})", "event-free (se)", "at risk"],
    )
    names = {"surv": "event-free", "std.err": "se", "n.risk": "at risk",
             "lower": "event-free ci low", "upper": "event-free ci high"}  # fmt: skip
    quartile = {"25": "q1", "50": "median", "75": "q3"}
    ends = {"quantile": "", "lower": " ci low", "upper": " ci high"}
    for name, (value, _) in want.items():
        what, at = name.split(" ")
        if at in quartile:
            ours = number(found, quartile[at] + ends[what])
        else:
            ours = number(found, names[what], at)
            ours /= 1 if what == "n.risk" else 100
        assert ours == pytest.approx(value, rel=1e-8), name


def test_the_groups_and_the_mean_time_of_r() -> None:
    found = lung(
        columns="sex", times=[180, 365],
        stats=["events (%)", "median (ci)", "q1 (ci)", "q3 (ci)", "mean time to 365",
               "event-free (ci)", "at risk"],
    )  # fmt: skip
    for group in ("Men", "Women"):
        for name, (value, _) in expected("tables", f"survival {group}").items():
            what, at = name, ""
            if name.endswith((" 180", " 365")):
                what, at = name.rsplit(" ", 1)
            ours = number(found, what, at, group=group)
            assert ours == pytest.approx(value, rel=1e-7), f"{group}: {name}"


def test_the_follow_up_of_r() -> None:
    want = expected("survival", "follow-up")
    found = lung(stats="follow-up (ci)")
    for theirs, ours in (("quantile", ""), ("lower", " ci low"), ("upper", " ci high")):
        assert number(found, f"follow-up{ours}") == want[f"{theirs} 50"][0]


def test_the_interval_of_a_percentage_of_events_has_a_note() -> None:
    """The Wilson interval of 2 of 5, written out."""
    page = only_page(table(stats="events (% (ci))"))
    z = 1.959964
    half = z * (2 * 3 / 5 + z * z / 4) ** 0.5
    low, high = (100 * (2 + z * z / 2 + x) / (5 + z * z) for x in (-half, half))
    assert page.rows[0][1][1] == f"2 (40.0 ({low:.1f}, {high:.1f}))"
    assert page.notes == ["95% CI for percentages: Wilson."]


def test_a_name_of_ones_own_for_the_events() -> None:
    page = only_page(table(stats={"Deaths": "events (%)"}))
    assert lines(page) == [("Deaths", ["3 (75.0)", "2 (40.0)"])]
