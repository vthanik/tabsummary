"""What a second review found in the rows of survival, rates, models and own numbers.

Eight subjects, four in each treatment, with times that a person can check by hand:

    A   5 censored, 6 event, 7 censored, 8 event
    B   1 event, 2 event, 3 censored, 3 event
"""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from table_data import only_page, row, stops

import tabsummary as ts

ADSL = pd.DataFrame(
    {"id": [f"S{i}" for i in range(1, 9)], "arm": ["A"] * 4 + ["B"] * 4,
     "age": [60, 61, 62, 63, 64, 65, 66, 70],
     "days on drug": [100.0, 200, None, 50, 30, 40, 50, 60]}
)  # fmt: skip
TTE = pd.DataFrame(
    {"id": ADSL["id"], "days": [5.0, 6, 7, 8, 1, 2, 3, 3],
     "cnsr": [1, 0, 1, 0, 0, 0, 1, 0]}
)  # fmt: skip
EVENTS = pd.DataFrame({"id": ["S1", "S3", "S3", "S5"], "term": "Rash"})
SURVIVAL = {"time": "days", "time_unit": "days", "event": {"cnsr": 0}}
RATE = {"count": "events", "time": "days on drug", "time_unit": "days"}


def study(people: pd.DataFrame = ADSL, **words: Any) -> Any:
    return ts.subject_data(people, **{"id": "id", "by": "arm", **words})


def survival(data: pd.DataFrame = TTE, table: Any = None, **said: Any) -> Any:
    return study().table(data, **(table or {})).add_survival(**{**SURVIVAL, **said})


def rates(people: pd.DataFrame = ADSL, **said: Any) -> Any:
    return study(people).table(EVENTS).add_rate("term", **{**RATE, **said})


def names(table: Any) -> list[str]:
    return [label for label, _ in only_page(table).rows]


# ---- survival


def test_a_censored_time_has_its_mark_at_both_ends_of_a_range() -> None:
    page = only_page(survival(stats=["min, max", "median"]))
    # the third day of B has an event and a censored subject: no mark
    assert row(page, "Min, Max") == ["5+, 8", "1, 3"]
    assert "+ = censored observation." in page.notes
    stops(lambda: survival(stats="range"), "one number", 'write "min, max"')


@pytest.mark.parametrize("unit", ["Days", "day", " DAYS "])
def test_a_unit_can_be_written_in_other_ways(unit: str) -> None:
    page = only_page(survival(time_unit=unit, times=1, stats=["at risk"]))
    assert row(page, "At 1 day") == ["4", "4"]
    months = survival(time_unit=unit, display_unit="Month", stats=["median"])
    assert "1 month = 30.4375 days." in only_page(months).notes


def test_a_unit_of_the_user_prints_and_is_never_converted() -> None:
    page = only_page(survival(time_unit="cycles", times=2, stats="at risk"))
    assert row(page, "At 2 cycles") == ["4", "3"]
    same = survival(time_unit="cycles", display_unit="cycles", stats=["median"])
    assert "days, cycles" in names(same)
    stops(lambda: survival(time_unit="cycles", display_unit="months"), "cycles", "days")
    stops(
        lambda: survival(display_unit="cycles"),
        "display_unit= must be one of",
        "cycles",
    )
    stops(lambda: survival(time_unit=1), 'time_unit="days"')


@pytest.mark.parametrize(
    ("have", "want", "note"),
    [
        ("days", "months", "1 month = 30.4375 days."),
        ("months", "days", "1 month = 30.4375 days."),
        ("months", "weeks", "1 month = 30.4375 days."),
        ("days", "years", "1 year = 365.25 days."),
        ("years", "weeks", "1 year = 365.25 days."),
        ("months", "years", None),  # 12 months, whatever their length
        ("weeks", "days", None),
        ("days", None, None),
    ],
)
def test_the_length_of_a_month_is_noted_if_it_is_used(
    have: str, want: str | None, note: str | None
) -> None:
    page = only_page(survival(time_unit=have, display_unit=want, stats="median"))
    assert [x for x in page.notes if "days." in x] == [note] * (note is not None)


def test_n_of_the_events_holds_only_subjects_with_a_time() -> None:
    lost = TTE.assign(days=TTE["days"].where(TTE["id"] != "S1"))
    page = only_page(survival(lost, stats=["{events}/{n}", "median"]))
    assert row(page, "Events/n") == ["2/3", "3/4"]


