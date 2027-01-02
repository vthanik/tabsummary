"""What a figure says if the question does not fit the data: groups, ids, events."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd
import pytest
from small_data import EVENTS, PEOPLE, counts, event_bars

import tabsummary as ts
from tabsummary import InputError

EMPTY = PEOPLE.assign(none=None)
NUMBERS = PEOPLE.assign(id=PEOPLE["id"].str[1:].astype(int))
TWICE = pd.concat([PEOPLE, PEOPLE[:2].assign(arm="Drug")])


def people_bars(data: Any = PEOPLE, **words: Any) -> Any:
    return ts.plot.bars(data, "sex", one_row_per_subject="id" not in words, **words)


def curves(data: Any = PEOPLE, **words: Any) -> Any:
    words = {"time": "months", "event": {"died": 1}, "by": "arm", **words}
    return ts.plot.survival(data, **words)


@pytest.mark.parametrize(
    ("words", "said"),
    [
        ({"by": ["arm", "sex", "died"]}, "by=: at most two variables"),
        ({"by": ["arm", "arm"]}, "by=: arm is listed twice."),
        ({"data": EMPTY, "by": "none"}, "by=: none is empty for all subjects."),
        ({"data": PEOPLE[:0], "by": "arm"}, "by=: nobody is left to count, so arm"),
        ({"levels": ["Drug"]}, 'levels=: write {"sex": ["female", "male"]}.'),
        ({"levels": {"arm": 5}}, "levels=: write a list for arm, or a dictionary"),
        ({"levels": {"arm": "armn"}}, "there is no variable 'armn'. Did you mean 'arm"),
        ({"levels": {"arm": "age"}}, "levels=: 'Placebo' of arm has 4 values in age"),
        (
            {"levels": {"arm": {"Placebo": "Plc", "Drug": "Drg"}}},
            "the value of the data: {'arm': {'Plc': 'Placebo', 'Drg': 'Drug'}}.",
        ),
        ({"total": 1}, "total=: write True, or the label as text, not 1."),
        ({"total": ""}, "total=: write True, or the label as text, not ''."),
        ({"total": "Drug"}, "total=: there is already a group 'Drug'."),
    ],
)
def test_the_groups_must_be_clear(words: dict[str, Any], said: str) -> None:
    with pytest.raises(InputError, match=re.escape(said)):
        people_bars(**{"by": "arm", **words})


@pytest.mark.parametrize(
    ("data", "words", "said"),
    [
        (EVENTS, {"id": None}, "id=: name the variable with the subject, because"),
        (
            EVENTS.rename(columns={"id": "who"}), {},
            "the same name: data.rename(columns={\"who\": \"id\"}).",
        ),
        (
            EVENTS.assign(id=[None, *EVENTS["id"][1:]]), {},
            "id=: id is empty in 1 row of the data.",
        ),
        (
            EVENTS, {"subject_data": PEOPLE.assign(id=[None, *PEOPLE["id"][1:]])},
            "id=: id is empty in 1 row of the subjects.",
        ),
        (
            EVENTS, {"subject_data": NUMBERS},
            "id holds text in the data, 'S01', and numbers among the subjects, 1.",
        ),
        (
            EVENTS.assign(id=EVENTS["id"].str[1:].astype(int)), {},
            "id holds numbers in the data, 1, and text among the subjects, 'S01'.",
        ),
        (
            EVENTS.assign(id="X" + EVENTS["id"]), {},
            "The data have 'XS01', the subjects 'S01'.",
        ),
        (
            EVENTS.assign(id=["X1", "X2", "X3", "X4", *EVENTS["id"][4:]]), {},
            "4 subjects of the data are not in the table of all subjects: X1, X2, X3",
        ),
        (
            EVENTS.assign(arm="Drug"), {},
            "disagree about arm. Subject 'S01' has 'Drug' in the data and 'Placebo'",
        ),
        (EVENTS, {"subject_data": TWICE}, "by=: some subjects have more than one arm"),
        (
            EVENTS, {"subject_data": TWICE, "levels": {"arm": ["Drug"]}},
            "by=: some subjects have more than one arm",
        ),
    ],
)  # fmt: skip
def test_the_subjects_of_two_tables_must_fit(
    data: Any, words: dict[str, Any], said: str
) -> None:
    with pytest.raises(InputError, match=re.escape(said)):
        event_bars(data, **words)


def test_the_row_says_the_period_and_the_treatment() -> None:
    """A: Drug, then Placebo. B: Placebo, then Drug. C: Drug twice."""
    people = pd.DataFrame({"id": [*"AABBCC"], "period": [1, 2] * 3, "arm": [*"DPPDDD"]})
    events = pd.DataFrame(
        {
            "id": [*"AABCC"], "period": [1, 2, 2, 1, 2], "arm": [*"DPDDD"],
            "term": ["Rash", "Rash", "Cough", "Rash", "Cough"],
        }
    )  # fmt: skip
    found = counts(event_bars(events, by=["period", "arm"], subject_data=people))
    assert found == {
        ("Rash", "1, D"): "2/2", ("Rash", "1, P"): "0/1",
        ("Rash", "2, D"): "0/2", ("Rash", "2, P"): "1/1",
        ("Cough", "1, D"): "0/2", ("Cough", "1, P"): "0/1",
        ("Cough", "2, D"): "2/2", ("Cough", "2, P"): "0/1",
    }  # fmt: skip
    found = counts(event_bars(events, subject_data=people))
    assert found == {
        ("Rash", "D"): "2/3", ("Rash", "P"): "1/2",
        ("Cough", "D"): "2/3", ("Cough", "P"): "0/2",
    }  # fmt: skip


def test_only_the_inner_column_changes_within_a_subject() -> None:
    """A (F) had Rash with Drug, and Cough with Placebo."""
    people = pd.DataFrame({"id": [*"AAB"], "sex": [*"FFM"], "arm": [*"DPD"]})
    events = pd.DataFrame(
        {"id": [*"AAB"], "arm": [*"DPD"], "term": ["Rash", "Cough", "Rash"]}
    )
    found = counts(event_bars(events, by=["sex", "arm"], subject_data=people))
    assert (found["Rash", "F, D"], found["Rash", "F, P"]) == ("1/1", "0/1")
    assert (found["Cough", "F, D"], found["Cough", "F, P"]) == ("0/1", "1/1")


def test_a_limit_in_where_also_drops_empty_cells_and_says_so() -> None:
    ages = PEOPLE.assign(age=[None, *PEOPLE["age"][1:]])
    told = people_bars(ages, by="arm", id="id", where={"age": ">60"}).notes
    assert "Excluded: 1 subject with missing age." in told
    grades = EVENTS.assign(grade=[None] * 3 + [*EVENTS["grade"][3:]])
    told = event_bars(grades, where={"grade": ">=1", "teae": "Y"}).notes
    assert "Excluded: 3 records of 1 subject with missing grade." in told


@pytest.mark.parametrize(
    ("words", "said"),
    [
        ({"time": ["months", "age"]}, "time=: write the name of one variable"),
        ({"time": {"months": "M", "age": "A"}}, "time=: write the name of one var"),
        ({"time": "month"}, "time=: there is no variable 'month'. Did you mean 'month"),
        ({"event": "died"}, "died holds 0 and 1. Write the value that means"),
        ({"event": {}}, 'the value that mean it happened: {"died": 1}.'),
        ({"event": {"Death": {"died": 1}}}, "event=: one kind of event at a time."),
        ({"event": {"died": [1, None]}}, "event=: an empty cell cannot be the event."),
    ],
)
def test_the_time_and_the_event_must_be_clear(words: dict[str, Any], said: str) -> None:
    with pytest.raises(InputError, match=re.escape(said)):
        curves(**words)


def test_to_names_a_group_as_the_figure_writes_it() -> None:
    plot = curves(by=["sex", "arm"]).add_comparison("p-value", reference="M, Drug")
    assert "p-value: log-rank test." in plot.notes
    words = {"id": "id", "by": "arm", "subject_data": PEOPLE}
    with pytest.raises(InputError, match=r"no group 'Plac'. Did you mean 'Placebo'"):
        ts.plot.volcano(EVENTS, "term", reference="Plac", **words)


def test_an_empty_status_is_either_no_event_or_unknown() -> None:
    half = PEOPLE.assign(died=PEOPLE["died"].replace(0, None))
    with pytest.raises(InputError, match="died is 1 for 5 rows and empty for 4"):
        curves(half)
    with (
        pytest.warns(ts.SummaryWarning, match="died never holds 2"),
        pytest.raises(InputError, match="died is 1 or 2 for 5 rows and empty for 4"),
    ):
        curves(half, event={"died": [1, 2]})
    known = curves(PEOPLE).numbers
    pd.testing.assert_frame_equal(curves(half, empty="no").numbers, known)


def test_rows_of_two_visits_look_like_twice_the_subjects() -> None:
    visits = pd.DataFrame(
        [
            (f"P{i:02}", f"Week {v}", i + v, i % 2, "A" if i < 10 else "B")
            for i in range(20)
            for v in (1, 2)
        ],
        columns=["person", "visit", "months", "died", "arm"],
    )
    told = curves(visits).notes
    assert any(
        "person repeats for each visit. Write id='person', or choose one with "
        "where={'visit': 'Week 2'}." in text
        for text in told
    )


# ---- a figure of ts.denominator


@pytest.mark.parametrize(
    ("data", "column", "words", "said"),
    [
        (None, "sex", {"id": "id"}, "bars(): id= names the subject in another data"),
        (EVENTS, "term", {"levels": ["Rash"]}, 'levels=: write {"sex": ["female"'),
        (
            EVENTS.rename(columns={"id": "who"}), "term", {},
            "id=: this table has no variable 'id'. If the subject has another name",
        ),
        (EVENTS, "term", {"by": "sev"}, "by=: 'sev' is only in this table."),
        (
            EVENTS, "term", {"where": {"sex": "F"}},
            "write it in ts.subject_data(..., where={'sex': 'F'}).",
        ),
    ],
)  # fmt: skip
def test_a_word_about_the_other_table(
    data: Any, column: str, words: dict[str, Any], said: str
) -> None:
    study = ts.subject_data(PEOPLE, id="id", by="arm")
    first = (column,) if data is None else (data, column)
    with pytest.raises(InputError, match=re.escape(said)):
        study.plot.bars(*first, **words)


def test_subjects_without_an_id_have_no_records() -> None:
    study = ts.subject_data(PEOPLE, one_row_per_subject=True, by="arm")
    with pytest.raises(
        InputError, match=r"bars\(\): the subject data have one_row_per_subject=True"
    ):
        study.plot.bars(EVENTS, "term")


def test_empty_levels_keep_those_of_the_study() -> None:
    levels = {"arm": ["Placebo", "Drug"]}
    study = ts.subject_data(PEOPLE, id="id", by="arm", levels=levels)
    table = study.plot.bars("sex", levels={}).numbers
    assert [*dict.fromkeys(table["group"])] == ["Placebo", "Drug"]


def test_subject_data_says_what_is_wrong() -> None:
    with pytest.raises(InputError, match="crossover=True: name the treatment with by="):
        ts.subject_data(PEOPLE, id="id", crossover=True)
    with pytest.raises(InputError, match="levels=: write a dictionary, levels="):
        ts.subject_data(PEOPLE, id="id", levels=["F"])


# ---- levels and limits


def test_a_level_with_a_typing_mistake() -> None:
    def terms(*names: str) -> list[str]:
        table = event_bars(levels={"term": [*names]}).numbers
        return [*dict.fromkeys(table["name"])]

    with pytest.raises(InputError, match=r"holds 'Dizzines'. Did you mean 'Dizz"):
        terms("Dizzines")
    with pytest.warns(ts.SummaryWarning, match="so its row shows 0. Did you mean"):
        assert terms("Headache", "Dizzines") == ["Headache", "Dizzines"]
    # Both are named, so the second one is a level that nobody has
    assert terms("Headache", "Headaches") == ["Headache", "Headaches"]


def test_a_date_with_a_year_only_is_compared_if_the_year_decides() -> None:
    dates = ["2024-03-01", "2024-03", "2023", "2024", "2025", None, *["2022-01-01"] * 3]
    people = PEOPLE.assign(seen=dates)
    with pytest.warns(ts.SummaryWarning, match=r"only a part of a date \('2024'\)"):
        table = people_bars(people, by="arm", where={"seen": ">=2024-02-01"}).numbers
    assert table["n"].sum() == 3  # S01, S02, S05


def test_a_range_with_steps_is_no_limit() -> None:
    with pytest.raises(InputError, match=r"range\(60, 70, 2\) is not clear here"):
        people_bars(where={"age": range(60, 70, 2)})
