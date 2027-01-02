"""What `timeline` and `profile` share: one subject, and bars in lanes with a name."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from .._ask import Ask
from .._data import Data, text_of
from .._errors import InputError, nearest
from .._groups import many
from .._missing import note_on_codes
from . import _levels, _read
from ._colors import EDGE, Style
from ._events import Clock

KEYS = ("data", "start", "end", "text", "color", "where", "id")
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
        raise InputError(f"{name}(): name the variable with the subject, id=.")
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


def codes_of(asked: Ask, subject: int) -> list[str]:
    """The note on ``missing=``, for the picture of one subject."""
    return note_on_codes(asked.data.keep(asked.rows.subject == subject))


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
    time: _read.Time, draft: Clock, word: str, known: Sequence[str] = KEYS,
    calendar: bool = False,
) -> Section:  # fmt: skip
    """The bars of these subjects. The same bar in several rows is one bar.

    ``calendar``: can the times be dates?
    """
    check_keys(said, known, word)
    if said.get("start") is None and said.get("end") is None:
        raise InputError(f'{word}: name the variables with the "start" and the "end".')
    table, subject = rows_of(asked, said, word)
    keep = np.isin(subject, who)
    table, subject = table.keep(keep), subject[keep]
    start, end = times_of(table, said, time, word, draft if calendar else None)
    empty = np.isnan(start) & np.isnan(end)
    if empty.any():
        draft.note(
            f"{_head(name)}{many(int(empty.sum()), 'record')} with missing start and "
            "end not shown."
        )
    texts, split = texts_of(table, said, name, word), None
    level: list[str | None] = [None] * table.count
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


def texts_of(table: Data, said: Mapping[str, Any], name: str, word: str) -> list[str]:
    """The name of each bar. Without ``"text"``, all have that of their section."""
    if said.get("text") is None:
        return [name] * table.count
    values = table.values(table.need(said["text"], f"{word}: text"))
    return ["Not recorded" if v is None else text_of(v) for v in values]


def amounts_in(
    table: Data, said: Mapping[str, Any], empty: Any, name: str, draft: Clock, word: str
) -> Any:
    """The heights of the bars, if they have one."""
    if said.get("value") is None:
        return None
    value = table.floats(said["value"], f"{word}: value")
    if (value < 0).any():
        raise InputError(f"{word}: value: a bar cannot be {value.min():g} high.")
    if lost := int((np.isnan(value) & ~empty).sum()):
        what = f"{many(lost, 'record')} with a missing value"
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
    draft: Clock | None = None,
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
    """One row of the figure: bars with the same name."""

    text: str
    spans: tuple[Span, ...] = ()


def lanes_of(
    section: Section, subject: int, low: float,
    place: Callable[[str, float], Any] | None = None,
) -> list[Lane]:  # fmt: skip
    """One lane for each text, the earliest first. Bars never cover each other.

    ``place``: another order, from the text and its first start.
    """
    spans = [s for s in section.spans[subject] if not gone(s, low)]
    texts: dict[str, list[Span]] = {}
    for one in sorted(spans, key=lambda s: _from(s, low)):
        texts.setdefault(one.text, []).append(one)
    order = [*texts]
    if place is not None:
        order.sort(key=lambda text: place(text, _from(texts[text][0], low)))
    out = []
    for text in order:
        own = texts[text]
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


def looks(sections: Sequence[Section]) -> dict[str, Style]:
    """A look for every level.

    The same values look the same in every figure of one subject. Severity and amounts
    go from light to dark, each in its own hue. Parts without a color of their own are
    grey.
    """
    kinds: dict[str, list[str]] = {}
    levels: list[str] = []
    for one in sections:
        if one.split is not None:
            new = [k for k in one.split.levels if k not in levels]
            kinds.setdefault(_levels.kind_of(one.split), []).extend(new)
            levels += new
    plain = [s.name for s in sections if s.name not in levels]
    out: dict[str, Style] = {}
    for kind, names in kinds.items():
        # The first color for names is also the first for amounts. Leave it to them.
        first = ["\0"] if kind == "name" else []
        look = _levels.styles_of(kind, [*first, *names])
        out |= {k: v for k, v in look.items() if k != "\0"}
    return out | {k: Style(EDGE, PLAIN, "circle") for k in plain}


def time_label(time: _read.Time) -> str:
    return f"{time.unit.capitalize()} since the start" if time.unit else "Time"
