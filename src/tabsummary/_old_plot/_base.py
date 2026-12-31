"""What all figures share. To write a new one, read `waterfall.py`, it is the pattern.

A figure function is decorated with `figure`, asks `_read.question` for its data, makes
a `Draft`, draws on ``draft.page()``, and returns ``draft.finish(rows)``. The rows are
the numbers that are drawn. matplotlib is loaded only while a figure is made, its
settings are put back afterwards, and no window opens.
"""

from __future__ import annotations

import base64
import datetime as dt
import functools
import html
import inspect
import io
import os
import re
import warnings
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, TypedDict, TypeVar, cast

import narwhals.stable.v2 as nw
import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .. import _abbreviations
from .._data import Data, Floats
from .._errors import InputError, SummaryError, nearest, one_of
from .._print import rounded, with_comma
from . import _axes, _dates, _legend_place, _own_texts
from ._colors import EDGE, GRID, INK, LINES, OPEN, SCALE, SOFT, Style, hatch_color
from ._legend_place import Place

if TYPE_CHECKING:
    from .._subject_data import SubjectData

SIZE = 8.0
"""Letters of all texts, in points."""
SMALL = 7.0
FONTS = ("Arial", "Liberation Sans", "Helvetica", "DejaVu Sans")
WIDE, HIGH = 7.2, 3.9
"""Size of a figure in inches, if nothing is said."""
STEP = 1.55 * SIZE
"""From one line of text to the next."""


class Words(TypedDict, total=False):
    """The parameters that every figure has."""

    id: str
    by: str | Sequence[str]
    out_of: IntoDataFrame | SubjectData
    where: Mapping[str, Any]
    levels: Mapping[str, Any]
    pool: Mapping[str, Sequence[str]]
    total: bool | str
    labels: Mapping[str, str]
    colors: Mapping[str, str]
    line_types: Mapping[str, str] | str
    symbols: Mapping[str, str] | str
    x_axis: Mapping[str, Any] | str
    y_axis: Mapping[str, Any] | str
    x_lines: Mapping[float | str, str] | Sequence[float | str] | float | str
    y_lines: Mapping[float | str, str] | Sequence[float | str] | float | str
    x2_axis: Mapping[str, Any] | bool
    y2_axis: Mapping[str, Any] | bool
    border: bool
    panels: str
    panel_columns: int
    marks: Mapping[str, Mapping[str, Any]]
    numbers_below: Mapping[str, str] | Sequence[str] | str | bool
    legend: str | Mapping[str, Any] | bool
    texts: Mapping[str, str | None]
    size: tuple[float, float]
    decimal_mark: Literal[".", ","]
    per_page: int


SAYS = {
    "id": 'Column that identifies the subject, for example ``id="USUBJID"``. '
    "Required if a subject has several rows, if you use ``out_of``, or if the figure "
    "draws a "
    "line for each subject. Not needed after ``ts.subject_data``.",
    "by": "Column that defines the groups, for example the treatment. Each group"
    " has its own color, and in many figures its own line type and symbol. "
    "Default: one group with all subjects, or the groups of ``ts.subject_data``.",
    "out_of": "Data frame with all subjects, one row each, for example "
    "``out_of=adsl``. Use it if ``data`` does not contain the groups, or lacks the "
    "subjects without an"
    " event. The two are joined on the ``id`` column. Not needed after "
    "``ts.subject_data``.",
    "where": "Selects rows of the data. Default: all rows. For example "
    '``{"PARAMCD": "SYSBP"}``. If no rows are left, an error says so.',
    "levels": "Order and names of the values of a column: groups, visits, the "
    "values of ``panels`` and those in ``marks``.",
    "pool": 'Adds a group that combines others, for example '
    '``pool={"Any dose": ["Low Dose", "High Dose"]}``. The original groups stay in the '
    'figure. To replace them, '
    "use ``levels``.",
    "total": 'Adds a group with all subjects. ``True`` labels it "Total"; a '
    'string is your own label, for example ``total="All patients"``.',
    "labels": "Labels for your columns on axes, in the legend and in headings, for "
    'example ``labels={"AVAL": "Systolic blood pressure (mmHg)"}``. One dictionary can '
    "serve all figures. An empty text leaves the name out. Not needed if "
    "the data frame has its labels, as a SAS "
    'data set does. To label a single axis, use ``"label"`` in ``x_axis`` or '
    "``y_axis``.",
    "colors": "Color of each group, or of each part of a bar, for example "
    '``colors={"Placebo": "#8A8F98", "High Dose": "firebrick"}``. The key is the '
    "name in the legend. The value is a hexadecimal code or any color name of "
    "matplotlib. Groups that you do not name keep their color. The default colors"
    " can be distinguished by color-blind readers and in grayscale.",
    "x_axis": 'Settings of the horizontal axis, for example '
    '``{"label": "Week", "max": 24}``. '
    'Keys: ``"label"``, ``"ticks"``, ``"min"``, ``"max"``, ``"scale"``, ``"base"``,'
    ' ``"show"``, ``"reverse"``, ``"grid"``, ``"minor_ticks"``, ``"minor_grid"``.'
    ' ``"log"`` is short for ``{"scale": "log"}``.'
    ' For visits, ``{"scale": "steps"}`` spaces them equally. For dates, also '
    '``"format"``, and ``{"ticks": "every 3 months", "min": "2024-01-01"}``.',
    "y_axis": "Settings of the vertical axis, with the same keys as ``x_axis``, for "
    "example "
    '``{"label": "Change (mmHg)", "min": -20, "max": 10}``.',
    "x_lines": 'Vertical reference lines. For example ``{24: "End of treatment"}``, '
    'or ``{"2024-06-01": "Amendment"}`` on an axis of dates.',
    "y_lines": 'Horizontal reference lines, written as in ``x_lines``, for example '
    '``{0: "No change"}``.',
    "x2_axis": "A second axis at the top. ``True`` repeats the ticks and numbers of "
    "``x_axis``. A dictionary shows the same values in another unit, for example "
    '``{"label": "Years", "multiply": 1 / 12}`` if the times are in months. Keys: '
    '``"label"``, ``"ticks"``, ``"multiply"``, ``"add"``.',
    "y2_axis": "A second axis at the right, written as ``x2_axis``, for example "
    '``{"label": "Glucose (mmol/L)", "multiply": 0.0555}`` for values in mg/dL.',
    "border": "``True`` draws a line around the plot. Default: only the lines of the "
    "axes.",
    "panels": "Column that splits the figure into panels, one for each value, for "
    "example "
    '``panels="SEX"``. All panels share the same axes, with up to three in a row.'
    " Their order and names come from ``levels``.",
    "panel_columns": "Number of panels in a row, for example ``panel_columns=2``. "
    "Default: up to three, or two in figures with wide panels.",
    "marks": "Symbols for events, in figures with a lane, a bar or a line for "
    "each subject. The key is the name in the legend, the value a dictionary, for "
    "example "
    '``{"Death": {"day": "DTHMONTH", "symbol": "square"}}``. The legend also '
    'shows the number of subjects. Keys: ``"day"``, ``"data"``, ``"where"``, '
    '``"keep"``, ``"split"``, ``"symbol"``, ``"color"``, ``"fill"``, ``"text"``, '
    '``"id"``.',
    "numbers_below": "Rows of numbers below the time axis, one row for each "
    "group, for example ``numbers_below=[\"at risk\", \"events\"]``. A dictionary sets "
    "the "
    'headings: ``{"at risk": "Still in the trial"}``. ``False`` removes the rows.',
    "legend": 'Position of the legend: ``"bottom"`` (default), ``"top"``, '
    '``"left"`` or ``"right"``. A second word aligns it: ``"top right"`` is above '
    'the plot, at its right end. A dictionary sets more, for example ``{"position": '
    '"right", '
    '"columns": 1}``. Keys: ``"position"``, ``"columns"`` or ``"rows"``, '
    '``"border"``, ``"title"`` (``""`` for none), '
    'and ``"inside"`` for a legend in the plot. There, a position can '
    "also be two numbers from 0 to 1, from the lower left corner: "
    '``{"position": (1, 0.5), "inside": True}``. ``False`` removes the legend.',
    "texts": 'Replaces any text of the figure, for example '
    '``texts={"Placebo": "Control"}``. The key is the text as printed, the value the '
    'new text. An empty string '
    "removes a note.",
    "size": "Width and height in inches. ``size=(7.2, 3.9)`` is the "
    "default of most figures and fits the page of a report. The font size does "
    "not change, so a larger figure has more room.",
    "decimal_mark": 'Decimal separator of all printed numbers: ``","`` shows 1,5'
    " instead of 1.5.",
    "per_page": "Maximum number of rows or subjects on a page, for example "
    "``per_page=10``. "
    "The others continue on the next page with the same axes. Default: 20.",
}

SOME = {
    "line_types": 'Line type of each group: ``"solid"``, ``"dashed"``, '
    '``"dotted"``, ``"dash-dot"`` or ``"long dash"``. Default: a different one '
    "for each group.",
    "symbols": 'Marker of each group: ``"circle"``, ``"square"``, '
    '``"triangle"``, ``"down"`` (a triangle that points down), ``"diamond"``, '
    '``"star"``, ``"plus"``, ``"cross"`` or ``"line"`` (a short vertical line). '
    '``"open circle"`` draws only the edge, and so for the first six. '
    "Default: a different one for each group. On survival curves, the symbols "
    "mark censored subjects.",
}
"""Parameters that only some figures have."""

F = TypeVar("F", bound=Callable[..., Any])


def _type(word: str) -> str:
    """The type of a shared word, as ``help()`` and the website show it."""
    return f"{Words.__annotations__[word].__forward_arg__} | None"


