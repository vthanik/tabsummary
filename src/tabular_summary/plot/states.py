"""How many subjects are in each state, at every moment: areas on top of each other."""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Floats
from .._errors import InputError
from .._groups import many
from . import _read
from ._base import (
    HIGH,
    SIZE,
    WHOLE_DAYS,
    WIDE,
    Draft,
    Entry,
    Figure,
    bar_look,
    figure,
    put,
    risk_words,
    rows_below,
    wrapped,
)
from ._colors import Style
from .bars import part_styles
from .swimmer import Piece, _pieces

NEAR = 1e-9


@figure("marks", "per_page", "panels", also=("panel_columns",))
def states(
    data: IntoDataFrame | None = None,
    state: str | None = None,
    *,
    start: str | None = None,
    end: str | None = None,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    show_in: Literal["days", "weeks", "months", "years"] | None = None,
    **words: Any,
) -> Figure:
    """Draw the percent of subjects in each state over time, as stacked areas.

    At each time, the height of an area is the percent of the subjects followed at this
    time who are in this state, such as on treatment, on rescue medication or dead. Each
    group has a panel. The number of subjects followed is printed below the axis.
    ``numbers_below=False`` removes it.

    Args:
        data: Data frame with one row for each subject and period: the state, its start
            and its end. A subject is in one state at a time, so the periods must not
            overlap.
        state: Column with the state. ``levels`` sets the order: the first state is at
            the bottom. A state that you leave out is not drawn, but its subjects still
            count in the 100%.
        start: Column with the start of the period, a number or a date.
        end: Column with the end of the period. The next period of the subject starts at
            the same time.
        time_unit: Unit of the time in the data: ``"days"``, ``"weeks"``, ``"months"``
            or ``"years"``. It labels the axis and sets suitable ticks. With ``"days"``,
            the period from day 5 to day 7 has three days, and the next one starts at
            day 8.
        show_in: Unit to convert the times to, for example
            ``time_unit="days", show_in="months"``. Requires ``time_unit``.
        **words: Parameters that all figures share, such as ``id``, ``by``, ``where``
            and ``colors``. ``help()`` lists those that this figure accepts.

    Returns:
        A `Figure`. Use ``.save()`` to write a file and ``.numbers`` to get the values
        drawn.

    Raises:
        InputError: A column, a group or a value does not exist, a parameter does not
            apply to this figure, or a subject is in two states at the same time.

    Examples:
        >>> import pandas as pd, tabular_summary as ts
        >>> periods = pd.DataFrame(
        ...     {
        ...         "id": [1, 1, 2],
        ...         "state": ["On treatment", "Stopped", "On treatment"],
        ...         "start": [0, 4, 0],
        ...         "end": [4, 9, 9],
        ...     }
        ... )
        >>> plot = ts.plot.states(periods, "state", start="start", end="end", id="id")
        >>> plot.numbers[["time", "state", "percent"]].values.tolist()
        [[0.0, 'On treatment', 100.0], [0.0, 'Stopped', 0.0], [4.0, 'On treatment', \
50.0], [4.0, 'Stopped', 50.0]]
    """
    data, state = _read.split_first(data, state)
    if state is None or start is None or end is None:
        raise InputError(
            'states(): name three columns: the state, start="..." and end="...".'
        )
    asked = _read.question("states", data, words)
    if asked.people.id is None:
        raise InputError(
            "states(): id=: name the column with the subject. The data have several "
            "rows for each subject."
        )
    below = words.get("numbers_below")
    head = "".join(risk_words(below, ["at risk"]).values())
    state = _read.column(asked, state, "the state.")
    time = _read.time_of(time_unit, show_in)
    draft = Draft("states", words, asked.data, notes=asked.people.notes)
    said = {"color": state, "start": start, "end": end}
    pieces = _pieces(asked, said, "states()", time, draft, words | {"colors": None})
    if draft.dated["x"]:
        _read.no_unit(time_unit, show_in, None)
    draft.notes = [
        "Periods " + n.removeprefix("Bars ") if n == WHOLE_DAYS else n
        for n in draft.notes
    ]
    _one_at_a_time(asked, pieces.pieces, draft)
    assert pieces.split is not None
    names = pieces.split.levels
    look = part_styles(names, words.get("colors"))
    chart = _Chart(draft, names, look)
    groups = [g for g in asked.groups if g.count]
    alone = not asked.people.by and len(groups) < 2
    found = [
        chart.count(
            "" if alone else ", ".join(g.names),
            [p for p in pieces.pieces if g.members[p.subject]],
        )
        for g in groups
    ]
    chart.missing([p for p in pieces.pieces if p.level is None], asked, state)
    inside = _read.in_groups(asked)
    lost = int(inside.sum()) - len({p.subject for p in pieces.pieces})
    draft.note(_read.not_shown(int(inside.sum()), {"with no row in the data": lost}))
    across, down = draft.grid(len(found), 2)
    if words.get("size") is None:
        draft.size = WIDE, down * (HIGH - 0.4 + 0.15 * (below is not False))
        draft.grows = True
    label = "Date" if draft.dated["x"] else asked.data.label(start)
    label = "Time" if label == start and not time.unit else label
    label = _read.time_label(label, start, time.unit)
    times = [t for one in found for t in one.times]
    low, high = (min(times), max(times)) if times else (0.0, 1.0)
    room = 72 * draft.size[0] / across - 60
    heads = ["\n".join(wrapped(one.heading, room, SIZE)) for one in found] or [""]
    for one, ax in zip(found, draft.page(heads, columns=2), strict=False):
        draft.axis(ax, "y", 0, 100, "Subjects (%)", most=5)
        ticks = draft.axis(
            ax, "x", low, high, label, unit=time.unit, ends="data", grid=False
        )
        chart.draw(ax, one)
        if below is not False:
            texts = [str(one.followed(t)) for t in ticks]
            rows_below(ax, {"": {head: texts}}, ticks)
    draft.legend([Entry(n, "bar", bar_look(look[n])) for n in names])
    if found:
        draft.note("Percentages are based on the subjects followed at each time.")
    return draft.finish(
        chart.rows, f"Subjects in each state over time, {many(len(names), 'state')}",
        x=("time",),
    )  # fmt: skip


