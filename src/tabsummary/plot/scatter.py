"""A symbol for each row at its two values, with a line and the correlation."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Codes, Floats
from .._errors import InputError, one_of
from ..stat._input import confidence_level
from . import _dates, _points, _read
from ._base import Draft
from ._colors import Style, styles
from ._decimals import p_printed
from ._layout import EVERYBODY
from ._own import Source
from ._parts import parts_of
from ._spec import Axis, Entry, Mark, Panel, PartNote, Results, Spec, no_values
from .figure import Figure, of_study

SPAN = 0.75
FITS = {"linear": "least-squares regression", "loess": f"LOESS, span {SPAN}"}
METHODS = ("pearson", "spearman", "kendall")
FEWEST = 3
"""A line needs so many points."""
CROWD = 18.0
"""The area of the largest symbol, if one alone is 1."""
LOOKS = ((150, 5.2, 0.7), (400, 4.5, 0.6), (1500, 3.4, 0.5), (np.inf, 2.4, 0.35))
"""Up to so many points: the size of a symbol, and how solid it is."""


@of_study
def scatter(
    data: IntoDataFrame | None = None,
    x: str | None = None,
    y: str | None = None,
    *,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    fit: Literal["linear", "loess"] | None = None,
    correlation: Literal["pearson", "spearman", "kendall"] = "pearson",
    log: Literal["x", "y", "xy"] | None = None,
    label_points: str | Sequence[str] | None = None,
    confidence: float = 0.95,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a symbol for each row at its values in two variables.

    The number of points, the correlation and its p-value stand below the plot, and
    with ``fit="linear"`` also the slope. To change a part, call the method with its
    name: ``.fit_lines(color="black")``, ``.bands(visible=False)``,
    ``.add_stats("n", "r")``.

    Several points at one place become one larger symbol. If both labels end with the
    same unit, such as "Scale A (kg)" and "Scale B (kg)", the plot is a square and a
    thin line is the line of identity.

    Args:
        data: Data frame. Each row is a point, usually a subject.
        x: Variable of numbers or dates for the horizontal axis, for example ``"AGE"``.
        y: Variable of numbers or dates for the vertical axis, usually the outcome. Rows
            without ``x`` or ``y`` are excluded, and a note counts them.
        by: Variable with the groups, for example ``"TRT01A"``. Each has its color, its
            symbol, its line and its statistics.
        id: Variable that identifies the subject. If a subject has several rows, a note
            says that the intervals treat them as independent.
        where: Selects rows, for example ``where={"AVISIT": "Week 8"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        fit: Line through the points of each group. ``"linear"``: least-squares
            regression, with its confidence interval as a band. ``"loess"``: a smooth
            curve that follows the points.
        correlation: ``"pearson"`` measures how close the points are to a straight line.
            ``"spearman"`` and ``"kendall"`` use only the order of the values.
        log: Axis with logarithms: ``"x"``, ``"y"`` or ``"xy"``. The line and the
            Pearson correlation use them too. ``.x_axis(scale="log")`` changes only the
            axis.
        label_points: Subjects with their id beside the points, for example
            ``label_points=["1015", "1022"]``. Requires ``id``. Each point of these
            subjects gets the name.
        confidence: Confidence level, between 0 and 1.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels, for example
            ``{"ARM": ["Placebo", "Low Dose"]}``.
        labels: Labels for your variables, for example ``{"AGE": "Age (years)"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or a variable holds
            text.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> body = pd.DataFrame(
        ...     {"height": [160, 170, 180, 190], "weight": [55, 70, 72, 90]}
        ... )
        >>> plot = ts.plot.scatter(body, "height", "weight", fit="linear")
        >>> rows = plot.results.set_index("statistic")
        >>> [round(float(v), 2) for v in rows.loc[["r", "slope"], "value"]]
        [0.96, 1.07]
    """
    if fit is not None:
        one_of(fit, tuple(FITS), "fit")
    if log is not None:
        one_of(log, ("x", "y", "xy"), "log")
    one_of(correlation, METHODS, "correlation")
    level = confidence_level(confidence)
    data, x, y = _points.split_two(data, x, y)
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels,
    }  # fmt: skip
    asked = _read.question("scatter", data, words)
    x = _read.column(asked, x, 'x, such as "age".')
    y = _read.column(asked, y, 'y, such as "weight".')
    chart = _Scatter(asked, {"x": x, "y": y}, panels, log or "")
    chart.fit, chart.method, chart.level = fit, correlation, level
    chart.name(label_points)
    spec = chart.spec()
    split = panels if isinstance(panels, str) else None
    return Figure._of(spec)._with(_own=Source(spec.data, x, None, split, y=y))


