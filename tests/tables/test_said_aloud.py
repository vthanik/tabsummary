"""What a reader cannot see in the numbers, the table must say."""

import re

import numpy as np
import pandas as pd
import pytest

import tabsummary as ts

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
        "N = number of rows; a subject with two rows is counted twice.",
    )
    alone = ts.summary(TWO, ["x"], by="g")
    assert not any("N = number of rows" in note for note in alone.notes)
    for name in ("id", "SUBJID", "patient_no"):  # plainly one row for each
        each = TWO.assign(**{name: [f"P{i}" for i in range(len(TWO))]})
        one = ts.summary(each, ["x"], by="g", within="g")
        assert not any("N = number of rows" in note for note in one.notes)


def test_one_cox_model_for_each_pair_of_groups():
    table = ts.survival(THREE, time="t", event={"e": 1}, by="g").compare("A")
    said(table, "separate model for each pair of groups")
    pair = ts.survival(TWO, time="t", event={"e": 1}, by="g").compare("A")
    assert not any("each pair" in note for note in pair.notes)


def test_a_test_of_the_shown_values_only():
    data = TWO.assign(c=[*"uvwuvwuv"])
    table = ts.summary(data, ["c"], by="g", levels={"c": ["u", "v"]})
    said(table.p_values("fisher"), "c: the test includes only the values shown.")
    assert not any("the test includes" in note for note in table.notes)


def test_one_test_for_the_groups_of_two_headings():
    table = ts.summary(TWO, ["x"], by=["g", "sex"]).p_values()
    said(table, "p-value: overall comparison of all 4 groups.")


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
    with pytest.raises(ts.InputError, match="nearly all values differ: name"):
        ts.summary(data, by="g")


def test_a_flag_that_holds_only_yes_counts_everybody():
    """SDTM and ADaM write Y or nothing. 1 of 4 died, and not 1 of 1."""
    data = pd.DataFrame({"g": [*"aabb"], "died": ["Y", None, "", None]})
    table = ts.summary(data, by="g", flags={"Died": {"died": "Y"}})
    assert table.cell("Died", "a") == "1 (50.0)"
    assert table.cell("Died", "b") == "0"
    assert "Died: 3 subjects with missing died count as no." in str(table)
    # With an N in the data, an empty cell is not known
    data.loc[1, "died"] = "N"
    table = ts.summary(data, by="g", flags={"Died": {"died": "Y"}})
    assert table.cell("Died", "a") == "1 (50.0)"
    assert table.numbers.query("group == 'b'")["out_of"].max() == 0
    assert "count as no" not in str(table)


def test_a_flag_that_is_not_equal_also_counts_the_empty_cells():
    data = pd.DataFrame({"g": [*"aaaa"], "x": ["Y", "N", None, "U"]})
    table = ts.summary(
        data, by="g", flags={"Not N": {"x": "!=N"}, "Filled": {"x": "!="}}
    )
    assert table.cell("Not N") == "3 (75.0)"
    assert table.cell("Filled") == "3 (75.0)"


def test_words_of_other_packages_point_to_the_right_place():
    table = ts.summary(TWO, ["x"], by="g")
    for name, where in (
        ("to_word", r"\.save\("),
        ("to_docx", r"tr\.Report\(table\)\.to_docx\("),
        ("to_csv", r"\.frame\.to_csv"),
    ):
        with pytest.raises(AttributeError, match=where):
            getattr(table, name)


def test_no_event_in_a_group_names_the_group():
    data = TWO.assign(e=[0, 0, 0, 0, 1, 1, 0, 1])
    table = ts.survival(data, time="t", event={"e": 1}, by="g").compare("A")
    said(table, "Hazard ratio not estimable: no events in A.")
    with pytest.warns(match="never holds 1"):
        nobody = ts.survival(TWO.assign(e=0), time="t", event={"e": 1}, by="g")
        table = nobody.compare("A")
        assert table.notes
    said(table, "Hazard ratio not estimable: no events in A and B.")
    assert not any("covariate" in note for note in table.notes)


