"""``.add_rate()``: subjects with a first event, or events, for the time at risk.

The time and the days are made by hand, so that a person can add them up:

    Time     S01 100  S02 200  S03 300  S04 400 = 1000 | S05 50  S06 150  S07 250
                                                         S08 350  S09 450 = 1250
    Itching  S02 day 20, S03 day 60                    | nobody
    Rash     S01 day 10 and 40                         | S05 day 25, S08 day 100, 200
"""

from __future__ import annotations

import csv
import doctest
import inspect
import math
from itertools import product
from pathlib import Path
from typing import Any

import pandas as pd
import polars as pl
import pytest
from table_data import (
    EVENTS,
    SUBJECTS,
    InputError,
    cell,
    content,
    everything,
    labels,
    only_page,
    place,
    row,
    share_of,
    stops,
)  # fmt: skip

import tabsummary as ts

ROOT = Path(__file__).parents[2]
TIMES = SUBJECTS.assign(days=[100, 200, 300, 400, 50, 150, 250, 350, 450, 99])
DAYS = EVENTS.assign(day=[10, 40, 30, 20, 60, 5, 100, 25, 5, 50, 250, 40, 100, 200, 1])
FIRST = {"count": "subjects", "time": "days", "time_unit": "days", "until": "day",
         "per": "1000 days", "stats": "{rate:.2f}"}  # fmt: skip
ALL = {**FIRST, "count": "events", "until": None}


def study(subjects: Any = TIMES, **words: Any) -> Any:
    said = {"id": "id", "by": "arm", "where": {"safe": "Y"},
            "levels": {"arm": ["Placebo", "Drug"]}}  # fmt: skip
    return ts.subject_data(subjects, **{**said, **words})


def table(**words: Any) -> Any:
    return study().table(DAYS, **words)


def value(made: Any, statistic: str, **where: Any) -> float:
    """One number of ``.numbers``, not rounded."""
    data = made.numbers
    for name, wanted in {"statistic": statistic, **where}.items():
        data = data[data[name] == wanted]
    assert len(data) == 1, data
    return float(data["value"].iloc[0])


# ---- the words of the plan


def test_words() -> None:
    names = [*inspect.signature(ts.Table.add_rate).parameters]
    assert names == ["self", "variables", "inside", "rows", "label",
                     "count", "time", "time_unit", "until", "per", "stats", "where",
                     "at_least", "sort", "sort_by", "data", "per_subject",
                      "row_groups"]  # fmt: skip


@pytest.mark.parametrize(
    ("left_out", "said"),
    [
        ("count", 'count="subjects".*count="events"'),
        ("time", 'time="days_treated", time_unit="days"'),
        ("time_unit", 'time_unit="days"'),
    ],
)
def test_words_that_are_needed(left_out: str, said: str) -> None:
    words = {k: v for k, v in FIRST.items() if k != left_out}
    stops(lambda: table().add_rate("term", **words), said)


def test_the_words_that_come_by_themselves() -> None:
    page = only_page(
        table().add_rate("term", count="events", time="days", time_unit="days")
    )
    high = -math.log(0.025) / 1250 * 365.25 * 100
    assert cell(page, "Itching", "Drug") == f"0.00 (0.00, {high:.2f})"
    assert "per 100 subject-years" in everything(page)
    assert "95% CI for rates: Exact Poisson." in page.notes


def test_the_example_of_the_help() -> None:
    for name in ("add_rate", "add_numbers"):
        found = doctest.DocTestFinder(recurse=False).find(
            getattr(ts.Table, name), name, globs={}
        )
        done = [doctest.DocTestRunner().run(one) for one in found]
        assert sum(one.attempted for one in done) >= 5
        assert not sum(one.failed for one in done)


# ---- the time ends for each row alone


