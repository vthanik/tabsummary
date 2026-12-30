"""Adverse events: percent of each group at the left, the difference at the right."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._errors import InputError, nearest, one_of, warn
from .._groups import Group, many
from .._order import directions
from . import _axes
from ._base import (
    HIGH,
    ON_A_PAGE,
    PAD,
    SIZE,
    SMALL,
    WIDE,
    Draft,
    Entry,
    Figure,
    TextColumn,
    columns_beside,
    even_pages,
    figure,
    note_lines,
    point_look,
    put,
    wide,
    wrapped,
)  # fmt: skip
from ._colors import HAIR, INK, check_color, line_type, styled
from ._read import people_text
from ._terms import (
    MEASURES,
    Term,
    Terms,
    Triple,
    axis_of_effects,
    drawn_effect,
    effect,
    effect_label,
    read_terms,
    reference_group,
)
from ._visits import group_name, legend_text

LINE = 10.6
"""Between two comparisons of one term, in points."""
ROW = 16.5
LABEL = 150.0
"""A longer name takes a second line."""
BESIDE = 7.0
"""Size of the percents beside the dots."""
TIGHT = 0.7
"""The rows can stand so much closer before their texts touch."""


@figure(
    "panels", "marks", "numbers_below", "y_axis", "x_lines", "y_lines",
    also=("symbols",),
)  # fmt: skip
def dots(
    data: IntoDataFrame | None = None,
    column: str | None = None,
    *,
    compare: str | None = None,
    measure: Literal["difference", "risk ratio", "odds ratio"] = "difference",
    heading: str | None = None,
    at_least: int | str | None = None,
    sort: str | Sequence[str] | Mapping[str, str | Sequence[str]] | None = None,
    ascending: bool
    | Sequence[bool]
    | Mapping[str, bool | Sequence[bool]]
    | None = None,
    at_risk: Mapping[str, Mapping[str, Any]] | None = None,
    percents: Literal["beside", "columns", False] = False,
    numbers_beside: bool = True,
    effect_axis: Mapping[str, Any] | None = None,
    effect_line: Mapping[str, str] | None = None,
    method: str | None = None,
    confidence: float = 0.95,
    per_page: int | None = None,
    **words: Any,
) -> Figure:
    """Draw the percent of subjects with each adverse event as dots.

    Dots at the left show the percent in each group. With ``compare``, the right side
    shows the difference to the reference group with its confidence interval.

    Args:
        data: Data frame with one row for each event. A subject with several rows is
            counted once. Subjects without an event are not in it, so the figure also
            needs all subjects, from ``ts.subject_data`` or ``out_of``.
        column: Column with the name of the event, for example ``"AEDECOD"``. Each value
            becomes a row of the figure.
        compare: Reference group, for example ``compare="Placebo"``. The figure then has
            a second part at the right with the comparison of each other group and its
            interval. ``measure``, ``numbers_beside``, ``effect_axis``, ``effect_line``,
            ``method`` and ``confidence`` apply only to this part.
        measure: How two groups are compared. One of ``"difference"``, ``"risk ratio"``
            or ``"odds ratio"``.
        heading: Column with the class of the event, for example ``heading="AEBODSYS"``.
            Each class is shown as a bold heading with its events below it, and ``sort``
            applies within each class. Default: one list.
        at_least: Shows only events that reach this frequency in at least one group: a
            percent, ``at_least="5%"``, or a number of subjects, ``at_least=10``.
            Default: all events. A note states the limit.
        sort: Order of the events, from top to bottom. One of ``"effect"``,
            ``"subjects"``, ``"events"`` or ``"alphabet"``.
        ascending: Direction of ``sort``, as in `ts.counts`: ``True`` for the smallest
            number first or A to Z, ``False`` for the opposite. Default: the direction
            that ``sort`` describes.
        at_risk: For events that only some subjects can have: the name of the event,
            then the condition for the subjects who can have it, for example
            ``at_risk={"Prostate cancer": {"SEX": "M"}}``. Only these subjects count in
            its percent. If another subject has the event, a warning says so.
        percents: Also prints the percentages. ``"beside"``: each one beside its dot, in
            the color of the group. ``"columns"``: columns with n (%) between the names
            and the dots.
        numbers_beside: If ``True``, prints the effects and their intervals at the
            right. ``False`` makes the figure narrower.
        effect_axis: Settings of the axis of the comparisons, with the same keys as
            ``x_axis``: ``{"ticks": "every 20", "min": -20, "max": 40, "label": "High
            dose minus placebo"}``. ``x_axis`` is the axis of the percentages.
        effect_line: Look of the line at 0, or at 1 for a ratio, where there is no
            effect: ``{"color": "red", "line_type": "dashed"}``. Default: a thin black
            line.
        method: Method for the confidence interval of the comparison. The first one of
            each line is the default.
        confidence: Confidence level, between 0 and 1. For example, ``confidence=0.90``
            gives 90% intervals.
        per_page: Maximum number of events on a page, for example ``per_page=15``. The
            others continue on the next page with the same axes. Default: 20, or fewer
            with three or more groups. The events are distributed evenly over the pages.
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
        >>> people = pd.DataFrame({"id": range(8), "arm": ["A", "B"] * 4})
        >>> events = pd.DataFrame({"id": [1, 3, 5, 0], "term": ["Rash"] * 4})
        >>> plot = ts.plot.dots(
        ...     events, "term", id="id", by="arm", out_of=people, compare="A"
        ... )
        >>> plot.numbers["percent"].tolist()
        [25.0, 75.0]
    """
    one_of(measure, tuple(MEASURES), "measure")
    if percents is not False:
        one_of(percents, ("beside", "columns"), "percents")
    if per_page is not None and (not isinstance(per_page, int) or per_page < 1):
        raise InputError("per_page=: write how many events stand on a page, 20.")
    if isinstance(sort, list | tuple) and "effect" in sort:
        if len(sort) > 1:
            raise InputError('sort=: "effect" stands alone, without a list.')
        sort = "effect"
    by_effect = compare is not None and (
        sort == "effect" or (sort is None and column not in (words.get("levels") or {}))
    )
    up = directions(ascending, 1)[0] is True if by_effect else False
    needs = {
        'sort="effect"': sort == "effect", "effect_axis=": effect_axis is not None,
        "effect_line=": effect_line is not None,
        "method=": method is not None, "measure=": measure != "difference",
        "confidence=": confidence != 0.95,
    }  # fmt: skip
    for word, said in needs.items():
        if said and compare is None:
            raise InputError(f"{word} needs compare=, the group to compare with.")
    terms, draft = read_terms(
        "dots", data, column, words, heading=heading, at_least=at_least,
        sort=None if sort == "effect" else sort,
        ascending=None if by_effect else ascending, at_risk=at_risk,
        confidence=confidence,
    )  # fmt: skip
    ref = None
    others: list[Group] = []
    if compare is not None:
        ref, others = reference_group(terms, compare)
    chart = _Chart(terms, draft, measure, ref, others, words, percents or "")
    chart.line = _line_look(effect_line)
    chart.calculate(confidence, method)
    if by_effect:
        chart.sort(up)
    right = _axes.read_axis(effect_axis, "effect_axis")
    if words.get("size") is None:
        # Between two plots and a column of numbers there is no room for a legend.
        draft.size = (WIDE + min(chart.legend_room / 72, 2.8), HIGH)
    chart.draw(right, per_page, numbers_beside)
    chart.finish()
    chart.fit(words.get("size") is None)
    count = len({t.name for t in terms.lines if not t.is_heading})
    alt = f"Percent of subjects with each of {many(count, 'event')}, {terms.label}"
    alt += ", by group: " + ", ".join(map(group_name, terms.groups))
    if ref is not None:
        alt += f", with the {measure} to {group_name(ref)}"
    return draft.finish(chart.rows, f"{alt}, {people_text(terms.people)}")


def _line_look(said: Any) -> dict[str, Any]:
    """``effect_line=``."""
    out: dict[str, Any] = {"color": INK, "lw": 0.8}
    if said is None:
        return out
    keys = ("color", "line_type")
    if not isinstance(said, Mapping):
        raise InputError(
            'effect_line=: write a dictionary, {"color": "red", "line_type": "dashed"}.'
        )
    for key in said:
        if key not in keys:
            raise InputError(
                f"effect_line=: {key!r} is not known. {nearest(key, keys, 'Words are')}"
            )
    if "color" in said:
        out["color"] = check_color(said["color"], "effect_line=")
    if "line_type" in said:
        out["ls"] = line_type(said["line_type"], "effect_line=")
    return out


@dataclass
class _Row:
    term: Term
    text: str
    high: float = 0.0
    """In points."""
    effects: dict[str, Triple] = field(default_factory=dict)
    """By key of the group: estimate, low, high."""


class _Chart:
    def __init__(
        self, terms: Terms, draft: Draft, measure: str, ref: Group | None,
        others: list[Group], words: Mapping[str, Any], percents: str,
    ) -> None:  # fmt: skip
        self.terms, self.draft, self.measure = terms, draft, measure
        self.ref, self.others = ref, others
        self.percents = percents
        self.line = _line_look(None)
        self.names = {g.key: group_name(g) for g in terms.groups}
        self.look = styled(
            [*self.names.values()], words, places=terms.asked.people.places
        )
        self.rows: list[dict[str, Any]] = []
        self.methods: dict[str, None] = {}
        self.cut = self.open = False
        self.high: list[float] = []
        """Of the rows of each page, in points."""
        self.apart = len(terms.groups) > 2
        """Groups stand above each other in a row, if there are more than two."""
        self.step = 9.6 if self.apart and percents == "beside" else 5.4
        """Between two groups in a row."""
        least = max(ROW, len(others) * LINE + 5, 5.0 * len(terms.groups) + 6)
        if self.apart and percents == "beside":
            least = max(least, self.step * len(terms.groups) + 5)
        self.lines = []
        for t in terms.lines:
            room = LABEL if t.is_heading or not t.heading else LABEL - 9
            lines = wrapped(t.name, 1.2 * room if t.is_heading else room, SIZE)
            high = max(ROW if t.is_heading else least, 1.2 * SIZE * len(lines) + 6)
            self.lines.append(_Row(t, "\n".join(lines), high))

    @property
    def ratio(self) -> bool:
        return self.measure != "difference"

    # ---- numbers

    def calculate(self, confidence: float, method: str | None) -> None:
        self.level = f"{100 * confidence:.10g}% CI"
        if self.ref is None:
            return
        for row in self.lines:
            b = row.term.counts[self.ref.key]
            for g in self.others if not row.term.is_heading else ():
                a = row.term.counts[g.key]
                if not a.out_of or not b.out_of:
                    continue
                found = effect(self.measure, a, b, confidence, method)
                if found.conf_method:
                    self.methods[found.conf_method] = None
                row.effects[g.key] = drawn_effect(self.measure, a, b, found)

    def sort(self, up: bool) -> None:
        """The largest effect on top, or the smallest, inside each class."""

        def place(row: _Row) -> tuple[bool, float]:
            found = [v[0] for v in row.effects.values() if v[0] == v[0]]
            if not found:
                return True, 0
            return False, min(found) if up else -max(found)

        blocks: list[list[_Row]] = []
        for row in self.lines:
            if row.term.is_heading or not blocks:
                blocks.append([])
            blocks[-1].append(row)
        self.lines = []
        for block in blocks:
            first = block[:1] if block[0].term.is_heading else []
            self.lines += first + sorted(block[len(first) :], key=place)

    # ---- drawing

    @property
    def width(self) -> float:
        """About how wide one of the two plots is, in points."""
        names = [wide(r.text, r.term.is_heading) for r in self.lines]
        room = 72 * self.draft.size[0] - max(names, default=0) - 30 - self.gap
        room -= sum(c.width + 13 for c in self._columns(self.lines))
        room -= self.legend_room
        if self.ref is None:
            return max(room, 60)
        return max((room - 20 - 100 * self.beside) / 2 - 6, 60)

    @property
    def gap(self) -> float:
        """More room between the names and the axis, for a percent left of its dot."""
        return wide("99.9%", size=BESIDE) if self.percents == "beside" else 0.0

    def _columns(self, page: Sequence[_Row]) -> list[TextColumn]:
        """The numbers and percents of each group."""
        if self.percents != "columns":
            return []
        return [
            TextColumn(
                f"{self.names[g.key]}\nn (%)",
                ["" if r.term.is_heading else self._cell(r.term.counts[g.key])
                 for r in page],
                "center",
            )
            for g in self.terms.groups
        ]  # fmt: skip

    def _cell(self, count: Any) -> str:
        if not count.out_of:
            return "NE"
        return f"{count.n} ({self.draft.number(count.percent, 1)})"

    @property
    def legend_room(self) -> float:
        names = [*self.names.values()]
        if not self.draft.legend_beside or not self.draft.tells(names):
            return 0.0
        return max(wide(legend_text(g)) for g in self.terms.groups) + 25

    @property
    def ticks(self) -> int:
        """Marks that have room on an axis."""
        return int(min(max(self.width / 24, 2), 6))

    def draw(self, right: _axes.Axis, per_page: int | None, beside: bool) -> None:
        self.beside = beside
        most = max(
            (c.percent for r in self.lines for c in r.term.counts.values()
             if not r.term.is_heading and c.out_of), default=0.0,
        )  # fmt: skip
        left = self.draft.x
        ends = self._ends(right)
        for page in self._pages(per_page):
            whole = sum(r.high for r in page) or ROW
            self.high.append(whole)
            count = 1 if self.ref is None else 2
            axes = self.draft.page([""] * count, columns=2)
            self.draft.x = left
            label = "\n".join(wrapped("Subjects with event (%)", self.width, SIZE))
            self.draft.axis(axes[0], "x", 0, max(most, 1), label, most=self.ticks)
            if self.ref is not None:
                self.draft.x = replace(ends, word="effect_axis")
                self._effect_axis(axes[1])
            for ax in axes:
                ax.set(ylim=(0, whole), yticks=[], ylabel="")
            self._rows(axes, page, whole, beside)

    def _pages(self, per_page: int | None) -> list[list[_Row]]:
        """A class that goes on on the next page gets its heading again."""
        items: list[tuple[_Row | None, _Row]] = []
        head = None
        for row in self.lines:
            if row.term.is_heading:
                head = row
            else:
                items.append((head, row))
        out = []
        high = min((row.high for _, row in items), default=ROW)
        most = int(ON_A_PAGE * ROW / high)  # several groups need higher rows
        per_page = per_page or even_pages(len(items), most)
        for i in range(0, max(len(items), 1), per_page):
            page: list[_Row] = []
            last = None
            for head, row in items[i : i + per_page]:
                if head is not None and head is not last:
                    page.append(head)
                last = head
                page.append(row)
            out.append(page)
        return out

    def _ends(self, right: _axes.Axis) -> _axes.Axis:
        """The axis of the effects, the same on every page."""
        if self.ref is None:
            return right
        found = [v for r in self.lines for v in r.effects.values()]
        middles, ends = [v[0] for v in found], [e for v in found for e in v[1:]]
        right, self.limits = axis_of_effects(right, self.measure, middles, ends)
        return right

    def _effect_axis(self, ax: Any) -> None:
        assert self.ref is not None
        names = [group_name(g) for g in self.others]
        label = effect_label(self.measure, group_name(self.ref), names)
        label = "\n".join(wrapped(label, self.width, SIZE))
        ends = "ticks" if self.ratio else "data"
        self.draft.axis(ax, "x", *self.limits, label, most=self.ticks, ends=ends)
        ax.spines["left"].set_visible(False)
        ax.axvline(1.0 if self.ratio else 0.0, **self.line, zorder=1.6)

    def _rows(
        self, axes: Sequence[Any], page: Sequence[_Row], whole: float, beside: bool
    ) -> None:
        top = whole
        ys, texts, text_ys = [], [], []
        for row in page:
            y = top - row.high / 2
            top -= row.high
            ys.append(y)
            if row.term.is_heading:
                continue
            for ax in axes:
                ax.axhline(y, color=HAIR, lw=0.8, zorder=0.5)
            self._percents(axes[0], row, y)
            for i, g in enumerate(self.others):
                at = y + ((len(self.others) - 1) / 2 - i) * LINE
                texts.append(self._effect(axes[1], row, g, at))
                text_ys.append(at)
        names = TextColumn(
            self.draft.heading(self.terms.title), [r.text for r in page], "left",
            [r.term.is_heading for r in page],
            [int(bool(r.term.heading) and not r.term.is_heading) for r in page],
        )  # fmt: skip
        columns = [names, *self._columns(page)]
        columns_beside(axes[0], "left", columns, ys, gap=8 + self.gap)
        if not page:
            put(axes[0], "No events", 0.5, 0.5, across="axes", up="axes")
        if self.ref is not None and beside and texts:
            head = "Difference" if not self.ratio else MEASURES[self.measure]
            column = TextColumn(f"{head}\n({self.level})", texts, "left")
            columns_beside(axes[1], "right", [column], text_ys)

    def _symbol(self, name: str) -> dict[str, Any]:
        look = self.look[name]
        full = name == next(iter(self.look)) or self.apart or look.own
        out = point_look(look.marker, look.line, full)
        if not full:
            # Both groups at the same percent: an open square around a full circle.
            out |= {"markerfacecolor": "none", "markersize": 6.6}
        return out | {"markersize": 5.4} if self.apart else out

    def _percents(self, ax: Any, row: _Row, y: float) -> None:
        crowd = len(self.names)
        step = min(self.step, (row.high - 5) / crowd) if self.apart else 0.0
        for i, g in enumerate(self.terms.groups):
            count = row.term.counts[g.key]
            name = self.names[g.key]
            effect_ = row.effects.get(g.key, (np.nan,) * 3)
            self.rows.append(
                {
                    "heading": "" if row.term.is_heading else row.term.heading,
                    "event": row.term.name, "group": name, "n": count.n,
                    "N": count.out_of, "percent": count.percent, "effect": effect_[0],
                    "low": effect_[1], "high": effect_[2],
                }
            )  # fmt: skip
            if not count.out_of:
                continue
            at = y + ((crowd - 1) / 2 - i) * step
            text = self.draft.number(count.percent, 1)
            tip = f"{row.term.name}, {name}: {count.n} of {count.out_of} ({text}%)"
            self.draft.points(ax, name, [count.percent], [at], self._symbol(name), tip)
            self.draft.count(name, 1)
            if self.percents == "beside":
                # The lower percent has its text at the left, the higher at the right.
                others = [
                    (c.percent, k)
                    for k, one in enumerate(self.terms.groups)
                    if (c := row.term.counts[one.key]).out_of
                ]
                left = crowd == 2 and len(others) == 2 and min(others)[1] == i
                put(
                    ax, f"{text}%", count.percent, at, -5.5 if left else 5.5, 0,
                    ha="right" if left else "left", color=self.look[name].line,
                    fontsize=BESIDE, zorder=2.8,
                    bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.4},
                )  # fmt: skip

    def _effect(self, ax: Any, row: _Row, g: Group, y: float) -> str:
        """Draw one comparison, and give its text."""
        middle, a, b = row.effects.get(g.key, (float("nan"),) * 3)
        if middle != middle:
            return "no events" if g.key in row.effects else ""
        name = self.names[g.key]
        one = len(self.others) == 1
        color = INK if one else self.look[name].line
        low, high = sorted(ax.get_xlim())
        if self.ratio and (middle == 0 or np.isinf(middle)):
            right = middle > 0
            self.open = True
            symbol = point_look(">" if right else "<", color, False)
            self.draft.points(ax, "effects", [high if right else low], [y], symbol)
            self.draft.count("effects", 1)
            return self._only(g if right else self.ref)
        start, end = (max(a, low), min(b, high)) if a == a and b == b else (middle,) * 2
        if end > start:
            (bar,) = ax.plot(
                [start, end], [y, y], color=color, lw=1.2, zorder=2, clip_on=False,
                solid_capstyle="butt",
            )  # fmt: skip
            self.draft.tag(bar, "intervals")
            self.draft.count("intervals", 2)
        for at, missed, marker in ((low, a < low, "<"), (high, b > high, ">")):
            if missed:
                self.cut = True
                ax.plot(
                    [at], [y], marker=marker, ms=5, color=color, mew=0, ls="none",
                    clip_on=False, zorder=2,
                )  # fmt: skip
        places = 2 if self.ratio else 1
        text = self.draft.number(middle, places)
        if a == a and b == b:
            text += f" ({self.draft.interval(a, b, places)})"
        symbol = point_look("o" if one else self.look[name].marker, color)
        symbol["markersize"] = 5.4
        tip = f"{row.term.name}, {name}: {text}"
        self.draft.points(ax, "effects", [middle], [y], symbol, tip)
        self.draft.count("effects", 1)
        return text

    def _only(self, g: Group | None) -> str:
        assert g is not None
        name = group_name(g)
        return f"only in {name}" if len(name) < 16 else "one group only"

    # ---- legend, notes and size

    def fit(self, free: bool) -> None:
        """Each page as high as its rows, its headings, its axis and its notes need.

        ``free``: the user wrote no size. Else tell if the rows have no room.
        """
        self.draft.grows = free
        width = self.draft.size[0]
        notes = note_lines(self.draft.notes, 72 * width - 2 * PAD)
        for page, rows in zip(self.draft.pages, self.high, strict=True):
            labels = [ax.get_xlabel().count("\n") + 1 for ax in page.axes]
            two = self.beside and self.ref is not None
            heads = 2 if two or self.percents == "columns" else 1
            more = 1.25 * SIZE * (max(labels) + heads + 1) + 18
            more += 1.3 * SMALL * len(notes) + 7 + 2 * PAD
            need = (max(rows, 30) + more) / 72
            if free:
                page.set_size_inches(width, need, forward=False)
            elif self.draft.size[1] < TIGHT * need:
                high = np.ceil(10 * need) / 10
                warn(
                    f"size=: {len(self.lines)} rows need a height of {high:g} inches. "
                    f"Write size=({width:g}, {high:g}), or fewer events on a page with "
                    "per_page=."
                )
                return

    def finish(self) -> None:
        for method in self.methods:
            how = "on the log scale" if method == "log" else method
            self.draft.note(f"Lines = {self.level} for the {self.measure} ({how}).")
        if self.cut:
            self.draft.note("Arrow = interval extends beyond the axis range.")
        if self.open:
            self.draft.note(
                "Open triangle = event in only one of the two groups; ratio not "
                "estimable."
            )
        if self.draft.tells([*self.names.values()]):
            self.draft.legend(
                [Entry(legend_text(g), "point", self._symbol(self.names[g.key]))
                 for g in self.terms.groups]
            )  # fmt: skip