@dataclass(frozen=True)
class Cloud:
    """The points of one group in one panel, and all that is calculated from them."""

    panel: str
    group: str
    rows: Codes
    found: Mapping[str, tuple[Any, ...]]
    """The statistics by name: the value, and its interval if it has one."""
    line: Floats | None = None
    """In columns: a place, the line there, and the limits of a straight line."""
    own: Floats | None = None
    """The same without the places, for each point."""


class _Scatter:
    """The points that can be drawn, and what is known about them."""

    fit: str | None = None
    method = "pearson"
    level = 0.95
    named: Sequence[str] | None = None
    """The subjects with their names. ``None``: nobody asked for names."""

    def __init__(
        self, asked: Ask, columns: Mapping[str, str], panels: Any, log: str
    ) -> None:
        self.asked, self.log = asked, log
        self.draft = Draft(asked.people.notes)
        self.values = {
            w: self.draft.column(w, asked.data, c, f"{w}=") for w, c in columns.items()
        }
        self.dates = {w for w in "xy" if self.draft.dated[w]}
        if both := self.dates & {*log}:
            raise InputError(
                f"log=: {columns[min(both)]} holds dates, which have no logarithm."
            )
        self.label = {w: asked.data.label(c) for w, c in columns.items()}
        self.names, self.group = _points.single_groups(asked)
        if not asked.people.by:
            self.names = [EVERYBODY]
        self.panels, self.panel = _points.row_panels(asked, panels, self.draft)
        self.look = styles(self.names, places=asked.people.places)
        use = (asked.rows.subject >= 0) & (self.group >= 0) & (self.panel >= 0)
        lost = {
            f"with missing {_read.in_text(self.label[w])}": np.isnan(v)
            for w, v in self.values.items()
        }
        for w in log:
            lost[f"with {_read.in_text(self.label[w])} of 0 or less"] = (
                self.values[w] <= 0
            )
        _points.say_missing(asked, self.draft, use, lost)
        self.shown = np.flatnonzero(use & ~np.logical_or.reduce([*lost.values()]))

    def drawn(self, which: str, rows: Codes | None = None) -> Floats:
        out: Floats = self.values[which][self.shown if rows is None else rows]
        return out

    def name(self, said: Any) -> None:
        who = _read.subject_names(self.asked)
        drawn = {who[s] for s in self.asked.rows.subject[self.shown]}
        self.named = _points.named_subjects(self.asked, said, drawn, self.draft.note)

    # ---- what is calculated

    def cloud(self, panel: int, g: int) -> Cloud:
        """On a log axis, from the logarithms."""
        from ..stat.numbers import correlation

        here = (self.panel[self.shown] == panel) & (self.group[self.shown] == g)
        rows = self.shown[here]
        x, y = (
            np.log10(self.drawn(w, rows)) if w in self.log else self.drawn(w, rows)
            for w in "xy"
        )
        found: dict[str, tuple[Any, ...]] = {"n": (len(rows),)}
        straight = STRAIGHT if self.fit == "linear" else ()
        found |= dict.fromkeys(("r", "p-value", *straight), (None,))
        enough = len(rows) >= FEWEST and np.ptp(x) > 0
        if enough and np.ptp(y) > 0:
            r = correlation(x, y, self.method, confidence=self.level)
            found |= {
                "r": (r.estimate, r.conf_low, r.conf_high),
                "p-value": (r.p_value,),
            }
        line = own = None
        if enough and self.fit:
            at = np.union1d(self._places(x), x)
            if self.fit == "linear":
                up, more = _straight(x, y, at, self.level)
                found |= more
            else:
                from ..stat.relation import smooth

                up = smooth(x, y, at, span=SPAN)[1][:, None]
            if np.isfinite(up).all():
                mine = np.searchsorted(at, x)
                at, up = (10**at if "x" in self.log else at,
                          10**up if "y" in self.log else up)  # fmt: skip
                line = np.column_stack([at, up])
                own = up[mine]
        return Cloud(self.panels[panel], self.names[g], rows, found, line, own)

    def _places(self, x: Floats) -> Floats:
        """From the first to the last point, close enough for either kind of axis."""
        low, high = float(x.min()), float(x.max())
        at = np.linspace(low, high, 101)
        if "x" in self.log:
            return np.union1d(at, np.log10(np.linspace(10**low, 10**high, 101)))
        return np.union1d(at, np.geomspace(low, high, 101)) if low > 0 else at

    # ---- the figure

    def spec(self) -> Spec:
        clouds = [
            self.cloud(p, g)
            for p in range(len(self.panels)) for g in range(len(self.names))
        ]  # fmt: skip
        equal = _points.one_scale(
            self.label["x"], self.label["y"], self.drawn("x"), self.drawn("y"), self.log
        )
        x, y = self._axis("x", equal), self._axis("y", equal, clouds)
        x = replace(x, low=y.low, high=y.high) if equal else x
        most = most_at_one_place(
            [(self.drawn("x", c.rows), self.drawn("y", c.rows)) for c in clouds]
        )
        panels = []
        for name in self.panels:
            here = [c for c in clouds if c.panel == name and len(c.rows)]
            marks = [m for c in here for m in self._line(c)]
            marks += symbols(
                [(c.group, self.look[c.group], self.drawn("x", c.rows),
                  self.drawn("y", c.rows), self._tip(c)) for c in here],
                len(self.shown), most,
            )  # fmt: skip
            marks += self._names(here)
            if equal:
                ends = np.linspace(x.low, x.high, 101)
                marks.insert(0, Mark("reflines", "line", ends, ends,
                                     own={"linestyle": "solid"}))  # fmt: skip
            panels.append(Panel(name, tuple(marks) if here else (no_values(x, y),),
                                x, y, square=equal))  # fmt: skip
        self._say(clouds)
        many = len(self.shown)
        alt = f"{y.label} against {x.label}, {many} point{'s' * (many != 1)}"
        if self.asked.people.by:
            alt += f", by group: {', '.join(self.names)}"
        dates = self.dates | (
            {"fit", "conf_low", "conf_high"} if "y" in self.dates else set()
        )
        title = _points.by_label(self.asked)
        results = self._results(clouds)
        return Spec(
            "scatter", parts_of("scatter"), tuple(panels), groups=tuple(self.names),
            entries=tuple(self._entry(g) for g in self.names), results=results,
            notes=tuple(self.draft.notes), alt=alt,
            numbers=tuple(self._numbers(clouds)),
            statistics=tuple(self._statistics(clouds)), data=self.asked.data,
            dates=frozenset(dates), needs=self._needs(),
            part_notes=tuple(self._part_notes(most, equal)),
            # "Treatment", but not "TRT01A".
            legend_title="" if title == " and ".join(self.asked.people.by) else title,
            wide=4.8 if equal and len(self.panels) == 1 else 0.0,
        )  # fmt: skip

    def _axis(self, which: str, equal: bool, clouds: Sequence[Cloud] = ()) -> Axis:
        """From the first to the last value, with room for the lines and bands.

        The band of a few points can be very wide. It gets no more room than a quarter
        of the axis, and a note says what is cut.
        """
        values = self.drawn(which)
        if equal:
            values = np.concatenate([self.drawn("x"), self.drawn("y")])
        log = which in self.log
        kind: Literal["date", "number"] = "date" if which in self.dates else "number"
        axis = Axis(self.label[which], kind, low=float(log), high=1.0 + 9 * log,
                    log=log, grid=True)  # fmt: skip
        if not len(values):
            return axis
        ends = np.array([values.min(), values.max()])
        lines = [c.line[:, 1:].ravel() for c in clouds if c.line is not None]
        if lines:
            both = np.concatenate([ends, *lines])
            both, seen = (np.log(both), np.log(ends)) if log else (both, ends)
            room = np.ptp(seen) / 4 * np.array([-1, 1])
            out = np.clip([both.min(), both.max()], *(seen + room))
            ends = np.exp(out) if log else out
        return replace(axis, low=float(ends[0]), high=float(ends[1]))

    def _needs(self) -> dict[str, str]:
        out = {}
        if self.named is None:
            out["data_labels"] = _points.NO_NAMES.format("scatter")
        if self.fit == "linear":
            return out
        out["bands"] = (
            'only a straight line has a band. Write fit="linear" in scatter().'
        )
        if self.fit is None:
            out["fit_lines"] = (
                'no line was calculated. Write fit="linear" or fit="loess" in '
                "scatter()."
            )
        return out

    def _entry(self, group: str) -> Entry:
        look = self.look[group]
        own = {"color": look.line, "marker": look.marker, "markersize": LOOKS[0][1]}
        if self.fit is None:
            return Entry(group, "points", group, own)
        own["linestyle"] = "solid"
        return Entry(group, "fit_lines", group, own, sign="points")

    # ---- what is drawn

    def _line(self, c: Cloud) -> list[Mark]:
        if c.line is None:
            return []
        at, line, *limits = c.line.T
        own = {"color": self.look[c.group].line, "linestyle": "solid"}
        out = [Mark("fit_lines", "line", at, line, group=c.group, own=own)]
        if limits:
            low, high = limits
            band = Mark("bands", "area", at, low, y2=high, group=c.group, own=own)
            out.insert(0, band)
        return out

    def _names(self, clouds: Sequence[Cloud]) -> list[Mark]:
        if not self.named:
            return []
        who, subject = _read.subject_names(self.asked), self.asked.rows.subject
        return _points.name_marks(
            _points.Named(float(x), float(y), c.group, who[subject[r]])
            for c in clouds
            for r, x, y in zip(
                c.rows, self.drawn("x", c.rows), self.drawn("y", c.rows), strict=True
            )
            if who[subject[r]] in self.named
        )

    def _tip(self, c: Cloud) -> Callable[[int, int], str]:
        """Who it is, if the figure knows, and both values."""

        def text(which: str, row: int) -> str:
            value = float(self.values[which][row])
            return _dates.text_of(value) if which in self.dates else f"{value:.10g}"

        who: list[str] = []
        if self.asked.people.id is not None:
            who = _read.subject_names(self.asked)

        def tip(i: int, n: int) -> str:
            row = c.rows[i]
            at = f"{text('x', row)}, {text('y', row)}"
            if n > 1:
                return f"{at} ({n} points)"
            return f"{who[self.asked.rows.subject[row]]}: {at}" if who else at

        return tip

    # ---- texts and numbers

    def _part_notes(self, most: int, equal: bool) -> list[PartNote]:
        out = larger_symbols(most)
        if self.fit:
            out.append(PartNote("fit_lines", f"Line = {FITS[self.fit]}."))
        if self.fit == "linear":
            out.append(PartNote("bands", f"Band = {self.ci} for the mean."))
        if equal:
            out.append(PartNote("reflines", "Thin line = line of identity."))
        return out

    @property
    def ci(self) -> str:
        return f"{100 * self.level:.10g}% CI"

    def _say(self, clouds: Sequence[Cloud]) -> None:
        """What a reader of the line and the correlation must know."""
        none = [
            f"{c.group} ({c.panel})" if c.panel else c.group
            for c in clouds if self.fit and len(c.rows) and c.line is None
        ]  # fmt: skip
        if none:
            who = "" if none == [EVERYBODY] else f" for {', '.join(none)}"
            self.draft.note(f"No line can be calculated{who}.")
        used = ["line"] if self.fit else []
        used += ["slope"] if self.fit == "linear" else []
        used += ["correlation"] if self.method == "pearson" else []
        if self.log and used:
            what = used[0] if len(used) == 1 else (
                f"{', '.join(used[:-1])} and {used[-1]}")  # fmt: skip
            of = " and ".join(self.label[w] for w in self.log)
            self.draft.note(
                f"{what.capitalize()}: calculated from the base 10 logarithms of {of}."
            )

    def _results(self, clouds: Sequence[Cloud]) -> Results:
        per = ""
        if len(self.dates) == 1:
            per = " per day" if "x" in self.dates else " in days"
        sign = "tau-b" if self.method == "kendall" else "r"
        heads = {
            "n": "n", "r": f"{sign} ({self.ci})", "p-value": "p-value",
            "slope": f"Slope{per} ({self.ci})", "intercept": f"Intercept ({self.ci})",
            "r squared": "R\N{SUPERSCRIPT TWO}",
        }  # fmt: skip
        fitted = self.fit == "linear"
        alone = len(self.panels) == 1
        subject = self.asked.rows.subject[self.shown]
        about: dict[str, tuple[str, ...]] = {}
        limits = "" if self.method == "kendall" else " (Fisher z, bias adjusted)"
        kind = f"{self.method.capitalize()} correlation"
        about[f"{sign} = {kind} with {self.ci}{limits}."] = ("r",)
        if len(np.unique(subject)) < len(subject):
            about[
                "Some subjects have more than one point. Confidence intervals and "
                "p-values treat all points as independent."
            ] = ("r", "p-value", "slope", "intercept")
        for note in about:
            self.draft.note(note)
        return Results(
            {k: v for k, v in heads.items() if fitted or k not in STRAIGHT},
            {(c.panel, c.group): self._texts(c, clouds) for c in clouds
             if len(c.rows) or alone},
            ("n", "r", "p-value", *["slope"] * fitted) if len(self.shown) else (),
            {} if fitted else dict.fromkeys(STRAIGHT, 'fit="linear"'),
            about,
        )  # fmt: skip

    def _texts(self, c: Cloud, clouds: Sequence[Cloud]) -> dict[str, str]:
        """As they are printed. All slopes have as many decimals as the steepest."""
        out = {"n": str(len(c.rows))}
        for name, found in c.found.items():
            value = found[0]
            if value is None or not np.isfinite(value):
                out[name] = "NE"
            elif name == "p-value":
                out[name] = p_printed(value)
            elif len(found) == 1 and name != "n":
                out[name] = self.draft.number(value, 2)
            elif name != "n":
                same = [v for o in clouds if (v := o.found[name][0]) is not None]
                places = 2 if name == "r" else _points.digits(*same)
                out[name] = _points.with_interval(
                    self.draft, value, found[1], found[2], places
                )
                for end, limit in zip((" ci low", " ci high"), found[1:], strict=True):
                    some = limit is not None and np.isfinite(limit)
                    out[name + end] = self.draft.number(limit, places) if some else "NE"
        return out

    def _statistics(self, clouds: Sequence[Cloud]) -> list[dict[str, Any]]:
        """The rows of ``.results``, not rounded, with the text that is printed."""
        ways = {"r": f"{self.method.capitalize()} correlation"}
        ways |= {
            "p-value": ways["r"],
            **dict.fromkeys(STRAIGHT, "Least-squares regression"),
        }
        out = []
        for c in clouds:
            texts = self._texts(c, clouds)
            for name, found in c.found.items():
                for more, v in zip(("", " ci low", " ci high"), found, strict=False):
                    known = v is not None and np.isfinite(v)
                    out.append(
                        {"panel": c.panel, "group": c.group, "statistic": name + more,
                         "value": v if known else None,
                         "text": texts.get(name + more), "versus": None,
                         "method": ways.get(name)}
                    )  # fmt: skip
        return out

    def _numbers(self, clouds: Sequence[Cloud]) -> list[dict[str, Any]]:
        """A row for each point, in the order of the data."""
        who: list[str] = []
        if self.asked.people.id is not None:
            who = _read.subject_names(self.asked)
        columns = ("fit", "conf_low", "conf_high")[
            : {"linear": 3, "loess": 1, None: 0}[self.fit]
        ]
        out = []
        for panel in self.panels:
            rows = {}
            for c in clouds:
                if c.panel != panel:
                    continue
                for i, r in enumerate(c.rows.tolist()):
                    more = [None] * len(columns) if c.own is None else c.own[i]
                    rows[r] = {
                        "panel": panel, "group": c.group,
                        **({"subject": who[self.asked.rows.subject[r]]} if who else {}),
                        "x": float(self.values["x"][r]),
                        "y": float(self.values["y"][r]),
                        **dict(zip(columns, more, strict=True)),
                    }  # fmt: skip
            out += [rows[r] for r in sorted(rows)]
        return out


