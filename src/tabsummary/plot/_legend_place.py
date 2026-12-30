"""``legend=``: where the legend stands, its columns or rows, and its title."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .._errors import InputError, nearest

KEYS = ("position", "inside", "columns", "rows", "border", "title")
SIDES = ("top", "bottom", "left", "right")
ACROSS = {"left": 0.0, "center": 0.5, "right": 1.0}
UP = {"bottom": 0.0, "center": 0.5, "top": 1.0}
OUTSIDE = (
    *SIDES, "top left", "top right", "bottom left", "bottom right",
    "left top", "left center", "left bottom",
    "right top", "right center", "right bottom",
)  # fmt: skip
INSIDE = (
    "top left", "top", "top right", "left", "center", "right",
    "bottom left", "bottom", "bottom right",
)  # fmt: skip


@dataclass(frozen=True)
class Place:
    """What ``legend=`` says, checked."""

    side: str = "bottom"
    """``"inside"``, or the side of the plot."""
    along: float = 0.5
    """Outside: where on that side. 0 is the left or the lower end, 1 the other."""
    point: tuple[float, float] = (0.5, 0.5)
    """Inside: the part of the plot from its lower left corner."""
    columns: int | None = None
    rows: int | None = None
    border: bool = False
    title: str | None = None
    """Of the first block. ``""``: no title. ``None``: the one of the figure."""

    @property
    def beside(self) -> bool:
        return self.side in ("left", "right")


def read(said: Any) -> Place | None:
    """Check the word or the dictionary. ``None``: no legend."""
    if said is False:
        return None
    if said is None or said is True:
        return Place()
    if isinstance(said, str):
        said = {"position": said}
    if not isinstance(said, Mapping):
        raise InputError(
            'legend=: write a position such as "top right", a dictionary such as '
            f'{{"position": "right", "columns": 1}}, or False, not {said!r}.'
        )
    for key in said:
        if key not in KEYS:
            raise InputError(
                f"legend=: {key!r} is not known. {nearest(key, KEYS, 'Words are')}"
            )
    for key in ("inside", "border"):
        if not isinstance(said.get(key, False), bool):
            raise InputError(f"legend=: {key!r} is True or False, not {said[key]!r}.")
    for key in ("columns", "rows"):
        number = said.get(key)
        whole = isinstance(number, int) and not isinstance(number, bool)
        if number is not None and not (whole and number > 0):
            raise InputError(
                f"legend=: {key!r} is a whole number from 1, not {number!r}."
            )
    if said.get("columns") and said.get("rows"):
        raise InputError('legend=: write "columns" or "rows", not both.')
    more = {k: said[k] for k in ("columns", "rows", "border") if k in said}
    if "title" in said:
        title = more["title"] = said["title"] or ""
        if not isinstance(title, str) or said["title"] in (0, False):
            raise InputError(
                'legend=: "title" is a text, or "" for no title, '
                f"not {said['title']!r}."
            )
    where = said.get("position", "top right" if said.get("inside") else "bottom")
    if not isinstance(where, str):
        if said.get("inside") is False:
            raise InputError(
                "legend=: two numbers are a place inside the plot. For a legend "
                'outside, write a word such as "top right".'
            )
        return Place("inside", point=point(where, 'legend=: "position": ', ()), **more)
    where = " ".join(where.lower().split())
    if said.get("inside"):
        return Place("inside", point=point(where, "legend=: ", INSIDE), **more)
    if where == "center":
        raise InputError(
            'legend=: "center" is inside the plot. Write '
            '{"position": "center", "inside": True}.'
        )
    _known(where, OUTSIDE)
    side, _, end = where.partition(" ")
    if side in ("top", "bottom"):
        return Place(side, ACROSS[end or "center"], **more)
    return Place(side, UP[end or "top"], **more)


def point(where: Any, start: str, places: Sequence[str]) -> tuple[float, float]:
    """A place inside the plot, in words or in two numbers. ``start``: of the error."""
    if not isinstance(where, str):
        try:
            x, y = (float(v) for v in where)
        except (TypeError, ValueError):
            x = y = -1.0
        if not (0 <= x <= 1 and 0 <= y <= 1):
            raise InputError(
                f'{start}write a word such as "top right", or two numbers from 0 to 1: '
                "(0, 0) is the lower left corner of the plot, (1, 1) the upper right "
                f"one. Not {where!r}."
            )
        return x, y
    where = " ".join(where.lower().split())
    turned = " ".join(reversed(where.split()))
    where = turned if turned in INSIDE else where
    _known(where, places, start)
    words = where.split()
    x = next((ACROSS[w] for w in words if w in ("left", "right")), 0.5)
    y = next((UP[w] for w in words if w in ("top", "bottom")), 0.5)
    return x, y


def _known(where: str, places: Sequence[str], start: str = "legend=: ") -> None:
    if where not in places:
        raise InputError(
            f"{start}{where!r} is not a position. "
            f"{nearest(where, places, 'Positions are')}"
        )
