"""How many subjects of each group: bars side by side, or one above the other."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._board import Board, Have
from .._errors import InputError, one_of
from .._groups import Group, many
from .._steps import Look
from .._words import Pattern, read_all
from ._axes import Axis
from ._base import (
    HIGH,
    PAD,
    SIZE,
    SMALL,
    STEP,
    Draft,
    Entry,
    Figure,
    TextColumn,
    bar_look,
    columns_beside,
    figure,
    note_lines,
    put,
    rows_below,
    wide,
    wrapped,
)  # fmt: skip
from ._colors import INK, UNKNOWN, Style, _between, styles
from ._levels import severity, styles_of
from ._read import in_text, people_text
from ._terms import Count, Term, Terms, read_terms
from ._visits import group_name

STATS = ("percent", "percent (ci)", "n")
LABEL = 150.0
"""A longer name takes a second line."""
TURNED = 110.0
"""A longer name takes a second line, where names are turned."""
FULL = 610.0
"""Rows of one page, in points, if the user gave no size."""


@figure("marks", "per_page")
def bars(
    data: IntoDataFrame | None = None,
    column: str | None = None,
    *,
    stack: str | bool = False,
    beside: bool = False,
    stats: Literal["percent", "percent (ci)", "n"] = "percent",
    lying: bool | None = None,
    numbers: bool = True,
    at_least: int | str | None = None,
    sort: str | Sequence[str] | Mapping[str, str | Sequence[str]] | None = None,
    ascending: bool
    | Sequence[bool]
    | Mapping[str, bool | Sequence[bool]]
    | None = None,
    at_risk: Mapping[str, Mapping[str, Any]] | None = None,
    percent_of: str = "group",
    percent_ci: str = "wilson",
    confidence: float = 0.95,
    **words: Any,
) -> Figure:
    """Draw the percent of subjects in each category as bars, for each group.

    Args:
        data: Data frame with one row for each subject, such as the best response, or
            one row for each event, such as an adverse event. A subject with the same
            event several times is counted once. For events, the figure also needs all
            subjects, from ``ts.subject_data`` or with ``id`` and ``out_of``.
        column: Column to count, for example ``"response"`` or ``"AEDECOD"``. Each value
            has a bar for each group in ``by``. Order and names come from ``levels``.
        stack: Stacks the bars.
            - ``False``: bars side by side.
            - ``True``: one bar for each group, with all categories up to 100%. Each
              subject must have one value. Not available with ``at_least``.
            - The name of one of your columns, for example ``"AESEV"``, the severity:
              divides each bar by its values, with a panel for each group. A subject is
              counted once, at the worst event. Set the order in ``levels``, from mild
              to severe.
        beside: If ``True``, bars divided by a column in ``stack`` stand side by side,
            one for each group, in a single panel.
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
        ascending: Direction of ``sort``, as in `ts.counts`: ``True`` for the smallest
            number first or A to Z, ``False`` for the opposite. Default: the direction
            that ``sort`` describes.
        at_risk: For events that only some subjects can have: the name of the event,
            then the condition for the subjects who can have it, for example
            ``at_risk={"Prostate cancer": {"SEX": "M"}}``. Only these subjects count in
            its percent. If another subject has the event, a warning says so.
        percent_of: Denominator of the percentages. ``"group"``, ``"any event"``, or the
            name of a column of the subjects: with ``"STAGE"``, for example, the bar of
            stage II shows the percent of the subjects of the group in stage II.
        percent_ci: Method for the confidence interval of ``stats="percent (ci)"``, as
            in the tables. One of ``"wilson"``, ``"wilson corrected"``, ``"exact"``,
            ``"jeffreys"``, ``"agresti-coull"``, ``"wald"``, ``"wald corrected"``,
            ``"mid-p"`` or ``"blaker"``.
        confidence: Confidence level, between 0 and 1. For example, ``confidence=0.90``
            gives 90% intervals. Requires ``stats="percent (ci)"``.
        **words: Parameters that all figures share, such as ``id``, ``by``, ``where``
            and ``colors``. ``help()`` lists those that this figure accepts.

    Returns:
        A `Figure`. Use ``.save()`` to write a file and ``.numbers`` to get the values
        drawn.

    Raises:
        InputError: A column, a group or a value does not exist, a parameter does not
            apply to this figure, or the data do not have the required rows.

    Examples:
        >>> import pandas as pd, tabsummary as ts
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
    if beside and by_level is None:
        raise InputError(
            'beside=: divide the bars with stack= and a column, stack="severity". '
            "Without stack=, the groups already stand side by side."
        )
    if percent_ci != "wilson":
        from ..stat.shares import SHARE_INTERVALS

        one_of(percent_ci, SHARE_INTERVALS, "percent_ci")
        if stats != "percent (ci)":
            raise InputError('percent_ci= needs stats="percent (ci)".')
    if confidence != 0.95 and stats != "percent (ci)":
        raise InputError('confidence= needs stats="percent (ci)".')
    said: dict[str, Any] = {
        "sort": sort,
        "ascending": ascending,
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
    chart = _Chart(
        terms, draft, names, stack, stats, words, confidence, bool(beside)
    )
    chart.method = percent_ci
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
        stats: str, words: Mapping[str, Any], confidence: float, shades: bool,
    ) -> None:  # fmt: skip
        self.terms, self.draft, self.names = terms, draft, names
        self.stack, self.stats, self.confidence = stack, stats, confidence
        self.method = "wilson"
        self.shades = shades
        """Groups side by side, each bar in parts from its color to white."""
        self.under_bars = _Below(words.get("numbers_below"), self)
        self.found = {(t.panel, t.name): t for t in terms.lines}
        self.rows: list[dict[str, Any]] = []
        self.small = self.cut = self.missed = 0
        self.narrow = self.empty = self.turned = False
        groups = [group_name(g) for g in terms.groups]
        colors = words.get("colors")
        self.levels = [] if not stack else names if stack is True else terms.levels
        if stack is True:
            self._only_one_each()
            self.look = part_styles(self.levels, colors)
            panels = [self._whole(p) for p in terms.panels]
        elif shades:
            self.groups = {
                name: replace(style, fill=style.line)
                for name, style in styles(
                    groups, colors, places=terms.asked.people.places
                ).items()
            }
            self.look = _shades(self.groups, self.levels)
            panels = [self._divided(p) for p in terms.panels]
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
        if term is None:
            return Count(0, self.terms.out_of(panel, g, name))
        return term.counts[g.key]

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
        """``N = 12, 14``: the groups of a small figure, in the order of the legend.

        Nothing, if each bar has its own 100%.
        """
        whole = [self.terms.whole(panel, g) for g in self.terms.groups]
        return "" if None in whole else f"N = {', '.join(map(str, whole))}"

    def _legend_name(self, g: Group) -> str:
        """With the number that is 100%, if it is the same in the whole figure."""
        name, panels = group_name(g), self.terms.panels
        if len(panels) > 1 or (whole := self.terms.whole(panels[0], g)) is None:
            return name
        return f"{name} (N = {whole})"

    def _whole(self, panel: str) -> _Panel:
        slots, sizes = {}, {}
        for g in self.terms.groups:
            counts = [self._count(panel, name, g) for name in self.names]
            of = max((c.out_of for c in counts), default=0)
            if any(c.out_of != of for c in counts):
                raise InputError(
                    "stack=True: the parts of a bar need the same 100%, and here each "
                    'has its own. Leave out stack=, or write percent_of="group" '
                    "without at_risk=."
                )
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

    def _divided(self, panel: str) -> _Panel:
        """The groups side by side, each of their bars in parts."""
        slots: dict[str, list[list[_Part]]] = {}
        for g in self.terms.groups:
            for name, bars in self._by_level(panel, g, "").slots.items():
                for part in bars[0]:
                    part.name = f"{group_name(g)}, {part.name}"
                slots.setdefault(name, []).extend(bars)
        return _Panel(panel, slots, below=self._sizes(panel) if panel else "")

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
        self.across = self.draft.grid(count)[0]
        self.wide = 72 * self.draft.size[0] - self._legend_room()
        below = self.under_bars
        width = (self.wide - 50 - max(0.0, below.width - 30)) / self.across - 24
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
        if self.shades and lying is None:
            self.lying = not fits
        if below.patterns:
            if lying:
                raise InputError(
                    "numbers_below=: the rows stand below upright bars. Leave out "
                    "lying=True."
                )
            self.lying = False
        value, other = ("x", "y") if self.lying else ("y", "x")
        self.value, self.other = value, other
        self._check_axes()
        if self.lying:
            self.thick = {1: 11.0, 2: 9.5}.get(beside, 8.6)
        else:
            self.thick = min(0.8 * slot / beside, 42.0)
        self.beside, self.slot = beside, slot
        self._turn()
        below.check()
        self.draft.under = below.high

    def _legend_room(self) -> float:
        if not self.draft.legend_beside:
            return 0.0
        texts = self.levels or [self._legend_name(g) for g in self.terms.groups]
        if self.shades:
            texts = [*texts, *map(self._legend_name, self.terms.groups)]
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
                high += self.under / 72 + down * max(0, self.under_bars.high - 30) / 72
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
                            part.n, part.out_of, self.method, self.confidence
                        )
                        assert (
                            found.conf_low is not None and found.conf_high is not None
                        )
                        if found.conf_low < found.conf_high:  # not Wald of 100%
                            limits = 100 * found.conf_low, 100 * found.conf_high
                            out[id(part)] = limits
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
        draft.axis(
            ax, value, 0, end, label, most=few, ends=ticks, percent=self.stats != "n"
        )
        if self.lying:
            at = self._names_left(ax, names, first)
        else:
            at = self._names_below(ax, [panel.text(n) for n in names])
            self.under_bars.draw(ax, panel, names, at)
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

    def _turn(self) -> None:
        """Names that are wider than their bars stand upright, each at its bar."""
        names = [p.text(n) for p in self.panels for n in p.slots]
        self.turned, self.letters, self.under = False, SIZE, 0.0
        lines = [self._under(n) for n in names]
        if self.lying or max(map(wide, lines), default=0) <= self.slot - 2:
            return
        self.turned = True
        self.letters = min(SIZE, (self.slot - 1) / 1.15)
        if self.letters < SMALL:
            raise InputError(
                f"lying=False: {len(set(names))} names have no room below the bars. "
                "Write lying=True, choose fewer bars with at_least=, or make the "
                "figure wider with size=."
            )
        self.under = max(map(wide, map(self._under, names))) - 1.2 * SIZE

    def _under(self, name: str) -> str:
        """A name below its bar, in lines that have room there."""
        if not self.turned:
            room = self.slot - 4
        else:
            two = 2.4 * self.letters <= self.slot
            room = max(TURNED, wide(name) / 2 + 20) if two else np.inf
        return "\n".join(
            x for part in name.split("\n") for x in wrapped(part, room, SIZE)
        )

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
            head = self.draft.heading(head) if said is None else said
            column = TextColumn(head, texts, "left")
            columns_beside(ax, "left", [column], at, gap=7)
        return at

    def _names_below(self, ax: Any, names: list[str]) -> list[float]:
        at = [float(i) for i in range(len(names))]
        ax.set(xlim=(-0.5, max(len(names), 1) - 0.5))
        ax.set_xticks(at, [self._under(n) for n in names])
        ax.tick_params(axis="x", length=0)
        for text in ax.get_xticklabels():
            text.set_parse_math(False)
            if self.turned:
                text.set(rotation=90, size=self.letters, linespacing=1.1)
                text.set(ha="center", va="top", multialignment="right")
        label = self.draft.x.label
        if label is None:
            head = "" if self.stack is True else self.terms.label
            label = self.draft.heading(head)
        ax.set_xlabel(label, parse_math=False)
        return at

    def _look(self, name: str) -> dict[str, Any]:
        look = bar_look(self.look[name])
        if self.shades:  # a white part is still seen as one of its group
            look |= {"edgecolor": self.look[name].line, "linewidth": 0.9}
        return look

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
                look = self._look(part.name)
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
        high = 72 * self.draft.size[1] - 70 - self.under
        return high / down - 30 - self.under_bars.high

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
            from ..stat.shares import SHARE_INTERVALS

            draft.note(
                f"Error bars = {100 * self.confidence:.10g}% CI for the percentage "
                f"({SHARE_INTERVALS[self.method][0]})."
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
        if self.shades and draft.tells([group_name(g) for g in self.terms.groups]):
            draft.legend(
                [
                    Entry(self._legend_name(g), "bar", bar_look(look))
                    for g, look in zip(
                        self.terms.groups, self.groups.values(), strict=True
                    )
                ]
            )
        if self.stack and self.levels:
            if self.shades:
                gray = Style("#5F6672", "#5F6672", "-", "circle")
                parts = _shades({"": gray}, self.levels)
                self.look = {n: parts[f", {n}"] for n in self.levels}
            title = (
                ""
                if self.stack is True
                else self.terms.asked.data.label(str(self.stack))
            )
            draft.legend(
                [Entry(n, "bar", self._look(n)) for n in self.levels], title
            )
        elif draft.tells([group_name(g) for g in self.terms.groups]):
            draft.legend(
                [Entry(self._legend_name(g), "bar", bar_look(self.look[group_name(g)]))
                 for g in self.terms.groups]
            )  # fmt: skip
        below = any(p.below for p in self.panels)
        if len(self.panels) > 1 and len(self.terms.groups) > 1 and below:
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
        notes = note_lines(draft.notes, 72 * width - 2 * PAD)
        titles = max(t.count("\n") + 1 for t in self._titles())
        titles = titles if any(self._titles()) else 0
        for page, rows in zip(draft.pages, self.high, strict=True):
            more = down * (1.25 * SIZE * (titles + 1) + 16) + 1.25 * SIZE * 2
            more += 1.3 * SMALL * len(notes) + 7 + 2 * PAD
            page.set_size_inches(width, (down * rows + more) / 72, forward=False)


class _Below:
    """``numbers_below=["n", "n (%)"]``: a row for each group below upright bars."""

    def __init__(self, said: Any, chart: _Chart) -> None:
        self.chart = chart
        self.patterns: list[Pattern] = []
        if said is None or said is False:
            return
        if chart.stack is True:
            raise InputError(
                "numbers_below=: with stack=True a bar is a whole group, and its N "
                "stands at its name. Leave numbers_below= out."
            )
        if said is True:
            said = "n"
        if isinstance(said, Mapping):
            said = [f"{head}: {one}" for one, head in said.items()]
        self.patterns = list(read_all(said, "percent", "numbers_below="))
        for p in self.patterns:
            if not {*p.names} <= {"n", "N", "percent"}:
                raise InputError(
                    f"numbers_below=: {p.text!r} does not fit here. Write for example "
                    '"n", "n/N" or "n (%)".'
                )

    def _blocks(
        self, panel: _Panel, names: Sequence[str]
    ) -> dict[str, dict[str, list[str]]]:
        board = Board(Look())
        out: dict[str, dict[str, list[str]]] = {}
        groups = [group_name(g) for g in self.chart.terms.groups]
        for p in self.patterns:
            head = "Number of subjects" if p.text.strip() == "n" else p.label()
            rows = {}
            for i, group in enumerate(groups):
                texts = []
                for name in names:
                    bar = panel.slots[name][i]
                    n, of = sum(part.n for part in bar), bar[0].out_of
                    values = {"n": n, "N": of, "percent": Count(n, of).percent}
                    text = board.write(p, Have(values, n, of), {}, table="figure")
                    texts.append(self.chart.draft.local(text))
                rows[group] = texts
            if len(groups) == 1:
                out.setdefault("", {})[head] = rows[groups[0]]
            else:
                out[head] = rows
        return out

    @property
    def _heads(self) -> list[str]:
        groups = [group_name(g) for g in self.chart.terms.groups]
        heads = ["Number of subjects" if p.text.strip() == "n" else p.label()
                 for p in self.patterns]  # fmt: skip
        return heads + groups * (len(groups) > 1)

    @property
    def width(self) -> float:
        """Of the names left of the numbers, in points."""
        return max(map(wide, self._heads), default=0.0) if self.patterns else 0.0

    @property
    def high(self) -> float:
        """Of all rows, in points."""
        count = len(self.chart.terms.groups)
        lines = len(self.patterns) * (count + 1 if count > 1 else 1)
        return lines * 1.4 * SIZE + STEP * bool(lines)

    def check(self) -> None:
        """Stop if the texts of two bars would touch."""
        slot = self.chart.slot
        for panel in self.chart.panels if self.patterns else ():
            for rows in self._blocks(panel, [*panel.slots]).values():
                most = max(wide(t) for row in rows.values() for t in row)
                if most + 4 > slot:
                    size = self.chart.draft.size
                    more = len(panel.slots) * self.chart.across * (most + 6 - slot) / 72
                    raise InputError(
                        "numbers_below=: the numbers have no room below their bars. "
                        f"Write size=({size[0] + more:.1f}, {size[1]:g}), a shorter "
                        'text such as "n", or fewer panels in a row with '
                        "panel_columns=."
                    )

    def draw(
        self, ax: Any, panel: _Panel, names: Sequence[str], at: Sequence[float]
    ) -> None:
        if not self.patterns or not names:
            return
        blocks = self._blocks(panel, names)
        if self.chart.draft._place[ax][1] > 0:  # the names stand only at the left
            blocks = {
                " " * i: {" " * (j + 1): row for j, row in enumerate(rows.values())}
                for i, rows in enumerate(blocks.values())
            }
        rows_below(ax, blocks, at, self.chart.under)


def _shades(groups: Mapping[str, Style], levels: Sequence[str]) -> dict[str, Style]:
    """Each part of each group: from the color of the group to white.

    From light to the color, if the parts say how severe an event is.
    """
    from matplotlib.colors import to_hex

    out = {}
    steps = np.linspace(0, 1, len(levels)) if len(levels) > 1 else np.zeros(1)
    if all(severity(n) is not None for n in levels):
        steps = 0.8 * steps[::-1]  # white would look like nothing
    for name, style in groups.items():
        for level, step in zip(levels, steps, strict=True):
            fill = _between(to_hex(style.line), "#FFFFFF", float(step))
            out[f"{name}, {level}"] = replace(style, fill=fill)
    return out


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
