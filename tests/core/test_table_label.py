"""``rows=`` adds counted rows, and ``label=`` is the line above the rows of a step.

All numbers are counted by hand from the lists in ``table_data.py``:

    Serious          S01 | S06
    Serious, related S01 | nobody
    The worst one    Mild S02 S03 | S08, moderate S04 | S05 S07, severe S01 | S06
"""

import re
from typing import Any

import pytest
from table_data import (
    CLASSES,
    EVENTS,
    SEVERITY,
    labels,
    only_page,
    row,
    safety,
    stops,
)

import tabsummary as ts

ANY = "Any event"
SERIOUS: dict[str, Any] = {"Any serious event": {}, "Related": {"related": "RELATED"}}
DAYS = {"count": "events", "time": "age", "time_unit": "days"}


def events(**words: Any) -> Any:
    return safety().table(EVENTS, **words)


def printed(table: Any) -> list[str]:
    """The names of the rows as they print, with their indent and the empty lines."""
    lines = str(table).splitlines()
    rules = [i for i, line in enumerate(lines) if line.startswith("───")]
    return [re.split(r" {2,}(?=\S)", x.rstrip())[0] if x[:1] != " " else
            "  " * ((len(x) - len(x.lstrip())) // 2) + re.split(r" {2,}", x.strip())[0]
            for x in lines[rules[1] + 1 : rules[2]]]  # fmt: skip


# ---- rows=


def test_a_text_is_one_row_and_a_dictionary_several() -> None:
    page = only_page(events().add_count(rows=ANY))
    assert page.rows == [(ANY, ["4 (100)", "4 (80.0)"])]
    page = only_page(events().add_count(where={"serious": "Y"}, rows=SERIOUS))
    assert page.rows == [
        ("Any serious event", ["1 (25.0)", "1 (20.0)"]),
        ("Related", ["1 (25.0)", "0"]),
    ]


@pytest.mark.parametrize("more", [{}, {"inside": "class"}])
def test_a_text_is_a_dictionary_without_a_condition(more: Any) -> None:
    for names in ((), ("term",)) if not more else (("term",),):
        text = events().add_count(*names, rows=ANY, **more)
        assert str(text) == str(events().add_count(*names, rows={ANY: {}}, **more))


@pytest.mark.parametrize(
    "said, words",
    [
        ("", ["text of the row"]),
        ({}, ["dictionary"]),
        ([ANY, "Related"], [r'\{"Any event": \{\}']),
        ({ANY: "Y"}, ["dictionary"]),
        ({"": {}}, ["text of the row"]),
        (5, ["text", "dictionary"]),
    ],
    ids=str,
)
def test_what_rows_cannot_be(said: Any, words: list[str]) -> None:
    stops(lambda: events().add_count(rows=said), "rows=", *words)
    stops(lambda: events().add_rate(rows=said, **DAYS), r"add_rate\(\)", "rows=")


@pytest.mark.parametrize("said", [SERIOUS, {"Related": {"related": "RELATED"}}])
def test_rows_with_conditions_and_a_column_are_two_steps(said: Any) -> None:
    stops(
        lambda: events().add_count("term", rows=said),
        "step of their own", r"\.add_count\(rows=\{", r'\.add_count\("term"\)',
    )  # fmt: skip


@pytest.mark.parametrize("text", ["SEVERE", "severe", "Allergy"])
def test_a_value_of_the_column_is_no_new_row(text: str) -> None:
    table = events(per_subject={"sev": SEVERITY})
    stops(
        lambda: table.add_count("sev", inside="class", rows=text),
        "rows= adds a counted row, it does not choose values. "
        "For some values write where=",
    )  # fmt: skip


def test_the_name_of_a_level_is_no_new_row() -> None:
    table = events(per_subject={"grade": "highest"}, levels={"grade": {"Bad": ">=3"}})
    stops(lambda: table.add_count("grade", rows="bad"), "does not choose values")


def test_the_name_of_a_variable_is_no_row() -> None:
    """It would count everybody, and print the name of the variable beside it."""
    right = re.escape('rows={"Text of the row": {"serious": "Y"}}')
    yes = re.escape('rows=["serious"]')
    stops(lambda: events().add_count(rows="serious"), "is a variable", yes)
    stops(lambda: events().add_rate(rows="serious", **DAYS), "is a variable", right)
    stops(lambda: events().add_count("term", rows="serious"), "is a variable")
    stops(lambda: events().add_count("term", rows="term"), "the name of term")


def test_heading_is_gone_and_the_message_has_the_new_word() -> None:
    wrong: Any = {"heading": "Age"}
    for step in (
        lambda: events().add_count("term", **wrong),
        lambda: events().add_rate("term", **wrong, **DAYS),
        lambda: safety().table().add_summary("age", **wrong),
        lambda: safety().table().add_model("linear", value="weight", **wrong),
    ):
        stops(step, "has no heading=", 'the word here is label="Age"')


def test_a_label_has_no_numbers() -> None:
    stops(
        lambda: events().add_count(label=ANY),
        "a label has no numbers", r'rows="Any event"',
    )  # fmt: skip
    stops(lambda: events().add_rate(label=ANY, **DAYS), r'rows="Any event"')


def test_a_row_that_is_its_own_100_percent_stops() -> None:
    """Who is counted here is also who is 100 %."""
    words: Any = {"where": {"serious": "Y"}, "percent_of": ts.WITH_RECORD}
    stops(
        lambda: events().add_count(rows="Serious", **words),
        "always be 100 %", re.escape('rows={"Serious": {"serious": "Y"}}'),
    )  # fmt: skip
    whole = events(percent_of=ts.WITH_RECORD)
    stops(lambda: whole.add_count(rows="Serious", where={"serious": "Y"}), "always")


def test_100_percent_with_a_record_looks_at_the_filter_of_the_step() -> None:
    """The mild events: S01 S02 S03 | S05 S08. Related ones: S01 | S08."""
    table = events(percent_of=ts.WITH_RECORD).add_count(
        where={"sev": "MILD"},
        stats="n/N (%)",
        rows={"Mild": {}, "Related": {"related": "RELATED"}},
    )
    page = only_page(table)
    assert row(page, "Mild") == ["3/3 (100)", "2/2 (100)"]
    assert row(page, "Related") == ["1/3 (33.3)", "1/2 (50.0)"]
    assert page.notes == [
        "Percentages: 100 % is the subjects with a record (sev: MILD)."
    ]
    chosen = events(percent_of=ts.WITH_RECORD, per_subject={"sev": SEVERITY})
    page = only_page(chosen.add_count("sev", where={"sev": "MILD"}))
    assert "with a record (sev: MILD)" in " ".join(page.notes)


# ---- label=


def test_it_stands_above_the_rows_and_they_are_indented() -> None:
    words: Any = {"where": {"serious": "Y"}, "rows": SERIOUS}
    table = events().add_count(rows=ANY).add_count(label="Serious", **words)
    assert only_page(table).rows == [
        (ANY, ["4 (100)", "4 (80.0)"]),
        ("Serious", ["", ""]),
        ("Any serious event", ["1 (25.0)", "1 (20.0)"]),
        ("Related", ["1 (25.0)", "0"]),
    ]
    assert printed(table) == [
        ANY, "", "Serious", "  Any serious event", "  Related",
    ]  # fmt: skip


def test_it_replaces_the_name_of_the_column() -> None:
    table = events(per_subject={"sev": SEVERITY}, labels={"sev": "Severity"})
    page = only_page(table.add_count("sev", label="Maximum severity", stats="n"))
    assert page.rows == [
        ("Maximum severity", ["", ""]),
        ("MILD", ["2", "1"]), ("MODERATE", ["1", "2"]), ("SEVERE", ["1", "1"]),
    ]  # fmt: skip


def test_with_a_row_and_a_column_it_stands_above_both() -> None:
    table = events(per_subject={"sev": SEVERITY})
    table = table.add_count("sev", rows=ANY, label="Severity")
    assert printed(table) == [
        "Severity", "  Any event", "    MILD", "    MODERATE", "    SEVERE",
    ]  # fmt: skip


def test_above_classes() -> None:
    table = events(levels={"class": CLASSES})
    table = table.add_count("term", inside="class", label="Class and event")
    assert labels(only_page(table))[:3] == ["Class and event", "Allergy", "Itching"]
    page = only_page(table.add_count("term", inside="class", label="Again", stats="n"))
    assert "Again" in labels(page)


def test_above_statistics_and_in_the_row_of_one_mean() -> None:
    """Ages of Placebo: 60 65 70 81, of Drug: 62 71 68 55 74."""
    table = safety().table(labels={"age": "Age"})
    page = only_page(table.add_summary("age", label="Years", stats=["n", "mean"]))
    assert page.rows == [
        ("Years", ["", ""]), ("n", ["4", "5"]), ("Mean", ["69.0", "66.0"]),
    ]  # fmt: skip
    page = only_page(table.add_summary("age", label="Years", stats="mean"))
    assert page.rows == [("Years", ["69.0", "66.0"])]


def test_in_a_table_with_the_statistics_in_columns() -> None:
    table = safety().table(columns=["arm", ts.STATS], labels={"age": "Age"})
    page = only_page(table.add_summary("age", label="Start", stats=["n", "mean"]))
    assert page.rows == [("Start", ["4", "69.0", "5", "66.0"])]


def test_above_rates() -> None:
    """Events of S01 to S04: 7, in 276 days."""
    table = events().add_rate(rows=ANY, label="Rates", stats="events", **DAYS)
    assert [label.split(",")[0] for label, _ in only_page(table).rows] == ["Rates", ANY]
    assert only_page(table).rows[1][1] == ["7", "7"]


@pytest.mark.parametrize("wrong", [True, "", "  ", 5])
def test_what_it_cannot_be(wrong: Any) -> None:
    table = safety().table()
    stops(lambda: table.add_count("sex", label=wrong), "label=", "text", "False")
    stops(lambda: table.add_summary("age", label=wrong), "label=", "text", "False")
    stops(lambda: events().add_rate("term", label=wrong, **DAYS), "label=")


def test_one_label_for_several_columns_stops() -> None:
    table = safety().table()
    stops(
        lambda: table.add_count("sex", "race", label="Who"),
        "one label for 2 variables", "a step for each", r'labels=\{"sex": \.\.\.',
    )  # fmt: skip
    stops(lambda: table.add_summary("age", "weight", label="Body"), "one label")


def test_the_label_of_the_step_wins_over_that_of_the_table() -> None:
    table = safety().table(labels={"sex": "Sex at birth"})
    page = only_page(table.add_count("sex").add_count("sex", label="Sex"))
    assert [x for x in labels(page) if "ex" in x] == ["Sex at birth", "Sex"]


def test_false_where_no_line_is() -> None:
    stops(lambda: events().add_count(rows=ANY, label=False), "label=False")
    stops(lambda: events().add_count("sev", rows=ANY, label=False), "label=False")


def test_the_label_is_found_by_its_text() -> None:
    words: Any = {"where": {"serious": "Y"}, "rows": SERIOUS}
    table = events().add_count(rows=ANY).add_count(label="Serious", **words)
    assert "Counts 1 subject" in str(table.explain("Serious > Related", "Placebo"))
    exact = table.precision(percent=".0f", rows="Serious > Any serious event")
    assert row(only_page(exact), "Any serious event") == ["1 (25)", "1 (20)"]
    assert row(only_page(exact), ANY) == ["4 (100)", "4 (80.0)"]


def test_a_comparison_stands_beside_the_rows_below_a_label() -> None:
    table = events().add_count(rows=SERIOUS, where={"serious": "Y"})
    below = events().add_count(rows=SERIOUS, where={"serious": "Y"}, label="Serious")
    want = only_page(table.add_comparison("p-value")).rows
    assert only_page(below.add_comparison("p-value")).rows[1:] == want


@pytest.mark.parametrize("name", ["add_part", "add_heading", "heading"])
def test_a_step_for_a_heading_names_label_and_concat(name: str) -> None:
    with pytest.raises(AttributeError, match=f"There is no .{name}") as error:
        getattr(events(), name)("Safety")
    said = str(error.value)
    assert 'label="Text"' in said and "ts.concat(" in said
