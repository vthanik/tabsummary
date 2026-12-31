"""One lane for each subject: how long, and what happened when."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Floats, Mask, text_of
from .._errors import InputError, nearest
from . import _read
from ._base import (
    ON_A_PAGE,
    WIDE,
    Draft,
    Entry,
    Figure,
    TextColumn,
    bar_look,
    columns_beside,
    even_pages,
    figure,
    put,
)
from ._colors import EDGE, UNKNOWN, Style, check_colors, styles
from ._marks import Drawn, Mark, read_marks, stack, write

LANE = 0.25
"""Height of a lane in inches."""
THIN = "#33415C"
"""Thin bars without a color: dark on a light lane."""
KEYS = ("data", "start", "end", "color", "where", "id")


@dataclass(frozen=True)
class Piece:
    """A bar in a lane, in the unit of the axis."""

    subject: int
    start: float
    end: float
    level: str | None = None


@dataclass(frozen=True)
class Bars:
    """The bars of a figure, and what their colors mean."""

    pieces: list[Piece]
    split: _read.Split | None
    look: dict[str, Style]
    subjects: bool
    """Does the color say something about the subject, and not about a piece?"""
    name: str = ""
    """What the legend calls thin bars without a color."""


@figure("numbers_below", "y_lines", "total", "pool")
def swimmer(
    data: IntoDataFrame | None = None,
    bars: str | Mapping[str, Any] | None = None,
    *,
    color: str | Mapping[str, Any] | None = None,
    inner_bars: str | Mapping[str, Any] | None = None,
    end_text: str | None = None,
    left_columns: str
    | Sequence[str]
    | Mapping[str, str]
    | Literal[False]
    | None = None,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    show_in: Literal["days", "weeks", "months", "years"] | None = None,
    **words: Any,
) -> Figure:
    """Draw a swimmer plot: one lane for each subject, the longest first.

    The lanes usually show the time on treatment. Add events such as a response or a
    death with ``marks``.

    Args:
        data: Data frame with one row for each subject. After ``ts.subject_data``, you
            can leave it out: ``patients.plot.swimmer("TRTDURM")``.
        bars: Length of the lanes. The longest is at the top. Keys of a dictionary:
            ``"end"``, ``"start"``, ``"color"``, ``"data"``, ``"where"`` and ``"id"``.
            If the start and the end are dates, the axis is a calendar, and the days in
            ``marks`` must be dates too.
        color: Color of the lanes, if ``bars`` is a column. Default: the groups in
            ``by``.
        inner_bars: Thinner bars inside the lanes, such as the time in response, in the
            same unit of time as ``bars``.
        end_text: Column whose text is printed at the end of each lane, for example
            ``end_text="BOR"``. Default: no text.
        left_columns: Columns printed at the left of the lanes. Default: the id of the
            subject. For example ``{"USUBJID": "Patient", "AGE": "Age"}``.
        time_unit: Unit of the time in the data: ``"days"``, ``"weeks"``, ``"months"``
            or ``"years"``. It labels the axis and sets suitable ticks, such as 28 days
            or 12 weeks. Default: the axis shows the label of the column in ``bars``, or
            "Time". Dates have no unit.
        show_in: Unit to convert the times to, for example
            ``time_unit="days", show_in="months"``. Requires ``time_unit``. A month has
            30.4375 days, a year 365.25 days. It also converts ``inner_bars`` and
            ``marks``. Numbers in ``x_axis`` and ``x_lines`` are in the converted unit.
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
        >>> people = pd.DataFrame(
        ...     {"id": ["a", "b"], "weeks": [12, 30], "died": [9, None]}
        ... )
        >>> deaths = {"Death": {"day": "died"}}
        >>> plot = ts.plot.swimmer(people, "weeks", id="id", marks=deaths)
        >>> list(plot.numbers["subject"])
        ['b', 'a', 'a']
    """
    if bars is None and isinstance(data, str | Mapping):
        data, bars = None, data
    if bars is None:
        raise InputError('swimmer(): say how long the lanes are: bars="weeks".')
    asked = _read.question("swimmer", data, words, bars, color, inner_bars)
    time = _read.time_of(time_unit, show_in)
    draft = Draft("swimmer", words, asked.data, notes=asked.people.notes)
    draft.grows = words.get("size") is None
    outer = _read_bars(asked, bars, color, "bars=", time, draft, words)
    inner = None
    if inner_bars is not None:
        if isinstance(inner_bars, str):
            inner_bars = {"end": inner_bars}
        inner = _read_bars(asked, inner_bars, None, "inner_bars=", time, draft, words)
    if draft.dated["x"]:
        _read.no_unit(time_unit, show_in, None)
    _check_colors(words.get("colors"), outer, inner)
    end = np.full(asked.people.count, np.nan)
    for piece in outer.pieces:
        end[piece.subject] = np.nanmax([end[piece.subject], piece.end])
    inside = _read.in_groups(asked)
    shown = ~np.isnan(end) & inside
    names, panel = _read.panels_of(asked, words.get("panels"), [outer.split])
    if panel is not None:
        shown &= panel.code >= 0
    lost = int((inside & ~shown).sum())
    draft.note(_read.not_shown(int(inside.sum()), {"with no bar": lost}))
    last = np.array([draft.last(v / time.factor) for v in end])
    marks = read_marks(asked, words.get("marks"), draft, shown, last)
    lanes = _Lanes(asked, draft, outer, inner, marks, end, time, end_text, left_columns)
    lanes.label = "Date" if draft.dated["x"] else _time_label(asked, bars, time)
    length = end
    if draft.dated["x"]:  # The lanes do not start at 0.
        first = np.full(len(end), np.inf)
        for piece in outer.pieces:
            first[piece.subject] = min(first[piece.subject], piece.start)
        length = end - first
    order = np.array(sorted(np.flatnonzero(shown), key=lambda s: -length[s]), np.int64)
    lists = [order if panel is None else order[panel.code[order] == i]
             for i in range(len(names))]  # fmt: skip
    longest = max([1, *map(len, lists)])
    # Without a word of the user: pages of the same length, none nearly empty.
    down = draft.grid(len(names), 2)[1]
    per_page = words.get("per_page") or even_pages(longest, max(ON_A_PAGE // down, 1))
    slots = min(per_page, longest)
    draft.size = _size(words, draft, slots, down)
    for page in range(-(-longest // per_page)):
        axes = draft.page(names, columns=2)
        for name, ax, many in zip(names, axes, lists, strict=True):
            part = many[page * per_page : (page + 1) * per_page]
            lanes.draw(ax, name, part, slots, many)
    _legend(draft, outer, inner, marks, shown)
    alt = f"Swimmer plot, {_read.people_text(int(shown.sum()))}"
    return draft.finish(lanes.rows, alt, x=("start", "end"))


def _size(
    words: Mapping[str, Any], draft: Draft, slots: int, down: int
) -> tuple[float, float]:
    if words.get("size") is not None:
        return draft.size
    return WIDE, max(1.6, down * (max(slots, 3) * LANE + 0.35) + 0.45)


# ---- reading


def _read_bars(
    asked: Ask, said: Any, color: Any, word: str, time: _read.Time, draft: Draft,
    words: Mapping[str, Any],
) -> Bars:  # fmt: skip
    if isinstance(said, str):
        table = asked.people.table if said in asked.people.table.names else asked.data
        if said in table.names and table.is_date(said):
            raise InputError(
                f"{word}: {said} holds dates, so a bar needs its start too: "
                f'{word}{{"start": "first_date", "end": "{said}"}}.'
            )
        draft.holds("x", False, f"{word}: {said}")
        length = _read.subject_numbers(asked, said, word) * time.factor
        if (length < 0).any():
            raise InputError(f"{word}: {said} holds a length below 0.")
        split = _read.group_split(asked)
        split = split if color is None else _read.split_by(asked, color, "color=")
        pieces = [
            Piece(int(i), 0.0, float(length[i]), split.of(int(i)) if split else None)
            for i in np.flatnonzero(~np.isnan(length) & _read.in_groups(asked))
        ]
        return Bars(pieces, split, _styles(split, words), True)
    if color is not None:
        raise InputError('color=: with a dictionary in bars=, write "color" in it.')
    if not isinstance(said, Mapping):
        raise InputError(f'{word} write a column, or {{"start": ..., "end": ...}}.')
    for key in said:
        if key not in KEYS:
            raise InputError(
                f"{word}: {key!r} is not known. {nearest(key, KEYS, 'Words are')}"
            )
    if said.get("end") is None:
        raise InputError(f'{word}: name the column with the "end".')
    return _pieces(asked, said, word, time, draft, words)


def _pieces(
    asked: Ask, said: Mapping[str, Any], word: str, time: _read.Time, draft: Draft,
    words: Mapping[str, Any],
) -> Bars:  # fmt: skip
    """Bars with a start and an end, each perhaps in its own color."""
    if said.get("data") is None:
        keep = asked.data.where(said.get("where"), word)
        table, subject = asked.data.keep(keep), asked.rows.subject[keep]
    else:
        table, subject = _read.other_table(
            asked, said["data"], said.get("id"), said, word
        )
    end = draft.column("x", table, said["end"], f"{word}: end")
    start = np.zeros(table.count)
    if said.get("start") is None:
        if draft.dated["x"]:
            raise InputError(
                f'{word}: with dates, a bar needs a "start" too: '
                f'{{"start": "first_date", "end": "{said["end"]}"}}.'
            )
    else:
        start = draft.column("x", table, said["start"], f"{word}: start")
        if (end < start).any():
            i = int(np.flatnonzero(end < start)[0])
            who = text_of(table.values(str(said.get("id") or asked.people.id))[i])
            raise InputError(f"{word}: a bar of subject {who} ends before it starts.")
        if draft.dated["x"]:
            end = draft.through(end)
        elif time.days:
            # Day 5 to day 7 are three days. There is no day 0.
            start, end = (
                np.where(start > 0, start - 1, start),
                np.where(end < 0, end + 1, end),
            )
    use = (subject >= 0) & _read.in_groups(asked)[subject]
    lost = int((use & (np.isnan(start) | np.isnan(end))).sum())
    if lost:
        what = "bar" if lost == 1 else "bars"
        draft.note(f"Not shown: {lost} {what} with missing start or end ({word}).")
    use &= ~(np.isnan(start) | np.isnan(end))
    level: list[str | None] = [None] * table.count
    split = None
    if (name := said.get("color")) is not None:
        levels = _read.values_in_order(asked, table, table.need(name, f"{word}: color"))
        for one in levels:
            for row in np.flatnonzero(one.mask):
                level[row] = one.label
        split = _read.Split(
            name, table.label(name), [v.label for v in levels],
            np.empty(0, np.int64), table.is_number(name), name in asked.levels,
        )  # fmt: skip
    pieces = [
        Piece(int(subject[i]), start[i] * time.factor, end[i] * time.factor, level[i])
        for i in np.flatnonzero(use)
    ]
    if hidden := _hidden(pieces):
        what = "bar" if hidden == 1 else "bars"
        draft.note(f"Not visible: {hidden} {what} behind another bar ({word}).")
    if split is None and word == "inner_bars=":
        name = table.label(said["end"])
        mine = {k: v for k, v in (words.get("colors") or {}).items() if k == name}
        fill = check_colors(mine, [name]).get(name, THIN)
        look = {name: Style(EDGE, fill, "-", "circle")}
        return Bars(pieces, None, look, False, name)
    return Bars(pieces, split, _styles(split, words), False)


def _hidden(pieces: Sequence[Piece]) -> int:
    """Bars that a later bar of the same subject covers from start to end."""
    later: dict[int, list[Piece]] = {}
    count = 0
    for one in reversed(pieces):
        seen = later.setdefault(one.subject, [])
        count += any(
            o.start <= one.start and one.end <= o.end and o.level != one.level
            for o in seen
        )
        seen.append(one)
    return count


def _styles(split: _read.Split | None, words: Mapping[str, Any]) -> dict[str, Style]:
    if split is None:
        return {}
    said = {k: v for k, v in (words.get("colors") or {}).items() if k in split.levels}
    return styles(split.levels, said, number=split.number, places=split.places)


def _check_colors(said: Any, outer: Bars, inner: Bars | None) -> None:
    """Every color that was written must have its bar."""
    styles([*outer.look, *(inner.look if inner else ())], said)


def _time_label(asked: Ask, bars: Any, time: _read.Time) -> str:
    label = column = "Time"
    if isinstance(bars, str):
        table = asked.people.table
        column, label = bars, (table if bars in table.names else asked.data).label(bars)
    return _read.time_label(label, column, time.unit)


# ---- drawing


class _Lanes:
    label = ""

    def __init__(
        self, asked: Ask, draft: Draft, outer: Bars, inner: Bars | None,
        marks: Sequence[Mark], end: Floats, time: _read.Time, end_text: str | None,
        left_columns: Any,
    ) -> None:  # fmt: skip
        self.draft, self.outer, self.inner, self.end = draft, outer, inner, end
        self.names = _read.subject_names(asked)
        self.time = time
        self.marks = [replace(m, day=m.day * time.factor) for m in marks]
        self.ends = (
            _read.subject_text(asked, end_text, "end_text=") if end_text else None
        )
        self.left = _left(asked, left_columns, self.names)
        self.widths: list[float] | None = None
        self.rows: list[dict[str, Any]] = []

    def draw(
        self, ax: Any, panel: str, subjects: Any, slots: int, everybody: Any
    ) -> None:
        self._axes(ax, slots)
        lane = {int(s): slots - 1 - i for i, s in enumerate(subjects)}
        for bars, height, name in (
            (self.outer, 0.68, "bars"),
            (self.inner, 0.36, "inner bars"),
        ):
            if bars is not None:
                self._bars(ax, panel, bars, height, name, lane)
        placed = self._marks(ax, panel, lane)
        if self.ends is not None:
            self._end_texts(ax, lane, placed)
        columns = [
            TextColumn(self.draft.heading(head), [texts[s] for s in lane])
            for head, texts in self.left
        ]
        widths = [
            TextColumn(head, [texts[int(s)] for s in everybody]).width
            for head, texts in self.left
        ]
        columns_beside(ax, "left", columns, list(lane.values()), widths=widths)

    def _axes(self, ax: Any, slots: int) -> None:
        pieces = [*self.outer.pieces, *(self.inner.pieces if self.inner else ())]
        days = [d for m in self.marks for d in m.day]
        zero = [] if self.draft.dated["x"] else [0.0]
        low = min([*zero, *(p.start for p in pieces), *days], default=0.0)
        high = max([*zero, *(p.end for p in pieces), *days], default=0.0)
        high += 0.01 * (high - low if self.draft.dated["x"] else high)
        self.draft.axis(
            ax, "x", low, high, self.label, unit=self.time.unit, ends="data"
        )
        if self.draft.only_label("y") is not None:
            ax.set_ylabel(self.draft.y.label)
        ax.set(ylim=(-0.6, slots - 0.4), yticks=[])

    def _bars(
        self, ax: Any, panel: str, bars: Bars, height: float, name: str,
        lane: Mapping[int, int],
    ) -> None:  # fmt: skip
        x_low, x_high = sorted(ax.get_xlim())
        here = [p for p in bars.pieces if p.subject in lane]
        for p in sorted(here, key=lambda p: -lane[p.subject]):  # as in the figure
            style = bars.look.get(p.level or bars.name)
            style = style or plain_style(bars.split is not None)
            start, end = max(p.start, x_low), min(p.end, x_high)
            look = bar_look(style)
            if name == "inner bars":  # A white edge parts it from a dark bar.
                look |= {"edgecolor": "white", "linewidth": 1.0}
            (patch,) = ax.barh(
                lane[p.subject], max(end - start, 0), left=start, height=height,
                zorder=2 if name == "bars" else 2.3, **look,
            )  # fmt: skip
            last = self.draft.last(p.end)
            text = self.draft.place_text("x", last, 1)
            length = self.draft.number(p.end - p.start, 1)
            if self.draft.dated["x"]:
                length = f"{self.draft.plain_place('x', p.start)} to {text}"
            tip = f"{self.names[p.subject]}: {length} {self.time.unit}".strip()
            self.draft.tag(patch, name, tip + (f", {p.level}" if p.level else ""))
            self.draft.count(name, 1)
            if p.end > x_high:
                text = f"\N{RIGHTWARDS ARROW} {text}"
                put(ax, text, x_high, lane[p.subject], 4, 0, ha="left")
            self.rows.append(
                {
                    "part": name[:-1], "panel": panel, "subject": self.names[p.subject],
                    "color": p.level, "mark": None, "start": p.start, "end": last,
                    "text": None,
                }
            )  # fmt: skip

    def _marks(
        self, ax: Any, panel: str, lane: Mapping[int, int]
    ) -> dict[int, list[Drawn]]:
        out: dict[int, list[Drawn]] = {}
        for mark in self.marks:
            for subject, day, said in zip(
                mark.subject, mark.day, mark.texts, strict=True
            ):
                if int(subject) not in lane:
                    continue
                y = lane[int(subject)]
                text = f"{self.names[subject]}: {mark.name}, "
                text += self.draft.place_text("x", day, 1)
                line = self.draft.points(ax, mark.name, [day], [y], mark.look, text)
                self.draft.count(mark.name, 1)
                beside = write(ax, said, float(day), y, mark.marker)
                out.setdefault(int(subject), []).append(
                    Drawn(line, y, float(day), mark.marker, beside)
                )
                self.rows.append(
                    {
                        "part": "mark", "panel": panel, "subject": self.names[subject],
                        "color": None, "mark": mark.name, "start": day, "end": day,
                        "text": said or None,
                    }
                )  # fmt: skip
        stack(self.draft, ax, [d for v in out.values() for d in v])
        return out

    def _end_texts(
        self, ax: Any, lane: Mapping[int, int], placed: Mapping[int, list[Drawn]]
    ) -> None:
        """Right of the bar, and right of a symbol that stands at its end."""
        assert self.ends is not None
        low, high = sorted(ax.get_xlim())
        for subject, y in lane.items():
            end = float(self.end[subject])
            near = 0.03 * (high - low)
            late = [d for d in placed.get(subject, []) if d.x > end - near]
            x = max([end, *(d.x for d in late)])
            gap = 5.0 + 4 * bool(late) + 9 * any(d.marker == "arrow" for d in late)
            gap += max((d.right + 1 for d in late if d.text is not None), default=0)
            put(ax, self.ends[subject], min(x, high), y, gap, 0, ha="left")


def _left(asked: Ask, said: Any, names: list[str]) -> list[tuple[str, list[str]]]:
    """The columns beside the lanes: a heading, and a text for each subject."""
    if said is None:
        id = asked.people.id
        return [(asked.people.table.label(id) if id else "Subject", names)]
    if said is False:
        return []
    if isinstance(said, str):
        said = [said]
    table = asked.people.table
    if not isinstance(said, Mapping):
        said = {name: table.label(name) for name in said}
    return [
        (str(head), _read.subject_text(asked, name, "left_columns="))
        for name, head in said.items()
    ]


def _legend(
    draft: Draft, outer: Bars, inner: Bars | None, marks: Sequence[Mark], shown: Mask
) -> None:
    for bars in (outer, inner):
        if bars is None:
            continue
        if bars.name:
            draft.legend([Entry(bars.name, "bar", bar_look(bars.look[bars.name]))])
        if bars.split is None:
            continue
        if bars.subjects:
            entries = class_entries(bars.split, bars.look, shown)
        else:
            seen = {p.level for p in bars.pieces if shown[p.subject]}
            there = bars.split.in_legend(seen)
            entries = [Entry(k, "bar", bar_look(bars.look[k])) for k in there]
            if None in seen:
                entries.append(
                    Entry("Not recorded", "bar", bar_look(plain_style(True)))
                )
        draft.legend(entries, bars.split.label)
    draft.legend([m.entry for m in marks], "Events")


def plain_style(unknown: bool) -> Style:
    """A bar without a class: white if one is missing, else the first color."""
    fill = UNKNOWN if unknown else "#8FB1DC"
    return Style(EDGE, fill, "-", "circle")


def class_entries(
    split: _read.Split | None, look: dict[str, Style], shown: Mask
) -> list[Entry]:
    """The levels with their number of subjects."""
    if split is None:
        return []
    counts = dict(zip(split.levels, split.counts(shown), strict=True))
    out = [
        Entry(f"{name} ({counts[name]})", "bar", bar_look(look[name]))
        for name in split.in_legend({k for k, n in counts.items() if n})
    ]
    if lost := int(shown.sum()) - sum(counts.values()):
        out.append(Entry(f"Not recorded ({lost})", "bar", bar_look(plain_style(True))))
    return out
