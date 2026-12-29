"""Frequencies: cumulative numbers, order, rare categories and sums.

The numbers of ``chol_status`` are those of PROC FREQ in SAS 9.4 for the data set
``sashelp.heart``, typed from its output.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
import pytest

import tabular_summary as ts

FOUR = ["n", "%", "cumulative n", "cumulative %"]
HEART = pd.DataFrame(
    {
        "chol_status": ["Borderline"] * 1861
        + ["Desirable"] * 1405
        + ["High"] * 1791
        + [None] * 152
    }
)
SHOP = pd.DataFrame(
    {
        "id": range(1, 11),
        "arm": list("AAAAABBBBB"),
        "kind": [*"aabbbcddd", None],
        "cost": [10.5, 0.25, 3, None, 4, 5, 6, 7, 8, 9],
        "start": list("LLHHHNNLLH"),
        "end": list("LHHHLNNLHL"),
    }
)
KINDS = pd.DataFrame(
    {
        "id": [1, 1, 2, 3, 4, 4, 5],
        "term": ["x", "y", "y", "z", "z", "w", "z"],
        "grade": ["low", "high", "low", "low", "high", "low", "low"],
    }
)


def lines(table: Any) -> dict[str, list[str]]:
    """The text of every row by its name."""
    return {r.label.strip(): [*r.cells.values()] for r in table._board.rows}


# ---- the numbers of PROC FREQ


@pytest.mark.parametrize("make", [pd.DataFrame, pl.from_pandas])
def test_the_four_columns_of_proc_freq(make: Any):
    found = ts.summary(make(HEART), ["chol_status"], across="stats")
    found = found.stats(categories=FOUR).precision(percent=".2f")
    assert lines(found) == {
        "chol_status": [],
        "Borderline": ["1861", "36.80", "1861", "36.80"],
        "Desirable": ["1405", "27.78", "3266", "64.58"],
        "High": ["1791", "35.42", "5057", "100.00"],
    }
    assert "chol_status: missing in 152 rows." in found.notes
    heads = [c.label for c in found._board.columns]
    assert heads == ["n", "%", "Cumulative n", "Cumulative %"]


def test_proc_freq_with_missing_counts_the_empty_values_in():
    names = {"Missing": None, "Borderline": "Borderline", "Desirable": "Desirable"}
    names |= {"High": "High"}
    found = ts.summary(
        HEART, ["chol_status"], across="stats", levels={"chol_status": names}
    )
    found = found.stats(categories=FOUR).precision(percent=".2f")
    assert lines(found) == {
        "chol_status": [],
        "Missing": ["152", "2.92", "152", "2.92"],
        "Borderline": ["1861", "35.73", "2013", "38.64"],
        "Desirable": ["1405", "26.97", "3418", "65.62"],
        "High": ["1791", "34.38", "5209", "100.00"],
    }


def test_missing_values_that_belong_to_the_group_end_the_sum():
    found = ts.summary(HEART, ["chol_status"], percent_of="group", across="stats")
    found = lines(found.stats(categories=FOUR).precision(percent=".2f"))
    assert found["High"] == ["1791", "34.38", "5057", "97.08"]
    assert found["Missing"] == ["152", "2.92", "5209", "100.00"]


def test_the_last_percent_is_not_a_sum_of_rounded_ones():
    data = pd.DataFrame({"g": ["a", "b", "c"]})
    found = ts.summary(data, ["g"]).stats(categories="% / cumulative %")
    assert lines(found)["b"] == ["33.3 / 66.7"]
    assert lines(found)["c"] == ["33.3 / 100"]
    seven = pd.DataFrame({"g": list("abcdefh")})
    found = ts.summary(seven, ["g"], across="stats").stats(categories=FOUR)
    assert [v[3] for k, v in lines(found).items() if k != "g"] == [
        "14.3", "28.6", "42.9", "57.1", "71.4", "85.7", "100",
    ]  # fmt: skip


def test_cumulative_numbers_follow_the_printed_order_in_every_group():
    found = ts.summary(SHOP, ["kind"], by="arm", sort="subjects")
    found = lines(found.stats(categories="n (cumulative n; cumulative %)"))
    # Group B holds c, d, d, d and one without a value
    assert found["b"] == ["3 (3; 60.0)", "0 (0; 0)"]
    assert found["d"] == ["0 (3; 60.0)", "3 (3; 75.0)"]
    assert found["a"] == ["2 (5; 100)", "0 (3; 75.0)"]
    assert found["c"] == ["0 (5; 100)", "1 (4; 100)"]
    assert found["Missing"] == ["0", "1"]


def test_the_precision_of_the_percent_is_that_of_the_cumulative_percent():
    table = ts.summary(SHOP, ["kind"]).stats(categories="% | cumulative %")
    assert lines(table.precision(percent=".0f"))["b"] == ["33 | 56"]
    own = table.precision(percent=".0f", cumulative_percent=".2f")
    assert lines(own)["b"] == ["33 | 55.56"]


def test_levels_that_share_values_count_a_subject_once():
    levels = {"kind": {"a or b": ["a", "b"], "b": "b", "c": "c", "d": "d"}}
    found = ts.summary(SHOP, ["kind"], levels=levels)
    found = found.stats(categories="cumulative n")
    assert [*lines(found).values()][1:5] == [["5"], ["5"], ["6"], ["9"]]


def test_the_numbers_behind_have_the_full_values():
    frame = ts.summary(SHOP, ["kind"]).stats(categories="cumulative %").numbers
    own = frame[frame["statistic"] == "cumulative percent"]
    assert own["value"].tolist() == pytest.approx([200 / 9, 500 / 9, 600 / 9, 100])
    assert own["count"].tolist() == [2, 5, 6, 9]


def test_levels_beside_each_other_add_up_from_left_to_right():
    found = ts.summary(SHOP, ["kind"], across="levels", missing=False)
    found = found.stats(categories="cumulative n")
    assert [*found._board.rows[0].cells.values()] == ["2", "5", "6", "9"]


def test_a_survey_adds_up_weights():
    found = ts.summary(SHOP, ["kind"], weights="id", across="stats", missing=False)
    found = lines(found.stats(categories=FOUR))
    assert found["a"] == ["3", "6.7", "3", "6.7"]
    assert found["d"][2:] == ["45", "100"]


def test_cumulative_numbers_at_each_visit():
    data = pd.DataFrame(
        {
            "id": [1, 2, 3, 4] * 2,
            "week": [1] * 4 + [2] * 4,
            "answer": ["good", "poor", "poor", None, "good", "good", "poor", "poor"],
        }
    )
    found = ts.over_time(data, "answer", time="week", id="id", across="stats")
    rows = found.stats(categories=FOUR)._board.rows
    assert [[*r.cells.values()] for r in rows if r.cells] == [
        ["1", "33.3", "1", "33.3"], ["2", "66.7", "3", "100"],
        ["2", "50.0", "2", "50.0"], ["2", "50.0", "4", "100"],
    ]  # fmt: skip


def test_cumulative_percents_of_a_column_in_a_crosstab():
    table = ts.crosstab(SHOP, rows="start", columns="end", percent_of="end")
    found = lines(table.stats("n (cumulative %)"))
    assert found["H"] == ["2 (50.0)", "2 (50.0)", "0 (0)"]
    assert found["L"] == ["2 (100)", "2 (100)", "0 (0)"]
    assert found["N"] == ["0 (100)", "0 (100)", "2 (100)"]
    with pytest.raises(ts.InputError, match="the same 100% in every line"):
        table = ts.crosstab(SHOP, rows="start", columns="end", percent_of="row")
        _ = table.stats("cumulative %").frame


# ---- events


def test_events_add_up_where_each_subject_is_in_one_line():
    table = ts.counts(
        KINDS, ["grade"], id="id", out_of=SHOP, highest="grade", across="stats",
        levels={"grade": ["low", "high"]},
    )  # fmt: skip
    found = lines(table.stats(FOUR))
    assert found == {
        "low": ["3", "30.0", "3", "30.0"],
        "high": ["2", "20.0", "5", "50.0"],
    }


def test_events_with_a_subject_in_several_lines_do_not_add_up():
    table = ts.counts(KINDS, ["term"], id="id", out_of=SHOP)
    with pytest.raises(ts.InputError, match="can stand in several lines"):
        _ = table.stats("n (cumulative %)").frame


def test_a_subject_with_two_rare_terms_counts_once_in_the_others():
    found = ts.counts(KINDS, ["term"], id="id", out_of=SHOP, at_least=3, others="Other")
    # x: 1, y: 1 and 2, w: 4. Subject 1 has two of them.
    assert lines(found) == {"z": ["3 (30.0)"], "Other": ["3 (30.0)"]}
    assert "Other includes all rows below 3 subjects." in found.notes


# ---- order and rare categories


def test_sort_puts_the_most_frequent_first_and_the_missing_last():
    names = [*lines(ts.summary(SHOP, ["kind"], sort="subjects"))]
    assert names == ["kind, n (%)", "b", "d", "a", "c", "Missing"]
    names = [*lines(ts.summary(SHOP, ["kind"], by="arm", sort="B"))]
    assert names[1:3] == ["d", "c"]
    both = ts.summary(SHOP, ["kind", "end"], sort={"end": "subjects"})
    assert [*lines(both)] == [
        "kind, n (%)", "a", "b", "c", "d", "Missing", "end, n (%)", "H", "L", "N",
    ]  # fmt: skip


def test_at_least_leaves_rare_categories_out_and_says_so():
    found = ts.summary(SHOP, ["kind"], at_least=3)
    assert [*lines(found)] == ["kind, n (%)", "b", "d", "Missing"]
    assert lines(found)["b"] == ["3 (33.3)"]  # of all, also of those not shown
    assert "Rows with at least 3 subjects are shown." in found.notes


def test_others_is_the_last_line_and_the_sum_is_whole():
    found = ts.summary(SHOP, ["kind"], at_least="30%", others="Other", sort="subjects")
    found = found.stats(categories="n (cumulative %)")
    assert lines(found) == {
        "kind, n (cumulative %)": [], "b": ["3 (33.3)"], "d": ["3 (66.7)"],
        "Other": ["3 (100)"], "Missing": ["1"],
    }  # fmt: skip
    assert "Other includes all rows below 30%." in found.notes


def test_a_test_still_sees_the_categories_that_do_not_print():
    whole = ts.summary(SHOP, ["kind"], by="arm").p_values().numbers
    part = ts.summary(SHOP, ["kind"], by="arm", at_least=3).p_values()
    part = part.numbers
    p = [f.loc[f["statistic"] == "p", "value"].tolist() for f in (whole, part)]
    assert p[0] and p[0] == p[1]


def test_many_different_values_fit_if_only_the_frequent_ones_print():
    many = pd.DataFrame({"town": [f"t{i}" for i in range(80)] + ["t1"] * 20})
    with pytest.raises(ts.InputError, match="too many"):
        _ = ts.summary(many, ["town"]).frame
    found = ts.summary(many, ["town"], at_least=5, others="Other")
    assert lines(found) == {
        "town, n (%)": [],
        "t1": ["21 (21.0)"],
        "Other": ["79 (79.0)"],
    }


# ---- sums


def test_the_sum_of_a_column_and_its_share():
    found = ts.summary(SHOP, ["kind"], by="arm", sum_of="cost")
    # a: 10.5 + 0.25, b: 3 + 4 (one without a cost), c: 5, d: 6 + 7 + 8
    assert lines(found) == {
        "kind, sum (% of sum)": [],
        "a": ["10.75 (60.6)", "0"], "b": ["7.00 (39.4)", "0"],
        "c": ["0", "5.00 (19.2)"], "d": ["0", "21.00 (80.8)"], "Missing": ["0", "1"],
    }  # fmt: skip
    assert "Excluded from the sums: 1 row with missing cost." in found.notes
    both = ts.summary(SHOP, ["kind"], sum_of="cost", sort="sum")
    both = both.stats(categories="n; sum").precision({"cost": ".1f"})
    assert [*lines(both).values()][1] == ["3; 21.0"]


def test_a_sum_with_everybody_in_the_group():
    found = ts.summary(SHOP, ["kind"], sum_of="cost", percent_of="group")
    found = lines(found.stats(categories="% of sum"))
    assert found["Missing"] == [f"{900 / 52.75:.1f}"]


def test_nobody_with_an_amount_has_no_sum():
    data = pd.DataFrame({"g": ["a", "b"], "cost": [None, 2.0]})
    assert lines(ts.summary(data, ["g"], sum_of="cost"))["a"] != ["0"]


# ---- missing


def test_the_percent_of_missing_values():
    found = ts.summary(SHOP, ["cost"], by="arm").stats("missing (missing %)")
    assert lines(found) == {"cost, missing (missing %)": ["1 (20.0)", "0 (0)"]}


# ---- messages


@pytest.mark.parametrize(
    ("cell", "say"),
    [
        ("cum n", "'cumulative n'"),
        ("cum_freq", "'cumulative n'"),
        ("running total", "'cumulative n'"),
        ("cum %", "'cumulative %'"),
        ("cumulative", "'cumulative n'"),
        ("sum", "sum_of="),
        ("most frequent", r"ts\.describe\(\)"),
    ],
)
def test_other_words_lead_to_the_right_one(cell: str, say: str):
    with pytest.raises(ts.InputError, match=say):
        _ = ts.summary(SHOP, ["kind"]).stats(categories=cell).frame


@pytest.mark.parametrize(
    ("more", "say"),
    [
        ({"others": "Other"}, "at_least="),
        ({"at_least": 3, "across": "levels"}, "beside each other"),
        ({"sort": "nothing"}, "is not known"),
        ({"sort": {"end": "subjects"}}, "not one of the columns of the table"),
        ({"sort": "subjects", "levels": {"kind": ["a", "b"]}}, "says the order"),
        ({"sum_of": "arm"}, "must hold numbers"),
        ({"sum_of": "cost", "weights": "id"}, "does not work with weights="),
    ],
)
def test_what_cannot_be_done_stops(more: dict[str, Any], say: str):
    with pytest.raises(ts.InputError, match=say):
        _ = ts.summary(SHOP, ["kind"], **more).frame


def test_a_line_alone_has_nothing_above_it():
    flags = {"B": {"kind": "b"}}
    with pytest.raises(ts.InputError, match="is one line alone"):
        _ = ts.summary(SHOP, flags=flags).stats(categories="cumulative %").frame
    both = ts.summary(SHOP, ["kind"], flags=flags).stats(categories=["n", *FOUR[2:]])
    assert lines(both)["B, n"] == ["3"]


def test_a_line_of_100_percent_of_its_own_has_no_cumulative_percent():
    table = ts.summary(SHOP, ["kind"], by="arm", percent_of="row")
    with pytest.raises(ts.InputError, match="the same 100% in every line"):
        _ = table.stats(categories="cumulative %").frame


def test_the_note_of_at_least_names_no_group_if_there_is_none():
    people = pd.DataFrame({"reason": ["a"] * 6 + ["b"] * 3 + ["c"]})
    shown = ts.summary(people, ["reason"], at_least="20%")
    assert "Rows with at least 20% are shown." in shown.notes
    joined = ts.summary(people, ["reason"], at_least="20%", others="Other")
    assert "Other includes all rows below 20%." in joined.notes
