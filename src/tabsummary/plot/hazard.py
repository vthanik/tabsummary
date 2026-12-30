"""How fast events occur in each interval of time: the hazard of a life table."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .. import _survival as tables
from .._data import Floats
from .._errors import InputError, one_of
from ..stat._input import confidence_level
from . import _axes
from ._base import Draft, Entry, Figure, figure, lines_of, risk_rows, risk_words
from ._colors import Style, styled
from .survival import _ask, _size, _time_label

STATS = ("hazard", "hazard (se)", "hazard (ci)")
MOST = 200
"""More intervals than this are a mistake."""


@dataclass(frozen=True)
class Line:
    """The hazard of one group in one panel, one number for each interval."""

    panel: str
    group: str
    curve: Any
    """The Kaplan-Meier curve, for the numbers at risk."""
    edges: Floats
    """The ends of the intervals, one more than there are intervals."""
    hazard: Floats
    error: Floats
    low: Floats
    high: Floats
    entered: Floats
    events: Floats
    censored: Floats


@figure("marks", "per_page", also=("line_types",))
def hazard(
    data: IntoDataFrame | None = None,
    *,
    time: str | None = None,
    event: Mapping[str, Any] | None = None,
    empty: Literal["no"] | None = None,
    width: float | None = None,
    stats: Literal["hazard", "hazard (se)", "hazard (ci)"] = "hazard",
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    show_in: Literal["days", "weeks", "months", "years"] | None = None,
    confidence: float = 0.95,
    **words: Any,
) -> Figure:
    """Draw the hazard of an event in intervals of time.

    The hazard is the number of events per subject and unit of time, among the subjects
    who are still at risk. It shows when an event is most likely, while `survival`
    shows how many subjects are still without it. The numbers at risk are printed below
    the axis.

    Args:
        data: Data frame with one row for each subject.
        time: Column with the time to the event, or to the last contact for subjects
            without the event. A subject without a time is excluded, and a note counts
            them. For example ``time="days"``.
        event: Condition that defines the event, for example ``event={"died": 1}``. All
            other subjects are censored.
        empty: Meaning of an empty cell in the column of ``event``. ``"no"``: the event
            did not occur. Left out: unknown. The subject is excluded, and a note counts
            them.
        width: Width of the intervals, in the unit of the axis, for example
            ``width=10``. In a short interval, few events decide the hazard. Default:
            about 10 intervals.
        stats: What is drawn. One of ``"hazard"``, ``"hazard (se)"`` or
            ``"hazard (ci)"``. The last two add error bars.
        time_unit: Unit of the time in the data: ``"days"``, ``"weeks"``, ``"months"``
            or ``"years"``. It labels the axis and sets suitable ticks. Default: the
            axis shows the label of the column.
        show_in: Unit to convert the times to, for example
            ``time_unit="days", show_in="months"``. Requires ``time_unit``. The hazard
            is then the number of events per subject and month.
        confidence: Confidence level, between 0 and 1. For example, ``confidence=0.90``
            gives 90% intervals. It applies to ``stats="hazard (ci)"``.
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
        >>> people = pd.DataFrame({"months": [2, 4, 5, 9], "died": [1, 1, 0, 1]})
        >>> plot = ts.plot.hazard(people, time="months", event={"died": 1}, width=5)
        >>> [round(v, 2) for v in plot.numbers["hazard"]]
        [0.13, 0.2]
    """
    if time is None or event is None:
        raise InputError(
            'hazard(): name the columns, time="months", event={"died": 1}. 1 means '
            "here: it happened."
        )
    one_of(stats, STATS, "stats")
    level = confidence_level(confidence)
    result = _ask(
        data, words, time=time, event=event, empty=empty, time_unit=time_unit,
        show_in=show_in, method="log-log", confidence=level,
    )  # fmt: skip
    asked = result._ask
    times = tables.times_of(asked)
    draft = Draft("hazard", words, asked.data, notes=_notes(result.notes))
    curves = [c for c in tables.curves(asked) if c.curve.n]
    last = max((float(c.curve.time[-1]) for c in curves), default=0.0)
    step = _width(width, last, times.unit)
    edges = step * np.arange(int(np.floor(last / step + 1e-9)) + 2)
    blocks = {b.text: b for b in asked.blocks()}
    lines = [
        _line(
            ", ".join(blocks[c.within].labels), ", ".join(c.group.names), c.curve,
            tables._pair(asked, blocks[c.within], c.group), edges, stats, level,
        )
        for c in curves
    ]  # fmt: skip
    names = list(dict.fromkeys(v.group for v in lines))
    panels = list(dict.fromkeys(v.panel for v in lines)) or [""]
    look = styled(names, words, places=asked.people.places)
    said = words.get("numbers_below")
    if words.get("size") is None:
        kinds = risk_words(said)
        down = draft.grid(len(panels))[1]
        draft.size, draft.grows = _size(down, lines_of(names), kinds), True
    if draft.y.log and any((v.hazard == 0).any() for v in lines):
        raise InputError(
            "y_axis=: an interval without an event has a hazard of 0, and a log axis "
            "has no place for it. Write a larger width=, or a linear axis."
        )
    per = times.unit[:-1] if times.unit else ""
    title = f"Hazard (events per subject-{per})" if per else "Hazard rate"
    highs = [v for one in lines for v in (*one.hazard, *one.high) if v == v]
    chart = _Chart(draft, look, stats, names)
    for panel, ax in zip(panels, draft.page(panels), strict=True):
        here = [v for v in lines if v.panel == panel]
        low = min((v for v in highs if v > 0), default=0.1) if draft.y.log else 0
        draft.axis(ax, "y", low, max(highs, default=1.0), title, most=6)
        ticks = draft.axis(
            ax, "x", 0, float(edges[-1]), _time_label(times), unit=times.unit,
            ends="data", grid=False,
        )  # fmt: skip
        for line in here:
            chart.draw(ax, line)
        risk_rows(ax, {v.group: v.curve for v in here}, ticks, said)
    if curves:
        unit = (f" {per}" if step == 1 else f" {times.unit}") if per else ""
        draft.note(
            f"Hazard = events per subject and unit of time in intervals of {step:g}"
            f"{unit} (life table)."
        )
    if stats == "hazard (se)":
        draft.note("Error bars = hazard \N{PLUS-MINUS SIGN} SE.")
    elif stats == "hazard (ci)":
        draft.note(
            f"Error bars = {100 * level:g}% CI for the hazard (normal approximation)."
        )
    if draft.tells(names):
        draft.legend([Entry(n, "line", chart.key(n)) for n in names])
    many = "1 group" if len(names) == 1 else f"{len(names)} groups"
    return draft.finish(chart.rows, f"Hazard of {times.label}, {many}")


def _notes(notes: tuple[str, ...]) -> list[str]:
    """Those on the subjects. This figure shows no curve and no median."""
    about = ("Median", "Kaplan-Meier", "NE =", "Hazard ratio", "p-value")
    return [n for n in notes if not n.startswith(about)]


def _width(said: Any, last: float, unit: str) -> float:
    if said is None:
        ticks = _axes.good_ticks(0.0, last, 12, unit)
        return ticks[1] - ticks[0] if len(ticks) > 1 else 1.0
    good = isinstance(said, int | float) and not isinstance(said, bool)
    if not good or not np.isfinite(said) or said <= 0:
        raise InputError(
            f"width=: write how long an interval is, such as 7, not {said!r}."
        )
    if last / said > MOST:
        raise InputError(
            f"width={said:g}: that makes {last / said:.0f} intervals. The times go "
            f"to {last:g}."
        )
    return float(said)


def _line(
    panel: str, group: str, curve: Any, pair: tuple[Floats, Floats], edges: Floats,
    stats: str, level: float,
) -> Line:  # fmt: skip
    from scipy.stats import norm

    from ..stat.survival import life_table

    table = life_table(*pair, edges.tolist())
    left = (table.events + table.censored)[::-1].cumsum()[::-1]
    use = np.flatnonzero(left[:-1] > 0)  # nobody is at risk after the last subject
    rate, error = table.hazard[use], table.hazard_se[use]
    far = {"hazard": np.nan, "hazard (se)": 1.0}
    away = far.get(stats, norm.ppf(0.5 + level / 2)) * error
    return Line(
        panel, group, curve, edges[: len(use) + 1], rate, error,
        np.maximum(rate - away, 0.0), rate + away, left[use], table.events[use],
        table.censored[use],
    )  # fmt: skip


@dataclass
class _Chart:
    draft: Draft
    look: Mapping[str, Style]
    stats: str
    names: list[str]
    rows: list[dict[str, Any]] = field(default_factory=list)

    def key(self, name: str) -> dict[str, Any]:
        style = self.look[name]
        return {"color": style.line, "linestyle": style.dash, "linewidth": 1.6}

    def draw(self, ax: Any, line: Line) -> None:
        color, n = self.look[line.group].line, len(line.hazard)
        (drawn,) = ax.plot(
            line.edges, [*line.hazard, line.hazard[-1]], **self.key(line.group),
            drawstyle="steps-post", solid_joinstyle="miter", zorder=3,
        )  # fmt: skip
        self.draft.tag(drawn, "steps", line.group)
        self.draft.count("steps", n + 1)
        # The error bars of the groups stand beside each other inside the interval.
        place = (self.names.index(line.group) + 1) / (len(self.names) + 1)
        for i in range(n):
            start, end = line.edges[i : i + 2]
            row = {
                "panel": line.panel, "group": line.group, "start": float(start),
                "end": float(end), "at_risk": int(line.entered[i]),
                "events": int(line.events[i]), "censored": int(line.censored[i]),
                "hazard": float(line.hazard[i]), "std_error": float(line.error[i]),
            }  # fmt: skip
            if self.stats != "hazard":
                low, high = float(line.low[i]), float(line.high[i])
                row |= {"low": low, "high": high}
                if high == high:
                    x = start + place * (end - start)
                    (bar,) = ax.plot(
                        [x, x], [low, high], color=color, lw=1.0, marker="_",
                        markersize=5, markeredgewidth=1.0, zorder=2.6,
                        clip_on=self.draft.y.max is not None,
                    )  # fmt: skip
                    self.draft.tag(bar, "bars")
                    self.draft.count("bars", 2)
            self.rows.append(row)
