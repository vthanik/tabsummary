"""Two groups back to back: how many subjects of each have which event."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

from narwhals.stable.v2.typing import IntoDataFrame

from .._errors import InputError, one_of
from .._groups import SINGLE, Group, many
from ._base import (
    PAD,
    SIZE,
    SMALL,
    STEP,
    Draft,
    Entry,
    Figure,
    TextColumn,
    bar_look,
    check_whole,
    columns_beside,
    even_pages,
    figure,
    note_lines,
    put,
    wide,
    wrapped,
)  # fmt: skip
from ._colors import INK, styles
from ._levels import part_styles
from ._read import people_text
from ._terms import Term, Terms, read_terms
from ._visits import group_name, legend_text

STATS = ("percent", "n")
LABEL = 150.0
"""A longer name takes a second line."""
THICK = 10.0
ROW = 15.0
"""One line, in points."""


@figure("panels", "marks", "numbers_below", "y_axis", "y_lines")
def butterfly(
    data: IntoDataFrame | None = None,
    column: str | None = None,
    *,
    stack: str | None = None,
    stats: Literal["percent", "n"] = "percent",
    numbers: bool = True,
    at_least: int | str | None = None,
    sort: str | Sequence[str] | Mapping[str, str | Sequence[str]] | None = None,
    ascending: bool
    | Sequence[bool]
    | Mapping[str, bool | Sequence[bool]]
    | None = None,
    at_risk: Mapping[str, Mapping[str, Any]] | None = None,
    per_page: int | None = None,
    **words: Any,
) -> Figure:
    """Draw mirrored bars that compare the events of two groups.

    The bars of one group extend to the left, those of the other to the right, on the
    same scale. The names of the events are between them.

    Args:
        data: Data frame with one row for each event. A subject with several rows is
            counted once. Subjects without an event are not in it, so the figure also
            needs all subjects, from ``ts.subject_data`` or ``out_of``.
        column: Column to count, for example ``"AEDECOD"``, or a column of the subjects
            such as ``"AGEGR1"``. Each value becomes a row.
        stack: Column with the severity of the event, for example ``stack="AESEV"``.
            Each bar is divided from mild, in the middle, to severe, at the end. A
            subject with several events of the same kind is counted once, at the worst,
            so the length of the bar does not change.
        stats: Length of the bars. One of ``"percent"`` or ``"n"``.
        numbers: If ``True``, prints the percent or the number at the end of each bar.
        at_least: Shows only events that reach this frequency in at least one group: a
            percent, ``at_least="5%"``, or a number of subjects, ``at_least=10``.
            Default: all events. A note states the limit.
        sort: Order of the events, from top to bottom. One of ``"subjects"``,
            ``"events"`` or ``"alphabet"``.
        ascending: Direction of ``sort``, as in `ts.counts`: ``True`` for the smallest
            number first or A to Z, ``False`` for the opposite. Default: the direction
            that ``sort`` describes.
        at_risk: For events that only some subjects can have: the name of the event,
            then the condition for the subjects who can have it, for example
            ``at_risk={"Prostate cancer": {"SEX": "M"}}``. Only these subjects count in
            its percent. If another subject has the event, a warning says so.
        per_page: Maximum number of events on a page, for example ``per_page=15``. The
            others continue on the next page with the same axes. Default: 20. The events
            are distributed evenly over the pages.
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
        >>> plot = ts.plot.butterfly(events, "term", id="id", by="arm", out_of=people)
        >>> plot.numbers["percent"].tolist()
        [25.0, 75.0]
    """
    one_of(stats, STATS, "stats")
    if stack is not None and not isinstance(stack, str):
        raise InputError('stack=: write one column such as "severity".')
    check_whole(per_page, "per_page")
    try:
        terms, draft = read_terms(
            "butterfly", data, column, words, stack=stack, at_least=at_least,
            sort=sort, ascending=ascending, at_risk=at_risk,
        )  # fmt: skip
    except InputError as error:
        if stack and str(error).startswith("highest="):
            raise InputError("stack=" + str(error).removeprefix("highest=")) from None
        raise
    _check(terms, draft)
    chart = _Chart(terms, draft, stack, stats, words)
    chart.draw(numbers, per_page)
    chart.finish()
    what = "Number" if stats == "n" else "Percent"
    left, right = map(group_name, terms.groups)
    alt = (
        f"{what} of subjects by {terms.label}, {many(len(terms.lines), 'line')}, "
        f"{left} at the left and {right} at the right"
    )
    if terms.levels:
        alt += ", in parts: " + ", ".join(terms.levels)
    return draft.finish(chart.rows, f"{alt}, {people_text(terms.people)}")


def _check(terms: Terms, draft: Draft) -> None:
    names = [group_name(g) for g in terms.groups]
    by = terms.asked.people.by
    if not by:
        raise InputError("butterfly(): write by=, the column with the two groups.")
    if len(names) != 2:
        has = f"{by[0]} has {many(len(names), 'group')}"
        text = f"butterfly(): there are two sides, but {has}."
        alone = [group_name(g) for g in terms.groups if g.kind == SINGLE]
        if len(alone) < len(names):
            text += " Leave out total= and pool=."
        if len(alone) > 2:
            said = terms.asked.levels.get(by[0])
            known = said if isinstance(said, Mapping) else {}
            data = {n: known.get(n, n) for n in alone}
            first, *rest = alone
            ends = [first, rest[-1]]
            two = {n: data[n] for n in ends} if known else ends
            others = [v for n in rest for v in _listed(data[n])]
            joined = {first: data[first], "Others": others}
            text += (
                f" Choose two, levels={ {by[0]: two} }, or combine some, "
                f"levels={ {by[0]: joined} }."
            )
        raise InputError(text)
    if draft.x.log or draft.x.min not in (None, 0):
        raise InputError("x_axis=: bars must start at 0.")
    if draft.x.reverse:
        raise InputError('x_axis=: "reverse" has no meaning here. Use levels=.')


def _listed(value: Any) -> list[Any]:
    return [*value] if isinstance(value, list | tuple) else [value]


@dataclass
class _Row:
    term: Term
    lines: list[str]

    @property
    def high(self) -> float:
        """In points."""
        return max(ROW, 1.2 * SIZE * len(self.lines) + 4)


class _Chart:
    def __init__(
        self, terms: Terms, draft: Draft, stack: str | None, stats: str,
        words: Mapping[str, Any],
    ) -> None:  # fmt: skip
        self.terms, self.draft, self.stack, self.stats = terms, draft, stack, stats
        self.own_size = words.get("size") is not None
        colors = words.get("colors")
        names = [group_name(g) for g in terms.groups]
        if stack is None:
            self.look = styles(names, colors, places=terms.asked.people.places)
        else:
            self.look = part_styles(terms.levels, colors, ordered=True)
        self.rows: list[dict[str, Any]] = []
        room = min(LABEL, 0.36 * 72 * draft.size[0])
        self.lines = [_Row(t, wrapped(t.name, room, SIZE)) for t in terms.lines]
        self.high: list[float] = []
        self.cut = 0

    # ---- what is counted

    def _size(self, n: int, out_of: int) -> float:
        if self.stats == "n":
            return float(n)
        return 100 * n / out_of if out_of else 0.0

    def _parts(self, term: Term, g: Group) -> list[tuple[str, int]]:
        """The parts of one bar: the color, and how many subjects."""
        if self.stack is None:
            return [(group_name(g), term.counts[g.key].n)]
        found = self.terms.levels
        return [(k, term.parts.get(k, {}).get(g.key, 0)) for k in found]

    # ---- drawing

    def draw(self, numbers: bool, per_page: int | None) -> None:
        sizes = [
            self._size(c.n, c.out_of)
            for r in self.lines
            for c in r.term.counts.values()
        ]
        most = max(sizes, default=0) or (10.0 if self.stats == "n" else 100.0)
        label = "Number of subjects" if self.stats == "n" else "Subjects (%)"
        names = max([wide(x) for r in self.lines for x in r.lines] or [0])
        names = max(names, wide(self.terms.label, True))
        room = 72 * self.draft.size[0] - names - 60
        if self.stack and self.draft.legend_beside:
            head = self.terms.asked.data.label(self.stack)
            room -= max([wide(head, True), *(wide(k) + 25 for k in self.terms.levels)])
        self.width = max(room / 2, 40)
        few = int(min(max(self.width / 30, 2), 6))
        said = self.draft.x
        pad = 7 + STEP * any(self.draft.lines["x"].values())
        each = per_page or even_pages(len(self.lines))
        for i in range(0, max(len(self.lines), 1), each):
            page = self.lines[i : i + each]
            axes = self.draft.page(["", ""], columns=2)
            whole = sum(r.high for r in page) or 60.0
            self.high.append(whole)
            for ax, g, turned in zip(
                axes, self.terms.groups, (True, False), strict=True
            ):
                self.draft.x = replace(said, reverse=turned)
                self.draft.axis(
                    ax, "x", 0, most, label, most=few, percent=self.stats != "n"
                )
                ax.set(ylim=(0, whole), yticks=[], ylabel="")
                # The line at 0 is where the bars start, also at the left side.
                ax.spines["left"].set_visible(not turned)
                ax.spines["right"].set_visible(turned)
                ax.set_title(
                    "\n".join(wrapped(legend_text(g), self.width, SIZE)),
                    loc="right" if turned else "left", pad=pad, parse_math=False,
                )  # fmt: skip
            self._page(axes, page, whole, numbers)
        self.draft.x = said

    def _page(self, axes: Any, page: list[_Row], whole: float, numbers: bool) -> None:
        at, top = [], whole
        for row in page:
            at.append(top - row.high / 2)
            top -= row.high
            for ax, g in zip(axes, self.terms.groups, strict=True):
                self._bar(ax, row.term, g, at[-1], numbers)
        texts = ["\n".join(r.lines) for r in page]
        head = self.draft.heading(self.terms.title)
        middle = TextColumn(head, texts, "center")
        columns_beside(axes[1], "left", [middle], at, gap=9)
        if not page:
            put(axes[1], "No values", 0.5, 0.5, across="axes", up="axes")

    def _bar(self, ax: Any, term: Term, g: Group, y: float, numbers: bool) -> None:
        count, name = term.counts[g.key], group_name(g)
        limit = max(ax.get_xlim())
        start = 0
        for part, n in self._parts(term, g):
            size = self._size(n, count.out_of)
            percent = 100 * n / count.out_of if count.out_of else float("nan")
            self.rows.append(
                {
                    "name": term.name, "group": name,
                    "part": part if self.stack else "", "n": n, "N": count.out_of,
                    "percent": percent,
                }
            )  # fmt: skip
            if n:
                left = self._size(start, count.out_of)
                (one,) = ax.barh(
                    [y], [size], THICK, left=left, zorder=2, **bar_look(self.look[part])
                )
                tip = f"{term.name}, {name}: " + (f"{part}, " if self.stack else "")
                tip += f"{n} of {count.out_of} ({self.draft.number(percent, 1)}%)"
                self.draft.tag(one, part, tip)
                self.draft.count(part, 1)
            start += n
        end = self._size(start, count.out_of)
        self.cut += end > limit * (1 + 1e-9)
        if numbers and count.out_of:
            left_side = ax.xaxis_inverted()
            text = str(start) if self.stats == "n" else self.draft.number(end, 1)
            put(
                ax, text, min(end, limit), y, -3 if left_side else 3, -0.3,
                ha="right" if left_side else "left", size=SMALL, color=INK,
            )  # fmt: skip

    # ---- legend, notes and size

    def finish(self) -> None:
        draft = self.draft
        if self.cut:
            what = "1 bar extends" if self.cut == 1 else f"{self.cut} bars extend"
            draft.note(f"{what} beyond the axis range.")
        if self.stack:
            draft.legend(
                [Entry(n, "bar", bar_look(self.look[n])) for n in self.terms.levels],
                self.terms.asked.data.label(self.stack),
            )
        if self.own_size:
            return
        draft.grows = True
        width = draft.size[0]
        notes = note_lines(draft.notes, 72 * width - 2 * PAD)
        pad = 7 + STEP * any(draft.lines["x"].values())
        for page, rows in zip(draft.pages, self.high, strict=True):
            heads = max(
                ax.get_title(loc=side).count("\n") + 1
                for ax, side in zip(page.axes, ("right", "left"), strict=True)
            )
            more = 1.25 * SIZE * (heads + 2) + 19 + pad
            more += 1.3 * SMALL * len(notes) + 7 + 2 * PAD
            page.set_size_inches(width, (rows + more) / 72, forward=False)
