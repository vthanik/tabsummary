"""Several figures in one: panels A, B, C of an article."""

from __future__ import annotations

import base64
import html
import math
import os
import string
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Self

import numpy as np

from .._abbreviations import HEADS, read_line
from .._errors import InputError, warn
from .._table import Table
from ._layout import PAD, Layout, Page, Text, TooSmall, arrange, middle
from ._paint import Placed
from ._spec import Entry
from .figure import (
    WIDE,
    Figure,
    Saved,
    _files,
    _folders,
    called,
    known_words,
    length,
)

GAP = 10.0
"""Between two figures, in points."""


@known_words
def combine(
    figures: Sequence[Any], *, letters: bool | str = False,
    widths: Sequence[float] | None = None, heights: Sequence[float] | None = None,
) -> Combined:  # fmt: skip
    """Put several figures into one, beside and below each other.

    The axes of the figures in a row stand at the same height. If all figures have the
    same groups in their legends, one legend for all of them stands at the bottom. The
    notes stand together below the figures.

    Args:
        figures: A list of rows, and each row is a list of figures: ``[[a, b], [c]]``
            puts ``a`` and ``b`` beside each other and ``c`` below them. ``[a, b]`` is
            one row.
        letters: ``True`` writes A, B, C at the upper left of the figures, ``"a"``
            writes a, b, c.
        widths: How wide the figures of a row are, compared with each other:
            ``[2, 1]`` makes the first one twice as wide. A row with another number of
            figures has equal widths.
        heights: The same for the rows: ``[2, 1]`` makes the first one twice as high.
            The whole figure stays as high as it was; ``.layout(height=)`` changes that.
            Default: each row is as high as its figures need.

    Returns:
        A figure with ``save()`` and ``layout()``. Change a part, such as an axis,
        before you combine the figures.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> babies = pd.DataFrame(
        ...     {"weight": [2.5, 3.1, 3.4, 2.9], "smoker": ["yes", "no", "no", "yes"]}
        ... )
        >>> one = ts.plot.histogram(babies, "weight")
        >>> two = ts.plot.boxplot(babies, "weight", by="smoker")
        >>> both = ts.plot.combine([one, two], letters=True)
        >>> both.notes[1]
        'B: 2 boxes would have fewer than 5 values. The values are shown instead.'
    """
    given = [*figures] if isinstance(figures, list | tuple) else [figures]
    if given and not any(isinstance(row, list | tuple) for row in given):
        given = [given]
    rows = tuple(
        tuple(row) if isinstance(row, list | tuple) else (row,) for row in given
    )
    if not rows or not all(rows):
        raise InputError("combine(): give rows of figures, for example [[a, b], [c]].")
    for one in (f for row in rows for f in row):
        if isinstance(one, Table):
            raise InputError(
                "combine(): a table is not a figure. A table with a comparison or a "
                "model becomes one with ts.plot.forest(table)."
            )
        if not isinstance(one, Figure):
            raise InputError(
                f"combine(): each one must be a figure of ts.plot, not a "
                f"{type(one).__name__}."
            )
        if one._spec.others:
            raise InputError(
                f"combine(): a {one._spec.name} plot here has "
                f"{len(one._pages())} pictures. Choose one, with where= or subject=."
            )
    most = max(map(len, rows))
    wide = _numbers("widths", widths, {*map(len, rows)}, "figure of a row", most)
    high = _numbers("heights", heights, {len(rows)}, "row", len(rows))
    if letters not in (True, False, "A", "a"):
        raise InputError(f'combine(): letters= is True or "a", not {letters!r}.')
    if any(one._size != (None, None) for row in rows for one in row):
        warn(
            "combine(): the .layout(width=, height=) of a single figure is not used. "
            "widths= and heights= share the room between the figures, and .layout() of "
            "the combined figure sets the size of the whole.",
        )  # fmt: skip
    return Combined(rows, letters, wide, high)


def _numbers(
    word: str, given: Any, counts: set[int], each: str, count: int
) -> tuple[float, ...]:
    if given is None:
        return ()
    values = () if isinstance(given, Mapping) or not np.iterable(given) else (*given,)
    if len(values) not in counts or any(
        isinstance(v, bool) or not isinstance(v, int | float | np.integer)
        or not 0 < v < math.inf for v in values
    ):  # fmt: skip
        raise InputError(
            f"combine(): {word}= has a number above 0 for each {each}, such as "
            f"{[1] * count}."
        )
    return values


