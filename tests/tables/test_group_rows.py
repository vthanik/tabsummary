"""``.headings(groups="rows")``: one row for each group. Same cells, other places."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

import tabular_summary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(12),
        "arm": ["A"] * 4 + ["B"] * 5 + ["C"] * 3,
        "sex": list("FMFMFMFMFMFM"),
        "age": [31, 42, 53, 60, 25, 36, 47, 58, 49, 40, 51, 67],
        "kg": [61, 75, 58, 80, 66, 71, 59, 90, 62, 77, 64, 85],
    }
)
EVENTS = pd.DataFrame({"id": [0, 4, 5, 6, 9, 9], "bad": list("NYNYNY")})
SAFETY = ts.subject_data(PEOPLE, id="id", by="arm")
ARMS = ("A", "B", "C")
SIZE = {"A": 4, "B": 5, "C": 3}


def counts(**more: Any) -> ts.Result:
    flags = {"Any": {}, "Bad": {"bad": "Y"}}
    return SAFETY.counts(EVENTS, flags=flags, across="stats", **more)


def test_every_cell_moves_to_the_row_of_its_group() -> None:
    wide = counts().stats(categories=["N", "n (%)"]).compare("A").p_values("fisher")
    long = wide.headings("row", groups="rows")
    for event in ("Any", "Bad"):
        for arm in ARMS:
            row = f"{event} > {arm}"
            for shown in ("N", "n (%)"):
                assert long.cell(row, shown) == wide.cell(event, f"{arm} | {shown}")
        for arm in ("B", "C"):
            row = f"{event} > {arm}"
            effect = "Difference from A (95% CI)"
            assert long.cell(row, effect) == wide.cell(event, f"{arm} minus A")
            assert long.cell(row, "p") == wide.cell(event, f"p, {arm} and A")
        assert "p" not in long._board.rows[1].cells, "A is not compared with itself"
    assert long.cell("Any > A", "N") == "4"
    assert "N = 4" not in str(long), "N has its own column"
    assert long._board.short["N"] == "number of subjects in the group"
    assert long.cell("Any > B", "n (%)") == "3 (60.0)"
    pd.testing.assert_frame_equal(long.numbers, wide.numbers)


def test_the_columns_and_their_names() -> None:
    table = counts().stats(categories="n (%)").compare("A").headings(groups="rows")
    frame = table.frame
    assert [*frame.columns] == [
        "label_1", "label_2", "n (%)", "Difference from A (95% CI)",
    ]  # fmt: skip
    assert [*frame["label_1"]] == ["Any", "", "", "Bad", "", ""]
    assert [*frame["label_2"]] == [f"{a} (N = {n})" for a, n in SIZE.items()] * 2
    named = table.headings(groups="rows", names=["Event", "Arm"])
    assert any(x.startswith("Event  Arm") for x in str(named).splitlines())


def test_a_ratio_and_all_pairs() -> None:
    table = counts().stats(categories="n (%)")
    ratio = table.compare("A", "risk ratio").headings(groups="rows").frame
    assert "Risk ratio to A" in ratio.columns
    pairs = table.compare("all pairs").headings("row", groups="rows")
    wide = table.compare("all pairs")
    assert pairs.cell("Any > C", "Difference from B (95% CI)") == wide.cell(
        "Any", "C minus B"
    )
    assert "Difference from B (95% CI)" not in pairs._board.rows[2].cells


def test_a_p_value_for_all_groups_stands_once() -> None:
    table = SAFETY.summary(["age", "sex"], across="stats").stats(["n", "mean (sd)"])
    long = table.p_values().headings("row", groups="rows")
    wide = table.p_values()
    assert long.cell("age > A", "p") == wide.cell("age", "p")
    assert "p" not in long._board.rows[2].cells
    assert long.cell("sex", "p") == wide.cell("sex", "p")  # above its categories
    assert long.cell("sex > F > B", "n (%)") == wide.cell("sex > F", "B | n (%)")


def test_a_block_has_its_own_sizes() -> None:
    asked = SAFETY.summary(["age", "kg"], within="sex", across="stats")
    table = asked.stats(["n", "mean"]).headings("repeat", groups="rows")
    women = PEOPLE[PEOPLE["sex"] == "F"].groupby("arm").size()
    rows = [*table.frame["label_3"]]
    assert rows[:6] == [f"{a} (N = {women[a]})" for a in ARMS] * 2
    assert rows[6] == "A (N = 2)"


def test_an_adjusted_mean_is_a_column() -> None:
    def of(across: Any) -> ts.Result:
        asked = SAFETY.summary("age", across=across).stats(["n", "mean"])
        shown = ["adjusted mean (se)", "difference (ci)"]
        return asked.compare("A", shown, adjust=["kg"])

    usual, wide = of(None), of("stats")
    long = wide.headings("row", groups="rows")
    shown = [c.label for c in wide._board.columns][:4]
    assert shown == ["n", "Mean", "Adjusted mean (SE)", "n"]
    for arm in ARMS:
        value = usual.cell("Adjusted mean (SE)", arm)
        assert "(" in value
        assert wide.cell("age", f"{arm} | Adjusted mean (SE)") == value
        assert long.cell(f"age > {arm}", "Adjusted mean (SE)") == value
    assert long.cell("age > B", "Difference from A (95% CI)") == usual.cell(
        "Adjusted mean (SE)", "B minus A, difference"
    )


def test_the_rows_behind_a_cell() -> None:
    table = counts().stats(categories="n (%)").headings("row", groups="rows")
    assert [*table.rows_behind("Any > C", "n (%)")["id"]] == [9, 9]


def test_a_combined_table() -> None:
    one = counts().stats(categories="n (%)").compare("A")
    both = ts.combine({"One": one, "Two": one}).headings("row", groups="rows")
    assert both.cell("Two > Bad > B", "n (%)") == one.cell("Bad", "B | n (%)")


def test_it_needs_statistics_in_columns() -> None:
    with pytest.raises(ts.InputError, match='needs across="stats" in the call'):
        SAFETY.summary("age").headings(groups="rows")
    alone = ts.summary(PEOPLE, "age", id="id", across="stats")
    with pytest.raises(ts.InputError, match="needs by= and across="):
        alone.headings(groups="rows")
    with pytest.raises(ts.InputError, match="groups"):
        counts().headings(groups="row")  # type: ignore[arg-type]
    # As a step of all tables it changes those that it fits.
    every = SAFETY.headings("row", groups="rows")
    assert every.summary("age").cell("Median", "A") == "47.5"
    assert "age > A" not in str(every.summary("age"))
