"""The statistics of a variable of numbers or dates: means, medians, their intervals."""

from __future__ import annotations

import datetime as dt
import math
from collections.abc import Sequence
from typing import Any

import numpy as np

from ._board import Board
from ._data import Data, Mask
from ._groups import many
from ._words import PERCENTILE, ci

MIDDLE = {"mean", "median", "q1", "q3"}
"""What a variable of dates has as well, always a date again. Also percentiles."""
DATES = {"n", "N", "missing", "missing percent", "min", "max", *MIDDLE}


def of_dates(name: str) -> bool:
    """Does a variable of dates have this statistic?"""
    return name in DATES or PERCENTILE.fullmatch(name) is not None


METHODS = {
    "mean ci": "t interval",
    "sd ci": "chi-square",
    "median ci": "order statistics",
    "geometric mean ci": "t interval on the log scale",
    "q1": "empirical distribution function with averaging",
    "q3": "empirical distribution function with averaging",
    "median": "empirical distribution function with averaging",
}


def describe(x: Any, names: Sequence[str], confidence: float) -> dict[str, Any]:
    """Only what the table needs."""
    from .stat.numbers import calculate

    words = {n.removesuffix(" low").removesuffix(" high") for n in names}
    words = {w for w in words if w not in ("n", "N", "events")}
    words = {w for w in words if not w.startswith("missing")}
    if not len(x) or not words:
        return {}
    return dict(calculate(x, sorted(words), confidence))


def dates(data: Data, name: str, rows: Mask, names: Sequence[str]) -> dict[str, Any]:
    """The middle of dates is a date again. Without times of day, it is a whole day."""
    values = data.values(name)
    found = [values[i] for i in np.flatnonzero(rows)]
    if not found:
        return {}
    first, day = min(found), dt.timedelta(days=1)
    x = np.asarray([(value - first) / day for value in found])
    whole = bool((x == np.floor(x)).all())
    words = [n for n in names if of_dates(n) and n not in ("min", "max")]

    def date(days: float) -> Any:
        if whole:
            return first + math.floor(days) * day
        return first + dt.timedelta(seconds=round(days * 86400))

    middle = {k: date(v) for k, v in describe(x, words, 0.95).items() if k in words}
    return {"min": first, "max": max(found), **middle}


# ---- notes


def _is(count: int) -> str:
    return "is" if count == 1 else "are"


def no_logarithm(values: Any) -> str:
    """Why a geometric mean cannot be calculated. Empty if all values are above 0."""
    zero, negative = int((values == 0).sum()), int((values < 0).sum())
    said = [f"{many(zero, 'value')} {_is(zero)} 0"] if zero else []
    if negative:
        count = str(negative) if zero else many(negative, "value")
        said.append(f"{count} {_is(negative)} negative")
    return f"{' and '.join(said)}; the logarithm is not defined." if said else ""


def note_intervals(
    board: Board,
    names: Sequence[str],
    x: Any,
    rows: Mask,
    label: str,
    confidence: float,
) -> None:
    if any(n.startswith("geometric") for n in names):
        if said := no_logarithm(x[rows]):
            board.note(f"{label}: {said}" if label.strip() else said)
    level = ci(confidence)
    if any(n.startswith("mean ci") for n in names):
        board.note(f"{level} for means: t interval.")
    if any(n.startswith("sd ci") for n in names):
        board.note(f"{level} for SDs: chi-square distribution.")
    if any(n.startswith("median ci") for n in names):
        board.note(f"{level} for medians: order statistics (distribution-free).")
    if any(n.startswith("geometric mean ci") for n in names):
        board.note(f"{level} for geometric means: t interval on the log scale.")