@dataclass(frozen=True, repr=False)
class Combined(Saved):
    """Several figures in one, from `combine`."""

    _rows: tuple[tuple[Figure, ...], ...]
    _letters: bool | str = False
    _widths: tuple[float, ...] = ()
    _heights: tuple[float, ...] = ()
    _size: tuple[float | None, float | None] = field(default=(None, None))
    _foot: bool = True

    @known_words
    def layout(
        self, *, width: float | str | None = None, height: float | str | None = None
    ) -> Combined:
        """Set the size of the whole figure. The letters keep their size.

        Args:
            width: In inches, or a text with a unit, ``"183mm"``. Default: 7.2 inches,
                or more if the figures need it.
            height: The same, or ``"auto"``: as high as the figures need. This is the
                default.
        """
        now = self._size
        size = (
            now[0] if width is None else length(width, "width"),
            now[1] if height is None else None if height == "auto"
            else length(height, "height"),
        )  # fmt: skip
        return replace(self, _size=size)

    if not TYPE_CHECKING:

        def __getattr__(self, name: str) -> Any:
            """Only for what is not there: say where a method of a figure belongs."""
            if name[0] == "_" or not hasattr(Figure, name):
                return object.__getattribute__(self, name)
            raise AttributeError(
                f"Combined figures have no .{name}(). Change each figure first, then "
                f"combine them: ts.plot.combine([a.{name}(...), b])."
            )

    # ---- to read

    def _named(self, count: int) -> list[str]:
        """A to Z, then AA, AB."""
        one = string.ascii_uppercase
        names = [*one, *(a + b for a in one for b in one)][:count]
        return [n.lower() for n in names] if self._letters == "a" else names

    def _each(self) -> Iterator[tuple[str, Figure]]:
        every = [f for row in self._rows for f in row]
        yield from zip(self._named(len(every)), every, strict=True)

    @property
    def notes(self) -> tuple[str, ...]:
        """The notes below the figure, such as excluded subjects and methods."""
        return self._sheet()[0].notes

    @property
    def alt(self) -> str:
        """What the figure shows, in words, for people who cannot see it."""
        return "\n".join(
            f"{name}: {f.alt}" if self._letters else f.alt for name, f in self._each()
        )

    # ---- to draw

    def _sheet(
        self, width: float | None = None, height: float | None = None
    ) -> tuple[Page, list[Placed]]:
        """In inches. Without a wish, it becomes as wide as the figures need."""
        wide = (width or self._size[0] or WIDE) * 72
        high = height or self._size[1]
        size = wide, None if high is None else high * 72
        try:
            out = self._arranged(*size)
        except TooSmall as error:
            enough = self._enough(size, error)
            if width or self._size[0] or high:
                said = f"width={enough[0] / 72:.1f}"
                said += f", height={enough[1] / 72:.1f}" if enough[1] else ""
                raise InputError(
                    f"combine(): {error.what}. Write .layout({said}), or put fewer "
                    "figures in a row."
                ) from None
            out = self._arranged(*enough)
        for text in {t: 0 for p in out[1] for t in p.page.warnings}:
            warn(text)
        return out

    def _enough(
        self, size: tuple[float, float | None], error: TooSmall
    ) -> tuple[float, float | None]:
        """A size that does. It is tried, so that the answer is true."""
        wide, high = size
        for _ in range(3):  # first the width, then the height, and once more
            side = 0 if error.more[0] or not error.more[1] else 1

            def with_side(
                tenths: int, side: int = side, wide: float = wide,
                high: float | None = high,
            ) -> tuple[float, float | None]:  # fmt: skip
                new = tenths * 7.2
                return (wide, new) if side else (new, high)

            low = math.floor((size[side] or 0) / 7.2)
            top = low
            while top < 600:
                top = min(600, math.ceil(max(top, 10) * 1.3))
                try:
                    self._arranged(*with_side(top))
                except TooSmall as again:
                    error = again
                    if not error.more[side]:  # now it is the other side
                        break
                    low = top
                    continue
                while top - low > 1:  # the least one that does
                    half = (low + top) // 2
                    try:
                        self._arranged(*with_side(half))
                        top = half
                    except TooSmall:
                        low = half
                return with_side(top)
            wide, high = with_side(top)
        raise InputError(f"combine(): {error.what}. Put fewer figures in a row.")

    def _arranged(self, wide: float, high: float | None) -> tuple[Page, list[Placed]]:
        rows, legend = self._bare(wide)
        lead = rows[0][0]
        # The notes of all figures come from `_notes`, with the look of the first one.
        looks = lead._say("add_footnote", {"visible": True})._looks().without_notes()
        base = looks.base()
        sheet = Layout(replace(lead._spec, notes=()), looks, wide, None)
        mark = replace(base, size=base.size + 2, bold=True)
        strip = mark.line + 2 if self._letters else 0.0
        block = None
        if legend:
            said = {**looks.words("legend"), "border": False}
            block = sheet._legend_block(
                _shared(sheet), (), (), wide - 2 * PAD, said, True
            )
        fixed = strip * len(rows) + GAP * (len(rows) - 1)
        fixed += block.high + 8 + PAD if block else 0.0
        shares, room = [0.0] * len(rows), None
        if self._heights or high is not None:
            shares, room = self._shares(rows, wide)
        foot = sheet._foot(())
        notes: tuple[str, ...] = ()
        for _ in range(4):
            free = room if high is None else high - fixed - foot.high - PAD
            made = [
                self._row(row, wide, None if free is None else free * share)
                for row, share in zip(rows, shares, strict=True)
            ]
            those = [p for line, _ in made for p in line]
            now = self._notes(those)
            if now == notes:
                break
            notes = now
            foot = sheet._foot(self._notes(those, True)) if self._foot else foot
        total = sum(h for _, h in made) + fixed + foot.high + PAD
        page = Page(wide, total if high is None else high, notes=notes)
        placed, y, names = [], page.height, iter(self._named(sum(map(len, rows))))
        for line, h in made:
            for one in line:
                name = next(names)
                if self._letters:
                    run = sheet.lines(name, mark)[0]
                    x, up = one.at[0] + PAD, middle(y - strip / 2 - 1, mark)
                    page.texts.append(Text(x, up, run, mark, "letters"))
                placed.append(replace(one, at=(one.at[0], y - strip - h + one.at[1])))
            y -= strip + h + GAP
        if block:
            x = max(PAD, (wide - block.wide) / 2)
            sheet._put(page, block, x, foot.high + 2 * PAD + block.high)
        sheet._put(page, foot, PAD, PAD + foot.high)
        return page, placed

    def _bare(self, wide: float) -> tuple[tuple[tuple[Figure, ...], ...], bool]:
        """Without notes. With one legend for all, if all would show the same one."""
        rows = tuple(
            tuple(f._say("add_footnote", {"visible": False}) for f in row)
            for row in self._rows
        )
        every = [_legend_of(f) for row in rows for f in row]
        if len(every) < 2 or not every[0] or len({*every}) > 1:
            return rows, False
        return tuple(
            tuple(f._say("legend", {"shared": True}) for f in row) for row in rows
        ), True

    def _shares(self, rows: Any, wide: float) -> tuple[list[float], float]:
        """How the rows share a height, and the height that all of them would like."""
        highs = [self._row(row, wide, None)[1] for row in rows]
        given = self._heights or highs
        shares = [h / sum(given) for h in given]
        return shares, sum(highs) + 0.01

    def _row(
        self, row: Sequence[Figure], wide: float, high: float | None
    ) -> tuple[list[Placed], float]:
        """The figures of a row, with their axes at one height."""
        parts = self._widths if len(self._widths) == len(row) else (1.0,) * len(row)
        room = wide - GAP * (len(row) - 1)
        widths = [room * p / sum(parts) for p in parts]

        def made(f: Figure, w: float, h: float | None) -> Page:
            try:
                return arrange(f._spec, f._looks(), (w, h), f._across)
            except TooSmall as error:  # the row gives each figure only its share
                more, up = error.more
                raise TooSmall(error.what, more * room / w, up) from None

        pages = [made(f, w, None) for f, w in zip(row, widths, strict=True)]
        for _ in range(4):  # another height can change the room of the texts
            over = [_above(p) if p.plots else 0.0 for p in pages]
            under = [*map(_below, pages)]
            lost = [max(over) - a + max(under) - b if p.plots else 0.0
                    for p, a, b in zip(pages, over, under, strict=True)]  # fmt: skip
            h = high or max(p.height + x for p, x in zip(pages, lost, strict=True))
            if all(
                abs(p.height + x - h) < 0.1 or not (p.plots or high)
                for p, x in zip(pages, lost, strict=True)
            ):
                break
            pages = [
                made(f, w, h - x) if p.plots or high else p
                for f, w, p, x in zip(row, widths, pages, lost, strict=True)
            ]
        low = max(map(_below, pages))
        out, x = [], 0.0
        for f, w, p in zip(row, widths, pages, strict=True):
            y = low - _below(p) if p.plots else h - p.height
            out.append(Placed(p, f._looks(), f._change, (x, y)))
            x += w + GAP
        return out, h

    def _notes(self, placed: Sequence[Placed], drawn: bool = False) -> tuple[str, ...]:
        """Once each. With letters, a note of only some figures says of which."""
        of: dict[str, list[str]] = {}
        for (name, figure), one in zip(self._each(), placed, strict=True):
            looks = figure._looks()
            if drawn and not looks.visible("add_footnote"):
                continue
            for note in filter(None, (*one.page.notes, *looks.notes())):
                of.setdefault(note, []).append(name)
        return tuple(
            f"{', '.join(names)}: {note}"
            if self._letters and len(names) < len(placed) else note
            for note, names in of.items()
        )  # fmt: skip

    def _bytes(self, kind: str, dpi: float = 300, page: Any = None) -> bytes:
        from ._paint import as_bytes

        page, placed = page or self._sheet()
        looks = self._rows[0][0]._looks()
        return as_bytes(page, looks, kind, dpi, self.alt, placed=placed)

    def pipe(self, function: Callable[..., Any], /, *args: Any, **words: Any) -> Any:
        """Apply your own function to the figure, within the chain.

        Args:
            function: It gets the figure first. What it returns goes on.
            *args: What else it gets.
            **words: The same, by name.
        """
        return called(function)(self, *args, **words)

    def save(self, *files: str | os.PathLike[str], dpi: float = 300) -> Self:
        """Save the figure as PDF, PNG, SVG, TIFF, EPS or HTML files.

        Args:
            *files: One or more paths, for example ``"both.pdf", "both.png"``. The
                extension sets the format.
            dpi: Resolution of a PNG or TIFF file, in dots per inch.

        Returns:
            The figure itself.
        """
        names = _files(files, dpi)
        _folders(names)
        for name in names:
            self._save(name, dpi)
        return self

    def __tabreport__(self) -> dict[str, Any]:
        """The figures for `tabreport`: ``tr.Report(figure)``."""
        lines = [n for n in self.notes if not n.startswith(HEADS)]
        short = [read_line(n) for n in self.notes if n.startswith(HEADS)]
        drawing = Sheet(replace(self, _foot=False))
        said: dict[str, Any] = {"data": drawing, "alt": self.alt}
        return said | {"add_footnote": [*lines, *short]}

    def _layout_of(self) -> Page:
        return self._sheet()[0]

    def _pages(self) -> list[Combined]:
        return [self]

    def _repr_png_(self) -> bytes:
        return self._bytes("png", 192)

    def _repr_html_(self) -> str:
        made = self._sheet()
        data = base64.b64encode(self._bytes("png", 192, made)).decode()
        return (
            f'<img alt="{html.escape(self.alt)}" width="{made[0].width * 96 / 72:.0f}" '
            'style="max-width:100%;height:auto;background:#fff" '
            f'src="data:image/png;base64,{data}">'
        )

    def __repr__(self) -> str:  # noqa: D105
        page = self._sheet()[0]
        size = f"{page.width / 72:.3g} x {page.height / 72:.3g} inches"
        return "\n".join([f"{sum(map(len, self._rows))} figures, {size}", *page.notes])


