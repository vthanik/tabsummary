"""Drug in the blood over time, on a normal and on a log axis."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

import numpy as np

from .._ask import Ask
from .._data import Floats
from .._errors import InputError, one_of
from .._groups import many
from ._base import Figure, figure
from ._read import people_text
from ._visits import (
    Below,
    TimeAxis,
    ValueAxis,
    check_visits,
    headings,
    legend_texts,
    lines_below,
    read_show,
    read_visits,
    set_size,
    width_of,
)  # fmt: skip
from .means import _Chart

RULES = {
    "zero": "counted as 0", "half": "counted as half of the limit",
    "limit": "counted as the limit", "leave out": "left out",
}  # fmt: skip
SCALES = {"both": ("Linear axis", "Log axis"), "linear": ("",), "log": ("",)}


@figure("marks", "per_page", also=("line_types", "symbols"))
def concentration(
    data: Any = None,
    value: str | None = None,
    *,
    time: str | None = None,
    stats: str = "mean (sd)",
    limit: float | None = None,
    below: str | None = None,
    below_where: Mapping[str, Any] | None = None,
    scale: str = "both",
    confidence: float = 0.95,
    **words: Any,
) -> Figure:
    """Mean concentration of each group over time, on a normal and a log axis.

    Args:
        data: One row for each subject and time.
        value: The column with the concentration.
        time: The column with the planned time, in hours or days.
        stats: The middle and its bar: ``"mean (sd)"``, ``"mean (se)"``,
            ``"geometric mean (ci)"``, ``"median (q1, q3)"``, or ``"mean"`` alone.
        limit: The lower limit of the measurement, ``0.01``. A line shows it on the
            log axis.
        below: What a value below the limit counts: ``"zero"``, ``"half"``,
            ``"limit"`` or ``"leave out"``. This changes the means, so you must say it.
        below_where: Rows that are below the limit, if the table has a text and no
            number there: ``{"PCSTRESC": "<BLQ"}``.
        scale: ``"both"`` side by side, or only ``"linear"`` or ``"log"``.
        confidence: For intervals.

    ``numbers_below="n"`` counts the subjects at each time. For one line for each
    subject see `lines`.

    Examples:
        >>> import pandas as pd, tabular_summary as ts
        >>> drug = pd.DataFrame(
        ...     {"id": [1, 1, 2, 2], "hour": [1, 8, 1, 8], "level": [9, 0.0, 7, 0.4]}
        ... )
        >>> plot = ts.plot.concentration(
        ...     drug, "level", time="hour", id="id", limit=0.1, below="half",
        ...     scale="log",
        ... )
        >>> plot.numbers["value"].round(3).tolist()
        [8.0, 0.225]
    """
    if time is None:
        raise InputError("concentration(): name the column with the time, time=.")
    one_of(scale, tuple(SCALES), "scale")
    show = read_show(stats)
    rule = _Rule(limit, below, below_where)
    seen, draft = read_visits(
        "concentration", data, value, time, words, confidence=confidence, change=rule
    )
    check_visits(seen, f"a {show.centre} at each")
    if draft.y.said & {"scale", "base"}:
        raise InputError('y_axis=: choose the axis with scale="log" or scale="linear".')
    names = seen.panels
    if scale == "both":
        if words.get("panels") is not None:
            raise InputError(
                'panels=: two axes for each would be too small. Write scale="log" or '
                'scale="linear" too.'
            )
        names = list(SCALES["both"])
    said = words.get("numbers_below")
    said = False if said is None else said
    set_size(draft, words, len(names), lines_below(said, len(seen.groups)))
    under = Below(said, seen, draft)
    width = width_of(
        draft, len(names), under, legend_texts(seen), "Limit" if limit else ""
    )
    axis = under.axis = TimeAxis(draft, seen, width)
    chart = _Chart(seen, draft, show, axis, seen.groups, None, words, True)
    normal, lines = draft.y, draft.lines["y"]
    for i, ax in enumerate(draft.page(headings(names, width))):
        log = scale == "log" or (scale == "both" and i == 1)
        panel = seen.panels[0] if scale == "both" else seen.panels[i]
        draft.y, draft.lines["y"] = normal, lines
        ends = chart.ends()
        if log:
            draft.y = replace(normal, scale="log")
            if normal.min is not None and normal.min <= 0:
                draft.y = replace(draft.y, min=None)
            if limit is not None:
                draft.lines["y"] = {**lines, limit: lines.get(limit, "Limit")}
            ends = _log_ends(chart, seen.panels)
            if limit is not None:
                ends = {k: [limit, *v] if v else v for k, v in ends.items()}
        elif all(v >= 0 for e in ends.values() for v in _middles(chart)):
            ends = {k: [0.0, *(max(v, 0.0) for v in e)] for k, e in ends.items()}
        ValueAxis(draft, seen, ends).draw(ax, panel, chart.label)
        if scale == "both":
            ax.tick_params(axis="y", labelleft=True)
        axis.draw(ax, seen.time_label)
        before, no_bar = len(chart.rows), chart.no_bar
        chart.draw(ax, panel)
        if scale == "both" and i:
            chart.no_bar = no_bar  # the same points once more
        for row in chart.rows[before:]:
            row["axis"] = "log" if log else "linear"
        under.draw(ax, panel)
    draft.y = normal
    chart.finish()
    draft.note(rule.note())
    alt = f"{chart.label} over {seen.time_label}, {people_text(seen.shown())}"
    if len(seen.groups) > 1:
        alt += ", by group: " + ", ".join(seen.names)
    return draft.finish(chart.rows, alt)


class _Rule:
    """What happens to the values below the limit. The user decides, never we."""

    def __init__(
        self, limit: float | None, below: str | None, where: Mapping[str, Any] | None
    ) -> None:
        good = isinstance(limit, int | float) and not isinstance(limit, bool)
        if limit is not None and not (good and np.isfinite(limit) and limit > 0):
            raise InputError(f"limit=: write a number above 0, not {limit!r}.")
        if below is not None:
            one_of(below, tuple(RULES), "below")
            if limit is None and where is None:
                raise InputError("below= needs limit=, the lower limit, such as 0.01.")
            if limit is None and below in ("half", "limit"):
                raise InputError(f"below={below!r} needs limit=, the lower limit.")
        self.limit, self.below, self.where = limit, below, where
        self.count = 0

    def __call__(self, asked: Ask, y: Floats) -> Floats:
        low = np.zeros(len(y), bool)
        if self.limit is not None:
            low |= y < self.limit
        if self.where is not None:
            low |= asked.data.where(self.where, "below_where=")
        low &= np.logical_or.reduce([*asked.rows.groups, np.zeros(len(y), bool)])
        self.count = int(low.sum())
        if self.count and self.below is None:
            raise InputError(
                f"below=: {many(self.count, 'value')} lie below the limit. Say what "
                'they count: below="zero", "half", "limit" or "leave out".'
            )
        if not self.count:
            return y
        half = (self.limit or 0.0) / 2
        value = {"zero": 0.0, "half": half, "limit": 2 * half}
        out = y.copy()
        out[low] = value.get(str(self.below), np.nan)
        return out

    def note(self) -> str:
        if not self.count:
            return ""
        limit = "" if self.limit is None else f" of {self.limit:g}"
        what = RULES[str(self.below)]
        return f"{many(self.count, 'value')} below the limit{limit}: {what}."


def _middles(chart: _Chart) -> list[float]:
    return [v[0] for v in chart.points.values() if np.isfinite(v[0])]


def _log_ends(chart: _Chart, panels: list[str]) -> dict[str, list[float]]:
    """A bar that ends close to 0 must not make the axis endless."""
    out: dict[str, list[float]] = {p: [] for p in panels}
    least = min((m for m in _middles(chart) if m > 0), default=1.0) / 2
    for (panel, _, _), (middle, low, high) in chart.points.items():
        if not middle > 0:
            continue
        out[panel] += [middle, *([high] if high == high else [])]
        out[panel] += [low] if low >= least else []
    return out