def test_until_acts_for_each_row_alone() -> None:
    page = only_page(
        table().add_rate(rows="Any", **FIRST).add_rate("term", inside="class", **FIRST)
    )
    # Any: 10 + 20 + 5 + 100 = 135 days, and 5 + 50 + 40 + 100 + 450 = 645
    assert row(page, "Any") == ["29.63", "6.20"]
    # Allergy: 10 + 20 + 60 + 400 = 490, and 25 + 150 + 250 + 100 + 450 = 975
    assert row(page, "Allergy") == ["6.12", "2.05"]
    # Itching: 100 + 20 + 60 + 400 = 580, Rash: 10 + 200 + 300 + 400 = 910
    assert row(page, "Itching") == ["3.45", "0.00"]
    assert row(page, "Rash") == ["1.10", "2.05"]
    assert "Time at risk ends at the first event." in everything(page)


def test_without_until_the_whole_time_counts() -> None:
    page = only_page(table().add_rate("term", **{**FIRST, "until": None}))
    assert row(page, "Itching") == ["2.00", "0.00"]
    assert row(page, "Rash") == ["1.00", "1.60"]
    assert "The full time at risk counts" in everything(page)


def test_the_time_alone_ends_at_the_first_event_too() -> None:
    page = only_page(table().add_rate("term", **{**FIRST, "stats": "{years:.2f}"}))
    # 580 and 1250 days, as above, in years of 365.25 days
    assert row(page, "Itching") == ["1.59", "3.42"]
    assert "Years: time at risk ends at the first event." in page.notes


def test_all_events_with_repeated_ones() -> None:
    page = only_page(table().add_rate("term", **{**ALL, "stats": "{events} {rate}"}))
    assert row(page, "Rash") == ["2 2.00", "3 2.40"]
    assert "all events, including repeated events, per 1000 subject-days" in (
        everything(page)
    )


def test_until_does_not_go_with_all_events() -> None:
    stops(
        lambda: table().add_rate("term", **{**ALL, "until": "day"}),
        "until= ends the time at the first event",
        'count="subjects"',
    )


def test_an_event_after_the_end_uses_the_whole_time() -> None:
    # S07 is treated for 250 days and has Dizziness on day 260
    late = DAYS.assign(day=DAYS["day"].where(DAYS.index != 11, 260))
    page = only_page(study().table(late).add_rate("term", **FIRST))
    assert cell(page, "Dizziness", "Drug") == "0.80"
    note = "1 event after the end of days: included."
    assert f"{note} They do not shorten the time at risk." in page.notes
    # On the last day itself it is not late: S07 has Headache on day 250
    assert "after the end" not in everything(only_page(table().add_rate(**{
        **FIRST, "rows": "Headache", "where": {"term": "Headache"}
    })))  # fmt: skip


def test_an_event_of_two_steps_is_noted_once() -> None:
    late = DAYS.assign(day=DAYS["day"].where(DAYS.index != 11, 260))
    made = study().table(late).add_rate(rows="Any", **FIRST).add_rate("term", **FIRST)
    notes = [n for n in only_page(made).notes if "after the end" in n]
    assert notes == [
        "1 event after the end of days: included. They do not shorten the time at risk."
    ]


def test_a_day_that_is_empty_or_before_the_first_dose_stops() -> None:
    empty = DAYS.assign(day=DAYS["day"].where(DAYS.index != 3))
    stops(
        lambda: study().table(empty).add_rate("term", **FIRST),
        "day is empty for an event of subject 'S02'",
        "nobody knows when the time ends",
        r"where=\{'day': \"not missing\"\}",
    )
    before = DAYS.assign(day=DAYS["day"].where(DAYS.index != 3, -2))
    stops(
        lambda: study().table(before).add_rate("term", **FIRST),
        "subject 'S02' has an event on day -2",
        "before the first dose",
        r"where=\{'day': \">=0\"\}",
    )
    # What the message says to write works. Itching: 100 + 200 + 60 + 400 = 760
    made = study().table(before, where={"day": ">=0"}).add_rate("term", **FIRST)
    assert cell(only_page(made), "Itching", "Placebo") == "1.32"
    # Without until= the day plays no part
    whole = study().table(before).add_rate("term", **{**FIRST, "until": None})
    assert cell(only_page(whole), "Itching", "Placebo") == "2.00"