def test_a_subject_without_a_time_in_two_sections_is_one_subject() -> None:
    lost = TTE.assign(days=TTE["days"].where(TTE["id"] != "S1"))
    both = pd.concat([lost.assign(end="Death"), lost.assign(end="Relapse")])
    page = only_page(survival(both, {"row_groups": "end"}, stats="median"))
    assert "Excluded: 1 subject with missing time or event status." in page.notes


CROSSED = pd.DataFrame(
    {"id": [1, 1, 2, 2, 3, 3], "arm": ["R", "T"] * 3, "days": [3, 4, 5, 6, 7, 8],
     "cnsr": [1, 0, 0, 0, 1, 0]}
)  # fmt: skip


def test_all_treatments_of_a_crossover_together_are_no_question_of_endpoints() -> None:
    crossed = study(CROSSED, crossover=True)
    each = crossed.table().add_survival(**SURVIVAL, stats=["events (%)"])
    assert row(only_page(each), "Events") == ["1 (33.3)", "3 (100)"]
    stops(
        lambda: crossed.table(total=True).add_survival(**SURVIVAL),
        "subject 1 .*each treatment", "Leave total= out",
    )  # fmt: skip
    stops(
        lambda: crossed.table(columns=False).add_survival(**SURVIVAL),
        "subject 1 .*each treatment", "columns='arm'",
    )  # fmt: skip
    ends = pd.concat([CROSSED, CROSSED.assign(days=9)])
    stops(
        lambda: (
            study(CROSSED[["id", "arm"]], crossover=True)
            .table(ends, columns=False)
            .add_survival(**SURVIVAL)
        ),
        "Choose one endpoint",
    )


# ---- rates


def test_the_counts_beside_a_rate_say_how_many_of_them_it_uses() -> None:
    page = only_page(rates(stats=["events", "n", "{rate:.1f}"]))
    assert row(page, "Events") == ["3", "1"]
    note = (
        "Excluded from the rates: 1 subject with missing days on drug. The counts "
        "include this subject: 4 events, 2 of them in the rates; 3 subjects with an "
        "event, 2 of them in the rates."
    )
    assert note in page.notes
    alone = only_page(rates())
    assert "Excluded from the rates: 1 subject with missing days on drug." in (
        alone.notes
    )
    said = rates(stats=["events", "rate"]).explain("Rash > Rate", "A").text
    assert "The rate uses 1 of 3 events, because" in said
    other = rates(stats=["n", "rate"], count="subjects")
    said = other.explain("Rash > Rate", "A").text
    assert "The rate uses 1 of 2 subjects, because" in said
    assert "The rate uses" not in other.explain("Rash > Rate", "B").text


def test_a_lost_subject_without_an_event_changes_no_count() -> None:
    people = ADSL.assign(**{"days on drug": [100, None, 100, 50, 30, 40, 50, 60]})
    page = only_page(rates(people, stats=["events", "rate"]))
    assert "Excluded from the rates: 1 subject with missing days on drug." in page.notes


def test_times_as_text_stop() -> None:
    text = ADSL.assign(**{"days on drug": ["100", "200", None, *"12345"]})
    stops(lambda: rates(text), "time=: days on drug holds numbers as text", "Convert")
    days = EVENTS.assign(day=["1", "2", "3", "4"])
    table = study().table(days)
    said = {**RATE, "count": "subjects", "until": "day"}
    with pytest.raises(ts.InputError, match="until=: day holds numbers as text"):
        table.add_rate("term", **said)  # at once, and not at the first output


@pytest.mark.parametrize("unit", ["days", "Days", "weeks", "Weeks", "week"])
def test_the_length_of_a_year_is_noted_for_days_and_weeks(unit: str) -> None:
    page = only_page(rates(time_unit=unit))
    assert "1 year = 365.25 days." in page.notes


def test_the_times_are_read_once(monkeypatch: pytest.MonkeyPatch) -> None:
    from tabsummary._data import Data

    seen: list[str] = []
    real = Data.floats

    def floats(self: Data, name: str, *more: str) -> Any:
        seen.append(name)
        return real(self, name, *more)

    monkeypatch.setattr(Data, "floats", floats)
    few = EVENTS.assign(day=1, visit=["a", "b", "c", "d"])
    table = study().table(few, row_groups="visit", total=True)
    said = {**RATE, "count": "subjects", "until": "day"}
    assert table.add_rate("term", **said).pages
    assert seen.count("days on drug") <= 2, seen  # to check it, and to calculate


# ---- .explain()


