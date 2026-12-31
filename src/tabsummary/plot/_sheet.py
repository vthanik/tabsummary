"""What the figures without axes share: writing and drawing on a sheet in points.

`_layout` puts the sheet between the title and the notes, and the legend beside it.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import numpy as np

from .._data import Floats
from ._layout import Box, Layout, Page, Text, middle, readable
from ._measure import Font, Line, plain, width
from ._parts import lighter
from ._spec import Mark

Look = Mapping[str, Any]


class Sheet:
    """A page that grows while it is drawn. All in points, from its lower left."""

    def __init__(self, layout: Layout, wide: float) -> None:
        self.layout, self.looks = layout, layout.looks
        self.out = Page(wide, 0.0)

    def write(
        self, line: Line, font: Font, x: float, y: float, part: str,
        align: str = "left", turn: float = 0.0, panel: str = "",
    ) -> Text:  # fmt: skip
        """``y``: the middle of the letters. A turned line is around ``x`` and ``y``."""
        w, a = width(line, font), np.radians(turn)
        back = {"left": 0.0, "center": w / 2, "right": w}[align]
        down = y - middle(y, font)
        x += -back * float(np.cos(a)) + down * float(np.sin(a))
        y += -back * float(np.sin(a)) - down * float(np.cos(a))
        text = Text(x, y, line, font, part, turn, panel)
        self.out.texts.append(text)
        return text

    def number(self, value: int, font: Font) -> Line:
        """A number as it is printed."""
        return self.layout.lines(self.layout.number(str(value)), font)[0]

    def on(self, font: Font, look: Look) -> Font:
        """Letters that can be read on an area with this look."""
        return readable(font, lighter(look["color"], 1 - (look.get("alpha") or 1.0)))

    def write_on(
        self, look: Look, line: Line, font: Font, x: float, y: float, panel: str = ""
    ) -> Text:
        """In the middle of an area. A pattern stops where the letters stand."""
        text = self.write(line, self.on(font, look), x, y, "data_labels", "center",
                          panel=panel)  # fmt: skip
        if look.get("hatch") and plain(line):
            (a, b), (c, d) = text.corners.min(axis=0), text.corners.max(axis=0)
            own = {k: v for k, v in look.items() if k in ("color", "alpha")}
            self.out.boxes.append(
                Box(a - 1, b - 0.5, c - a + 2, d - b + 1, own, False, "data_labels")
            )
        return text

    def shape(
        self, part: str, at: Floats, group: str, own: Look, tip: str = "",
        panel: str = "",
    ) -> None:  # fmt: skip
        """An area with these corners. What is drawn later lies on top."""
        if self.looks.visible(part, group, panel):
            self.out.marks.append(
                Mark(part, "polygon", at[:, 0], at[:, 1], group=group, own=own,
                     texts=[tip] if tip else (), panel=panel)
            )  # fmt: skip

    def line(
        self, part: str, at: Any, own: Look, group: str = "", panel: str = ""
    ) -> None:
        self._mark(part, "line", at, own, group, panel)

    def points(self, part: str, at: Any, own: Look, group: str = "") -> None:
        self._mark(part, "points", at, own, group)

    def _mark(
        self, part: str, shape: Any, at: Any, own: Look, group: str, panel: str = ""
    ) -> None:
        if len(at) and self.looks.visible(part, group, panel):
            x, y = np.asarray(at, float).T
            self.out.marks.append(
                Mark(part, shape, x, y, group=group, own=own, panel=panel)
            )


def empty(layout: Layout, wide: float, room: float | None) -> Page:
    """The sheet of a figure that has nothing to show."""
    sheet = Sheet(layout, wide)
    font = layout.looks.font("data_labels")
    sheet.out.height = room or 6 * font.line
    for line in layout.lines("No values", font):
        sheet.write(line, font, wide / 2, sheet.out.height / 2, "data_labels", "center")
    return sheet.out
