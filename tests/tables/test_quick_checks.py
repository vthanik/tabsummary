"""The cells of a cross table, as numbers and in the print.

The expected numbers are counted by hand from the small table below, or by pandas.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from reference import HOME, expected, same

import tabsummary as ts

# sex by arm: F 3 A, 1 B; M 2 A, 2 B; one F without an arm, one B without a sex
SMALL = pd.DataFrame(
    {
        "sex": [*"FFFFMMMM", "F", None],
        "arm": [*"AAABAABB", None, "B"],
        "age": [50, 50, 61, 70, 50, 61, 61, 70, 80, 80],
    }
)


ADSL = pd.read_csv("docs/examples/data/adsl.csv")


def lines(frame: Any, *columns: str) -> list[tuple[Any, ...]]:
    """The rows as a list. An empty cell is ``None``."""
    frame = frame if isinstance(frame, pd.DataFrame) else frame.to_pandas()
    own = frame[[*columns]] if columns else frame
    return [
        tuple(None if pd.isna(v) else v for v in row)
        for row in own.astype(object).itertuples(index=False)
    ]


# ---- the data frames


def test_cells_hold_the_count_and_the_percents():
    found = ts.crosstab(SMALL, "sex", "arm", missing=False).tables["cells"]
    assert [*found.columns] == [
        "sex", "arm", "n", "expected", "percent", "row_percent", "column_percent",
    ]  # fmt: skip
    assert lines(found, "sex", "arm", "n", "row_percent") == [
        ("F", "A", 3, 75), ("F", "B", 1, 25), ("M", "A", 2, 50), ("M", "B", 2, 50),
    ]  # fmt: skip
    assert found["column_percent"].tolist() == [
        pytest.approx(x) for x in (60, 100 / 3, 40, 200 / 3)
    ]


def test_the_sums_are_rows_without_a_category():
    """As in the data set CrossTabFreqs: no percent of the row or column there."""
    found = ts.crosstab(SMALL, "sex", "arm", percent_of="known", missing=False,
                        total=True)  # fmt: skip
    names = ("sex", "arm", "n", "expected", "percent", "row_percent")
    assert lines(found.tables["cells"], *names) == [
        ("F", "A", 3, 2.5, 37.5, 75), ("F", "B", 1, 1.5, 12.5, 25),
        ("F", None, 4, None, 50, None),
        ("M", "A", 2, 2.5, 25, 50), ("M", "B", 2, 1.5, 25, 50),
        ("M", None, 4, None, 50, None),
        (None, "A", 5, None, 62.5, None), (None, "B", 3, None, 37.5, None),
        (None, None, 8, None, 100, None),
    ]  # fmt: skip
    cells = found.tables["cells"]
    sums = cells[cells["sex"].isna() | cells["arm"].isna()]
    assert sums["column_percent"].isna().all()
    assert "expected" not in str(found)


def test_the_sums_and_expected_counts_are_those_that_sas_printed():
    eyes = pd.read_csv(HOME / "sas/examples/freq_eyes_hair/data.csv")
    eyes = eyes.loc[eyes.index.repeat(eyes["count"])]
    found = ts.crosstab(eyes, "eyes", "hair", total=True).tables["cells"]
    want = expected("fuller", "eyes hair")
    seen = 0
    for eye, hair, n, count, percent in lines(
        found, "eyes", "hair", "n", "expected", "percent"
    ):
        if eye and hair:
            same(count, want[f"{eye} {hair}"], f"{eye} {hair}")
        elif eye or hair:
            same(n, want[f"total {eye or hair}"], f"total {eye or hair}")
            same(percent, want[f"percent {eye or hair}"], f"percent {eye or hair}")
        else:
            assert (n, percent) == (762, 100)
        seen += 1
    assert seen == 4 * 6


def test_the_sums_belong_to_their_group_and_block():
    data = pd.concat(
        [SMALL.dropna().assign(g="x", w=1), SMALL.dropna()[:5].assign(g="y", w=2)]
    )
    found = ts.crosstab(data, "sex", "arm", by="g", within="w", total="All").tables[
        "cells"
    ]
    grand = found[found["sex"].isna() & found["arm"].isna()]
    assert lines(grand, "w", "group", "n") == [
        ("1", "x", 8), ("1", "y", 0), ("2", "x", 0), ("2", "y", 5),
    ]  # fmt: skip
    # Nobody in the group: there is nothing to expect
    empty = found[(found["w"] == "1") & (found["group"] == "y")]
    assert empty["expected"].isna().all()


def test_missing_is_a_category_and_not_a_sum():
    found = ts.crosstab(SMALL, "sex", "arm", total=True).tables["cells"]
    assert ("F", "Missing", 1) in lines(found, "sex", "arm", "n")
    assert lines(found, "sex", "arm", "n")[-1] == (None, None, 10)


def test_cells_are_those_of_pandas():
    race, arm = ADSL["RACE"], ADSL["TRT01A"]
    made = ts.crosstab(ADSL, "RACE", "TRT01A", percent_of="known").tables["cells"]
    for word, normal in (
        ("n", False), ("percent", "all"), ("row_percent", "index"),
        ("column_percent", "columns"),
    ):  # fmt: skip
        want = pd.crosstab(race, arm, normalize=normal)
        found = made.pivot(index="RACE", columns="TRT01A", values=word)
        times = 1 if word == "n" else 100
        pd.testing.assert_frame_equal(
            found, want * times, check_dtype=False, check_like=True, check_names=False
        )


def test_cells_name_the_group_and_the_block():
    data = pd.concat([SMALL.dropna().assign(g=g, w=1) for g in "xy"], ignore_index=True)
    found = ts.crosstab(data, "sex", "arm", by="g", within="w").tables["cells"]
    assert [*found.columns][:4] == ["w", "group", "sex", "arm"]
    assert lines(found, "w", "group", "sex", "arm", "n")[0] == ("1", "x", "F", "A", 3)
    assert len(found) == 8


@pytest.mark.parametrize("name", ["n", "expected"])
def test_a_column_with_the_name_of_a_number_is_not_lost(name: str):
    data = SMALL.dropna().rename(columns={"sex": name})
    found = ts.crosstab(data, name, "arm").tables["cells"]
    assert lines(found, f"{name}_", "arm", "n")[0] == ("F", "A", 3)


# ---- four numbers in the table


FOUR = ["n", "%", "row %", "column %"]


def cells(table: Any) -> dict[str, list[str]]:
    frame = table.frame
    names = [c for c in frame.columns if c not in ("label", "indent_level")]
    out, level = {}, ""
    for _, line in frame.iterrows():
        level = line["label"] if line["indent_level"] == 1 else level
        if line["indent_level"]:
            key = level if line["indent_level"] == 1 else f"{level}: {line['label']}"
            out[key] = [line[c] for c in names]
    return out


def test_a_cross_table_shows_row_and_column_percents():
    table = ts.crosstab(SMALL.dropna(), rows="sex", columns="arm", total=True)
    found = cells(table.stats(FOUR))
    assert found["F"] == ["3", "1", "4"]
    assert found["F: %"] == ["37.5", "12.5", "50.0"]
    assert found["F: Row %"] == ["75.0", "25.0", "100"]
    assert found["F: Column %"] == ["60.0", "33.3", "50.0"]
    assert found["Total: Row %"] == ["62.5", "37.5", "100"]
    assert found["Total: Column %"] == ["100", "100", "100"]


def test_they_fit_into_one_cell_and_follow_percent():
    table = ts.crosstab(SMALL.dropna(), rows="sex", columns="arm")
    found = table.stats("n (row %)").precision(percent=".0f")
    assert cells(found)["M"] == ["2 (50)", "2 (50)"]
    assert "Row % = percentage of the subjects in the same row." in found.notes
    assert not any(note.startswith("Percentages are") for note in found.notes)


def test_they_do_not_change_with_percent_of_or_the_groups():
    data = pd.concat([SMALL.dropna().assign(g=g) for g in "xy"], ignore_index=True)
    for base in ("group", "known", "row", "arm"):
        table = ts.crosstab(data, rows="sex", columns="arm", by="g", percent_of=base)
        assert cells(table.stats("row % / column %"))["F"] == [
            "75.0 / 60.0", "25.0 / 33.3",
        ] * 2  # fmt: skip


@pytest.mark.parametrize(
    "table",
    [
        lambda: ts.summary(SMALL, ["sex"], by="arm"),
        lambda: ts.over_time(SMALL.assign(id=range(10)), "sex", time="arm", id="id"),
        lambda: ts.counts(SMALL.dropna(), {"sex": "Sex"}, by="arm"),
    ],
)
def test_other_tables_say_where_the_words_belong(table: Any):
    with pytest.raises(ts.InputError, match=r"crosstab"):
        table().stats(categories="row %").frame  # noqa: B018