def test_a_name_above_several_statistics_lists_its_rows() -> None:
    table = rates(stats=["n", "rate (ci)"])
    stops(
        lambda: table.explain("Rash", "A"),
        "2 rows", "'term > Rash > n' or 'term > Rash > Rate \\(95% CI\\)'",
    )  # fmt: skip
    right = table.explain("term > Rash > Rate (95% CI)", "A").text
    assert right.startswith("term > Rash > Rate (95% CI) | A: ")
    one = rates(stats=["rate (ci)"])
    assert "Rash > Rate (95% CI) | A: " in one.explain("Rash", "A").text
    stops(lambda: table.explain("Rahs", "A"), "Did you mean 'Rash'")
    stops(lambda: table.explain("zzz", "A"), "The rows are: 'term > Rash > n'")


# ---- finished numbers


def test_numbers_as_text_cannot_get_decimals() -> None:
    own = pd.DataFrame({"row": "AUC", "arm": ["A", "B"], "mean": ["0.125", "2"]})

    def table(stats: str) -> Any:
        return ts.table().add_numbers(own, rows="row", columns="arm", stats=stats)

    said = "mean holds numbers as text. Convert the variable first"
    stops(lambda: table("{mean:.1f}"), "add_numbers\\(\\)", said)
    stops(lambda: table("{mean}").precision(mean=".1f"), said)
    assert row(only_page(table("{mean}")), "AUC") == ["0.125", "2"]
    mixed = own.assign(mean=["0.125", "NE"])
    stops(
        lambda: ts.table().add_numbers(
            mixed, rows="row", columns="arm", stats="{mean:.1f}"
        ),
        "must be numeric, but it holds 'NE'",
    )


# ---- a wrong form of a call


def test_a_call_that_python_would_stop_says_what_to_write() -> None:
    table = study().table(TTE)
    stops(lambda: table.add_survival("days"), "add_survival\\(\\)", "'days'", "time=")
    stops(lambda: table.add_model(value="days"), 'add_model\\("linear"')
    stops(lambda: table.add_numbers(), "add_numbers\\(\\)", "data frame", "rows=")
    stops(lambda: table.add_numbers({"a": [1]}), "add_numbers\\(\\)", "'dict'")
    stops(lambda: table.add_part("Safety"), "no .*add_part", r"ts\.concat")
    stops(lambda: ts.table(ADSL, "id"), "table\\(\\)", "'id'", "id=")
    stops(lambda: study().table(TTE, ADSL), "table\\(\\)", "DataFrame", "where=")


def test_a_title_can_be_a_list() -> None:
    table = survival(stats="median")
    listed, plain = table.title(["Table 1", "Time"]), table.title("Table 1", "Time")
    assert str(listed) == str(plain) != str(table)
    assert str(table.title(("Table 1", "Time"), bold=True)) == str(plain)


def test_short_forms_as_a_dictionary() -> None:
    text = str(survival(stats="median").add_footnote({"SD": "standard deviation"}))
    assert "SD, standard deviation" in text


def test_pipe_needs_a_function_that_returns_a_table() -> None:
    table = survival(stats="median")
    stops(lambda: table.pipe("x"), "pipe\\(\\)", "function", "'x'")
    stops(lambda: table.pipe(lambda t: None), "return a table", "Write return")
    assert table.pipe(lambda t, x: t.title(x), "T")._title() == ("T",)


def test_save_returns_the_table(tmp_path: Path) -> None:
    """So ``table = (... .save("t1.docx"))`` still is a table."""
    table = study().table(pages="arm").add_summary("age", stats="mean")
    with pytest.raises(ValueError, match=r"name of a file.*'table.docx'"):
        table.save()
    files = [tmp_path / "a.html", tmp_path / "b.rtf"]
    assert table.save(*files, data=True) is table
    assert table.save(tmp_path / "{arm}.html") is table
    assert all(path.exists() for path in [*files, tmp_path / "A.html"])
    held = io.BytesIO()
    assert table.save(held, format="html") is table
    assert held.getvalue()


def test_one_row_for_each_section_names_its_variable() -> None:
    table = study().table(TTE, row_groups="cnsr").add_summary("age", stats=["mean"])
    assert "age, mean" in str(table)


# ---- capitals


