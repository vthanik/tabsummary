"""What the figures share while they read their data."""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from typing import Any

import narwhals.stable.v2 as nw
import numpy as np

from .._data import Data, Floats
from .._errors import InputError
from .._print import rounded
from . import _axes, _dates

AT_RISK = {
    "at risk": "Number at risk",
    "events": "Cumulative events",
    "censored": "Cumulative censored",
    "at risk (events)": "Number at risk (cumulative events)",
    "at risk (censored)": "Number at risk (cumulative censored)",
}


class Draft:
    """The notes of a figure, and whether its axes hold numbers or dates."""

    def __init__(self, notes: Sequence[str] = (), steps: bool = False) -> None:
        self.notes = [*notes]
        self.steps = steps
        """Do the visits stand at equal distances?"""
        self.dated: dict[str, bool | None] = {"x": None, "y": None}
        """``None``: nobody knows yet."""

    def note(self, text: str) -> None:
        if text and text not in self.notes:
            self.notes.append(text)

    def column(self, which: str, data: Data, name: str, word: str) -> Floats:
        """A column of this axis as numbers. A date is the days since 1970."""
        values, dates = _dates.read(data, name, word)
        if dates is not None:
            self.holds(which, dates, f"{word}: {name}")
        return values

    def holds(self, which: str, dates: bool, what: str) -> None:
        """All columns of an axis must hold dates, or none of them."""
        if self.dated[which] is (not dates):
            kinds = ("numbers", "dates")
            raise InputError(
                f"{what} holds {kinds[dates]}, but the rest of this axis holds "
                f"{kinds[not dates]}. Use dates everywhere, or days everywhere: "
                'df["day"] = df["date"] - df["start"].'
            )
        self.dated[which] = dates

    def number(self, value: float, decimals: int) -> str:
        """A number as text, rounded as in the tables."""
        return _axes.signed(rounded(value, decimals))

    def interval(self, low: float, high: float, decimals: int) -> str:
        return ", ".join(self.number(v, decimals) for v in (low, high))


def spread(places: Sequence[float], sizes: Sequence[float]) -> list[float]:
    """Middles of texts along a line, moved just so far that none covers another."""
    order = sorted(range(len(places)), key=lambda i: places[i])
    blocks: list[tuple[list[int], float]] = []  # texts that touch, and their start
    for i in order:
        block, start = [i], places[i] - sizes[i] / 2
        while blocks and blocks[-1][1] + sum(sizes[k] for k in blocks[-1][0]) > start:
            block = blocks.pop()[0] + block
            # Each text wants to stand at its place: the start is the mean of that.
            before = np.cumsum([0.0, *(sizes[k] for k in block[:-1])])
            wants = [places[k] - sizes[k] / 2 for k in block]
            start = float(np.mean(np.array(wants) - before))
        blocks.append((block, start))
    out = [0.0] * len(places)
    for block, start in blocks:
        for i in block:
            out[i] = start + sizes[i] / 2
            start += sizes[i]
    return out


def even_pages(rows: int, most: int = 20) -> int:
    """How many rows a page gets, so that no page is nearly empty."""
    rows = max(rows, 1)
    return -(-rows // -(-rows // most))


def _plain(value: Any) -> Any:
    if hasattr(value, "item"):
        value = value.item()
    return None if isinstance(value, float) and value != value else value


def _kind_of(values: Sequence[Any]) -> Any:
    kinds = {type(v) for v in values if v is not None}
    if kinds and kinds <= {bool}:
        return nw.Boolean()
    if kinds and kinds <= {int}:
        return nw.Int64()
    if kinds <= {int, float}:
        return nw.Float64()
    if kinds <= {dt.date, dt.datetime}:
        return nw.Datetime() if dt.datetime in kinds else nw.Date()
    return nw.String()
