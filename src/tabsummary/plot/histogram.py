"""The histogram: how the values of each group are spread, with a curve if you like."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._data import Floats
from .._errors import InputError, one_of
from .._groups import many
from . import _dates, _read
from ._cells import Cells, read_cells
from ._colors import styles
from ._own import Source, inside
from ._parts import parts_of
from ._spec import Axis, Mark, Panel, PartNote, Spec, no_values
from ._visits import Cell, Visits, group_name
from .figure import Figure, of_study

CURVES = {
    "normal": "Line = normal curve with the mean and SD of the values.",
    "kernel": "Line = kernel density estimate (normal kernel, Silverman bandwidth).",
}
MOST = 200
"""More bars than this are a mistake."""
HEIGHT = 100.0
"""Of a plot, in points, if the groups stand below each other."""


@of_study
def histogram(
    data: IntoDataFrame | None = None,
    x: str | Sequence[str] | None = None,
    *,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    binwidth: float | str | None = None,
    curve: Literal["normal", "kernel"] | None = None,
    stats: Literal["percent", "n"] = "percent",
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a histogram of a variable of numbers or dates, one plot for each group.

    The plots of the groups stand below each other and have the same bars and axes, so
    a shift can be seen. To change a part, call the method with its name:
    ``.bars(color="gray")``, ``.x_axis(limits=(60, 90))``, ``.layout(columns=3)``.

    Args:
        data: Data frame with one row for each subject. If a subject has several rows,
            choose one with ``where``.
        x: Variable of numbers or dates, for example ``"AGE"``. Missing values are
            excluded, and a note counts them. A list of variables draws a plot for each,
            ``["AGE", "WEIGHT"]``.
        by: Variable with the groups, for example ``"TRT01A"``. Each gets a plot.
        id: Variable that identifies the subject, for example ``"USUBJID"``. It is then
            checked that a subject has one value. Without it, each row counts as one.
        where: Selects rows, for example ``where={"AVISIT": "Week 24"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure once more, for example ``"SEX"``. Its
            values stand side by side.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        binwidth: Width of a bar in the unit of the data. With ``10``, the ages 60 to 69
            are one bar: a value at an edge belongs to the bar at its right. For dates
            ``"month"``, ``"2 weeks"`` or a number of days. Default: a round number that
            fits the spread and the number of values.
        curve: Draws a curve over the bars: ``"normal"`` with the mean and SD of the
            values, or ``"kernel"``, a smooth estimate without an assumption.
        stats: Height of the bars: ``"percent"`` of the subjects of the plot, or
            ``"n"``, the number of subjects.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a plot for all subjects, for example ``"All patients"``.
        labels: Labels for your variables, for example ``{"AGE": "Age (years)"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, a subject has two
            values, or the bars would be too many.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"age": [51, 58, 63, 64, 66, 72]})
        >>> plot = ts.plot.histogram(people, "age", binwidth=10)
        >>> plot.numbers["n"].tolist()
        [2, 3, 1]
    """
    one_of(stats, ("percent", "n"), "stats")
    if curve is not None:
        one_of(curve, tuple(CURVES), "curve")
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "total": total, "labels": labels,
    }  # fmt: skip
    seen, notes = read_cells("histogram", data, x, None, panels, words, on_x=True)
    return _Bars(seen, notes, binwidth, curve, stats).figure()


@dataclass(frozen=True)
class Curve:
    """A density along the axis."""

    x: Floats
    density: Floats
    bandwidth: float | None = None


