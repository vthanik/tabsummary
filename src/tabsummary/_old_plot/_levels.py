"""Colors for the levels of a column.

The same value has the same color in each figure that asks here. Severity and amounts
go from light to dark.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from .._ask import Ask
from .._data import Data, text_of
from .._groups import Level, natural
from . import _read
from ._colors import POINTS, RESPONSES, UNKNOWN, Style, styles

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


ROMAN = re.compile(r"(\w+ )?(I{1,3}|IV|V)[A-D]?")
"""``Stage IIIA``. Up to V, the alphabet has the same order."""


def in_order(asked: Ask, table: Data, name: str) -> list[Level]:
    """As `_read.values_in_order`, and mild before moderate before severe."""
    levels = _read.values_in_order(asked, table, name)
    if name not in asked.levels and all(severity(v.label) is not None for v in levels):
        levels.sort(key=lambda v: severity(v.label) or 0)
    return levels


def known_order(table: Data, name: str) -> list[Any] | None:
    """The values, if everybody reads them in one order. ``None``: nobody knows it.

    CR stands before PR, mild before severe, ``Week 8`` before ``Week 12``, and stage
    III before IV.
    """
    if table.is_yes_no(name):
        return None
    if (declared := table.declared(name)) is not None:
        return [v for v in declared if v is not None]
    values = [v for v in table.codes(name)[1] if v is not None]
    texts = [text_of(v) for v in values]
    if {*texts} <= {*RESPONSES}:
        return sorted(values, key=lambda v: [*RESPONSES].index(text_of(v)))
    if all(severity(t) is not None for t in texts):
        return sorted(values, key=lambda v: severity(text_of(v)) or 0)
    if all(re.search(r"\d", t) for t in texts):
        return sorted(values, key=natural)
    if all(ROMAN.fullmatch(t) for t in texts):
        return sorted(values, key=text_of)
    return None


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


def part_styles(
    levels: list[str], colors: Mapping[str, str] | None, ordered: bool = False
) -> dict[str, Style]:
    """Colors of the parts.

    From light to dark, if they have an order. Severity has the same colors as in the
    other figures.
    """
    known = [n for n in levels if n != "Missing"]
    said = {k: v for k, v in (colors or {}).items() if k != "Missing"}
    look = styles(known, said or None, number=ordered)
    if ordered and known and all(severity(n) is not None for n in known):
        look = styles_of("severity", known, said)
    if "Missing" in levels:
        white = (colors or {}).get("Missing", UNKNOWN)
        look["Missing"] = Style(white, white, "-", "circle")
    return look
