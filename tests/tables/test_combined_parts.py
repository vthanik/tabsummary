"""Parts of ``ts.combine``: a list, rows in the right place, one N, one note."""

import pandas as pd
import pytest

import tabular_summary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(1, 7),
        "arm": ["A", "A", "A", "B", "B", "B"],
        "age": [60, 65, 70, 55, 60, 68],
        "sex": ["F", "M", "F", "F", "M", "M"],
        "smokes": ["yes", "no", "no", "yes", "yes", "no"],
    }
)
people = ts.subject_data(PEOPLE, id="id", by="arm")


def names(table):
    return [(r.indent, r.label) for r in table._board.rows]


def numbers(rows, values):
    data = pd.DataFrame({**rows, "v": values})
    return ts.from_numbers(data, rows=[*rows]).stats("{v}", no_value="")


def test_a_new_row_never_stands_between_a_heading_and_its_rows():
    left = numbers({"part": ["A", "A", "B", "B"], "row": ["x", "y"] * 2}, [1, 2, 3, 4])
    right = numbers({"part": ["B", "Test"]}, [None, 9])
    table = ts.combine({"One": left, "Two": right}, beside=True)
    assert names(table) == [
        (0, "A"), (1, "x"), (1, "y"), (0, "B"), (1, "x"), (1, "y"), (0, "Test"),
    ]  # fmt: skip


def test_a_new_row_in_a_block_stays_in_it():
    left = numbers({"part": ["A", "B"], "row": ["x", "x"]}, [1, 2])
    right = numbers({"part": ["A", "A", "B"], "row": ["x", "z", "x"]}, [1, 2, 3])
    table = ts.combine({"One": left, "Two": right}, beside=True)
    assert names(table) == [(0, "A"), (1, "x"), (1, "z"), (0, "B"), (1, "x")]


def test_a_list_has_no_headings():
    parts = [people.summary({"age": "Age"}), people.summary({"sex": "Sex"})]
    table = ts.combine(parts)
    assert names(table) == [*names(parts[0]), *names(parts[1])]


def test_tables_inside_have_different_names():
    model = {"kind": "linear", "predictors": ["sex"]}
    first = ts.model(PEOPLE, value="age", **model)
    second = ts.model(PEOPLE, value="id", **model)
    both = ts.combine([first, second])
    pd.testing.assert_frame_equal(both.tables["estimates"], first.tables["estimates"])
    pd.testing.assert_frame_equal(
        both.tables["estimates (2)"], second.tables["estimates"]
    )


def test_a_heading_that_is_the_name_of_the_block_prints_once():
    table = ts.combine({"Age": people.summary({"age": "Age"}).stats(["n", "mean"])})
    assert names(table) == [(0, "Age"), (1, "n"), (1, "Mean")]
    assert table.cell("Age > n", "A") == "3"


def test_the_text_of_n_that_was_set_for_all_tables_stays():
    own = people.texts({"N = {n}": "(N={n})"})
    table = ts.combine([own.summary("age"), own.summary("sex")])
    assert "(N=3)" in str(table)
    assert "N = 3" not in str(table)


def test_the_n_of_a_group_stands_once_with_statistics_side_by_side():
    old = people.summary(["sex"], where={"age": ">=60"}, across="stats")
    both = {"All": people.summary(["sex"], across="stats"), "60 or older": old}
    stats = ["n (%)", "ci"]
    table = ts.combine({k: v.stats(categories=stats) for k, v in both.items()})
    sizes = [r for r in table._board.rows if r.label == "N"]
    assert [[*r.cells.values()] for r in sizes] == [["3", "3"], ["3", "2"]]


def test_the_rows_with_n_can_be_left_out():
    old = people.summary(["sex"], where={"age": ">=60"})
    table = ts.combine({"All": people.summary(["sex"]), "60 or older": old})
    assert (1, "N") in names(table)
    assert (1, "N") not in names(table.texts({"N": None}))


def test_a_note_of_some_parts_stands_once():
    once = "Each subject is counted once per row."
    parts = {
        "Sex": people.counts(PEOPLE, "sex"),
        "Smoking": people.counts(PEOPLE, "smokes"),
        "Age": people.summary("age"),
    }
    assert once in parts["Sex"].notes
    notes = ts.combine(parts).notes
    assert [note for note in notes if once in note] == [f"Sex, Smoking: {once}"]


def test_the_title_of_the_rows_survives_a_part_without_one():
    terms = people.counts(PEOPLE, {"sex": "Term"})
    flags = people.counts(PEOPLE, flags={"Smokers": {"smokes": "yes"}})
    assert ts.combine([flags, terms])._board.stub == terms._board.stub


@pytest.mark.parametrize("heading", ["", " "])
def test_beside_asks_for_a_heading(heading):
    one = people.summary("age")
    with pytest.raises(ts.InputError, match="needs a heading above its columns"):
        ts.combine({heading: one, "x": one}, beside=True)
    with pytest.raises(ts.InputError, match="Or a list of tables without headings"):
        ts.combine(one)


def test_an_abbreviation_with_two_meanings_gets_the_common_one():
    values, rows = people.summary("age").stats("n"), people.summary("sex")
    said = [table.notes[-1] for table in (values, rows, ts.combine([values, rows]))]
    assert "n, number of subjects with a value;" in said[0]
    assert "n, number of subjects in the category;" in said[1]
    assert "n, number of subjects;" in said[2]