def _one_at_a_time(asked: Ask, pieces: list[Piece], draft: Draft) -> None:
    """The areas add up to 100% only if nobody is in two states."""
    pieces.sort(key=lambda p: (p.subject, p.start, p.end))
    for a, b in pairwise(pieces):
        if a.subject == b.subject and b.start < a.end - NEAR:
            who = _read.subject_names(asked)[a.subject]
            raise InputError(
                f"states(): subject {who} is in two states at "
                f"{draft.plain_place('x', b.start)}: a period starts before the last "
                "one ends. Give each period its own time."
            )


@dataclass(frozen=True)
class _Group:
    """The states of one panel, at each time when something changes."""

    name: str
    heading: str
    times: Floats
    """The changes. The last one is the end of all periods."""
    count: Any
    """Subjects by state and time."""
    whole: Any
    """Subjects who are followed, by time."""
    start: Floats
    end: Floats

    def followed(self, at: float) -> int:
        """Just before this time, as in all figures with a number at risk."""
        if not len(self.times) or at <= self.times[0] + NEAR:
            return int((self.start <= at + NEAR).sum())
        return int(((self.start < at - NEAR) & (self.end >= at - NEAR)).sum())


@dataclass
class _Chart:
    draft: Draft
    names: list[str]
    look: dict[str, Style]
    rows: list[dict[str, Any]] = field(default_factory=list)

    def missing(self, other: list[Piece], asked: Ask, state: str) -> None:
        if not other:
            return
        label = _read.in_text(asked.data.label(state))
        self.draft.note(
            f"White area = subjects with another {label}, "
            f"{many(len(other), 'period')}."
        )

    def count(self, name: str, pieces: list[Piece]) -> _Group:
        pieces = [p for p in pieces if p.end > p.start + NEAR]
        start = np.array([p.start for p in pieces], np.float64)
        end = np.array([p.end for p in pieces], np.float64)
        times = np.unique(np.round(np.concatenate([start, end]), 9))
        place = {n: i for i, n in enumerate(self.names)}
        level = np.array([place.get(p.level or "", -1) for p in pieces], np.int64)
        # One more row at the end, for the states that are not drawn.
        change = np.zeros((len(self.names) + 1, len(times)), np.int64)
        np.add.at(change, (level, np.searchsorted(times, start - NEAR)), 1)
        np.add.at(change, (level, np.searchsorted(times, end - NEAR)), -1)
        now = change.cumsum(axis=1)
        people = len({p.subject for p in pieces})
        heading = f"{name} (N = {people})" if name else ""
        return _Group(name, heading, times, now[:-1], now.sum(axis=0), start, end)

    def draw(self, ax: Any, one: _Group) -> None:
        if len(one.times) < 2:
            put(ax, "No values", 0.5, 0.5, across="axes", up="axes")
            return
        whole = one.whole[:-1]
        with np.errstate(invalid="ignore"):
            share = np.where(whole > 0, 100 * one.count[:, :-1] / whole, np.nan)
        # An area ends where the last period ends.
        share = np.column_stack([share, share[:, -1]])
        top = share.cumsum(axis=0)
        for i, name in enumerate(self.names):
            style = bar_look(self.look[name])
            area = ax.fill_between(
                one.times, top[i] - share[i], top[i], step="post", zorder=1.5,
                label=name, **style | {"linewidth": 0.0},
            )  # fmt: skip
            self.draft.tag(area, "areas")
            self.draft.count("areas", 1)
        for t, at in enumerate(one.times[:-1]):
            self.rows += [
                {
                    "group": one.name, "time": float(at), "state": name,
                    "n": int(one.count[i, t]), "at_risk": int(whole[t]),
                    "percent": float(share[i, t]),
                }
                for i, name in enumerate(self.names)
            ]  # fmt: skip
