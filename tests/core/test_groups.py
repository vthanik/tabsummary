"""Who is counted, in which group, and in which order."""

import datetime as dt
import re

import pandas as pd
import polars as pl
import pytest
from make import EVENTS, PEOPLE, labels, row

import tabsummary as ts
from tabsummary import InputError
from tabsummary._data import Data
from tabsummary._groups import levels_of, natural


def heads(table):
    """The columns with their N."""
    return {c.key: c.count for c in table._board.columns}


def order(frame, name, levels=None):
    return [one.label for one in levels_of(Data(frame), name, levels)]


# ---- order


def test_people_sort_numbers_by_size():
    texts = ["Week 10", "Week 2", "Baseline", ">80", "<65", "65-80", "week 3", "10 mg",
             "9 mg", "≥100"]  # fmt: skip
    assert sorted(texts, key=natural) == [
        "9 mg", "10 mg", "<65", "65-80", ">80", "≥100", "Baseline", "Week 2", "week 3",
        "Week 10",
    ]  # fmt: skip


VISITS = pd.DataFrame(
    {
        "visit": ["Week 2", "End", "Baseline", "Week 10", None],
        "visitN": [2, 99, 0, 10, None],
    }
)


def test_the_three_rules_of_the_order():
    said = {"visit": ["End", "Baseline", "Week 2", "Week 10"]}
    assert order(VISITS, "visit", said) == ["End", "Baseline", "Week 2", "Week 10"]
    assert order(VISITS, "visit") == ["Baseline", "Week 2", "Week 10", "End"]
    alone = VISITS.drop(columns="visitN")
    assert order(alone, "visit") == ["Baseline", "End", "Week 2", "Week 10"]


@pytest.mark.parametrize("other", ["VISITN", "VISITNUM"])
def test_a_visit_follows_its_number_in_adam_and_in_sdtm(other):
    names = {"visit": "VISIT", "visitN": other}
    visits = VISITS.rename(columns=names).assign(x=1.5, who=[*"12345"])
    assert order(visits, "VISIT") == ["Baseline", "Week 2", "Week 10", "End"]
    kept = ts.over_time(visits, "x", time="VISIT", id="who", at=[2, 10])
    assert "Week 10" in str(kept) and "End" not in str(kept)
    # The number that only sorts the visits is not described.
    assert other not in str(ts.summary(visits.assign(z=[*"aabbb"])))


@pytest.mark.parametrize(
    ("text", "number"),
    [("AVALCAT1", "AVALCA1N"), ("BASECAT1", "BASECA1N"), ("PCHGCAT2", "PCHGCA2N"),
     ("BCHGCAT1", "BCHGCA1N"), ("PBCHGCA1", "PBCHGC1N"), ("CHGCAT1", "CHGCAT1N")],
)  # fmt: skip
def test_the_short_number_names_of_adam(text, number):
    """All pairs of ADaMIG 1.3 whose number name lost a letter, for 8 characters."""
    data = pd.DataFrame({text: ["Low", "High", "Mid"], number: [1, 3, 2]})
    assert order(data, text) == ["Low", "Mid", "High"]
    assert number not in str(ts.summary(data.assign(z=[*"aab"])))


def test_the_number_with_an_n_wins_over_num():
    data = pd.DataFrame({"VISIT": ["a", "b"], "VISITN": [2, 1], "VISITNUM": [1, 2]})
    assert order(data, "VISIT") == ["b", "a"]


def test_one_visit_with_two_numbers_does_not_lose_the_order():
    odd = {"visit": ["End", "End", "Week 10", "Unscheduled", "Unscheduled"]}
    more = pd.DataFrame({**odd, "visitN": [-1, None, 10, 2.1, 10.2]})
    assert order(pd.concat([VISITS, VISITS, more]), "visit") == [
        "Baseline", "Week 2", "Unscheduled", "Week 10", "End",
    ]  # fmt: skip


@pytest.mark.parametrize(
    ("text", "number"),
    [("MCRIT1ML", "MCRIT1MN"), ("AVALC", "AVAL"), ("BASEC", "BASE"),
     ("APERIODC", "APERIOD"), ("ASPERC", "ASPER"), ("AEBODSYS", "AEBODSYN"),
     ("PARAMCD", "PARAMN"), ("LBSTRESC", "LBSTRESN")],
)  # fmt: skip
def test_the_other_pairs_of_text_and_number(text, number):
    data = pd.DataFrame({text: ["Low", "High", "Mid"], number: [1, 3, 2]})
    assert order(data, text) == ["Low", "Mid", "High"]


