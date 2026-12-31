"""What prints for everybody and nobody, own texts, empty lines, decimals."""

import pandas as pd
import pytest

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(1, 9),
        "arm": ["A"] * 4 + ["B"] * 4,
        "sex": ["F", "M", "F", "F", "M", "M", "F", "M"],
        "alive": ["yes"] * 8,
    }
)
people = ts.subject_data(PEOPLE, id="id", by="arm")
SIZE = "N = {n}"


@pytest.mark.parametrize(
    ("precision", "cell"),
    [
        (None, "4 (100)"),
        (".1f", "4 (100.0)"),
        (".1%", "4 (100.0%)"),
        (".0%", "4 (100%)"),
    ],
)
def test_what_you_write_is_what_prints_also_for_100_percent(precision, cell):
    table = people.summary("alive")
    if precision:
        table = table.precision(percent=precision)
    assert table.cell("yes", "A") == cell
    assert people.summary("alive").stats(categories="{n} ({percent:.1f})").cell(
        "yes", "A"
    ) == "4 (100.0)"  # fmt: skip


def test_nobody_in_the_group():
    women = PEOPLE[(PEOPLE["arm"] == "A") | (PEOPLE["sex"] == "M")]
    table = ts.subject_data(women, id="id", by="arm").crosstab(
        rows="sex", columns="alive", percent_of="row"
    )
    assert table.cell("F", "B | yes") == "0"
    assert table.stats(no_value="NA").cell("F", "B | yes") == "NA"
    assert table.stats(zero="0 (0.0)").cell("F", "B | yes") == "0"


def test_the_last_text_for_n_wins():
    table = people.texts({SIZE: "(N={n})"}).texts({SIZE: "[{n}]"}).summary("sex")
    assert "[4]" in str(table)
    assert people.texts({}).summary("sex").texts({}).frame.equals(
        people.summary("sex").frame
    )


def test_n_with_a_line_break_and_without_a_number():
    text = str(people.summary("sex").texts({SIZE: "(N={n})\nn (%)"})).split("\n")
    assert text[2].split() == ["(N=4)", "(N=4)"]
    assert text[3].split() == ["n", "(%)", "n", "(%)"]
    assert len({len(line) for line in text if line.startswith("─")}) == 1
    report = people.summary("sex").texts({SIZE: "n (%)"}).__tabreport__()
    assert "(%)" in report._repr_html_().partition("</thead>")[0]


def test_n_beside_a_name_changes_too():
    below = people.crosstab(rows="sex", columns="alive", place="below")
    assert "A (N = 4)" in str(below)
    assert "A (N=4)" in str(below.texts({SIZE: "(N={n})"}))
    assert "A (n: 4)" in str(below.texts({SIZE: "n: {n}"}))


def test_a_text_that_starts_with_a_sign():
    table = people.summary({"sex": "Sex", "alive": "Alive"})
    changed = table.texts({", n (%)": ""})
    assert [r.label for r in changed._board.rows if not r.indent] == ["Sex", "Alive"]


def test_lines_between_all_rows():
    flags = {"Women": {"sex": "F"}, "Men": {"sex": "M"}, "Alive": {"alive": "yes"}}
    table = people.summary(flags=flags)
    lines = str(table.blank_lines(every=1)).split("\n")
    start = next(i for i, line in enumerate(lines) if line.startswith("Women"))
    first = [line.split(",")[0] for line in lines[start : start + 5]]
    assert first == ["Women", "", "Men", "", "Alive"]
    with pytest.warns(ts.SummaryWarning, match=r'write \.blank_lines\(every=1\)'):
        table.blank_lines()
    with pytest.raises(ts.InputError, match="for a number of rows every="):
        table.blank_lines("all")


def test_levels_none_keeps_what_was_said_before():
    own = ts.subject_data(PEOPLE, id="id", by="arm", levels={"arm": {"Active": "B"}})
    for nothing in (None, {}):
        assert [*own.summary("sex", levels=nothing).frame][2:] == ["Active"]


def test_a_part_with_the_column_of_the_groups_has_only_its_group():
    parts = people.split_by("arm")
    assert [*parts["B"].summary("sex").frame][2:] == ["B"]
    said = ts.subject_data(PEOPLE, id="id", by="arm", levels={"arm": {"New": "B"}})
    with pytest.warns(ts.SummaryWarning, match="in no subgroup"):
        assert [*said.split_by("arm")["New"].summary("sex").frame][2:] == ["New"]


def test_letters_beside_braces_are_explained():
    with pytest.raises(ts.InputError, match=r"'n \(%\)' is printed as it stands"):
        people.summary("sex").stats(categories="n (%) {percent:.2f}")


def test_the_name_of_a_cell_has_one_percent_sign():
    data = PEOPLE.assign(days=range(8))
    table = ts.subject_data(data, id="id").summary("sex", sum_of="days")
    label = table.stats(categories="{sum:.0f} ({percent of sum:.1f}%)")._board.rows[0]
    assert "%%" not in label.label
    assert "sum%" not in label.label


def test_one_test_has_the_same_decimals_in_all_groups():
    data = pd.DataFrame(
        {
            "id": range(1, 9), "test": "ALT", "visit": "Week 1",
            "value": [8.1, 9.2, 9.9, 9.8, 10.1, 11.2, 12.3, 12.4],
        }
    )  # fmt: skip
    everybody = ts.subject_data(PEOPLE, id="id")
    table = everybody.over_time(
        data, "value", time="visit", within=["test", "arm"], across="stats"
    ).stats(["mean (sd)"])
    cells = [r.cells for r in table._board.rows if r.cells and r.kind == "value"]
    decimals = {
        tuple(len(x.strip("()").partition(".")[2]) for x in text.split())
        for row in cells for text in row.values()
    }  # fmt: skip
    assert len(cells) == 2
    assert len(decimals) == 1


def test_a_text_that_is_one_line_of_a_heading():
    table = people.summary("sex").compare("A").texts({"(95% CI)": "[95% interval]"})
    assert "[95% interval]" in str(table)
    assert "(95% CI)" not in str(table)


def test_a_wide_table_comes_in_blocks_in_a_terminal(monkeypatch):
    import os
    import shutil
    import sys

    data = pd.DataFrame({"site": [f"Site {i % 12:02}" for i in range(60)]})
    data["age"] = [20 + i % 31 for i in range(60)]
    table = ts.summary(data, ["age"], by="site")
    whole = repr(table)
    assert max(map(len, whole.splitlines())) > 100  # a file or a pipe gets all of it
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True, raising=False)
    size = os.terminal_size((80, 24))
    monkeypatch.setattr(shutil, "get_terminal_size", lambda *a: size)
    text = repr(table)
    assert max(map(len, text.splitlines())) <= 80
    assert text.count("Mean (SD)") > 1
    heads = [x for x in text.split() if x in {f"{i:02}" for i in range(12)}]
    assert heads == [f"{i:02}" for i in range(12)]
    size = os.terminal_size((400, 24))
    assert repr(table) == whole
