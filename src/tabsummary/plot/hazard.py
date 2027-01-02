"""When an event is most likely: events per subject and unit of time, by interval."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .. import _survival as tables
from .._ask import Ask
from .._data import Floats
from .._errors import InputError
from .._words import ci
from . import _axes, _read, _times
from ._colors import Style, styles
from ._parts import parts_of
from ._spec import Axis, Below, Entry, Mark, Panel, PartNote, Spec, no_values
from .figure import Figure, of_study

MOST = 200
"""More intervals than this are a mistake in the unit."""


@of_study
def hazard(
    data: IntoDataFrame | None = None,
    *,
    time: str | Mapping[str, str] | None = None,
    event: Mapping[str, Any] | None = None,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    width: float | None = None,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    display_unit: Literal["days", "weeks", "months", "years"] | None = None,
    empty: Literal["no"] | None = None,
    confidence: float | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw the hazard of an event in intervals of time.

    The hazard is the number of events per subject and unit of time, among the subjects
    who are still at risk. It shows when an event is most likely, while `survival`
    shows how many subjects are still without it. To change a part, call the method
    with its name: ``.error_bars()`` adds the confidence intervals,
    ``.axis_table("at risk", "events")`` chooses the numbers below the axis.

    Args:
        data: Data frame with one row for each subject.
        time: Variable with the time to the event, or to the last contact for subjects
            without the event.
        event: Condition that defines the event, for example ``event={"died": 1}``. All
            other subjects are censored.
        by: Variable with the groups. Each gets a line.
        id: Variable that identifies the subject.
        where: Selects rows, for example ``where={"PARAMCD": "OS"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        width: Width of the intervals, in the unit of the axis, for example
            ``width=10``. In a short interval, few events decide the hazard. Default:
            about 10 intervals.
        time_unit: Unit of the time in the data.
        display_unit: Unit to convert the times to. Requires ``time_unit``. The hazard
            is then the number of events per subject and this unit.
        empty: Meaning of an empty cell in the variable of ``event``. ``"no"``: the
            event did not occur.
        confidence: Confidence level of ``.error_bars()``, between 0 and 1. Default:
            0.95.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a line for all subjects.
        labels: Labels for your variables.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or ``width`` makes
            too many intervals.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"months": [2, 4, 5, 9], "died": [1, 1, 0, 1]})
        >>> plot = ts.plot.hazard(people, time="months", event={"died": 1}, width=5)
        >>> [round(v, 2) for v in plot.numbers["hazard"]]
        [0.13, 0.2]
    """
    said = {
        "time": time, "event": event, "by": by, "id": id, "where": where,
        "panels": panels, "empty": empty, "time_unit": time_unit,
        "display_unit": display_unit, "confidence": confidence,
        "subject_data": subject_data, "levels": levels, "total": total or None,
        "labels": labels,
    }  # fmt: skip
    return Figure._of(_spec(_times.asked("hazard", data, said), width))


@dataclass(frozen=True)
class _Line:
    """The hazard of one group in one panel."""

    panel: str
    group: str
    curve: Any
    """The Kaplan-Meier curve, for the numbers below."""
    edges: Floats
    """One more than there are intervals."""
    hazard: Floats
    error: Floats
    low: Floats
    high: Floats
    at_risk: Floats
    events: Floats
    censored: Floats


def _line(
    panel: str, group: str, curve: Any, pair: tuple[Floats, Floats], edges: Floats,
    level: float,
) -> _Line:  # fmt: skip
    from scipy.stats import norm

    from ..stat.survival import life_table

    table = life_table(*pair, edges.tolist())
    left = (table.events + table.censored)[::-1].cumsum()[::-1]
    use = np.flatnonzero(left[:-1] > 0)  # nobody is at risk after the last subject
    rate, error = table.hazard[use], table.hazard_se[use]
    # Where everybody had the event, the formula gives an error of 0, and no interval.
    known = np.where(error > 1e-6 * rate, error, np.nan)
    away = norm.ppf(0.5 + level / 2) * known
    return _Line(
        panel, group, curve, edges[: len(use) + 1], rate, error,
        np.maximum(rate - away, 0.0), rate + away, left[use], table.events[use],
        table.censored[use],
    )  # fmt: skip


def _width(said: Any, last: float, unit: str) -> float:
    if said is None:
        ticks = _axes.good_ticks(0.0, last, 12, unit)
        return ticks[1] - ticks[0] if len(ticks) > 1 else 1.0
    good = isinstance(said, int | float) and not isinstance(said, bool)
    if not good or not 0 < said < np.inf:
        raise InputError(
            f"width=: write how long an interval is, such as 7, not {said!r}."
        )
    if last / said > MOST:
        raise InputError(
            f"width={said:g}: that makes {last / said:.0f} intervals. The times go "
            f"to {last:g}."
        )
    return float(said)


