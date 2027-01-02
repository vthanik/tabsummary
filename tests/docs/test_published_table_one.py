"""Two examples print the numbers that somebody else published for the same data."""

from __future__ import annotations

import runpy
from pathlib import Path
from typing import Any

import pytest

from tabsummary._table import Table

EXAMPLES = Path(__file__).parents[2] / "docs/examples"


def cells(name: str, monkeypatch: pytest.MonkeyPatch, folder: Path) -> list[list[str]]:
    """The rows of the table that an example program saves."""
    save, file = Table.save, folder / "table.md"

    def keep(self: Any, *_: Any, **__: Any) -> Any:
        return save(self, file)

    monkeypatch.setattr(Table, "save", keep)
    monkeypatch.chdir(EXAMPLES)
    runpy.run_path(f"{name}.py")
    lines = [s for s in file.read_text("utf-8").splitlines() if s.startswith("|")]
    rows = [s.replace("&nbsp;", " ").strip("|").split("|") for s in lines]
    return [[" ".join(c.split()).replace("( ", "(") for c in row] for row in rows[2:]]


def test_the_table_of_the_article(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Pollard TJ and others (2018), JAMIA Open 1(1): 26-31, Table 1.

    The article prints "median (IQR)" for the quartiles and a long dash between them. It
    says pounds for the weight, which the data of the challenge give in kilograms.
    """
    assert cells("table-one-article", monkeypatch, tmp_path) == [
        ["n", "", "", "1000"],
        ["Age (years), median (Q1-Q3)", "", "0", "68 (53-79)"],
        ["SysABP (mmHg), mean (SD)", "", "291", "114.25 (40.16)"],
        ["Height (cm), mean (SD)", "", "475", "170.09 (22.06)"],
        ["Weight (kg), mean (SD)", "", "302", "82.93 (23.83)"],
        ["ICU type, n (%)", "CCU", "0", "162 (16.2)"],
        ["", "CSRU", "", "202 (20.2)"],
        ["", "MICU", "", "380 (38.0)"],
        ["", "SICU", "", "256 (25.6)"],
        ["In-hospital mortality, n (%)", "0", "0", "864 (86.4)"],
        ["", "1", "", "136 (13.6)"],
    ]


def test_the_table_by_group(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The table on https://pypi.org/project/tableone/, in January 2027.

    It has 52 for the first quartile of the survivors, where rule 5 of SAS and type 2 of
    R give 52.5, and no decimals for the age. The p-values and the standardized
    differences of the means are those that tableone 0.9.6 prints: 0.134, 0.304, 0.782;
    -0.176, -0.099, -0.031. It has one standardized difference for all types of ICU.
    """
    rows = cells("table-one-by-group", monkeypatch, tmp_path)
    found = {row[0].strip(): row[1:4] + row[5:] for row in rows if any(row)}
    want = {
        "Age (years), median [Q1, Q3]": (
            ["0", "66.0 [52.5, 78.0]", "75.0 [62.0, 83.0]", "", "<0.001"]
        ),
        "SysABP (mmHg), mean (SD)": (
            ["291", "115.36 (38.34)", "107.57 (49.43)", "-0.18", "0.13"]
        ),
        "Height (cm), mean (SD)": (
            ["475", "170.33 (23.22)", "168.51 (11.31)", "-0.10", "0.30"]
        ),
        "Weight (kg), mean (SD)": (
            ["302", "83.04 (23.58)", "82.29 (25.40)", "-0.03", "0.78"]
        ),
        "ICU type, n (%)": ["0", "", "", "", "<0.001"],
    }
    assert {name: found[name] for name in want} == want
    assert [found[name][1:3] for name in ("CCU", "CSRU", "MICU", "SICU")] == [
        ["137 (15.86)", "25 (18.38)"],
        ["194 (22.45)", "8 (5.88)"],
        ["318 (36.81)", "62 (45.59)"],
        ["215 (24.88)", "41 (30.15)"],
    ]
