"""Each two of several variables against each other, as a matrix of plots."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._data import Floats
from .._errors import InputError, one_of
from . import _axes, _points, _read
from ._base import Draft
from ._colors import styles
from ._decimals import p_printed
from ._layout import EVERYBODY
from ._parts import parts_of
from ._spec import Axis, Entry, Mark, Panel, PartNote, Results, Spec, no_values
from ._times import NE
from .figure import Figure, of_study
from .histogram import _edges
from .scatter import FEWEST, LOOKS, METHODS, _Scatter, most_at_one_place, symbols

MOST = 8
"""More variables than this have no room on a page."""
BARS = 12
"""About so many bars has a small histogram."""


@of_study
def pairs(
    data: IntoDataFrame | None = None,
    columns: Sequence[str] | Mapping[str, str] | None = None,
    *,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    pages: str | Sequence[str] | None = None,
    correlation: Literal["pearson", "spearman", "kendall"] = "pearson",
    log: bool | Sequence[str] = False,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw each two of several variables against each other, as a matrix of plots.

    Each variable of the data has a row and a column of plots. Where they meet, a
    histogram shows its values. Below stand the scatter plots, above the correlations.
    To change a part, call the method with its name: ``.points(markersize=2)``,
    ``.bars(visible=False)``, ``.add_stats("r", "p-value")``.

    Args:
        data: Data frame with one row for each subject and one variable for each
            measurement.
        columns: Three to eight variables of numbers, ``["ALT", "AST", "BILI"]``. A
            dictionary gives them labels, ``{"ALT": "ALT (U/L)"}``.
        by: Variable with the groups, for example ``"SEX"``. Each has its color, its
            symbol and its own correlations.
        id: Variable that identifies the subject, for example ``"USUBJID"``.
        where: Selects rows, for example ``where={"AVISIT": "Week 8"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        correlation: ``"pearson"`` measures how close the points are to a straight line.
            ``"spearman"`` and ``"kendall"`` use only the order of the values.
        log: ``True`` for log axes, or a list with the variables that need one,
            ``["ALT", "BILI"]``. The Pearson correlation then uses the logarithms.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups.
        labels: Labels for your variables, for example ``{"AGE": "Age (years)"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable or a group does not exist, or a variable holds text.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> body = pd.DataFrame(
        ...     {"height": [160, 170, 180], "weight": [55, 72, 70], "age": [30, 50, 41]}
        ... )
        >>> plot = ts.plot.pairs(body, ["height", "weight", "age"])
        >>> plot.numbers[["x_column", "y_column"]].drop_duplicates().to_numpy().tolist()
        [['height', 'weight'], ['height', 'age'], ['weight', 'age']]
    """
    if isinstance(data, list | tuple | dict) and columns is None:
        data, columns = None, data
    one_of(correlation, METHODS, "correlation")
    if isinstance(columns, Mapping):
        labels = {**(labels or {}), **columns}
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels,
    }  # fmt: skip
    asked = _read.question("pairs", data, words)
    names = [columns] if isinstance(columns, str) else [*(columns or [])]
    if not FEWEST <= len(names) <= MOST:
        raise InputError(
            f"pairs(): name {FEWEST} to {MOST} variables with numbers, such as "
            '["ALT", "AST", "BILI"]. For two variables, use ts.plot.scatter.'
        )
    names = [_read.column(asked, n, f"columns=: {n!r}") for n in names]
    if len({*names}) < len(names):
        raise InputError("columns=: a variable is listed twice.")
    return Figure._of(_Pairs(asked, names, correlation, _logs(log, names)).spec())


def _logs(log: Any, names: Sequence[str]) -> set[str]:
    """The variables with a log axis."""
    if isinstance(log, bool):
        return {*names} if log else set()
    some = [log] if isinstance(log, str) else log
    for name in some:
        one_of(name, names, "log")
    return {*some}


