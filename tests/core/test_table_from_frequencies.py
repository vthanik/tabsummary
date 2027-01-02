"""Frequencies: cumulative numbers, the order of the classes, and limits.

The numbers of ``chol_status`` are those of PROC FREQ in SAS 9.4 for the data set
``sashelp.heart``, typed from its output. The others are counted by hand or by pandas.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
import pytest
from table_data import only_page, row, stops

import tabsummary as ts

FOUR = ["n", "%", "cumulative n", "cumulative %"]
HEART = pd.DataFrame(
    {
        "chol_status": ["Borderline"] * 1861
        + ["Desirable"] * 1405
        + ["High"] * 1791
        + [None] * 152
    }
)


def frequencies(data: Any, **words: Any) -> Any:
    table = ts.table(data, one_row_per_subject=True, stats_in_columns=True, **words)
    table = table.add_count("chol_status", stats=FOUR)
    return only_page(table.precision(percent=".2f", cumulative_percent=".2f"))


@pytest.mark.parametrize("make", [pd.DataFrame, pl.from_pandas])
def test_the_four_columns_of_proc_freq(make: Any) -> None:
    page = frequencies(make(HEART), denominator="with_value")
    assert row(page, "Borderline") == ["1861", "36.80", "1861", "36.80"]
    assert row(page, "Desirable") == ["1405", "27.78", "3266", "64.58"]
    assert row(page, "High") == ["1791", "35.42", "5057", "100.00"]


def test_proc_freq_with_missing_counts_the_empty_values_in() -> None:
    """SAS prints the missing values first, so the table names them first too."""
    names = {"Missing": None} | {x: x for x in ("Borderline", "Desirable", "High")}
    page = frequencies(HEART, levels={"chol_status": names})
    assert row(page, "Missing") == ["152", "2.92", "152", "2.92"]
    assert row(page, "Borderline") == ["1861", "35.73", "2013", "38.64"]
    assert row(page, "Desirable") == ["1405", "26.97", "3418", "65.62"]
    assert row(page, "High") == ["1791", "34.38", "5209", "100.00"]


def test_the_last_percent_is_not_a_sum_of_rounded_ones() -> None:
    data = pd.DataFrame({"g": list("abcdefh")})
    page = only_page(
        ts.table(data, one_row_per_subject=True).add_count("g", stats="cumulative %")
    )
    assert [text for _, (text,) in page.rows] == [
        "14.3", "28.6", "42.9", "57.1", "71.4", "85.7", "100",
    ]  # fmt: skip


def test_the_numbers_behind_have_the_full_values() -> None:
    data = pd.DataFrame({"kind": [*"aabbbcddd", None]})
    table = ts.table(data, one_row_per_subject=True, denominator="with_value")
    found = table.add_count("kind", stats="cumulative %").numbers
    found = found[found["statistic"] == "cumulative percent"]
    assert found["value"].tolist() == pytest.approx([200 / 9, 500 / 9, 600 / 9, 100])
    assert found["count"].tolist() == [2, 5, 6, 9]


def test_cumulative_numbers_at_each_visit() -> None:
    data = pd.DataFrame(
        {
            "id": [1, 2, 3, 4] * 2,
            "week": [1] * 4 + [2] * 4,
            "answer": ["good", "poor", "poor", None, "good", "good", "poor", "poor"],
        }
    )
    table = ts.table(data, id="id", row_groups="week", stats_in_columns=True,
                     denominator="with_value")  # fmt: skip
    page = only_page(table.add_count("answer", stats=FOUR))
    assert [cells for _, cells in page.rows if any(cells)] == [
        ["1", "33.3", "1", "33.3"], ["2", "66.7", "3", "100"],
        ["2", "50.0", "2", "50.0"], ["2", "50.0", "4", "100"],
    ]  # fmt: skip


# ---- a wide class beside the narrow ones

CHANGE = {"Up to 30": "<=30", "Above 30, up to 60": ">30, <=60", "Above 60": ">60"}
WIDE = {"Any": ">-999"}


@pytest.mark.parametrize("word", ["highest", "lowest"])
@pytest.mark.parametrize("levels", [WIDE | CHANGE, CHANGE | WIDE, CHANGE], ids=len)
def test_a_wide_class_does_not_change_who_is_the_highest(
    levels: Any, word: str
) -> None:
    """Any order of the classes, and a file that is not in the order of the numbers."""
    change = [40, -5, 70, 12, 33, -20, 61, 5, 31, -7, 65, 2]
    events = pd.DataFrame({"id": [1, 1, 1, 2, 2, 2, 3, 3, 4, 4, 5, 5], "c": change})
    people = pd.DataFrame({"id": [*range(1, 7)], "arm": [*"AAABBB"]})
    study = ts.subject_data(people, id="id", by="arm")
    table = study.table(events, per_subject={"c": word}, levels={"c": levels})
    page = only_page(table.add_count("c", stats="n"))
    one = events.groupby("id")["c"].agg({"highest": "max", "lowest": "min"}[word])
    arm = people.set_index("id")["arm"]
    for place, name in enumerate("AB"):
        own = one[one.index.map(arm) == name]
        want = {
            "Any": len(own),
            "Up to 30": (own <= 30).sum(),
            "Above 30, up to 60": ((own > 30) & (own <= 60)).sum(),
            "Above 60": (own > 60).sum(),
        }
        for text in levels:
            assert row(page, text)[place] == str(want[text]), text


def test_a_category_without_an_order_has_no_highest() -> None:
    """Numbers beside the text that do not fit give no order either."""
    people = ts.subject_data(pd.DataFrame({"id": [1, 2, 3]}), id="id")
    events = pd.DataFrame({"id": [1, 1, 2, 3], "sev": ["LOW", "HIGH", "MEDIUM", "LOW"]})
    for data in (
        events.assign(sev=events["sev"].astype("category")),
        events.assign(sevN=[1, 3, None, 1]),
        events.assign(sevN=[1, 3, 2, 2]),
    ):
        said = {"per_subject": {"sev": "highest"}}
        stops(
            lambda data=data, said=said: people.table(data, **said).add_count("sev"),
            "in your order, the lowest first",
        )


@pytest.mark.parametrize("categories", [None, ["Week 12", "Week 24", "Week 4"]])
def test_weeks_of_a_category_go_by_their_number(categories: Any) -> None:
    """A week that nobody has stays, if the category knows it."""
    weeks = pd.Series(["Week 12", "Week 4", "Week 12"])
    data = pd.DataFrame({"week": pd.Categorical(weeks, categories)})
    page = only_page(
        ts.table(data, one_row_per_subject=True).add_count("week", stats="n")
    )
    want = [("Week 4", "1"), ("Week 12", "2")] + [("Week 24", "0")] * bool(categories)
    assert [(text.strip(), n) for text, (n,) in page.rows] == want


# ---- limits

ENDS = pd.DataFrame(
    {
        "id": range(10),
        "arm": ["A", "B"] * 5,
        "end": ["Finished"] * 5 + ["Stopped"] * 4 + ["Lost"],
        "why": [None] * 5 + ["Moved", "Moved", "Moved", "Died", None],
    }
)


@pytest.mark.parametrize(
    ("limit", "want"),
    [
        (2, ["Finished 3 2", "Stopped 2 2", "Moved 1 2"]),
        ("40%", ["Finished 3 2", "Stopped 2 2", "Moved 1 2"]),
        (3, ["Finished 3 2"]),
    ],
)
def test_a_row_with_nothing_below_it_does_not_disappear(limit: Any, want: Any) -> None:
    """Who finished has no reason, so "Finished" has no rows below it."""
    table = ts.table(ENDS, id="id", columns="arm")
    table = table.add_count("why", inside="end", stats="n", at_least=limit)
    shown = [" ".join([text.strip(), *cells]) for text, cells in only_page(table).rows]
    assert [line for line in shown if line.strip()] == want


def test_a_row_whose_named_rows_are_all_empty_does_not_disappear() -> None:
    data = pd.DataFrame(
        {"id": range(5), "in": list("NNYYY"), "end": [None, None, "a", "a", "b"]}
    )
    table = ts.table(data, id="id", levels={"end": ["a", "b"]})
    page = only_page(table.add_count("end", inside="in", stats="n", at_least=2))
    shown = [(text.strip(), *cells) for text, cells in page.rows if cells[0].strip()]
    assert shown == [("N", "2"), ("Y", "3"), ("a", "2")]


# ---- a class of several values is 100 % as a whole


@pytest.mark.parametrize("place", ["row_groups", "inside"])
def test_a_joined_class_is_100_percent_as_a_whole(place: str) -> None:
    """2 of 10 was 40.0 once: the 100 % held only the values of the counted rows."""
    shift = pd.DataFrame(
        {"id": range(1, 11), "base": ["G0"] * 5 + ["G1"] * 5,
         "to": ["G1"] * 2 + ["G0"] * 8}
    )  # fmt: skip
    said = {
        "denominator_by": "base",
        "count_stats": "n/N (%)",
        "levels": {"base": {"Any": ["G0", "G1"], "G0": "G0"}},
    }
    if place == "row_groups":
        table = ts.table(shift, id="id", row_groups="base", **said).add_count("to")
    else:
        table = ts.table(shift, id="id", **said).add_count("to", inside="base")
    shown = [cells[0] for text, cells in only_page(table).rows if text.strip() == "G1"]
    assert shown == ["2/10 (20.0)", "2/5 (40.0)"]


# ---- two rules for numbers

TEMPERATURE = pd.DataFrame({"id": [1, 2, 3], "temp": [38.5, 39.5, 41.0]})
BOTH = [">=39", "<=40"]


@pytest.mark.parametrize("where", ["a row", "levels"])
def test_two_rules_that_hold_every_number_warn(where: str) -> None:
    """The list means one rule or the other: 3 of 3, and not the 1 between them."""
    with pytest.warns(ts.SummaryWarning, match=">=39, <=40") as said:
        if where == "a row":
            table = ts.table(TEMPERATURE, id="id")
            table = table.add_count(rows={"39 to 40": {"temp": BOTH}})
        else:
            levels = {"temp": {"39 to 40": BOTH}}
            table = ts.table(TEMPERATURE, id="id", levels=levels).add_count("temp")
        only_page(table)
    assert len(said) == 1  # not again when it prints


def test_two_rules_with_a_gap_are_one_class() -> None:
    table = ts.table(TEMPERATURE, id="id")
    table = table.add_count(rows={"Outside": {"temp": ["<39", ">40"]}}, stats="n")
    assert row(only_page(table), "Outside") == ["2"]