def _spec(ask: Ask, width: Any) -> Spec:
    times = tables.times_of(ask)
    curves = [c for c in tables.curves(ask) if c.curve.n]
    last = max((float(c.curve.time[-1]) for c in curves), default=0.0)
    step = _width(width, last, times.unit)
    edges = step * np.arange(int(np.floor(last / step + 1e-9)) + 2)
    blocks = {b.text: b for b in ask.blocks()}
    lines = [
        _line(
            blocks[c.within].label, ", ".join(c.group.names), c.curve,
            tables._pair(ask, blocks[c.within], c.group), edges, ask.confidence,
        )
        for c in curves
    ]  # fmt: skip
    groups = tuple(dict.fromkeys(v.group for v in lines))
    panels = list(dict.fromkeys(v.panel for v in lines)) or [""]
    look = styles(groups, places=ask.people.places)
    per = times.unit[:-1] if times.unit else ""
    x = _times.time_axis(times, float(edges[-1]))
    y = _y_axis(
        lines, f"Hazard rate (events per subject-{per})" if per else "Hazard rate"
    )
    known = {(v.panel, v.group): v.curve for v in lines}

    def count(word: str, panel: str, group: str, at: Sequence[float]) -> list[str]:
        return _times.counted(known.get((panel, group)), word, at)

    notes = _times.subject_notes(ask)
    if lines:
        unit = (f" {per}" if step == 1 else f" {times.unit}") if per else ""
        notes.append(
            f"Hazard rate = events per subject and unit of time in intervals of "
            f"{step:g}{unit} (life table)."
        )
    level = ci(ask.confidence)
    return Spec(
        "hazard", parts_of("hazard"),
        tuple(
            Panel(p, tuple(m for v in lines if v.panel == p
                           for m in _marks(v, look[v.group], groups))
                  or (no_values(x, y),), x, y)
            for p in panels
        ),
        groups=groups,
        entries=tuple(Entry(g, "lines", g, _times.line_look(look[g])) for g in groups),
        below=Below(_times.AT_RISK, count, groups, ("at risk",)),
        notes=_times.in_order(notes),
        part_notes=(
            PartNote("error_bars", f"{{Bars}} = {level} for the hazard rate (normal "
                     "approximation)."),
        ),
        alt=f"Hazard rate, {x.label}, {_read.groups_text(groups)}"
        if lines else "No data",
        numbers=tuple(r for v in lines for r in _rows(v)), data=ask.data,
    )  # fmt: skip


def _y_axis(lines: Sequence[_Line], label: str) -> Axis:
    rates = np.concatenate([np.zeros(0), *(v.hazard for v in lines)])
    highs = np.concatenate([np.zeros(0), *(v.high for v in lines)])
    top = float(rates.max(initial=0.0)) or 1.0
    most = 1.02 * float(highs[highs == highs].max(initial=0.0))
    # On a log axis a line without an event goes out below. A note says so.
    least = float(rates[rates > 0].min(initial=top)) / 1.5
    return Axis(
        label, low=0.0, high=1.04 * top, exact=True, most=6, grid=True, least=least,
        reach={"bands": most, "error_bars": most},
    )  # fmt: skip


def _marks(line: _Line, look: Style, groups: Sequence[str]) -> list[Mark]:
    ends = np.append(line.hazard, line.hazard[-1])
    # The error bars of the groups stand beside each other inside the interval.
    place = (groups.index(line.group) + 1) / (len(groups) + 1)
    some = line.high == line.high
    at = (line.edges[:-1] + place * np.diff(line.edges))[some]
    # Each interval begins and ends, so that a missing one next to it is a gap.
    both = np.column_stack([line.edges[:-1], line.edges[1:]]).ravel()
    return [
        Mark("bands", "area", both, np.repeat(line.low, 2),
             y2=np.repeat(line.high, 2), group=line.group, own={"color": look.line}),
        Mark("error_bars", "segments", at, line.low[some], at, line.high[some],
             group=line.group, own={"color": look.line}, caps=4.5),
        Mark("lines", "line", line.edges, ends, group=line.group, steps=True,
             tip=line.group, own=_times.line_look(look)),
    ]  # fmt: skip


def _rows(line: _Line) -> list[dict[str, Any]]:
    return [
        {
            "panel": line.panel, "group": line.group, "start": float(line.edges[i]),
            "end": float(line.edges[i + 1]), "at_risk": int(line.at_risk[i]),
            "events": int(line.events[i]), "censored": int(line.censored[i]),
            "hazard": float(line.hazard[i]), "std_error": float(line.error[i]),
            "conf_low": float(line.low[i]), "conf_high": float(line.high[i]),
        }
        for i in range(len(line.hazard))
    ]  # fmt: skip
