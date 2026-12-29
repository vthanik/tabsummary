"""What comes out: one cell, the rows behind it, frames, notes and the print."""

import pandas as pd
import polars as pl
import pytest
from make import EVENTS, PEOPLE, labels, row

import tabular_summary as ts
from tabular_summary import InputError

SUBJECTS = ts.subject_data(PEOPLE, id="id", by="arm")


READINGS = pd.DataFrame(
    {
        "id": [1, 2, 3, 5, 6, 7] * 2,
        "test": ["K"] * 6 + ["Na"] * 6,
        "week": [1] * 12,
        "value": [4.1, 4.5, 4.4, 4.0, 3.9, 4.8, 139, 141, 140, 138, 142, 137],
    }
)


def table(**words):
    return SUBJECTS.summary({"age": "Age", "weight": "Weight", "sex": "Sex"}, **words)


# ---- .cell()


def test_one_cell():
    found = table()
    assert found.cell("Age > Median", "A") == "67.5"
    assert found.cell("Weight > Median", "A") == "68.7"
    assert found.cell("F", "B") == "2 (50.0)"
    assert SUBJECTS.summary("sex", by=None).cell("F") == "4 (50.0)"  # only one column


@pytest.mark.parametrize(
    ("label", "group", "say"),
    [
        ("Median", "A", "2 rows 'Median'. Say which one: 'Age > Median' or 'Weight"),
        ("Medan", "A", "no row 'Medan'. Did you mean 'Median'"),
        ("Age", "A", "no row 'Age'"),  # a heading has no cells
        ("Age > Median", None, "name a column"),
        ("Age > Median", "C", "no column 'C'. The columns are: 'A', 'B'"),
    ],
)
def test_a_cell_that_is_not_clear_stops(label, group, say):
    with pytest.raises(InputError, match=say):
        table().cell(label, group)


def test_two_rows_with_the_same_path_stop():
    twice = SUBJECTS.summary({"age": "X", "weight": "X"}).stats("mean")
    with pytest.raises(InputError, match=r"2 rows 'X, mean'\. Give them"):
        twice.cell("X, mean", "A")


def test_no_part_of_a_name_is_enough():
    with pytest.raises(InputError, match="no row"):
        table().cell("edian", "A")


def test_the_name_that_the_user_wrote_is_enough():
    found = table()  # the heading prints as "Sex, n (%)"
    assert found.cell("Sex > F", "B") == found.cell("Sex, n (%) > F", "B")
    assert found.rows_behind("Sex > F", "A")["id"].tolist() == [1, 3]
    short = table().stats("mean (sd)")  # "Age, mean (SD)"
    assert short.cell("Age", "A") == short.cell("Age, mean (SD)", "A") == "69.0 (8.98)"
    visits = SUBJECTS.over_time(READINGS, "value", time="week", within="test")
    visits = visits.stats("mean").stats({"test": {"K": "median"}})
    assert visits.cell("K > 1", "A") == visits.cell("K, median > 1", "A")
    with pytest.raises(InputError, match="there is no row 'Se > F'"):
        found.cell("Se > F", "A")


def test_a_name_that_prints_like_this_comes_first():
    data = PEOPLE.assign(more=[1, 2, 3, 4, 5, 6, 7, 8], same=[8] * 8)
    names = {"more": "Dose", "same": "Dose, mean"}
    found = ts.summary(data, names).stats({"more": "mean", "same": "median"})
    assert labels(found) == ["Dose, mean", "Dose, mean, median"]
    assert found.cell("Dose, mean") == "4.5"


# ---- .rows_behind()


def test_the_rows_behind_a_cell():
    found = table()
    assert found.rows_behind("F", "A")["id"].tolist() == [1, 3]
    assert found.rows_behind("Age > Mean (SD)", "B")["id"].tolist() == [5, 6, 7]
    missing = SUBJECTS.summary("grade").rows_behind("Missing", "A")
    assert missing["id"].tolist() == [4]
    with pytest.raises(InputError, match=r"rows_behind\(\): there is no row 'E'"):
        found.rows_behind("E", "A")
    native = ts.summary(pl.from_pandas(PEOPLE), "sex").rows_behind("F")
    assert isinstance(native, pl.DataFrame) and native["id"].to_list() == [1, 3, 5, 6]


def test_as_many_rows_as_the_cell_says():
    found = SUBJECTS.counts(EVENTS, ["group", "term"], top_rows={"Any": "any"})
    for one in labels(found):
        for arm in "AB":
            count = int(found.cell(one.strip(), arm).split()[0])
            assert found.rows_behind(one.strip(), arm)["id"].nunique() == count


