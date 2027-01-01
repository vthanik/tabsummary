"""An empty label leaves out the line with the name of a column."""

import pandas as pd
import pytest

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {"arm": ["A", "A", "B"], "sex": ["F", "M", "F"], "age": [61, 70, 58]}
)


@pytest.fixture
def table():
    return ts.table(PEOPLE, id="row", columns="arm")


def labels(table):
    return [label for page in table.pages for label, _ in page.rows]


def test_the_line_goes_and_the_heading_says_what_the_cells_show(table):
    outcome = table.add_part("Outcome").add_count("sex", label="")
    both = outcome.add_part("Baseline").add_summary("age", stats=["n", "mean"])
    assert labels(both) == ["Outcome, n (%)", "F", "M", "Baseline", "age", "n", "Mean"]
    assert both.pages[0].rows[1] == ("F", ["1 (50.0)", "1 (100)"])


def test_with_more_steps_each_row_says_it(table):
    part = table.add_part("Outcome").add_count(label="Any").add_count("sex", label="")
    both = part.add_part("Baseline").add_summary("age", stats=["n", "mean"])
    assert labels(both)[:4] == ["Outcome", "Any, n (%)", "F, n (%)", "M, n (%)"]


def test_one_kind_of_cells_stands_above_the_columns(table):
    outcome = table.add_part("Outcome").add_count("sex", label="")
    assert labels(outcome.add_part("Again").add_count("sex")) == [
        "Outcome", "F", "M", "Again", "sex", "F", "M",
    ]  # fmt: skip


def test_labels_can_be_empty_too():
    table = ts.table(PEOPLE, id="row", columns="arm", labels={"age": "", "sex": ""})
    both = table.add_part("Age").add_summary("age", stats=["n", "mean"])
    both = both.add_part("Sex").add_count("sex")
    assert labels(both) == ["Age", "n", "Mean", "Sex, n (%)", "F", "M"]


def test_the_report_finds_the_part_by_its_printed_heading(table):
    outcome = table.add_part("Outcome").add_count("sex", label="")
    both = outcome.add_part("Baseline").add_summary("age", stats=["n", "mean"])
    assert "Outcome, n (%)" in repr(both.cells(rows="Outcome, n (%)", bold=True))


def test_one_row_needs_a_text(table):
    with pytest.raises(ts.InputError, match="text of one row"):
        table.add_count(label="")


def test_a_page_and_a_section_without_a_label():
    data = {"labels": {"sex": ""}, "id": "row", "columns": "arm"}
    table = ts.table(PEOPLE, pages="sex", **data).add_summary("age", stats="mean")
    assert [page.label for page in table.pages] == ["F", "M"]
    printed = repr(table)
    assert "\nF\n" in f"\n{printed}" and ": F" not in printed
    table = ts.table(PEOPLE, sections="sex", **data).add_summary("age", stats=["n"])
    assert table.pages[0].label is None and "sex" not in repr(table)
    assert "\nage " in repr(table)


def test_the_p_value_of_the_variable_stands_in_its_first_row():
    many = pd.concat([PEOPLE] * 8, ignore_index=True)
    lines = [ts.table(many, id="row", columns="arm").add_count("sex", label=text)
             for text in ("", "Sex")]  # fmt: skip
    for more in (lambda one: one, lambda one: one.add_summary("age", stats="mean")):
        bare, named = (more(one).add_comparison("p-value").pages[0] for one in lines)
        (_, first), (_, second), *_ = bare.rows
        assert first[-1] == named.rows[0][1][-1] != ""
        assert second[-1] == ""
        assert len(bare.rows) == len(named.rows) - 1
        assert bare.notes == named.notes