def test_an_event_on_day_0_has_no_time() -> None:
    start = DAYS.assign(day=DAYS["day"].where(DAYS.index != 3, 0))
    page = only_page(study().table(start).add_rate("term", **FIRST))
    assert cell(page, "Itching", "Placebo") == "3.57"  # 100 + 0 + 60 + 400 = 560
    assert "1 event on day 0: included, with no time at risk." in page.notes


def test_no_events_is_0_with_its_interval() -> None:
    made = table().add_rate("term", **{**FIRST, "stats": "rate (ci)"})
    high = -math.log(0.025) / 1250 * 1000  # the exact Poisson limit without events
    assert cell(only_page(made), "Itching", "Drug") == f"0.00 (0.00, {high:.2f})"
    where = {"level": "Itching", "group": "Drug"}
    assert value(made, "rate ci low", **where) == 0
    assert value(made, "rate ci high", **where) == pytest.approx(high, rel=1e-9)


def test_no_events_beside_a_percentage() -> None:
    # A count of 0 alone prints 0, but the rate behind it must not get lost
    made = table().add_rate(
        "term", **{**FIRST, "stats": "{n} ({percent:.1f}) {rate:.2f}"}
    )
    assert cell(only_page(made), "Itching", "Drug") == "0 (0.0) 0.00"


# ---- the time


def test_the_time_must_be_known_for_all_subjects() -> None:
    stops(
        lambda: table().add_rate("term", **{**FIRST, "time": "day"}),
        "day stands in the records only",
        "variable of ts.subject_data",
    )


def test_a_time_that_is_none() -> None:
    dates = TIMES.assign(days=pd.Timestamp("2024-01-05"))
    stops(lambda: study(dates).table(DAYS).add_rate("term", **FIRST), "dates")
    minus = TIMES.assign(days=-1)
    stops(lambda: study(minus).table(DAYS).add_rate("term", **FIRST), "below 0")
    stops(lambda: table().add_rate("term", **{**FIRST, "time": "sex"}), "numeric")
    stops(
        lambda: table().add_rate("term", **{**FIRST, "time": "dayz"}),
        "no variable 'dayz'",
    )
    other = DAYS.assign(days=1)
    stops(lambda: study().table(other).add_rate("term", **FIRST), "different values")


def test_a_subject_without_a_time_is_noted() -> None:
    lost = TIMES.assign(days=TIMES["days"].where(TIMES["id"] != "S08"))
    made = study(lost).table(DAYS).add_rate(
        "term", **{**FIRST, "stats": ["n", "at risk", "{rate:.2f}"]}
    )  # fmt: skip
    # Rash: S05 only, 25 + 150 + 250 + 450 = 875 days
    where = {"level": "Rash", "group": "Drug"}
    assert value(made, "rate", **where) == pytest.approx(1000 / 875)
    assert value(made, "at risk", **where) == 4
    assert value(made, "n", **where) == 2
    page = only_page(made)
    assert (
        "Excluded from the rates: 1 subject with missing days. The counts include this "
        "subject: 8 subjects with an event, 7 of them in the rates."
    ) in page.notes


def test_the_name_of_the_time_in_the_notes() -> None:
    lost = TIMES.assign(days=TIMES["days"].where(TIMES["id"] != "S08"))
    made = study(lost, labels={"days": "time on treatment"}).table(DAYS)
    page = only_page(made.add_rate("term", **FIRST))
    assert "Excluded from the rates: 1 subject with missing time on treatment." in (
        page.notes
    )


@pytest.mark.parametrize(
    ("per", "said", "rate"),
    [
        ("1000 days", "per 1000 subject-days", 2),
        ("1,000 days", "per 1000 subject-days", 2),
        ("100 years", "per 100 subject-years", 0.2 * 365.25),
        ("100 patient-years", "per 100 subject-years", 0.2 * 365.25),
        ("1 year", "per 1 subject-year ", 0.002 * 365.25),
        ("100 weeks", "per 100 subject-weeks", 0.2 * 7),
        ("100 months", "per 100 subject-months", 0.2 * 365.25 / 12),
    ],
)
def test_what_the_rate_refers_to(per: str, said: str, rate: float) -> None:
    # Itching with Placebo: 2 events in 1000 days
    made = table().add_rate("term", **{**ALL, "per": per})
    where = {"level": "Itching", "group": "Placebo"}
    assert value(made, "rate", **where) == pytest.approx(rate, rel=1e-12)
    notes = only_page(made).notes
    assert said in " ".join(notes)
    assert ("1 year = 365.25 days." in notes) == ("year" in per or "month" in per)