def figure(*without: str, also: Sequence[str] = ()) -> Callable[[F], F]:
    """Make a figure function: check its words, and show all of them in ``help()``.

    ``without``: words that have no meaning in this figure. ``also``: those of ``SOME``
    that it understands.
    """
    without = (*without, *(w for w in SOME if w not in also))
    if "panels" in without and "panel_columns" not in also:
        without = (*without, "panel_columns")
    second = [f"{w}2_axis" for w in "xy" if f"{w}_axis" in without]
    without = (*without, *second, *(["border"] if len(second) == 2 else []))
    says = SAYS | SOME

    def wrap(function: F) -> F:
        name = function.__name__
        whole = inspect.signature(function)
        own = {k: p for k, p in whole.parameters.items() if p.kind != p.VAR_KEYWORD}
        shared = [w for w in says if w not in without and w not in own]

        @functools.wraps(function)
        def call(*args: Any, **words: Any) -> Any:
            for word in words:
                if word in own or word in shared:
                    continue
                if word in without:
                    raise InputError(
                        f"{name}(): {word}= has no meaning in this figure."
                    )
                raise InputError(
                    f"{name}(): {word}= is not known. "
                    + nearest(word, [*own, *shared], "Words are")
                )
            mine = words.pop("texts", None)
            made_from = [*args, *words.values()]
            soft = _own_texts.of_tables(made_from)
            mark = _own_texts.decimal_mark(made_from)
            if mark and not words.get("decimal_mark") and "decimal_mark" in shared:
                words["decimal_mark"] = mark
            with settings():
                if mine is None and not soft:
                    return function(*args, **words)
                # First as it is, to see all texts. Then again with the new ones,
                # because lines, legend and page depend on how long the texts are.
                with _own_texts.looking() as seen, warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    function(*args, **words)
                with _own_texts.changing(mine, soft, seen):
                    return function(*args, **words)

        kind = inspect.Parameter.KEYWORD_ONLY
        more = [
            inspect.Parameter(w, kind, default=None, annotation=_type(w))
            for w in shared
        ]
        call.__signature__ = whole.replace(  # type: ignore[attr-defined]
            parameters=[*own.values(), *more]
        )
        lines = [f"    {w}: {says[w]}" for w in shared]
        doc = inspect.cleandoc(function.__doc__ or "")
        doc = re.sub(r"\n    \*\*words: .*(?:\n        .*)*", "", doc)
        call.__doc__ = "\n".join([doc, "", "Shared parameters:", *lines])
        return cast(F, call)

    return wrap


# ---- matplotlib, only when it is needed


@contextmanager
def settings() -> Iterator[None]:
    """Our settings of matplotlib, for a moment. Those of the user come back."""
    from matplotlib import rc_context

    with rc_context(_look()):
        yield


@contextmanager
def _fonts_in_files() -> Iterator[None]:
    """TrueType letters in a PDF file. Many readers of files refuse Type 3 letters.

    matplotlib writes them when the file is closed, so `settings` during the drawing
    is not enough.
    """
    from matplotlib import rc_context

    with rc_context({"pdf.fonttype": 42}):
        yield


@functools.cache
def _look() -> Any:
    from matplotlib import rcParamsDefault
    from matplotlib.font_manager import fontManager

    ours = (
        "axes.", "xtick.", "ytick.", "font.", "text.", "lines.", "patch.", "legend.",
        "figure.", "savefig.", "svg.", "pdf.", "hatch.", "mathtext.", "path.", "grid.",
    )  # fmt: skip
    plain = {
        k: v
        for k, v in rcParamsDefault.items()
        if k.startswith(ours) and k != "savefig.directory"
    }
    have = {f.name for f in fontManager.ttflist}
    width = 0.7
    return plain | {
        "font.family": "sans-serif",
        "font.sans-serif": [f for f in FONTS if f in have],
        "font.size": SIZE, "axes.titlesize": SIZE, "axes.labelsize": SIZE,
        "xtick.labelsize": SIZE, "ytick.labelsize": SIZE,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": width, "xtick.major.width": width, "ytick.major.width": width,
        "axes.edgecolor": INK, "axes.labelcolor": INK, "text.color": INK,
        "xtick.color": INK, "ytick.color": INK, "axes.titlelocation": "left",
        "axes.titleweight": "bold", "lines.linewidth": 1.4, "lines.markersize": 4.5,
        "hatch.linewidth": 0.6, "pdf.fonttype": 42, "svg.fonttype": "none",
        "svg.hashsalt": "tabular",
        "text.parse_math": True, "text.hinting": "none",
        "figure.max_open_warning": 0,
    }  # fmt: skip


def wide(text: str, bold: bool = False, size: float = SIZE) -> float:
    """Width of a text in points, as it will print."""
    return measured(_own_texts.printed(text), bold, size)


