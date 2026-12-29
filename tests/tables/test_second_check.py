"""What a second, independent check of about 280 displays found."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
import tabular_report as tr

import tabular_summary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(1, 9),
        "arm": ["A", "B"] * 4,
        "sex": list("FFMMFFMF"),
        "response": ["CR", "PD", "SD", "SD"] * 2,
        "time": [1.0, 2, 3, 4, 5, 6, None, None],
        "age": [61, 70, 58, 66, 72, 49, 55, 63],
    }
)
EVENTS = pd.DataFrame(
    {
        "id": [1, 1, 2, 3, 4, 4],
        "soc": ["Eye", "Eye", None, "Skin", "Eye", "Heart"],
        "term": ["Dry eye", None, None, None, "Dry eye", "Flutter"],
    }
)


def base(**more: Any) -> Any:
    return ts.subject_data(PEOPLE, id="id", **{"by": "arm", **more})


def lines(table: Any) -> list[str]:
    return [" ".join(line.split()) for line in str(table).splitlines()]


# ---- N in the heading above two subgroups


def test_n_of_a_treatment_above_its_subgroups() -> None:
    table = base(by=["arm", "sex"]).summary("age")
    text = {"A": "A (N = {n})", "B": "B\nN = {n}"}
    printed = lines(table.texts(text))
    assert "A (N = 4) N = 4" in printed[:4]
    page = tr.Report(table.texts(text))._repr_html_()
    assert "A (N = 4)" in page
    assert "N, number of subjects in the group" in table.texts(text).notes[-1]


def test_n_above_is_that_of_the_subjects_and_not_a_sum() -> None:
    both = PEOPLE.assign(risk=[["x", "y"], ["x"], ["y"], ["y"], ["x"], ["x"], [], []])
    rows = both.explode("risk").dropna(subset="risk")
    table = ts.summary(rows, "age", by=["arm", "risk"])
    text = {"A": "A (N = {n})", "B": "B (N = {n})"}
    assert "A (N = 4) B (N = 3)" in lines(table.texts(text))[1]
    # Subject 1 has both risks and counts once
    joined = ts.counts(rows, "sex", id="id", by=["arm", "risk"], out_of=rows)
    assert "A (N = 3)" in str(joined.texts({"A": "A (N = {n})"}))


def test_n_in_the_heading_with_levels_beside_and_comparisons() -> None:
    beside = base(by=["arm", "sex"]).summary("response", across="stats")
    assert "A (N = 4)" in str(beside.texts({"A": "A (N = {n})"}))
    one = base().counts(PEOPLE, ["sex", "response"], across="levels")
    assert "A: 4 subjects" in str(one.texts({"A": "A: {n} subjects"}))
    compared = base().summary("age").compare("A")
    assert "B, n = 4" in str(compared.texts({"B": "B, n = {n}"}))


def test_n_of_a_text_that_is_no_group_stops() -> None:
    with pytest.raises(ts.InputError, match=r"'Mean \(SD\)'.*\{n\}.*name of a group"):
        base().summary("age").texts({"Mean (SD)": "Mean of {n}"})


# ---- texts and notes


def test_an_empty_text_removes_the_line_of_abbreviations() -> None:
    table = base().summary("age")
    assert table.notes[-1].startswith("Abbreviations: ")
    assert table.texts({note: "" for note in table.notes}).notes == ()
    both = ts.combine([table, base().counts(PEOPLE, "response")])
    assert both.texts({note: "" for note in both.notes}).notes == ()
    with pytest.raises(ts.InputError, match=r"\.abbreviations\(\{"):
        table.texts({table.notes[-1]: "SD, spread."})


def test_an_empty_text_for_n_leaves_no_empty_line() -> None:
    table = base().summary("response", across="stats").texts({"N = {n}": ""})
    assert "" not in lines(table)
    assert "A\n" not in "".join(s for c in table._board.columns for s in c.spanners)


def test_stable_disease_is_no_standard_deviation() -> None:
    flags = {"No response (SD, PD)": {"response": ["SD", "PD"]}}
    assert "deviation" not in base().summary(flags=flags).notes[-1]
    both = base().summary("age", flags=flags)
    assert "SD, standard deviation" in both.notes[-1]
    one = base().summary("age").stats("mean (sd)")
    assert "SD, standard deviation" in one.notes[-1]
    typed = base().summary({"age": "Age, mean (SD)"}).stats("mean")
    assert "SD, standard deviation" in typed.notes[-1]


def test_n_behind_a_group_in_a_row_is_explained() -> None:
    table = base().summary("age", across="stats").stats(["n", "mean"])
    table = table.headings("column", names=["Arm"], groups="rows")
    assert "N, number of subjects in the group" in table.notes[-1]


def test_a_missing_term_is_counted_as_often_as_it_is_missing() -> None:
    table = base().counts(EVENTS, ["soc", "term"], missing=False)
    assert "soc: missing in 1 row." in table.notes
    assert "term: missing in 3 rows." in table.notes
    # A reason without subreasons ends there, so nothing is missing
    rows = EVENTS[EVENTS.soc != "Eye"].dropna(subset="soc")
    ends = base().counts(rows, ["soc", "term"], missing=False)
    assert not any("missing" in note for note in ends.notes)


def test_a_note_names_the_column_if_its_label_is_empty() -> None:
    table = base().summary({"time": ""}, missing=False).stats("median")
    assert "time: missing in 2 rows." in table.notes


def test_no_note_about_percentages_without_percentages() -> None:
    fewer = PEOPLE[PEOPLE.id < 7]
    table = base().survival(fewer, time="time", event={"sex": "F"})
    assert any(note.startswith("Percentages") for note in table.notes)
    plain = table.stats("median")
    assert not any(note.startswith("Percentages") for note in plain.notes)
    assert "No time: 1 in A, 1 in B." in plain.notes


# ---- rows


def test_blocks_without_a_frequent_row_go() -> None:
    placebo = base(by=None, where={"arm": "A"})
    table = placebo.counts(EVENTS, {"term": "Term"}, within="soc", missing=False,
                           top_rows={"Any": "any"}, at_least="10%")  # fmt: skip
    printed = lines(table)
    assert any(line.startswith("Eye") for line in printed)
    assert not any(line.startswith("Heart") for line in printed)  # nobody in this arm
    assert not any(line.startswith("Skin") for line in printed)


def test_the_name_of_one_part_does_not_stand_above_the_others() -> None:
    response = base().counts(PEOPLE, {"response": "Best response"})
    both = ts.combine([base().summary({"age": "Age"}), response])
    assert "Best response" not in str(both)
    # Rows of conditions above the terms belong to the same kind of row
    first = base().counts(PEOPLE, flags={"Any response": {"response": "CR"}})
    assert "Best response" in str(ts.combine([first, response]))


def test_a_list_below_a_row_stops_with_help() -> None:
    levels = {"term": {"Eye": ["Dry eye", "Red eye"]}}
    with pytest.raises(ts.InputError, match=r"(?s)'Eye' is a row above.*\{'Eye': \{"):
        base().counts(EVENTS, ["soc", "term"], levels=levels)
    nested = {"term": {"Eye": {"Dry eye": "Dry eye"}, "Heart": {"Flutter": "Flutter"}}}
    assert "Dry eye" in str(base().counts(EVENTS, ["soc", "term"], levels=nested))


def test_classes_by_total_and_terms_in_the_alphabet() -> None:
    """The order most study reports use: by all groups together, not by one of them."""
    rows = [(1, "Z", "b"), (2, "Z", "b"), (3, "Z", "a"), (4, "Z", "b"), (1, "Z", "c")]
    rows += [(1, "Y", "d"), (3, "Y", "d"), (5, "Y", "d")]  # first in group A
    events = pd.DataFrame(rows, columns=["id", "soc", "term"])

    def order(**more: Any) -> str:
        table = base().counts(events, ["soc", "term"], **more)
        return "".join(line.split()[0] for line in lines(table)[4:-3])

    assert order() == order(sort="subjects") == "ZbacYd"
    assert order(sort={"soc": "subjects", "term": "alphabet"}) == "ZabcYd"
    assert order(sort="alphabet") == "YdZabc"
    assert order(sort="A")[0] == "Y"