def test_a_result_as_a_number_is_described():
    """It is a value, and not only the order of the text."""
    data = pd.DataFrame({"AVALC": ["1", "3", "2"], "AVAL": [1, 3, 2], "z": [*"aab"]})
    assert "AVAL\n" in str(ts.summary(data, by="z"))


def test_the_order_of_the_column_itself():
    kind = pd.CategoricalDtype(["low", "mid", "high"], ordered=True)
    frame = pd.DataFrame({"x": pd.Series(["high", "low", None], dtype=kind)})
    assert order(frame, "x") == ["low", "mid", "high"]
    enum = pl.DataFrame({"x": ["high", "low"]}, schema={"x": pl.Enum(kind.categories)})
    assert order(enum, "x") == ["low", "mid", "high"]
    found = ts.summary(frame, "x")
    assert found.cell("mid") == "0"  # a category that nobody has still prints


@pytest.mark.parametrize(
    ("values", "want"),
    [
        ([10, 9, 1.5], ["1.5", "9", "10"]),
        ([True, None, False], ["Yes", "No"]),
        ([True], ["Yes", "No"]),
        ([dt.date(2024, 5, 1), dt.date(2023, 1, 1)], ["2023-01-01", "2024-05-01"]),
        (["1", 1, "2"], ["1", "2"]),  # text and number of the same kind are one level
        (["A", "A ", "B"], ["A", "B"]),
    ],
)
def test_order_of_other_kinds(values, want):
    assert order(pd.DataFrame({"x": pd.Series(values, dtype=object)}), "x") == want


# ---- levels=


def test_levels_give_order_names_and_joined_values():
    found = ts.summary(
        PEOPLE, "sex", by="arm", levels={"sex": {"Men": "M", "Women": "F"}}
    )
    assert labels(found) == ["sex, n (%)", "  Men", "  Women"]
    joined = ts.summary(
        PEOPLE, "age", levels={"age": {"Up to 65": "<=65", "Older": ">65"}}
    )
    assert row(joined, "Up to 65") + row(joined, "Older") == ["3 (42.9)", "4 (57.1)"]
    both = ts.summary(PEOPLE, "sex", levels={"sex": {"Anybody": ["F", "M"], "No": "F"}})
    assert row(both, "Anybody") + row(both, "No") == ["8 (100)", "4 (50.0)"]


def test_a_level_can_stand_for_no_value():
    found = ts.summary(PEOPLE, "grade", levels={"grade": {"low": "low", "?": None}})
    assert labels(found) == ["grade, n (%)", "  low", "  ?"]  # and no line "Missing"
    assert row(found, "low") + row(found, "?") == ["4 (50.0)", "1 (12.5)"]
    assert "Not shown: 3 subjects with another value of grade (high)." in found.notes


@pytest.mark.parametrize(
    ("levels", "say"),
    [
        (["F"], r"levels=: write \{"),
        ({"sex": "F"}, "write a list for sex"),
        ({"sex": []}, "is empty"),
        ({"sex": ["F", "F"]}, "is listed twice"),
        ({"SEX": ["F"]}, "Did you mean 'sex'"),
        ({"grade": ["lowe", "high"]}, None),
    ],
)
def test_wrong_levels_stop(levels, say):
    if say is None:  # four letters are too short to call it a mistake
        found = ts.summary(PEOPLE, "grade", levels=levels)
        assert found.cell("lowe") == "0"
        assert "Not shown: 4 subjects with another value of grade (low)." in found.notes
        return
    with pytest.raises(InputError, match=say):
        ts.summary(PEOPLE, "sex", levels=levels)


# ---- the groups


def test_two_groups_and_everybody():
    found = ts.summary(PEOPLE, "sex", by="arm", total=True)
    assert heads(found) == {"A": 4, "B": 4, "Total": 8}
    assert heads(ts.summary(PEOPLE, "sex", by="arm", total="All"))["All"] == 8
    assert heads(ts.summary(PEOPLE, "sex")) == {"All": 8}


