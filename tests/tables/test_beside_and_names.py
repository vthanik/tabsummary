"""Tables beside each other, values beside each other, and the heading of the labels."""

import pandas as pd
import pytest
import tabular_report as tr

import tabular_summary as ts

PEOPLE = pd.DataFrame(
    {"id": range(1, 21), "arm": ["A", "B"] * 10, "sex": ["F", "F", "M", "M"] * 5}
)
LABS = pd.DataFrame(
    {
        "id": [*range(1, 21)] * 4,
        "test": (["HGB"] * 20 + ["K"] * 20) * 2,
        "visit": ["Day 1"] * 40 + ["Day 8"] * 40,
        "value": range(80),
    }
)
LABS["day"] = LABS["visit"].str[4:].astype(int)
LABS["half"] = LABS["value"] % 13 / 7
people = ts.subject_data(PEOPLE, id="id", by="arm")


def both(**options):
    return people.over_time(
        LABS, ["value", "half"], time="visit", within="test", across="values", **options
    ).stats("mean")


def cells(table, key):
    return [row.cells[key] for row in table._board.rows if key in row.cells]


def head(table):
    return table._board.stub


# ---- tables beside each other


def test_a_text_for_n_stays_in_tables_beside_each_other():
    one = people.counts(LABS, "test").texts({"N = {n}": "N={n}\nn (%)"})
    text = str(ts.combine({"Left": one, "Right": one}, beside=True))
    assert text.count("N=10") == 4
    assert "N = 10" not in text


def test_each_table_keeps_its_own_line_up_beside_another():
    left = people.counts(LABS, "visit", within="test")
    right = (
        people.over_time(LABS, "half", time="visit", within="test")
        .stats("mean")
        .compare("B")
    )
    table = ts.combine({"Seen": left, "Mean": right}, beside=True)
    assert "(-0.50, 0.59)" in str(table)
    assert "(-0.50, 0.59)" in str(right)  # as in the table alone
    lined = {
        str(one.columns): one.settings["align_by"]
        for one in tr.Report(table)._says.styles
        if one.settings.get("align") == "decimal"
    }
    assert len({*lined.values()}) == 2


# ---- values beside each other


def test_compare_the_values_beside_each_other():
    below = people.over_time(LABS, ["value", "half"], time="visit", within="test")
    below = below.stats("mean").compare("B")
    every = [*cells(below, "A minus B")]
    table = both().compare("B")
    value, half = [c for c in table._board.columns if c.role == "effect"]
    assert (value.label.split("\n")[0], half.label.split("\n")[0]) == ("value", "half")
    assert cells(table, value.key) == every[::2]
    assert cells(table, half.key) == every[1::2]


def test_compare_only_one_of_the_values_and_test_it():
    table = both().compare("B", of="half").p_values()
    (only,) = [c for c in table._board.columns if c.role == "effect"]
    below = people.over_time(LABS, "half", time="visit", within="test")
    below = below.stats("mean").compare("B").p_values()
    assert cells(table, only.key) == cells(below, "A minus B")
    assert cells(table, "p") == cells(below, "p")


def test_mistakes_with_values_beside_each_other():
    with pytest.raises(ts.InputError, match=r"no column 'halb'.*'half'"):
        both().compare("B", of="halb")
    with pytest.raises(ts.InputError, match="stands beside the values"):
        both().compare("B", place="below")
    for table in (both(), both().compare("B")):
        with pytest.raises(ts.InputError, match=r"\.compare\(of='half'\)"):
            table.p_values()


# ---- the heading of the labels


def test_the_label_of_within_is_printed():
    named = {"sex": "Sex", "test": "Laboratory test"}
    events = people.counts(LABS, {"visit": "Visit"}, within=named)
    assert head(events) == "Sex\n  Laboratory test\n    Visit"
    assert events.headings("column")._board.heads == ["Sex", "Laboratory test", "Visit"]
    plain = people.counts(LABS, {"visit": "Visit"}, within=[*named])
    assert head(plain) == "Visit"
    strip = [(r.indent, r.label, r.cells) for r in plain._board.rows]
    assert [(r.indent, r.label, r.cells) for r in events._board.rows] == strip


@pytest.mark.parametrize(
    ("time", "columns", "stats", "expected"),
    [
        ("visit", "value", "mean", "value, mean\nTest"),
        ("visit", "value", ["n", "mean"], "value\nTest"),
        ("day", "value", "mean", "value, mean\nTest\n  day"),
        ("day", ["value", "half"], ["n", "mean"], "Test\n  day"),
    ],
)
def test_what_is_about_all_rows_stands_first(time, columns, stats, expected):
    table = people.over_time(LABS, columns, time=time, within={"test": "Test"})
    assert head(table.stats(stats)) == expected


def test_the_first_column_gets_a_name():
    table = people.summary({"sex": "Sex"}).headings("row", names=["Characteristic"])
    assert head(table) == "Characteristic"
    flags = people.counts(LABS, flags={"Seen": {"test": "K"}})
    both = ts.combine({"Who": people.summary("sex"), "What": flags})
    assert head(both.headings("row", names=["Characteristic"])) == "Characteristic"


def test_a_heading_that_does_not_print_cannot_be_changed():
    table = people.summary({"sex": "Sex"})
    with pytest.raises(ts.InputError, match=r"headings\(\"row\", names=\['Param'\]"):
        table.texts({"Characteristic": "Param"})
    column = table.headings("column").texts({"Characteristic": "Param"})
    assert column._board.heads[0] == "Param"


def test_an_empty_row_between_two_lists():
    first = people.counts(LABS, flags={"a": {"test": "K"}, "b": {"test": "HGB"}})
    last = people.counts(LABS, flags={"c": {"test": "K"}})
    lines = str(ts.combine([first, last]).blank_lines()).split("\n")
    at = next(i for i, line in enumerate(lines) if line.startswith("c "))
    assert not lines[at - 1].strip()
    assert lines[at - 2].startswith("b ")
    assert lines[at - 3].startswith("a ")


def test_a_table_with_a_difference_above_one_without():
    first = people.over_time(LABS, "value", time="visit", where={"test": "K"})
    first = first.stats("mean").compare("B")
    last = people.counts(LABS, flags={"High": {"value": ">70"}})
    table = ts.combine({"Potassium": first, "Values": last})
    assert [c.key for c in table._board.columns] == ["A", "B", "A minus B"]
    (high,) = [row for row in table._board.rows if row.label == "High"]
    assert "A minus B" not in high.cells
    assert table._board.columns[0].count == 10