STRAIGHT = ("slope", "intercept", "r squared")
"""What only a straight line has."""


def _straight(
    x: Floats, y: Floats, at: Floats, level: float
) -> tuple[Floats, dict[str, tuple[float | None, ...]]]:
    """The regression line with its limits at these places, and its statistics."""
    from ..stat.linear import linear

    fit = linear(y, {"x": x}, confidence=level)
    up = np.array(
        [(r.estimate, r.conf_low, r.conf_high) for r in fit.predict({"x": at})], float
    )
    found: dict[str, tuple[float | None, ...]] = {
        name: (r.estimate, r.conf_low, r.conf_high)
        for r in fit.estimates if (name := str(r.measure)) in STRAIGHT
    }  # fmt: skip
    return up, {**found, "r squared": (fit.more["r_squared"],)}


def most_at_one_place(clouds: Sequence[tuple[Floats, Floats]]) -> int:
    """The largest number of points of one group that lie at the same position."""
    return max((int(_heaps(x, y)[1].max()) for x, y in clouds if len(x)), default=0)


def symbols(
    clouds: Sequence[tuple[str, Style, Floats, Floats, Callable[[int, int], str]]],
    many: int, most: int,
) -> list[Mark]:  # fmt: skip
    """One symbol for each place. Its area shows how many points are there.

    A cloud is a group with its look, its points, and what the mouse says about the
    first of so many points at a place. ``many`` counts the points of the figure.

    Large ones lie below small ones. The rest of the groups take turns, a tenth of
    each and then the next tenth, so that no group covers another.
    """
    size, solid = next((s, a) for n, s, a in LOOKS if many <= n)
    out: list[tuple[float, Mark]] = []
    for group, look, x, y, tip in clouds:
        first, count = _heaps(x, y)
        share = (count - 1) / max(most - 1, 1)
        area = 1 + (min(most, CROWD) - 1) * share
        turns = np.where(
            count > 1, 9 - np.floor(9 * share), 10 + np.arange(len(count)) % 10
        )
        own = {"color": look.line, "marker": look.marker, "markersize": size,
               "alpha": solid}  # fmt: skip
        for turn in np.unique(turns).tolist():
            k = np.flatnonzero(turns == turn)
            tips = [tip(int(first[i]), int(count[i])) for i in k
                    if many <= _points.CLOSE]  # fmt: skip
            mark = Mark("points", "points", x[first[k]], y[first[k]], group=group,
                        own=own, texts=tips, sizes=np.sqrt(area[k]))  # fmt: skip
            out.append((turn, mark))
    return [m for _, m in sorted(out, key=lambda one: one[0])]


def larger_symbols(most: int) -> list[PartNote]:
    """What a larger symbol means, if there is one."""
    many = "2 points" if most == 2 else f"up to {most} points"
    text = f"Larger symbols = {many} at the same position."
    return [PartNote("points", text)] if most > 1 else []


def _heaps(x: Floats, y: Floats) -> tuple[Codes, Codes]:
    """The first point at each place, and how many lie there."""
    both = np.column_stack([x, y])
    _, first, count = np.unique(both, axis=0, return_index=True, return_counts=True)
    order = np.argsort(first)
    return first[order], count[order]
