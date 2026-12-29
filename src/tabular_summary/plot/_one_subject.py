"""What `timeline` and `profile` share: one subject, and bars in lanes with a name."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .._ask import Ask
from .._data import Data, text_of
from .._errors import InputError, nearest
from .._groups import many
from . import _levels, _read
from ._base import SIZE, Draft, Entry, TextColumn, bar_look, columns_beside
from ._canvas import shorter
from ._colors import EDGE, HAIR, Style, check_colors

KEYS = ("data", "start", "end", "text", "color", "where", "id")
LANE = 0.2
"""Height of a lane in inches."""
BROAD = 175.0
"""Longest name beside a lane, in points. A longer one gets three dots."""
ENDS = 1e-9
PLAIN = "#C9CED6"
"""Bars without a color of their own."""


@dataclass(frozen=True)
class Span:
    """A bar, in the unit of the axis. ``nan``: this end is not known."""

    start: float
    end: float
    text: str
    level: str | None
    value: float | None = None
    """An amount, such as a dose."""


@dataclass(frozen=True)
class Section:
    """Bars that belong together, for example all medicines."""

    name: str
    spans: Mapping[int, list[Span]]
    """For each subject that is shown."""
    split: _read.Split | None = None


def subjects_of(asked: Ask, said: Any) -> list[int]:
    """The numbers of the subjects that were named."""
    name = asked.name
    if asked.people.id is None:
        raise InputError(f"{name}(): name the column with the subject, id=.")
    names = _read.subject_names(asked)
    if said is None:
        if len(names) == 1:
            return [0]
        raise InputError(
            f"{name}(): say which subject, for example {name}(data, {names[0]!r}, ...)."
            if names
            else f"{name}(): there is no subject in the data."
        )
    several = isinstance(said, Sequence) and not isinstance(said, str)
    wanted = [text_of(s) for s in (said if several else [said])]
    if not wanted:
        raise InputError("subject=: the list is empty.")
    at = {n: i for i, n in enumerate(names)}
    for one in wanted:
        if one not in at:
            raise InputError(
                f"subject=: there is no {asked.people.id} {one!r}. "
                + nearest(one, names, "There are")
            )
    return [at[w] for w in dict.fromkeys(wanted)]


def title_of(asked: Ask, subject: int) -> str:
    """``Subject 701-1015, Placebo``."""
    text = f"Subject {_read.subject_names(asked)[subject]}"
    split = _read.group_split(asked)
    group = split.of(subject) if split else None
    return f"{text}, {group}" if group else text


def rows_of(asked: Ask, said: Mapping[str, Any], word: str) -> tuple[Data, Any]:
    """The table that the user means, only the rows of ``"where"``."""
    if said.get("data") is not None:
        return _read.other_table(asked, said["data"], said.get("id"), said, word)
    keep = asked.data.where(said.get("where"), word)
    return asked.data.keep(keep), asked.rows.subject[keep]


def check_keys(said: Any, known: Sequence[str], word: str) -> None:
    if not isinstance(said, Mapping):
        raise InputError(
            f'{word}: write {{"data": table, "start": ..., "end": ...}}, not {said!r}.'
        )
    for key in said:
        if key not in known:
            raise InputError(
                f"{word}: {key!r} is not known. {nearest(key, known, 'Words are')}"
            )


def read_section(
    asked: Ask, name: str, said: Mapping[str, Any], who: Sequence[int],
    time: _read.Time, draft: Draft, word: str, known: Sequence[str] = KEYS,
    calendar: bool = False,
) -> Section:  # fmt: skip
    """The bars of these subjects. The same bar in several rows is one bar.

    ``calendar``: can the times be dates?
    """
    check_keys(said, known, word)
    if said.get("start") is None and said.get("end") is None:
        raise InputError(f'{word}: name the columns with the "start" and the "end".')
    table, subject = rows_of(asked, said, word)
    keep = np.isin(subject, who)
    table, subject = table.keep(keep), subject[keep]
    start, end = times_of(table, said, time, word, draft if calendar else None)
    empty = np.isnan(start) & np.isnan(end)
    if empty.any():
        draft.note(
            f"{_head(name)}{many(int(empty.sum()), 'row')} with missing start and end "
            "not shown."
        )
    texts, split = [name] * table.count, None
    level: list[str | None] = [None] * table.count
    if said.get("text") is not None:
        values = table.values(table.need(said["text"], f"{word}: text"))
        texts = ["Not recorded" if v is None else text_of(v) for v in values]
    if said.get("color") is not None:
        level, split = levels_in(asked, table, said["color"], f"{word}: color")
    value = amounts_in(table, said, empty, name, draft, word)
    spans: dict[int, list[Span]] = {int(s): [] for s in who}
    for i in np.flatnonzero(~empty):
        if value is not None and value[i] != value[i]:
            continue
        amount = None if value is None else float(value[i])
        one = Span(start[i], end[i], texts[i], level[i], amount)
        own = spans[int(subject[i])]
        if not any(_same(one, other) for other in own):
            own.append(one)
    return Section(name, spans, split)


def amounts_in(
    table: Data, said: Mapping[str, Any], empty: Any, name: str, draft: Draft, word: str
) -> Any:
    """The heights of the bars, if they have one."""
    if said.get("value") is None:
        return None
    value = table.floats(said["value"], f"{word}: value")
    if (value < 0).any():
        raise InputError(f"{word}: value: a bar cannot be {value.min():g} high.")
    if lost := int((np.isnan(value) & ~empty).sum()):
        what = f"{many(lost, 'row')} with a missing value"
        draft.note(f"{_head(name)}{what} not shown.")
    return value


def _head(name: str) -> str:
    """The part that a note is about. The only part may have no name."""
    return f"{name}: " if name else ""


def _same(a: Span, b: Span) -> bool:
    alike = (a.text, a.level, a.value) == (b.text, b.level, b.value)
    return alike and np.array_equal([a.start, a.end], [b.start, b.end], equal_nan=True)


def times_of(
    table: Data, said: Mapping[str, Any], time: _read.Time, word: str,
    draft: Draft | None = None,
) -> tuple[Any, Any]:  # fmt: skip
    """Start and end in the unit of the axis. Day 5 to day 7 are three days.

    ``draft``: with an axis that can hold dates.
    """
    out = []
    for key in ("start", "end"):
        name, what = said.get(key), f"{word}: {key}"
        if name is None:
            out.append(np.full(table.count, np.nan))
        elif draft is None:
            out.append(table.floats(name, what))
        else:
            out.append(draft.column("x", table, name, what))
    start, end = out
    dates = draft is not None and draft.dated["x"]
    if (end < start).any():
        i = int(np.flatnonzero(end < start)[0])
        a, b = (
            draft.plain_place("x", v[i]) if draft else f"{v[i]:g}" for v in (start, end)
        )
        raise InputError(f"{word}: a bar ends before it starts, from {a} to {b}.")
    if draft is not None and dates:
        return start, draft.through(end)
    if time.days:
        start = np.where(start > 0, start - 1, start)
        end = np.where(end < 0, end + 1, end)
    return start * time.factor, end * time.factor


def levels_in(
    asked: Ask, table: Data, name: Any, word: str
) -> tuple[list[str | None], _read.Split]:
    """The level of each row, and all levels in order."""
    levels = _levels.in_order(asked, table, table.need(name, word))
    out: list[str | None] = [None] * table.count
    for one in levels:
        for i in np.flatnonzero(one.mask):
            out[i] = one.label
    split = _read.Split(
        name, table.label(name), [v.label for v in levels], np.empty(0, np.int64),
        table.is_number(name), name in asked.levels,
    )  # fmt: skip
    return out, split


# ---- lanes


@dataclass(frozen=True)
class Lane:
    """One line of the figure: a heading, or bars of the same thing."""

    text: str
    spans: tuple[Span, ...] = ()
    head: bool = False
    marks: bool = False


def lanes_of(section: Section, subject: int, low: float) -> list[Lane]:
    """One lane for each text, the earliest first. Bars never cover each other."""
    spans = [s for s in section.spans[subject] if not gone(s, low)]
    texts: dict[str, list[Span]] = {}
    for one in sorted(spans, key=lambda s: _from(s, low)):
        texts.setdefault(one.text, []).append(one)
    out = []
    for text, own in texts.items():
        rows: list[list[Span]] = []
        for one in own:
            free = [r for r in rows if _to(r[-1]) <= _from(one, low) + ENDS]
            if free:
                free[0].append(one)
            else:
                rows.append([one])
        out += [Lane(text if not i else "", tuple(row)) for i, row in enumerate(rows)]
    return out


def gone(span: Span, low: float) -> bool:
    """Did it end before the figure begins?"""
    return span.end <= low + ENDS and span.end == span.end


def _from(span: Span, low: float) -> float:
    return low if span.start != span.start else max(span.start, low)


def _to(span: Span) -> float:
    return np.inf if span.end != span.end else span.end


def last_of(spans: Sequence[Span]) -> float:
    return max(_to(s) for s in spans)


def times_known(sections: Sequence[Section], subject: int) -> list[float]:
    """All starts and ends that are known for this subject."""
    ends = [v for s in sections for p in s.spans[subject] for v in (p.start, p.end)]
    return [v for v in ends if v == v]


def last_known(sections: Sequence[Section], subject: int) -> float:
    """The last time that is known for this subject."""
    return max([0.0, *times_known(sections, subject)])


def room_for_open(sections: Sequence[Section], subject: int, span: float) -> float:
    """A bar that goes on also needs some length if it starts on the last day."""
    going = any(p.end != p.end for s in sections for p in s.spans[subject])
    return 0.04 * span if going else 0.0


def before(low: float, time: _read.Time, draft: Draft) -> str:
    """The name of the place where the axis begins."""
    if draft.dated["x"]:
        return draft.plain_place("x", low)
    return "day 1" if time.days and low == 0 else draft.number(low, 0)


@dataclass
class Bars:
    """Draws lanes, and remembers what was drawn."""

    draft: Draft
    look: Mapping[str, Style]
    time: _read.Time
    rows: list[dict[str, Any]] = field(default_factory=list)
    early: int = 0
    """Bars that start before the axis."""
    going: int = 0
    unknown: int = 0

    def draw(
        self, ax: Any, title: str, section: str, lanes: Sequence[Lane],
        height: Sequence[float], tall: float = 0.62,
    ) -> None:  # fmt: skip
        for lane, y in zip(lanes, height, strict=True):
            for one in lane.spans:
                self._bar(ax, title, section, one, y, tall)

    def amounts(self, ax: Any, title: str, section: Section, subject: int) -> None:
        """Bars that are as high as their value. The lower one stands in front."""
        low = ax.get_xlim()[0]
        shown = [s for s in section.spans[subject] if not gone(s, low)]
        for one in sorted(shown, key=lambda s: -(s.value or 0)):
            value = one.value or 0.0
            self._bar(ax, title, section.name, one, value / 2, value)

    def _bar(
        self, ax: Any, title: str, section: str, one: Span, y: float, tall: float = 0.62
    ) -> None:
        low, high = ax.get_xlim()
        start, end = _from(one, low), min(_to(one), high)
        style = self.look[one.level or section]
        look = bar_look(style)
        (patch,) = ax.barh(
            y, max(end - start, 0), left=start, height=tall, zorder=2, **look
        )
        amount = "" if one.value is None else f"{one.value:g}"
        text = ", ".join(t for t in (one.text, one.level, amount) if t)
        self.draft.tag(patch, "bars", text)
        self.draft.count("bars", 1)
        for at, sign, name, open_ in (
            (low, "<", "starts earlier", not one.start >= low - ENDS),
            (high, ">", "goes on", not one.end <= high + ENDS),
        ):
            if open_:
                self._arrow(ax, at, y, sign, look, name)
        self.early += one.start < low - ENDS
        self.unknown += one.start != one.start
        self.going += one.end != one.end
        self.rows.append(
            {
                "part": "bar", "subject": title, "section": section, "text": one.text,
                "color": one.level, "start": one.start,
                "end": self.draft.last(one.end),
                "value": one.value,
            }
        )  # fmt: skip

    def _arrow(
        self, ax: Any, x: float, y: float, sign: str, look: Mapping[str, Any], name: str
    ) -> None:
        """A tip on the end that is open."""
        from matplotlib.transforms import offset_copy

        move = 3.4 if sign == ">" else -3.4
        place = offset_copy(ax.transData, ax.figure, x=move, units="points")
        tip = {
            "marker": sign, "markersize": 6.8, "markerfacecolor": look["facecolor"],
            "markeredgecolor": look["edgecolor"], "markeredgewidth": 0.5,
            "linestyle": "none", "transform": place, "zorder": 1.9,
        }  # fmt: skip
        self.draft.points(ax, name, [x], [y], tip)
        self.draft.count(name, 1)

    def seen(self, section: str) -> set[str | None]:
        """The levels that were drawn in this part, ``None`` for not recorded."""
        own = (r for r in self.rows if r["section"] == section and r["part"] != "mark")
        return {r["color"] for r in own}

    def explain(self, low: float) -> None:
        """What the arrows mean."""
        if self.early:
            first = before(low, self.time, self.draft)
            self.draft.note(f"Left arrow = started before {first}.")
        if self.unknown:
            self.draft.note("Left arrow without a recorded start = start unknown.")
        if self.going:
            self.draft.note("Right arrow = no end recorded.")


def names_beside(ax: Any, lanes: Sequence[Lane], height: Sequence[float]) -> None:
    """The names left of the lanes, headings bold, and a thin line above each."""
    texts = [shorter(v.text, BROAD, SIZE, v.head) for v in lanes]
    heads = [v.head for v in lanes]
    indent = [0 if v.head or not any(heads) else 1 for v in lanes]
    columns_beside(
        ax, "left", [TextColumn("", texts, "left", heads, indent)], height, 9
    )
    for lane, y in zip(lanes, height, strict=True):
        if lane.head and y != max(height):
            ax.axhline(y + 0.5, color=HAIR, lw=0.7, zorder=0.5)


def legend(draft: Draft, sections: Sequence[Section], bars: Bars) -> None:
    """The levels of the bars that were drawn."""
    look = bars.look
    for one in sections:
        if one.split is None:
            continue
        seen = bars.seen(one.name)
        entries = [
            Entry(k, "bar", bar_look(look[k])) for k in one.split.in_legend(seen)
        ]
        if None in seen:
            entries.append(Entry("Not recorded", "bar", bar_look(look[one.name])))
        draft.legend(entries, one.split.label)


def looks(sections: Sequence[Section], said: Any) -> dict[str, Style]:
    """A look for every level.

    The same values look the same in every figure of one subject. Severity and amounts
    go from light to dark, each in its own hue. Parts without a color of their own are
    grey. ``said``: the colors of the user.
    """
    kinds: dict[str, list[str]] = {}
    levels: list[str] = []
    for one in sections:
        if one.split is not None:
            new = [k for k in one.split.levels if k not in levels]
            kinds.setdefault(_levels.kind_of(one.split), []).extend(new)
            levels += new
    plain = [s.name for s in sections if s.name not in levels]
    mine = check_colors(said, [*levels, *plain])
    out: dict[str, Style] = {}
    for kind, names in kinds.items():
        # The first color for names is also the first for amounts. Leave it to them.
        first = ["\0"] if kind == "name" else []
        look = _levels.styles_of(kind, [*first, *names], mine)
        out |= {k: v for k, v in look.items() if k != "\0"}
    return out | {k: Style(EDGE, mine.get(k, PLAIN), "-", "circle") for k in plain}


def time_label(time: _read.Time) -> str:
    return f"{time.unit.capitalize()} since the start" if time.unit else "Time"
