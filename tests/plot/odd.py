"""Awkward data that every figure with points must stand."""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).parents[2] / "validation" / "data"
EXPECTED = Path(__file__).parents[2] / "validation" / "expected"
LONG = "Xanomeline High Dose with a very long name, twice a day before the meals"


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / f"{name}.csv")


def expected(name: str) -> dict[tuple[str, str], float]:
    """The numbers of R, by test and element."""
    rows = csv.DictReader((EXPECTED / f"{name}.csv").read_text().splitlines())
    return {(r["test"], r["element"]): float(r["value"]) for r in rows}


def made(n: int, groups: int = 2, seed: int = 1) -> pd.DataFrame:
    """Made-up subjects with two measurements, one of them not complete."""
    rng = np.random.default_rng(seed)
    x = np.round(rng.lognormal(3.2, 0.4, n), 1)
    y = np.round(x * rng.lognormal(0.1, 0.35, n), 1)
    y[n // 2 : n // 2 + 1] = np.nan
    arm = [f"Group {i % groups + 1}" for i in range(n)]
    return pd.DataFrame({"id": np.arange(n), "arm": arm, "x": x, "y": y})


def points(ax, names=None) -> np.ndarray:
    """All symbols of an axes, sorted. ``names``: only these signs."""
    found = [
        line.get_xydata()
        for line in ax.lines
        if line.get_marker() not in ("None", None, "", " ")
        and (names is None or line.get_marker() in names)
    ]
    out = np.vstack(found) if found else np.empty((0, 2))
    out = out[np.isfinite(out).all(axis=1)]
    return out[np.lexsort((out[:, 1], out[:, 0]))]


def in_order(frame: pd.DataFrame) -> np.ndarray:
    """Two columns as the points should be, sorted the same way."""
    out = frame.to_numpy(float)
    return out[np.lexsort((out[:, 1], out[:, 0]))]
