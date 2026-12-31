"""How a figure stands on a page of `tabreport`: title and notes belong to the page."""

from __future__ import annotations

from typing import Any

from .._abbreviations import HEADS
from .._errors import InputError
from ._layout import Page, TooSmall, arrange


class Drawing:
    """The figure without its title and notes, in the size that the page gives."""

    def __init__(self, figure: Any) -> None:
        self.figure = figure._say("title", {"visible": False})._say(
            "footnote", {"visible": False}
        )

    def _page(self, width: float, height: float | None) -> Page:
        made = self.figure
        size = width * 72, None if height is None else height * 72
        return arrange(made._spec, made._looks(), size, made._across)

    def fit(self, width: float, height: float) -> tuple[float, float]:
        """As wide as the page and as high as looks good, or what ``layout()`` said."""
        own = self.figure._size
        wide = min(width, own[0] or width)
        if not own[0] and self.figure._spec.wide:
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
        page = made._layout_of(width, height)
        with settings(made._looks().base().names):
            out = drawn(page, made._looks(), made._change).figure
            out.draw_without_rendering()
        return out


def told(figure: Any) -> tuple[Drawing, dict[str, Any]]:
    """What the page gets: the plot, its notes, and a text for who cannot see it."""
    if more := len(figure._spec.others):
        raise InputError(
            f"this figure has {more + 1} pictures. Draw one for each subject, and give "
            "each to tr.figure()."
        )
    looks, drawing = figure._looks(), Drawing(figure)
    title = looks.words("title").get("label")
    own = looks.words("footnote").get("label")
    notes = (
        [n for n in [*drawing.figure.notes, own] if n]
        if looks.visible("footnote")
        else []
    )
    last = [n for n in notes if n.startswith(HEADS)]
    said: dict[str, Any] = {
        "footnotes": [n for n in notes if n not in last],
        "last_footnotes": last,
        "alt": figure.alt,
    }
    if title and looks.visible("title"):
        said["titles"] = [title]
    return drawing, said