class Sheet:
    """A combined figure on a page of `tabreport`, without its notes."""

    def __init__(self, combined: Combined) -> None:  # noqa: D107
        self.combined = combined

    def fit(self, width: float, height: float) -> tuple[float, float]:
        """As wide as the page, or as ``layout()`` said."""
        own = self.combined._size
        wide = min(width, own[0] or width)
        high = own[1] or self.combined._sheet(wide)[0].height / 72
        return wide, min(high, height)

    def least(self, width: float | None = None) -> tuple[float, float]:
        """The first width that is enough, or this one, and the height it needs."""
        free = replace(self.combined, _size=(None, None))
        for wide in [width] if width else [step / 2 for step in range(6, 60)]:
            try:
                return wide, free._arranged(wide * 72, None)[0].height / 72
            except TooSmall:
                continue
        return width or 3.0, 2.0

    def draw(self, width: float, height: float) -> Any:
        """A figure of matplotlib of this size."""
        from ._measure import settings
        from ._paint import drawn

        page, placed = self.combined._sheet(width, height)
        looks = self.combined._rows[0][0]._looks()
        with settings(looks.base().names):
            out = drawn(page, looks, (), placed).figure
            out.draw_without_rendering()
        return out


def _above(page: Page) -> float:
    """The room of the texts above the highest plot."""
    return page.height - max(p.bottom + p.high for p in page.plots)


def _below(page: Page) -> float:
    return min((p.bottom for p in page.plots), default=0.0)


def _shared(sheet: Layout) -> list[Entry]:
    """The names for all figures. What a censored mark means stays in its own."""
    return [e for e in sheet._entries() if e.part != "censored"]


def _legend_of(f: Figure) -> str:
    """What the legend shows. Empty: it belongs to this figure alone."""
    looks = f._looks()
    said = looks.words("legend")
    if (
        f._spec.sheet is not None or not looks.visible("legend")
        or said.get("loc", "bottom") != "bottom"
    ):  # fmt: skip
        return ""
    layout = Layout(f._spec, looks, WIDE * 72, None)
    entries = _shared(layout)
    if len(entries) < 2 or layout._results():
        return ""
    colors = [looks.look(e.part, e.group, key=e.key, own=e.own).get("color")
              for e in entries]  # fmt: skip
    names = [e.label for e in entries]
    return repr((said.get("title", f._spec.legend_title), names, colors))
