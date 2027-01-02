"""A figure that prints a number of subjects asks who a row is, as a table does."""

import pandas as pd
import pytest

import tabsummary as ts

# 4 subjects in 7 rows. Three have a rash: a and b in P, c in A.
EVENTS = pd.DataFrame(
    {
        "USUBJID": list("aaabbcd"),
        "ARM": ["P", "P", "P", "P", "P", "A", "A"],
        "PT": ["Rash", "Rash", "Cough", "Rash", "Rash", "Rash", "Cough"],
        "NEXT": ["Mild", "Mild", "Mild", "Severe", "Severe", "Fatal", "Mild"],
        "FEVER": ["Y", "Y", "Y", "Y", "Y", "N", "N"],
        "PAIN": ["N", "N", "N", "Y", "Y", "Y", "N"],
    }
)
PEOPLE = EVENTS.drop_duplicates("USUBJID").reset_index(drop=True)
COUNTING = {
    "bars": (["PT"], {"by": "ARM"}),
    "butterfly": (["PT"], {"by": "ARM"}),
    "dots": (["PT"], {"by": "ARM"}),
    "flow": ([], {"by": "ARM"}),
    "heatmap": (["PT"], {"by": "ARM"}),
    "radar": (["NEXT"], {"by": "ARM"}),
    "sankey": (["PT", "NEXT"], {}),
    "upset": ([["FEVER", "PAIN"]], {}),
    "venn": ([["FEVER", "PAIN"]], {}),
    "volcano": (["PT"], {"by": "ARM", "reference": "A"}),
}


def call(name, data, **more):
    values, words = COUNTING[name]
    function = getattr(ts.plot, name)
    if name == "sankey":
        return function(data, values, **words, **more)
    return function(data, *values, **words, **more)


@pytest.mark.parametrize("name", COUNTING)
def test_a_figure_that_counts_subjects_asks_who_a_row_is(name):
    with pytest.raises(ts.InputError) as stop:
        call(name, EVENTS)
    said = str(stop.value)
    assert said.startswith(f"{name}(): say who a row is")
    for word in ("id=", "one_row_per_subject=True", "subject_data="):
        assert word in said


@pytest.mark.parametrize("name", COUNTING)
def test_each_row_is_a_subject_if_the_call_says_so(name):
    by_row = call(name, PEOPLE, one_row_per_subject=True)
    by_id = call(name, PEOPLE, id="USUBJID")
    pd.testing.assert_frame_equal(by_row.numbers, by_id.numbers)


def test_the_figure_has_the_numbers_of_the_table():
    plot = ts.plot.bars(EVENTS, "PT", id="USUBJID", subject_data=PEOPLE)
    rash = plot.numbers[plot.numbers["name"] == "Rash"].iloc[0]
    assert (rash["n"], rash["N"]) == (3, 4)


def test_the_figure_still_says_that_each_row_is_a_subject():
    plot = ts.plot.bars(PEOPLE, "PT", one_row_per_subject=True)
    assert "Each row of the data is counted as one subject." in plot.notes


@pytest.mark.parametrize("name", COUNTING)
def test_two_answers_stop(name):
    with pytest.raises(ts.InputError, match="both say who a row is"):
        call(name, PEOPLE, id="USUBJID", one_row_per_subject=True)
    study = ts.subject_data(PEOPLE, id="USUBJID")
    with pytest.raises(ts.InputError, match=r"subject_data= .*one_row_per_subject="):
        call(name, None if name == "flow" else EVENTS, subject_data=study,
             one_row_per_subject=True)  # fmt: skip


def test_a_heatmap_of_values_does_not_ask():
    data = pd.DataFrame({"a": [1.0, 2, 3], "b": [2.0, 4, 7], "g": list("xyx")})
    assert ts.plot.heatmap(data, ["a", "b"]).numbers is not None
    assert ts.plot.heatmap(data, "a", rows="g").numbers is not None


def test_a_study_has_said_it_already():
    study = ts.subject_data(PEOPLE, one_row_per_subject=True, by="ARM")
    assert study.plot.bars("PT").numbers["n"].sum() == 4
