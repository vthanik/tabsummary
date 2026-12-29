"""Numbers of R and SAS for the tests of tables, and the data that belong to them."""

from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

import pandas as pd

HOME = Path(__file__).resolve().parents[2] / "validation"
LUNG = pd.read_csv(HOME / "data/lung.csv").assign(
    old=lambda d: d["age"] >= 65,
    part=lambda d: pd.cut(d["age"], [0, 55, 65, 100], labels=["a", "b", "c"]).astype(
        str
    ),
)
"""227 patients with lung cancer, from R; one more has no ECOG value."""
SEX = {"sex": {"Men": 1, "Women": 2}}
ADAS = pd.read_csv(HOME / "data/models_adas_week24.csv")
"""Change of the ADAS-Cog in the public CDISC pilot study."""
VISITS = pd.read_csv(HOME / "data/models_adas_visits.csv")
ARMS = ["Placebo", "Low", "High"]


def expected(file: str, test: str) -> dict[str, tuple[float, float]]:
    """The numbers of one test: value and tolerance, by name."""
    with (HOME / f"expected/{file}.csv").open() as f:
        out = {
            r["element"]: (float(r["value"]), float(r["tolerance"]))
            for r in csv.DictReader(f)
            if r["test"] == test
        }
    assert out, f"{file} has no test {test!r}"
    return out


def same(ours: Any, theirs: tuple[float, float], name: str) -> None:
    value, tolerance = theirs
    if math.isnan(value):
        assert ours is None or math.isnan(ours), name
        return
    limit = tolerance * max(1, abs(value)) if tolerance < 1e-3 else tolerance
    assert abs(ours - value) <= limit, f"{name}: {ours} is not {value}"


def line(frame: Any, **where: Any) -> dict[str, Any]:
    """The one row of a table with these values."""
    for name, value in where.items():
        frame = frame[frame[name] == value]
    assert len(frame) == 1, f"{len(frame)} rows for {where}"
    return dict(frame.iloc[0])


def check(row: dict[str, Any], file: str, test: str, *names: str) -> None:
    """Compare these columns of a row with the reference."""
    want = expected(file, test)
    for name in names:
        same(row[name], want[name], f"{test}, {name}")


def text(result: Any) -> list[list[str]]:
    """Every row of the table as it prints: label, then the cells."""
    board = result._board
    return [
        ["  " * r.indent + r.label, *(r.cells.get(c.key, "") for c in board.columns)]
        for r in board.rows
    ]
