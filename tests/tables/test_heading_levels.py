"""``.headings("column", levels=1)``: a column for the outer labels only."""

import pandas as pd
import pytest

import tabular_summary as ts

DATA = pd.DataFrame(
    {
        "id": [1, 2, 3, 4] * 4,
        "arm": ["A", "A", "B", "B"] * 4,
        "test": ["K"] * 8 + ["Na"] * 8,
        "visit": (["V1"] * 4 + ["V2"] * 4) * 2,
        "value": range(16),
    }
)
LABS = ts.over_time(
    DATA,
    {"value": "Value"},
    time="visit",
    within={"test": "Test"},
    by="arm",
    id="id",
    labels={"visit": "Visit"},
).stats(["n", "mean"])
INNER = ["V1", "  n", "  Mean", "V2", "  n", "  Mean"]


def test_only_the_outer_labels_have_a_column():
    frame = LABS.headings("column", levels=1).frame
    assert frame["label_1"].tolist() == ["K", *[""] * 5, "Na", *[""] * 5]
    assert frame["label_2"].tolist() == INNER * 2
    # The numbers are those of the table with headings in rows, without its two rows.
    plain = LABS.frame
    plain = plain[~plain["label"].str.strip().isin(["K", "Na"])]
    assert frame["A"].tolist() == plain["A"].tolist()
    assert frame["B"].tolist() == plain["B"].tolist()


def test_repeat_prints_the_outer_label_in_each_row():
    frame = LABS.headings("repeat", levels=1).frame
    assert frame["label_1"].tolist() == ["K"] * 6 + ["Na"] * 6


def test_the_heading_of_the_inner_column_names_its_levels():
    first, second = str(LABS.headings("column", levels=1)).split("\n")[1:3]
    assert "Visit" in first
    assert second.split()[:2] == ["Test", "Value"]
    own = LABS.headings("column", levels=1, names=["Lab", "Result"])
    assert str(own).split("\n")[2].split()[:2] == ["Lab", "Result"]


def test_more_levels_than_the_table_has_change_nothing():
    assert LABS.headings(levels=2).frame.equals(LABS.headings().frame)
    assert LABS.headings(levels=9).frame.equals(LABS.headings().frame)


def test_a_class_with_numbers_keeps_its_row():
    events = pd.DataFrame(
        {"id": [1, 2, 3], "class": ["Skin"] * 3, "term": ["Rash", "Itch", "Itch"]}
    )
    table = ts.counts(
        events,
        {"class": "Class", "term": "Term"},
        by="arm",
        id="id",
        out_of=DATA[["id", "arm"]].drop_duplicates(),
    )
    frame = table.headings("column", levels=1).frame
    assert frame["label_1"].tolist() == ["Skin", "", ""]
    assert frame["label_2"].tolist() == ["", "Itch", "Rash"]
    assert frame["A"].tolist() == ["2 (100)", "1 (50.0)", "1 (50.0)"]


def test_blank_lines_and_a_combined_table_follow():
    frame = LABS.headings("column", levels=1).blank_lines().frame
    assert len(frame) == len(LABS.headings("column", levels=1).frame)
    both = ts.combine({"One": LABS, "Two": LABS}).headings("column", levels=1)
    assert both.frame["label_1"].tolist().count("One") == 1
    assert "label_3" not in both.frame.columns


@pytest.mark.parametrize("wrong", [0, -1, 1.5, True, "1"])
def test_a_wrong_number_of_levels(wrong):
    with pytest.raises(ts.InputError, match="not a number of levels"):
        LABS.headings("column", levels=wrong)


def test_levels_need_columns():
    with pytest.raises(ts.InputError, match=r'headings\("column", levels=1\)'):
        LABS.headings("row", levels=1)
