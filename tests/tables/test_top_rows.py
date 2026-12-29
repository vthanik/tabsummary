"""``top_rows=`` of ``ts.counts``: lines with one number for a group."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from reference import text

import tabular_summary as ts

LAB = pd.DataFrame(
    [(1, "K", 1), (1, "K", 3), (1, "Na", 0), (2, "K", 0), (3, "K", 2), (3, "Na", 1),
     (4, "Na", 0)],
    columns=["id", "test", "grade"],
)  # fmt: skip
TESTED = pd.DataFrame({"id": [1, 2, 3, 4, 5], "arm": list("AABBB")})


def graded(*columns: str, **more: Any) -> ts.Result:
    said = {"id": "id", "out_of": TESTED, "by": "arm", "top_rows": {"N": "n"}} | more
    return ts.counts(LAB, [*columns], **said)


def test_n_as_a_top_row_is_only_the_number() -> None:
    levels = {"grade": {"Any grade": ">0", "Grade 3-4": [3, 4]}}
    table = graded(
        "grade", highest="grade", within="test", percent_of="test", levels=levels
    )
    n = LAB.merge(TESTED).groupby(["test", "arm"])["id"].nunique()
    assert text(table) == [
        ["K", "", ""],
        ["  N", str(n["K", "A"]), str(n["K", "B"])],
        ["  Any grade", "1 (50.0)", "1 (100)"],
        ["  Grade 3-4", "1 (50.0)", "0"],
        ["Na", "", ""],
        ["  N", str(n["Na", "A"]), str(n["Na", "B"])],
        ["  Any grade", "0", "1 (50.0)"],
        ["  Grade 3-4", "0", "0"],  # nobody has it, and levels= asks for it
    ]
    assert table.rows_behind("K > N", "A")["id"].tolist() == [1, 1, 2]
    numbers = [x for x in table._board.numbers if "K" in x["within"]][:2]
    assert [(x["statistic"], x["value"]) for x in numbers] == [("n", 2), ("n", 1)]


def test_n_has_no_other_statistics_and_no_comparison() -> None:
    table = graded("test", "grade", highest="grade").stats(["n (%)", "events"])
    assert text(table)[:2] == [["N", "2", "2"], ["K", "2 (100)", "1 (33.3)"]]
    beside = graded("test", across="stats").stats(["events", "n", "%"])
    assert text(beside)[0] == ["N", "", "2", "", "", "2", ""]
    other = graded("test", across="stats").stats(["%", "n (%)"])
    assert text(other)[0] == ["N", "", "2", "", "2"]
    compared = graded("test").compare("B")
    assert text(compared)[0] == ["N", "2", "2", ""]
    with pytest.raises(ts.InputError, match="'n' is one number for a group"):
        graded("test", "grade", highest="grade", across="levels")
    # where= changes it, and somebody without a value has a row all the same
    assert text(graded("test", where={"grade": ">0"}))[0] == ["N", "1", "1"]


SITES = TESTED.assign(site=["701", "701", "702", "703", None], country="US")
LAST = LAB.assign(site=[1, 1, 2, 2, 3, 3, 3])


def test_the_number_of_distinct_values() -> None:
    top = {"Sites": {"site": "distinct"}, "Countries": {"country": "distinct"}}
    table = ts.counts(SITES, "site", id="id", by="arm", missing=False, top_rows=top)
    wanted = SITES.groupby("arm")["site"].nunique()  # an empty value is no site
    assert text(table)[:3] == [
        ["Sites", str(wanted["A"]), str(wanted["B"])],
        ["Countries", "1", "1"],
        ["701", "2 (100)", "0"],
    ]
    first = table._board.numbers[0]
    assert (first["statistic"], first["value"]) == ("distinct", 1)
    # with total=, a value of two groups counts once
    everybody = ts.counts(
        SITES.assign(site=list("xyxyx")), "country", id="id", by="arm", total="All",
        top_rows={"Sites": {"site": "distinct"}},
    )  # fmt: skip
    assert text(everybody)[0] == ["Sites", "2", "2", "2"]


def test_distinct_values_of_the_events_and_of_the_people() -> None:
    top: Any = {"Sites": {"site": "distinct"}}
    # The data come first, then the table of the subjects
    data = {"id": "id", "by": "arm", "top_rows": top}
    of_events = ts.counts(LAST, "test", out_of=SITES, **data)
    assert text(of_events)[0] == ["Sites", "2", "1"]
    blocks = ts.counts(LAST, "grade", out_of=SITES, within="test", **data)
    assert [r[1:] for r in text(blocks) if r[0] == "  Sites"] == [
        ["2", "1"],
        ["1", "1"],
    ]
    few = ts.counts(LAST, "test", out_of=SITES, where={"grade": ">2"}, **data)
    assert text(few)[0] == ["Sites", "1", "0"]
    of_people = ts.counts(LAB, "test", out_of=SITES, **data)
    assert text(of_people)[0] == ["Sites", "1", "2"]
    beside = ts.counts(LAST, "test", out_of=SITES, across="stats", **data)
    assert text(beside.stats(["n", "%"]))[0] == ["Sites", "2", "", "1", ""]


@pytest.mark.parametrize(
    ("what", "say"),
    [
        (
            "distinct",
            r'which column.*\{"Countries": \{"country": "distinct"\}\}',
        ),
        ({"grade": "n"}, "'distinct', not 'n'"),
        ({"grade": "distinct", "test": "distinct"}, "one column"),
        ({"grad": "distinct"}, "Did you mean 'grade'"),
        ("number", "'any', 'overall', 'events', 'none', 'n'"),
    ],
)
def test_a_top_row_that_does_not_work(what: Any, say: str) -> None:
    with pytest.raises(ts.InputError, match=say):
        graded("test", top_rows={"Line": what})


def test_distinct_values_have_no_place_beside_levels() -> None:
    with pytest.raises(ts.InputError, match="'distinct' is one number for a group"):
        graded(
            "test", "grade", highest="grade", across="levels",
            top_rows={"Grades": {"grade": "distinct"}},
        )  # fmt: skip
