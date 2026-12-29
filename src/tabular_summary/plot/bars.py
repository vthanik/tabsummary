"""How many subjects of each group: bars side by side, or one above the other."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from narwhals.stable.v2.typing import IntoDataFrame

from .._errors import InputError, one_of
from .._groups import Group, many
from ._axes import Axis
from ._base import (
    HIGH,
    PAD,
    SIZE,
    SMALL,
    Draft,
    Entry,
    Figure,
    TextColumn,
    bar_look,
    columns_beside,
    figure,
    put,
    wide,
    wrapped,
)  # fmt: skip
from ._colors import INK, UNKNOWN, Style, styles
from ._levels import severity, styles_of
from ._read import in_text, people_text
from ._terms import Count, Term, Terms, read_terms
from ._visits import group_name

STATS = ("percent", "percent (ci)", "n")
LABEL = 150.0
"""A longer name takes a second line."""
FULL = 610.0
"""Rows of one page, in points, if the user gave no size."""


@figure("marks", "numbers_below", "per_page")
def bars(
    data: IntoDataFrame | None = None,
    column: str | None = None,
    *,
    stack: str | bool = False,
    stats: Literal["percent", "percent (ci)", "n"] = "percent",
    lying: bool | None = None,
    numbers: bool = True,
    at_least: int | str | None = None,
    sort: str | Sequence[str] | Mapping[str, str | Sequence[str]] | None = None,
    at_risk: Mapping[str, Mapping[str, Any]] | None = None,
    percent_of: str = "group",
    confidence: float = 0.95,
    **words: Any,
) -> Figure:
    """Draw the percent of subjects in each category as bars, for each group.

    Args:
        data: Data frame with one row for each subject, such as the best response, or
            one row for each event, such as an adverse event. A subject with the same
            event several times is counted once. For events, the figure also needs all
            subjects, from ``ts.subject_data`` or with ``id`` and ``out_of``.
        column: Column to count, ``"response"`` or ``"AEDECOD"``. Each value has a bar
            for each group in ``by``. Order and names come from ``levels``.
        stack: Stacks the bars.
            - ``False``: bars side by side.
            - ``True``: one bar for each group, with all categories up to 100%. Each
              subject must have one value. Not available with ``at_least``.
            - ``"AESEV"``, a column: divides each bar by severity, with a panel for each
              group. A subject is counted once, at the worst event. Set the order in
              ``levels``, from mild to severe.
        stats: What the bars and their numbers show. One of ``"percent"``,
            ``"percent (ci)"`` or ``"n"``.
        lying: Direction of the bars. ``True``: horizontal, for long names. ``False``:
            vertical. Default: vertical if all names fit, and horizontal if ``stack`` is
            a column.
        numbers: If ``True``, prints the number at each bar.
        at_least: Shows only events that reach this frequency in at least one group: a
            percent, ``at_least="5%"``, or a number of subjects, ``at_least=10``.
            Default: all events. A note states the limit.
        sort: Order of the bars. If you list the values of the column in ``levels``,
            that order is used and ``sort`` has no effect. One of ``"subjects"``,
            ``"events"`` or ``"alphabet"``.
        at_risk: Restricts the denominator of single events to the subjects who can have
            them: ``at_risk={"Prostate cancer": {"SEX": "M"}}``. The key is the name of
            the event, the value a condition on columns of the subjects, written as in
            ``where``. Other events keep all subjects as the denominator.
        percent_of: Denominator of the percentages. One of ``"group"`` or
            ``"any event"``.
        confidence: Confidence level, between 0 and 1: ``confidence=0.90`` gives 90%
            intervals. It applies to ``stats="percent (ci)"``, which uses the Wilson
            method.
        **words: Parameters that all figures share, such as ``id``, ``by``, ``where``
            and ``colors``. ``help()`` lists those that this figure accepts.

    Returns:
        A `Figure`. Use ``.save()`` to write a file and ``.numbers`` to get the values
        drawn.

    Raises:
        InputError: A column, a group or a value does not exist, a parameter does not
            apply to this figure, or the data do not have the required rows.

    Examples:
        >>> import pandas as pd, tabular_summary as ts
        >>> trial = pd.DataFrame(
        ...     {"arm": ["A", "A", "B", "B"], "answer": ["yes", "no", "yes", "yes"]}
        ... )
        >>> plot = ts.plot.bars(trial, "answer", by="arm")
        >>> plot.numbers["percent"].tolist()
        [50.0, 100.0, 50.0, 0.0]
    """
    one_of(stats, STATS, "stats")
    if not isinstance(stack, bool | str):
        raise InputError('stack=: write True, or one column such as "severity".')
    if stack and stats == "percent (ci)":
        raise InputError(
            'stats="percent (ci)" needs bars side by side, without stack=.'
        )
    if stack is True and at_least is not None:
        raise InputError("at_least=: with stack=True all parts must be there.")
    by_level = stack if isinstance(stack, str) else None
    said: dict[str, Any] = {
        "sort": sort,
        "at_risk": at_risk,
        "percent_of": percent_of,
        "confidence": confidence,
        "stack": by_level,
    }
    try:
        terms, draft = read_terms(
            "bars", data, column, words, line="bar", at_least=at_least, **said
        )
    except InputError as error:
        if by_level and str(error).startswith("highest="):
            raise InputError("stack=" + str(error).removeprefix("highest=")) from None
        raise
    names = list(dict.fromkeys(t.name for t in terms.lines))
    if at_least is not None and len(terms.panels) > 1:
        # What is frequent in one small figure is shown in all of them.
        terms, _ = read_terms("bars", data, column, words, **said)
    chart = _Chart(terms, draft, names, stack, stats, words, confidence)
    chart.arrange(lying, words.get("size") is not None)
    chart.draw(numbers)
    chart.finish()
    what = "Number" if stats == "n" else "Percent"
    alt = f"{what} of subjects by {terms.label}, {many(len(names), 'line')}"
    if len(terms.groups) > 1:
        alt += ", by group: " + ", ".join(map(group_name, terms.groups))
    if chart.levels:
        alt += ", in parts: " + ", ".join(chart.levels)
    return draft.finish(chart.rows, f"{alt}, {people_text(terms.people)}")


@dataclass
class _Part:
    """One bar, or one part of it."""

    name: str
    """Of the color."""
    n: int
    out_of: int
    tip: str = ""


@dataclass
class _Panel:
    title: str
    slots: dict[str, list[list[_Part]]]
    """By the name on the axis: bars side by side, each with its parts."""
    sizes: dict[str, int] = field(default_factory=dict)
    """How many subjects a group has here, if the groups stand on the axis."""
    below: str = ""
    """A second line of the title."""

    def text(self, name: str) -> str:
        size = self.sizes.get(name)
        return name if size is None else f"{name}\n(N = {size})"


class _Chart:
    def __init__(
        self, terms: Terms, draft: Draft, names: list[str], stack: str | bool,
        stats: str, words: Mapping[str, Any], confidence: float,
    ) -> None:  # fmt: skip
        self.terms, self.draft, self.names = terms, draft, names
        self.stack, self.stats, self.confidence = stack, stats, confidence
        self.found = {(t.panel, t.name): t for t in terms.lines}
        self.rows: list[dict[str, Any]] = []
        self.small = self.cut = self.missed = 0
        self.narrow = self.empty = False
        groups = [group_name(g) for g in terms.groups]
        colors = words.get("colors")
        self.levels = [] if not stack else names if stack is True else terms.levels
        if stack is True:
            self._only_one_each()
            self.look = part_styles(self.levels, colors)
            panels = [self._whole(p) for p in terms.panels]
        elif stack:
            some = [g for g in terms.groups if g.count] or terms.groups
            if len(terms.panels) > 1 and len(some) > 1:
                raise InputError(
                    "panels=: with stack= each group is a small figure already. Choose "
                    "one group with where=, or make one figure for each."
                )
            self.look = part_styles(self.levels, colors, ordered=True)
            panels = [
                self._by_level(p, g, p or self._legend_name(g) * (len(some) > 1))
                for p in terms.panels for g in some
            ]  # fmt: skip
        else:
            self.look = styles(groups, colors, places=terms.asked.people.places)
            panels = [self._beside(p) for p in terms.panels]
        self.panels = panels

    # ---- what is counted

    def _count(self, panel: str, name: str, g: Group) -> Count:
        """Without a line there is nobody, of as many as in the other lines."""
        term = self.found.get((panel, name))
        return (
            Count(0, self._whole_of(panel, g)) if term is None else term.counts[g.key]
        )

    def _whole_of(self, panel: str, g: Group) -> int:
        """How many subjects are 100% of a group. A line can have fewer: at_risk=."""
        lines = [t for t in self.terms.lines if t.panel == panel]
        if lines:
            return max(t.counts[g.key].out_of for t in lines)
        block = self.terms.asked.blocks()[self.terms.panels.index(panel)]
        return next(x.count for x in block.people.groups if x.key == g.key)

    def _row(
        self, panel: str, name: str, g: Group, n: int, of: int, part: str
    ) -> _Part:
        one, group = Count(n, of), group_name(g)
        row = {
            "panel": panel, "name": name, "group": group, "part": part,
            "n": n, "N": of, "percent": one.percent,
        }  # fmt: skip
        self.rows.append(row)
        text = f"{name}, {group}: " + (f"{part}, " if part else "")
        text += (
            f"{n} of {of} ({self.draft.number(one.percent, 1)}%)" if of else "0 of 0"
        )
        return _Part(part or name if self.stack else group, n, of, text)

    def _beside(self, panel: str) -> _Panel:
        slots = {}
        for name in self.names:
            slots[name] = [
                [self._row(panel, name, g, c.n, c.out_of, "")]
                for g in self.terms.groups
                for c in [self._count(panel, name, g)]
            ]
        return _Panel(panel, slots, below=self._sizes(panel) if panel else "")

    def _sizes(self, panel: str) -> str:
        """``N = 12, 14``: the groups of a small figure, in the order of the legend."""
        whole = [str(self._whole_of(panel, g)) for g in self.terms.groups]
        return f"N = {', '.join(whole)}"

    def _legend_name(self, g: Group) -> str:
        """With the number that is 100%, if it is the same in the whole figure."""
        name, panels = group_name(g), self.terms.panels
        if len(panels) > 1:
            return name
        return f"{name} (N = {self._whole_of(panels[0], g)})"

    def _whole(self, panel: str) -> _Panel:
        slots, sizes = {}, {}
        for g in self.terms.groups:
            counts = [self._count(panel, name, g) for name in self.names]
            of = max((c.out_of for c in counts), default=0)
            head = group_name(g)
            sizes[head] = of
            slots[head] = [
                [self._row(panel, name, g, c.n, c.out_of, "")
                 for name, c in zip(self.names, counts, strict=True)]
            ]  # fmt: skip
            if missed := of - sum(c.n for c in counts):
                self.missed += missed
        return _Panel(panel, slots, sizes)

    def _by_level(self, panel: str, g: Group, title: str) -> _Panel:
        slots = {}
        for name in self.names:
            count = self._count(panel, name, g)
            term = self.found.get((panel, name)) or Term(name)
            slots[name] = [
                [self._row(panel, name, g, term.parts.get(level, {}).get(g.key, 0),
                           count.out_of, level) for level in self.levels]
            ]  # fmt: skip
        return _Panel(title, slots, below=self._sizes(panel) if panel else "")

    def _only_one_each(self) -> None:
        """Parts of one bar must not share a subject."""
        asked = self.terms.asked
        for panel, block in zip(self.terms.panels, asked.blocks(), strict=False):
            for g, rows in zip(asked.groups, asked.rows.groups, strict=True):
                parts = sum(self._count(panel, name, g).n for name in self.names)
                people = asked.rows.subjects(rows & block.mask)
                if parts > people:
                    raise InputError(
                        f"stack=True: some subjects of {group_name(g)} have more than "
                        f"one {self.terms.label}, so the parts would not add up. "
                        "Choose one row for each subject with where=, or leave out "
                        "stack=."
                    )

    # ---- how it is arranged

    def arrange(self, lying: bool | None, own_size: bool) -> None:
        """Lying or upright, how thick, and how many lines fit on a page."""
        self.own_size = own_size
        count = len(self.panels)
        self.across = min(count, 3)
        self.wide = 72 * self.draft.size[0] - self._legend_room()
        width = (self.wide - 50) / self.across - 24
        slots = max((len(p.slots) for p in self.panels), default=0)
        beside = max((len(v) for p in self.panels for v in p.slots.values()), default=1)
        slot = width / max(slots, 1)
        lines = [
            wrapped(p.text(n), slot - 6, SIZE) for p in self.panels for n in p.slots
        ]
        long = any(len(v) > 3 or max(map(wide, v)) > slot - 4 for v in lines)
        names = isinstance(self.stack, str)
        fits = slots and not long and 0.8 * slot / beside >= 6
        self.lying = (names or not fits) if lying is None else lying
        value, other = ("x", "y") if self.lying else ("y", "x")
        self.value, self.other = value, other
        self._check_axes()
        if self.lying:
            self.thick = {1: 11.0, 2: 9.5}.get(beside, 8.6)
        else:
            self.thick = min(0.8 * slot / beside, 42.0)
        self.beside, self.slot = beside, slot

    def _legend_room(self) -> float:
        if self.draft.legend_place != "right":
            return 0.0
        texts = self.levels or [self._legend_name(g) for g in self.terms.groups]
        return max(map(wide, texts), default=0) + 35 if len(texts) > 1 else 0.0

    def _check_axes(self) -> None:
        value: Axis = getattr(self.draft, self.value)
        other: Axis = getattr(self.draft, self.other)
        if more := sorted(other.said - {"label"}):
            raise InputError(
                f"{other.word}=: {more[0]!r} has no meaning here, because this axis "
                f"shows names. The numbers are on {value.word}=."
            )
        if self.draft.lines[self.other]:
            raise InputError(
                f"{self.other}_lines=: this axis shows names. Write "
                f"{self.value}_lines=."
            )
        if value.log or (value.min is not None and value.min != 0):
            raise InputError(f"{value.word}=: bars must start at 0.")

    def _pages(self) -> list[list[str]]:
        """The names on each page, as many as have room."""
        slots = list(dict.fromkeys(n for p in self.panels for n in p.slots))
        if not self.lying:
            return [slots]
        down = -(-len(self.panels) // self.across)
        room = FULL if not self.own_size else 72 * self.draft.size[1] - 90
        room = max(room / down - (24 if down > 1 else 0), 60)
        out: list[list[str]] = [[]]
        used = 0.0
        for name in slots:
            high = self._high(name)
            if out[-1] and used + high > room:
                out.append([])
                used = 0.0
            out[-1].append(name)
            used += high
        return out

    def _high(self, name: str) -> float:
        """Of one line of a lying figure, in points."""
        lines = len(self._lines(name))
        gap = 5.5 if self.beside == 1 else 8.0
        return max(self.beside * self.thick + gap, 1.2 * SIZE * lines + 4)

    def _lines(self, name: str) -> list[str]:
        if len(self.panels) == 1:
            name = self.panels[0].text(name)
        return [x for part in name.split("\n") for x in wrapped(part, LABEL, SIZE)]

    # ---- drawing

    def draw(self, numbers: bool) -> None:
        self.numbers = numbers
        self.limits = self._intervals() if self.stats == "percent (ci)" else {}
        value = self.stats if self.stats == "n" else "percent"
        self.of = (lambda p: float(p.n)) if value == "n" else _percent
        ends = [sum(self.of(x) for x in bar if x.out_of) for p in self.panels
                for v in p.slots.values() for bar in v]  # fmt: skip
        self.empty = not any(ends)
        most = max([0.0, *ends, *(v[1] for v in self.limits.values())])
        most = most or (100.0 if value == "percent" else 10.0)
        label = "Subjects (%)" if value == "percent" else "Number of subjects"
        pages = self._pages()
        self.high: list[float] = []
        for names in pages:
            if not self.own_size:
                down = -(-len(self.panels) // self.across)
                high = HIGH if down == 1 else 2.6 * down + 0.8
                self.draft.size = (self.draft.size[0], high)
            axes = self.draft.page(self._titles())
            for i, (ax, panel) in enumerate(zip(axes, self.panels, strict=True)):
                self._panel(ax, panel, names, most, label, i % self.across == 0)
            if self.lying:
                self.high.append(sum(map(self._high, names)) or 60.0)

    def _titles(self) -> list[str]:
        width = (self.wide - 160 * self.lying) / self.across - 24
        return [
            "\n".join(
                [*wrapped(p.title, max(width, 60), SIZE), *filter(None, [p.below])]
            )
            for p in self.panels
        ]

    def _intervals(self) -> dict[int, tuple[float, float]]:
        from ..stat import shares  # it loads scipy, so not at the top

        out = {}
        for panel in self.panels:
            for slot in panel.slots.values():
                for (part,) in slot:
                    if part.out_of:
                        found = shares.proportion(
                            part.n, part.out_of, confidence=self.confidence
                        )
                        assert (
                            found.conf_low is not None and found.conf_high is not None
                        )
                        out[id(part)] = 100 * found.conf_low, 100 * found.conf_high
        return out

    def _panel(
        self, ax: Any, panel: _Panel, names: list[str], most: float, label: str,
        first: bool,
    ) -> None:  # fmt: skip
        draft, value = self.draft, self.value
        above = 0.0
        if self.numbers and not self.lying and self.stack is not True:
            above = 0.055 * most  # a number stands on the highest bar
        full = self.stack is True and self.stats == "percent"
        end = 100.0 if full else most + above
        ticks = "ticks" if self.stats == "n" or end <= 100 else "data"
        width = self.wide / self.across - 24
        few = max(3, min(6, int((width - 100) / 26))) if self.lying else 6
        draft.axis(ax, value, 0, end, label, most=few, ends=ticks)
        if self.lying:
            at = self._names_left(ax, names, first)
        else:
            at = self._names_below(ax, [panel.text(n) for n in names])
        if not names or self.empty:
            put(ax, "No values", 0.5, 0.5, across="axes", up="axes")
        limit = max(ax.get_xlim() if self.lying else ax.get_ylim())
        unit = 1.0 if self.lying else 1 / self.slot
        for name, middle in zip(names, at, strict=True):
            slot = panel.slots.get(name, [])
            for i, bar in enumerate(slot):
                side = (i - (len(slot) - 1) / 2) * self.thick * unit
                place = middle - side if self.lying else middle + side
                self._bar(ax, bar, place, self.thick * unit, limit)
                if self.lying and name in panel.sizes and len(self.panels) > 1:
                    size = sum(self.of(p) for p in bar)
                    self._text(ax, f"N = {panel.sizes[name]}", place, min(size, limit))

    def _names_left(self, ax: Any, names: list[str], first: bool) -> list[float]:
        whole = sum(map(self._high, names)) or 60.0
        ax.set(ylim=(0, whole), yticks=[])
        at, top = [], whole
        for name in names:
            at.append(top - self._high(name) / 2)
            top -= self._high(name)
        if first:
            head = self.terms.label if self.stack is not True else ""
            said = getattr(self.draft, self.other).label
            texts = ["\n".join(self._lines(n)) for n in names]
            column = TextColumn(head if said is None else said, texts, "left")
            columns_beside(ax, "left", [column], at, gap=7)
        return at

    def _names_below(self, ax: Any, names: list[str]) -> list[float]:
        at = [float(i) for i in range(len(names))]
        lines = ["\n".join(
            x for part in n.split("\n") for x in wrapped(part, self.slot - 4, SIZE)
        ) for n in names]  # fmt: skip
        ax.set(xlim=(-0.5, max(len(names), 1) - 0.5))
        ax.set_xticks(at, lines)
        ax.tick_params(axis="x", length=0)
        for text in ax.get_xticklabels():
            text.set_parse_math(False)
        said = self.draft.x.label
        label = (
            said if said is not None else "" if self.stack is True else self.terms.label
        )
        ax.set_xlabel(label, parse_math=False)
        return at

    def _bar(
        self, ax: Any, bar: list[_Part], place: float, thick: float, limit: float
    ) -> None:
        start = 0.0
        alone = sum(p.n > 0 for p in bar) == 1 and self.stack is not True
        for part in bar:
            size = self.of(part) if part.out_of else 0.0
            if size > 0:
                draw = ax.barh if self.lying else ax.bar
                word = {"left": start} if self.lying else {"bottom": start}
                look = bar_look(self.look[part.name])
                (one,) = draw([place], [size], thick, zorder=2, **word, **look)
                self.draft.tag(one, part.name, part.tip)
                self.draft.count(part.name, 1)
                if self.stack and self.numbers and not alone:
                    self._inside(
                        ax, part, place, start, min(start + size, limit), limit
                    )
            start += size
        self.cut += start > limit * (1 + 1e-9)
        if not bar[0].out_of:
            return
        end = start
        if id(bar[0]) in self.limits:
            low, high = self.limits[id(bar[0])]
            self._line(ax, place, low, min(high, limit))
            end = high
        if self.numbers and self.stack is not True:
            self._text(ax, self._words(start, bar), place, min(end, limit))

    def _words(self, size: float, bar: Sequence[_Part]) -> str:
        if self.stats == "n":
            return str(sum(p.n for p in bar))
        return self.draft.number(size, 1)

    def _text(self, ax: Any, text: str, place: float, end: float) -> None:
        """The number at the end of a bar, if the bars are thick enough for it."""
        if self.lying:
            put(ax, text, end, place, 3, -0.3, ha="left", size=SMALL)
        elif wide(text, size=SMALL) <= self.thick + 2:
            put(ax, text, place, end, 0, 2, va="bottom", size=SMALL)
        else:
            self.narrow = True

    def _inside(
        self, ax: Any, part: _Part, place: float, a: float, b: float, limit: float
    ) -> None:
        text = self._words(self.of(part), [part])
        whole = self._length
        have = (b - a) / limit * whole
        need = wide(text, size=SMALL) + 4 if self.lying else SMALL + 3
        other = self.thick >= (SMALL + 1 if self.lying else wide(text, size=SMALL) + 2)
        if have < need or not other:
            self.small += 1
            return
        style = self.look[part.name]
        look: dict[str, Any] = {"color": _ink(style), "size": SMALL}
        if style.hatch:
            look["bbox"] = {"facecolor": style.fill, "edgecolor": "none", "pad": 1}
        middle = (a + b) / 2
        x, y = (middle, place) if self.lying else (place, middle)
        put(ax, text, x, y, 0, -0.3, **look)

    @property
    def _length(self) -> float:
        """About how long the axis of the numbers is, in points. Rather too short."""
        if self.lying:
            names = max(
                (wide(x) for n in self.names for x in self._lines(n)), default=0
            )
            return (self.wide - names - 20) / self.across - 24
        down = -(-len(self.panels) // self.across)
        return (72 * self.draft.size[1] - 70) / down - 30

    def _line(self, ax: Any, place: float, low: float, high: float) -> None:
        x, y = [low, high], [place, place]
        if not self.lying:
            x, y = y, x
        mark = "|" if self.lying else "_"
        (line,) = ax.plot(
            x, y, color=INK, lw=0.9, marker=mark, ms=min(5.0, 0.6 * self.thick),
            mew=0.9, zorder=3, solid_capstyle="butt", clip_on=False,
        )  # fmt: skip
        self.draft.tag(line, "intervals").set_gid("interval")
        self.draft.count("intervals", 2)

    # ---- legend, notes and size

    def finish(self) -> None:
        draft = self.draft
        if self.limits:
            draft.note(
                f"Error bars = {100 * self.confidence:.10g}% CI for the percentage "
                "(Wilson)."
            )
        if self.missed:
            draft.note(
                f"Remainder of the bar = {many(self.missed, 'subject')} with missing "
                f"{in_text(self.terms.label)}."
            )
        if self.small:
            what = "1 segment is" if self.small == 1 else f"{self.small} segments are"
            draft.note(f"{what} too small to be labeled.")
        if self.narrow:
            draft.note("The bars are too thin to be labeled.")
        if self.cut:
            what = "1 bar extends" if self.cut == 1 else f"{self.cut} bars extend"
            draft.note(f"{what} beyond the axis range.")
        if self.stack and self.levels:
            title = (
                ""
                if self.stack is True
                else self.terms.asked.data.label(str(self.stack))
            )
            draft.legend(
                [Entry(n, "bar", bar_look(self.look[n])) for n in self.levels], title
            )
        elif len(self.terms.groups) > 1:
            draft.legend(
                [Entry(self._legend_name(g), "bar", bar_look(self.look[group_name(g)]))
                 for g in self.terms.groups]
            )  # fmt: skip
        if len(self.panels) > 1 and len(self.terms.groups) > 1 and self.panels[0].below:
            draft.note(
                "N = number of subjects in each group, in the order of the legend."
            )
        if self.lying and not self.own_size:
            self._fit()

    def _fit(self) -> None:
        """Each page as high as its lines, its axis and its notes need."""
        draft = self.draft
        draft.grows = True
        width = draft.size[0]
        down = -(-len(self.panels) // self.across)
        notes = wrapped(" ".join(draft.notes), 72 * width - 2 * PAD, SMALL)
        titles = max(t.count("\n") + 1 for t in self._titles())
        titles = titles if any(self._titles()) else 0
        for page, rows in zip(draft.pages, self.high, strict=True):
            more = down * (1.25 * SIZE * (titles + 1) + 16) + 1.25 * SIZE * 2
            more += 1.3 * SMALL * len(notes) + 7 + 2 * PAD
            page.set_size_inches(width, (down * rows + more) / 72, forward=False)


def _percent(part: _Part) -> float:
    return Count(part.n, part.out_of).percent if part.out_of else 0.0


def part_styles(
    levels: list[str], colors: Mapping[str, str] | None, ordered: bool = False
) -> dict[str, Style]:
    """Colors of the parts.

    From light to dark, if they have an order. Severity has the same colors as in the
    other figures.
    """
    known = [n for n in levels if n != "Missing"]
    said = {k: v for k, v in (colors or {}).items() if k != "Missing"}
    look = styles(known, said or None, number=ordered)
    if ordered and known and all(severity(n) is not None for n in known):
        look = styles_of("severity", known, said)
    if "Missing" in levels:
        white = (colors or {}).get("Missing", UNKNOWN)
        look["Missing"] = Style(white, white, "-", "circle")
    return look


def _ink(style: Style) -> str:
    """Black or white, whichever can be read on this color."""
    from matplotlib.colors import to_rgb

    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
              for v in to_rgb(style.fill)]  # fmt: skip
    light = 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    return INK if light > 0.18 else "#FFFFFF"
