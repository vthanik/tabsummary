"""Do the values follow a normal distribution? Each against what that would give."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Codes, Floats
from ..stat._input import confidence_level
from . import _points, _read
from ._base import Draft
from ._colors import styles
from ._layout import EVERYBODY
from ._parts import parts_of
from ._spec import Axis, Entry, Mark, Panel, PartNote, Results, Spec, no_values
from .figure import Figure, of_study
from .scatter import LOOKS, larger_symbols, most_at_one_place, symbols

if TYPE_CHECKING:
    from ..stat.relation import NormalPlot


@of_study
def qq(
    data: IntoDataFrame | None = None,
    y: str | Sequence[str] | None = None,
    *,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    log: bool = False,
    confidence: float = 0.95,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a normal quantile-quantile plot of a numeric variable.

    If the values follow a normal distribution, the points lie close to the line. A bend
    at one end indicates a long tail. Each group has its own line, from its mean and SD.
    To change a part, call the method with its name: ``.bands()`` adds a confidence
    band, ``.add_stats("n", "mean", "sd")`` prints the numbers behind the line.

    Args:
        data: Data frame with one row for each value.
        y: Numeric variable, often a change or the residuals of a model. The horizontal
            axis shows the expected value of a normal distribution, in SDs from the
            mean. A list of variables draws a plot for each.
        by: Variable with the groups, for example ``"TRT01A"``. Each has its color, its
            symbol and its line.
        id: Variable that identifies the subject.
        where: Selects rows, for example ``where={"AVISIT": "Week 8"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        log: If ``True``, uses the logarithms, to check for a log-normal distribution.
            ``.y_axis(scale="log")`` changes only the axis.
        confidence: Confidence level of the band, between 0 and 1.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels.
        labels: Labels for your variables, for example ``{"CHG": "Change (mmHg)"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or the variable holds
            text.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> plot = ts.plot.qq(pd.DataFrame({"change": [3, 1, 2]}), "change")
        >>> [round(v, 2) for v in plot.numbers["expected"]]
        [-0.87, 0.0, 0.87]
    """
    level = confidence_level(confidence)
    data, y = _read.split_first(data, y)
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels,
    }  # fmt: skip
    asked = _read.question("qq", data, words)
    y = _read.column(asked, y, 'y, such as "weight".')
    return Figure._of(_Values(asked, y, panels, bool(log), level).spec())


@dataclass(frozen=True)
class _Cloud:
    """The values of one group in one panel, from low to high."""

    panel: str
    group: str
    rows: Codes
    plot: NormalPlot
    """Of the logarithms, if they were asked for."""