def test_joined_groups_that_overlap_count_everybody_once():
    arms = PEOPLE.assign(arm=["A", "A", "B", "B", "C", "C", "C", "C"])
    pool = {"A or B": ["A", "B"], "B or C": ["B", "C"], "only A": "A"}
    found = ts.summary(arms, "sex", by="arm", pool=pool, total=True)
    assert heads(found) == {
        "A": 2, "B": 2, "C": 4, "A or B": 4, "B or C": 6, "only A": 2, "Total": 8,
    }  # fmt: skip


def test_two_headings():
    found = ts.summary(PEOPLE, "age", by=["arm", "sex"], pool={"Any": ["A", "B"]})
    assert heads(found) == {
        "A | F": 2, "A | M": 2, "B | F": 2, "B | M": 2, "Any | F": 4, "Any | M": 4,
    }  # fmt: skip
    text = str(found).splitlines()
    assert text[1].split() == ["A", "B", "Any"]
    assert text[3].split() == ["F", "M"] * 3
    assert text[4].split()[:3] == ["N", "=", "2"]


def test_numbers_and_yes_no_as_groups():
    dose = PEOPLE.assign(dose=[0, 54, 54, 0, 81, 81, 0, 54.0])
    assert heads(ts.summary(dose, "sex", by="dose")) == {"0": 3, "54": 3, "81": 2}
    assert heads(ts.summary(dose, "sex", by="dose", pool={"Any": [54, 81]}))["Any"] == 5
    assert heads(ts.summary(PEOPLE, "sex", by="smoker")) == {"Yes": 3, "No": 4}


def test_a_group_without_subjects_stays():
    found = ts.summary(
        PEOPLE, ["sex", "age"], by="arm", levels={"arm": ["A", "B", "C"]}
    )
    assert heads(found)["C"] == 0
    assert found.cell("F", "C") == "0"
    assert found.cell("Mean (SD)", "C") == "NE"
    assert found.cell("n", "C") == "0"


def test_who_is_in_no_group_is_named_in_a_note():
    found = ts.summary(PEOPLE, "age", by="grade")
    assert found.notes[0] == "Excluded: 1 subject with missing grade."
    found = ts.summary(PEOPLE, "age", by="arm", levels={"arm": ["A"]})
    assert found.notes[0] == "Excluded: 4 subjects with another value of arm."
    assert heads(found) == {"A": 4}


@pytest.mark.parametrize(
    ("words", "say"),
    [
        ({"by": ["arm", "sex", "grade"]}, "at most two"),
        ({"by": ["arm", "arm"]}, "arm is listed twice"),
        ({"by": "Arm"}, "Did you mean 'arm'"),
        ({"by": "arm", "pool": {"A": ["B"]}}, "already a group 'A'"),
        ({"by": "arm", "pool": {"x": ["a"]}}, "no group 'a'"),
        ({"by": "arm", "pool": {"x": []}}, "joins no groups"),
        ({"by": "arm", "pool": ["A"]}, "pool=: write"),
        ({"pool": {"x": ["A"]}}, "needs by="),
        ({"by": "arm", "total": "A"}, "already a group 'A'"),
        ({"by": "arm", "total": 3}, "write True, or the heading"),
        ({"by": "arm", "total": ""}, "write True, or the heading"),
        ({"by": "nothing"}, "nothing is empty for all"),
        ({"by": "arm", "where": {"age": ">200"}}, "nobody is left to count"),
    ],
)
def test_wrong_groups_stop(words, say):
    people = PEOPLE.assign(nothing=None)
    with pytest.raises(InputError, match=say):
        ts.summary(people, "age", **words)


# ---- subjects and other tables


def people(**words):
    return ts.subject_data(PEOPLE, id="id", by="arm", **words)


def test_the_group_comes_from_the_subjects():
    """``DOSGRP`` there and ``TRTA`` here: the other column is not read."""
    events = EVENTS.assign(treatment="nonsense")
    assert people().counts(events, "term").cell("Rash", "A") == "1 (25.0)"


def test_two_tables_that_disagree_stop():
    wrong = EVENTS.assign(arm="A")
    with pytest.raises(
        InputError, match=r"disagree about arm. Subject 5 has 'A' in the data and 'B'"
    ):
        people().counts(wrong, "term")
    right = EVENTS.assign(arm=EVENTS["id"].map({1: "A", 2: "A", 4: "A"}).fillna("B"))
    assert people().counts(right, "term").cell("Rash", "B") == "1 (25.0)"
    blank = right.assign(arm=[None, *right["arm"][1:]])
    assert people().counts(blank, "term").cell("Rash", "A") == "1 (25.0)"


