"""What a step of a table says when its words do not fit."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from table_data import EVENTS, SUBJECTS, VISITS, only_page, safety

import tabsummary as ts
from tabsummary import InputError

PEOPLE = SUBJECTS[SUBJECTS.safe == "Y"]


def table(data: Any = PEOPLE, **words: Any) -> Any:
    return ts.table(data, **{"id": "id", "columns": "arm", **words})


def said_by(make: Any) -> str:
    """The message of the call, or of the first look at the table."""
    with pytest.raises(InputError) as found:
        _ = make().pages
    return str(found.value)


@pytest.mark.parametrize(
    ("stats", "said"),
    [
        ("odds ratio", "'odds ratio' in 'odds ratio' is not a count. Here you can"),
        ("mean", "'mean' is a statistic of numbers. Write .add_summary(..., stats="),
        ("p90", "'p90' is a statistic of numbers. Write .add_summary(..., stats="),
        (lambda x: 1, "a function calculates with numbers, so it belongs to"),
        ("cum_freq", "Did you mean 'cumulative n'?"),
        ("cum. %", "Did you mean 'cumulative %'?"),
        ("event free (se)", "Did you mean 'event-free'?"),
        ("n missing", 'For the number of missing values write "missing"'),
        ("cv %", 'It is a percentage already, so write "cv".'),
        ("ci ci low", 'Write "ci (ci)" or "ci, ci".'),
        ("mean mean ci low", 'One limit is "mean ci low".'),
        ("cumulative n (ci)", "'cumulative n' in 'cumulative n (ci)' has no interval."),
        ("(40% ci)", "40% in '(40% ci)' is no level of an interval. Write for example"),
        ("% (wils ci)", "'wils' in '% (wils ci)' is no method of an interval. For a"),
        ("rate (wilson ci)", "'wilson' in 'rate (wilson ci)' is a method for percent"),
        ("{n:.1f}", "n is a whole number and has no digits. Write {n}"),
        ("{mean:abc}", "'abc' in '{mean:abc}' is not a precision. Write for example"),
        ("N", '"N" is the number in the heading.'),
        ("", "write a cell as text, for example 'mean (sd)', not ''."),
        (None, "write a cell as text, for example 'mean (sd)', not None."),
        ([], "stats=: the list is empty."),
        ({}, "stats=: the dictionary is empty."),
    ],
)
def test_statistics_of_a_count(stats: Any, said: str) -> None:
    assert said in said_by(lambda: table().add_count("sex", stats=stats))


@pytest.mark.parametrize(
    ("stats", "said"),
    [
        ("% (ci)", "'%' in '% (ci)' counts subjects. Write .add_count('age', stats="),
        ("min (ci)", "'min' in 'min (ci)' has no confidence interval. Leave 'ci' out"),
        ("mean (wilson ci)", "leave 'wilson' out: \"mean (ci)\". Only a percentage"),
    ],
)
def test_statistics_of_numbers(stats: str, said: str) -> None:
    assert said in said_by(lambda: table().add_summary("age", stats=stats))


@pytest.mark.parametrize(
    ("words", "said"),
    [
        ({"sections": 5}, "sections=: write the name of a column or a list of names"),
        ({"sections": ["sex", "sex"]}, "sections=: 'sex' is listed twice."),
        ({"sections": "arm"}, "columns= arm stands in sections= already. A column can"),
        ({"total": ""}, "total=: write a heading, total=\"All subjects\", not ''."),
        ({"total": "All", "columns": False}, "no treatment stands in columns="),
        ({"total": "Drug"}, "total=: arm already has a value 'Drug'. Write another"),
        (
            {"data": PEOPLE.assign(statistics=1), "columns": ["arm", "statistics"]},
            "'statistics' means the statistics of the table, but your data have a",
        ),
    ],
)
def test_the_split_of_a_table(words: Any, said: str) -> None:
    assert said in said_by(lambda: table(**words).add_count("sex"))


def test_a_subgroup_is_a_part_of_the_subjects() -> None:
    said = said_by(lambda: safety().table(EVENTS, subgroups="sev").add_count("term"))
    assert "subgroups=: sev is no column of the subject data." in said


@pytest.mark.parametrize(
    ("make", "said"),
    [
        (
            lambda t: t.add_summary("age", rows={"Women": {"sex": "F"}}),
            "add_summary() has no rows=: write .add_part('Women', where={...})",
        ),
        (lambda t: t.add_summary(), "name a numeric column, .add_summary("),
        (lambda t: t.add_part(5), 'write a heading, .add_part("Safety").'),
        (lambda t: t.add_count("sex", "sex"), "add_count(): sex is listed twice."),
        (
            lambda t: t.add_count(label="All", at_least=5),
            "at_least= and sort= choose and order the values of a column, so name one.",
        ),
        (
            lambda t: t.add_count("sex", at_least=lambda row: row.n["Drg"] > 1),
            "at_least=: there is no column 'Drg'. Did you mean 'Drug'?",
        ),
        (lambda t: t.add_count(5), "write the name of a column, not 5."),
    ],
)
def test_the_words_of_a_step(make: Any, said: str) -> None:
    assert said in said_by(lambda: make(table()))


@pytest.mark.parametrize(
    ("words", "said"),
    [
        ({}, 'precision(): write a format, .precision(mean=".2f").'),
        ({"mean": 1}, "mean=1 is no format. For 1 decimal write .precision("),
        ({"mean": "q"}, "mean='q' is no format. Write for example .precision(mean="),
        ({"n": ".1f"}, "n is a whole number and has no decimals."),
        ({"mean": ".1%"}, "mean is no percent, so '.1%' does not fit. Write '.1f'."),
        ({"percent": "data"}, "percent does not come from the decimals of your data."),
    ],
)
def test_precision(words: Any, said: str) -> None:
    assert said in said_by(lambda: table().add_summary("age").precision(**words))


@pytest.mark.parametrize(
    "make",
    [
        lambda t: t.add_count("sex"),
        lambda t: t.add_summary("age"),
        lambda t: t.add_rate("x", time="t", time_unit="days", count="events"),
        lambda t: t.add_survival(time="t", event={"died": 1}, time_unit="days"),
        lambda t: t.add_model("linear", value="age"),
        lambda t: t.add_comparison("difference (ci)", to="Placebo"),
    ],
)
def test_a_table_without_data_has_no_step_that_counts(make: Any) -> None:
    said = said_by(lambda: make(ts.table()))
    assert "ts.table() without data calculates nothing, so it takes only" in said


def test_a_value_of_subjects_and_records_in_two_data_frames() -> None:
    """``levels={"arm": "order"}`` needs both columns in one data frame."""
    events = EVENTS[EVENTS.id != "S10"].assign(order=1)
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    said = said_by(
        lambda: people.table(events, levels={"arm": "order"}).add_count("term")
    )
    assert "must stand in the same data frame" in said


@pytest.mark.parametrize(
    ("visits", "rows"),
    [
        ("!=Week 2", ["Week 10", "Week 24"]),
        ("!=Week 24", ["Week 2", "Week 10"]),
        (["Week 24"], ["Week 24"]),
    ],
)
def test_where_keeps_a_section_that_nobody_has_yet(visits: Any, rows: Any) -> None:
    """Nobody has week 24, but ``levels=`` names it. Week 10: 210 / 3 and 297 / 4."""
    weights = VISITS[VISITS.param == "Weight"]
    levels = {"visit": ["Week 2", "Week 10", "Week 24"]}
    made = safety().table(weights, sections="visit", levels=levels)
    made = made.add_summary("value", stats="mean", where={"visit": visits})
    page = only_page(made)
    found = {label: cells for label, cells in page.rows if label.startswith("Week")}
    assert [*found] == rows
    means = {"Week 2": ["71.5", "75.0"], "Week 10": ["70.0", "74.3"]}
    assert found == {name: means.get(name, ["NE", "NE"]) for name in rows}


@pytest.mark.parametrize(
    ("order", "said"),
    [
        (5, "per_subject=: write a text or a list for sev: {'sev': \"highest\"}"),
        ("max", "write 'highest', 'lowest' or 'each' for sev, or its values in a list"),
        (["MILD"], "the list for sev does not name 'MODERATE', 'SEVERE'. Write all"),
    ],
)
def test_the_order_of_per_subject(order: Any, said: str) -> None:
    assert said in said_by(
        lambda: safety().table(EVENTS, per_subject={"sev": order}).add_count("sev")
    )


def test_variables_beside_each_other_are_numbers() -> None:
    wide = table(columns=["arm", "variables"]).add_summary("age")
    said = said_by(lambda: wide.add_count("sex"))
    assert '"variables" puts numeric columns beside each other' in said


def test_a_rate_needs_one_time_for_each_subject() -> None:
    events = EVENTS[EVENTS.id != "S10"].merge(PEOPLE[["id", "arm"]])
    events = events.assign(event=1, days=range(len(events)))
    said = said_by(
        lambda: table(events).add_rate(
            label="Events", where={"event": 1}, time="days", time_unit="days",
            count="events",
        )
    )  # fmt: skip
    assert "time=: some subjects have several values of days." in said


def test_a_record_of_a_treatment_that_the_subject_never_had() -> None:
    periods = pd.DataFrame({"id": [1, 1, 2, 2], "arm": ["A", "B", "A", "B"]})
    events = pd.DataFrame({"id": [1, 2], "arm": ["A", "C"], "term": ["x", "y"]})
    study = ts.subject_data(periods, id="id", by="arm", crossover=True)
    said = said_by(lambda: study.table(events).add_count("term"))
    assert "subject 2 has a record with arm 'C', and the subject data have no" in said


def test_a_condition_on_the_treatment_keeps_the_page_of_the_total() -> None:
    """3 women and 2 men got the drug. The page of Placebo is empty, so it goes."""
    made = safety().table(columns=False, pages="arm", total="All")
    pages = made.add_count("sex", where={"arm": "Drug"}).pages
    assert [[cells for _, cells in page.rows] for page in pages] == [
        [["3 (60.0)"], ["2 (40.0)"]],
        [["3 (33.3)"], ["2 (22.2)"]],
    ]
