"""Means of each group over time: what the figure of concentrations still draws with."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from .._groups import Group
from .._words import interval
from ..stat._answer import Answer
from ._base import Draft, Entry, point_look, put
from ._colors import SOFT, Style, styled
from ._read import subject_names
from ._visits import (
    Show,
    TimeAxis,
    Visit,
    Visits,
    check_logarithms,
    group_name,
    joined_label,
    legend_text,
)  # fmt: skip

Triple = tuple[float, float, float]
CAP = 5.0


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