def test_the_same_group_as_number_and_as_text_is_no_disagreement():
    arms = PEOPLE.assign(arm=[1] * 4 + [2] * 4)
    events = pd.DataFrame({"id": [1, 5], "arm": ["1", "2"], "term": "Rash"})
    found = ts.subject_data(arms, id="id", by="arm").counts(events, "term")
    assert row(found, "Rash") == ["1 (25.0)", "1 (25.0)"]


def test_an_event_of_a_stranger_stops():
    strange = pd.DataFrame({"id": [1, 99, 100, 101, 102], "term": "Rash"})
    with pytest.raises(
        InputError, match=r"4 of the data are not .*: 99, 100, 101, \.\.\."
    ):
        people().counts(strange, "term")
    with pytest.raises(InputError, match="no id of the data is among the subjects"):
        people().counts(strange.assign(id=range(50, 55)), "term")
    with pytest.raises(InputError, match="holds text in the data, '1', and numbers"):
        people().counts(strange.assign(id=[*"12345"]), "term")


def test_an_event_of_somebody_who_is_left_out_is_left_out():
    found = people(where={"sex": "F"}).counts(EVENTS, "term")
    assert heads(found) == {"A": 2, "B": 2}
    assert found.cell("Rash", "A") == "1 (50.0)"
    assert "Itch" not in labels(found)


def test_two_rows_for_a_subject_stop():
    twice = pd.concat([PEOPLE, PEOPLE.iloc[[1, 4]]])
    with pytest.raises(InputError, match=r"but 2 have more: 2, 5\. Keep one row"):
        ts.subject_data(twice, id="id", by="arm")
    with pytest.raises(InputError, match="but 1 has more: 2"):
        ts.subject_data(twice.iloc[:9], id="id")


def test_a_subject_without_a_name_stops():
    with pytest.raises(InputError, match="id is empty in 1 row of the subjects"):
        ts.subject_data(PEOPLE.assign(id=[None, *range(2, 9)]), id="id")


def test_the_id_can_have_another_name():
    events = EVENTS.rename(columns={"id": "who"})
    assert people().counts(events, "term", id="who").cell("Rash", "A") == "1 (25.0)"
    with pytest.raises(InputError, match="this table has no column 'id'"):
        people().counts(events, "term")


CROSS = pd.DataFrame(
    {
        "id": [1, 1, 2, 2, 3],
        "drug": ["X", "Y", "Y", "X", "X"],
        "period": [1, 2, 1, 2, 1],
    }
)


def test_a_crossover_counts_a_subject_in_both_groups_and_once_in_total():
    events = pd.DataFrame(
        {"id": [1, 1, 2, 3], "drug": ["X", "Y", "X", "X"], "term": "Rash"}
    )
    found = ts.counts(events, "term", by="drug", id="id", out_of=CROSS, total=True,
                      pool={"Any": ["X", "Y"]})  # fmt: skip
    assert heads(found) == {"X": 3, "Y": 2, "Any": 3, "Total": 3}
    assert row(found, "Rash") == ["3 (100)", "1 (50.0)", "3 (100)", "3 (100)"]


def test_a_crossover_needs_the_group_in_each_row():
    events = pd.DataFrame({"id": [1], "term": "Rash"})
    with pytest.raises(InputError, match="more than one drug, so every row"):
        ts.counts(events, "term", by="drug", id="id", out_of=CROSS)


def test_a_group_can_be_named_by_its_inner_heading_only_if_it_is_alone():
    found = ts.summary(PEOPLE, "sex", by=["arm", "smoker"])
    with pytest.raises(InputError, match=r"2 groups 'Yes'. Write one of 'A \| Yes'"):
        found._ask.people.group("Yes", "to=")
    with pytest.raises(InputError, match="no group 'Maybe'"):
        found.compare("Maybe")


# ---- one table, and names that are strange


def test_another_table_needs_the_name_of_the_id():
    with pytest.raises(InputError, match="id=: name the column with the subject"):
        ts.counts(EVENTS, "term", by="arm", out_of=PEOPLE)


