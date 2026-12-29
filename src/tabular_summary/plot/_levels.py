"""Colors for the levels of a column.

The same value has the same color in each figure that asks here. Severity and amounts
go from light to dark.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from .._ask import Ask
from .._data import Data
from .._groups import Level
from . import _read
from ._colors import POINTS, RESPONSES, Style, styles

SEVERITY = {
    "none": "#F4F1EA", "mild": "#FBE0B5", "moderate": "#EFA25A", "severe": "#C8442B",
    "life threatening": "#7E1D16", "fatal": "#2E0B0B",
}  # fmt: skip
"""How bad an adverse event is, in order. ``Grade 0`` to ``Grade 5`` are the same."""


def severity(name: str) -> int | None:
    """The place of ``Moderate`` or ``Grade 2`` in the order of severity."""
    text = " ".join(name.casefold().replace("-", " ").split())
    if text in SEVERITY:
        return [*SEVERITY].index(text)
    found = re.fullmatch(r"grade ([0-5])", text)
    return int(found[1]) if found else None


def in_order(asked: Ask, table: Data, name: str) -> list[Level]:
    """As `_read.values_in_order`, and mild before moderate before severe."""
    levels = _read.values_in_order(asked, table, name)
    if name not in asked.levels and all(severity(v.label) is not None for v in levels):
        levels.sort(key=lambda v: severity(v.label) or 0)
    return levels


def kind_of(split: _read.Split) -> str:
    """Which family of colors these levels get."""
    names = split.levels
    if names and set(names) <= set(RESPONSES):
        return "response"
    if names and all(severity(n) is not None for n in names):
        return "severity"
    return "amount" if split.number else "name"


def styles_of(
    kind: str, names: Sequence[str], said: Mapping[str, str]
) -> dict[str, Style]:
    """``said``: the colors of the user, already checked."""
    mine = {k: said[k] for k in names if k in said}
    if kind == "severity":
        out = {}
        for name in names:
            place = severity(name) or 0
            color = mine.get(name) or [*SEVERITY.values()][place]
            out[name] = Style(color, color, "-", POINTS[place])
        return out
    return styles(names, mine, number=kind == "amount")
