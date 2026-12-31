"""``known=``: a row with the number of subjects who have a value."""

import pandas as pd
import pytest

import tabsummary as ts

PEOPLE = pd.DataFrame({"id": [1, 2, 3, 4, 5], "arm": list("AAABB")})
ECG = pd.DataFrame(
    {
        "id": [1, 2, 3, 4, 5, 1, 2, 4],
        "week": [0, 0, 0, 0, 0, 4, 4, 4],
        "finding": ["Normal", "Normal", "Abnormal", "Normal", None, *["Normal"] * 3],
    }
)


def rows(table):
    return [
        (r.label, *(r.cells.get(c.key, "") for c in table._board.columns))
        for r in table._board.rows
    ]


def test_each_visit_starts_with_the_subjects_who_have_a_value():
    who = ts.subject_data(PEOPLE, id="id", by="arm")
    table = who.over_time(
        ECG, "finding", time="week", known=True, missing=False,
        levels={"finding": ["Normal", "Abnormal"]},
    )  # fmt: skip
    assert rows(table) == [
        ("0", "", ""),
        ("n", "3", "1"),
        ("Normal", "2 (66.7)", "1 (100)"),
        ("Abnormal", "1 (33.3)", "0"),
        ("4", "", ""),
        ("n", "2", "1"),
        ("Normal", "2 (100)", "1 (100)"),
        ("Abnormal", "0", "0"),
    ]
    kept = table.numbers
    assert [*kept[kept["statistic"] == "known"]["value"]] == [3, 1, 2, 1]


def test_the_row_has_your_own_name_in_a_summary():
    data = PEOPLE.assign(finding=["Normal", "Normal", "Abnormal", "Normal", None])
    table = ts.summary(data, ["finding"], by="arm", known="Assessed")
    assert rows(table)[:2] == [("finding, n (%)", "", ""), ("Assessed", "3", "1")]
    assert rows(table)[-1] == ("Missing", "0", "1")


def test_without_it_nothing_changes():
    data = PEOPLE.assign(finding="Normal")
    assert rows(ts.summary(data, ["finding"], by="arm")) == [
        ("finding, n (%)", "", ""),
        ("Normal", "3 (100)", "2 (100)"),
    ]


@pytest.mark.parametrize("across", ["stats", "levels"])
def test_it_stands_only_in_rows(across):
    data = PEOPLE.assign(finding="Normal")
    with pytest.raises(ts.InputError, match=r"known=.*across="):
        str(ts.summary(data, ["finding"], by="arm", known=True, across=across))


def test_a_wrong_value_stops():
    data = PEOPLE.assign(finding="Normal")
    with pytest.raises(ts.InputError, match="known="):
        str(ts.summary(data, ["finding"], by="arm", known=3))


def test_flags_have_no_such_row():
    data = PEOPLE.assign(finding="Normal")
    flags = {"Normal": {"finding": "Normal"}}
    with pytest.raises(ts.InputError, match=r"known=.*only flags="):
        ts.summary(data, by="arm", flags=flags, known="N")
    both = rows(ts.summary(data, ["finding"], by="arm", flags=flags, known="N"))
    assert ("N", "3", "2") in both


def test_a_row_with_n_needs_no_note_about_100_percent() -> None:
    people = pd.DataFrame({"id": range(6), "arm": ["A", "B"] * 3})
    seen = pd.DataFrame({"id": range(5), "sex": ["F", "M", None, "F", "M"], "x": 1.5})
    call = ts.subject_data(people, id="id", by="arm").summary
    assert "Percentages are based on" in str(call(seen, "sex", missing=False).notes)
    only = ("sex: missing in 1 subject (A: 1).",)
    assert call(seen, "sex", known=True, missing=False).notes == only
    assert call(seen, ["x", "sex"], known=True, missing=False).notes == only
    # a table without n for the numbers says who has no row
    found = call(seen, ["x", "sex"], known=True, missing=False).stats({"x": "mean"})
    assert "1 subject has no row in the data." in found.notes
    # the interval keeps its note
    found = call(seen, "sex", known=True, missing=False).stats(
        categories="percent (ci)"
    )
    assert "95% CI" in str(found.notes)
