"""Reads a finished figure: its texts, and whether they can be read."""

from __future__ import annotations

from itertools import combinations
from typing import Any

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.text import Text

from tabular_summary.plot._base import settings


def drawn(page: Any) -> Any:
    canvas = FigureCanvasAgg(page)
    canvas.draw()
    return canvas.get_renderer()


def texts(page: Any) -> list[Text]:
    """Every text that can be seen."""
    drawn(page)
    found = [t for t in page.findobj(Text) if t.get_visible() and t.get_text().strip()]
    # The marks of an axis that is switched off are there, but not drawn.
    hidden = {
        id(t)
        for ax in page.axes
        if not ax.axison
        for axis in (ax.xaxis, ax.yaxis)
        for t in axis.findobj(Text)
    }
    outside = {
        id(t)
        for ax in page.axes
        for axis, (low, high) in (
            (ax.xaxis, sorted(ax.get_xlim())), (ax.yaxis, sorted(ax.get_ylim())),
        )
        for tick in axis.get_major_ticks()
        for t in (tick.label1, tick.label2)
        if not low - 1e-9 <= tick.get_loc() <= high + 1e-9
    }  # fmt: skip
    return [t for t in found if id(t) not in hidden | outside]


def words(page: Any) -> list[str]:
    return [t.get_text().replace("\N{NO-BREAK SPACE}", " ") for t in texts(page)]


def check_readable(figure: Any) -> None:
    """No text over text, none cut off, none too small. On every page."""
    for page in figure.pages:
        renderer = drawn(page)
        found = texts(page)
        with settings():  # as the page measured them
            places = [(t.get_text(), t.get_window_extent(renderer)) for t in found]
        width, height = page.canvas.get_width_height()
        for t, (text, box) in zip(found, places, strict=True):
            assert t.get_fontsize() >= 7, f"{text!r} is too small"
            inside = box.x0 > -1 and box.y0 > -1
            inside = inside and box.x1 < width + 1 and box.y1 < height + 1
            assert inside, f"{text!r} is cut off: {box}, page {width} x {height}"
        for (a, one), (b, two) in combinations(places, 2):
            across = min(one.x1, two.x1) - max(one.x0, two.x0)
            up = min(one.y1, two.y1) - max(one.y0, two.y0)
            if across > 1.5 and up > 0.25 * min(one.height, two.height):
                raise AssertionError(f"{a!r} lies over {b!r}")