@pytest.mark.parametrize("per", ["100", "0 years", "years", "1 fortnight", 100, None])
def test_what_no_rate_refers_to(per: Any) -> None:
    stops(lambda: table().add_rate("term", **{**ALL, "per": per}), 'per="100 years"')


def test_the_unit_of_the_time() -> None:
    weeks = table().add_rate("term", **{**ALL, "time_unit": "weeks"})
    where = {"level": "Itching", "group": "Placebo"}
    assert value(weeks, "rate", **where) == pytest.approx(2 / 7)
    stops(
        lambda: table().add_rate("term", **{**ALL, "time_unit": "minutes"}),
        "'hours', 'days', 'weeks', 'months', 'years'",
    )


# ---- what a cell holds


def test_other_methods_stand_in_the_word() -> None:
    for text, note in {
        "rate (ci)": "95% CI for rates: Exact Poisson.",
        "rate (90% byar ci)": "90% CI for rates: Byar.",
        "rate (log ci)": "95% CI for rates: Normal approximation on the log scale.",
    }.items():
        page = only_page(table().add_rate("term", **{**FIRST, "stats": text}))
        assert note in page.notes
    stops(
        lambda: table().add_rate("term", **{**FIRST, "stats": "rate (wilson ci)"}),
        "wilson.*method for percentages.*exact, byar, normal, log",
    )
    stops(
        lambda: table().add_count("term", stats="% (byar ci)"),
        r"byar.*method for rates.*rate \(byar ci\)",
    )


def _expected() -> dict[tuple[str, str], tuple[float, float]]:
    with (ROOT / "validation/expected/rates.csv").open() as file:
        return {
            (r["test"], r["element"]): (float(r["value"]), float(r["tolerance"]))
            for r in csv.DictReader(file)
        }


@pytest.mark.parametrize(
    ("method", "events"),
    [
        (method, events)
        for method in ("exact", "byar", "log")
        for events in (0, 1, 5, 28, 1200)
        if events or method != "log"  # without events there is no log
    ],
)
def test_the_intervals_of_the_validation(method: str, events: int) -> None:
    """R and the formulas say: events in 310 years, per 100 years."""
    subjects = pd.DataFrame({"id": [1, 2], "years": [200, 110]})
    records = pd.DataFrame(
        [(1 + i % 2, "Rash") for i in range(events)] + [(1, "Cough")],
        columns=["id", "term"],
    )
    made = ts.subject_data(subjects, id="id")
    made = made.table(records, levels={"term": ["Rash", "Cough"]}).add_rate(
        rows="Rash", where={"term": "Rash"}, count="events", time="years",
        time_unit="years",
        stats=[f"rate ({method} ci)", f"rate (90% {method} ci)"],
    )  # fmt: skip
    data, expected = made.numbers, _expected()
    for level in (0.95, 0.9):
        for side in ("low", "high"):
            wanted, tolerance = expected[f"rate {method}", f"{events} {level:g} {side}"]
            own = data[(data["statistic"] == f"rate ci {side}")
                       & (data["confidence"] == level)]  # fmt: skip
            assert len(own) == 1
            assert own["value"].iloc[0] == pytest.approx(wanted, abs=tolerance)


def test_the_validation_of_the_words_of_the_plan() -> None:
    """The same limits with count="subjects": 5 subjects in 310 years."""
    subjects = pd.DataFrame({"id": range(1, 32), "years": 10.0})
    records = pd.DataFrame({"id": [1, 1, 2, 3, 4, 5], "ill": "Yes"})
    made = ts.subject_data(subjects, id="id").table(records)
    made = made.add_rate("ill", count="subjects", time="years", time_unit="years")
    for side in ("low", "high"):
        wanted, tolerance = _expected()["rate exact", f"5 0.95 {side}"]
        assert value(made, f"rate ci {side}") == pytest.approx(wanted, abs=tolerance)


