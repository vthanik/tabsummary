"""Means of each group over time, with their intervals."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._errors import InputError, one_of
from .._groups import Group
from .._words import interval
from ..stat._answer import Answer
from ._base import Draft, Entry, Figure, figure, point_look, put
from ._colors import SOFT, Style, styled
from ._read import not_compared, people_text, subject_names
from ._visits import (
    Below,
    Show,
    TimeAxis,
    ValueAxis,
    Visit,
    Visits,
    check_logarithms,
    check_visits,
    group_name,
    headings,
    joined_label,
    legend_text,
    legend_texts,
    lines_below,
    read_show,
    read_visits,
    set_size,
    width_of,
)  # fmt: skip

Triple = tuple[float, float, float]
CAP = 5.0


@figure("marks", "per_page", also=("line_types", "symbols"))
def means(
    data: IntoDataFrame | None = None,
    value: str | None = None,
    *,
    time: str | None = None,
    stats: str = "mean (ci)",
    compare: str | None = None,
    line: bool = True,
    offset: bool = True,
    bars: Literal["both", "up"] = "both",
    subjects: bool = False,
    apart: str | Sequence[str] | Mapping[str, str] | None = None,
    confidence: float = 0.95,
    **words: Any,
) -> Figure:
    """Draw the mean of each group at each visit, with error bars.

    The number of subjects is printed below the axis. The groups are shifted slightly so
    that their error bars do not overlap.

    Args:
        data: Data frame with one row for each subject and visit. If it contains several
            measurements, such as systolic and diastolic blood pressure, select one with
            ``where``, or use ``panels`` for one panel each.
        value: Numeric column, for example ``"AVAL"``, the measured value, or ``"CHG"``,
            the change from baseline, which is not calculated for you. Its label is
            shown at the axis.
        time: Column with the planned visit. Do not use the actual day, because each
            point would then be the mean of very few subjects. More than 60 different
            values raise an error.
            - Names with a time, such as ``"Week 8"``: drawn to scale, in the order of
              ``levels``. Other names: equally spaced.
            - Numbers, such as the week, or dates: drawn to scale.
        stats: Estimate and error bar, written as the estimate followed by the bar in
            parentheses. A note names the bar. One of ``"mean (ci)"``, ``"mean (se)"``,
            ``"mean (sd)"``, ``"median (q1, q3)"``, ``"median (ci)"``,
            ``"geometric mean (ci)"``, ``"mean"``, ``"median"`` or ``"geometric mean"``.
            The bar is one SE or one SD long. A multiple of it is not possible.
        compare: Reference group, for example ``compare="Placebo"``. The figure then
            shows the comparison of each other group with it at each visit, always with
            a confidence interval. The measure depends on ``stats``:
            - Mean: difference of the means, with an interval from Welch's t test.
            - Median: Hodges-Lehmann estimate of the difference.
            - Geometric mean: ratio of the geometric means.

            A group that shares subjects with the reference, such as a total, is not
            drawn, and a note says so.
        line: If ``True``, connects the points of a group. ``False`` draws only points
            and error bars, for example if the categories are not times.
        offset: If ``True``, the groups stand slightly beside each other, so that their
            error bars can be seen. A note says so. ``False`` draws all groups exactly
            at the visit. Without error bars, they always stand there.
        bars: Direction of the error bars. One of ``"both"`` or ``"up"``: only the upper
            half.
        subjects: If ``True``, also draws the value of each subject as an open symbol,
            with the mean and its error bar beside them. Not available with ``compare``.
        apart: Visits that are not a point in time, such as the last value of each
            subject. They are placed at the right, separated by a line, and not
            connected to the other visits. At least one visit must remain on the axis.
            For example ``apart="End of treatment"``.
        confidence: Confidence level, between 0 and 1. For example, ``confidence=0.90``
            gives 90% intervals. It applies to ``(ci)`` in ``stats`` and to ``compare``.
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
        >>> lab = pd.DataFrame(
        ...     {"id": [1, 1, 2, 2], "week": [0, 4, 0, 4], "result": [5, 7, 6, 9]}
        ... )
        >>> plot = ts.plot.means(lab, "result", time="week", id="id")
        >>> plot.numbers["value"].tolist()
        [5.5, 8.0]
    """
    if time is None:
        raise InputError('means(): name the column with the visit, time="visit".')
    show = replace(read_show(stats), up=one_of(bars, ("both", "up"), "bars") == "up")
    if subjects and compare is not None:
        raise InputError(
            "subjects=: with compare= the figure shows differences between groups, and "
            "a subject has none. Leave out one of them."
        )
    seen, draft = read_visits(
        "means", data, value, time, words, confidence=confidence, apart=apart
    )
    check_visits(seen, "a mean at each")
    ref = None if compare is None else seen.asked.people.group(compare, "compare=")
    groups = seen.groups
    if ref is not None:
        groups = [g for g in groups if not (g.members & ref.members).any()]
        if not groups:
            raise InputError(f"compare=: no group can be compared with {compare!r}.")
        draft.note(not_compared(ref, seen.groups))
    below = lines_below(words.get("numbers_below"), seen.names)
    set_size(draft, words, len(seen.panels), below)
    under = Below(words.get("numbers_below"), seen, draft)
    width = width_of(draft, len(seen.panels), under, legend_texts(seen, draft))
    step, pad = (18.0, 10.0) if subjects else (7.0, 6.0)  # values need more room
    axis = under.axis = TimeAxis(draft, seen, width, step=step, pad=pad)
    if words.get("line_types") is not None and not line:
        raise InputError("line_types=: with line=False there are no lines.")
    chart = _Chart(
        seen, draft, show, axis, groups, ref, words, line, offset or subjects, subjects
    )
    up = ValueAxis(draft, seen, chart.ends())
    plots = draft.page(headings(seen.panels, width))
    for name, ax in zip(seen.panels, plots, strict=True):
        up.draw(ax, name, chart.label)
        axis.draw(ax, seen.time_label)
        chart.draw(ax, name)
        under.draw(ax, name)
    chart.finish()
    alt = f"{chart.label} over {seen.time_label}, {people_text(seen.shown())}"
    if len(seen.groups) > 1:
        alt += ", by group: " + ", ".join(seen.names)
    chart.on_dates()
    return draft.finish(chart.rows, alt, x=("x",))


class _Chart:
    def __init__(
        self, seen: Visits, draft: Draft, show: Show, axis: TimeAxis,
        groups: list[Group], ref: Group | None, words: Mapping[str, Any],
        line: bool, beside: bool, single: bool = False,
    ) -> None:  # fmt: skip
        self.seen, self.draft, self.show, self.axis = seen, draft, show, axis
        self.groups, self.ref, self.line = groups, ref, line
        self.single = single
        """Are the values of the subjects drawn too?"""
        self.look = styled(seen.names, words, places=seen.asked.people.places)
        self.rows: list[dict[str, Any]] = []
        self.methods: dict[str, None] = {}
        self.no_bar = self.cut = self.no_log = self.beyond = 0
        self.points = {
            (panel, g.key, v.label): self._point(panel, g, v)
            for panel in seen.panels
            for g in groups
            for v in axis.seen
        }
        drawn = any(v[0] == v[0] for v in self.points.values())
        check_logarithms(seen, show, draft, drawn)
        self.label = self._label()
        offsets = axis.offsets
        if ref is not None:  # the group that is not drawn needs no place
            axis_groups = [g.key for g in groups]
            offsets = [
                d - float(np.mean([offsets[self._at(k)] for k in axis_groups]))
                for d in offsets
            ]
        hides = show.spread or ref or single  # else nothing can cover another group
        if not beside or not hides:
            offsets = [0.0] * len(offsets)
        self.offset = {g.key: offsets[self._at(g.key)] for g in groups}
        self.aside = self._aside(offsets) if single else 0.0

    def _aside(self, offsets: Sequence[float]) -> float:
        """Half of the way from the values of a group to their mean, on the axis."""
        axis = self.axis
        if axis.log:
            return 0.0
        room = 0.3 * axis.closest
        if len(offsets) > 1:
            room = offsets[1] - offsets[0]
        return min(4.5 * (axis.high - axis.low) / axis.width, room / 4)

    def _at(self, key: str) -> int:
        return [g.key for g in self.seen.groups].index(key)

    # ---- numbers

    def _point(self, panel: str, g: Group, visit: Visit) -> Triple:
        cell = self.seen.cell(panel, g, visit)
        confidence = self.seen.asked.confidence
        if self.ref is None:
            return self.show.of(cell.find(self.show.names, confidence))
        other = self.seen.cell(panel, self.ref, visit)
        nan = float("nan")
        if len(cell.values) < 2 or len(other.values) < 2:
            return nan, nan, nan
        found = _difference(self.show, cell.values, other.values, confidence)
        if found.conf_method:
            self.methods[found.conf_method] = None
        low, high = found.conf_low, found.conf_high
        return tuple(
            nan if v is None else float(v) for v in (found.estimate, low, high)
        )  # type: ignore[return-value]

    def _label(self) -> str:
        confidence = self.seen.asked.confidence
        text = self.show.pattern.label(confidence)
        if self.ref is None:
            return joined_label(self.seen.label, text)
        what = "ratio" if self.show.centre == "geometric mean" else "difference"
        level = f"{confidence * 100:.10g}% CI"
        text = f"{self.show.centre} {what} to {group_name(self.ref)} ({level})"
        return joined_label(self.seen.label, text)

    def ends(self) -> dict[str, list[float]]:
        """Everything that the axis must hold, for each small figure."""
        out: dict[str, list[float]] = {p: [] for p in self.seen.panels}
        for (panel, _, _), three in self.points.items():
            ok = [v for v in three if np.isfinite(v)]
            if self.draft.y.log:
                ok = [v for v in ok if v > 0]
            if self.show.up and len(ok) == 3:
                ok = [ok[0], ok[2]]
            out[panel] += ok
            if self.ref is not None and three[0] == three[0]:
                out[panel].append(self._null)
        if self.single:
            for cell in self.seen.cells.values():
                values = [float(v) for v in cell.values]
                out[cell.panel] += [v for v in values if v > 0 or not self.draft.y.log]
        return out

    @property
    def _null(self) -> float:
        return 1.0 if self.show.centre == "geometric mean" else 0.0

    # ---- drawing

    def draw(self, ax: Any, panel: str) -> None:
        shown = [
            p
            for p in self.points
            if p[0] == panel and self.points[p][0] == self.points[p][0]
        ]
        if not shown:
            put(ax, "No values", 0.5, 0.5, across="axes", up="axes", color=SOFT)
        if self.ref is not None and self._null:
            ax.axhline(self._null, color="#1A1A1A", lw=0.6, zorder=1.4)
        for g in self.groups:
            name = group_name(g)
            look = self.look[name]
            if self.single:
                self._subjects(ax, panel, g, look)
            at, middles = [], []
            for apart in (False, True):
                line = [v for v in self.axis.seen if v.apart is apart]
                xs, ys = self._one_line(ax, panel, g, look, line)
                if self.line and len(xs) > 1 and not apart:
                    ax.plot(
                        xs, ys, color=look.line, ls=look.dash, lw=1.3, zorder=2.4,
                        dash_capstyle="butt",
                    )  # fmt: skip
                at += xs
                middles += ys
            symbol = point_look(look.marker, look.line)
            symbol["markersize"] = 5.6
            for x, y in zip(at, middles, strict=True):
                self.draft.points(ax, name, [x], [y], symbol, self._tip(name, panel, x))
            self.draft.count(name, len(at))

    def _subjects(self, ax: Any, panel: str, g: Group, look: Style) -> None:
        """The values of the subjects, left of their mean."""
        name, people = group_name(g), subject_names(self.seen.asked)
        low, high = sorted(ax.get_ylim())
        for visit in self.axis.seen:
            cell = self.seen.cell(panel, g, visit)
            x = visit.x + self.offset[g.key] - self.aside
            good = cell.values > 0 if self.draft.y.log else np.isfinite(cell.values)
            if not good.all():
                self.draft.note("Not shown: values of 0 or below (log axis).")
            seen = good & (cell.values >= low) & (cell.values <= high)
            self.beyond += int((good & ~seen).sum())
            shown = [float(v) for v in cell.values[seen]]
            symbol = point_look(look.marker, look.line, False)
            symbol |= {"markerfacecolor": "none", "markersize": 4.2, "alpha": 0.8}
            if shown:
                self.draft.points(ax, "values", [x] * len(shown), shown, symbol, name)
                self.draft.count("values", len(shown))
            self.rows += [
                {
                    "panel": panel, "group": name, "time": visit.label, "n": 1,
                    "statistic": "value", "value": float(value), "low": np.nan,
                    "high": np.nan, "x": x,
                    "subject": people[int(s)],
                }
                for s, value in zip(cell.subject[seen], shown, strict=True)
            ]  # fmt: skip

    def _one_line(
        self, ax: Any, panel: str, g: Group, look: Style, visits: list[Visit]
    ) -> tuple[list[float], list[float]]:
        low_end, high_end = sorted(ax.get_ylim())
        xs, ys = [], []
        for visit in visits:
            middle, low, high = self.points[panel, g.key, visit.label]
            if middle != middle:
                continue
            x = visit.x + self.offset[g.key] + self.aside
            if self.draft.y.log and middle <= 0:
                self.draft.note("Not shown: values of 0 or below (log axis).")
                continue
            n = len(self.seen.cell(panel, g, visit).values)
            if low == low:
                start = middle if self.show.up else low
                a, b = max(start, low_end), min(high, high_end)
                if self.draft.y.log and start <= 0:
                    self.no_log += 1
                else:
                    self.cut += int(a > start or b < high)
                if b > a:
                    self._bar(
                        ax, x, a, b, look, a == low and not self.show.up, b == high
                    )
            elif self.show.spread or self.ref is not None:
                self.no_bar += 1
            xs.append(x)
            ys.append(middle)
            what = self.show.centre
            if self.ref is not None:
                what += f" to {group_name(self.ref)}"
            self.rows.append(
                {
                    "panel": panel, "group": group_name(g), "time": visit.label,
                    "n": n, "statistic": what, "value": middle, "low": low,
                    "high": high, "x": x,
                }
            )  # fmt: skip
        return xs, ys

    def _bar(
        self, ax: Any, x: float, low: float, high: float, look: Style, *caps: bool
    ) -> None:
        (bar,) = ax.plot(
            [x, x], [low, high], color=look.line, lw=1.0, zorder=2.6, marker="_",
            markersize=CAP, markeredgewidth=1.0, solid_capstyle="butt",
            markevery=[i for i, cap in enumerate(caps) if cap],
        )  # fmt: skip
        bar.set_gid("bar")
        self.draft.tag(bar, "bars")
        self.draft.count("bars", 2)

    def _tip(self, name: str, panel: str, x: float) -> str:
        row = next(
            r for r in reversed(self.rows)
            if r["group"] == name and r["x"] == x and r["panel"] == panel
        )  # fmt: skip
        places = self.seen.places[panel].centre
        text = f"{name}, {row['time']}: {self.draft.number(row['value'], places)}"
        if row["low"] == row["low"]:
            text += f" ({self.draft.interval(row['low'], row['high'], places)})"
        return f"{text}, n = {row['n']}"

    def on_dates(self) -> None:
        """The date of the visit, and not the place beside it, stands in the numbers."""
        if self.draft.dated["x"]:
            at = {v.label: v.x for v in self.axis.seen}
            for row in self.rows:
                row["x"] = at[row["time"]]

    # ---- legend and notes

    def finish(self) -> None:
        note, seen = self.draft.note, self.seen
        if self.ref is None and self.rows:
            note(self.show.note(seen.asked.confidence))
        for method in self.methods:
            level = f"{seen.asked.confidence * 100:.10g}% CI"
            how = interval(method)
            note(f"Error bars = {level} for the comparison at each visit ({how}).")
        if self.single and self.rows:
            note("Open symbols = individual subjects.")
        if self.beyond:
            what = "1 value" if self.beyond == 1 else f"{self.beyond} values"
            note(f"Not shown: {what} outside the axis range.")
        if self.no_bar:
            what = "1 point has" if self.no_bar == 1 else f"{self.no_bar} points have"
            note(f"{what} no error bar because of too few distinct values.")
        if self.no_log:
            what = "1 error bar" if self.no_log == 1 else f"{self.no_log} error bars"
            note(f"{what} truncated: lower limit of 0 or below on a log axis.")
        if self.cut:
            what = "1 error bar" if self.cut == 1 else f"{self.cut} error bars"
            note(f"{what} truncated at the end of the axis.")
        if not self.draft.tells(seen.names):
            return
        entries = []
        for g in self.groups:
            look = self.look[group_name(g)]
            symbol = point_look(look.marker, look.line) | {"markersize": 5.6}
            if self.line:
                symbol |= {"linestyle": look.dash, "linewidth": 1.3}
            text = legend_text(g)
            entries.append(Entry(text, "line" if self.line else "point", symbol))
        self.draft.legend(entries)


def _difference(show: Show, a: Any, b: Any, confidence: float) -> Answer:
    """The comparison of the tables: ``.compare()`` uses the same functions."""
    from ..stat import numbers, ranks

    if show.centre == "median":
        return ranks.hodges_lehmann(a, b, confidence=confidence)
    if show.centre == "geometric mean":
        return numbers.geometric_mean_ratio(a, b, confidence=confidence)
    return numbers.t_test(a, b, confidence=confidence)