def test_nobody_has_the_event_names_the_line():
    table = ts.summary(TWO, by="g", flags={"Ill": {"x": ">100"}})
    said(
        table.compare("A", "odds ratio"),
        "Ill: in both groups, none or all of the subjects have the event",
    )


def test_one_value_is_zero():
    table = ts.summary(TWO.replace({"x": {1.0: 0.0}}), ["x"], by="g")
    said(table.stats("geometric mean"), "1 value is 0; the logarithm is not defined")
    two = ts.summary(TWO.replace({"x": {2.0: 0.0}}), ["x"], by="g")
    said(two.stats("geometric mean"), "2 values are 0; the logarithm is not defined")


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


def test_subjects_without_a_row_in_the_other_table_are_named() -> None:
    people = ts.subject_data(pd.DataFrame({"id": [1, 2, 3, 4]}), id="id")
    best = pd.DataFrame({"id": [1, 2], "best": ["PR", "PD"]})
    assert "2 subjects have no row in the data." in str(people.summary(best, "best"))
    everybody = pd.DataFrame({"id": [1, 2, 3, 4], "best": ["PR", "PD", None, "PD"]})
    assert "no row" not in str(people.summary(everybody, "best"))


def test_a_condition_that_cuts_the_100_percent_is_named() -> None:
    people = ts.subject_data(pd.DataFrame({"id": [1, 2, 3, 4]}), id="id")
    asked = pd.DataFrame(
        {
            "id": [1, 2, 3, 4, 1],
            "sign": ["Nausea"] * 4 + ["Rash"],
            "found": ["Y", "N", "N", "N", "Y"],
        }
    )
    cut = people.counts(asked, "sign", where={"found": "Y"}, percent_of="sign")
    assert "subjects with the same sign and found = Y." in str(cut)
    # A condition that only chooses signs leaves the 100% of each alone.
    one = people.counts(asked, "sign", where={"sign": "Nausea"}, percent_of="sign")
    assert "subjects with the same sign." in str(one)


def test_rows_without_a_visit_are_named() -> None:
    data = pd.DataFrame(
        {"id": [1, 1], "visit": ["Start", None], "point": ["5 min"] * 2, "x": [1.0, 2]}
    )
    table = ts.over_time(data, "x", time=["visit", "point"], id="id")
    assert "Excluded: 1 subject with missing visit." in str(table)


def test_an_empty_group_in_the_other_table_is_named() -> None:
    subjects = pd.DataFrame({"id": [1, 2, 3], "arm": ["A", "A", "B"]})
    events = pd.DataFrame(
        {"id": [1, 1, 2, 3], "arm": ["A", None, None, "B"], "term": ["Rash"] * 4}
    )
    people = ts.subject_data(subjects, id="id", by="arm")
    said = "Counted in the group of the subject: 2 subjects with missing arm."
    assert said in str(people.counts(events, "term"))
    periods = pd.DataFrame({"id": [1, 1, 2, 2], "arm": ["A", "B", "A", "B"]})
    lost = ts.counts(events[events.id < 3], "term", id="id", by="arm", out_of=periods)
    assert "Excluded: 2 subjects with missing arm." in str(lost)


def test_a_value_that_is_only_text_is_named() -> None:
    data = pd.DataFrame(
        {
            "id": [1, 2, 3, 4],
            "week": [1] * 4,
            "RESN": [1.0, 2.0, None, None],
            "RESC": ["1", "2", "<0.1", None],
        }
    )
    said = "Excluded: 1 subject with a text and no number in RESN (<0.1)."
    assert said in str(ts.over_time(data, "RESN", time="week", id="id"))
    assert said in str(ts.summary(data, "RESN"))