@functools.lru_cache(4096)
def measured(text: str, bold: bool = False, size: float = SIZE) -> float:
    """Width of exactly this text in points."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath

    font = FontProperties(
        family=_look()["font.sans-serif"], weight="bold" if bold else "normal"
    )
    # A letter at each end, because spaces at the ends have no width of their own.
    edge = TextPath((0, 0), "||", size=size, prop=font).get_extents().width
    return max(
        float(TextPath((0, 0), f"|{t}|", size=size, prop=font).get_extents().width)
        - float(edge)
        for t in text.replace("$", r"\$").split("\n")
    )


def wrapped(text: str, room: float, size: float) -> list[str]:
    """Lines that are not wider than ``room``. ``(95% CI)`` stays on one line."""
    out = [""]
    words: list[str] = []
    for part in re.findall(r"(?:\([^()]{1,17}\)|\S)+", _own_texts.printed(text)):
        words += [part] if measured(part, size=size) <= room else part.split()
    for word in words:
        more = f"{out[-1]} {word}".strip()
        if out[-1] and measured(more, size=size) > room:
            out.append(word)
        else:
            out[-1] = more
    return _own_texts.cut(text, out)


def put(
    ax: Any,
    text: str,
    x: float,
    y: float,
    dx: float = 0.0,
    dy: float = 0.0,
    *,
    across: str = "data",
    up: str = "data",
    **look: Any,
) -> Any:
    """A text at a place of the plot, moved by points. The layout makes room for it.

    ``across`` and ``up``: ``"data"``, or ``"axes"`` for 0 to 1 along the axis.
    """
    from matplotlib.transforms import blended_transform_factory

    unit = {"data": ax.transData, "axes": ax.transAxes}
    look = {"ha": "center", "va": "center", "parse_math": False, **look}
    return ax.annotate(
        text, (x, y), xycoords=blended_transform_factory(unit[across], unit[up]),
        xytext=(dx, dy), textcoords="offset points", annotation_clip=False, **look,
    )  # fmt: skip


def spread(places: Sequence[float], sizes: Sequence[float]) -> list[float]:
    """Middles of texts along a line, moved just so far that none covers another."""
    order = sorted(range(len(places)), key=lambda i: places[i])
    blocks: list[tuple[list[int], float]] = []  # texts that touch, and their start
    for i in order:
        block, start = [i], places[i] - sizes[i] / 2
        while blocks and blocks[-1][1] + sum(sizes[k] for k in blocks[-1][0]) > start:
            block = blocks.pop()[0] + block
            # Each text wants to stand at its place: the start is the mean of that.
            before = np.cumsum([0.0, *(sizes[k] for k in block[:-1])])
            wants = [places[k] - sizes[k] / 2 for k in block]
            start = float(np.mean(np.array(wants) - before))
        blocks.append((block, start))
    out = [0.0] * len(places)
    for block, start in blocks:
        for i in block:
            out[i] = start + sizes[i] / 2
            start += sizes[i]
    return out


# ---- the legend: it has its own space, above, below or beside the plot


@dataclass(frozen=True)
class Entry:
    """One line of the legend."""

    label: str
    kind: str
    """``"line"``, ``"point"`` or ``"bar"``."""
    look: Mapping[str, Any] = field(default_factory=dict)
    """Words of matplotlib for the line, the symbol or the bar."""
    cells: tuple[str, ...] = ()
    """More columns, if the legend is a small table."""


@dataclass(frozen=True)
class Section:
    entries: tuple[Entry, ...]
    title: str = ""
    heads: tuple[str, ...] = ()
    """The headings, if the legend is a small table: first the one of the names."""
    named: bool = False
    """Does the title stand there even if this is the only block?"""


KEY = {"line": 26.0, "point": 9.0, "bar": 13.0}
"""Width of the sample before the text, in points."""
GAP = 5.0


def _key(entry: Entry) -> float:
    marker = entry.look.get("marker")
    return 14.0 if entry.kind == "point" and marker == "arrow" else KEY[entry.kind]


def _entry_width(entry: Entry) -> float:
    return _key(entry) + GAP + wide(entry.label)


BOTTOM = Place()


class _Legend:
    """Places the entries, for the width that there is now. All in points."""

    def __init__(
        self, sections: Sequence[Section], room: float, place: Place = BOTTOM
    ) -> None:
        self.place = place
        # Free space around it, if it has a border or lies on the plot.
        self.edge = 6.0 if place.border or place.side == "inside" else 0.0
        room -= 2 * self.edge
        self.texts: list[tuple[float, float, str, bool, str]] = []
        self.keys: list[tuple[float, float, Entry]] = []
        self.width = self.y = 0.0
        named = len(sections) > 1 or any(s.named for s in sections)
        left = max((wide(s.title, True) for s in sections), default=0) if named else 0
        left = left + 10 if left else 0
        for section in sections:
            if named and section.title:
                self._text(0, section.title, True)
            if section.heads:
                self._table(section, left)
            else:
                self._flow(section.entries, left, max(room - left, 1))
        self.width += 2 * self.edge
        self.height = self.y + 2 * self.edge

    def _text(self, x: float, text: str, bold: bool = False, ha: str = "left") -> None:
        self.texts.append((x, self.y, text, bold, ha))
        if ha == "left":
            self.width = max(self.width, x + wide(text, bold))

    @contextmanager
    def _row(self, entries: Sequence[Entry]) -> Iterator[None]:
        """A row is as high as its name with the most lines."""
        more = 0.6 * SIZE * (max(lines_of([e.label]) for e in entries) - 1)
        self.y += more
        yield
        self.y += STEP + more

    def _one(self, x: float, entry: Entry) -> None:
        self.keys.append((x, self.y, entry))
        self._text(x + _key(entry) + GAP, entry.label)

    def _flow(self, entries: Sequence[Entry], left: float, room: float) -> None:
        between = 14.0
        widths = [_entry_width(e) for e in entries]
        if self.place.columns or self.place.rows:
            self._grid(entries, left, widths, between)
            return
        if sum(widths) + between * (len(widths) - 1) <= room:
            x = left
            with self._row(entries):
                for entry, width in zip(entries, widths, strict=True):
                    self._one(x, entry)
                    x += width + between
            return
        cell = max(widths) + between
        many = max(1, int((room + between) // cell))
        many = -(-len(entries) // -(-len(entries) // many))  # no nearly empty last line
        for i in range(0, len(entries), many):
            with self._row(row := entries[i : i + many]):
                for j, entry in enumerate(row):
                    self._one(left + j * cell, entry)

    def _grid(
        self, entries: Sequence[Entry], left: float, widths: Sequence[float],
        between: float,
    ) -> None:  # fmt: skip
        """As many columns or rows as the user wrote. Read from left to right."""
        many = self.place.columns or -(-len(entries) // (self.place.rows or 1))
        columns = [max(widths[j::many]) for j in range(min(many, len(entries)))]
        for i in range(0, len(entries), many):
            x = left
            row = entries[i : i + many]
            with self._row(row):
                for entry, width in zip(row, columns, strict=False):
                    self._one(x, entry)
                    x += width + between

    def _table(self, section: Section, left: float) -> None:
        rows = section.entries
        at = left + max(
            [_entry_width(e) for e in rows] + [wide(section.heads[0], True)]
        )
        self._text(left, section.heads[0], True)
        places = []
        for i, head in enumerate(section.heads[1:]):
            width = max([wide(head, True)] + [wide(e.cells[i]) for e in rows])
            places.append(at + 16 + width / 2)
            self._text(places[-1], head, True, "center")
            at += 16 + width
        self.width = max(self.width, at)
        self.y += STEP
        for entry in rows:
            with self._row([entry]):
                self._one(left, entry)
                for x, cell in zip(places, entry.cells, strict=True):
                    self._text(x, cell, ha="center")

    def paint(self, page: Any, x: float, top: float) -> None:
        """``x``, ``top``: the upper left corner, in points from the lower left."""
        if self.edge:
            page.own_box(x, top - self.height, self.width, self.height, self.place)
        x, top = x + self.edge, top - self.edge
        for dx, dy, text, bold, ha in self.texts:
            page.own_text(x + dx, top - dy - STEP / 2, text, bold, ha)
        for dx, dy, entry in self.keys:
            page.own_key(x + dx, top - dy - STEP / 2, entry)


PAD = 5.0
"""Free edge around everything, in points."""
APART = {"top": 6.0, "bottom": 12.0}
"""Between the legend and the plot. Below, the legend stands under the numbers too."""
LEAST = 6.5
"""A report prints no text smaller than this, if the layout can get closer instead."""
CLOSER = 0.85
"""So much closer than on their own page can the lines of a figure stand."""
ON_A_PAGE = 20
"""So many rows can still be read when a report prints the page smaller."""


def even_pages(rows: int, most: int = ON_A_PAGE) -> int:
    """How many rows a page gets, so that no page is nearly empty."""
    rows = max(rows, 1)
    return -(-rows // -(-rows // most))


def _split(notes: Sequence[str]) -> tuple[list[str], list[str]]:
    """The notes, and that on the abbreviations."""
    last = [n for n in notes if n.startswith(_abbreviations.HEADS)]
    return [n for n in notes if n not in last], last


def note_lines(notes: Sequence[str], room: float) -> list[str]:
    """One paragraph, as below a figure in a journal, and then the abbreviations."""
    return [
        text
        for part in _split(notes)
        if part
        for text in wrapped(" ".join(part), room, SMALL)
    ]


@functools.cache
def _page_class() -> Any:
    from matplotlib.figure import Figure as Plain
    from matplotlib.lines import Line2D
    from matplotlib.patches import Rectangle
    from matplotlib.text import Text

    class Page(Plain):
        """A figure that keeps our look, whoever draws it, and at any size."""

        sections: Sequence[Section] = ()
        place: Place = BOTTOM
        notes: Sequence[str] = ()
        hooks: Sequence[Callable[[], None]] = ()
        """Called when the places are known, before each drawing."""
        made: tuple[float, float] | None = None
        """The size for which the figure was made. ``None``: not finished."""
        in_points = False
        closer = CLOSER

        def savefig(self, fname: Any, *, dpi: Any = "figure", **more: Any) -> None:
            """A report can print a page smaller than it is.

            Then the texts get smaller too, else the rows would run into each other.
            """
            with _fonts_in_files():
                self._save(fname, dpi, more)

        def _save(self, fname: Any, dpi: Any, more: dict[str, Any]) -> None:
            now = self.get_size_inches().tolist()
            texts = [
                float(t.get_fontsize())
                for t in self.findobj(Text)
                if t.get_visible() and t.get_text().strip()
            ]
            zoom = self._zoom(now, min(texts, default=SIZE))
            if zoom == 1 or more.get("format") in ("svg", "pdf"):
                super().savefig(fname, dpi=dpi, **more)
                return
            dots = self.dpi if dpi == "figure" else dpi
            self.set_size_inches(now[0] / zoom, now[1] / zoom, forward=False)
            try:
                super().savefig(fname, dpi=dots * zoom, **more)
            finally:
                self.set_size_inches(now[0], now[1], forward=False)

        def _zoom(self, now: Sequence[float], least: float) -> float:
            """How large the texts are printed, where 1 is their own size.

            Down to `LEAST` points everything gets smaller together. Below that the
            layout gets closer, as far as its lines allow it, and then the texts.
            """
            if self.made is None:
                return 1.0
            across, down = (a / b for a, b in zip(now, self.made, strict=True))
            # A page that grew by its notes has another shape, and room for all.
            if abs(across / down - 1) > 0.01:
                return 1.0
            if self.in_points:
                return across
            if across > 0.999:
                return 1.0
            return max(across, min(LEAST / least, across / self.closer, 1.0))

        def draw(self, renderer: Any) -> None:
            from matplotlib.layout_engine import ConstrainedLayoutEngine

            with settings():
                # When a file is written, matplotlib draws twice, and takes the
                # layout away for the second time. Then all places are known.
                if isinstance(self.get_layout_engine(), ConstrainedLayoutEngine):
                    self.arrange()
                super().draw(renderer)

        def arrange(self) -> None:
            """Give legend and notes their space, and the plot the rest."""
            for one in self.__dict__.pop("_own", []):
                one.remove()
            self._own: list[Any] = []
            width, height = (72 * v for v in self.get_size_inches())
            engine = self.get_layout_engine()
            top = bottom = right = begin = PAD
            legend: _Legend | None = None
            if self.notes:
                lines = note_lines(self.notes, width - 2 * PAD)
                for i, line in enumerate(reversed(lines)):
                    y = bottom + (i + 0.5) * 1.3 * SMALL
                    self.own_text(PAD, y, line, size=SMALL)
                bottom += len(lines) * 1.3 * SMALL + 7
            if self.sections:
                place, room = self.place, width - 2 * PAD
                narrow = place.beside or place.side == "inside"
                legend = _Legend(self.sections, 1 if narrow else room, place)
                x = PAD
                if legend.width > room and (place.columns or place.rows):
                    raise InputError(
                        f"legend=: this legend needs {legend.width / 72:.1f} inches, "
                        f"the figure has {room / 72:.1f}. Write fewer columns, more "
                        "rows, or a larger size=."
                    )
                if place.side == "right":
                    right += legend.width + 10
                    x = width - legend.width - PAD
                elif place.side == "left":
                    begin += legend.width + 10
                elif place.side != "inside":
                    self._fit(engine, (PAD, PAD, PAD, PAD))
                    left = min(a.get_position().x0 for a in self.axes) * width
                    left = max(PAD, left)  # 0 for a plot without texts beside it
                    end = max(a.get_position().x1 for a in self.axes) * width
                    end = min(width - PAD, end)
                    closer = _Legend(self.sections, width - left - PAD, place)
                    if closer.width <= width - left - PAD:
                        if closer.height <= legend.height:
                            legend = closer
                    # Along the plot, as far as the page has room.
                    x = left + place.along * (end - left - legend.width)
                    x = max(PAD, min(x, width - PAD - legend.width))
                if place.side == "bottom":
                    legend.paint(self, x, bottom + legend.height)
                    bottom += legend.height + APART["bottom"]
                elif place.side == "top":
                    legend.paint(self, x, height - PAD)
                    top += legend.height + APART["top"]
                elif place.beside and place.along == 1:
                    legend.paint(self, x, height - PAD)
            self._fit(engine, (begin, bottom, right, top))
            if legend and self.place.side == "inside":
                self._inside(legend)
            elif legend and self.place.beside and self.place.along < 1:
                _, low, _, high = self._plot()
                free = high - low - legend.height
                y = low + self.place.along * free + legend.height
                legend.paint(self, x, min(max(y, PAD + legend.height), height - PAD))
            for hook in self.hooks:
                hook()

        def _plot(self) -> tuple[float, float, float, float]:
            """Left, lower, right and upper end of all plots, in points."""
            width, height = (72 * v for v in self.get_size_inches())
            all_ = [a.get_position() for a in self.axes]
            return (
                min(p.x0 for p in all_) * width, min(p.y0 for p in all_) * height,
                max(p.x1 for p in all_) * width, max(p.y1 for p in all_) * height,
            )  # fmt: skip

        def _inside(self, legend: _Legend) -> None:
            """As a position in CSS: 0.5 puts the middle of the legend in the middle."""
            apart = 6.0 if self.place.border else 0.0
            left, low, right, high = self._plot()
            left, low, right, high = (
                left + apart, low + apart, right - apart, high - apart,
            )  # fmt: skip
            x, y = self.place.point
            across, up = right - left - legend.width, high - low - legend.height
            if across < 0 or up < 0:
                raise InputError(
                    "legend=: the legend is larger than the plot. Set it outside, for "
                    'example legend="bottom", or write a larger size=.'
                )
            legend.paint(self, left + x * across, low + y * up + legend.height)

        def own_box(
            self, x: float, y: float, width: float, height: float, place: Place
        ) -> None:
            """Behind a legend with a border, or one that lies on the plot."""
            on_plot = place.side == "inside"
            box = Rectangle(
                (x / 72, y / 72), width / 72, height / 72,
                transform=self.dpi_scale_trans, linewidth=0.7,
                facecolor=(1, 1, 1, 0.85) if on_plot else "none",
                edgecolor=SOFT if place.border else "none",
            )  # fmt: skip
            self.add_artist(box)
            self._own.append(box)

        def _fit(self, engine: Any, edge: tuple[float, float, float, float]) -> None:
            width, height = (72 * v for v in self.get_size_inches())
            left, bottom, right, top = edge
            if width - left - right < 40 or height - bottom - top < 40:
                raise InputError(
                    f"size=: {width / 72:.1f} x {height / 72:.1f} inches is too small. "
                    "Legend and notes leave no room for the plot."
                )
            rect = (
                left / width, bottom / height,
                1 - (left + right) / width, 1 - (bottom + top) / height,
            )  # fmt: skip
            engine.set(rect=rect, w_pad=0, h_pad=0, wspace=0.04, hspace=0.04)
            with warnings.catch_warnings():
                warnings.filterwarnings("error", message=".*collapsed to zero")
                try:
                    engine.execute(self)
                except UserWarning:  # the texts would lie over each other
                    raise InputError(
                        f"size=: {width / 72:.1f} x {height / 72:.1f} inches is too "
                        "small. The texts around the plot leave no room for it. "
                        "Write a larger size=, or leave it out."
                    ) from None

        def own_text(
            self, x: float, y: float, text: str, bold: bool = False, ha: str = "left",
            size: float = SIZE, color: str = INK,
        ) -> None:  # fmt: skip
            self._own.append(
                self.text(
                    x / 72, y / 72, text, transform=self.dpi_scale_trans, ha=ha,
                    va="center_baseline", weight="bold" if bold else "normal",
                    size=size, color=color, parse_math=False,
                )
            )  # fmt: skip

        def own_key(self, x: float, y: float, entry: Entry) -> None:
            """The sample of a line, a symbol or a bar."""
            size = KEY[entry.kind]
            look = dict(entry.look)
            one: Any
            if entry.kind == "bar":
                box = ((x / 72, (y - 3.6) / 72), size / 72, 7.2 / 72)
                one = Rectangle(*box, **look)
                see_hatch(one)
            else:
                xs = [x, x + size / 2, x + size] if entry.kind == "line" else [x + 4.5]
                if look.get("marker") == "arrow":
                    xs = [x]
                look = drawn_marker(look)
                if entry.kind == "line" and look.get("marker"):
                    look["markevery"] = [1]
                one = Line2D([v / 72 for v in xs], [y / 72] * len(xs), **look)
            one.set_transform(self.dpi_scale_trans)
            self._own.append(self.add_artist(one))

    return Page


def see_hatch(patch: Any) -> None:
    """Give the lines of a pattern a color that can be seen on its filling."""
    from matplotlib.colors import to_hex, to_rgba

    if not patch.get_hatch():
        return
    color = hatch_color(to_hex(patch.get_facecolor()))
    if hasattr(patch, "set_hatchcolor"):
        patch.set_hatchcolor(color)
    else:  # an older matplotlib
        patch._hatch_color = to_rgba(color)


ARROW = 24.0


@functools.cache
def _arrow() -> Any:
    from matplotlib.path import Path as Shape

    # It starts at the day and points to the right. The largest number is 1, so
    # matplotlib draws it half as long as the size of the marker.
    corners = [
        (0, 0.05), (0.55, 0.05), (0.55, 0.26), (1, 0), (0.55, -0.26), (0.55, -0.05),
        (0, -0.05), (0, 0.05),
    ]  # fmt: skip
    return Shape(corners, closed=True)


def drawn_marker(look: Mapping[str, Any]) -> dict[str, Any]:
    """Words of matplotlib for a symbol, with our arrow and sizes that look equal."""
    out = dict(look)
    marker = out.get("marker")
    if str(marker).startswith(OPEN):
        marker = str(marker).removeprefix(OPEN)
        out |= {
            "marker": marker, "markerfacecolor": "white",
            "markeredgecolor": out["color"], "markeredgewidth": 1.1,
        }  # fmt: skip
    if marker == "arrow":
        out |= {"marker": _arrow(), "markersize": ARROW, "markeredgewidth": 0.7}
        if out.get("markerfacecolor") != "white":
            out["markeredgecolor"] = out.get("markerfacecolor")
    elif marker is not None:
        size = out.get("markersize", 5.5)
        out["markersize"] = size * SCALE.get(str(marker), 1.0)
    return out


STROKES = ("|", "_", "+", "x", ".", ",", "1", "2", "3", "4")
"""Symbols without an inside."""


def point_look(
    marker: str, color: str, fill: bool = True, ring: bool = True
) -> dict[str, Any]:
    """A symbol: full with a thin white ring, or empty."""
    if marker in STROKES:
        edge, face, width = color, color, 1.4
    elif fill:
        edge, face, width = ("white" if ring else color), color, 0.6
    else:
        edge, face, width = color, "white", 1.1
    return {
        "linestyle": "none", "marker": marker, "markersize": 6.4 if fill else 5.6,
        "markerfacecolor": face, "markeredgecolor": edge, "markeredgewidth": width,
        "color": color,
    }  # fmt: skip


def bar_look(style: Style) -> dict[str, Any]:
    return {
        "facecolor": style.fill, "edgecolor": EDGE, "linewidth": 0.5,
        "hatch": style.hatch,
    }  # fmt: skip


# ---- the draft


SECOND = 34.0
"""Height of a second axis with its label, in points."""


class Draft:
    """A figure while it is made."""

    def __init__(
        self,
        name: str,
        words: Mapping[str, Any],
        data: Data | None = None,
        *,
        size: tuple[float, float] = (WIDE, HIGH),
        notes: Sequence[str] = (),
    ) -> None:
        self.name, self.data, self.notes = name, data, list(notes)
        self.size = _checked_size(words.get("size")) or size
        self.x = _axes.read_axis(words.get("x_axis"), "x_axis")
        self.y = _axes.read_axis(words.get("y_axis"), "y_axis")
        self.second = {
            w: _axes.read_second(words.get(f"{w}2_axis"), f"{w}2_axis") for w in "xy"
        }
        self.border = words.get("border") or False
        if not isinstance(self.border, bool):
            raise InputError(f"border=: write True or False, not {self.border!r}.")
        self.size_said = words.get("size") is not None
        self.ranks = False
        """Do the visits stand at equal distances? Then their places are no times."""
        self._second: dict[tuple[Any, str], Any] = {}
        """The second axes that are drawn, by the first and ``"x"`` or ``"y"``."""
        self._at_right: set[Any] = set()
        """The last plot of each row."""
        self.lines = {
            "x": _axes.read_lines(words.get("x_lines"), "x_lines"),
            "y": _axes.read_lines(words.get("y_lines"), "y_lines"),
        }
        self.dated: dict[str, bool | None] = {"x": None, "y": None}
        """Does this axis hold dates, or numbers? ``None``: nobody knows yet."""
        self._hours: set[str] = set()
        """Axes of dates with a time."""
        self._empty: set[str] = set()
        """Axes with a column that could hold dates, if it held anything."""
        self._lines_dated = {
            w: _axes.lines_hold_dates(words[f"{w}_lines"]) if self.lines[w] else None
            for w in "xy"
        }
        self.mark = words.get("decimal_mark") or "."
        one_of(self.mark, (".", ","), "decimal_mark")
        known = {} if data is None else data.labels
        self.nameless = [name for name, label in known.items() if not label]
        """Columns that the user gave an empty name in ``labels=``."""
        self.legend_place = _legend_place.read(words.get("legend"))
        self.legend_said = words.get("legend") not in (None, False)
        self.sections: list[Section] = []
        said = getattr(words.get("out_of"), "_options", {}).get("labels")
        labels = [*(said or {}).values(), *(words.get("labels") or {}).values()]
        self._labels = set(labels)
        self.grows = False
        """Does the page get higher by its legend? For figures with rows."""
        self.in_points = False
        """Is it drawn in points? Then its parts cannot get closer or further apart."""
        self.under = 0.0
        """Height of the rows of numbers below each plot, in points."""
        self.texts_above = 0
        """So many rows of texts stand between a plot and its heading."""
        self.numbers_below: list[tuple[Any, Sequence[float], list[list[Any]]]] = []
        """Of each plot: the axes, the places on it, and the texts at each of them."""
        self.later: list[Callable[[], None]] = []
        """What needs all places, so it comes last: names beside points."""
        self.across: int | None = words.get("panel_columns")
        """So many panels in a row, if the user said it."""
        for word in ("panel_columns", "per_page"):
            check_whole(words.get(word), word)
        self.closer = CLOSER
        self.date_columns: set[str] = set()
        """Columns of the numbers that hold dates."""
        self.pages: list[Any] = []
        self.tips: dict[str, str] = {}
        self._place: dict[Any, tuple[int, int, int, int]] = {}
        self._tagged: list[tuple[str, Any]] = []
        self._counted: dict[str, int] = {}
        self._at_lines: dict[tuple[Any, str], list[tuple[Any, float]]] = {}
        self._thinned: set[str] = set()
        """Labels of dates that were set when the places were known."""

    # ---- pages and panels

    @property
    def legend_beside(self) -> bool:
        """Does the legend take width from the plot?"""
        return bool(self.legend_place and self.legend_place.beside)

    def grid(self, panels: int, most: int = 3) -> tuple[int, int]:
        """How many panels stand beside each other, and how many rows they take."""
        across = max(min(panels, self.across or most), 1)
        return across, max(-(-panels // across), 1)

    def page(self, panels: Sequence[str] = ("",), columns: int = 3) -> list[Any]:
        """A new page with one axes for each panel. ``panels``: their headings."""
        across, down = self.grid(len(panels), columns)
        width, height = self.size
        if (two := self.second["x"]) and not self.size_said:
            # So the plot stays as high as without it.
            height += (SECOND if two.label else SECOND / 2) / 72
        figure = _page_class()(figsize=(width, height), layout="constrained")
        grid = figure.subplots(down, across, squeeze=False)
        out = []
        for i, ax in enumerate(grid.flat):
            if i >= len(panels):
                ax.remove()
                continue
            row, column = divmod(i, across)
            last = i + across >= len(panels)
            self._place[ax] = (row, column, int(last), across)
            if column == across - 1 or i == len(panels) - 1:
                self._at_right.add(ax)
            if panels[i]:
                above = max(self.texts_above, any(self.lines["x"].values()))
                pad = 7 + STEP * above
                ax.set_title(panels[i], pad=pad, parse_math=False)
            out.append(ax)
        self.pages.append(figure)
        return out

    def hook(self, function: Callable[[], None]) -> None:
        """Do this on the last page when the places are known, at each drawing."""
        self.pages[-1].hooks = [*self.pages[-1].hooks, function]

    # ---- numbers, or dates

    def column(self, which: str, data: Data, name: str, word: str) -> Floats:
        """A column that stands on this axis. Dates make it the axis of a calendar.

        They come as numbers, the days since 1970. An axis holds dates or numbers, so
        all columns of an axis must agree.
        """
        values, dates = _dates.read(data, name, word)
        if dates is None:
            self._empty.add(which)
        else:
            self.holds(which, dates, f"{word}: {name}")
        if dates and (values[~np.isnan(values)] % 1).any():
            self._hours.add(which)
        return values

    def holds(self, which: str, dates: bool, what: str = "") -> None:
        """What this axis holds. The words of the user must fit."""
        if self.dated[which] is (not dates):
            kinds = ("numbers", "dates")
            raise InputError(
                f"{what} holds {kinds[dates]}, but the rest of this axis holds "
                f"{kinds[not dates]}. Use dates everywhere, or days everywhere: "
                'df["day"] = df["date"] - df["start"].'
            )
        self.dated[which] = dates
        getattr(self, which).check(dates)
        if self._lines_dated[which] is (not dates):
            raise InputError(
                f"{which}_lines=: "
                + (
                    'this axis holds dates. Write {"2024-06-01": "Amendment"}.'
                    if dates
                    else 'this axis holds no dates. Write {24: "End of treatment"}.'
                )
            )

    def place_text(self, which: str, value: float, decimals: int) -> str:
        """A place on this axis as text: ``2024-06-01``, or a number."""
        if self.dated[which]:
            return _dates.text_of(value)
        return self.number(value, decimals)

    def plain_place(self, which: str, value: float) -> str:
        """The same, but a number as short as possible."""
        return _dates.text_of(value) if self.dated[which] else f"{value:g}"

    def through(self, end: Floats) -> Floats:
        """The ends of bars. A bar that ends at a date holds this whole day."""
        return np.where(end % 1 == 0, end + 1, end)

    def last(self, end: float) -> float:
        """The end of a bar as it is in the data: the reverse of `through`."""
        return end - 1 if self.dated["x"] and end % 1 == 0 else end

    # ---- axes

    def heading(self, label: str) -> str:
        """The name of an axis or a legend, without a column that has no name."""
        for name in self.nameless:
            if label == name:
                return ""
            if label.startswith(f"{name}, "):
                rest = label.removeprefix(f"{name}, ")
                return rest[:1].upper() + rest[1:]
        return label

    def only_label(self, which: str) -> str | None:
        """The label of an axis that has no numbers. Its other words are an error."""
        says: _axes.Axis = getattr(self, which)
        if more := sorted(says.said - {"label"}):
            raise InputError(
                f"{says.word}=: {more[0]!r} has no meaning here, because this axis "
                "shows subjects, not numbers."
            )
        return says.label

    def axis(
        self,
        ax: Any,
        which: str,
        low: float,
        high: float,
        label: str = "",
        *,
        unit: str = "",
        ends: str = "ticks",
        most: int = 8,
        grid: bool = True,
        percent: bool = False,
    ) -> list[float]:
        """Set limits, marks, label and the lines of the user. Gives the marks.

        ``low``, ``high``: what the data need. What the user wrote wins. ``ends``:
        ``"ticks"`` lets the axis end at a mark, ``"data"`` where the data end.
        ``grid``: light lines behind the data. ``False`` for the axis of time or
        classes under a curve, where nobody reads a value from it. ``percent``: the
        numbers are percentages already, so ``"show": "percent"`` adds only the sign.
        """
        if self.dated[which] is None:
            words = [*getattr(self, which).dates.values(), self._lines_dated[which]]
            self.holds(which, which in self._empty and any(words))
        says: _axes.Axis = getattr(self, which)
        word, dates = says.word, bool(self.dated[which])
        if says.scale == "steps":
            raise InputError(
                f'{word}=: the scale "steps" is for visits, the time axis of means '
                'and lines. Write "linear" or "log".'
            )
        says.check_log()
        small = says.minor_grid or says.minor_ticks not in (None, False)
        if self.ranks and which == "x" and small:
            raise InputError(
                f'{word}=: with "scale": "steps" there is no time between the visits, '
                "so there are no minor ticks."
            )
        lines = [v for v in self.lines[which] if np.isfinite(v)]
        nothing, need = low, high
        low, high = min([low, *lines]), max([high, *lines])
        if dates and ends == "ticks":
            # To the next start of a month, an axis would be half empty.
            room = 0.02 * (high - low) or 1.0
            low, high = low - room, high + room
        low = low if says.min is None else says.min
        high = high if says.max is None else says.max
        if says.log and low <= 0:
            raise InputError(
                f"{word}=: a log axis has no place for {low:g}. Write a "
                '"min" above 0, or leave out these values with where=.'
            )
        if not high > low:
            high = low * says.base if says.log else low + 1
        texts = None
        if says.ticks is not None:
            ticks, texts = _axes.ticks_of(
                says.ticks, low, high, f"{word}: ticks", dates
            )
            beyond = [
                t
                for t in ticks
                if (says.min is not None and t < says.min)
                or (says.max is not None and t > says.max)
            ]
            if beyond:
                raise InputError(
                    f"{word}=: the mark {self.plain_place(which, beyond[0])} lies "
                    "beyond min or max."
                )
            low, high = min(low, *ticks), max(high, *ticks)
        elif dates:
            if which == "x":  # A mark needs about half an inch.
                most = max(2, int(1.5 * self.size[0] / self._place[ax][3]))
            ticks = _dates.good_ticks(low, high, most, which in self._hours)
        elif says.log:
            if ends == "ticks":
                low, high = self._to_powers(says, low, high)
            ticks = _axes.log_ticks(low, high, says.base)
        else:
            ticks = _axes.good_ticks(low, high, most, unit)
            if ends == "ticks" and len(ticks) > 1:
                step = ticks[1] - ticks[0]
                if says.min is None:
                    low = float(np.floor(round(low / step, 9)) * step)
                if says.max is None:
                    high = float(np.ceil(round(high / step, 9)) * step)
                ticks = _axes.good_ticks(low, high, round((high - low) / step), unit)
        # A line on the edge would lie on the axis itself, where nobody can see it.
        # An axis that begins at 0 ends there: the line at 0 is the axis.
        if says.min is None and low in lines and not low == 0 == nothing:
            low = low / (high / low) ** 0.04 if says.log else low - 0.04 * (high - low)
        if self.border and which == "y" and says.max is None and high == need:
            # A curve at 100% would lie on the line around the plot.
            room = (high / low) ** 0.03 if says.log else 0.03 * (high - low)
            high = high * room if says.log else high + room
        own = texts is not None
        if texts is None and dates:
            texts = self._calendar_texts(which, ticks)
        elif texts is None:
            if percent and says.show == "percent":
                texts = [f"{t}%" for t in _axes.tick_texts(ticks, mark=self.mark)]
            else:
                texts = _axes.tick_texts(ticks, says.show, self.mark, says.base)
            if says.log and says.show == "number":
                texts = [_axes.plain_text(v, self.mark) for v in ticks]
        self._set(ax, which, says, (low, high), ticks, texts, label)
        if dates and not own:
            self.hook(lambda: self._thin(ax, which, ticks))
        minor: list[float] = []
        if small:
            minor = _axes.minor_ticks(says, ticks, low, high, unit, dates)
            _set_minor(ax, which, minor)
        if grid or says.minor_grid if says.grid is None else says.grid:
            ax.set_axisbelow(True)
            ax.grid(True, axis=which, color=GRID, lw=0.6)
        if says.minor_grid:
            ax.set_axisbelow(True)
            ax.grid(True, which="minor", axis=which, color=GRID, lw=0.3)
        if word == f"{which}_axis":
            self._draw_second(
                ax, which, (low, high), (ticks, texts, minor), dates and not own, most
            )
        self._draw_lines(ax, which, low, high)
        return ticks

    def own_numbers(self, ax: Any) -> None:
        """This panel has another scale, so its numbers stand beside it."""
        ax.tick_params(axis="y", labelleft=True)
        if one := self._second.get((ax, "y")):
            one.tick_params(axis="y", labelright=True)

    def _draw_second(
        self, ax: Any, which: str, limits: tuple[float, float],
        first: tuple[Sequence[float], Sequence[str], Sequence[float]], thin: bool,
        most: int,
    ) -> None:  # fmt: skip
        """The axis at the other side: the same places, perhaps in another unit."""
        two = self.second[which]
        if two is None:
            return
        says: _axes.Axis = getattr(self, which)
        dates = bool(self.dated[which])
        ticks, texts, minor = first
        if two.other_unit and (dates or (self.ranks and which == "x")):
            why = (
                "this axis holds dates" if dates
                else 'with "scale": "steps" the visits stand at equal distances'
            )  # fmt: skip
            raise InputError(
                f'{two.word}=: {why}, so there is no other unit. Leave out "multiply" '
                'and "add".'
            )
        if two.other_unit or two.ticks is not None:
            low, high = (two.value(v) for v in limits)
            own = None
            if two.ticks is not None:
                values, own = _axes.ticks_of(
                    two.ticks, low, high, f"{two.word}: ticks", dates
                )
            elif says.log and not two.add:
                values = _axes.log_ticks(low, high, says.base)
            else:
                values = _axes.good_ticks(low, high, most)
            near = 1e-9 * (high - low)
            for v in values:
                if not low - near <= v <= high + near:
                    raise InputError(
                        f"{two.word}=: the mark {self.plain_place(which, v)} lies "
                        "beyond the axis."
                    )
            ticks, minor = [two.place(v) for v in values], []
            thin = dates and own is None
            if own is not None:
                texts = own
            elif dates:
                texts = self._calendar_texts(which, ticks)
            elif says.log and not two.add:
                texts = [_axes.plain_text(v, self.mark) for v in values]
            else:
                texts = _axes.tick_texts(values, mark=self.mark)
        one = getattr(ax, f"secondary_{which}axis")("top" if which == "x" else "right")
        getattr(one, f"set_{which}ticks")(ticks, texts)
        _set_minor(one, which, minor)
        for text in getattr(one, f"get_{which}ticklabels")():
            text.set_parse_math("$" in text.get_text() and says.show == "power")
        shown = self._place[ax][0] == 0 if which == "x" else ax in self._at_right
        if shown:
            getattr(one, f"set_{which}label")(two.label, parse_math=False)
        else:
            one.tick_params(axis=which, labeltop=False, labelright=False)
        self._second[ax, which] = one
        if thin:
            self.hook(lambda: self._thin(ax, which, ticks, one))

    def beyond_second(self, ax: Any, which: str) -> float:
        """How much room the second axis takes beside the plot, in points."""
        one = self._second.get((ax, which))
        if one is None:
            return 0.0
        axis = getattr(one, f"{which}axis")
        texts = [t.get_text() for t in axis.get_majorticklabels()]
        label = axis.get_label().get_text()
        if which == "x":
            size = max((lines_of([t]) for t in texts), default=0) * 1.2 * SIZE
        else:
            size = max(map(wide, texts), default=0.0)
        if label:
            size += 4 + lines_of([label]) * 1.2 * SIZE
        return size + 7

    def _calendar_texts(
        self, which: str, ticks: Sequence[float], places: Sequence[float] = ()
    ) -> list[str]:
        """The texts of dates. ``places``: in points, to leave out what has no room."""
        says: _axes.Axis = getattr(self, which)
        turn = slice(None, None, -1 if says.reverse else 1)
        between = "\n" if which == "x" else " "
        if not len(places):
            return _dates.tick_texts(ticks[turn], says.format, between)[turn]

        def size(text: str) -> float:
            if which == "x":
                return wide(text) + 5
            return 1.3 * SIZE * (text.count("\n") + 1)

        return _dates.fitting(ticks[turn], says.format, places[turn], size, between)[
            turn
        ]

    def _thin(
        self, ax: Any, which: str, ticks: Sequence[float], second: Any = None
    ) -> None:
        """Now that the places are known: no date lies on another."""
        axis = getattr(second or ax, f"{which}axis")
        now = [t.get_text() for t in axis.get_majorticklabels()]
        i = 0 if which == "x" else 1
        ends = ax.get_xlim()[0], ax.get_ylim()[0]
        dots = 72 / ax.figure.dpi
        places = [
            float(ax.transData.transform((v, ends[1]) if i == 0 else (ends[0], v))[i])
            * dots
            for v in ticks
        ]
        every = self._calendar_texts(which, ticks)
        new = self._calendar_texts(which, ticks, places)
        # Texts that the user wrote, with texts= or in matplotlib, stay as they are.
        if now != new and len(now) == len(every) and {*now} <= {*every, *self._thinned}:
            self._thinned |= {*new}
            axis.set_ticklabels(new)

    def _to_powers(
        self, says: _axes.Axis, low: float, high: float
    ) -> tuple[float, float]:
        a, b = (np.log([low, high]) / np.log(says.base)).round(9)
        if says.min is None:
            low = float(says.base ** np.floor(a))
        if says.max is None:
            high = float(says.base ** np.ceil(b))
        return low, max(high, low * says.base) if says.max is None else high

    def _set(
        self, ax: Any, which: str, says: _axes.Axis, limits: tuple[float, float],
        ticks: Sequence[float], texts: Sequence[str], label: str,
    ) -> None:  # fmt: skip
        from matplotlib.ticker import NullLocator

        if says.log:
            getattr(ax, f"set_{which}scale")("log", base=says.base)
        low, high = limits
        getattr(ax, f"set_{which}lim")(*((high, low) if says.reverse else (low, high)))
        getattr(ax, f"set_{which}ticks")(ticks, texts)
        getattr(ax, f"{which}axis").set_minor_locator(NullLocator())
        _, column, last_row, _ = self._place[ax]
        shown = last_row if which == "x" else column == 0
        label = self.heading(label) if says.label is None else says.label
        if shown:
            getattr(ax, f"set_{which}label")(label, parse_math=False)
        else:
            ax.tick_params(axis=which, labelbottom=which != "x", labelleft=which != "y")

    def _draw_lines(self, ax: Any, which: str, low: float, high: float) -> None:
        dashed: Any = (0, (4, 3))
        for at, text in sorted(self.lines[which].items()):
            if not low <= at <= high:
                place = self.plain_place(which, at)
                raise InputError(f"{which}_lines=: {place} lies beyond the axis.")
            draw = ax.axvline if which == "x" else ax.axhline
            draw(at, color=SOFT, lw=0.8, ls=dashed, zorder=2.6)
            self.line_text(ax, which, at, text)

    def line_text(self, ax: Any, which: str, at: float, text: str) -> None:
        """The text of a line, only at the outer panels."""
        row, column, _, across = self._place[ax]
        if not text:
            return
        text = text.replace("-", "\N{MINUS SIGN}", 1) if text[0] == "-" else text
        if (which == "y" and column == across - 1) or (which == "x" and row == 0):
            self.at_line(ax, which, at, text)

    def at_line(self, ax: Any, which: str, at: float, text: str) -> None:
        """The text of a line, at its end. Texts of near lines move apart."""
        more = self.beyond_second(ax, which)
        if which == "x":
            one = put(ax, text, at, 1, 0, 3 + more, up="axes", va="bottom")
        else:
            one = put(
                ax, text, 1, at, 4 + more, 0, across="axes", ha="left", linespacing=1.25
            )
        texts = self._at_lines.setdefault((ax, which), [])
        texts.append((one, at))
        if len(texts) == 2:
            self.hook(lambda: _move_apart(ax, which, texts, more))

    # ---- drawing, with a count of what is drawn

    def count(self, name: str, number: int) -> None:
        """So many must be drawn under this name. `finish` compares."""
        self._counted[name] = self._counted.get(name, 0) + int(number)

    def tag(self, artist: Any, name: str, tip: str | None = None) -> Any:
        """This was drawn under this name. ``tip``: text for the mouse, in HTML."""
        self._tagged.append((name, artist))
        if tip is not None:
            gid = f"tip-{len(self.tips) + 1}"
            artist.set_gid(gid)
            self.tips[gid] = tip
        return artist

    def points(
        self, ax: Any, name: str, x: Any, y: Any, look: Mapping[str, Any],
        tip: str | None = None,
    ) -> Any:  # fmt: skip
        """Symbols, or a line with symbols. Never cut at the edge of the plot."""
        look = {"zorder": 3, "clip_on": False, **drawn_marker(look)}
        (line,) = ax.plot(x, y, **look)
        return self.tag(line, name, tip)

    def note(self, text: str) -> None:
        if text and text not in self.notes:
            self.notes.append(text)

    def only_left(
        self, ax: Any, blocks: Mapping[str, Mapping[str, Sequence[str]]]
    ) -> Mapping[str, Mapping[str, Sequence[str]]]:
        """Rows below the axis: their names stand only at the left panel."""
        if not self._place[ax][1]:
            return blocks
        return {
            " " * i: {
                " " * (j + 1) + "\n" * (lines_of([name]) - 1): row
                for j, (name, row) in enumerate(rows.items())
            }
            for i, rows in enumerate(blocks.values())
        }

    def tells(self, names: Sequence[str]) -> bool:
        """Does the legend name the groups? One group only if the user asks for it."""
        return len(names) > 1 or (
            self.legend_said and [*names] not in (["All"], ["All subjects"])
        )

    def legend(
        self, entries: Sequence[Entry], title: str = "", heads: Sequence[str] = (),
        named: bool = False, panel: bool = False,
    ) -> None:  # fmt: skip
        """One block of the legend. Several blocks stand below each other.

        ``panel``: the title is the name of a panel, and the groups are the same in
        each block.
        """
        if entries:
            place = self.legend_place
            if heads and place and (place.rows or (place.columns or 1) > 1):
                raise InputError(
                    "legend=: a legend with numbers has one row for each group. For "
                    '"columns" or "rows", also write legend_numbers=False.'
                )
            named, title = named or title in self._labels, self.heading(title)
            own = place.title if place else None
            if own is not None:
                if heads or (panel and own):
                    heads = (own, *heads[1:])
                elif not (panel or self.sections):
                    named, title = bool(own), own
            if self.legend_place and len(entries) > len(LINES):
                looks = [repr(sorted((k, str(v)) for k, v in e.look.items()))
                         for e in entries]  # fmt: skip
                if len({*looks}) < len(looks):
                    self.note(
                        f"{len(entries)} groups are too many to tell all of them "
                        "apart: some have the same look."
                    )
            self.sections.append(Section(tuple(entries), title, tuple(heads), named))

    def number(self, value: float, decimals: int) -> str:
        """A number as text, rounded as in the tables."""
        return _axes.signed(rounded(value, decimals), self.mark)

    def interval(self, low: float, high: float, decimals: int) -> str:
        between = "; " if self.mark == "," else ", "
        return between.join(self.number(v, decimals) for v in (low, high))

    def local(self, text: str) -> str:
        """The text of a cell of our tables, with the decimal mark of the figure."""
        return text if self.mark == "." else with_comma(text)

    # ---- the end

    def finish(
        self, rows: Sequence[Mapping[str, Any]], alt: str = "", *,
        x: Sequence[str] = (), y: Sequence[str] = (),
    ) -> Figure:  # fmt: skip
        """Compare what is drawn with what was counted, and give the figure.

        ``x``, ``y``: the columns of ``rows`` that hold places on this axis. They are
        dates in ``.numbers``, if the axis holds dates.
        """
        from matplotlib.patches import Patch

        for function in self.later:
            function()
        if self.legend_place and self.legend_place.title and not self.sections:
            raise InputError(
                'legend=: this figure has no legend, so it can have no "title".'
            )
        for which, two in self.second.items():
            if two and not any(w == which for _, w in self._second):
                raise InputError(
                    f"{two.word}=: has no meaning here, because this axis shows names, "
                    "not numbers."
                )
        if self.border:
            self._close()
        for ax in [ax for ax, which in self._second if which == "x"]:
            if text := ax.get_title("left"):  # The heading goes above the second axis.
                pad = ax.titleOffsetTrans.get_matrix()[1, 2] * 72 / ax.figure.dpi
                pad += self.beyond_second(ax, "x")
                ax.set_title(text, loc="left", pad=pad, parse_math=False)
        self._compare()
        self._hide_outside()
        if _own_texts.wanted():
            _own_texts.put_in(self)
        for page in self.pages:
            page.sections = self.sections if self.legend_place else ()
            page.place = self.legend_place or BOTTOM
            if self.grows and page.sections and page.place.side in APART:
                width, height = page.get_size_inches()
                room = 72 * width - 2 * PAD
                more = _Legend(page.sections, room, page.place).height / 72
                more += APART[page.place.side] / 72
                page.set_size_inches(width, height + more, forward=False)
            for one in page.findobj(Patch):
                see_hatch(one)
            page.made = tuple(float(v) for v in page.get_size_inches())
            page.in_points, page.closer = self.in_points, self.closer
        self._leave_out()
        self._explain()
        rows = [dict(r) for r in rows]
        self.date_columns = {
            *(x if self.dated["x"] else ()),
            *(y if self.dated["y"] else ()),
        }
        for name in self.date_columns:
            dates = _dates.objects([r[name] for r in rows])
            for row, date in zip(rows, dates, strict=True):
                row[name] = date
        return Figure(self, rows, alt)

    def _close(self) -> None:
        """A line around each plot."""
        for ax in (a for page in self.pages for a in page.axes):
            for side, spine in ax.spines.items():
                spine.set_visible(True)
                ends = ax.get_ylim() if side in ("left", "right") else ax.get_xlim()
                spine.set_bounds(*sorted(ends))

    def _leave_out(self) -> None:
        """Numbers below the axis that would touch: a time goes, in all rows."""
        if not self.numbers_below:
            return
        ax, at, _ = self.numbers_below[0]
        every = [cells for _, _, cells in self.numbers_below]
        sizes = [
            max(wide(t.get_text()) for cells in every for t in cells[i])
            for i in range(len(at))
        ]
        around = 72 * self.size[0] / self._place[ax][3]
        if self.x.log or self.legend_beside or sum(sizes) + 5 * len(at) > 0.4 * around:
            for page in self.pages:
                page.draw_without_rendering()
            dots = 72 / ax.figure.dpi
            low = ax.get_ylim()[0]
            places = [float(ax.transData.transform((v, low))[0]) * dots for v in at]
            if gone := _too_close(places, sizes):
                for t in (t for cells in every for i in gone for t in cells[i]):
                    t.set_text("")
                names = [self.plain_place("x", at[i]) for i in gone]
                what = ", ".join(names) if len(names) < 9 else f"{len(names)} times"
                self.note(
                    _own_texts.new(
                        "Not shown because of limited space: the numbers below the "
                        f"axis at {what}."
                    )
                )

    def _explain(self) -> None:
        """The abbreviations that the figure prints, as the last note."""
        from matplotlib.text import Text

        texts = [t.get_text() for page in self.pages for t in page.findobj(Text)]
        for one in self.sections:
            texts += [one.title, *one.heads]
            texts += [t for e in one.entries for t in (e.label, *e.cells)]
        last = _own_texts.new(_abbreviations.of_figure(texts, self.notes))
        self.notes = [n for n in self.notes if not n.startswith(_abbreviations.HEADS)]
        if last:
            self.notes.append(last)

    def _compare(self) -> None:
        drawn: dict[str, int] = {}
        for name, artist in self._tagged:
            drawn[name] = drawn.get(name, 0) + _how_many(artist)
        for name in {**self._counted, **drawn}:
            have, want = drawn.get(name, 0), self._counted.get(name, 0)
            if have != want:
                raise SummaryError(
                    f"{self.name}(): {want} of {name!r} were counted, but {have} are "
                    "drawn. This is a mistake in tabsummary. Please report it."
                )

    def _hide_outside(self) -> None:
        """Symbols beyond an axis that the user made shorter: hide, and say so."""
        gone: dict[str, int] = {}
        for name, artist in self._tagged:
            if not hasattr(artist, "get_xydata") or artist.get_clip_on():
                continue
            x, y = (np.array(v, float) for v in artist.get_data())
            (x0, x1), (y0, y1) = (
                sorted(v) for v in (artist.axes.get_xlim(), artist.axes.get_ylim())
            )
            slack = 1e-9
            out = (
                (x < x0 - slack)
                | (x > x1 + slack)
                | (y < y0 - slack)
                | (y > y1 + slack)
            )
            if out.any():
                gone[name] = gone.get(name, 0) + int(out.sum())
                artist.set_data(np.where(out, np.nan, x), np.where(out, np.nan, y))
        for name, number in gone.items():
            what = "1 symbol" if number == 1 else f"{number} symbols"
            head = name.capitalize() if name.islower() else name
            self.note(f"{head}: {what} outside the axis range not shown.")


def _set_minor(ax: Any, which: str, places: Sequence[float]) -> None:
    """Short marks without a number. A log axis would print some."""
    from matplotlib.ticker import NullFormatter

    getattr(ax, f"set_{which}ticks")(places, minor=True)
    getattr(ax, f"{which}axis").set_minor_formatter(NullFormatter())


def _move_apart(
    ax: Any, which: str, texts: Sequence[tuple[Any, float]], more: float = 0.0
) -> None:
    """Now that the places are known: no text of a line lies on another."""
    i = 0 if which == "x" else 1
    dots = 72 / ax.figure.dpi
    ends = ax.get_xlim()[0], ax.get_ylim()[0]
    places = []
    for _, at in texts:
        place = (at, ends[1]) if which == "x" else (ends[0], at)
        places.append(float(ax.transData.transform(place)[i]) * dots)
    said = [one.get_text() for one, _ in texts]
    if which == "x":
        sizes = [wide(t) + 8 for t in said]
    else:
        sizes = [1.25 * SIZE * (t.count("\n") + 1) + 2 for t in said]
    for (one, _), old, new in zip(texts, places, spread(places, sizes), strict=True):
        one.xyann = (new - old, 3 + more) if which == "x" else (4 + more, new - old)


def _how_many(artist: Any) -> int:
    """Points of a line, or 1 for a bar."""
    if hasattr(artist, "get_xydata"):
        return int(
            np.isfinite(np.asarray(artist.get_xydata(), float)).all(axis=1).sum()
        )
    return 1


def _checked_size(size: Any) -> tuple[float, float] | None:
    if size is None:
        return None
    ok = isinstance(size, Sequence) and len(size) == 2
    if not ok or not all(isinstance(v, int | float) and 1 <= v <= 60 for v in size):
        raise InputError(
            f"size=: write width and height in inches, (7.2, 3.9), not {size!r}."
        )
    return float(size[0]), float(size[1])


# ---- text around the plot


def rows_below(
    ax: Any, blocks: Mapping[str, Mapping[str, Sequence[str]]], at: Sequence[float],
    under: float = 0.0,
) -> list[list[Any]]:  # fmt: skip
    """Small tables below the axis. Each number stands exactly under its mark.

    ``blocks``: the heading, then the name of each row with its texts. Set the axis
    before, because its label decides where the first row stands. ``under``: how much
    longer the names of the ticks are than their lines, if they stand upright. Gives
    the texts at each mark.
    """
    from matplotlib import rcParams

    label = ax.get_xlabel()
    first = min(at) if not ax.xaxis_inverted() else max(at)
    heads = [t.get_text().count("\n") + 1 for t in ax.get_xticklabels()] or [1]
    y = -(rcParams["xtick.major.size"] + rcParams["xtick.major.pad"])
    y -= max(heads) * SIZE * 1.2 + under
    if label:
        y -= rcParams["axes.labelpad"] + (label.count("\n") + 1) * SIZE * 1.2
    y += 0.4 * STEP - 4
    texts = [r[0] for rows in blocks.values() for r in rows.values()]
    left = -(max(map(wide, texts), default=0) / 2 + 9)
    # A longer heading goes on to the right, where its line is empty.
    names = [name for rows in blocks.values() for name in rows]
    room = max(wide(AT_RISK["censored"], True), *map(wide, names))
    out: list[list[Any]] = [[] for _ in at]
    for title, rows in blocks.items():
        y -= STEP
        side, start = ("right", left)
        if wide(title, True) > room:
            side, start = "left", left - room
        put(ax, title, first, 0, start, y, up="axes", ha=side, weight="bold")
        for name, values in rows.items():
            more = 0.6 * SIZE * (lines_of([name]) - 1)  # half of its other lines
            y -= 1.4 * SIZE + more
            put(ax, name, first, 0, left, y, up="axes", ha="right")
            for i, (place, value) in enumerate(zip(at, values, strict=True)):
                out[i].append(put(ax, value, place, 0, 0, y, up="axes"))
            y -= more
        y -= 2
    return out


def _too_close(places: Sequence[float], sizes: Sequence[float]) -> list[int]:
    """Which texts go, so that every second, third ... of these has room."""
    count = len(places)
    for step in range(1, count + 1):
        stay = [*range(0, count, step)]
        if all(
            abs(places[b] - places[a]) >= (sizes[a] + sizes[b]) / 2 + 5
            for a, b in pairwise(stay)
        ):
            return [i for i in range(count) if i not in stay]
    return []


def lines_of(names: Iterable[str]) -> int:
    """How many lines the names need below each other."""
    return sum(_own_texts.printed(n).count("\n") + 1 for n in names)


AT_RISK = {
    "at risk": "Number at risk",
    "events": "Cumulative events",
    "censored": "Cumulative censored",
    "at risk (events)": "Number at risk (cumulative events)",
    "at risk (censored)": "Number at risk (cumulative censored)",
}


def check_whole(said: Any, word: str) -> None:
    if said is None or (isinstance(said, int) and said is not True and said >= 1):
        return
    raise InputError(f"{word}=: write a whole number, 1 or more, not {said!r}.")


def risk_words(said: Any, known: Iterable[str] = AT_RISK) -> dict[str, str]:
    """Read ``numbers_below=`` of a curve: ``["at risk", "events", "censored"]``.

    Gives the heading of each. In a dictionary the user writes them.
    """
    if said is False:
        return {}
    said = "at risk" if said is None or said is True else said
    many = [said] if isinstance(said, str) else [*said]
    for one in many:
        if one not in known:
            raise InputError(
                f"numbers_below=: {one!r} is not known here. "
                + nearest(one, known, "Write")
            )
    heads = {one: AT_RISK[one] for one in many}
    if isinstance(said, Mapping):
        heads = {k: str(v) for k, v in said.items()}
        if len({*heads.values()}) < len(heads):
            raise InputError("numbers_below=: give each heading another text.")
    return heads


def risk_rows(
    draft: Draft, ax: Any, curves: Mapping[str, Any], names: Sequence[str],
    ticks: Sequence[float], said: Any = None,
) -> None:  # fmt: skip
    """The numbers at risk under a curve, one row for each group of ``names``.

    ``curves``: by the name of the group; each has ``time``, ``at_risk``, ``events``
    and ``censored``, sorted by time. ``said``: what the user wrote in
    ``numbers_below=``. At risk: subjects still followed just before this time.
    """
    at = np.asarray(ticks, np.float64)

    def count(c: Any, kind: str) -> list[str]:
        if c is None:  # nobody of this group is in this panel
            return ["0"] * len(at)
        if kind == "at risk":
            here = np.searchsorted(c.time, at - 1e-9, side="left")
            many = np.append(c.at_risk, 0.0)[here]
        else:
            here = np.searchsorted(c.time, at + 1e-9, side="right")
            happened = c.events if kind == "events" else c.censored
            many = np.append(0.0, np.cumsum(happened))[here]
        return [str(int(v)) for v in many]

    def cells(c: Any, kind: str) -> list[str]:
        first, _, more = kind.rstrip(")").partition(" (")
        if not more:
            return count(c, first)
        both = zip(count(c, first), count(c, more), strict=True)
        return [f"{a} ({b})" for a, b in both]

    kinds = risk_words(said)
    if not kinds or not curves:
        return
    blocks = {
        head: {name: cells(curves.get(name), kind) for name in names}
        for kind, head in kinds.items()
    }
    if not draft.tells(names):  # one group needs no name
        blocks = {
            "": {
                head.replace(" (", "\n("): row
                for head, rows in blocks.items()
                for row in rows.values()
            }
        }
    texts = rows_below(ax, draft.only_left(ax, blocks), ticks)
    draft.numbers_below.append((ax, ticks, texts))


_NUMBERS = r"[\d\s.,;()/%<>\N{MINUS SIGN}-]*|NE|NA"


@dataclass(frozen=True)
class TextColumn:
    """One column of text beside the plot."""

    head: str
    texts: Sequence[str]
    align: str = ""
    """``"left"``, ``"center"`` or ``"right"``. If empty: text left, numbers center."""
    bold: Sequence[bool] = ()
    indent: Sequence[int] = ()

    def __post_init__(self) -> None:
        if not self.align:
            numbers = all(re.fullmatch(_NUMBERS, t) for t in self.texts)
            object.__setattr__(self, "align", "center" if numbers else "left")

    @property
    def width(self) -> float:
        cells = [
            wide(t, self._bold(i)) + self._indent(i) for i, t in enumerate(self.texts)
        ]
        return max([wide(self.head, True), *cells])

    def _bold(self, i: int) -> bool:
        return bool(self.bold and self.bold[i])

    def _indent(self, i: int) -> float:
        return 9.0 * self.indent[i] if self.indent else 0.0


def columns_beside(
    ax: Any, side: str, columns: Sequence[TextColumn], y: Sequence[float],
    gap: float = 13.0, widths: Sequence[float] | None = None,
) -> float:  # fmt: skip
    """Text columns left or right of the plot, one text for each row at height ``y``.

    ``widths``: to keep the columns equally wide on several pages. Gives how far the
    columns reach from the plot, in points.
    """
    sizes = [c.width for c in columns] if widths is None else [*widths]
    sign, edge = (-1, 0) if side == "left" else (1, 1)
    order = list(zip(columns, sizes, strict=True))
    at = gap
    for column, size in order[::-1] if side == "left" else order:
        low = -(at + size) if side == "left" else at
        x = low + {"left": 0.0, "center": size / 2, "right": size}[column.align]
        put(
            ax, column.head, edge, 1, x, 4, across="axes", up="axes",
            ha=column.align, va="bottom", weight="bold", multialignment=column.align,
        )  # fmt: skip
        for i, (text, height) in enumerate(zip(column.texts, y, strict=True)):
            put(
                ax, text, edge, height, x + column._indent(i), 0, across="axes",
                ha=column.align, weight="bold" if column._bold(i) else "normal",
            )  # fmt: skip
        at += size + gap
    return sign * (at - gap)


# ---- the finished figure


class Figure:
    """A figure, with methods to save it and to get its numbers."""

    def __init__(
        self, draft: Draft, rows: Sequence[Mapping[str, Any]], alt: str
    ) -> None:
        self._draft, self._rows = draft, [dict(r) for r in rows]
        self.alt = alt or f"{draft.name} figure"
        """What the figure shows, in words, for people who cannot see it."""

    @property
    def pages(self) -> tuple[Any, ...]:
        """The pages as ``matplotlib`` figures."""
        return tuple(self._draft.pages)

    @property
    def figure(self) -> Any:
        """The first page as a ``matplotlib`` figure."""
        return self._draft.pages[0]

    @property
    def axes(self) -> Any:
        """The ``matplotlib`` axes, for further changes.

        A list, if the figure has several panels or pages.
        """
        found = [a for page in self.pages for a in page.axes]
        return found[0] if len(found) == 1 else found

    @property
    def numbers(self) -> Any:
        """All numbers in the figure as a data frame, not rounded."""
        rows = self._rows
        names = list(dict.fromkeys(k for r in rows for k in r))
        columns = {k: [_plain(r.get(k)) for r in rows] for k in names}
        schema = {k: _kind_of(v) for k, v in columns.items()}
        for k in self._draft.date_columns & schema.keys():
            if not any(v is not None for v in columns[k]):
                schema[k] = nw.Date()
        for k, kind in schema.items():
            if kind == nw.Float64():
                columns[k] = [None if v is None else float(v) for v in columns[k]]
        data = self._draft.data
        own: Any = nw.get_native_namespace(data.frame) if data is not None else "pandas"
        if data is None or hasattr(data.native, "loc"):  # pandas has no days
            for k, kind in schema.items():
                schema[k] = nw.Datetime() if kind == nw.Date() else kind
        return nw.from_dict(columns, schema=schema, backend=own).to_native()

    frame = numbers
    """The same, under the name that `tabreport` looks for."""

    @property
    def notes(self) -> tuple[str, ...]:
        """The notes below the figure, such as excluded subjects and methods."""
        return tuple(self._draft.notes)

    # ---- files

    def save(
        self, path: str | os.PathLike[str], *, dpi: float = 300, notes: bool = True
    ) -> Path:
        """Save the figure as a PNG, PDF, SVG or HTML file.

        Several pages are saved as one PDF or HTML file, or as ``fig_1.png``,
        ``fig_2.png``. In an HTML file, the values appear when you point at them.

        Args:
            path: Path of the file. The extension sets the format.
            dpi: Resolution of a PNG file, in dots per inch.
            notes: If ``False``, the notes below the figure are left out.

        Returns:
            The path as a ``pathlib.Path``.

        Raises:
            InputError: The extension is not one of these.
        """
        path = Path(path).expanduser()
        kind = path.suffix.lower()
        if kind not in (".png", ".pdf", ".svg", ".html"):
            raise InputError(
                f"save(): {path.name!r} must end in .png, .pdf, .svg or .html."
            )
        if kind == ".html":
            path.write_text(self._html(notes), encoding="utf-8")
        elif kind == ".pdf":
            self._pdf(path, notes)
        elif len(self.pages) == 1:
            path.write_bytes(self._bytes(self.pages[0], kind[1:], dpi, notes))
        else:
            for i, page in enumerate(self.pages, 1):
                one = path.with_stem(f"{path.stem}_{i}")
                one.write_bytes(self._bytes(page, kind[1:], dpi, notes))
        return path

    @contextmanager
    def _with_notes(self, page: Any, notes: bool) -> Iterator[None]:
        """The page grows by its notes, so the plot keeps its size."""
        width, height = page.get_size_inches()
        room = 72 * width - 2 * PAD
        many = len(note_lines(self.notes, room)) if notes else 0
        if notes and self.notes:
            page.notes = self.notes
            more = (many * 1.3 * SMALL + 7) / 72
            page.set_size_inches(width, height + more, forward=False)
        try:
            with settings():
                yield
        finally:
            page.notes = ()
            page.set_size_inches(width, height, forward=False)

    def _bytes(self, page: Any, kind: str, dpi: float, notes: bool) -> bytes:
        out = io.BytesIO()
        with self._with_notes(page, notes):
            # Without a date, the same figure always gives the same file.
            when = {"Date": None} if kind == "svg" else {}
            page.savefig(out, format=kind, dpi=dpi, metadata=when)
        return out.getvalue()

    def _pdf(self, path: Path, notes: bool) -> None:
        from matplotlib.backends.backend_pdf import PdfPages

        about = {"CreationDate": None, "Title": self.alt}
        with _fonts_in_files(), PdfPages(path, metadata=about) as pdf:
            for page in self.pages:
                with self._with_notes(page, notes):
                    pdf.savefig(page)

    def _svg(self, page: Any) -> str:
        """The drawing, with a text for the mouse on each bar and symbol."""
        text = self._bytes(page, "svg", 72, False).decode()
        text = text[text.index("<svg") :]

        def add(found: re.Match[str]) -> str:
            tip = self._draft.tips.get(found[1])
            return found[0] + (f"<title>{html.escape(tip)}</title>" if tip else "")

        return re.sub(r'<g id="(tip-\d+)">', add, text)

    def _html(self, notes: bool) -> str:
        below = "".join(f"<p>{html.escape(t)}</p>" for t in self.notes) if notes else ""
        pages = "\n".join(
            f'<figure role="img" aria-label="{html.escape(self.alt)}">'
            f"{self._svg(page)}</figure>"
            for page in self.pages
        )
        return (
            '<!doctype html>\n<html lang="en">\n<meta charset="utf-8">\n'
            f"<title>{html.escape(self.alt)}</title>\n<style>{_CSS}</style>\n"
            f"{pages}\n{below}\n</html>\n"
        )

    # ---- notebooks and reports

    def _repr_png_(self) -> bytes:
        return self._bytes(self.pages[0], "png", 192, True)

    def _repr_html_(self) -> str:
        """All pages at their true size, 96 dots of the screen for one inch."""
        out = []
        for page in self.pages:
            data = base64.b64encode(self._bytes(page, "png", 192, True)).decode()
            width = round(96 * page.get_size_inches()[0])
            out.append(
                f'<img alt="{html.escape(self.alt)}" width="{width}" '
                f'style="max-width:100%;height:auto;background:#fff" '
                f'src="data:image/png;base64,{data}">'
            )
        return "<br>".join(out)

    def __tabreport__(self) -> tuple[Any, dict[str, Any]]:
        notes, last = _split(self.notes)
        return self.pages, {
            "footnotes": notes, "last_footnotes": last, "alt": self.alt,
        }  # fmt: skip

    def __repr__(self) -> str:
        width, height = self.pages[0].get_size_inches()
        many = f", {len(self.pages)} pages" if len(self.pages) > 1 else ""
        first = f"{self.alt}, {width:.3g} x {height:.3g} inches{many}"
        return "\n".join([first, *self.notes])


_CSS = (
    "body{margin:1.5rem;font:14px Arial,Helvetica,sans-serif;color:#1a1a1a;"
    "background:#fff}figure{margin:0}svg{max-width:100%;height:auto}"
    "p{margin:.3rem 0;font-size:12px;max-width:52rem}"
)


def _plain(value: Any) -> Any:
    if hasattr(value, "item"):
        value = value.item()
    return None if isinstance(value, float) and value != value else value


def _kind_of(values: Sequence[Any]) -> Any:
    kinds = {type(v) for v in values if v is not None}
    if kinds and kinds <= {bool}:
        return nw.Boolean()
    if kinds and kinds <= {int}:
        return nw.Int64()
    if kinds <= {int, float}:
        return nw.Float64()
    if kinds <= {dt.date, dt.datetime}:
        return nw.Datetime() if dt.datetime in kinds else nw.Date()
    return nw.String()
