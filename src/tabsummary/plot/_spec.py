"""What a figure shows, before anybody knows how large it is. Nothing is drawn here.

A figure function reads the data, calculates, and gives one `Spec`. The layout finds a
place for each text, and `_paint` draws.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Literal

import numpy as np

from .._data import Data, Floats, Mask
from .._groups import many

if TYPE_CHECKING:
    from ._parts import Looks

EMPTY: Floats = np.zeros(0)
SHORTEST = 2.0
"""So long is a bar at least that shows a time, in points: one day stays visible."""


@dataclass(frozen=True)
class Mark:
    """Something drawn from the data, all in the units of its panel."""

    part: str
    shape: Literal[
        "line", "points", "area", "bars", "segments", "arrows", "polygon", "text"
    ]  # fmt: skip
    """``area``: between ``y`` and ``y2`` along ``x``. ``bars``: from ``x`` to ``x2``
    and from ``y`` to ``y2``. ``segments``: from ``x, y`` to ``x2, y2``, and ``arrows``
    with a head there, or a short one to the right without ``x2``. An area or a bar
    without an end, ``inf``, goes on to the edge of the plot."""
    x: Floats = field(default_factory=lambda: EMPTY)
    y: Floats = field(default_factory=lambda: EMPTY)
    x2: Floats | None = None
    y2: Floats | None = None
    group: str = ""
    own: Mapping[str, Any] = field(default_factory=dict)
    """The look that comes from the group or the meaning."""
    steps: bool = False
    caps: float = 0.0
    """Width of the ends of segments, or length of the head of an arrow, in points."""
    caps_at: Literal["both", "end"] = "both"
    aside: float = 0.0
    """Moved to the right by so many points. Where an axis has ``places``, they are
    fewer if the places are close to each other."""
    texts: Sequence[str] = ()
    """For ``text`` one for each point, else what the mouse shows."""
    away: tuple[float, float] = (0.0, 0.0)
    """For ``text``: how far from the point, in points. A text with ``inf`` for x and y
    stands in that corner of the plot."""
    align: str = "center"
    free: bool = False
    """For ``text``: it stands where there is room beside its point. A note counts those
    without room."""
    lead: bool = False
    """For a ``free`` text at a point among others: if there is no room beside it, the
    text stands farther away, in two lines if it is long, with a line to its point."""
    must: bool = False
    """For a ``lead`` text that was asked for: if there is no other way, its line
    crosses other points."""
    open: bool = False
    """For ``bars``: an arrow shows where one goes on beyond the x axis."""
    least: Floats | None = None
    """For ``bars`` along the x axis: how long each is drawn at least, in points and
    without its outline. Else nobody would see a short one. 0 for no such rule."""
    lane: bool = False
    """For ``points`` in rows: those that would cover each other stand above each other
    in their row. For their ``text``: it stands beside its symbol, or nowhere."""
    only: Literal["", "linear", "log"] = ""
    """Drawn only on this scale of the x axis."""
    tip: str = ""
    key: str = ""
    """For what an ``add_...`` put in: its own name."""
    again: Mask | None = None
    """For ``points`` that were put in: which of them stand at a smaller group too. They
    are left out where both groups have one place."""
    about: Floats | None = None
    """The places on the axis of the groups that it belongs to, see ``Panel.widest``."""
    over: tuple[str, Mapping[str, Any]] | None = None
    """The filled part it lies on, and its look. The ink is dark or white, as can be
    seen there."""
    panel: str = ""
    """On a sheet without axes: the panel it belongs to."""
    unless: str = ""
    """Left out while this part is shown, because that shows the same values. An error
    bar is left out only where the shaded area is, and not if the user names it."""
    of: str = ""
    """For the ``text`` that names a symbol: the part of the symbol. Without it there
    is nothing to name."""
    axis: str = ""
    """For the rings of a round plot: the axis that they are a part of."""
    sizes: Floats | None = None
    """For ``points``: how much larger than usual each symbol is. 1 is as usual."""
    at_bar: Literal["", "end", "middle", "cell"] = ""
    """For ``text`` at a bar from ``x, y`` to ``x2, y2``: beyond its end, or within it
    if there is room. The numbers of bars that an axis cuts are printed also while the
    others are not. For ``points`` at an upright bar from ``y`` to ``y2``: beyond its
    end, its number and each other."""
    values: Floats | None = None
    """For ``bars`` that are cells: the number that gives each its color, see
    ``Spec.shades``. For their ``text``: the same, so that it can be read there."""
    loc: str | tuple[float, float] | None = None
    """For ``text`` without a place in the data: its corner, as that of a legend."""
    border: bool = False
    """For ``text``: a line around it, on a white ground."""
    arrow_to: tuple[float, float] | None = None
    """For ``text``: the place in the data that its arrow points at."""

    raw: Sequence[tuple[int, int] | float] = ()
    """For ``text`` that is a number: each count with what is 100%, or each value. For
    other words of ``.data_labels()``, see ``Spec.labels``."""
    around: tuple[str, str] = ("", "")
    """What stands before and behind such a number."""


@dataclass(frozen=True)
class Axis:
    """What one axis measures."""

    label: str = ""
    kind: Literal["number", "date", "names", "none"] = "number"
    low: float = 0.0
    high: float = 1.0
    """The ends of the data."""
    exact: bool = False
    """``True``: the axis ends there. ``False``: there is a little space beyond."""
    flat: bool = False
    """Bars or curves stand on the zero of this axis: no space below it."""
    unit: str = ""
    names: tuple[str, ...] = ()
    """For ``names``: they stand at 0, 1, 2."""
    places: Mapping[str, float] = field(default_factory=dict)
    """For numbers and dates: what is known only at some places, such as visits. Groups
    can stand beside each other there."""
    equal: bool = False
    """The ``places`` stand at equal distances if nothing is said."""
    texts: tuple[str, ...] = ()
    """What is printed for these names, if it is more: "Placebo (N = 86)"."""
    log: bool = False
    no_log: str = ""
    """Why this axis cannot be a log axis, and what to do instead."""
    doubling: bool = False
    """On a log axis: marks at 0.25, 0.5, 1, 2, 4, if they are not too many."""
    zero: bool = False
    """The data hold a 0. ``low`` leaves it out, because a log axis cannot show it."""
    ticks: Any = None
    most: int = 7
    grid: bool = False
    """Is the grid of this axis shown when nothing is said?"""
    reverse: bool = False
    percent: bool = False
    spread: str = ""
    """The end of the label that is about the intervals, left out without them."""
    around: float = 0.0
    """So far a box reaches beyond its place. ``limits=`` leave it whole."""
    reach: Mapping[str, float | tuple[float, float]] = field(default_factory=dict)
    """By part: how high it goes, or how low and how high. The axis is longer for as
    long as it is shown."""
    top: bool = False
    """For the x axis: its texts and its label stand above the plot."""
    on_log: Mapping[float, float] = field(default_factory=dict)
    """Where these values stand on a log axis, such as a dose of 0 at its left end."""
    thin: bool = False
    """``ticks`` are only marked where their texts have room beside each other. The
    first and the last are always there."""
    least: float = 0.0
    """Where a log axis starts, if the axis itself starts at 0 or below. Symbols that
    have no place on it are arrows at its edge."""


@dataclass(frozen=True)
class TextColumn:
    """One column of text beside the plot, a text for each row."""

    head: str
    texts: Sequence[str]
    at: Sequence[float]
    """The row of each text. A row can hold several: 2.8 and 3.2 are both in row 3."""
    side: Literal["left", "right"] = "left"
    align: Literal["left", "center", "right"] = "center"
    bold: Sequence[bool] = ()
    indent: Sequence[int] = ()
    key: str = ""
    """How ``text_columns()`` calls it."""
    first: bool = False
    """The names of the rows: always shown."""
    once: bool = False
    """The same for all panels: only beside the first plot of a line."""
    hidden: bool = False
    """Shown only if ``text_columns()`` names it."""
    groups: Sequence[str] = ()
    """The group of each text. That of a hidden group is left out."""


@dataclass(frozen=True)
class Panel:
    name: str = ""
    marks: tuple[Mark, ...] = ()
    x: Axis = field(default_factory=Axis)
    y: Axis = field(default_factory=Axis)
    columns: tuple[TextColumn, ...] = ()
    rows: int = 0
    """So many rows of text beside it. They decide how high the plot is."""
    height: float = 0.0
    """How high the plot wants to be, in points. 0: as its width asks."""
    corners: tuple[tuple[str, str], ...] = ()
    """Texts under the axis, ``("left", "Drug better")``."""
    middle: float | None = None
    """The value of the x axis between these two texts. ``None``: they stand at the
    ends of the plot."""
    widest: tuple[float, float] = (0.0, 0.0)
    """Boxes of this width, in units of their axis, get no wider than so many points.
    Everything with ``about`` moves with them."""
    square: bool = False
    """As high as wide, because both axes measure the same."""
    size: str = ""
    """Stands behind the name in the heading, ``"(n = 86)"``."""
    values: Floats | None = None
    """What the bars or curves count. A note says how many lie beyond the x axis."""
    more: str = ""
    """A second line of its heading, in normal letters."""
    round: bool = False
    """The names of the x axis stand around a center, and y is the distance from it."""
    row: str = ""
    """In a `Spec.matrix`: what its y axis shows. ``name`` says it for the x axis."""
    stats: bool = False
    """Its statistics stand in the plot, which has nothing else."""

    def of(self, which: str) -> str:
        """How the user calls the panel, if an axis is meant."""
        return self.row if which == "y" and self.row else self.name

    @property
    def counts(self) -> bool:
        """Is it the histogram of a matrix? Its y axis is not the one of its row."""
        return bool(self.row) and self.y.kind == "none"


@dataclass(frozen=True)
class Ref:
    """A line across the plot at one value, or a shaded range between two."""

    axis: str
    at: tuple[float | str, ...]
    label: str = ""
    panel: str | None = None
    key: str = ""
    own: Mapping[str, Any] = field(default_factory=dict)
    quiet: bool = False
    """The axis does not grow for it. It is drawn where the axis holds it anyway."""
    log: bool = False
    """Only on a log axis. On a linear one, a limit of 0.01 would lie on the axis."""
    part: str = "reflines"
    """``"lines"`` for a line that is calculated from the data, such as a mean."""


@dataclass(frozen=True)
class Bracket:
    """A line with a text above two compared groups, higher than all that is there."""

    panel: str
    ends: tuple[tuple[float, float], tuple[float, float]]
    """Twice a place on the axis, and how far beside it the group stands."""
    text: str
    key: str


def no_values(x: Axis, y: Axis) -> Mark:
    """What stands in the middle of a plot that has nothing to show."""
    a, b = (np.array([(one.low + one.high) / 2]) for one in (x, y))
    return Mark("data_labels", "text", a, b, texts=("No values",), key="no-values")


@dataclass(frozen=True)
class Missed:
    """How many added points, values or bars the figure has no place for."""

    piece: str
    count: int
    of_panel: bool = False
    """Is it a panel that they lack, and not a group or a place?"""

    def __str__(self) -> str:
        what = many(self.count, f"added {self.piece}")
        if self.of_panel:
            s = "s" * (self.count == 1)
            return f"Not shown: {what} that belong{s} to no panel."
        return f"Not shown: {what} of a group or a place that the figure lacks."


@dataclass(frozen=True)
class PartNote:
    """What a part means. The note is written only while the part is shown."""

    part: str
    text: str
    """``{Symbols}`` becomes the name of the symbols that are drawn: "Circles", and
    ``{Bars}`` what shows the intervals: "Error bars" or "Shaded area"."""
    word: str = ""
    """Not true any more if the user sets this word of the part."""
    unless: str = ""
    """Not true either while this part is shown."""


@dataclass(frozen=True)
class OfPanels:
    """A note that names panels. A picture with some of them says what is true there."""

    text: str
    """For all panels, as it stands in ``notes`` or in a `PartNote`."""
    write: Callable[[Collection[str]], str]
    """The same for these panels only. Empty: it is not about them."""


@dataclass(frozen=True)
class Entry:
    """One line of the legend."""

    label: str
    part: str
    """The part that its sample shows."""
    group: str = ""
    own: Mapping[str, Any] = field(default_factory=dict)
    sign: str = ""
    """Another part whose symbol lies on the line."""
    key: str = ""
    """Of the one thing that an ``add_...`` put in, as in `Mark`."""
    sign_key: str = ""
    said: bool = False
    """The user wrote this name with ``label=``. Then it stands there also alone."""
    title: str = ""
    """What this and the next entries with the same title show, before them."""


@dataclass(frozen=True)
class Results:
    """Statistics that stand beside the names of the groups, or in the plot."""

    heads: Mapping[str, str]
    """By statistic: its heading. All that this figure has."""
    texts: Mapping[tuple[str, str], Mapping[str, str]]
    """By panel and group, then by statistic."""
    shown: tuple[str, ...] = ()
    missing: Mapping[str, str] = field(default_factory=dict)
    """A statistic that needs something else, and what."""
    about: Mapping[str, Sequence[str]] = field(default_factory=dict)
    """By note: its statistics. It is written for as long as one of them is printed."""
    whole: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    """A statistic of all groups together, by panel: ``p = 0.003``. It has a line of its
    own below the groups."""
    added: tuple[str, ...] = ()
    """Those of ``.add_comparison()``. They stay if ``.add_stats()`` names others."""

    def printed(self, looks: Looks) -> tuple[str, ...]:
        """The statistics that the figure prints, in their order."""
        if not looks.visible("add_stats"):
            return ()
        said = looks.words("add_stats").get("statistics") or self.shown
        return tuple(k for k in dict.fromkeys((*said, *self.added)) if k in self.heads)

    def medians(self, looks: Looks) -> str:
        """``". Median (95% CI): Drug 14 (11, 18); Placebo 9 (7, 10)"``, if printed."""
        if "median" not in self.printed(looks):
            return ""
        alone = len(self.texts) == 1
        found = [
            " ".join([", ".join(filter(None, place)) * (not alone), texts["median"]])
            for place, texts in self.texts.items()
            if "median" in texts and looks.visible("lines", place[1])
        ]
        return f". {self.heads['median']}: {'; '.join(found).strip()}"


@dataclass(frozen=True)
class Below:
    """Rows of numbers under an axis."""

    heads: Mapping[str, str]
    """By word: its heading. All that this figure can count."""
    count: Callable[[str, str, str, Sequence[float]], list[str]]
    """``count("at risk", panel, group, times)``."""
    groups: tuple[str, ...]
    shown: tuple[str, ...] = ()
    what: str = "numbers"
    """What ``n`` counts, for the note on those without a mark on the axis."""
    at: tuple[float, ...] = ()
    """The places of the numbers, if the user gave them with the numbers."""
    single: frozenset[str] = frozenset()
    """The words with one row of numbers for all groups together."""
    only: Mapping[str, Sequence[str]] = field(default_factory=dict)
    """By word: its rows, if they are not the groups."""
    needs: Mapping[str, str] = field(default_factory=dict)
    """By word: what to write first, because it was not calculated."""
    notes: Mapping[str, Sequence[str]] = field(default_factory=dict)
    """By word: how it was calculated, written while its rows are shown."""


@dataclass(frozen=True)
class Labels:
    """The numbers at the bars, cells or areas."""

    word: Literal["", "n", "percent"] = "n"
    """What they show if nothing is said. ``""``: a value, which is no count."""
    of: str = ""
    """What 100% is, ``"60 subjects"``, unless the figure says it anyway."""


@dataclass(frozen=True)
class Shades:
    """Colors that stand for numbers, and what the color bar says about them."""

    label: str
    low: float
    high: float
    """The ends of the color bar, if nothing is said."""
    says: str = ""
    """A note that is written only while no color bar has its label."""


@dataclass(frozen=True)
class Spec:
    name: str
    parts: Mapping[str, bool]
    """The parts this figure has, and if each is shown at first."""
    panels: tuple[Panel, ...]
    groups: tuple[str, ...] = ()
    entries: tuple[Entry, ...] = ()
    results: Results | None = None
    below: Below | None = None
    notes: tuple[str, ...] = ()
    missed: tuple[Missed, ...] = ()
    """What was added and has no place here. ``notes`` says it too."""
    alt: str = ""
    numbers: Sequence[Mapping[str, Any]] = ()
    """The rows of ``.numbers``: what is drawn, not rounded."""
    statistics: Sequence[Mapping[str, Any]] = ()
    """The rows of ``.results``."""
    data: Data | None = None
    dates: frozenset[str] = frozenset()
    """The columns of ``numbers`` that hold dates."""
    refs: tuple[Ref, ...] = ()
    needs: Mapping[str, str] = field(default_factory=dict)
    """By part: what to write first, because without it the part has nothing to show."""
    part_notes: tuple[PartNote, ...] = ()
    of_panels: tuple[OfPanels, ...] = ()
    """Those of the notes that a picture with fewer panels writes anew."""
    without_interval: Mapping[str, str] = field(default_factory=dict)
    """By note: what it says while no interval is drawn or printed."""
    brackets: tuple[Bracket, ...] = ()
    beside: Mapping[str, float] = field(default_factory=dict)
    """How far each group stands beside its place, in units of the axis."""
    horizontal: bool = False
    """The groups stand at the y axis, and the values go to the right. The rows of
    ``below`` are columns at the right of the plot then."""
    aside: Mapping[str, float] = field(default_factory=dict)
    """The same in points, see ``Mark.aside``."""
    intervals_at: Callable[[str, Sequence[float]], Sequence[Mark]] | None = None
    """For curves: their intervals in a panel, at ``error_bars(times=)``."""
    level: str = ""
    """Of these intervals: ``"95% CI"``."""
    legend_title: str = ""
    wide: float = 0.0
    """How wide the figure wants to be, in inches. 0: as all others."""
    wide_with: Callable[[Any], float] | None = None
    """The same for a figure whose width depends on its texts. It gets the `Looks`."""
    shades: Shades | None = None
    """What the colors of the cells mean, see ``Mark.values``."""
    labels: Labels | None = None
    """What the texts at the data are, if they are such numbers."""
    heading: str = ""
    """A line above all panels that belongs to the data, such as the subject."""
    shared: bool = True
    """Have all panels the same axes? If not, each has its own x axis, and the user
    says which one is meant."""
    own: str = ""
    """``"x"``, ``"y"`` or ``"xy"``: there each panel measures something else, such as
    another variable of the data."""
    across: int = 0
    """So many panels stand beside each other, if they have room and nothing is said."""
    panel_wide: float = 165.0
    """So wide is a panel at least that stands beside others, in points."""
    matrix: bool = False
    """As many rows as columns of panels. All in a row have one y axis, all in a column
    have one x axis, and only the outer ones show it."""
    stacked: bool = False
    """Do the panels stand below each other, whatever their number? Each has its own y
    axis then, and all have one x axis."""
    paired: bool = False
    """Two panels back to back with one scale: the bars of the first go to the left, and
    the names of the rows are between them."""
    named: str = "lines"
    """The part whose lines have the names of the groups beside them."""
    sheet: Callable[..., Any] | None = None
    """For figures without axes: places everything by itself. It gets the layout, the
    width and the height, and gives a `Page` with its own notes. Panels have only their
    names there."""
    per_page: int = 0
    """So many panels has a picture, see `pictures`. 0: one picture has them all."""
    apart: tuple[Panel, ...] = ()
    """The panels on the other pictures of such a figure. They share the axes."""
    others: tuple[Spec, ...] = ()
    """The same figure of the next subjects. Each is a picture of its own."""
    page: Mapping[str, tuple[str, str]] = field(default_factory=dict)
    """With ``pages=``, by variable: its label, and its value on this page."""
    file: Mapping[str, str] = field(default_factory=dict)
    """What ``save("{id}.png")`` writes into the name of the file."""
    as_they_are: frozenset[str] = frozenset()
    """Texts of the data with braces. They do not stand for the value of a page."""

    def turned(self) -> Spec:
        """The same with the values from left to right, the first group on top."""

        def lying(m: Mark) -> Mark:
            return replace(m, x=m.y, y=m.x, x2=m.y2, y2=m.x2)

        return replace(
            self, horizontal=True,
            own={"x": "y", "y": "x"}.get(self.own, self.own), refs=tuple(
                replace(r, axis={"x": "y", "y": "x"}[r.axis]) for r in self.refs
            ),
            panels=tuple(
                replace(p, x=p.y, y=replace(p.x, reverse=True),
                        marks=tuple(map(lying, p.marks))) for p in self.panels
            ),
        )  # fmt: skip

    @property
    def round(self) -> bool:
        return any(p.round for p in self.panels)

    def has_mark(self, part: str) -> bool:
        marks = [m for p in self.panels for m in p.marks]
        arrow = part == "arrows" and any(m.arrow_to for m in marks)
        return arrow or any(m.part == part for m in marks)

    def label_of(self, axis: Axis, visible: Callable[..., bool]) -> str:
        """The label of an axis. Without an interval in the figure, it names none."""
        shown = any(
            visible(part, m.group, p.name)
            for p in self.panels for m in p.marks
            if m.part == "error_bars" and not m.key
            for part in filter(None, ("error_bars", m.unless))
        )  # fmt: skip
        return axis.label if shown else axis.label.removesuffix(axis.spread)

    @property
    def own_x(self) -> bool:
        """Do the panels measure different things from left to right?"""
        own = "x" in self.own or (not self.shared and not self.stacked)
        return own and len(self.panels) > 1

    def pictures(self) -> list[Spec]:
        """One for each page: this one and the others, each in parts of its panels."""
        return [
            part
            for one in (replace(self, others=()), *self.others)
            for part in one._parts()
        ]

    def _parts(self) -> list[Spec]:
        """The panels ``per_page`` by ``per_page``, each part with the axes of all."""
        size, panels = self.per_page, self.panels
        if not size or len(panels) <= size:
            return [self]
        starts = range(0, len(panels), size)
        out = []
        for i, start in enumerate(starts):
            here = panels[start : start + size]
            names = {p.name for p in here}
            found = self.results and replace(self.results, texts={
                at: text for at, text in self.results.texts.items() if at[0] in names
            })  # fmt: skip
            new = {one.text: one.write(names) for one in self.of_panels}
            notes = (new.get(text, text) for text in self.notes)
            about = (replace(n, text=new.get(n.text, n.text)) for n in self.part_notes)
            out.append(replace(
                self, notes=tuple(filter(None, notes)), part_notes=tuple(about),
                panels=here, apart=(*panels[:start], *panels[start + size :]),
                results=found, file={**self.file, "page": str(i + 1)},
                alt=f"{self.alt}, picture {i + 1} of {len(starts)}",
            ))  # fmt: skip
        return out

    def each(self, change: Callable[[Spec], Spec]) -> Spec:
        """The same change in every picture."""
        return replace(change(self), others=tuple(map(change, self.others)))

    def with_marks(self, panel: str | None, *marks: Mark) -> Spec:
        """More marks in one panel, or in all. New ones lie on top."""
        return self.each(
            lambda s: replace(
                s,
                panels=tuple(
                    replace(p, marks=(*p.marks, *marks))
                    if panel in (None, p.name) else p
                    for p in s.panels
                ),
            )
        )  # fmt: skip
