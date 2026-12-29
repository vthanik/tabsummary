"""What a reader cannot see in the numbers, the table must say."""

import pandas as pd
import pytest

import tabular_summary as ts

THREE = pd.DataFrame(
    {
        "g": [*"AAAABBBBCCCC"],
        "sex": [*"FMFMFMFMFMFM"],
        "x": [1.0, 2, 3, 5, 2, 4, 6, 7, 4, 6, 7, 9],
        "t": [5, 8, 3, 9, 4, 7, 2, 6, 1, 5, 3, 2],
        "e": [1, 0, 1, 1, 1, 1, 0, 1, 1, 1, 1, 0],
    }
)
TWO = THREE[THREE["g"] != "C"]


def said(table, text):
    assert any(text in note for note in table.notes), table.notes


def test_rows_are_counted_when_nobody_names_the_subjects():
    long = pd.concat([TWO.assign(test="ALT"), TWO.assign(test="AST")])
    said(
        ts.summary(long, ["x"], by="g", within="test"),
        "N is the number of rows: a subject with two rows counts twice.",
    )
    alone = ts.summary(TWO, ["x"], by="g")
    assert not any("N is" in note for note in alone.notes)
    for name in ("id", "SUBJID", "patient_no"):  # plainly one row for each
        each = TWO.assign(**{name: [f"P{i}" for i in range(len(TWO))]})
        one = ts.summary(each, ["x"], by="g", within="g")
        assert not any("N is" in note for note in one.notes)


def test_one_cox_model_for_each_pair_of_groups():
    table = ts.survival(THREE, time="t", event={"e": 1}, by="g").compare("A")
    said(table, "a model for each pair of groups")
    pair = ts.survival(TWO, time="t", event={"e": 1}, by="g").compare("A")
    assert not any("each pair" in note for note in pair.notes)


def test_a_test_of_the_shown_values_only():
    data = TWO.assign(c=[*"uvwuvwuv"])
    table = ts.summary(data, ["c"], by="g", levels={"c": ["u", "v"]})
    said(table.p_values("fisher"), "c: the test uses only the values shown.")
    assert not any("the test uses" in note for note in table.notes)


def test_one_test_for_the_groups_of_two_headings():
    table = ts.summary(TWO, ["x"], by=["g", "sex"]).p_values()
    said(table, "p-value: all 4 groups together.")


def test_cv_behind_a_geometric_mean_is_the_geometric_one():
    table = ts.summary(TWO, ["x"], by="g")
    short, long = (
        table.stats(f"geometric mean ({cv})") for cv in ("cv", "geometric cv")
    )
    assert str(short) == str(long)
    assert "CV" in str(table.stats(["geometric mean", "cv"]))
    assert str(table.stats("mean (cv)")) != str(table.stats("mean (geometric cv)"))


def test_times_after_the_end_in_another_unit():
    days = TWO.assign(t=TWO["t"] * 30)
    words = {"time": "t", "event": {"e": 1}, "by": "g", "time_unit": "days"}
    with pytest.raises(ts.InputError, match="at= counts in months"):
        ts.survival(days, **words, show_in="months", at=[90, 180])
    ts.survival(days, **words, show_in="months", at=[3, 180])


def test_nothing_to_describe_says_what_was_left_out():
    data = pd.DataFrame({"g": [*"aabb"], "name": ["Ann", "Bo", "Cy", "Di"]})
    with pytest.raises(ts.InputError, match="nearly every row differs: name"):
        ts.summary(data, by="g")


def test_not_equal_has_another_way():
    with pytest.raises(ts.InputError, match=r'data\[data\["x"\] != 2\]'):
        ts.summary(TWO, ["x"], by="g", where={"x": "!=2"})


def test_words_of_other_packages_point_to_the_right_place():
    table = ts.summary(TWO, ["x"], by="g")
    for name, where in (("to_word", r"\.save\("), ("to_csv", r"\.frame\.to_csv")):
        with pytest.raises(AttributeError, match=where):
            getattr(table, name)


def test_no_event_in_a_group_names_the_group():
    data = TWO.assign(e=[0, 0, 0, 0, 1, 1, 0, 1])
    table = ts.survival(data, time="t", event={"e": 1}, by="g").compare("A")
    said(table, "No event in A, so there is no hazard ratio.")
    with pytest.warns(match="never holds 1"):
        nobody = ts.survival(TWO.assign(e=0), time="t", event={"e": 1}, by="g")
        table = nobody.compare("A")
        assert table.notes
    said(table, "No event in A and B, so there is no hazard ratio.")
    assert not any("covariate" in note for note in table.notes)


def test_nobody_has_the_event_names_the_line():
    table = ts.summary(TWO, by="g", flags={"Ill": {"x": ">100"}})
    said(table.compare("A", "odds ratio"), "Ill: nobody or everybody has the event")


def test_one_value_is_zero():
    table = ts.summary(TWO.replace({"x": {1.0: 0.0}}), ["x"], by="g")
    said(table.stats("geometric mean"), "1 value is 0, and it has no logarithm")
    two = ts.summary(TWO.replace({"x": {2.0: 0.0}}), ["x"], by="g")
    said(two.stats("geometric mean"), "2 values are 0, and these have no logarithm")


def test_the_same_subjects_in_both_groups_can_be_paired_by_hand():
    twice = pd.DataFrame({"id": [1, 2, 3] * 2, "g": [*"AAABBB"], "x": range(6)})
    with pytest.raises(ts.InputError, match="paired=True"):
        ts.summary(twice, ["x"], by="g", id="id").p_values()


def test_standardized_difference_beside_the_groups():
    data = TWO.assign(f=[*"yynnynnn"])
    table = ts.summary(data, ["x", "f"], by="g").compare("A", "standardized difference")
    a, b = (data["x"][data["g"] == g] for g in "AB")
    want = ts.stat.standardized_difference(b, a)
    rows = table.numbers
    found = rows[rows["statistic"] == "standardized difference"]
    assert found["value"].iloc[0] == pytest.approx(want.estimate)
    share = ts.stat.standardized_difference_shares([1, 3], [2, 2])
    yes = found[found["level"] == "y"]["value"].iloc[0]
    assert yes == pytest.approx(share.estimate)
    assert f"{want.estimate:.2f}" in str(table)
    # Without its name it looks like a difference in the units of the column.
    assert "Standardized difference" in str(table)
    plain = ts.summary(data, ["x", "f"], by="g").compare("A", "difference")
    assert "Standardized" not in str(plain)
