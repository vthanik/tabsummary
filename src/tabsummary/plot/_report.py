"""How a figure stands on a page of `tabreport`: title and notes belong to the page."""

from __future__ import annotations

import math
from collections.abc import Sequence
from inspect import signature
from typing import Any

from .._abbreviations import HEADS, read_line
from .._errors import InputError
from ._layout import Page, TooSmall, arrange
from ._pages import title_lines

WIDEST = 8.4
"""A page with more room than this, in inches, lies on its side."""
TURNED = 2.5, 3.42
"""What a page of letter or A4 paper gains at least on one side if it is turned, and
what it loses at most on the other side, in inches."""
MORE_LINES = 0.3
"""Titles can need more lines on a narrower page. This is kept for them, in inches."""
SMALLEST = 6.5
"""Smaller letters than these, in points, are not advised."""


class Drawing:
    """The figure without its title and notes, in the size that the page gives."""

    def __init__(self, figure: Any) -> None:
        self.figure = figure._say("title", {"visible": False})._say(
            "add_footnote", {"visible": False}
        )
        self.room: tuple[float, float] | None = None
        """What the page has for it, in inches."""

    @property
    def values(self) -> dict[str, str]:
        """What a title can name in braces: ``{"sex": "F"}``."""
        return dict(self.figure._spec.file)

    def titled(self, lines: Sequence[str]) -> Drawing:
        """The same below these lines. A value that they name is not said again."""
        spec, looks = self.figure._spec, self.figure._looks()
        own = looks.words("title").get("lines", ())
        if not spec.page or [*lines] == title_lines(own, spec):
            return self
        text = " ".join(lines).replace("{{", "").replace("}}", "")
        named = tuple(w for w in (f"{{{name}}}" for name in spec.page) if w in text)
        return Drawing(self.figure._say("title", {"lines": named}))

    def _page(self, width: float, height: float | None) -> Page:
        made = self.figure
        size = width * 72, None if height is None else height * 72
        return arrange(made._spec, made._looks(), size, made._across)

    def fit(self, width: float, height: float) -> tuple[float, float]:
        """As wide as the page and as high as looks good, or what ``layout()`` said."""
        self.room = width, height
        return self._fitted(width, height)

    def _fitted(self, width: float, height: float) -> tuple[float, float]:
        own = self.figure._size
        wide = min(width, own[0] or width)
        spec = self.figure._spec
        if not own[0] and (spec.wide or spec.wide_with):
            wide = min(width, self.figure._layout_of().width / 72)
        high = own[1] or max(0.6 * wide, self._page(wide, None).height / 72)
        return wide, min(high, height)

    def least(self, width: float | None = None) -> tuple[float, float]:
        """The first width that is enough, or this one, and the height it needs."""
        for wide in [width] if width else [step / 4 for step in range(8, 60)]:
            try:
                usual = self._page(wide, None).height / 72
            except TooSmall:
                continue
            for part in (0.5, 0.6, 0.7, 0.8, 0.9):
                try:
                    self._page(wide, part * usual)
                except TooSmall:
                    continue
                return wide, part * usual
            return wide, usual
        return width or 2.0, 1.5

    def draw(self, width: float, height: float) -> Any:
        """A figure of matplotlib of this size."""
        from ._measure import settings
        from ._paint import drawn

        made = self.figure
        try:
            page = made._layout_of(width, height)
        except InputError:
            self._check_room(width, height)
            raise
        with settings(made._looks().base().names):
            out = drawn(page, made._looks(), made._change).figure
            out.draw_without_rendering()
        return out

    # ---- if the page is too small

    def _check_room(self, width: float, height: float) -> None:
        """Say what helps in a report. ``told()`` has checked what ``layout()`` said."""
        try:
            self._page(width, height)
        except TooSmall as error:
            name, ways = self.figure._spec.name, self._ways(width, height)
            raise InputError(
                f"{name} plot: {error.what} on this page of the report. Write "
                + (", or ".join(ways) or "fewer titles and notes, or show less")
                + "."
            ) from None

    def _ways(self, width: float, height: float) -> list[str]:
        """What would do. It is tried, so that the answer is true."""
        out, figure = [], self.figure
        wide, high = self.room or (width, height)
        gain, loss = TURNED
        lies = wide > WIDEST
        turned = (
            (wide - loss, high + gain - MORE_LINES) if lies else
            (wide + gain, high - loss)
        )  # fmt: skip
        if min(turned) > 0 and _fits(figure, *self._fitted(*turned)):
            way = "portrait" if lies else "landscape"
            out.append(f'.page(orientation="{way}") on the report')
        if fewer := self._fewer(width, height):
            out.append(f"per_page={fewer} in {figure._spec.name}()")
        size = figure._looks().base().size - 0.5
        while size >= SMALLEST:
            if _fits(figure.font(fontsize=size), width, height):
                out.append(f".font(fontsize={size:g}) on the figure")
                break
            size -= 0.5
        return out

    def _fewer(self, width: float, height: float) -> int | None:
        """Into so many rows the plot can be divided evenly, and each part fits."""
        from .. import plot

        spec = self.figure._spec
        function = getattr(plot, spec.name, None)
        if function is None or "per_page" not in signature(function).parameters:
            return None
        rows = max(max(p.rows, len(p.y.names)) for p in spec.panels)
        row = 1.25 * self.figure._looks().base().size / 72  # as in _layout
        lack = next(
            (n for n in range(1, rows) if _fits(self.figure, width, height + n * row)),
            rows,
        )
        if lack >= rows:
            return None
        return math.ceil(rows / math.ceil(rows / (rows - lack)))


def _fits(figure: Any, width: float, height: float) -> bool:
    size = width * 72, height * 72
    try:
        arrange(figure._spec, figure._looks(), size, figure._across)
    except TooSmall:
        return False
    return True


def told(figure: Any) -> dict[str, Any]:
    """What the page gets: the plot, its notes, and a text for who cannot see it.

    Several pictures are a list, and each gets a page of its own.
    """
    if figure._spec.others:
        return {"data": [*figure._pages()]}
    looks, drawing = figure._looks(), Drawing(figure)
    title = title_lines(looks.words("title").get("lines", ()), figure._spec)
    said: dict[str, Any] = {"data": drawing, "alt": figure.alt}
    if title and looks.visible("title"):
        said["title"] = title
    if looks.visible("add_footnote"):
        notes = [n for n in [*drawing.figure.notes, *looks.notes()] if n]
        lines = [n for n in notes if not n.startswith(HEADS)]
        short = [read_line(n) for n in notes if n.startswith(HEADS)]
        if notes:
            said["add_footnote"] = [*lines, *short]
    return said