def test_the_numbers_say_what_a_rate_is_made_of() -> None:
    made = table().add_rate("term", **{**FIRST, "stats": "{years:.3f} {rate:.2f}"})
    data = made.numbers
    one = data[(data["level"] == "Itching") & (data["group"] == "Placebo")]
    rate = one[one["statistic"] == "rate"].iloc[0]
    assert (rate["count"], rate["denominator"]) == (2, 580)
    assert one[one["statistic"] == "years"]["value"].iloc[0] == pytest.approx(
        580 / 365.25
    )


def test_subjects_beside_the_rate_are_a_percentage_of_n() -> None:
    made = table(columns="arm", stats_in_columns=True)
    page = only_page(
        made.add_rate("term", **{**FIRST, "stats": ["n (%)", "events", "{rate:.2f}"]})
    )
    assert row(page, "Rash") == ["1 (25.0)", "2", "1.10", "2 (40.0)", "3", "2.05"]
    assert [c[0].split("\n")[0] for c in page.columns] == ["Placebo"] * 3 + ["Drug"] * 3


@pytest.mark.parametrize(
    ("stats", "said"),
    [
        ("mean", "'mean' in 'mean' is no rate"),
        ("event rate", 'count="events"'),
        (len, "belongs to .add_summary"),
    ],
)
def test_what_is_no_rate(stats: Any, said: str) -> None:
    stops(lambda: table().add_rate("term", **{**FIRST, "stats": stats}), said)


def test_the_other_steps_show_the_way() -> None:
    way = r'\.add_rate\(.*count="subjects", time=.*time_unit="days"'
    for stats in ("rate (ci)", "years", "at risk"):
        stops(lambda s=stats: table().add_count("term", stats=s), "add_count", way)
    stops(lambda: study().table().add_summary("age", stats="rate"), "add_summary", way)


# ---- where the step can stand


def test_one_row_with_a_rule() -> None:
    page = only_page(table().add_rate(rows="Serious", where={"serious": "Y"}, **FIRST))
    # S01 day 40: 40 + 200 + 300 + 400 = 940; S06 day 50: 50 + 50 + 250 + 350 + 450
    assert row(page, "Serious") == ["1.06", "0.87"]


def test_sections_pages_and_a_total() -> None:
    made = table(row_groups="sex", total="Total").add_rate("class", **FIRST)
    page = only_page(made)
    # Women, Allergy: 10 + 20 = 30; 25 + 150 + 250 = 425; together 3 in 455
    allergy = [c for label, c in page.rows if label.strip() == "Allergy"]
    assert allergy[0] == ["66.67", "2.35", "6.59"]
    both = table(pages="sex", total="Total").add_rate("class", **FIRST).pages
    assert [row(p, "Allergy") for p in both] == allergy


def test_subgroups_start_with_all_subjects() -> None:
    page = only_page(table(subgroups="sex").add_rate(rows="Any", **FIRST))
    # F: 10 + 20 = 30, 5 + 50 + 40 = 95; M: 5 + 100 = 105, 100 + 450 = 550
    found = [cells for label, cells in page.rows if label.strip() == "Any"]
    assert found == [["29.63", "6.20"], ["66.67", "31.58"], ["19.05", "1.82"]]


def test_beside_other_steps() -> None:
    page = only_page(
        table().add_count("class").add_rate("term", **FIRST).add_summary(
            "grade", stats="max", where={"term": "Dizziness"}
        )
    )  # fmt: skip
    assert row(page, "Allergy") == ["3 (75.0)", "2 (40.0)"]
    assert row(page, "Itching") == ["3.45", "0.00"]


