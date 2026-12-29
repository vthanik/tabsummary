"""Small data for the tests of the core, made by hand so that every number is known."""

from __future__ import annotations

from typing import Any

import pandas as pd
import polars as pl

PEOPLE = pd.DataFrame(
    {
        "id": [1, 2, 3, 4, 5, 6, 7, 8],
        "arm": ["A", "A", "A", "A", "B", "B", "B", "B"],
        "age": [60, 70, 65, 81, 62, 71, 68, None],
        "weight": [60.5, 72.1, 80.0, 65.25, 90.1, 55.0, 61.3, 70.2],
        "sex": ["F", "M", "F", "M", "F", "F", "M", "M"],
        "grade": ["low", "high", "low", None, "low", "low", "high", "high"],
        "smoker": [True, False, None, False, True, True, False, False],
    }
)
EVENTS = pd.DataFrame(
    {
        "id": [1, 1, 1, 2, 4, 5, 5, 6, 7, 7],
        "group": ["Skin", "Skin", "Head", "Skin", "Head", "Skin", "Head", "Head",
                  "Head", "Skin"],
        "term": ["Rash", "Rash", "Ache", "Itch", "Ache", "Rash", "Ache", "Ache",
                 "Dizzy", "Itch"],
        "grade": [1, 3, 2, 1, None, 2, 1, 3, 2, 2],
        "serious": ["N", "Y", "N", "N", None, "N", "N", "Y", "N", "N"],
    }
)  # fmt: skip


def labels(table: Any) -> list[str]:
    """The row names, each with its indent as spaces."""
    rows = table._board.rows
    return ["  " * r.indent + r.label for r in rows]


def row(table: Any, label: str) -> list[str]:
    """The cells of a row, from left to right."""
    board = table._board
    return [table.cell(label, c.key) for c in board.columns]


def both(frame: pd.DataFrame) -> dict[str, Any]:
    """The same table in pandas and in Polars."""
    return {"pandas": frame, "polars": pl.from_pandas(frame)}
