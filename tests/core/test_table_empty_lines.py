"""Empty lines: one between two steps, and none between two steps of one row.

They follow from the program. So another data cut never moves one.
"""

from typing import Any

import pandas as pd
import pytest
import tabreport as tr
from table_data import CLASSES, EVENTS, SEVERITY, SUBJECTS, safety
from test_table_label import printed

import tabsummary as ts

ANY = "Any event"
SERIOUS = {"serious": "Y"}


def events(**words: Any) -> Any:
    return safety().table(EVENTS, per_subject={"sev": SEVERITY}, **words)


def test_two_steps_of_one_row_stand_together() -> None:
    table = events().add_count(rows=ANY).add_count(rows="Serious", where=SERIOUS)
    assert printed(table) == [ANY, "Serious"]
    table = safety().table().add_summary("age", stats="mean")
    table = table.add_summary("weight", stats="mean").add_count(rows="All")
    assert "" not in printed(table)


def test_all_other_steps_have_one_between_them() -> None:
    table = events().add_count(rows=ANY).add_count("sev", label="Worst")
    table = table.add_count(rows={"Mild": {"sev": "MILD"}, "Serious": SERIOUS})
    assert printed(table.add_count(rows="Last")) == [
        ANY, "", "Worst", "  MILD", "  MODERATE", "  SEVERE", "", "Mild", "Serious",
        "Last",
    ]  # fmt: skip


def test_the_number_of_rows_in_the_data_changes_nothing() -> None:
    """Of a column without a heading one value is left here, and it is a block."""
    table = events().add_count(rows=ANY)
    table = table.add_count("sev", where=SERIOUS, label=False).add_count(rows="Last")
    assert printed(table) == [ANY, "", "SEVERE", "", "Last"]


def test_none_between_a_row_and_its_values() -> None:
    table = events().add_count("sev", rows=ANY).add_count(rows="Last")
    assert printed(table) == [
        ANY, "  MILD", "  MODERATE", "  SEVERE", "", "Last",
    ]  # fmt: skip


@pytest.mark.parametrize("words", [{"at_least": 1}, {"top": 1}])
def test_one_below_a_row_above_classes(words: Any) -> None:
    words["inside"] = "class"
    table = events(levels={"class": CLASSES}).add_count("term", rows=ANY, **words)
    assert printed(table)[:3] == [ANY, "", "Allergy"]
    table = events(levels={"class": CLASSES})
    named = table.add_count("term", rows=ANY, label="Events", **words)
    assert printed(named)[:4] == ["Events", "  Any event", "", "  Allergy"]


def test_in_a_block_it_is_the_same() -> None:
    table = events().add_count(rows=ANY)
    table = table.add_count(rows="Serious", where=SERIOUS).add_count("sev")
    made = ts.concat({"Safety": table, "": events().add_count(rows="Last")})
    assert [line.split(",")[0] for line in printed(made)] == [
        "Safety", "  Any event", "  Serious", "", "  sev", "    MILD", "    MODERATE",
        "    SEVERE", "", "Last",
    ]  # fmt: skip


def test_in_each_section_it_is_the_same() -> None:
    table = events(row_groups="class").add_count(rows=ANY)
    table = table.add_count(rows="Serious", where=SERIOUS).add_count("sev")
    found = [line.split(",")[0].strip() for line in printed(table)]
    assert found[:6] == ["Allergy", ANY, "Serious", "", "MILD", "MODERATE"]


def test_finished_numbers_are_a_block() -> None:
    own = pd.DataFrame({"label": "AUC", "arm": ["Placebo", "Drug"], "auc": [1, 2]})
    table = safety().table().add_count(rows="All")
    table = table.add_numbers(own, rows="label", columns="arm", stats="{auc:.1f}")
    assert printed(table)[1] == ""


def test_the_values_beside_their_variable() -> None:
    """The heading stands in its own column, and the line above it stays."""
    table = safety().table(layout="tabular").add_count(rows="All")
    lines = str(table.add_count("sex").add_count("stage")).splitlines()
    at = next(i for i, line in enumerate(lines) if line.startswith("All"))
    assert not lines[at + 1].strip() and lines[at + 2].startswith("sex")


def test_the_look_can_take_all_of_them_away() -> None:
    table = events().add_count(rows=ANY).add_count("sev").add_count(rows="Last")
    bare = tr.Theme().blank_lines(visible=False)
    for made in (table.blank_lines(visible=False), table.theme(bare),
                 table.theme("journal")):  # fmt: skip
        assert "" not in printed(made)
    assert printed(table.theme(bare).blank_lines(visible=True)) == printed(table)


def test_a_study_of_one_row_each_is_one_block() -> None:
    people = ts_table(SUBJECTS)
    assert "" not in printed(people)


def ts_table(data: Any) -> Any:
    table = ts.table(data, one_row_per_subject=True)
    for name in ("age", "weight"):
        table = table.add_summary(name, stats="median")
    return table.add_count(rows="All")