def test_the_highest_grade_of_a_subject() -> None:
    words = {"columns": ["arm", "grade"], "levels": {"grade": [1, 2, 3]}}
    whole = {**FIRST, "until": None}
    stops(
        lambda: table(**words).add_rate("term", **whole),
        "several columns",
        "per_subject=.*highest",
    )
    made = table(**words, per_subject={"grade": "highest"}).add_rate("term", **whole)
    page = only_page(made)
    # S01 has Rash with grade 1 and 3, and counts only with 3
    assert row(page, "Rash") == ["0.00", "0.00", "1.00", "0.80", "0.80", "0.00"]
    stops(
        lambda: table(**words, per_subject={"grade": "highest"}).add_rate(
            "term", **ALL
        ),
        "per_subject",
        "counts all records",
    )


def test_periods_of_a_crossover() -> None:
    periods = pd.DataFrame(
        {"id": [1, 1, 2, 2], "treat": [*"ABAB"], "days": [10, 20, 30, 40]}
    )
    records = pd.DataFrame(
        {"id": [1, 1, 2], "treat": [*"ABB"], "term": "Rash", "day": [5, 6, 7]}
    )
    made = ts.subject_data(periods, id="id", by="treat", crossover=True)
    page = only_page(made.table(records).add_rate("term", **FIRST))
    # A: 5 + 30 = 35 days, B: 6 + 7 = 13
    assert row(page, "Rash") == ["28.57", "153.85"]
    both = made.table(records, total="All")
    stops(lambda: both.add_rate("term", **FIRST), "several treatments", "until=")
    page = only_page(both.add_rate("term", **{**FIRST, "until": None}))
    assert row(page, "Rash") == ["25.00", "33.33", "20.00"]  # 2 subjects in 100 days
    assert "days: the periods of a subject are added up." in page.notes


def test_a_table_without_events() -> None:
    stops(lambda: study().table().add_rate(rows="Any", **ALL), "has no events")
    ill = TIMES.assign(ill=["y", "n"] * 5)
    made = study(ill).table().add_rate(rows="Ill", where={"ill": "y"}, **ALL)
    assert row(only_page(made), "Ill") == ["2.00", "2.40"]  # S01, S03 | S05, S07, S09


def test_no_name_and_no_text() -> None:
    stops(lambda: table().add_rate(**FIRST), r"add_rate\(rows=\"Any adverse event\"")


def test_missing_values_have_a_row() -> None:
    page = only_page(table().add_rate("related", **FIRST))
    # S03 with Itching on day 60: 100 + 200 + 60 + 400 = 760
    assert cell(page, "Missing", "Placebo") == "1.32"


def test_many_combinations_count_nobody_twice() -> None:
    """No right numbers here, but numbers that cannot be right, in any place."""
    places: list[dict[str, Any]] = [
        {},
        {"columns": ["arm", "sev"]},
        {"columns": ["arm", "sex"]},
        {"row_groups": ["class", "sev"]},
        {"pages": "arm", "columns": "sex"},
        {"pages": "sex", "row_groups": "class"},
        {"subgroups": "sex"},
        {"total": True, "columns": ["arm", "sev"]},
    ]
    stats = "{n} {years} {rate} {at risk} {percent}"
    made = 0
    for place_, (names, outer), of, pick in product(
        places,
        [((), None), (("term",), "class"), (("sev",), None), (("sex",), None)],
        ["column_n", "with_record", "row_total", "sex", "sev"],
        [["MILD", "MODERATE", "SEVERE"], "each"],
    ):
        words = {**share_of(of), "per_subject": {"sev": pick}, **place_}
        for until in ("day", None):
            step = {**FIRST, "rows": "Any", "until": until, "stats": stats}
            step["inside"] = outer
            try:
                data = table(**words).add_rate(*names, **step).numbers
            except InputError:
                continue
            made += 1
            data = data.set_index("statistic")
            percent = data.loc[["percent"]].dropna(subset="value")
            assert (percent["count"] <= percent["denominator"]).all(), (words, names)
            for own in ("n", "years", "rate", "at risk"):
                assert (data.loc[own, "value"].dropna() >= 0).all()
            n, risk = data.loc["n", "value"], data.loc["at risk", "value"]
            assert (n.to_numpy() <= risk.to_numpy()).all(), (words, names)
            whole = 2250 / 365.25  # nobody has more time than all together
            assert data.loc["years", "value"].max() <= whole + 1e-9
    # A variable in row_groups= and in inside= stops, which makes 20 fewer.
    assert made == 420, made


