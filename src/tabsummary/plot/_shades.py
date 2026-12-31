"""From a number to a color, for cells, and the ticks of the color bar."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from numbers import Real
from typing import Any

from .._errors import InputError
from . import _axes
from ._colors import _between, brightness
from ._parts import Looks, checked
from ._spec import Shades, Spec

PALE, BLUE, MIDDLE, RED = "#EEF3FA", "#1B3F7A", "#F6F6F6", "#A84300"
"""One hue without negative numbers. With them, two hues that meet at 0."""


@dataclass(frozen=True)
class Shade:
    """The colors with the words of the user."""

    low: float
    high: float
    stops: tuple[tuple[float, str], ...]
    """Numbers with their colors. Between two of them, the color is between them."""
    ticks: list[float]
    texts: list[str]
    label: str

    def __call__(self, value: float) -> str:
        """The color of a number. Beyond an end it is the color of the end."""
        value = min(max(value, self.low), self.high)
        for (a, one), (b, two) in pairwise(self.stops):
            if value <= b:
                return _between(one, two, max(value - a, 0) / (b - a))
        return self.stops[-1][1]


def shade_of(spec: Spec, looks: Looks) -> Shade | None:
    """The colors of a figure. A wrong tick is an error here."""
    if spec.shades is None:
        return None
    own: Shades = spec.shades
    said = looks.words("color_bar")
    first, last = said.get("limits") or (None, None)
    low = own.low if first is None else float(first)
    high = own.high if last is None else float(last)
    if not low < high:
        raise InputError(
            f"color_bar(): limits={said['limits']!r} leave nothing of the colors. "
            f"They go from {own.low:g} to {own.high:g}."
        )
    if (wanted := said.get("ticks")) is not None:
        where = "color_bar(): ticks="
        places, texts = _axes.ticks_of(wanted, low, high, where)
        near = 1e-9 * (high - low)
        keep = [low - near <= v <= high + near for v in places]
        if not any(keep):
            raise InputError(f"{where}: none of these lies on the color bar.")
        if texts is not None:
            texts = [t for t, k in zip(texts, keep, strict=True) if k]
        places = [v for v, k in zip(places, keep, strict=True) if k]
    else:
        halves = [low, low / 2, 0.0, high / 2, high]
        places = halves if low == -high else _axes.good_ticks(low, high, 5)
        texts = None
    texts = _axes.tick_texts(places) if texts is None else texts
    label = str(said.get("label", own.label))
    return Shade(low, high, _stops(low, high, said.get("colors")), places, texts, label)


def _stops(
    low: float, high: float, colors: Sequence[str] | None
) -> tuple[tuple[float, str], ...]:
    from matplotlib.colors import to_hex

    if colors is None:
        colors = (BLUE, MIDDLE, RED) if low < 0 else (PALE, BLUE)
    colors = [to_hex(c) for c in colors]
    if len(colors) == 2:
        return ((low, colors[0]), (high, colors[1]))
    if low < 0:  # -10 is as pale as +10, also if the bar ends at -10 and 40
        end = max(-low, high)
        return ((-end, colors[0]), (0.0, colors[1]), (end, colors[2]))
    return ((low, colors[0]), ((low + high) / 2, colors[1]), (high, colors[2]))


def check(limits: Any, colors: Any) -> None:
    """The words of ``color_bar()`` that need no figure to be wrong."""

    def number(v: Any) -> bool:
        return v is None or (isinstance(v, Real) and not isinstance(v, bool))

    if limits is not None:
        two = isinstance(limits, tuple | list) and len(limits) == 2
        if not two or not all(map(number, limits)):
            raise InputError(
                f"color_bar(): limits= are two numbers, (0, 50), not {limits!r}. None "
                "leaves an end open: (0, None)."
            )
        if None not in limits and not limits[0] < limits[1]:
            raise InputError(
                f"color_bar(): limits={limits!r}: write the smaller number first."
            )
    if colors is not None:
        if isinstance(colors, str) or len(colors) not in (2, 3):
            raise InputError(
                'color_bar(): colors= are two colors, ["white", "darkgreen"], or three '
                'with that of the middle, ["navy", "white", "darkred"].'
            )
        for one in colors:
            checked("color_bar()", "color", one)


def letters_on(color: str) -> str:
    """White as soon as its contrast is 3.5 to 1, else black, then at least 6 to 1.

    The usual formula finds black on a middle blue as good as white, but the eye does
    not: there black is hard to read long before both have the same contrast.
    """
    white = 1.05 / (brightness(color) + 0.05)
    return "#FFFFFF" if white >= 3.5 else "#000000"