class _Pairs:
    """The matrix: row i and column j are the variables i and j of the user."""

    def __init__(
        self, asked: Any, names: Sequence[str], method: str, log: set[str]
    ) -> None:
        self.asked, self.names, self.method, self.log = asked, names, method, log
        self.draft = Draft(asked.people.notes)
        self.label = [asked.data.label(n) for n in names]
        if len({*self.label}) < len(names):  # a panel is called by its label
            raise InputError("columns=: two variables have the same label.")
        groups, self.group = _points.single_groups(asked)
        self.groups = groups if asked.people.by else [EVERYBODY]
        self.look = styles(self.groups, places=asked.people.places)
        values = [asked.data.finite(n, "columns=") for n in names]
        use = (asked.rows.subject >= 0) & (self.group >= 0)
        known = [~np.isnan(v) for v in values]
        lost = {"with fewer than two values": np.sum(known, axis=0) < 2}
        for n, label, v in zip(names, self.label, values, strict=True):
            if n in log:
                lost[f"with {_read.in_text(label)} of 0 or less"] = v <= 0
        _points.say_missing(asked, self.draft, use, lost)
        self.use = use & ~np.logical_or.reduce([*lost.values()])
        self.values = [np.where(self.use, v, np.nan) for v in values]
        both = [self._axis(i) for i in range(len(names))]
        self.axes, self.edges = [a for a, _ in both], [e for _, e in both]

    def _axis(self, i: int) -> tuple[Axis, Floats]:
        """Of one variable, and the ends of the bars of its histogram."""
        log = self.names[i] in self.log
        some = self.values[i][~np.isnan(self.values[i])]
        base = np.log10(some) if log else some
        edges = np.array([0.0, 1.0])
        if len(base):
            low, high = float(base.min()), float(base.max())
            ticks = _axes.good_ticks(low, high, BARS)
            step = ticks[1] - ticks[0] if len(ticks) > 1 else None
            whole = not log and bool((base == np.round(base)).all())
            edges = _edges([base], max(step, 1) if step and whole else step)[0]
        edges = 10**edges if log else edges
        axis = Axis(self.label[i], low=float(edges[0]), high=float(edges[-1]), log=log,
                    most=5, grid=True)  # fmt: skip
        return axis, edges

    # ---- the figure

    def spec(self) -> Spec:
        side = range(len(self.names))
        self.numbers: list[dict[str, Any]] = []
        self.statistics: list[dict[str, Any]] = []
        self.texts: dict[tuple[str, str], dict[str, str]] = {}
        self.heap = 1
        below = {(i, j): self._scatter(i, j) for j in side for i in side if j < i}
        for j in side:
            for i in range(j + 1, len(side)):
                self._related(i, j)
        panels = [
            below[i, j] if j < i else self._histogram(i) if i == j else
            Panel(self._both(i, j), x=Axis(kind="none"), stats=True,
                  y=Axis(self.label[0] if i == 0 else "", "none"), square=True)
            for i in side for j in side
        ]  # fmt: skip
        self._say()
        title = _points.by_label(self.asked)
        grouped = bool(self.asked.people.by)
        alt = f"Scatter plots and correlations of each two of {', '.join(self.label)}"
        if grouped:
            alt += f", by group: {', '.join(self.groups)}"
        heads = {"r": self.sign, "n": "n", "r ci": "95% CI", "p-value": "p-value"}
        return Spec(
            "pairs", parts_of("pairs"), tuple(panels), groups=tuple(self.groups),
            entries=tuple(self._entry(g) for g in self.groups) if grouped else (),
            results=Results(heads, self.texts, ("r", "n"), about=self.about),
            notes=tuple(self.draft.notes), alt=alt, numbers=self.numbers,
            statistics=self.statistics, data=self.asked.data, shared=False,
            matrix=True, part_notes=tuple(self._part_notes()),
            legend_title="" if title == " and ".join(self.asked.people.by) else title,
        )  # fmt: skip

    @property
    def sign(self) -> str:
        return "tau-b" if self.method == "kendall" else "r"

    def _both(self, i: int, j: int) -> str:
        return f"{self.label[i]} and {self.label[j]}"

    def _entry(self, group: str) -> Entry:
        look = self.look[group]
        own = {"color": look.line, "marker": look.marker, "markersize": LOOKS[0][1]}
        return Entry(group, "points", group, own)

    def _part_notes(self) -> list[PartNote]:
        out = [PartNote("bars", "Histograms: number of subjects.")]
        if self.heap > 1:
            many = "2 points" if self.heap == 2 else f"up to {self.heap} points"
            text = f"Larger symbols = {many} at the same position."
            out.insert(0, PartNote("points", text))
        return out

    def _say(self) -> None:
        kind = f"{self.method.capitalize()} correlation"
        what = f"{self.sign} = {kind}"
        if self.log and self.method == "pearson":
            some = "" if len(self.log) == len(self.names) else " of " + " and ".join(
                _read.in_text(a)
                for a, n in zip(self.label, self.names, strict=True) if n in self.log
            )  # fmt: skip
            what += f", calculated from the base 10 logarithms{some}"
        self.about: dict[str, Sequence[str]] = {
            f"{what}. n = subjects with both values.": ("r", "r ci", "n", "p-value")
        }
        every = [*self.texts.values()]
        if none := [
            k for k in ("r", "r ci", "p-value") if "NE" in {t[k] for t in every}
        ]:
            self.about[NE] = none
        for note in self.about:
            self.draft.note(note)

    # ---- the plots

    def _scatter(self, i: int, j: int) -> Panel:
        """Variable j from left to right, variable i upward, as `scatter` draws them."""
        log = "".join(w for w, k in (("x", j), ("y", i)) if self.names[k] in self.log)
        pair = _Scatter(
            self.asked, {"x": self.names[j], "y": self.names[i]}, None, log
        )  # fmt: skip
        pair.shown = pair.shown[self.use[pair.shown]]
        pair.names, pair.look = self.groups, self.look
        clouds = [pair.cloud(0, g) for g in range(len(self.groups))]
        drawn = [(pair.drawn("x", c.rows), pair.drawn("y", c.rows)) for c in clouds]
        most = most_at_one_place(drawn)
        self.heap = max(self.heap, most)
        smaller = float(np.clip(2.6 / len(self.names), 0.45, 1))
        marks = [
            replace(m, own={**m.own, "markersize": m.own["markersize"] * smaller})
            for m in symbols(
                [
                    (c.group, self.look[c.group], *at, pair._tip(c))
                    for c, at in zip(clouds, drawn, strict=True)
                ],
                len(pair.shown),
                most,
            )
        ]
        who = _read.subject_names(self.asked)
        self.numbers += [
            {
                "x_column": self.names[j], "y_column": self.names[i],
                "group": self.groups[self.group[r]],
                "subject": who[self.asked.rows.subject[r]],
                "x": self.values[j][r], "y": self.values[i][r],
            }
            for r in pair.shown
        ]  # fmt: skip
        marks = marks or [no_values(self.axes[j], self.axes[i])]
        return Panel(self.label[j], tuple(marks), self.axes[j], self.axes[i],
                     square=True, row=self.label[i])  # fmt: skip

    def _histogram(self, i: int) -> Panel:
        """The bars of the groups stand on each other, so the height is that of all."""
        edges, under = self.edges[i], np.zeros(len(self.edges[i]) - 1)
        marks = []
        for g, name in enumerate(self.groups):
            v = self.values[i][(self.group == g) | (not self.asked.people.by)]
            v = v[~np.isnan(v)]
            # The logarithm of an edge can lie beside its value.
            at = np.clip(np.searchsorted(edges, v, "right") - 1, 0, len(under) - 1)
            many = np.bincount(at, minlength=len(under)).astype(float)
            some = np.flatnonzero(many)
            who = f"{name}, " if self.asked.people.by else ""
            tips = [f"{who}{edges[k]:.10g} to below {edges[k + 1]:.10g}: {many[k]:.0f}"
                    for k in some]  # fmt: skip
            look = self.look[name]
            marks.append(
                Mark("bars", "bars", edges[some], under[some], edges[some + 1],
                     (under + many)[some], name,
                     {"color": look.fill, "hatch": look.hatch}, texts=tips)
            )  # fmt: skip
            under = under + many
        y = Axis(self.label[0] if i == 0 else "", "none", 0.0,
                 float(under.max()) or 1.0, flat=True)  # fmt: skip
        return Panel(self.label[i], tuple(m for m in marks if len(m.x)), self.axes[i],
                     y, square=True, row=self.label[i])  # fmt: skip

    # ---- the statistics

    def _related(self, i: int, j: int) -> None:
        """The correlation of two variables, of all subjects and of each group."""
        from ..stat.numbers import correlation

        both = ~np.isnan(self.values[i]) & ~np.isnan(self.values[j])
        x, y = (
            np.log10(self.values[k]) if self.names[k] in self.log else self.values[k]
            for k in (j, i)
        )
        rows = {EVERYBODY: both}
        if len(self.groups) > 1:
            rows |= {g: both & (self.group == k) for k, g in enumerate(self.groups)}
        panel = self._both(j, i)
        for group, some in rows.items():
            a, b = x[some], y[some]
            found: dict[str, Any] = dict.fromkeys(
                ("r", "p-value", "r ci low", "r ci high")
            )
            if len(a) >= FEWEST and np.ptp(a) > 0 and np.ptp(b) > 0:
                r = correlation(a, b, self.method)
                every = {"r": r.estimate, "p-value": r.p_value, "r ci low": r.conf_low,
                         "r ci high": r.conf_high}  # fmt: skip
                # A perfect correlation has no interval.
                found |= {k: v for k, v in every.items() if v is not None and v == v}
            texts = {
                k: "NE" if v is None else p_printed(v) if k == "p-value"
                else self.draft.number(v, 2) for k, v in found.items()
            }  # fmt: skip
            texts["n"] = str(len(a))
            low, high = texts["r ci low"], texts["r ci high"]
            texts["r ci"] = "NE" if "NE" in (low, high) else f"{low}, {high}"
            self.texts[panel, group] = texts
            self.statistics += [
                {"panel": panel, "group": group, "statistic": k, "value": v,
                 "text": texts[k], "versus": None,
                 "method": None if k == "n" else f"{self.method.capitalize()} "
                 "correlation"}
                for k, v in ({"n": len(a)} | found).items()
            ]  # fmt: skip
