"""How a row is named: the same in ``.explain()``, ``.cells()`` and ``.precision()``."""

from __future__ import annotations

from typing import Any

import pytest
import tabreport as tr
from table_data import EVENTS, SUBJECTS, only_page, row, safety, stops

import tabsummary as ts


def paged() -> Any:
    table = safety(labels={"sex": "Sex"}).table(EVENTS, pages="sex")
    return table.add_count("term", inside="class")


def cells(table: Any) -> list[Any]:
    """The cells of each printed row, on all pages."""
    ready = tr.Report(table)._ready()
    return [
        (one.cells[0].plain.strip(), one.cells)
        for page in ready[0].pages()
        for one in page.body
        if len(one.cells) > 1
    ]


def bold(table: Any) -> list[str]:
    return [name for name, own in cells(table) if own[1].look.bold]


# ---- the page


def test_a_page_keeps_its_name_if_the_title_prints_it() -> None:
    plain, titled = paged(), paged().title("Events, {sex}")
    for name in ("Sex: F > Rash", "Sex: F > Allergy > Rash"):
        # women with Rash: S01 | S05
        assert "Counts 1 subject with 2 records" in titled.explain(name, "Placebo").text
        assert plain.explain(name, "Drug").text == titled.explain(name, "Drug").text
    stops(lambda: titled.explain("Rash", "Drug"), "there are 2 rows 'Rash'",
          "'Sex: F > Allergy > Rash' or 'Sex: M > Allergy > Rash'")  # fmt: skip
    stops(lambda: titled.explain("Sex: F > Rahs", "Drug"), "no row", "Rash")


def test_a_page_has_its_whole_name_and_the_one_that_prints() -> None:
    table = safety(labels={"arm": "Arm", "sex": "Sex"}).table(
        EVENTS, pages=["arm", "sex"]
    )
    table = table.add_count("term").title("Women and men: {sex}")
    assert table.pages[0].label == "Arm: Placebo (N=2)"
    # S01 has it twice
    whole = table.explain("Arm: Placebo, Sex: F > Rash").text
    assert "Counts 1 subject with 2 records" in whole
    stops(lambda: table.explain("Arm: Placebo > Headache"), "2 rows",
          "'Arm: Placebo, Sex: F > Headache'")  # fmt: skip


# ---- headings that are left out


def test_a_heading_between_two_others_can_be_left_out() -> None:
    events = safety().table(EVENTS).add_count("term", inside="class")
    table = ts.concat({"Safety": events})
    whole = table.explain("Safety > Allergy > Rash", "Drug")
    assert table.explain("Safety > Rash", "Drug").text == whole.text
    stops(lambda: table.explain("Allergy > Safety > Rash", "Drug"), "no row")
    stops(lambda: table.explain("Safety > Nothing > Rash", "Drug"), "no row")


def test_a_name_with_a_gap_must_mean_one_row() -> None:
    events = safety().table(EVENTS, row_groups="sex")
    table = ts.concat({"Safety": events.add_count("term", inside="class")})
    stops(lambda: table.explain("Safety > Rash", "Drug"), "2 rows 'Safety > Rash'",
          "Safety > F > Allergy > Rash")  # fmt: skip
    assert "Counts 1 subject" in table.explain("Safety > M > Rash", "Drug").text


# ---- .cells() and .precision()


def two_steps() -> Any:
    table = safety().table(EVENTS).add_count(rows="Any event")
    return table.add_count("term", stats="n")


@pytest.mark.parametrize("name", ["Any event", "Any event, n (%)", "any event, N (%)"])
def test_cells_know_a_row_by_its_name_and_by_its_printed_label(name: str) -> None:
    assert bold(two_steps().cells(rows=name, bold=True)) == ["Any event, n (%)"]


