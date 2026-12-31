"""``ts.listing``: single values in a grid, with statistics below or beside them."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pdfplumber
import polars as pl
import pytest
import tabreport as tr
from reference import text

import tabsummary as ts

R = "\u202f"
"""Stands in front of a raised letter."""

LEVELS = pd.DataFrame(
    {
        "id": ["A", "A", "A", "B", "B", "B", "C", "C", "C"],
        "arm": ["Low"] * 6 + ["High"] * 3,
        "hour": [0, 1, 12] * 3,
        "value": [0, 4.0, 2.5, 0, 6.0, 9.9, 0, 8.0, None],
        "shown": ["BLQ", "", "", "BLQ", "", "", "BLQ", "", ""],
        "late": ["N", "N", "N", "N", "N", "Y", "N", "Y", "N"],
    }
)


def listing(data: Any = LEVELS, **more: Any) -> ts.Result:
    return ts.listing(data, "value", rows="id", columns="hour", **more)


def headings(table: ts.Result) -> list[tuple[Any, ...]]:
    return [(*c.spanners, c.label) for c in table._board.columns]


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_each_value_has_its_own_cell(engine: str) -> None:
    table = listing(LEVELS if engine == "pandas" else pl.from_pandas(LEVELS))
    assert text(table) == [
        ["A", "0.0", "4.0", "2.5"],
        ["B", "0.0", "6.0", "9.9"],
        ["C", "0.0", "8.0", ""],
    ]
    assert headings(table) == [("hour", "0"), ("hour", "1"), ("hour", "12")]
    assert table._board.stub == "id"
    assert table.notes == ()
    assert type(table.numbers) is type(table._ask.data.native)


def test_statistics_stand_below_the_values() -> None:
    table = listing().stats(["n", "mean (sd)", "median", "min, max"])
    # Hour 1: 4, 6, 8 has the mean 6 and the SD 2. Hour 12: 2.5 and 9.9 have the mean
    # 6.2 and the SD 7.4 / sqrt(2) = 5.23.
    assert text(table)[3:] == [
        ["n", "3", "3", "2"],
        ["Mean (SD)", "0.00 (0.000)", "6.00 (2.000)", "6.20 (5.233)"],
        ["Median", "0.00", "6.00", "6.20"],
        ["Min, Max", "0.0, 0.0", "4.0, 8.0", "2.5, 9.9"],
    ]


def test_an_empty_line_separates_values_and_statistics() -> None:
    lines = repr(listing().stats("mean")).split("\n")
    at = next(i for i, x in enumerate(lines) if x.startswith("Mean"))
    assert lines[at - 1] == "" and lines[at - 2].startswith("C")
    assert "" not in repr(listing()).split("\n")
    two = listing(within="arm", levels={"arm": ["Low", "High"]})
    assert "" not in repr(two).split("\n")
    lines = repr(two.stats("mean")).split("\n")
    assert lines[lines.index("High") - 1] == ""


def test_the_statistics_stay_on_one_page_below_the_name_of_their_block(
    tmp_path: Any,
) -> None:
    many = pd.DataFrame(
        {
            "id": [f"P{i:02}" for i in range(38)],
            "arm": "High",
            "hour": 1,
            "value": range(38),
        }
    )
    # With 36 to 41 rows the page would end among the statistics.
    table = listing(many, within="arm").stats(["n", "mean", "sd", "min", "max"])
    tr.Report(table).save(tmp_path / "x.pdf")
    with pdfplumber.open(tmp_path / "x.pdf") as file:
        pages = [page.extract_text() for page in file.pages]
    assert len(pages) == 2
    lines = [line.split()[0] for line in pages[1].split("\n") if line.strip()]
    at = lines.index("High")
    assert lines[at : at + 7] == [
        "High",
        "(continued)",
        "n",
        "Mean",
        "SD",
        "Min",
        "Max",
    ]


def test_statistics_beside_the_values() -> None:
    table = listing().stats(["n", "mean"], place="beside")
    assert headings(table)[3:] == [("n",), ("Mean",)]
    assert text(table) == [
        ["A", "0.0", "4.0", "2.5", "3", "2.17"],
        ["B", "0.0", "6.0", "9.9", "3", "5.30"],
        ["C", "0.0", "8.0", "", "2", "4.00"],
    ]
    both = table.stats("max")
    assert text(both)[-1] == ["Max", "0.0", "8.0", "9.9", "", ""]


def test_blocks_have_statistics_of_their_own() -> None:
    table = listing(within="arm", levels={"arm": ["Low", "High"]}).stats("mean")
    assert text(table) == [
        ["Low", "", "", ""],
        ["  A", "0.0", "4.0", "2.5"],
        ["  B", "0.0", "6.0", "9.9"],
        ["  Mean", "0.00", "5.00", "6.20"],
        ["High", "", "", ""],
        ["  C", "0.0", "8.0", ""],
        ["  Mean", "0.00", "8.00", "NE"],
    ]
    beside = table.headings("column")
    assert beside._board.heads == ["arm", "id"]
    assert "Low  A" in repr(beside).replace("   ", "  ")


def test_each_measurement_has_its_own_decimals() -> None:
    more = pd.concat(
        [
            LEVELS.assign(test="Potassium"),
            LEVELS.assign(test="Sodium", value=[140, 141, 138] * 3),
        ]
    )
    table = listing(more, within="test")
    assert text(table)[1] == ["  A", "0.0", "4.0", "2.5"]
    assert text(table)[5] == ["  A", "140", "141", "138"]


def test_an_excluded_value_prints_and_does_not_count() -> None:
    table = listing(exclude={"Sample taken too late": {"late": "Y"}}).stats("n")
    assert text(table) == [
        ["A", "0.0", "4.0", "2.5"],
        ["B", "0.0", "6.0", f"9.9{R}a"],
        ["C", "0.0", f"8.0{R}a", ""],
        ["n", "3", "2", "1"],
    ]
    assert table.notes == ("a = Sample taken too late, not in the statistics.",)
    beside = listing(exclude={"Late.": {"late": "Y"}}).stats("n", place="beside")
    assert [row[-1] for row in text(beside)] == ["3", "2", "1"]


def test_excluded_values_are_not_in_the_number_of_subjects_and_the_notes() -> None:
    first = {"No sample": {"id": "A", "hour": 0}}
    table = listing(text="shown", exclude=first).stats(["n", "N", "missing"])
    # Hour 12: three rows, and C has no value.
    assert [row[1:] for row in text(table)[3:]] == [
        ["2", "3", "2"], ["2", "3", "3"], ["0", "0", "1"],
    ]  # fmt: skip
    every = {"No sample": {"hour": 0}}
    table = listing(text="shown", exclude=every).stats("n")
    assert table.notes == ("a = No sample, not in the statistics.",)


def test_a_block_without_a_time_has_no_statistics_there() -> None:
    table = listing(LEVELS.query("id != 'C' or hour != 12"), within="arm").stats("n")
    assert text(table)[:3] == [
        ["High", "", "", ""],
        ["  C", "0.0", "8.0", ""],
        ["  n", "1", "1", ""],
    ]


def test_a_time_may_have_the_name_of_a_statistic() -> None:
    data = LEVELS.assign(hour=LEVELS["hour"].map({0: "Start", 1: "Mean", 12: "End"}))
    table = listing(data).stats("mean", place="beside")
    assert text(table)[0] == ["A", "2.5", "4.0", "0.0", "2.17"]
    assert [c.label for c in table._board.columns] == ["End", "Mean", "Start", "Mean"]


def test_without_statistics_the_note_says_only_the_reason() -> None:
    table = listing(exclude={"Late.": {"late": "Y"}})
    assert table.notes == ("a = Late.",)


def test_a_marked_value_still_counts() -> None:
    table = listing(
        marks={"High": {"value": ">=8"}}, exclude={"Late": {"id": "B", "late": "Y"}}
    ).stats("n")
    assert text(table)[1] == ["B", "0.0", "6.0", f"9.9{R}ab"]
    assert text(table)[2] == ["C", "0.0", f"8.0{R}a", ""]
    assert text(table)[3] == ["n", "3", "3", "1"]
    assert table.notes == ("a = High.", "b = Late, not in the statistics.")


def test_a_reason_without_a_value_warns() -> None:
    with pytest.warns(ts.SummaryWarning, match="marks=: 'Late' fits no value"):
        table = listing(marks={"Late": {"id": "A", "late": "Y"}})
    assert table.notes == ()


def test_a_text_prints_in_place_of_the_number() -> None:
    table = listing(text="shown").stats("mean")
    assert text(table)[0] == ["A", "BLQ", "4.0", "2.5"]
    assert table.notes[0] == "BLQ counts as 0 in the statistics."
    assert listing(text="shown").notes == ()
    empty = LEVELS.assign(value=LEVELS["value"].where(LEVELS["value"] != 0))
    table = listing(empty, text="shown").stats("n")
    assert text(table)[-1] == ["n", "0", "3", "2"]
    assert table.notes == ("BLQ is not in the statistics.",)


def test_two_columns_of_headings_and_own_labels() -> None:
    data = LEVELS.assign(period="Period 1")
    table = ts.listing(
        data,
        "value",
        rows={"id": "Subject"},
        columns={"period": "Period", "hour": "Hours after the dose"},
    )
    assert headings(table)[0] == ("Period 1", "Hours after the dose", "0")
    assert table._board.stub == "Subject"
    assert headings(listing(labels={"hour": ""}))[0] == ("0",)


def test_precision_is_for_values_and_statistics() -> None:
    table = listing().stats("mean").precision(".2g")
    assert text(table)[1] == ["B", "0", "6.0", "9.9"]
    assert text(table)[-1] == ["Mean", "0", "6.0", "6.2"]


def test_a_grid_of_texts_has_no_statistics() -> None:
    table = ts.listing(LEVELS, "late", rows="id", columns="hour")
    assert text(table)[1] == ["B", "N", "N", "Y"]
    with pytest.raises(ts.InputError, match="late holds text"):
        table.stats("mean")


def test_two_values_for_one_cell_stop() -> None:
    twice = pd.concat([LEVELS.assign(part="1"), LEVELS.assign(part="2")])
    with pytest.raises(ts.InputError, match=r"listing\(\): 2 rows .* part tells them"):
        listing(twice)


def test_left_out_values_are_said() -> None:
    table = listing(levels={"hour": [0, 1]}, where={"arm": "Low"})
    assert text(table) == [["A", "0.0", "4.0"], ["B", "0.0", "6.0"]]
    assert table.notes == ("Excluded: 2 rows with another value of hour.",)


@pytest.mark.parametrize("cell", ["n (%)", "events", "cumulative %"])
def test_statistics_of_categories_do_not_fit(cell: str) -> None:
    with pytest.raises(ts.InputError, match="belongs to categories"):
        listing().stats(cell)


@pytest.mark.parametrize("step", ["compare", "p_values", "subgroups", "plot"])
def test_steps_that_do_not_fit(step: str) -> None:
    with pytest.raises(ts.InputError, match="single values"):
        getattr(listing(), step)()


@pytest.mark.parametrize(
    ("more", "words"),
    [
        ({"rows": ["arm", "id"]}, "rows= takes one column"),
        ({"rows": "id", "columns": "id"}, "id can be listed only once"),
        ({"rows": "id", "columns": "hour", "exclude": "late"}, "exclude= is a dict"),
        ({"rows": "id", "columns": "hour", "marks": {"Late": "Y"}}, "marks=.*dict"),
        ({"rows": "id", "columns": []}, "columns=: name"),
    ],
)
def test_mistakes_say_what_to_write(more: dict[str, Any], words: str) -> None:
    said = {"columns": "hour"} | more
    with pytest.raises(ts.InputError, match=words):
        ts.listing(LEVELS, "value", **said)


def test_place_is_one_of_two_words() -> None:
    with pytest.raises(ts.InputError, match="place"):
        listing().stats("mean", place="left")  # type: ignore[call-arg]


def test_the_rows_and_the_numbers_behind_a_cell() -> None:
    table = listing(exclude={"Late": {"late": "Y"}}).stats("mean")
    assert table.cell("B", "12") == "9.9 a"
    assert len(table.rows_behind("B", "12")) == 1
    assert len(table.rows_behind("Mean", "12")) == 1  # B is excluded, C is empty
    numbers = table.numbers
    assert numbers["value"].iloc[-1] == pytest.approx(2.5)
    assert set(numbers["statistic"]) == {"value", "mean"}


def test_it_goes_to_a_file(tmp_path: Any) -> None:
    table = listing(exclude={"Late": {"late": "Y"}}, within="arm").stats("mean (sd)")
    tr.Report(table).title("Listing").save(tmp_path / "x.pdf", tmp_path / "x.docx")
    assert type(table.gt()).__name__ == "GT"