class _Values:
    """The values that can be drawn, and what is known about them."""

    def __init__(
        self, asked: Ask, column: str, panels: Any, log: bool, level: float
    ) -> None:
        from ..stat.relation import normal_plot

        self.asked, self.log, self.level = asked, log, level
        self.draft = Draft(asked.people.notes)
        self.label = asked.data.label(column)
        self.y = asked.data.finite(column, "y")
        self.names, group = _points.single_groups(asked)
        if not asked.people.by:
            self.names = [EVERYBODY]
        self.panels, panel = _points.row_panels(asked, panels, self.draft)
        self.look = styles(self.names, places=asked.people.places)
        use = (asked.rows.subject >= 0) & (group >= 0) & (panel >= 0)
        name = _read.in_text(self.label)
        lost = {f"with missing {name}": np.isnan(self.y)}
        if log:
            lost[f"with {name} of 0 or less"] = self.y <= 0
        _points.say_missing(asked, self.draft, use, lost)
        self.shown = np.flatnonzero(use & ~np.logical_or.reduce([*lost.values()]))
        self.clouds = []
        for p, panel_name in enumerate(self.panels):
            for g, group_name in enumerate(self.names):
                here = (panel[self.shown] == p) & (group[self.shown] == g)
                rows = self.shown[here]
                rows = rows[np.argsort(self.y[rows], kind="stable")]
                values = np.log10(self.y[rows]) if log else self.y[rows]
                plot = normal_plot(values, level)
                self.clouds.append(_Cloud(panel_name, group_name, rows, plot))

    def back(self, values: Floats) -> Floats:
        """From the logarithms to the values of the axis."""
        return np.asarray(10**values if self.log else values, float)

    @property
    def alone(self) -> bool:
        """Is there one group? Then its number stands in a note or in the headings."""
        return self.names == [EVERYBODY]

    # ---- the figure

    def spec(self) -> Spec:
        most = most_at_one_place(
            [(c.plot.expected, self.y[c.rows]) for c in self.clouds]
        )
        x, y = self._axes()
        panels = []
        for name in self.panels:
            here = [c for c in self.clouds if c.panel == name and len(c.rows)]
            marks = [m for c in here for m in self._line(c)]
            marks += symbols(
                [(c.group, self.look[c.group], c.plot.expected, self.y[c.rows],
                  self._tip(c)) for c in here],
                len(self.shown), most,
            )  # fmt: skip
            size = f"(n = {sum(len(c.rows) for c in here)})"
            size = size if name and self.alone else ""
            all_marks = tuple(marks) if here else (no_values(x, y),)
            high = 0.0 if name else 225.0
            panels.append(Panel(name, all_marks, x, y, size=size, height=high))
        self._say()
        n = len(self.shown)
        title = _points.by_label(self.asked)
        of = "the base 10 logarithms" if self.log else "the values"
        return Spec(
            "qq", parts_of("qq"), tuple(panels), groups=tuple(self.names),
            entries=tuple(self._entry(g) for g in self.names),
            results=self._results(), notes=tuple(self.draft.notes),
            alt=f"Normal QQ plot of {self.label}, {n} value{'s' * (n != 1)}",
            numbers=self._numbers(), statistics=self._statistics(),
            data=self.asked.data,
            part_notes=(
                *([PartNote("points", f"n = {n}.")]
                  if self.alone and self.panels == [""] else []),
                PartNote("fit_lines", "Line = normal distribution with the mean and SD "
                         f"of {of}."),
                PartNote("bands", f"Band = {100 * self.level:.10g}% pointwise limits "
                         "of a normal distribution."),
                *larger_symbols(most),
            ),
            legend_title="" if title == " and ".join(self.asked.people.by) else title,
            wide=4.8 if len(self.panels) == 1 else 0.0,
        )  # fmt: skip

    def _axes(self) -> tuple[Axis, Axis]:
        """From the lowest to the highest value, with room for the lines and bands.

        They get no more room than a quarter of the axis on either side.
        """
        none = "quantiles can be 0 or below, which has no logarithm."
        x = Axis("Normal quantile", low=-1.0, grid=True, no_log=none)
        y = Axis(self.label, low=float(self.log), high=1.0 + 9 * self.log,
                 log=self.log, grid=True)  # fmt: skip
        if not len(self.shown):
            return x, y
        far = max(float(np.abs(c.plot.expected).max()) for c in self.clouds
                  if len(c.rows))  # fmt: skip
        x = Axis(x.label, low=-far or -1.0, high=far or 1.0, grid=True, no_log=none)
        values = self.y[self.shown]
        above = values[values > 0]
        ends = np.log10(values) if self.log else values
        room = np.ptp(ends) / 4
        low, high = ends.min() - room, ends.max() + room
        reach: dict[str, float | tuple[float, float]] = {}
        for part in ("fit_lines", "bands"):
            seen = [v for c in self.clouds for v in self._places(c, part)]
            some = np.array([v for v in seen if np.isfinite(v)])
            if len(some):
                both = self.back(np.clip([some.min(), some.max()], low, high))
                reach[part] = float(both[0]), float(both[1])
        return x, Axis(
            y.label, low=float(values.min()), high=float(values.max()), log=self.log,
            least=float(above.min()) if len(above) else 0.0, grid=True, reach=reach,
        )  # fmt: skip

    @staticmethod
    def _places(c: _Cloud, part: str) -> Floats:
        plot = c.plot
        if part == "bands":
            return np.concatenate([plot.low, plot.high])
        return np.asarray(plot.line(plot.expected), float)

    def _entry(self, group: str) -> Entry:
        look = self.look[group]
        own = {"color": look.line, "marker": look.marker, "markersize": LOOKS[0][1],
               "linestyle": "solid"}  # fmt: skip
        return Entry(group, "fit_lines", group, own, sign="points")

    def _line(self, c: _Cloud) -> list[Mark]:
        """The line, straight or as a curve if only the axis has logarithms."""
        plot = c.plot
        own = {"color": self.look[c.group].line, "linestyle": "solid"}
        if len(c.rows) < 2:
            return []
        at = np.linspace(plot.expected[0], plot.expected[-1], 101)
        return [
            Mark("bands", "area", plot.expected, self.back(plot.low),
                 y2=self.back(plot.high), group=c.group, own=own),
            Mark("fit_lines", "line", at, self.back(plot.line(at)), group=c.group,
                 own=own),
        ]  # fmt: skip

    def _tip(self, c: _Cloud) -> Callable[[int, int], str]:
        who = _read.subject_names(self.asked) if self.asked.people.id else []

        def tip(i: int, _n: int) -> str:
            row = c.rows[i]
            text = f"{self.y[row]:.10g}"
            return f"{who[self.asked.rows.subject[row]]}: {text}" if who else text

        return tip

    # ---- texts and numbers

    def _say(self) -> None:
        single = [
            f"{c.group} ({c.panel})" if c.panel and not self.alone else
            c.panel or c.group
            for c in self.clouds if len(c.rows) == 1
        ]  # fmt: skip
        if single:
            who = "" if single == [EVERYBODY] else f" for {', '.join(single)}"
            self.draft.note(f"No line can be calculated{who}: only 1 value.")
        subject = self.asked.rows.subject
        if any(len(np.unique(subject[c.rows])) < len(c.rows) for c in self.clouds):
            self.draft.note("Some subjects have more than one value.")

    def _texts(self, c: _Cloud) -> dict[str, str]:
        def number(value: float) -> str:
            if not np.isfinite(value):
                return "NE"
            digits = _points.digits(c.plot.mean, c.plot.sd)
            return self.draft.number(value, digits)

        return {
            "n": str(len(c.rows)), "mean": number(c.plot.mean), "sd": number(c.plot.sd)
        }  # fmt: skip

    def _results(self) -> Results:
        of = " of the logarithms" if self.log else ""
        alone = len(self.panels) == 1
        return Results(
            {"n": "n", "mean": f"Mean{of}", "sd": f"SD{of}"},
            {(c.panel, c.group): self._texts(c) for c in self.clouds
             if len(c.rows) or alone},
            () if self.alone or not len(self.shown) else ("n",),
        )  # fmt: skip

    def _statistics(self) -> list[dict[str, Any]]:
        """The rows of ``.results``, not rounded."""
        out = []
        for c in self.clouds:
            found = {"n": len(c.rows), "mean": c.plot.mean, "sd": c.plot.sd}
            how = "Base 10 logarithms" if self.log else None
            out += [
                {"panel": c.panel, "group": c.group, "statistic": k,
                 "value": float(v) if np.isfinite(v) else None,
                 "text": self._texts(c)[k], "versus": None,
                 "method": None if k == "n" else how}
                for k, v in found.items()
            ]  # fmt: skip
        return out

    def _numbers(self) -> list[dict[str, Any]]:
        """A row for each value, from low to high in each group."""
        who = _read.subject_names(self.asked) if self.asked.people.id else []
        out = []
        for c in self.clouds:
            line, low, high = (
                self.back(v)
                for v in (c.plot.line(c.plot.expected), c.plot.low, c.plot.high)
            )
            out += [
                {
                    "panel": c.panel, "group": c.group,
                    **({"subject": who[self.asked.rows.subject[r]]} if who else {}),
                    "expected": float(c.plot.expected[i]), "value": float(self.y[r]),
                    "line": float(line[i]), "conf_low": float(low[i]),
                    "conf_high": float(high[i]),
                }
                for i, r in enumerate(c.rows.tolist())
            ]  # fmt: skip
        return out