def test_other_steps_know_the_names_too() -> None:
    table = two_steps()
    assert bold(table.cells(rows=["Any event", "Rash"], bold=True)) == [
        "Any event, n (%)", "Rash",
    ]  # fmt: skip
    noted = table.add_footnote("At least one.", rows="Any event")
    assert any(name.startswith("Any event, n (%)") for name, _ in cells(noted))
    assert "At least one." in repr(noted)
    hidden = table.cells(rows="Any event", visible=False)
    assert "Any event, n (%)" not in [name for name, _ in cells(hidden)]
    assert "Columns not shown" not in repr(tr.Report(table.cells(rows="Any event")))


def test_cells_know_a_row_by_what_stands_above_it() -> None:
    table = safety(labels={"sex": "Sex"}).table(EVENTS, row_groups="sex")
    table = table.add_count("term", inside="class")
    marked = [
        name for name, own in cells(table.cells(rows="M > Rash", bold=True))
        if own[1].look.bold and name not in ("F", "M")  # these are always bold
    ]  # fmt: skip
    assert marked == ["Rash"]
    pages = paged().title("{sex}").cells(rows="Sex: M > Allergy", bold=True)
    assert bold(pages) == ["Allergy"]
    with pytest.raises(ValueError, match="no row 'Any evnt'"):
        repr(two_steps().cells(rows="Any evnt", bold=True))


@pytest.mark.parametrize("name", ["Any event", "Any event, n (%)"])
def test_decimals_know_a_row_by_both_names(name: str) -> None:
    page = only_page(two_steps().precision(percent=".0f", rows=name))
    assert row(page, "Any event") == ["4 (100)", "4 (80)"]


def test_decimals_know_the_names_of_explain() -> None:
    table = safety().table(row_groups="sex")
    table = table.add_summary("age", "weight", stats=["mean", "median"])
    page = only_page(table.precision(mean=".3f", rows="M > age > Mean"))
    means = [own for label, own in page.rows if label == "Mean"]
    # men: 70 81 | 55 74
    assert means[2] == ["75.500", "64.500"]
    assert means[0] == ["62.5", "67.0"]
    page = only_page(table.precision(mean=".3f", rows="Mean"))
    assert next(own for label, own in page.rows if label == "Mean")[0] == "62.500"
    terms = safety().table(EVENTS).add_count("term", inside="class")
    one = ts.concat({"Safety": terms})
    page = only_page(one.precision(percent=".0f", rows="Safety > Rash"))
    assert row(page, "Rash") == ["1 (25)", "2 (40)"]
    assert row(page, "Headache") == ["2 (50.0)", "3 (60.0)"]
    stops(lambda: one.precision(percent=".0f", rows="Rash > Safety"), "no row fits")


# ---- .replace_text()


def test_a_word_of_ours_may_be_missing_from_a_table() -> None:
    table = two_steps()
    assert repr(table.replace_text({"NE": "NA"})) == repr(table)
    assert "Any adverse event" in repr(
        table.replace_text({"NE": "NA", "Missing": "Unknown", "Any event, n (%)":
                     "Any adverse event"})
    )  # fmt: skip
    with pytest.raises(ValueError, match="no cell, name or note is 'NX'"):
        repr(table.replace_text({"NX": "NA", "NE": "NA"}))


def test_a_word_of_ours_still_changes_where_it_stands() -> None:
    people = SUBJECTS[SUBJECTS["id"].isin(["S01", "S05", "S06"])]
    table = ts.table(people, id="id", columns="arm").add_summary("age", stats="sd")
    assert "NE" in repr(table)
    changed = repr(table.replace_text({"NE": "NA"})).splitlines()
    assert any("NA" in line and "age" in line for line in changed)
    headed = two_steps().column_headers({"Drug": "Missing"})
    stops(
        lambda: repr(headed.replace_text({"Missing": "Unknown"})),
        r"\.column_headers\(\{'Drug': 'Unknown'\}\)",
    )
    ours = tr.Theme().replace_text({"Missing": "Unknown"})
    assert "Unknown" in repr(headed.theme(ours))
