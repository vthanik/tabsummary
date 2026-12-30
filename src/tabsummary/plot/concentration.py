"""Drug in the blood over time, on a normal and on a log axis."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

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
    "zero": "set to 0", "half": "set to half of the limit",
    "limit": "set to the limit", "leave out": "excluded",
}  # fmt: skip
SCALES = {"both": ("Linear axis", "Log axis"), "linear": ("",), "log": ("",)}


@figure("marks", "per_page", also=("line_types", "symbols"))
def concentration(
    data: IntoDataFrame | None = None,
    value: str | None = None,
    *,
    time: str | None = None,
    stats: str = "mean (sd)",
    limit: float | None = None,
    below: Literal["zero", "half", "limit", "leave out"] | None = None,
    below_where: Mapping[str, Any] | None = None,
    scale: Literal["both", "linear", "log"] = "both",
    offset: bool = True,
    bars: Literal["both", "up"] = "both",
    confidence: float = 0.95,
    **words: Any,
) -> Figure:
    """Draw the mean drug concentration over time, on a linear and a log scale.

    For one line for each subject, use `lines`.

    Args:
        data: Data frame with one row for each subject and time. If it contains several
            analytes or specimens, select one with ``where``.
        value: Numeric column with the concentration. Text such as ``<BLQ`` is not
            allowed. Leave these cells empty and use ``below_where``.
        time: Column with the nominal time after the dose, such as 0.5, 1 and 2 hours.
            Do not use the actual sampling time, because it differs between subjects.
        stats: Estimate and error bar, written as the estimate followed by the bar in
            parentheses. One of ``"mean (sd)"``, ``"mean (se)"``, ``"mean (ci)"``,
            ``"geometric mean (ci)"``, ``"median (q1, q3)"``, ``"mean"``, ``"median"``
            or ``"geometric mean"``.
        limit: Lower limit of quantification, in the unit of the data, for example
            ``limit=0.5``. Values below it are handled as set in ``below``, and a line
            marks the limit on the log axis. Default: all values are used as they are.
        below: How values below the limit of quantification are handled. Required if
            there are any, because the choice affects the means. A note gives their
            number. One of ``"zero"``, ``"half"``, ``"limit"`` or ``"leave out"``.
        below_where: Condition that identifies values below the limit if the data flag
            them with text, for example ``below_where={"AVALC": "<BLQ"}``. Requires
            ``below``. It can be combined with ``limit``.
        scale: Scale of the concentration axis. One of ``"both"``, ``"linear"`` or
            ``"log"``.
        offset: If ``True``, the groups stand slightly beside each other, so that their
            error bars can be seen. A note says so. ``False`` draws all groups exactly
            at the time. Without error bars, they always stand there.
        bars: Direction of the error bars. One of ``"both"`` or ``"up"``: only the upper
            half.
        confidence: Confidence level, between 0 and 1. For example, ``confidence=0.90``
            gives 90% intervals. It applies to ``(ci)`` in ``stats``.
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
    show = replace(read_show(stats), up=one_of(bars, ("both", "up"), "bars") == "up")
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
    set_size(draft, words, len(names), lines_below(said, seen.names))
    under = Below(said, seen, draft)
    width = width_of(
        draft, len(names), under, legend_texts(seen, draft), "Limit" if limit else ""
    )
    axis = under.axis = TimeAxis(draft, seen, width)
    chart = _Chart(seen, draft, show, axis, seen.groups, None, words, True, offset)
    normal, lines = draft.y, draft.lines["y"]
    for i, ax in enumerate(draft.page(headings(names, width))):
        log = scale == "log" or (scale == "both" and i == 1)
        panel = seen.panels[0] if scale == "both" else seen.panels[i]
        draft.y, draft.lines["y"] = normal.linear if scale == "both" else normal, lines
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
    chart.on_dates()
    return draft.finish(chart.rows, alt, x=("x",))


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
        limit = "" if self.limit is None else f" ({self.limit:g})"
        what = RULES[str(self.below)]
        count = many(self.count, "value")
        return f"{count} below the limit of quantification{limit}: {what}."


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
