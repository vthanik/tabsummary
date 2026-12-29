"""``within=``: which rows and which subjects stand in a block."""

from __future__ import annotations

import pandas as pd
import pytest

import tabular_summary as ts

LONG = pd.DataFrame(
    {
        "who": [1, 1, 2, 2, 3, 3],
        "arm": list("AAAABB"),
        "test": ["K", "ALT"] * 3,
        "x": [1.0, 10.0, 3.0, 30.0, 5.0, 50.0],
        "sex": list("FFMMFF"),
    }
)


@pytest.mark.parametrize(("test", "want"), [("K", "2.0"), ("ALT", "20.0")])
def test_a_block_holds_only_its_own_rows(test: str, want: str) -> None:
    """One table without ``out_of=``: a test is no property of the subject."""
    result = ts.over_time(
        LONG.assign(week=0), "x", time="week", within="test", id="who", by="arm"
    )
    assert result.stats("mean").precision(".1f").cell(f"{test} > 0", "A") == want


def test_a_property_of_the_subject_still_decides_who_is_in_the_block() -> None:
    result = ts.counts(
        LONG,
        "test",
        within="sex",
        id="who",
        by="arm",
        out_of=LONG.drop_duplicates("who"),
    )
    assert result.cell("F > K", "A") == "1 (100)"


def test_a_block_prints_only_the_levels_that_it_has() -> None:
    """One table without ``out_of=``: a test is no property of the subject."""
    words = LONG.assign(word=["low", "yes"] * 3)
    result = ts.summary(words, "word", within="test", id="who", by="arm")
    labels = [row.label for row in result._board.rows if row.label in ("low", "yes")]
    assert labels == ["yes", "low"]  # ALT, then K
