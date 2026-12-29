"""An empty sheet for figures without axes: diagrams, circles, rings. In points."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from .._errors import InputError
from . import _own_texts
from ._base import APART, PAD, SIZE, Draft, _Legend, measured
from ._colors import INK


def room(draft: Draft) -> float:
    """Width between the free edges, in points."""
    return 72 * draft.size[0] - 2 * PAD


def fit_height(draft: Draft, need: float, said: Any) -> float:
    """The page gets as high as its content. Gives the height of the sheet.

    ``said``: the ``size=`` of the user. It must be large enough.
    """
    if said is None:
        draft.size = (draft.size[0], (need + 2 * PAD) / 72)
        return need
    have = 72 * draft.size[1] - 2 * PAD
    place = draft.legend_place
    if draft.sections and place and place.side in APART:
        have -= _Legend(draft.sections, room(draft), place).height + APART[place.side]
    if have < need - 0.5:
        raise InputError(
            f"size=: this figure needs a height of {(need + 2 * PAD) / 72 + 0.05:.1f} "
            f"inches at a width of {draft.size[0]:g}, not {draft.size[1]:g}. Without "
            "size= it takes the height that it needs."
        )
    return have


def sheet(draft: Draft, height: float) -> Any:
    """A new page. One unit is one point, zero is the lower left corner."""
    draft.in_points = True
    (ax,) = draft.page()
    bare(ax, room(draft), height)
    return ax


def bare(ax: Any, width: float, height: float) -> None:
    """Take the axes away, and measure in points."""
    ax.set_axis_off()
    ax.set(xlim=(0, width), ylim=(0, height))


def write(ax: Any, text: str, x: float, y: float, **look: Any) -> Any:
    """A text on the sheet. The layout does not move for it."""
    look = {"ha": "center", "va": "center_baseline", "parse_math": False, **look}
    out = ax.text(x, y, text, **look)
    out.set_in_layout(False)
    return out


@dataclass(frozen=True)
class Line:
    """One line of a box, perhaps too long for its width."""

    text: str
    indent: float = 0.0
    bold: bool = False

    def rows(self, width: float) -> list[tuple[float, str]]:
        """The indent and the text of each printed row.

        The first letter of a word never leaves the box, however long the word is.
        """
        have = max(width - self.indent, 10.0)
        text = _own_texts.printed(self.text)
        if measured(text, self.bold) <= have:
            return [(self.indent, text)]
        out: list[tuple[float, str]] = []
        for i, row in enumerate(_wrapped(text, have - 7, self.bold)):
            for part in _broken(row, have - 7, self.bold):
                out.append((self.indent + (7 if i or out else 0), part))
        _own_texts.cut(self.text, [part for _, part in out])
        return out


def _wrapped(text: str, width: float, bold: bool) -> list[str]:
    """Rows that end at a space. ``n = 12`` with its fixed spaces stays together."""
    out = [""]
    for word in text.split(" "):
        more = f"{out[-1]} {word}".strip(" ")
        if out[-1] and measured(more, bold) > width:
            out.append(word)
        else:
            out[-1] = more
    return out


def _broken(word: str, width: float, bold: bool) -> list[str]:
    """A word that is wider than the box is cut into parts."""
    out = []
    while measured(word, bold) > width and len(word) > 2:
        cut = len(word) - 1
        while cut > 2 and measured(word[:cut] + "-", bold) > width:
            cut -= 1
        out.append(word[:cut] + "-")
        word = word[cut:]
    return [*out, word]


def shorter(text: str, width: float, size: float = SIZE, bold: bool = False) -> str:
    """The text, or its beginning with three dots if it is too wide."""
    said, text = text, _own_texts.printed(text)
    if measured(text, bold, size) <= width:
        return text
    while text and measured(text + "\N{HORIZONTAL ELLIPSIS}", bold, size) > width:
        text = text[:-1].rstrip()
    text = text + "\N{HORIZONTAL ELLIPSIS}" if text else ""
    return _own_texts.cut(said, [text])[0]


ROW = 1.32 * SIZE
INSIDE = 6.0
"""From the edge of a box to its text."""


def box_height(lines: Sequence[Line], width: float) -> float:
    rows = sum(len(one.rows(width - 2 * INSIDE)) for one in lines)
    return rows * ROW + 2 * INSIDE - (ROW - SIZE)


def box(
    draft: Draft, ax: Any, lines: Sequence[Line], x: float, y: float, width: float,
    height: float, name: str = "boxes",
) -> None:  # fmt: skip
    """A frame with its lines, from the top. ``x``, ``y``: the lower left corner."""
    from matplotlib.patches import Rectangle

    frame = Rectangle((x, y), width, height, facecolor="white", edgecolor=INK, lw=0.8)
    frame.set_clip_on(False)
    draft.tag(ax.add_patch(frame), name)
    draft.count(name, 1)
    rows = [
        (indent, text, one.bold)
        for one in lines
        for indent, text in one.rows(width - 2 * INSIDE)
    ]
    top = y + height - INSIDE - SIZE / 2
    for i, (indent, text, bold) in enumerate(rows):
        weight = "bold" if bold else "normal"
        write(ax, text, x + INSIDE + indent, top - i * ROW, ha="left", weight=weight)


def arrow(ax: Any, *places: tuple[float, float], head: bool = True) -> None:
    """A line through these places, with a head at the last one."""
    from matplotlib.patches import Polygon

    xs, ys = (list(v) for v in zip(*places, strict=True))
    ax.plot(xs, ys, color=INK, lw=0.8, solid_capstyle="butt", zorder=1)
    if not head:
        return
    (a, b), (x, y) = places[-2], places[-1]
    long, half = 5.0, 2.4
    if abs(x - a) > abs(y - b):
        back = x - long if x > a else x + long
        corners = [(x, y), (back, y + half), (back, y - half)]
    else:
        back = y - long if y > b else y + long
        corners = [(x, y), (x - half, back), (x + half, back)]
    ax.add_patch(Polygon(corners, closed=True, facecolor=INK, edgecolor=INK, lw=0))


def ink_on(color: str) -> str:
    """Dark or white, whichever can be read on this color."""
    from matplotlib.colors import to_rgb

    red, green, blue = to_rgb(color)
    return INK if 0.3 * red + 0.59 * green + 0.11 * blue > 0.5 else "white"