def test_the_kind_of_a_model_and_statistics_in_capitals() -> None:
    data = ADSL.assign(change=[2, 5, 6, 7, 9, 13, 4, 8])
    said = {"value": "change", "predictors": ["arm", "age"], "classes": ["arm"],
            "reference": {"arm": "A"}}  # fmt: skip

    def table(kind: str, stats: Any) -> str:
        return str(
            ts.table(data, one_row_per_subject=True).add_model(
                kind, stats=stats, **said
            )
        )

    small = table("linear", ["n", "estimate (90% ci)", "estimate (se)", "p-value"])
    assert table(
        " Linear", ["n", "Estimate (90% CI)", "ESTIMATE (SE)", "P-Value"]
    ) == small  # fmt: skip
    assert str(survival(stats=["MEDIAN (CI)", "EVENTS (%)"])) == str(
        survival(stats=["median (ci)", "events (%)"])
    )


# ---- headings


def test_the_name_of_a_survival_step_stands_there_once() -> None:
    first = study().table(TTE).add_summary("age", stats="mean")
    rows = first.add_survival(**SURVIVAL, stats=["events (%)", "median", "q1, q3"])
    assert names(rows) == ["age, mean", "days", "Events, n (%)", "Median", "Q1, Q3"]
    alone = first.add_survival(**SURVIVAL, stats=["median"])
    assert names(alone) == ["age, mean", "days", "Median"]
    across = study().table(TTE, columns="arm", stats_in_columns=True).add_summary(
        "age", stats="mean").add_survival(
        **SURVIVAL, times=3, stats=["median", "at risk"])  # fmt: skip
    assert names(across) == ["age", "days", "At 3 days"]


def test_two_steps_of_one_variable_have_one_heading() -> None:
    table = survival(stats=["median", "q1, q3"])
    both = table.add_survival(**SURVIVAL, stats=["events (%)"])
    assert names(both) == ["days", "Median", "Q1, Q3", "Events, n (%)"]
    ages = study().table().add_summary("age", stats=["mean", "sd"])
    two = ages.add_summary("age", stats=["median"])
    assert names(two) == ["age", "Mean", "SD", "Median"]
    three = two.add_summary("age", stats=["n"])
    assert names(three) == ["age", "Mean", "SD", "Median", "n"]
    p = two.add_comparison("p-value")
    assert sum(cells[-1] != "" for _, cells in only_page(p).rows) == 1
    ratio = only_page(both.add_comparison("hazard ratio (ci)", reference="A"))
    assert len([x for x, _ in ratio.rows if "azard" in x]) == 1


def test_steps_that_differ_keep_their_headings() -> None:
    ages = study().table().add_summary("age", stats=["mean", "sd"])
    some = ages.add_summary("age", stats=["median"], where={"age": ">61"})
    assert names(some) == ["age", "Mean", "SD", "age", "Median"]
    other = survival(stats=["median", "q1, q3"]).add_survival(
        **{**SURVIVAL, "event": {"cnsr": 1}}, stats=["median", "q1, q3"]
    )
    assert names(other).count("days") == 2


@pytest.mark.parametrize("stats", ["median", ["median"]])
def test_one_statistic_is_named_once(stats: Any) -> None:
    for table in (
        study().table().add_summary("age", stats=stats),
        survival(stats=stats),
    ):
        heads = " ".join("\n".join(column) for column in only_page(table).columns)
        assert str(table).count("Median") == (1 if isinstance(stats, list) else 2)
        assert ("Median" in str(table)) and "Median" not in heads


def test_a_dictionary_in_stats_has_labels_and_no_columns() -> None:
    """Else each column would silently get the statistics of all of them."""
    data = pd.DataFrame({"age": [61, 70], "weight": [70.5, 81], "sex": ["F", "M"]})
    table = ts.table(data, one_row_per_subject=True)
    each = {"age": "mean (sd)", "weight": "median (q1, q3)"}
    stops(
        lambda: table.add_summary("age", "weight", stats=each),
        re.escape('.add_summary("age", stats="mean (sd)")'),
        re.escape('.add_summary("weight", stats="median (q1, q3)")'),
    )
    stops(lambda: table.add_summary("age", "weight", stats={"age": "mean"}), "label")
    stops(lambda: table.add_count("sex", stats={"sex": "n"}), "label")
    # The one column of a step can be its own label.
    both = table.add_summary(["age", "weight"], stats={"Average": "mean"})
    assert "Average" in repr(both)


def test_a_dictionary_with_a_function_shows_a_step_to_write() -> None:
    data = pd.DataFrame({"age": [61, 70], "weight": [70.5, 81]})
    each = {"age": lambda x: x.max(), "weight": "mean"}
    stops(
        lambda: ts.table(data, one_row_per_subject=True).add_summary(
            "age", "weight", stats=each
        ),
        re.escape('.add_summary("weight", stats="mean")'),
    )
