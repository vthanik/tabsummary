"""Quick checks of the data: one column in full, and the cells of a cross table.

The expected numbers are counted by hand from the small table below, or by pandas.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl
import pytest
from reference import HOME, expected, same

import tabular_summary as ts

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


# ---- one column in full


@pytest.mark.parametrize("make", [pd.DataFrame, pl.from_pandas])
def test_one_name_shows_every_value_of_the_column(make: Any):
    found = ts.describe(make(SMALL), "sex")
    assert [r.label for r in found._board.rows] == ["sex", "F", "M"]
    shown = [[*r.cells.values()] for r in found._board.rows if r.cells]
    assert shown == [["5", "55.6", "5", "55.6"], ["4", "44.4", "9", "100"]]
    assert [c.label for c in found._board.columns] == [
        "n", "%", "Cumulative n", "Cumulative %",
    ]  # fmt: skip
    assert "sex: missing in 1 row." in found.notes


def test_a_list_of_one_name_stays_one_line():
    found = ts.describe(SMALL, ["sex"])
    assert "Most frequent" in [c.label for c in found._board.columns]


def test_the_note_says_that_nothing_is_missing():
    assert "arm: no missing values." in ts.describe(SMALL.dropna(), "arm").notes


def test_one_name_of_a_number_shows_its_percentiles_and_ends():
    found = ts.describe(ADSL, "AGE")
    age = ADSL["AGE"]
    assert found.cell("AGE > n") == str(age.count())
    assert found.cell("AGE > Missing") == "0"
    assert found.cell("AGE > Median") == f"{age.median():.1f}"
    assert found.cell("AGE > Max") == str(age.max())
    assert {"P1", "P5", "P10", "Q1", "Q3", "P90", "P95", "P99"} <= {
        r.label for r in found._board.rows
    }
    low, high = age.nsmallest(5).tolist(), age.nlargest(5).tolist()
    assert [*found.notes[:-1]] == [
        f"{age.nunique()} distinct values.",
        f"Lowest: {', '.join(map(str, low))}.",
        f"Highest: {', '.join(map(str, high))}.",
    ]
    assert "N\u00a0=\u00a0254" in found._repr_html_()  # not "N = " above "254"


def test_groups_stand_beside_each_other():
    found = ts.describe(SMALL, "sex", by="arm")
    assert found.cell("sex > F", "A | n") == "3"
    assert found.cell("sex > M", "B | Cumulative n") == "3"
    assert ts.describe(SMALL, "age", by="arm").cell("age > Max", "A") == "61"


def test_the_steps_change_the_full_view_too():
    found = ts.describe(SMALL, "sex").stats(["n", "%"]).precision(percent=".2f")
    assert [[*r.cells.values()] for r in found._board.rows if r.cells] == [
        ["5", "55.56"], ["4", "44.44"],
    ]  # fmt: skip
    assert ts.describe(ADSL, "AGE").stats("mean (sd)").cell("AGE, mean (SD)") == (
        f"{ADSL['AGE'].mean():.1f} ({ADSL['AGE'].std():.2f})"
    )


def test_a_number_is_counted_if_levels_names_its_values():
    found = ts.describe(
        SMALL, "age", levels={"age": {"50s": 50, "Older": [61, 70, 80]}}
    )
    assert found.cell("age > Older", "All | n") == "7"


@pytest.mark.parametrize("name", ["USUBJID", "day"])
def test_a_column_that_is_too_long_or_has_dates_keeps_one_line(name: str):
    days = pd.to_datetime("2024-01-01") + pd.to_timedelta(ADSL["TRTDURD"], "D")
    data = ADSL.assign(day=days)
    found = ts.describe(data, name)
    assert found.cell(name, "Distinct") == str(data[name].nunique())
    counts = found.tables["value counts"]
    assert counts["level"].notna().sum() == data[name].nunique()


def test_yes_and_no_and_the_number_of_a_patient():
    data = pd.DataFrame({"smoker": [True, False, False, None], "patient": [3, 1, 2, 4]})
    found = ts.describe(data, "smoker")
    assert found.cell("smoker > Yes", "All | n") == "1"
    assert found.cell("smoker > No", "All | n") == "2"
    assert ts.describe(data, "patient").cell("patient > 1", "All | n") == "1"


def test_every_row_counts_in_the_other_tables_of_a_study():
    events = pd.DataFrame(
        {
            "id": ["p1", "p1", "p2"],
            "grade": ["Mild", "Mild", "Severe"],
            "day": [1, 9, 4],
        }
    )
    people = pd.DataFrame({"id": ["p1", "p2", "p3"], "arm": ["A", "A", "B"]})
    study = ts.subject_data(people, id="id", by="arm")
    assert study.describe(events, "grade").cell("grade > Mild", "A | n") == "2"
    assert study.describe(events, "day").cell("day > n", "A") == "3"


def test_no_rows_at_all():
    assert ts.describe(SMALL[:0], "age").cell("age > n") == "0"
    assert "Distinct" in ts.describe(SMALL[:0], "sex").frame.columns


# ---- the data frames


def test_value_counts_are_those_of_pandas_with_the_empty_cells():
    want = SMALL["sex"].value_counts(dropna=False)
    found = ts.describe(SMALL, "sex").tables["value counts"]
    assert lines(found, "level", "n") == [("F", 5), ("M", 4), (None, 1)]
    assert found["n"].sum() == want.sum()
    assert found["percent"].tolist()[:2] == [
        pytest.approx(500 / 9),
        pytest.approx(400 / 9),
    ]
    assert found["cumulative_n"].tolist()[:2] == [5, 9]
    assert lines(found, "percent", "cumulative_percent")[2] == (None, None)


def test_value_counts_of_a_number_only_if_it_stands_alone():
    counts = ts.describe(ADSL, "AGE").tables["value counts"]
    want = ADSL["AGE"].value_counts().sort_index()
    assert lines(counts, "level", "n") == [(str(k), int(v)) for k, v in want.items()]
    several = ts.describe(ADSL, ["AGE", "SEX"]).tables["value counts"]
    assert {*several["column"]} == {"SEX"}


def test_percentiles_and_ends_are_not_rounded():
    tables = ts.describe(ADSL, ["AGE", "WEIGHTBL"]).tables
    found = tables["percentiles"]
    own = found[found["column"] == "WEIGHTBL"]
    assert own["percent"].tolist() == [1, 5, 10, 25, 50, 75, 90, 95, 99]
    want = [
        ts.stat.quantile(ADSL["WEIGHTBL"].dropna(), p / 100) for p in own["percent"]
    ]
    assert own["value"].tolist() == want
    ends = tables["extremes"]
    own = ends[ends["column"] == "WEIGHTBL"]
    weight = ADSL["WEIGHTBL"]
    assert own[own["end"] == "lowest"]["value"].tolist() == weight.nsmallest(5).tolist()
    assert own[own["end"] == "highest"]["value"].tolist() == weight.nlargest(5).tolist()


def test_the_numbers_hold_the_other_moments():
    found = ts.describe(ADSL, ["AGE"]).tables["numbers"]
    age = ADSL["AGE"]
    assert found["sum"].tolist() == [age.sum()]
    assert found["variance"].tolist() == [pytest.approx(age.var())]
    assert found["se"].tolist() == [pytest.approx(age.sem())]
    assert found["skewness"].tolist() == [pytest.approx(age.skew())]
    assert found["kurtosis"].tolist() == [pytest.approx(age.kurt())]


# ---- the cells of a cross table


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