@pytest.mark.parametrize("native", ["pandas", "polars"])
def test_strange_names_and_texts(native):
    frame = pd.DataFrame(
        {
            "Größe (cm)": [170.0, 180.0, 165.5],
            "mean": ["n", "sd", "n"],
            "label": ["x" * 200, "ñ", "ñ"],
            "group no": ["<b>A</b>", "label", "indent_level"],
        }
    )
    frame = frame if native == "pandas" else pl.from_pandas(frame)
    found = ts.summary(frame, ["Größe (cm)", "mean", "label"], by="group no")
    assert heads(found) == {"<b>A</b>": 1, "indent_level": 1, "label": 1}
    assert found.cell("Größe (cm) > Median", "label") == "180.0"
    assert found.cell("mean, n (%) > sd", "label") == "1 (100)"
    assert found.cell("x" * 200, "<b>A</b>") == "1 (100)"
    assert list(found.frame.columns)[:2] == ["row_label", "row_indent_level"]
    assert "&lt;b&gt;A&lt;/b&gt;" in found.gt().as_raw_html()


def test_the_steps_read_a_column_that_is_called_like_a_statistic():
    frame = pd.DataFrame({"mean": [1, 2, 3], "sd": [10, 20, 40]})
    found = ts.summary(frame, ["mean", "sd"]).stats({"mean": "median", "sd": "mean"})
    assert labels(found) == ["mean, median", "sd, mean"]


@pytest.mark.parametrize("function", ["summary", "counts"])
def test_a_row_without_a_subject_stops(function):
    """It was left out in silence: all four rows with a rash were gone."""
    events = EVENTS.assign(id=EVENTS["id"].where(EVENTS["term"] != "Rash"))
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    with pytest.raises(InputError, match="id is empty in 3 rows of the data"):
        getattr(people, function)(events, "term")
    left = people.counts(events, "term", where={"term": ["Ache", "Itch"]})
    assert row(left, "Itch") == ["1 (25.0)", "1 (25.0)"]


def test_percent_of_a_column_of_the_subjects():
    """100% are all women of the arm, or all men."""
    events = EVENTS.merge(PEOPLE[["id", "sex"]])
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    found = people.counts(events, "sex", percent_of="sex")
    assert row(found, "F") == ["1 (50.0)", "2 (100)"]
    assert row(found, "M") == ["2 (100)", "1 (50.0)"]
    assert "Percentages are based on subjects with the same sex." in found.notes


def test_a_question_only_for_some_subjects():
    people = ts.subject_data(PEOPLE, id="id", by="arm")
    flags = {"Serious": {"serious": "Y"}, "Any": {}}
    found = people.counts(EVENTS, flags=flags, at_risk={"Serious": {"sex": "F"}})
    assert row(found, "Serious") == ["1 (50.0)", "1 (50.0)"]  # subjects 1 and 6
    assert row(found, "Any") == ["3 (75.0)", "3 (75.0)"]
    with pytest.warns(ts.SummaryWarning, match="not counted"):
        men = people.counts(EVENTS, flags=flags, at_risk={"Serious": {"sex": "M"}})
    assert row(men, "Serious") == ["0", "0"]  # those of the women do not count


def test_joined_groups_do_not_change_the_order():
    """Somebody in two columns would count twice."""
    people = ts.subject_data(PEOPLE, id="id", by="arm", pool={"Drug": ["B"]})
    events = pd.DataFrame({"id": [1, 2, 3, 5, 6], "term": [*"XXXYY"]})
    assert labels(people.counts(events, "term")) == ["X", "Y"]


def test_a_level_that_looks_like_a_rule_is_text_in_a_text_column():
    """``"> 30"`` is a word of this column, also when no row holds it."""
    days = pd.DataFrame({"arm": ["A", "A", "B"], "days": ["<= 30", "<= 30", "<= 30"]})
    table = ts.summary(
        days, ["days"], by="arm", levels={"days": {"In": "<= 30", "After": "> 30"}}
    )
    assert "In" in str(table)
    assert re.search(r"After +0 +0", str(table))
    with pytest.raises(ts.InputError, match="needs a numeric column"):
        ts.summary(days, ["days"], by="arm", where={"days": "> 30"}).frame  # noqa: B018