# ---- .frame, .numbers, .notes, .tables


def test_the_frame_holds_the_text():
    frame = table().frame
    assert frame.columns.tolist() == ["label", "indent_level", "A", "B"]
    assert frame["label"].tolist()[:3] == ["Age", "n", "Mean (SD)"]
    assert frame["indent_level"].tolist()[:3] == [0, 1, 1]
    assert frame["A"].tolist()[:3] == ["", "4", "69.0 (8.98)"]


def test_what_is_empty_is_empty_in_the_numbers():
    """pandas made the text "None" of it."""
    numbers = table().numbers
    assert numbers["level"].isna().sum() == (numbers["column"] != "sex").sum()
    named = numbers[numbers["method"].notna()]
    assert set(named["statistic"]) == {"median"}
    assert set(named["method"]) == {"empirical distribution function with averaging"}
    assert numbers["value"].dtype == float


def test_a_table_without_rows_has_frames():
    found = SUBJECTS.counts(EVENTS.iloc[:0], "term")
    assert len(found.numbers) == 0
    assert found.numbers.columns.tolist() == table().numbers.columns.tolist()
    assert len(found.frame) == 1


def test_tables_lists_what_is_inside():
    tables = table().tables
    assert "numbers" in list(tables) and len(tables) >= 1
    pd.testing.assert_frame_equal(tables["numbers"], table().numbers)
    assert str(tables).splitlines()[0].split()[:3] == ["Name", "What", "it"]
    with pytest.raises(KeyError, match="Did you mean 'numbers'"):
        tables["number"]


def test_notes_are_those_of_the_print():
    found = SUBJECTS.summary("grade")
    assert found.notes == (
        "Percentages are based on subjects with a non-missing value.",
        "Abbreviations: n, number of subjects in the category; "
        "N, number of subjects in the group.",
    )
    assert found.notes[0] in str(found)


# ---- help for steps of other packages


@pytest.mark.parametrize(
    ("name", "say"),
    [
        ("tab_header", r"table.gt\(\).tab_header"),
        ("save", r"tr.Report\(table\).save"),
        ("precison", "Did you mean 'precision'"),
        ("xyzzy", "There is no .xyzzy"),
    ],
)
def test_a_step_that_does_not_exist_says_where_it_is(name, say):
    with pytest.raises(AttributeError, match=say):
        getattr(table(), name)
    with pytest.raises(AttributeError):
        getattr(table(), "_something")  # noqa: B009


# ---- the print


def test_the_print():
    found = SUBJECTS.summary({"age": "Age", "sex": "Sex"}, total=True)
    assert str(found).splitlines() == [
        "─" * 50,
        "                  A            B          Total",
        "                N = 4        N = 4        N = 8",
        "─" * 50,
        "Age",
        "  n           4            3            7",
        "  Mean (SD)  69.0 (8.98)  67.0 (4.58)  68.1 (6.96)",
        "  Median     67.5         68.0         68.0",
        "  Min, Max   60, 81       62, 71       60, 81",
        "Sex, n (%)",
        "  F           2 (50.0)     2 (50.0)     4 (50.0)",
        "  M           2 (50.0)     2 (50.0)     4 (50.0)",
        "─" * 50,
        "Abbreviations: n, number of subjects with a value, or in the category;",
        "N, number of subjects in the group; SD, standard deviation.",
    ]


def test_headings_above_headings():
    found = SUBJECTS.summary("sex", by=["arm", "smoker"]).stats(categories="n")
    lines = str(found).splitlines()
    assert lines[1].split() == ["A", "B"]
    assert set(lines[2]) == {" ", "─"}
    assert lines[3].split() == ["Yes", "No"] * 2
    assert row(found, "F") == ["1", "0", "2", "0"]


def test_a_long_heading_makes_its_columns_wider():
    wide = PEOPLE.assign(arm=PEOPLE["arm"] + " with a very long name of the group")
    found = ts.summary(wide, "sex", by="arm", across="levels").stats(categories="n")
    lines = str(found).splitlines()
    assert "A with a very long name of the group" in lines[1]
    assert max(map(len, lines)) == len(lines[0])


def test_a_long_note_is_wrapped():
    found = SUBJECTS.summary("sex", levels={"arm": ["A", "Nobody has this arm"]})
    assert "Excluded: 4 subjects with another value of arm." in str(found)
    assert all(len(line) <= 90 for line in str(found).splitlines())
