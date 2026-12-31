"""Colors, symbols and line styles that can be told apart.

This holds in grayscale and for color-blind readers too.
``tests/figures/test_shared.py`` measures it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from .._errors import InputError, nearest

INK, SOFT, HAIR, STRIPE = "#1A1A1A", "#5A5F66", "#D5D8DC", "#F3F4F6"
"""Text, lines of help, thin lines, the stripe behind every other row."""

LINES = (
    "#1D4E9E", "#E07B00", "#2A8C78", "#4A1236", "#C2417C", "#86AEDD", "#7A5A2A",
    "#8A8F98",
)  # fmt: skip
"""For lines and symbols. The first four are far apart in grey too."""
FILLS = ("#CFE0F3", "#F4AE6B", "#55A391", "#944A7B", "#6E0F3C")
"""For bars, in the same order of hues. All five are far apart in grey."""
STEPS = ("#CFE0F3", "#33415C")
"""The ends for values that are a number, such as doses: from light to dark."""
RESPONSES = {
    "CR": "#064034", "PR": "#58B28E", "SD": "#F2CB5C", "PD": "#D2553B", "NE": "#B4B8BD",
}  # fmt: skip
"""Response to a cancer treatment, in the order in which everybody reads it. ``NE`` was
looked at and is grey, a response that is not recorded is white."""
UNKNOWN = "#FFFFFF"
EDGE = "#4A4F57"
MARKS = ("#C8372D", "#1D4E9E", "#1A1A1A", "#1B7A3D", "#7B3FA0", "#E07B00", "#5A5F66")
"""For symbols on top of bars."""
DASHES: tuple[Any, ...] = (
    "-", (0, (5, 1.6)), (0, (1.3, 1.3)), (0, (6, 1.5, 1.2, 1.5)),
    (0, (9, 2)), (0, (3, 1.2)), (0, (6, 1.2, 1.2, 1.2, 1.2, 1.2)), (0, (1.2, 2.6)),
)  # fmt: skip
HATCHES = ("", "/////", ".....", "xxxxx")
SYMBOLS = {
    "circle": "o", "triangle": "^", "down": "v", "diamond": "D", "square": "s",
    "cross": "X", "star": "*", "plus": "P", "line": "|", "arrow": "arrow",
}  # fmt: skip
CHOICE = ("triangle", "diamond", "cross", "square", "star", "circle", "plus", "down")
"""The order in which symbols are taken when the user names none."""
POINTS = ("circle", "square", "triangle", "diamond", "down", "star", "plus", "cross")
"""For the points of lines, one for each group."""
SCALE = {"*": 1.5, "D": 0.88, "s": 0.92, "|": 1.3, "^": 1.05, "v": 1.05, "X": 1.1}
"""Symbols of one size look different in size. This evens them out."""


@dataclass(frozen=True)
class Style:
    """How one group looks, whatever is drawn: a line, a symbol or a bar."""

    line: str
    fill: str
    dash: Any
    point: str
    hatch: str = ""
    place: int = 0
    """Which of the looks this is."""
    own: bool = False
    """Did the user write the symbol? Then it is full, unless it is an open one."""

    @property
    def marker(self) -> str:
        """The symbol as matplotlib writes it."""
        return SYMBOLS.get(self.point, self.point)

    @property
    def linestyle(self) -> Any:
        """Solid. The ninth group has the first color again, so its line is dashed."""
        return DASHES[self.place // len(LINES) % len(DASHES)]


def styles(
    names: Sequence[str], said: Mapping[str, str] | None = None, *,
    number: bool = False, places: Mapping[str, int] | None = None,
) -> dict[str, Style]:  # fmt: skip
    """A look for each name. The same place always gets the same look.

    ``said``: the colors that the user wrote. ``number``: the names are amounts.
    ``places``: ``People.places``, so that a group keeps its look in a figure that
    leaves another group out.
    """
    said = check_colors(said, names)
    known = bool(names) and set(names) <= set(RESPONSES)
    own = [places.get(n, len(LINES)) for n in names] if places else []
    if not own or max(own) >= len(LINES):
        own = [*range(len(names))]
    out = {}
    for i, name in zip(own, names, strict=True):
        if known:  # the same look also when some responses do not occur
            i = [*RESPONSES].index(name)
        line, fill = LINES[i % len(LINES)], FILLS[i % len(FILLS)]
        hatch = HATCHES[i // len(FILLS) % len(HATCHES)]
        if number:
            line = fill = _between(*STEPS, i / max(len(names) - 1, 1))
            hatch = ""
        if known:
            line = fill = RESPONSES[name]
            hatch = ""
            if name == "NE":
                line = "#8A8F98"
        if name in said:
            line = fill = said[name]
            hatch = ""
        # The ninth group has the first color again, with another line and symbol.
        other = i + i // len(LINES)
        out[name] = Style(
            line, fill, DASHES[other % len(DASHES)], POINTS[other % len(POINTS)],
            hatch, i,
        )  # fmt: skip
    return out


def brightness(color: str) -> float:
    """Relative luminance, from 0 for black to 1 for white (WCAG 2)."""
    parts = np.array([int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)])
    parts = np.where(parts <= 0.04045, parts / 12.92, ((parts + 0.055) / 1.055) ** 2.4)
    return float(parts @ [0.2126, 0.7152, 0.0722])


def hatch_color(fill: str) -> str:
    """For the lines of a pattern: grey, or white where grey cannot be seen."""
    contrast = (brightness(fill) + 0.05) / (brightness(EDGE) + 0.05)
    return EDGE if contrast > 2.5 else "white"


def check_colors(
    said: Mapping[str, str] | None, names: Sequence[str]
) -> dict[str, str]:
    """The colors of the user, each a real one and for a name that exists."""
    if said is None:
        return {}
    if not isinstance(said, Mapping):
        raise InputError('colors=: write a dictionary, {"Placebo": "#1D4E9E"}.')
    # One dictionary for all responses serves a figure too in which nobody has NE.
    known = {*names, *(RESPONSES if set(names) & {*RESPONSES} else ())}
    for name, color in said.items():
        if name not in known:
            raise InputError(
                f"colors=: {name!r} is not in this figure. "
                + nearest(name, names, "There are")
            )
        check_color(color, "colors=")
    return dict(said)


def check_color(color: Any, word: str) -> str:
    from matplotlib.colors import is_color_like

    if not isinstance(color, str) or not is_color_like(color):
        raise InputError(
            f"{word}: {color!r} is not a color. Write a name such as 'orange' or a "
            "code such as '#c8553d'."
        )
    return color


def _between(light: str, dark: str, share: float) -> str:
    """A color on the way from light to dark."""
    ends = [[int(c[i : i + 2], 16) for i in (1, 3, 5)] for c in (light, dark)]
    mixed = [round(a + (b - a) * share) for a, b in zip(*ends, strict=True)]
    return "#" + "".join(f"{v:02X}" for v in mixed)
