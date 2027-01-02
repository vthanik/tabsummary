"""``label=False`` and an empty label leave out the line with the name of a column."""

import pandas as pd
import pytest

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {"arm": ["A", "A", "B"], "sex": ["F", "M", "F"], "age": [61, 70, 58]}
)


@pytest.fixture
def table():
    return ts.table(PEOPLE, one_row_per_subject=True, columns="arm")


def labels(table):
    return [label for page in table.pages for label, _ in page.rows]


def test_the_line_goes_and_the_heading_says_what_the_cells_show(table):
    both = ts.concat({
        "Outcome": table.add_count("sex", label=False),
        "Baseline": table.add_summary("age", stats=["n", "mean"]),
    })  # fmt: skip
    assert labels(both) == ["Outcome, n (%)", "F", "M", "Baseline", "age", "n", "Mean"]
    assert both.pages[0].rows[1] == ("F", ["1 (50.0)", "1 (100)"])


def test_with_more_steps_each_row_says_it(table):
    both = ts.concat({
        "Outcome": table.add_count(rows="Any").add_count("sex", label=False),
        "Baseline": table.add_summary("age", stats=["n", "mean"]),
    })  # fmt: skip
    assert labels(both)[:4] == ["Outcome", "Any, n (%)", "F, n (%)", "M, n (%)"]


def test_one_kind_of_cells_stands_above_the_columns(table):
    sexes = {"Outcome": table.add_count("sex", label=False)}
    assert labels(ts.concat({**sexes, "Again": table.add_count("sex")})) == [
        "Outcome", "F", "M", "Again", "sex", "F", "M",
    ]  # fmt: skip


def test_labels_can_be_empty_too():
    table = ts.table(
        PEOPLE, one_row_per_subject=True, columns="arm", labels={"age": "", "sex": ""}
    )
    age = table.add_summary("age", stats=["n", "mean"])
    both = ts.concat({"Age": age, "Sex": table.add_count("sex")})
    assert labels(both) == ["Age", "n", "Mean", "Sex, n (%)", "F", "M"]


def test_the_report_finds_the_block_by_its_printed_text(table):
    both = ts.concat({
        "Outcome": table.add_count("sex", label=False),
        "Baseline": table.add_summary("age", stats=["n", "mean"]),
    })  # fmt: skip
    assert "Outcome, n (%)" in repr(both.cells(rows="Outcome, n (%)", bold=True))


def test_one_row_needs_a_text(table):
    with pytest.raises(ts.InputError, match="text of the row"):
        table.add_count(rows="")


def test_a_page_and_a_section_without_a_label():
    data = {"labels": {"sex": ""}, "count_rows": True, "columns": "arm"}
    table = ts.table(PEOPLE, pages="sex", **data).add_summary("age", stats="mean")
    assert [page.label for page in table.pages] == ["F", "M"]
    printed = repr(table)
    assert "\nF\n" in f"\n{printed}" and ": F" not in printed
    table = ts.table(PEOPLE, row_groups="sex", **data).add_summary("age", stats=["n"])
    assert table.pages[0].label is None and "sex" not in repr(table)
    assert "\nage " in repr(table)


def test_the_p_value_of_the_variable_stands_in_its_first_row():
    many = pd.concat([PEOPLE] * 8, ignore_index=True)
    table = ts.table(many, one_row_per_subject=True, columns="arm")
    lines = [table.add_count("sex", label=shown) for shown in (False, None)]
    for more in (lambda one: one, lambda one: one.add_summary("age", stats="mean")):
        bare, named = (more(one).add_comparison("p-value").pages[0] for one in lines)
        (_, first), (_, second), *_ = bare.rows
        assert first[-1] == named.rows[0][1][-1] != ""
        assert second[-1] == ""
        assert len(bare.rows) == len(named.rows) - 1
        assert bare.notes == named.notes