def test_two_units_in_one_mean_warn() -> None:
    data = pd.DataFrame(
        {
            "id": [1, 2, 1, 2],
            "test": ["ALT", "ALT", "K", "K"],
            "RES": [10.0, 0.2, 4.0, 5.0],
            "RESU": ["U/L", "ukat/L", "mmol/L", "mmol/L"],
        }
    )
    people = ts.subject_data(pd.DataFrame({"id": [1, 2]}), id="id")
    with pytest.warns(ts.SummaryWarning, match="2 units for ALT: U/L, ukat/L"):
        str(people.summary(data, "RES", within="test"))
    str(people.summary(data, "RES", where={"test": "K"}))


def test_a_value_of_a_list_that_nobody_has_does_not_make_the_count_0() -> None:
    data = pd.DataFrame({"id": [1, 2], "sign": ["Rash"] * 2, "found": ["N", None]})
    with pytest.warns(ts.SummaryWarning, match="so it adds nothing"):
        ts.counts(data, "sign", id="id", where={"found": ["Y", None]})


def test_a_visit_may_stand_alone_in_at() -> None:
    data = pd.DataFrame({"id": [1, 1], "visit": ["Week 1", "Week 2"], "x": [1.0, 2]})
    one = ts.over_time(data, "x", time="visit", id="id", at="Week 2")
    assert "Week 2" in str(one)
    assert "Week 1" not in str(one)


def rows_of(table: ts.Result) -> list[str]:
    return [re.split(r"(?<=\S)  +", line)[0] for line in str(table).splitlines()]


def test_a_list_of_one_statistic_stands_below_the_name() -> None:
    data = pd.DataFrame(
        {"id": [1, 2], "week": [1, 1], "age": [30, 41], "bmi": [22, 25]}
    )
    beside = ts.summary(data, ["age", "bmi"]).stats("mean")
    assert {"age, mean", "bmi, mean"} <= set(rows_of(beside))
    below = beside.stats({"bmi": ["mean"]})
    assert {"age, mean", "bmi", "  Mean"} <= set(rows_of(below))
    visits = ts.over_time(data, "age", time="week", id="id")
    assert "  Mean" in rows_of(visits.stats(["mean"]))
    assert "  Mean" not in rows_of(visits.stats("mean"))
    two = ts.over_time(data, ["age", "bmi"], time="week", id="id")
    assert "    Mean" in rows_of(two.stats({"bmi": ["mean"], "age": "mean"}))


def test_a_rule_for_numbers_names_the_empty_cells_that_it_drops() -> None:
    drugs = pd.DataFrame(
        {"id": [1, 1, 2, 2], "drug": ["A", "B", "A", "B"], "day": [-5, None, 3, None]}
    )
    before = ts.counts(drugs, "drug", id="id", where={"day": "<1", "drug": ["A", "B"]})
    assert "Excluded: 2 subjects with missing day." in str(before)
    one = ts.counts(drugs, "drug", id="id", where={"day": "<1", "drug": "A"})
    assert "missing day" not in str(one)


def test_a_visit_that_repeats_the_last_value_warns_in_a_mixed_model() -> None:
    rng = np.random.default_rng(1)
    rows = []
    for who in range(30):
        x = rng.normal(0, 3)
        weeks = [round(x + rng.normal(who % 2, 1), 3) for _ in range(2 + (who > 5))]
        rows += [(who, "AB"[who % 2], f"Week {i}", v) for i, v in enumerate(weeks, 1)]
        rows.append((who, "AB"[who % 2], "Last value", weeks[-1]))
    data = pd.DataFrame(rows, columns=["id", "arm", "visit", "x"])
    order = {"visit": ["Week 1", "Week 2", "Week 3", "Last value"]}
    method = ts.mmrm(covariance="compound symmetry")

    def table(data: pd.DataFrame, visits: list[str]) -> str:
        found = ts.over_time(
            data, "x", time="visit", id="id", by="arm", levels={"visit": visits}
        )
        return str(found.stats("mean").compare("A", method=method))

    with pytest.warns(ts.SummaryWarning, match="every value at 'Last value' is also"):
        table(data, order["visit"])
    table(data[data.visit != "Last value"], order["visit"][:3])
