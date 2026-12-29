"""``highest=`` with levels in columns, and with levels that are not listed.

Every number is counted again with pandas.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

import tabular_summary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(1, 9),
        "arm": ["A"] * 4 + ["B"] * 4,
        "days": [100, 200, 300, 410, 100, 200, 300, 365],
    }
)
EVENTS = pd.DataFrame(
    {
        "id": [1, 1, 2, 3, 5, 5, 6, 7, 7],
        "body": ["Skin"] * 3 + ["Liver", "Skin", "Liver"] + ["Skin"] * 3,
        "term": ["Rash", "Rash", "Itch", "Pain", "Rash", "Pain"] + ["Itch"] * 3,
        "grade": [1, 3, 2, 2, 1, 1, 3, 2, 3],
    }
)  # fmt: skip
EVENTS["word"] = EVENTS["grade"].map({1: "mild", 2: "moderate", 3: "severe"})
ALL = EVENTS.merge(PEOPLE)
WORDS = ["mild", "moderate", "severe"]
STUDY = ts.subject_data(PEOPLE, id="id", by="arm")


def worst(rows: pd.DataFrame, arm: str, grade: int) -> int:
    own = rows[rows["arm"] == arm].groupby("id")["grade"].max()
    return int((own == grade).sum())


def n_percent(n: int, of: int = 4) -> str:
    return "0" if n == 0 else f"{n} ({100 * n / of:.1f})"


def test_a_top_row_has_0_and_no_empty_cell() -> None:
    table = STUDY.counts(
        EVENTS, ["term", "word"], within="body", top_rows={"Any": "any"},
        highest="word", across="levels", levels={"word": WORDS},
    )  # fmt: skip
    for body, rows in ALL.groupby("body"):
        for arm in "AB":
            for grade, word in enumerate(WORDS, 1):
                cell = table.cell(f"{body} > Any", f"{arm} | {word}")
                assert cell == n_percent(worst(rows, arm, grade))


@pytest.mark.parametrize("which", ["highest", "lowest"])
def test_several_statistics_with_the_levels_in_columns(which: str) -> None:
    """The second one was lost without a word."""
    table = STUDY.counts(
        EVENTS, ["term", "grade"], across="levels", time_at_risk="days",
        time_unit="days", **{which: "grade"},
    ).stats(categories=["n (%)", "Rate: {event rate:.2f}"])  # fmt: skip
    itch = ALL[ALL["term"] == "Itch"]
    best = itch.groupby("id")["grade"].agg("max" if which == "highest" else "min")
    rows = itch[itch["grade"] == itch["id"].map(best)]
    for arm in "AB":
        years = PEOPLE.loc[PEOPLE["arm"] == arm, "days"].sum() / 365.25
        for grade in (1, 2, 3):
            events = int(((rows["arm"] == arm) & (rows["grade"] == grade)).sum())
            cell = table.cell("Itch > Rate", f"{arm} | {grade}")
            assert cell == f"{100 * events / years:.2f}"


def test_levels_and_statistics_both_in_columns() -> None:
    table = STUDY.counts(
        EVENTS, {"term": "Term", "word": "Grade"}, highest="word",
        across=["levels", "stats"], levels={"word": WORDS}, top_rows={"Any": "any"},
        time_at_risk="days", time_unit="days",
    ).stats(categories=["n (%)", "Rate: {event rate:.2f}"])  # fmt: skip
    labels = [c.label for c in table._board.columns]
    assert labels == ["n (%)", "Rate"] * 6
    spanners = [c.spanners for c in table._board.columns]
    assert spanners[2] == ("A\nN = 4", "moderate")
    for arm in "AB":
        years = PEOPLE.loc[PEOPLE["arm"] == arm, "days"].sum() / 365.25
        for grade, word in enumerate(WORDS, 1):
            assert table.cell("Any", f"{arm} | {word} | n (%)") == n_percent(
                worst(ALL, arm, grade)
            )
            top = ALL.groupby("id")["grade"].transform("max")
            rows = ALL[(ALL["grade"] == top) & (ALL["arm"] == arm)]
            events = int((rows["grade"] == grade).sum())
            cell = table.cell("Any", f"{arm} | {word} | Rate")
            assert cell == f"{100 * events / years:.2f}"


def test_levels_and_statistics_without_highest() -> None:
    table = STUDY.counts(EVENTS, ["term", "word"], across=["levels", "stats"])
    table = table.stats(categories=["n", "events"])
    rows = ALL[(ALL["term"] == "Rash") & (ALL["arm"] == "A")]
    assert table.cell("Rash", "A | severe | Events") == str(
        int((rows["grade"] == 3).sum())
    )


@pytest.mark.parametrize("across", [["stats", "levels"], ["levels", "rows"], []])
def test_other_lists_in_across_say_what_to_write(across: Any) -> None:
    with pytest.raises(ts.InputError, match=r'across=\["levels", "stats"\]'):
        STUDY.counts(EVENTS, ["term", "word"], across=across)


# ---- levels that are not listed


def test_a_worse_value_that_is_not_listed_hides_the_subject() -> None:
    """Grade 3 is not listed. Its subjects were shown at grade 1 or 2."""
    table = STUDY.counts(
        EVENTS, ["term", "grade"], highest="grade", levels={"grade": [1, 2]},
        top_rows={"Any": "any"},
    )  # fmt: skip
    for arm in "AB":
        for grade in (1, 2):
            want = n_percent(worst(ALL, arm, grade))
            assert table.cell(f"Any > {grade}", arm) == want
        itch = ALL[ALL["term"] == "Itch"]
        assert table.cell("Itch > 2", arm) == n_percent(worst(itch, arm, 2))
    assert (
        "Not shown: 3 rows with another value of grade (3). A subject whose highest "
        "value is one of them is not shown at a lower one." in table.notes
    )


def test_the_same_for_flags_and_for_an_order_that_the_data_know() -> None:
    flags = {word: {"word": word} for word in ("mild", "moderate")}
    data = EVENTS.assign(wordN=EVENTS["grade"])
    table = STUDY.counts(
        data, flags=flags, highest="word", levels={"word": ["mild", "moderate"]}
    )
    for arm in "AB":
        for grade, word in enumerate(("mild", "moderate"), 1):
            assert table.cell(word, arm) == n_percent(worst(ALL, arm, grade))


def test_a_text_without_a_place_in_the_order_stops() -> None:
    with pytest.raises(ts.InputError) as error:
        STUDY.counts(
            EVENTS,
            ["term", "word"],
            highest="word",
            levels={"word": ["mild", "severe"]},
        )
    said = str(error.value)
    assert "'moderate'" in said
    assert "where={'word': '!=moderate'}" in said
    assert "2 subjects" not in said  # subject 7 has moderate and severe, no other
    assert "1 subject" in said


def test_a_value_that_hides_nothing_does_not_stop() -> None:
    """Subject 3 has only the value that is not listed."""
    liver = EVENTS[EVENTS["id"].isin([2, 3])]
    table = STUDY.counts(
        liver.assign(word=["mild", "unknown"]), "word", highest="word",
        levels={"word": ["mild", "severe"]},
    )  # fmt: skip
    assert table.cell("mild", "A") == "1 (25.0)"


def test_crosstab_does_not_show_a_lower_value_either() -> None:
    table = ts.crosstab(
        EVENTS, rows="body", columns="grade", id="id", highest="grade",
        levels={"grade": [1, 2]}, where={"body": "Skin"}, missing=False,
    )  # fmt: skip
    skin = ALL[ALL["body"] == "Skin"].groupby("id")["grade"].max()
    assert table.cell("Skin", "All | 1").startswith(str(int((skin == 1).sum())))
    assert table.cell("Skin", "All | 2").startswith(str(int((skin == 2).sum())))


# ---- the depth of the rows


def test_the_grades_stand_at_one_depth_in_all_blocks() -> None:
    table = STUDY.counts(
        EVENTS, {"body": "Class", "term": "Term", "word": "Grade"}, highest="word",
        levels={"word": WORDS}, top_rows={"Any": "any"},
    )  # fmt: skip
    depth = {
        (row.label in WORDS, row.indent)
        for row in table._board.rows
        if row.label in WORDS
    }
    assert depth == {(True, 2)}
    assert table.cell("Any > severe", "A") == n_percent(worst(ALL, "A", 3))
    liver = ALL[ALL["body"] == "Liver"]
    assert table.cell("Liver > moderate", "A") == n_percent(worst(liver, "A", 2))
