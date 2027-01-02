"""How many subjects are in each state, at every moment: areas on top of each other."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._data import Floats
from .._errors import InputError
from .._groups import many
from . import _events, _read, _times
from ._colors import EDGE
from ._levels import part_styles
from ._parts import parts_of
from ._spec import Axis, Below, Entry, Mark, Panel, Spec, no_values
from .figure import Figure, of_study
from .swimmer import Piece, periods

NEAR = 1e-9


@of_study
def states(
    data: IntoDataFrame | None = None,
    state: str | None = None,
    *,
    start: str | None = None,
    end: str | None = None,
    id: str | None = None,
    by: str | Sequence[str] | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    pages: str | Sequence[str] | None = None,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    display_unit: Literal["days", "weeks", "months", "years"] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw the percent of subjects in each state over time, as stacked areas.

    At each time, the height of an area is the percent of the subjects followed at this
    time who are in this state, such as on treatment, on rescue medication or dead. Each
    group has a panel. The number of subjects followed is printed below the axis.

    To change a part, call the method with its name: ``.group("Dead", color="black")``
    colors a state, ``.axis_table(visible=False)`` removes the numbers below the axis,
    and ``.x_axis(ticks="every 6")`` sets the ticks.

    Args:
        data: Data frame with one row for each subject and period: the state, its start
            and its end. A subject is in one state at a time, so the periods must not
            overlap.
        state: Variable with the state. ``levels`` sets the order: the first state is at
            the bottom.
        start: Variable with the start of the period, a number or a date.
        end: Variable with the end of the period. The next period of the subject starts
            at the same time.
        id: Variable that identifies the subject, for example ``"USUBJID"``.
        by: Variable with the groups, for example ``"TRT01P"``. Each has a panel.
        where: Selects rows, for example ``where={"ITTFL": "Y"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        time_unit: Unit of the time in the data: ``"days"``, ``"weeks"``, ``"months"``
            or ``"years"``. It labels the axis and sets suitable ticks. With ``"days"``,
            the period from day 5 to day 7 has three days, and the next one starts at
            day 8.
        display_unit: Unit to convert the times to, for example
            ``time_unit="days", display_unit="months"``. Requires ``time_unit``.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the states and groups, for example
            ``{"state": ["Dead", "Off treatment", "On treatment"]}``. A state that is
            not in the list is not drawn, but its subjects still count in the 100%.
        labels: Labels for your variables, for example ``{"start": "Months"}``.

    Returns:
        A `Figure`. ``.numbers`` has a row for each state at each time when something
        changes.

    Raises:
        InputError: A variable, a group or a value does not exist, a period ends before
            it starts, or a subject is in two states at the same time.

    Examples:
        >>> import pandas as pd, tabsummary as ts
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
            'states(): name three variables: the state, start="..." and end="...".'
        )
    words = {
        "id": id, "by": by, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels,
    }  # fmt: skip
    asked = _read.question("states", data, words)
    if asked.people.id is None:
        raise InputError(
            "states(): id=: name the variable with the subject. The data have several "
            "rows for each subject."
        )
    state = _read.column(asked, state, "the state.")
    time, clock = _read.time_of(time_unit, display_unit), _events.Clock()
    for text in asked.people.notes:
        clock.note(text)
    said = {"color": state, "start": start, "end": end}
    found = periods(asked, said, "bars", time, clock, "states()", "period")
    pieces = sorted(found.pieces, key=lambda p: (p.subject, p.start, p.end))
    if clock.dated["x"]:
        _read.no_unit(time_unit, display_unit, None)
    _one_at_a_time(_read.subject_names(asked), pieces, clock)
    if other := [p for p in pieces if p.level is None]:
        label = _read.in_text(asked.data.label(state))
        clock.note(
            f"White area = subjects with another {label}, {many(len(other), 'period')}."
        )
    inside = _read.in_groups(asked)
    lost = int(inside.sum()) - len({p.subject for p in pieces})
    clock.note(_read.not_shown(int(inside.sum()), {"with no period": lost}))
    assert found.split is not None
    names = tuple(found.split.levels)
    groups = [g for g in asked.groups if g.count]
    alone = not asked.people.by and len(groups) < 2
    panels = [
        _Panel.of("" if alone else ", ".join(g.names), names,
                  [p for p in pieces if g.members[p.subject]])
        for g in groups
    ] or [_Panel.of("", names, [])]  # fmt: skip
    if pieces:
        clock.note("Percentages are based on the subjects followed at each time.")
    label = "Date" if clock.dated["x"] else asked.data.label(start)
    label = "Time" if label == start and not time.unit else label
    times = [t for one in panels for t in one.times]
    x = Axis(
        _read.time_label(label, start, time.unit),
        "date" if clock.dated["x"] else "number", min(times, default=0.0),
        max(times, default=1.0), exact=True, unit=time.unit,
    )  # fmt: skip
    return Figure._of(_spec(asked.data, names, panels, x, clock))


def _one_at_a_time(
    who: Sequence[str], pieces: Sequence[Piece], clock: _events.Clock
) -> None:
    """The areas add up to 100% only if nobody is in two states."""
    for a, b in pairwise(pieces):
        if a.subject == b.subject and b.start < a.end - NEAR:
            raise InputError(
                f"states(): subject {who[a.subject]} is in two states at "
                f"{clock.plain_place('x', b.start)}: a period starts before the last "
                "one ends. Give each period its own time."
            )


@dataclass(frozen=True)
class _Panel:
    """The states of one group, at each time when something changes."""

    name: str
    states: tuple[str, ...]
    pieces: Sequence[Piece]
    times: Floats
    """The changes. The last one is the end of all periods."""
    count: Any
    """Subjects by state and time."""
    whole: Any
    """Subjects who are followed, by time."""

    @classmethod
    def of(cls, name: str, states: tuple[str, ...], pieces: Sequence[Piece]) -> _Panel:
        pieces = [p for p in pieces if p.end > p.start + NEAR]
        start, end = (np.array([getattr(p, k) for p in pieces], float)
                      for k in ("start", "end"))  # fmt: skip
        times = np.unique(np.round(np.concatenate([start, end]), 9))
        level = np.array([states.index(p.level) if p.level in states else -1
                          for p in pieces], int)  # fmt: skip
        # One more row at the end, for the states that are not drawn.
        change = np.zeros((len(states) + 1, len(times)), int)
        np.add.at(change, (level, np.searchsorted(times, start - NEAR)), 1)
        np.add.at(change, (level, np.searchsorted(times, end - NEAR)), -1)
        now = change.cumsum(axis=1)
        return cls(name, states, pieces, times, now[:-1], now.sum(axis=0))

    @property
    def people(self) -> int:
        return len({p.subject for p in self.pieces})

    def followed(self, at: float) -> int:
        """Just before this time, as in all figures with a number at risk."""
        first = not len(self.times) or at <= self.times[0] + NEAR
        return sum(
            p.start <= at + NEAR if first else p.start < at - NEAR <= p.end
            for p in self.pieces
        )

    def percents(self) -> Any:
        """By state and time. Nobody followed: no number, and a gap in the areas."""
        whole = self.whole[:-1]  # no column at all without any period
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(whole > 0, 100 * self.count[:, :-1] / whole, np.nan)

    def marks(self, look: Mapping[str, Mapping[str, Any]]) -> list[Mark]:
        if len(self.times) < 2:
            return []
        percents = self.percents()
        # An area ends where the last period ends.
        percents = np.column_stack([percents, percents[:, -1]])
        top = percents.cumsum(axis=0)
        return [
            Mark("areas", "area", self.times, top[i] - percents[i], y2=top[i],
                 group=name, own=look[name], steps=True)
            for i, name in enumerate(self.states)
        ]  # fmt: skip

    def rows(self) -> list[dict[str, Any]]:
        percents = self.percents()
        return [
            {
                "panel": self.name, "time": float(at), "state": name,
                "n": int(self.count[i, t]), "at_risk": int(self.whole[t]),
                "percent": float(percents[i, t]),
            }
            for t, at in enumerate(self.times[:-1])
            for i, name in enumerate(self.states)
        ]  # fmt: skip

    def statistics(self) -> list[dict[str, Any]]:
        """How many subjects were ever in a state, and how many periods it had."""
        out = []
        for name in ("", *self.states):
            own = [p for p in self.pieces if name in ("", p.level)]
            for word, n in (("subjects", len({p.subject for p in own})),
                            ("periods", len(own))):  # fmt: skip
                out.append({
                    "panel": self.name, "state": name, "statistic": word,
                    "value": float(n), "text": str(n),
                })  # fmt: skip
        return out


def _spec(
    data: Any, names: tuple[str, ...], panels: Sequence[_Panel], x: Axis,
    clock: _events.Clock,
) -> Spec:  # fmt: skip
    look = {
        k: {"color": v.fill, "hatch": v.hatch, "edgecolor": EDGE}
        for k, v in part_styles([*names]).items()
    }
    y = Axis("Subjects (%)", low=0.0, high=100.0, exact=True, flat=True, grid=True,
             percent=True)  # fmt: skip
    by_name = {p.name: p for p in panels}

    def count(word: str, panel: str, group: str, at: Sequence[float]) -> list[str]:
        return [str(by_name[panel].followed(t)) for t in at]

    return Spec(
        "states", parts_of("states"),
        tuple(
            Panel(p.name, tuple(p.marks(look)) or (no_values(x, y),), x, y,
                  size=f"(N = {p.people})" if p.name else "")
            for p in panels
        ),
        groups=names,
        entries=tuple(Entry(n, "areas", n, look[n]) for n in names),
        below=Below({"at risk": _times.AT_RISK["at risk"]}, count, ("",), ("at risk",)),
        notes=tuple(clock.notes),
        alt=f"Subjects in each state over time, {many(len(names), 'state')}",
        numbers=[row for p in panels for row in p.rows()],
        statistics=[row for p in panels for row in p.statistics()],
        data=data, dates=frozenset({"time"} if clock.dated["x"] else ()), across=2,
    )  # fmt: skip