class _Bars(Cells):
    """The bars of all groups. They have the same edges."""

    def __init__(
        self, seen: Visits, notes: list[str], width: Any, curve: str | None, stats: str
    ) -> None:
        super().__init__(seen, notes, None)
        self.curve, self.stats = curve, stats
        self.look = styles(self.names, places=seen.asked.people.places)
        visit, panels = seen.visits[0], seen.panels
        # A row for each group. With more panels than have room, a row for each panel.
        self.turned = 1 < len(self.names) <= 3 < len(panels)
        self.parts = (
            [seen.cell(p, g, visit) for p in panels for g in seen.groups]
            if self.turned
            else [seen.cell(p, g, visit) for g in seen.groups for p in panels]
        )
        self.dates = seen.asked.data.is_date(seen.value)
        values = [c.values for c in self.parts if len(c.values)]
        self.edges, self.each = (_calendar if self.dates else _edges)(values, width)
        # Months are not equally long.
        self.width = float(np.diff(self.edges).mean())
        self.curves = [curve_of(c.values, curve) for c in self.parts]

    # ---- the figure

    def figure(self) -> Figure:
        seen, several = self.seen, len(self.names) > 1
        tops = [0.0]
        for c, line in zip(self.parts, self.curves, strict=True):
            tops += self._high(c, self._counts(c)).tolist()
            tops += (self._scale(c) * line.density).tolist() if line else []
        x = Axis(
            seen.label, "date" if self.dates else "number", float(self.edges[0]),
            float(self.edges[-1]), exact=True,
            no_log="the bars are equally wide. Make a variable with the logarithm and "
            "draw that.",
        )  # fmt: skip
        share = self.stats == "percent"
        y = Axis(
            "Subjects (%)" if share else "Number of subjects", high=max(tops) or 1.0,
            flat=True, grid=True, percent=share, most=5,
            no_log="bars start at 0, and a log axis has no 0.",
        )  # fmt: skip
        out = [
            Panel(
                self._name(c), tuple(self._marks(c, line)) or (no_values(x, y),), x, y,
                values=c.values, height=HEIGHT if several else 0.0,
                size=f"(n = {len(c.values)})",
            )
            for c, line in zip(self.parts, self.curves, strict=True)
        ]  # fmt: skip
        across = 0
        if several:  # below each other, but no tower
            columns = len(self.names if self.turned else seen.panels)
            across = min(columns if columns > 1 else -(-len(self.names) // 5), 3)
        if self.curve and (none := sum(line is None for line in self.curves)):
            who = f" for {many(none, 'group')} with" if len(self.parts) > 1 else ":"
            self.note(f"No line{who} fewer than 2 distinct values.")
        alt = f"Histogram of {seen.label}, {_read.people_text(seen.shown())}"
        if several:
            alt += ", by group: " + ", ".join(self.names)
        any_ = any(len(c.values) for c in self.parts)
        needs = {"lines": 'a curve needs curve="normal" or curve="kernel" in the call.'}
        spec = Spec(
            "histogram", parts_of("histogram"), tuple(out), groups=tuple(self.names),
            notes=tuple(self.notes), alt=alt, numbers=tuple(self._numbers()),
            statistics=tuple(self._statistics()), data=seen.asked.data, across=across,
            dates=frozenset(["from", "to"] if self.dates else []),
            needs={} if self.curve else needs,
            part_notes=(
                PartNote("bars", f"Each bar = {self.each}." if any_ else ""),
                PartNote("lines", CURVES.get(self.curve or "", "")),
            ),
        )  # fmt: skip
        return Figure._of(spec)._with(_own=self._rows())

    def _rows(self) -> Source:
        """Where ``add_points`` finds the plot of a row."""
        asked = self.seen.asked
        own = {asked.panels: ""} if asked.panels else {}
        return Source(asked.data, None, None, None, inside={
            self._name(c): inside(asked.people, c.group) | dict.fromkeys(own, c.panel)
            for c in self.parts
        })  # fmt: skip

    def _name(self, cell: Cell) -> str:
        group = group_name(cell.group) if len(self.names) > 1 else ""
        return ", ".join(filter(None, [cell.panel, group]))

    def _counts(self, cell: Cell) -> Floats:
        at = np.searchsorted(self.edges, cell.values, "right") - 1
        return np.bincount(at, minlength=len(self.edges) - 1).astype(float)

    def _high(self, cell: Cell, counts: Floats) -> Floats:
        """The height of a bar with so many values."""
        return counts * (100 / max(len(cell.values), 1) if self.stats != "n" else 1)

    def _scale(self, cell: Cell) -> float:
        """From a density to the height of the bars."""
        return self.width * (len(cell.values) if self.stats == "n" else 100)

    def _marks(self, cell: Cell, line: Curve | None) -> list[Mark]:
        g, counts = group_name(cell.group), self._counts(cell)
        some = np.flatnonzero(counts)
        if not len(some):
            return []
        look, high = self.look[g], self._high(cell, counts)
        who = f"{name}, " if (name := self._name(cell)) else ""
        tips = [
            f"{who}{self._place(i)} to below {self._place(i + 1)}: {counts[i]:.0f} of "
            f"{len(cell.values)}" for i in some
        ]  # fmt: skip
        out = [
            Mark("bars", "bars", self.edges[some], np.zeros(len(some)),
                 self.edges[some + 1], high[some], g,
                 {"color": look.fill, "hatch": look.hatch}, texts=tips)
        ]  # fmt: skip
        if line:
            out.append(
                Mark("lines", "line", line.x, self._scale(cell) * line.density, group=g,
                     own={"linewidth": 1.2}, tip=CURVES[self.curve or ""])
            )  # fmt: skip
        return out

    def _place(self, i: Any) -> str:
        at = float(self.edges[i])
        return _dates.text_of(at) if self.dates else f"{at:.10g}"

    # ---- numbers

    def _numbers(self) -> list[dict[str, Any]]:
        out = []
        for c in self.parts:
            size, counts = len(c.values), self._counts(c)
            for a, b, n in zip(self.edges, self.edges[1:], counts, strict=False):
                out.append(
                    {**self._where(c), "from": float(a), "to": float(b), "n": int(n),
                     "N": size, "percent": 100 * n / size if size else float("nan")}
                )  # fmt: skip
        return out

    def _statistics(self) -> list[dict[str, Any]]:
        out = super()._statistics()
        if self.dates:  # a mean of days is no date
            out = [row for row in out if row["statistic"] in ("n", "missing")]
        for c, line in zip(self.parts, self.curves, strict=True):
            if line and line.bandwidth:
                out.append(
                    {**self._where(c), "statistic": "bandwidth",
                     "value": line.bandwidth, "text": f"{line.bandwidth:.4g}",
                     "versus": None, "method": "Silverman, normal kernel"}
                )  # fmt: skip
        return out


# ---- the edges of the bars


def _calendar(cells: Sequence[Floats], said: Any) -> tuple[Floats, str]:
    """The starts of months, weeks or days, and what one bar is, for the note."""
    if not cells:
        return np.array([0.0, 1.0]), ""
    values = np.concatenate(cells)
    low, high = float(values.min()), float(values.max())
    if said is None:
        step: _dates.Step | None = _dates.good_step(low, high, 32)
    elif isinstance(said, int) and not isinstance(said, bool):
        step = (said, "day") if said > 0 else None
    else:
        step = _dates.step_of(said)
    if step is None:
        raise InputError(
            'binwidth=: for dates write "day", "week", "month", "3 months", "year" or '
            f"a number of days, not {said!r}."
        )
    if (count := (high - low) / _dates.length(step)) > MOST:
        raise InputError(f"binwidth={said!r}: that makes {count:.0f} bars.")
    text = _dates.step_text(step) + ", from Monday" * (step[1] == "week")
    return _dates.edges(step, low, high), text


def _edges(cells: Sequence[Floats], said: Any) -> tuple[Floats, str]:
    """The ends of all bars. The last one lies above the largest value."""
    if said is not None and (
        isinstance(said, bool)
        or not isinstance(said, int | float)
        or not 0 < said < 1e300
    ):
        raise InputError(
            f"binwidth=: write how wide a bar is, such as 5, not {said!r}."
        )
    if not cells:
        return np.array([0.0, float(said or 1)]), ""
    values = np.concatenate(cells)
    low, high = float(values.min()), float(values.max())
    whole = bool((values == np.round(values)).all())
    step = float(said) if said else good_width(values, len(values) / len(cells), whole)
    if (high - low) / step > MOST:
        raise InputError(
            f"binwidth={said:g}: that makes {(high - low) / step:.0f} bars. The values "
            f"go from {low:g} to {high:g}."
        )
    # A bar for each whole number stands around it.
    shift = 0.5 if whole and step == 1 else 0.0
    first = np.floor(round((low + shift) / step, 9))
    count = int(np.floor(round((high + shift) / step, 9)) - first) + 1
    text = "one integer value" if shift else (
        f"an interval of width {step:.10g}, including the left end and excluding the "
        "right end"
    )  # fmt: skip
    return (first + np.arange(count + 1)) * step - shift, text


def good_width(values: Floats, size: float, whole: bool) -> float:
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


# ---- the curves


def curve_of(values: Floats, kind: str | None) -> Curve | None:
    """Points of the density, from the smallest to the largest value."""
    if kind is None or len(np.unique(values)) < 2:
        return None
    sd = float(np.std(values, ddof=1))
    at = np.linspace(values.min(), values.max(), 301)
    if kind == "normal":
        return Curve(at, _normal(at, float(values.mean()), sd))
    a, b = np.percentile(values, [25, 75])  # as R does in bw.nrd0()
    spread = min(sd, float(b - a) / 1.34) or sd
    wide = 0.9 * spread * len(values) ** -0.2
    # ponytail: 301 x n numbers at once; in parts, if somebody has millions of rows.
    return Curve(at, _normal(at[:, None], values[None, :], wide).mean(axis=1), wide)


def _normal(x: Any, mean: Any, sd: float) -> Floats:
    out: Floats = np.exp(-0.5 * ((x - mean) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))
    return out
