"""Two numbers against each other, with a line and the correlation."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Codes, Floats
from .._errors import InputError, one_of
from ..stat._answer import Answer
from . import _points, _read
from ._base import Draft, Entry, Figure, figure
from ._legend_numbers import beside_names, counts, estimates

LINES = ("straight", "smooth")
METHODS = {"pearson": "Pearson", "spearman": "Spearman", "kendall": "Kendall"}
SPAN = 0.75
FEWEST = 3
"""A line needs so many points."""


@dataclass(frozen=True)
class Fit:
    """A line through the points of one group."""

    x: Floats
    y: Floats
    low: Floats | None = None
    high: Floats | None = None
    slope: tuple[float, float, float] = (np.nan, np.nan, np.nan)


@figure("total", "pool", "numbers_below", "per_page", also=("line_types", "symbols"))
def scatter(
    data: IntoDataFrame | None = None,
    x: str | None = None,
    y: str | None = None,
    *,
    line: bool | str = False,
    bands: bool | None = None,
    correlation: Literal["pearson", "spearman", "kendall"] | bool = "pearson",
    confidence: float = 0.95,
    legend_numbers: bool | str | Sequence[str] | Mapping[str, str] = True,
    **words: Any,
) -> Figure:
    """Draw a scatter plot of two columns of numbers or dates, with their correlation.

    If both labels end with the same unit, such as "Scale A (kg)" and "Scale B (kg)",
    the axes share their limits, and a thin line marks equal values. On a log axis, the
    regression line and the correlation use the logarithms.

    Args:
        data: Data frame. Each row is a point, usually a subject.
        x: Column of numbers or dates on the horizontal axis, usually the explanatory
            variable. Dates give a calendar axis.
        y: Column of numbers or dates on the vertical axis, usually the outcome. Rows
            without ``x`` or ``y`` are excluded, and a note counts them.
        line: Line through the points of each group. Requires at least 3 points.
            ``True`` or ``"straight"``: least squares regression line. ``"smooth"``:
            LOESS curve. ``False``: no line.
        bands: A straight line has a confidence band. ``False`` removes it. Other
            lines have none.
        correlation: Correlation coefficient, shown in a note, in the legend or above
            each panel. One of ``"pearson"``, ``True``, ``"spearman"``, ``"kendall"`` or
            ``False``.
        confidence: Confidence level, between 0 and 1. For example, ``confidence=0.90``
            gives 90% intervals. It applies to the band, the slope and the correlation.
        legend_numbers: Results in the legend, beside the name of each group.
            - ``True``: all available results.
            - ``["n", "r"]``: a list, or a single name. ``"n"`` is the number of points,
              ``"r"`` the correlation, ``"slope"`` the slope of the line.
            - ``"{r:.2f} ({low:.2f}, {high:.2f})"``: a Python format.
            - A dictionary with your own headings. Each value is a name or a format.
            - ``False``: names only.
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
        >>> body = pd.DataFrame(
        ...     {"HEIGHT": [160, 170, 180, 190], "WEIGHT": [55, 70, 72, 90]}
        ... )
        >>> plot = ts.plot.scatter(body, "HEIGHT", "WEIGHT", line=True)
        >>> print(plot.notes[0])
        Pearson correlation: 0.96 (95% CI −0.13, 1.00), p = 0.037, n = 4.
    """
    data, x, y = _points.split_two(data, x, y)
    asked = _read.question("scatter", data, words)
    x = _read.column(asked, x, 'x, such as "age".')
    y = _read.column(asked, y, 'y, such as "weight".')
    line = "straight" if line is True else line
    if line is not False:
        one_of(line, LINES, "line")
    elif words.get("line_types") is not None:
        raise InputError("line_types=: there is no line. Add line=True.")
    if bands and line != "straight":
        raise InputError('bands=True needs line="straight".')
    correlation = "pearson" if correlation is True else correlation
    if correlation is not False:
        one_of(correlation, METHODS, "correlation")
    draft = Draft("scatter", words, asked.data, notes=asked.people.notes)
    names, group = _points.single_groups(asked)
    panels, panel = _points.row_panels(asked, words.get("panels"), draft)
    at = draft.column("x", asked.data, x, "x")
    up = draft.column("y", asked.data, y, "y")
    use = (asked.rows.subject >= 0) & (group >= 0) & (panel >= 0)
    label_x, label_y = asked.data.label(x), asked.data.label(y)
    gone = {
        f"with missing {_read.in_text(name)}": np.isnan(v)
        for name, v in ((label_x, at), (label_y, up))
    }
    _points.say_missing(asked, draft, use, gone)
    shown = np.flatnonzero(use & ~np.isnan(at) & ~np.isnan(up))
    _points.check_log(draft, "x", at[shown])
    _points.check_log(draft, "y", up[shown])
    chart = _Chart(
        asked, draft, shown, at, up, names, group, panels, panel, words, confidence
    )
    chart.line, chart.method = line or None, correlation or None
    chart.beside, chart.bands = legend_numbers, bands is not False
    chart.equal = _points.one_scale(draft, label_x, label_y, at[shown], up[shown])
    chart.legend()
    if words.get("size") is None and chart.equal:
        width, height = _points.square_size(draft, len(panels))
        draft.size = max(width, min(chart.need, 7.2)), height
        draft.grows = True
    elif words.get("size") is None:
        one, down = len(panels) == 1, draft.grid(len(panels))[1]
        width = min(max(5.6, chart.need), 7.2) if one else 7.2
        draft.size = width, 4.0 if one else 0.4 + down * 2.4
        draft.grows = True
    chart.draw(label_x, label_y)
    alt = f"{label_y} against {label_x}, {len(shown)} points"
    along_y = ("y", *chart.along) if line else ("y",)
    return draft.finish(chart.rows, alt, x=("x",), y=along_y)


@dataclass
class _Chart:
    asked: Ask
    draft: Draft
    shown: Codes
    """The rows of the points."""
    x: Floats
    y: Floats
    names: list[str]
    group: Codes
    panels: list[str]
    panel: Codes
    words: Mapping[str, Any]
    confidence: float
    line: str | None = None
    method: str | None = None
    bands: bool = True
    beside: Any = True
    """``legend_numbers=``."""
    need: float = 0.0
    equal: bool = False
    """Have both axes the same unit and the same limits?"""

    def __post_init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        many, alone = len(self.shown), len(self.names) == 1
        self.styles = _points.group_looks(self.asked, self.names, self.words)
        self.looks = [
            _points.cloud_look(self.styles[n], many, alone) for n in self.names
        ]
        self.level = f"{100 * self.confidence:g}% CI"
        self.few: list[str] = []

    # ---- the numbers

    def _seen(self, rows: Codes) -> tuple[Floats, Floats]:
        """The values as the axes show them: logarithms on a log axis."""
        x, y = self.x[rows], self.y[rows]
        return (
            np.log10(x) if self.draft.x.log else x,
            np.log10(y) if self.draft.y.log else y,
        )

    def _related(self, rows: Codes) -> tuple[str, Answer | None]:
        """The correlation with its interval as text, and all its numbers."""
        from ..stat.numbers import correlation

        assert self.method is not None
        x, y = self._seen(rows)
        if len(rows) < FEWEST or np.ptp(x) == 0 or np.ptp(y) == 0:
            return "NE", None
        answer = correlation(x, y, self.method, confidence=self.confidence)
        text = _points.with_interval(
            self.draft, answer.estimate, answer.conf_low, answer.conf_high, 2
        )
        return text, answer

    def _fit(self, rows: Codes, at: Floats | None = None) -> Fit | None:
        """The line through these points. ``at``: places as the axis shows them."""
        from ..stat.linear import linear
        from ..stat.relation import smooth

        x, y = self._seen(rows)
        if len(x) < FEWEST or np.ptp(x) == 0:
            return None
        if at is None:
            at = np.linspace(x.min(), x.max(), 101)
        if self.line == "smooth":
            _, up = smooth(x, y, at, span=SPAN)
            return None if np.isnan(up).any() else Fit(at, up)
        fit = linear(y, {"x": x}, confidence=self.confidence)
        found = fit.predict({"x": at})
        up, low, high = (
            np.array([getattr(r, k) for r in found], np.float64)
            for k in ("estimate", "conf_low", "conf_high")
        )
        slope = next(r for r in fit.estimates if r.measure == "slope")
        three = [slope.estimate, slope.conf_low, slope.conf_high]
        a, b, c = (np.nan if v is None else float(v) for v in three)
        return Fit(at, up, low, high, (a, b, c))

    # ---- the drawing

    def draw(self, label_x: str, label_y: str) -> None:
        across, down = self.draft.grid(len(self.panels))
        room = 0.72 * 72 * self.draft.size[0] / across
        high = 0.75 * 72 * self.draft.size[1] / down
        heads = [self._heading(i, 1.1 * room) for i in range(len(self.panels))]
        axes = self.draft.page(heads)
        ends = {"x": self.x[self.shown], "y": self.y[self.shown]}
        if self.equal:
            ends = dict.fromkeys(ends, np.concatenate([*ends.values()]))
            self.draft.note("Thin line = line of identity (both values equal).")
        beyond = covered = 0
        for i, ax in enumerate(axes):
            for which, text, along in (("x", label_x, room), ("y", label_y, high)):
                label = _points.broken(text, along)
                most = 8 if across == 1 else 5
                _points.set_axis(self.draft, ax, which, ends[which], label, most)
            if self.equal:
                ax.set_box_aspect(1)
                _points.diagonal(ax)
            rows = self.shown[self.panel[self.shown] == i]
            beyond += self._cloud(ax, i, rows)
            covered += len(rows) - len(
                np.unique(np.column_stack([self.x[rows], self.y[rows]]), axis=0)
            )
        self.draft.note(_points.beyond_text(beyond))
        self.draft.note(_points.covered_text(covered))
        self._say()
        found = self._marks(axes)
        self.draft.legend([m.entry for m in found], "Marks")

    def _heading(self, i: int, room: float) -> str:
        name = _points.broken(self.panels[i], room)
        if self.panels == [""] or self.method is None:
            return name
        rows = self.shown[self.panel[self.shown] == i]
        text = self._related(rows)[0].split(" ")[0]
        return f"{name}\nr = {text}, n = {len(rows)}"

    def _cloud(self, ax: Any, panel: int, rows: Codes) -> int:
        who = [*_read.subject_names(self.asked), ""]
        subject = self.asked.rows.subject
        at = self.draft.plain_place
        tips = [
            f"{who[subject[r]]}: {at('x', self.x[r])}, {at('y', self.y[r])}"
            for r in rows
        ]
        beyond = _points.draw_cloud(
            self.draft, ax, "points", self.x[rows], self.y[rows], self.group[rows],
            self.looks, tips, len(self.shown),
        )  # fmt: skip
        height = {int(r): dict.fromkeys(self.along) for r in rows}
        if self.line is not None:
            for g, name in enumerate(self.names):
                own = rows[self.group[rows] == g]
                self._draw_line(ax, panel, name, own, height)
        self.rows += [
            {
                "panel": self.panels[panel], "group": self.names[self.group[r]],
                "subject": who[subject[r]], "x": self.x[r], "y": self.y[r],
                **(height[int(r)] if self.line is not None else {}),
            }
            for r in rows
        ]  # fmt: skip
        return beyond

    @property
    def along(self) -> tuple[str, ...]:
        """The columns of the numbers for a line."""
        return ("line", "low", "high") if self.bands else ("line",)

    def _draw_line(
        self, ax: Any, panel: int, name: str, rows: Codes, height: dict[int, Any]
    ) -> None:
        fit = self._fit(rows)
        if fit is None:
            if len(rows):
                where = self.panels[panel]
                self.few.append(f"{name} ({where})" if where else name)
            return
        style, log = self.styles[name], self.draft.y.log
        places = 10**fit.x if self.draft.x.log else fit.x

        def back(v: Any) -> Any:
            return 10**v if log else v

        if self.bands and fit.low is not None and fit.high is not None:
            ax.fill_between(
                places, back(fit.low), back(fit.high), color=style.line, alpha=0.14,
                lw=0, zorder=1.8,
            )  # fmt: skip
        ax.plot(places, back(fit.y), color=style.line, ls=style.dash, zorder=3.5)
        here = self._fit(rows, self._seen(rows)[0])
        assert here is not None
        for i, r in enumerate(rows):
            three = {
                "line": back(here.y[i]),
                "low": None if here.low is None else back(here.low[i]),
                "high": None if here.high is None else back(here.high[i]),
            }
            height[int(r)] = {k: three[k] for k in self.along}

    # ---- notes, marks and legend

    def _say(self) -> None:
        draft, many = self.draft, len(self.shown)
        alone = len(self.names) == 1 and len(self.panels) == 1
        if self.method is not None and many:
            if alone:
                text, answer = self._related(self.shown)
                p = None if answer is None else answer.p_value
                p_said = "" if p is None or p != p else f", {_points.p_text(draft, p)}"
                text = text.replace("(", f"({self.level} ")
                draft.note(
                    f"{METHODS[self.method]} correlation: {text}{p_said}, n = {many}."
                )
            else:
                sign = "tau-b" if self.method == "kendall" else "correlation"
                draft.note(f"r = {METHODS[self.method]} {sign}.")
        if self.line == "straight":
            text = "Line = least-squares regression"
            text += f" with {self.level} for the mean" if self.bands else ""
            fit = self._fit(self.shown) if alone else None
            if fit is not None:
                slope = self._slope(fit, _points.digits(fit.slope[0]))
                text += (
                    f"; slope{self._per_day} {slope.replace('(', f'({self.level} ')}"
                )
            draft.note(text + ".")
        elif self.line == "smooth":
            draft.note(f"Line = LOESS, span {draft.number(SPAN, 2)}.")
        self._say_limits()

    def _say_limits(self) -> None:
        """What the reader of the line and the correlation must know."""
        draft, subject = self.draft, self.asked.rows.subject[self.shown]
        used = ["line"] if self.line else []
        used += ["correlation"] if self.method == "pearson" else []
        logs = " and ".join(w for w in "xy" if getattr(draft, w).log)
        if logs and used:
            draft.note(f"Based on the logarithms of {logs}: {' and '.join(used)}.")
        if self.few:
            draft.note(f"No line because of too few points: {', '.join(self.few)}.")
        if (self.method or self.line) and len(np.unique(subject)) < len(subject):
            draft.note(
                "Some subjects have more than one point. Confidence intervals and "
                "p-values treat all points as independent."
            )

    @property
    def _per_day(self) -> str:
        """What a slope means if an axis holds dates."""
        x, y = self.draft.dated["x"], self.draft.dated["y"]
        if x == y:
            return ""
        return " per day" if x else " in days"

    def _slope(self, fit: Fit, places: int) -> str:
        return _points.with_interval(self.draft, *fit.slope, places)

    def _marks(self, axes: list[Any]) -> list[Any]:
        said = self.words.get("marks")
        if said is None:
            return []
        subject = self.asked.rows.subject[self.shown]
        _points.one_point_each(subject, "marks=")
        points = {
            int(s): (axes[self.panel[r]], float(self.x[r]), float(self.y[r]))
            for s, r in zip(subject, self.shown, strict=True)
        }
        return _points.draw_marks(self.asked, self.draft, said, points)

    def legend(self) -> None:
        if not self.draft.tells(self.names) or self.names == self.panels:
            _points.no_table(self.beside)
            return
        one = len(self.panels) == 1
        own = [self.shown[self.group[self.shown] == i] for i in range(len(self.names))]
        fits = [self._fit(rows) if self.line == "straight" else None for rows in own]
        places = _points.digits(*(abs(f.slope[0]) for f in fits if f is not None))
        many = _points.how_many(
            self.asked, self.group, self.shown, len(self.names), len(self.panels)
        )
        known = {"n": [counts("n", many)]}
        needs = {} if one else dict.fromkeys(("r", "slope"), "one plot, not panels=")
        if one and self.method:
            texts, answers = zip(*map(self._related, own), strict=True)
            found = [
                None if a is None else (a.estimate, a.conf_low, a.conf_high)
                for a in answers
            ]
            known["r"] = [estimates("r", f"r ({self.level})", texts, found, 2)]
        elif one:
            needs["r"] = "correlation="
        if one and self.line == "straight":
            slopes = ["NE" if f is None else self._slope(f, places) for f in fits]
            found = [None if f is None else f.slope for f in fits]
            head = f"Slope{self._per_day} ({self.level})"
            known["slope"] = [estimates("slope", head, slopes, found, places)]
        elif one:
            needs["slope"] = "line=True"
        heads, cells = beside_names(self.draft, self.beside, known, needs)
        entries = []
        for name, look, beside in zip(self.names, self.looks, cells, strict=True):
            kind = "point"
            if self.line is not None:
                kind, look = "line", {**look, "linestyle": self.styles[name].dash}
            entries.append(Entry(name, kind, look, beside))
        label = _points.by_label(self.asked)
        self.need = _points.small_table(self.draft, entries, heads, label)
