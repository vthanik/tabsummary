"""Nine subjects and their adverse events, few enough to count them by hand.

    Placebo  S01 F 60  S02 F 65  S03 M 70  S04 M 81            N = 4
    Drug     S05 F 62  S06 F 71  S07 F 68  S08 M 55  S09 M 74  N = 5

Rash: S01 (grade 1 and 3), S05, S08. Itching: S02, S03. Headache: S01, S03, S05, S06,
S07. Dizziness: S04, S07. S09 has no event.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

import tabsummary as ts

PEOPLE = pd.DataFrame(
    [
        # id, arm, sex, age, months, died
        ("S01", "Placebo", "F", 60, 3, 1),
        ("S02", "Placebo", "F", 65, 6, 0),
        ("S03", "Placebo", "M", 70, 9, 1),
        ("S04", "Placebo", "M", 81, 12, 0),
        ("S05", "Drug", "F", 62, 4, 1),
        ("S06", "Drug", "F", 71, 8, 1),
        ("S07", "Drug", "F", 68, 10, 0),
        ("S08", "Drug", "M", 55, 11, 0),
        ("S09", "Drug", "M", 74, 2, 1),
    ],
    columns=["id", "arm", "sex", "age", "months", "died"],
)
EVENTS = pd.DataFrame(
    [
        # id, class, term, grade, sev, teae
        ("S01", "Skin", "Rash", 1, "MILD", "Y"),
        ("S01", "Skin", "Rash", 3, "SEVERE", "Y"),
        ("S01", "Nerves", "Headache", 2, "MODERATE", "Y"),
        ("S02", "Skin", "Itching", 1, "MILD", "Y"),
        ("S03", "Skin", "Itching", 1, "MILD", "Y"),
        ("S03", "Nerves", "Headache", 1, "MILD", "Y"),
        ("S04", "Nerves", "Dizziness", 2, "MODERATE", "N"),
        ("S05", "Skin", "Rash", 2, "MODERATE", "Y"),
        ("S05", "Nerves", "Headache", 1, "MILD", "Y"),
        ("S06", "Nerves", "Headache", 3, "SEVERE", "Y"),
        ("S07", "Nerves", "Headache", 2, "MODERATE", "Y"),
        ("S07", "Nerves", "Dizziness", 2, "MODERATE", "Y"),
        ("S08", "Skin", "Rash", 1, "MILD", "Y"),
        ("S08", "Skin", "Rash", 1, "MILD", "Y"),
    ],
    columns=["id", "class", "term", "grade", "sev", "teae"],
)


def event_bars(data: Any = EVENTS, column: str = "term", **words: Any) -> Any:
    words = {"id": "id", "by": "arm", "subject_data": PEOPLE, **words}
    return ts.plot.bars(data, column, **words)


def counts(plot: Any, **where: str) -> dict[tuple[str, ...], str]:
    """``{("Rash", "Drug"): "2/5"}``, for the rows of ``.numbers`` that are asked."""
    table = plot.numbers
    for column, value in where.items():
        table = table[table[column] == value]
    parts = ["group", *(["part"] if table["part"].any() else [])]
    keys = zip(table["name"], *(table[c] for c in parts), strict=True)
    sizes = zip(table["n"], table["N"], strict=True)
    return {k: f"{n}/{whole}" for k, (n, whole) in zip(keys, sizes, strict=True)}
