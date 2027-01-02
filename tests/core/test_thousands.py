"""Thousands with a separator, written as in Python: ``",.1f"``."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pandas as pd
import pytest

import tabsummary as ts

COUNTS = pd.DataFrame({"arm": ["A", "A", "A"], "x": [1234567.25, 950.0, -2000.5]})


def printed(table: ts.Table) -> str:
    frame = table.__tabreport__()["data"]
    return " | ".join(str(v) for v in frame.iloc[-1])


@pytest.mark.parametrize(
    ("stats", "text"),
    [
        ("{max:,.1f}", "1,234,567.3"),
        ("{max:,.0f}", "1,234,567"),
        ("{min:,.1f}", "-2,000.5"),
        ("{median:,.1f}", "950.0"),
        ("{max:.1f}", "1234567.3"),
    ],
)
def test_a_comma_in_the_format_separates_the_thousands(stats: str, text: str) -> None:
    table = ts.table(COUNTS, one_row_per_subject=True, columns="arm").add_summary(
        "x", stats=stats
    )
    assert text in printed(table).replace("\N{MINUS SIGN}", "-")


def test_precision_takes_the_same_format() -> None:
    table = ts.table(COUNTS, one_row_per_subject=True, columns="arm").add_summary(
        "x", stats="max"
    )
    assert "1,234,567.3" in printed(table.precision(max=",.1f"))


def test_a_decimal_comma_turns_the_separator_into_a_point() -> None:
    table = ts.table(COUNTS, one_row_per_subject=True, columns="arm").add_summary(
        "x", stats="{max:,.1f}"
    )
    assert "1.234.567,3" in printed(table.formats(decimal_mark=","))


def test_excel_keeps_a_number_with_a_separator_as_a_number(tmp_path: Path) -> None:
    table = ts.table(COUNTS, one_row_per_subject=True, columns="arm").add_summary(
        "x", stats="{max:,.1f}"
    )
    table.save(tmp_path / "t.xlsx")
    with zipfile.ZipFile(tmp_path / "t.xlsx") as book:
        sheet = book.read("xl/worksheets/sheet1.xml").decode()
    assert "<v>1234567.3</v>" in sheet