def test_explain_says_who_and_how_much_time() -> None:
    made = table().add_rate(
        "term", **{**FIRST, "stats": "{n} ({percent:.1f}) {rate:.2f}"}
    )
    found = made.explain("Itching", "Placebo")
    lines = found.text.split("\n")
    assert lines[1] == (
        "Counts 2 subjects with 2 records: arm: Placebo; term: Itching."
    )
    assert lines[2].startswith("Time at risk: 580 days of 4 subjects. It ends at the")
    assert lines[3].startswith("100 % is 4 subjects")
    assert f"rate = {2 / 580 * 1000:.10g}" in lines
    assert [*found.records["id"]] == ["S02", "S03"]
    whole = table().add_rate("term", **ALL).explain("Itching", "Placebo").text
    assert "Time at risk: 1000 days of 4 subjects.\n" in whole
    assert "100 %" not in whole


def test_polars_gives_the_same() -> None:
    made = ts.subject_data(
        pl.from_pandas(TIMES), id="id", by="arm", where={"safe": "Y"},
        levels={"arm": ["Placebo", "Drug"]},
    ).table(pl.from_pandas(DAYS))  # fmt: skip
    words = {**FIRST, "stats": ["n", "rate (ci)"]}
    assert content(made.add_rate("term", inside="class", **words)) == content(
        table().add_rate("term", inside="class", **words)
    )


def test_a_step_does_not_change_the_table_before_it() -> None:
    first = table().add_rate("term", **FIRST)
    before = content(first)
    first.add_rate(rows="Any", **ALL)
    assert content(first) == before
    assert place(only_page(first), "Drug") == 1


# ---- which rows, and their order


def order(made: Any) -> list[str]:
    """The terms and classes, in the order of the rows."""
    names = {*DAYS["term"], *DAYS["class"]}
    return [text for text in labels(only_page(made)) if text in names]


@pytest.mark.parametrize("words", [FIRST, ALL])
def test_the_limit_and_the_order_are_those_of_a_count(words: dict[str, Any]) -> None:
    for said in (
        {"at_least": "40%"},
        {"at_least": 3},
        {"at_least": lambda one: one.percent["Drug"] > one.percent["Placebo"]},
        {"sort": "frequency"},
        {"sort_by": "Placebo"},
        {"at_least": "55%", "sort": "frequency"},
    ):
        for outer in (None, "class"):
            shown = {"stats": "events"} if words["count"] == "events" else {}
            counted = order(table().add_count("term", inside=outer, **shown, **said))
            rates = table().add_rate("term", inside=outer, **words, **said)
            assert order(rates) == counted, said
    # Rash 25 % and 40 %, Itching 50 and 0, Headache 50 and 60, Dizziness 25 and 20
    kept = order(table().add_rate("term", at_least="40%", **words))
    assert sorted(kept) == ["Headache", "Itching", "Rash"]


def test_a_limit_changes_no_rate_and_a_note_says_it() -> None:
    whole = table().add_rate("term", inside="class", **FIRST)
    some = table().add_rate("term", inside="class", at_least="40%", **FIRST)
    assert row(only_page(some), "Rash") == row(only_page(whole), "Rash")
    notes = " ".join(only_page(some).notes)
    assert "rows with at least 40% in any group are shown" in notes


def test_a_wrong_limit_stops() -> None:
    stops(lambda: table().add_rate(rows="Any", at_least="5%", **FIRST), "add_rate")
    stops(lambda: table().add_rate(rows="Any", sort="frequency", **FIRST), "add_rate")
    stops(lambda: table().add_rate("term", at_least="many", **FIRST), "at_least=")
    stops(lambda: order(table().add_rate("term", sort_by="Drugg", **FIRST)), "Drug")
