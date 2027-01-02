"""Headings, rows and columns that have nothing to show do not print."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from table_data import (
    EVENTS,
    SUBJECTS,
    VISITS,
    heading,
    labels,
    only_page,
    pilot_safety,
    row,
    safety,
)

import tabsummary as ts

NEVER = "99%"


def lines(table: Any) -> list[str]:
    return [line.rstrip() for line in repr(table).splitlines()]


# ---- a heading without rows


def test_a_step_without_rows_has_no_heading() -> None:
    table = safety().table(EVENTS)
    page = only_page(table.add_count("class").add_count("term", at_least=NEVER))
    assert labels(page) == ["class", "Allergy", "Nervous system"]
    # the step before it says another statistic, so each row names its own
    both = table.add_count(rows="Any", stats="n (%) [events]")
    page = only_page(both.add_count("term", at_least=NEVER))
    assert [label for label, _ in page.rows] == ["Any, n (%) [events]"]
    # nobody has a serious Dizziness
    page = only_page(
        table.add_count("class").add_count(
            "term", where={"serious": "Y", "term": "Dizziness"}
        )
    )
    assert "term" not in labels(page)


def test_the_heading_above_the_names_goes_too() -> None:
    table = safety().table(EVENTS).add_count(rows="Any")
    assert not any("term" in line for line in lines(table.add_count(
        "term", at_least=NEVER))[:-1])  # fmt: skip
    # women have such a term, men have none: one heading for both pages
    pages = safety().table(EVENTS, pages="sex").add_count(rows="Any")
    both = repr(pages.add_count("term", at_least="70%"))
    assert both.count("\nterm") == 2


def test_a_block_without_rows_has_no_heading() -> None:
    table = safety().table().add_summary("age", stats="mean")
    events = safety().table(EVENTS)
    rare = events.add_count("term", inside="class", at_least=NEVER)
    page = only_page(ts.concat({"": table, "Events": rare}))
    assert labels(page) == ["age"]
    some = events.add_count("term", at_least=NEVER).add_count(rows="Any event")
    page = only_page(ts.concat({"": table, "Events": some}))
    assert labels(page) == ["age", "Events", "Any event"]


@pytest.mark.parametrize("part", [False, True])
def test_a_table_without_rows_says_so(part: bool) -> None:
    table = safety().table(EVENTS).add_count("class", at_least=NEVER)
    table = table.add_count("term", at_least=NEVER)
    table = ts.concat({"Events": table}) if part else table
    assert only_page(table).rows == [("No data", ["", ""])] or labels(
        only_page(table)
    ) == ["No data"]
    said = lines(table)
    assert sum("No data" in line for line in said) == 1
    assert not {"class", "term", "Events"} & {line.strip() for line in said}


# ---- the headings of sections in columns


def by_visit(**words: Any) -> Any:
    return safety(labels={"param": "Test", "visit": "Visit", "value": "Value"}).table(
        VISITS, levels={"visit": "visit_n"}, **words
    )


def headings(table: Any) -> list[str]:
    """The lines above the first row, as they print."""
    said, rule = lines(table), "─" * 10
    from_, to = [i for i, line in enumerate(said) if line.startswith(rule)][:2]
    return said[from_ + 1 : to]


@pytest.mark.parametrize("layout", ["compact", "tabular"])
def test_sections_in_a_column_print_their_heading_once(layout: Any) -> None:
    table = by_visit(row_groups="visit", where={"param": "Weight"}, layout=layout)
    table = table.add_summary("value", stats=["n", "mean"])
    assert "\n".join(headings(table)).count("Visit") == 1


def test_each_section_in_a_column_has_one_heading() -> None:
    table = by_visit(
        row_groups=["param", "arm", "visit"], stats_in_columns=True, columns=False,
        layout="tabular",
    )  # fmt: skip
    table = table.add_summary("value", stats=["n", "mean"])
    text = headings(table)
    said = "\n".join(text)
    assert [said.count(x) for x in ("Test", "arm", "Visit", "Value")] == [1, 1, 1, 1]
    # the names of the visits stand in the last column
    assert text[-1].split()[:3] == ["Test", "arm", "Visit"]


def test_a_section_in_a_row_keeps_its_heading_beside_one_in_a_column() -> None:
    table = by_visit(row_groups=["param", "visit"], layout={"visit": "tabular"})
    table = table.add_summary("value", stats=["n", "mean"])
    said = "\n".join(headings(table))
    assert said.count("Test") == said.count("Visit") == 1


def test_a_visit_beside_its_numbers_stands_in_a_column_already() -> None:
    def made(groups: Any, **words: Any) -> Any:
        table = by_visit(row_groups=groups, **words)
        return lines(table.add_summary("value", stats="mean"))

    both = ["param", "visit"]
    assert made(both, layout={"visit": "tabular"}) == made(both)
    alone: Any = {"where": {"param": "Weight"}}
    for layout in ("tabular", {"visit": "tabular"}):
        assert made("visit", layout=layout, **alone) == made("visit", **alone)


# ---- "Missing" where nobody is counted

GRADED = pd.DataFrame(
    [
        *EVENTS.itertuples(index=False, name=None),
        ("S01", "Allergy", "Rash", None, "", "N", "Y", ""),
    ],
    columns=EVENTS.columns,
)
"""S01 has Rash with grade 1, 3 and once without a grade: the highest is 3."""


def split(table: Any) -> list[tuple[str, ...]]:
    return [heading(one) for one in only_page(table).columns]


def test_no_column_for_a_missing_grade_that_nobody_ends_up_in() -> None:
    table = safety().table(
        GRADED, columns=["arm", "grade"], per_subject={"grade": "highest"}
    )
    table = table.add_count("term")
    assert not [one for one in split(table) if "Missing" in one]
    assert [one[-1] for one in split(table)] == ["1", "2", "3"] * 2
    # Rash, Placebo: S01 with grade 3
    assert row(only_page(table), "Rash")[:3] == ["0", "0", "1 (25.0)"]


def test_the_column_stays_if_somebody_is_counted_there() -> None:
    only = GRADED.copy()
    only.loc[(only["id"] == "S05") & (only["term"] == "Rash"), "grade"] = float("nan")
    table = safety().table(
        only, columns=["arm", "grade"], per_subject={"grade": "highest"}
    ).add_count("term")  # fmt: skip
    # both treatments have it, though only S05 of Drug is there
    assert [one[-1] for one in split(table)] == ["1", "2", "3", "Missing"] * 2
    assert row(only_page(table), "Rash")[-1] == "1 (20.0)"
    assert row(only_page(table), "Rash")[3] == "0"


def test_no_missing_column_that_the_condition_of_the_rows_empties() -> None:
    table = safety().table(GRADED, columns=["arm", "grade"])
    table = table.add_count("term", where={"serious": "Y"})
    assert not [one for one in split(table) if "Missing" in one]


def test_no_missing_row_for_a_missing_grade_that_nobody_ends_up_in() -> None:
    table = safety().table(GRADED, per_subject={"grade": "highest"})
    assert labels(only_page(table.add_count("grade"))) == ["1", "2", "3"]


# ---- a detail that does not apply

PEOPLE = SUBJECTS.assign(
    status=["Done", "Stopped", "Done", "Stopped", "Done", "Stopped", "Stopped", "Done",
            "Ongoing", "Done"],
    why=[None, "Event", None, None, None, "Moved", "Event", None, None, None],
)  # fmt: skip
"""Stopped: S02 S04 | S06 S07, with the reason Event, none, Moved, Event."""


def people_of(**words: Any) -> Any:
    said = {"id": "id", "by": "arm", "where": {"safe": "Y"},
            "levels": {"arm": ["Placebo", "Drug"]}}  # fmt: skip
    return ts.subject_data(PEOPLE, **{**said, **words})


def test_a_detail_prints_only_below_the_values_that_have_one() -> None:
    page = only_page(people_of().table().add_count("why", inside="status"))
    assert labels(page) == [
        "Done", "Ongoing", "Stopped", "Event", "Moved", "Missing",
    ]  # fmt: skip
    assert row(page, "Missing") == ["1 (25.0)", "0"]
    assert row(page, "Done") == ["2 (50.0)", "2 (40.0)"]


def test_a_detail_with_values_in_order_does_not_print_zeros_either() -> None:
    people = people_of(levels={"arm": ["Placebo", "Drug"], "why": ["Event", "Moved"]})
    page = only_page(people.table().add_count("why", inside="status"))
    assert labels(page) == [
        "Done", "Ongoing", "Stopped", "Event", "Moved", "Missing",
    ]  # fmt: skip


def test_a_detail_is_asked_of_all_treatments_of_the_page() -> None:
    page = only_page(
        people_of().table(row_groups="sex").add_count("why", inside="status")
    )
    # Women who stopped: S02 Event | S06 Moved, S07 Event. Men: S04 without a reason,
    # but others on the page have one.
    names = labels(page)
    men = names[names.index("M") :]
    assert men == ["M", "Done", "Ongoing", "Stopped", "Event", "Moved", "Missing"]
    women, men = people_of().table(pages="sex").add_count("why", inside="status").pages
    # A row of the subject data prints on every page, also with zeros.
    assert labels(women) == [
        "Done", "Ongoing", "Stopped", "Event", "Moved", "Missing",
    ]  # fmt: skip
    assert labels(men) == ["Done", "Ongoing", "Stopped"]


def test_at_least_looks_at_a_value_without_a_detail_itself() -> None:
    table = people_of().table()
    page = only_page(table.add_count("why", inside="status", at_least="40%"))
    # Done 2 of 4 | 2 of 5. Event 1 of 4 | 1 of 5.
    assert labels(page) == ["Done"]


def test_the_reasons_of_the_pilot_study_stand_below_discontinued() -> None:
    table = pilot_safety().table().add_count("DCSREAS", inside="EOSSTT")
    names = labels(only_page(table))
    assert names[:2] == ["COMPLETED", "DISCONTINUED"] or names[0].upper() == "COMPLETED"
    assert "Missing" not in names


@pytest.mark.parametrize("row_groups", [None, "severity"])
def test_a_part_without_records_says_so(row_groups: str | None) -> None:
    """It was left out without a word, and nobody saw that events were missing."""
    people = pd.DataFrame({"id": [1, 2], "arm": ["A", "B"], "age": [50, 60]})
    nobody = pd.DataFrame({"id": [], "term": [], "severity": []})
    table = ts.subject_data(people, id="id", by="arm").table()
    blocks = {
        "Age": table.add_summary("age", stats="mean"),
        "Events": table.add_count("term", data=nobody, row_groups=row_groups),
    }
    table = ts.concat(blocks)
    assert labels(only_page(table))[-2:] == ["Events", "No data"]
    more = repr(ts.concat({**blocks, "Women": blocks["Age"]}))
    assert "No data" not in more[more.index("Women") :]


def test_columns_of_an_empty_data_frame_need_their_values():
    empty = pd.DataFrame({"id": [1], "severity": ["mild"], "term": ["Rash"]}).iloc[:0]
    with pytest.raises(ts.InputError, match=r'no columns\..*levels=\{"severity": \['):
        repr(ts.table(empty, id="id", columns="severity").add_count("term"))
    levels = {"severity": ["mild", "severe"]}
    made = ts.table(empty, id="id", columns="severity", levels=levels)
    text = repr(made.add_count("term"))
    assert "severe" in text and "No data" in text
