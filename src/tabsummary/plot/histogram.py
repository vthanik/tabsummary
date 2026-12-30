"""Histogram: how the values of each group are spread, with a curve if you like."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._data import Floats
from .._errors import InputError, one_of
from .._groups import many
from . import _dates
from ._base import WIDE, Figure, bar_look, figure, put, wrapped
from ._colors import INK, SOFT, styles
from ._read import people_text
from ._visits import Cell, Visits, group_name, read_visits

CURVES = {
    "normal": "Line = normal curve with the mean and SD of the values.",
    "kernel": "Line = kernel density estimate (normal kernel, Silverman bandwidth).",
}
MOST = 200
"""More bars than this are a mistake."""


@figure("legend", "marks", "numbers_below", "per_page")
def histogram(
    data: IntoDataFrame | None = None,
    value: str | None = None,
    *,
    width: float | str | None = None,
    curve: Literal["normal", "kernel"] | None = None,
    stats: Literal["percent", "n"] = "percent",
    **words: Any,
) -> Figure:
    """Draw a histogram of a column of numbers or dates, with one panel for each group.

    All panels have the same bar width and the same axes.

    Args:
        data: Data frame with one row for each subject. If a subject has several rows,
            select one with ``where={"AVISIT": "Week 24"}``.
        value: Column of numbers or dates, for example ``"birth_weight"``. Dates give a
            calendar axis. Missing values are excluded, and a note counts them.
        width: Width of the bars, in the unit of the data. For example, ``width=10``
            places ages 60 to 69 in one bar. A value on a boundary belongs to the bar at
            its right. For dates, write ``width="month"``, ``"2 weeks"`` or a number of
            days. Default: chosen from the spread and the number of values.
        curve: Curve drawn over the bars. Default: none. A group with fewer than 2
            different values has no curve. One of ``"normal"`` or ``"kernel"``.
        stats: Height of the bars. One of ``"percent"`` or ``"n"``.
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
        >>> people = pd.DataFrame({"age": [51, 58, 63, 64, 66, 72]})
        >>> plot = ts.plot.histogram(people, "age", width=10)
        >>> plot.numbers["n"].tolist()
        [2, 3, 1]
    """
    one_of(stats, ("percent", "n"), "stats")
    if curve is not None:
        one_of(curve, tuple(CURVES), "curve")
    seen, draft = read_visits("histogram", data, value, None, words, on_x=True)
    dates = bool(draft.dated["x"])
    if draft.x.log:
        raise InputError(
            "x_axis=: the bars are equally wide, so there is no log axis. Make a "
            "column with the logarithm and draw that."
        )
    if draft.y.log or (draft.y.min is not None and draft.y.min != 0):
        raise InputError("y_axis=: bars must start at 0.")
    edges, step = _calendar(seen, width) if dates else (_edges(seen, width), "")
    chart = _Chart(seen, edges, stats)
    if dates:  # months are not equally long
        chart.width = float(np.diff(edges).mean())
    across = min(len(seen.panels), 3) if len(seen.groups) > 1 else 3
    across = draft.across or across
    count = len(chart.parts)
    down = -(-count // min(across, count))
    if words.get("size") is None:
        draft.size = (WIDE, min(max(3.6, 1.0 + 1.45 * down), 9.5))
    room = (72 * draft.size[0] - 60) / min(across, count) - 20
    titles = ["\n".join(wrapped(p.title, room, 8)) for p in chart.parts]
    lines = [_curve(p.cell.values, curve) for p in chart.parts]
    low, high = chart.edges[0], chart.edges[-1]
    tops = [chart.high(p, n) for p in chart.parts for n in p.counts]
    for part, (_, y) in zip(chart.parts, lines, strict=True):
        tops += [chart.scale(part) * float(y.max())] if len(y) else []
    short = draft.x.min is not None or draft.x.max is not None
    label = "Subjects (%)" if stats == "percent" else "Number of subjects"
    look = styles(seen.names, words.get("colors"), places=seen.asked.people.places)
    for part, line, ax in zip(
        chart.parts, lines, draft.page(titles, columns=across), strict=True
    ):
        draft.axis(
            ax,
            "x",
            low,
            high,
            seen.label,
            ends="data",
            most=max(3, min(8, int(room / 38))),
            grid=False,
        )
        few = 5 if down < 3 else 3
        draft.axis(
            ax, "y", 0, max(tops, default=0) or 1, label, most=few,
            percent=stats == "percent",
        )  # fmt: skip
        name = group_name(part.cell.group)
        if not len(part.cell.values):
            put(ax, "No values", 0.5, 0.5, across="axes", up="axes", color=SOFT)
        for i, n in enumerate(part.counts):
            a, b = chart.edges[i : i + 2]
            chart.row(part, a, b, n)
            if not n:
                continue
            (bar,) = ax.bar(
                [a], [chart.high(part, n)], b - a, align="edge", zorder=2,
                clip_on=short, **bar_look(look[name]),
            )  # fmt: skip
            ends = (draft.plain_place("x", v) for v in (a, b))
            tip = f"{name}, {' to below '.join(ends)}: {n} of {len(part.cell.values)}"
            draft.tag(bar, name, tip)
            draft.count(name, 1)
        if len(line[0]):
            (drawn,) = ax.plot(
                line[0], chart.scale(part) * line[1], color=INK, lw=1.2, zorder=3
            )
            drawn.set_gid("curve")
        limits = sorted(ax.get_xlim())
        values = part.cell.values
        chart.beyond += int(((values < limits[0]) | (values > limits[1])).sum())
    if chart.any:
        text = (
            f"an interval of width {chart.width:.10g}, including the left end and "
            "excluding the right end"
        )
        if chart.edges[0] % 1 == 0.5 and chart.width == 1:
            text = "one integer value"
        draft.note(f"Each bar = {step or text}.")
    if curve is not None:
        draft.note(CURVES[curve])
        if none := sum(not len(x) for x, _ in lines):
            draft.note(
                f"No line for {many(none, 'group')} with fewer than 2 distinct values."
            )
    if chart.beyond:
        what = many(chart.beyond, "value")
        draft.note(f"Not shown: {what} outside the axis range.")
    alt = f"Histogram of {seen.label}, {people_text(seen.shown())}"
    if len(seen.groups) > 1:
        alt += ", by group: " + ", ".join(seen.names)
    return draft.finish(chart.rows, alt, x=("from", "to"))


@dataclass
class _Part:
    """One small figure."""

    cell: Cell
    title: str
    counts: list[int]


class _Chart:
    def __init__(self, seen: Visits, edges: Floats, stats: str) -> None:
        self.edges, self.stats = edges, stats
        self.width = float(edges[1] - edges[0])
        self.rows: list[dict[str, Any]] = []
        self.parts: list[_Part] = []
        self.beyond = 0
        groups, panels = seen.groups, seen.panels
        for g in groups:
            for panel in panels:
                cell = seen.cell(panel, g, seen.visits[0])
                size = f"(n = {len(cell.values)})"
                title = ", ".join(
                    t for t in (panel, group_name(g) if len(groups) > 1 else "") if t
                )
                at = np.searchsorted(edges, cell.values, "right") - 1
                counts = np.bincount(at, minlength=len(edges) - 1).tolist()
                self.parts.append(
                    _Part(cell, f"{title} {size}" if title else "", counts)
                )

    @property
    def any(self) -> bool:
        return any(len(p.cell.values) for p in self.parts)

    def scale(self, part: _Part) -> float:
        """From a density to the height of the bars."""
        return self.width * (len(part.cell.values) if self.stats == "n" else 100)

    def high(self, part: _Part, n: int) -> float:
        return n if self.stats == "n" else 100 * n / max(len(part.cell.values), 1)

    def row(self, part: _Part, a: float, b: float, n: int) -> None:
        size = len(part.cell.values)
        self.rows.append(
            {
                "panel": part.cell.panel, "group": group_name(part.cell.group),
                "from": a, "to": b, "n": n, "N": size,
                "percent": 100 * n / size if size else float("nan"),
            }
        )  # fmt: skip


def _calendar(seen: Visits, said: float | str | None) -> tuple[Floats, str]:
    """The starts of months, weeks or days, and what one bar is, for the note."""
    values = np.concatenate([c.values for c in seen.cells.values()])
    if not len(values):
        return _edges(seen, None), ""
    low, high = float(values.min()), float(values.max())
    step = _dates.step_of(said) if said is not None else None
    if step is None and isinstance(said, int) and not isinstance(said, bool):
        step = (said, "day") if said > 0 else None
    if said is None:
        step = _dates.good_step(low, high, 32)
    if step is None:
        raise InputError(
            'width=: for dates write "day", "week", "month", "3 months", "year" or a '
            f"number of days, not {said!r}."
        )
    if (count := (high - low) / _dates.length(step)) > MOST:
        raise InputError(f"width={said!r}: that makes {count:.0f} bars.")
    text = _dates.step_text(step)
    return _dates.edges(step, low, high), text + ", from Monday" * (step[1] == "week")


def _edges(seen: Visits, said: float | str | None) -> Floats:
    """The ends of all bars. The last one lies above the largest value."""
    cells = [c.values for c in seen.cells.values() if len(c.values)]
    if said is not None and (
        isinstance(said, bool)
        or not isinstance(said, int | float)
        or not 0 < said < 1e300
    ):
        raise InputError(f"width=: write how wide a bar is, such as 5, not {said!r}.")
    if not cells:
        return np.array([0.0, 1.0]) if said is None else np.array([0.0, float(said)])
    values = np.concatenate(cells)
    low, high = float(values.min()), float(values.max())
    whole = bool((values == np.round(values)).all())
    step = float(said) if said else _good_width(values, len(values) / len(cells), whole)
    if (high - low) / step > MOST:
        raise InputError(
            f"width={said:g}: that makes {(high - low) / step:.0f} bars. The values go "
            f"from {low:g} to {high:g}."
        )
    # A bar for each whole number stands around it.
    shift = 0.5 if whole and step == 1 else 0.0
    first = np.floor(round((low + shift) / step, 9))
    count = int(np.floor(round((high + shift) / step, 9)) - first) + 1
    return (first + np.arange(count + 1)) * step - shift


def _good_width(values: Floats, size: float, whole: bool) -> float:
    """The rule of Freedman and Diaconis, rounded to 1, 2, 5, 10..."""
    a, b = np.percentile(values, [25, 75])
    span = float(values.max() - values.min())
    wide = 2 * float(b - a) / size ** (1 / 3)
    wide = max(wide, span / 40) or 1.0
    power = 10.0 ** np.floor(np.log10(wide))
    steps = [power * k for k in (0.5, 1, 2, 5, 10)]
    out = min(steps, key=lambda v: abs(np.log(v / wide)))
    if span / out < 6:  # too few bars to see a shape
        out = max([v for v in steps if v < out], default=out)
    return max(float(out), 1.0) if whole else float(out)


def _curve(values: Floats, kind: str | None) -> tuple[Floats, Floats]:
    """Points of the density, from the smallest to the largest value."""
    none = np.zeros(0), np.zeros(0)
    if kind is None or len(np.unique(values)) < 2:
        return none
    sd = float(np.std(values, ddof=1))
    at = np.linspace(values.min(), values.max(), 301)
    if kind == "normal":
        return at, _normal(at, float(values.mean()), sd)
    a, b = np.percentile(values, [25, 75])  # as R does in bw.nrd0()
    spread = min(sd, float(b - a) / 1.34) or sd
    wide = 0.9 * spread * len(values) ** -0.2
    return at, _normal(at[:, None], values[None, :], wide).mean(axis=1)


def _normal(x: Any, mean: Any, sd: float) -> Floats:
    out: Floats = np.exp(-0.5 * ((x - mean) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))
    return out
