"""The mean or the percent at each dose, with a fitted curve if you ask for one."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask, event_of
from .._data import Codes, Floats, Mask, text_of
from .._errors import InputError, one_of
from . import _axes, _points, _read
from ._base import (
    SIZE,
    WIDE,
    Draft,
    Entry,
    Figure,
    figure,
    point_look,
    put,
    rows_below,
    wide,
)
from ._colors import HAIR, INK, SOFT, Style
from ._legend_numbers import beside_names, estimates, prints

FITS = {"emax": "Emax", "sigmoid emax": "Sigmoid Emax"}
CAP = 5.0
HALF = ("ed50", "ed50_low", "ed50_high")


@dataclass(frozen=True)
class Spot:
    """One symbol: a group at one dose."""

    dose: float
    """``nan`` for the group that stands apart."""
    n: int
    value: float
    low: float
    high: float


@dataclass
class Series:
    """What gets one color: a group in one panel."""

    name: str
    panel: int
    spots: list[Spot] = field(default_factory=list)
    curve: tuple[Floats, Floats, Floats, Floats] | None = None
    """Doses, height, and the limits of the mean."""
    half: tuple[float, float, float] | None = None
    """The dose with half of the largest effect, and its limits."""


@figure("marks", "per_page", also=("line_types", "symbols"))
def dose_response(
    data: IntoDataFrame | None = None,
    value: str | None = None,
    *,
    dose: str | None = None,
    event: Mapping[str, Any] | None = None,
    empty: Literal["no"] | None = None,
    fit: Literal["emax", "sigmoid emax"] | None = None,
    subjects: bool = False,
    apart: Mapping[str, Any] | None = None,
    confidence: float = 0.95,
    legend_numbers: bool | str | Sequence[str] | Mapping[str, str] = True,
    **words: Any,
) -> Figure:
    """Draw the response at each dose, with an optional Emax curve.

    Each point is a mean with its confidence interval, or the percent with an event. On
    a log axis, dose 0 is placed at the left end.

    Args:
        data: Data frame with one row for each subject. If a subject has several rows,
            select one with ``where={"AVISIT": "Week 24"}``.
        value: Numeric column, for example ``"CHG"``. The figure shows its mean at each
            dose. Leave it out if you use ``event``.
        dose: Numeric column with the dose, drawn to scale: ``0.5``, not ``"0.5 mg"``.
            Placebo is 0. Required.
        event: Condition that defines a response, for example ``event={"AVALC": "Y"}``
            or ``{"CHG": "<=-4"}``. The figure then shows the percent with a response at
            each dose instead of a mean. The conditions are written as in ``where``. Not
            available with ``value``, ``fit`` or ``subjects``.
        empty: Meaning of an empty cell in the column of ``event``. ``"no"``: no
            response, and the subject stays in the denominator. Left out: unknown, and
            the subject is excluded.
        fit: Dose-response model, fitted to the individual values. Default: none, with
            straight lines between the means. One of ``"emax"`` or ``"sigmoid emax"``.
        subjects: If ``True``, also draws the individual values as small gray points.
        apart: Condition for subjects without a place on the dose axis, such as an
            active control, for example ``apart={"drug": "Metformin"}``. They are drawn
            at the right, behind a line, and are not part of the fit. Their dose may be
            empty.
        confidence: Confidence level, between 0 and 1. For example, ``confidence=0.90``
            gives 90% intervals. It applies to the points and to the band of the curve.
            Means use the t distribution, percentages the Wilson method.
        legend_numbers: Results of the fit in the legend. Requires ``fit`` and ``by``.
            - ``True``: all available results.
            - ``"ed50"``: the dose with half of the maximum effect, with its interval.
            - ``"{ed50:.1f} ({low:.1f} to {high:.1f})"``: a Python format.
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
        >>> trial = pd.DataFrame({"DOSE": [0, 0, 5, 5], "CHG": [1, 2, 4, 6]})
        >>> plot = ts.plot.dose_response(trial, "CHG", dose="DOSE")
        >>> plot.numbers["value"].to_list()
        [1.5, 5.0]
    """
    data, value = _read.split_first(data, value)
    asked = _read.question("dose_response", data, words)
    if (value is None) == (event is None):
        raise InputError(
            'dose_response(): name the numbers, "weight", or say who responded, '
            'event={"better": "yes"}. Only one of them.'
        )
    dose = _read.column(asked, dose, 'dose=, such as dose="dose".')
    if fit is not None:
        one_of(fit, FITS, "fit")
    if event is not None and (fit or subjects):
        raise InputError(
            "dose_response(): fit= and subjects= need numbers. They have no meaning "
            "with event=."
        )
    if event is None and empty is not None:
        raise InputError("dose_response(): empty= belongs to event=.")
    if words.get("numbers_below") not in (None, True, False, "n", ["n"]):
        raise InputError(
            "numbers_below=: this figure shows only the number of subjects at each "
            "dose. Leave it out, or write False for no numbers."
        )
    draft = Draft("dose_response", words, asked.data, notes=asked.people.notes)
    panels, panel = _points.row_panels(asked, words.get("panels"), draft)
    trial = _Trial(asked, draft, panel, dose, value, event, empty, apart, confidence)
    groups = trial.groups()
    series = [
        trial.series(name, rows, p, panels[p], fit)
        for p in range(len(panels))
        for name, rows in groups
    ]
    chart = _Chart(draft, series, [n for n, _ in groups], panels, words, trial)
    chart.fit, chart.single, chart.numbers = fit, subjects, legend_numbers
    chart.legend(_points.by_label(asked))
    if words.get("size") is None:
        down = draft.grid(len(panels))[1]
        one = max(5.6, min(chart.need, WIDE)), 3.7
        draft.size = one if len(panels) == 1 else (WIDE, 0.4 + 2.6 * down)
        draft.grows = True
    chart.draw()
    alt = f"{trial.label} by {asked.data.label(dose)}"
    return draft.finish(chart.rows, alt)


# ---- the numbers


@dataclass
class _Trial:
    """Who got which dose, and what came out."""

    asked: Ask
    draft: Draft
    panel: Codes
    dose: str
    value: str | None
    event: Mapping[str, Any] | None
    empty: str | None
    apart: Mapping[str, Any] | None
    confidence: float

    def __post_init__(self) -> None:
        self.no_curve: dict[str, list[str]] = {}
        asked, data = self.asked, self.asked.data
        self.d = data.floats(self.dose, "dose=")
        self.beside = np.zeros(data.count, bool)
        self.beside_name = ""
        if self.apart is not None:
            self.beside = data.where(self.apart, "apart=")
            names = [text_of(v) for v in self.apart.values()]
            self.beside_name = ", ".join(names)
            self.d = np.where(self.beside, np.nan, self.d)
        if (self.d < 0).any():
            raise InputError("dose=: a dose is below 0.")
        if self.event is None:
            assert self.value is not None
            self.y = data.floats(self.value, "value")
            what = data.label(self.value)
            self.label = f"Mean {_read.in_text(what)}"
            if self.value in self.draft.nameless:
                self.label = "Mean"
        else:
            happened, known, _ = event_of(data, self.event, self.empty)
            self.y = np.where(known, happened, np.nan)
            what = " and ".join(map(data.label, self.event))
            if self.empty and any((data.codes(n)[0] < 0).any() for n in self.event):
                self.draft.note("Missing values are counted as no event.")
            self.label = "Subjects with response (%)"
        subject = asked.rows.subject
        use = (subject >= 0) & (self.panel >= 0) & _read.in_groups(asked)[subject]
        no_dose = np.isnan(self.d) & ~self.beside
        gone = {
            f"with missing {_read.in_text(data.label(self.dose))}": no_dose,
            f"with missing {_read.in_text(what)}": np.isnan(self.y),
        }
        _points.say_missing(asked, self.draft, use, gone)
        self.shown = use & ~no_dose & ~np.isnan(self.y)
        _points.one_row_each(asked, np.flatnonzero(self.shown), self.panel)
        self.doses = np.unique(self.d[self.shown & ~self.beside])

    def groups(self) -> list[tuple[str, Mask]]:
        """The groups. If each one has a single dose, the doses are the groups."""
        found = [
            (name, rows & self.shown)
            for name, _, rows in _points.all_groups(self.asked)
        ]
        doses = [np.unique(self.d[rows & ~self.beside]) for _, rows in found]
        if len(found) > 1 and all(len(d) < 2 for d in doses):
            return [(_points.EVERYBODY, self.shown)]
        return found

    def spot(self, rows: Mask, dose: float) -> Spot:
        from ..stat.numbers import mean_ci
        from ..stat.shares import proportion

        y = self.y[rows]
        if self.event is None:
            answer, times = mean_ci(y, self.confidence), 1
        else:
            answer = proportion(float(y.sum()), len(y), confidence=self.confidence)
            times = 100
        three = (answer.estimate, answer.conf_low, answer.conf_high)
        a, b, c = (np.nan if v is None else times * float(v) for v in three)
        return Spot(dose, len(y), a, b, c)

    def series(
        self, name: str, rows: Mask, panel: int, head: str, fit: str | None
    ) -> Series:
        rows = rows & (self.panel == panel)
        out = Series(name, panel)
        for dose in self.doses:
            if (here := rows & (self.d == dose)).any():
                out.spots.append(self.spot(here, float(dose)))
        if (here := rows & self.beside).any():
            out.spots.append(self.spot(here, np.nan))
        if fit is not None:
            self._fit(out, rows & ~self.beside, head, fit)
        return out

    def _fit(self, out: Series, rows: Mask, head: str, fit: str) -> None:
        from ..stat.other_models import emax

        y, d = self.y[rows], self.d[rows]
        hill = fit == "sigmoid emax"
        who = _who(out.name, head)
        if len(np.unique(d)) < 3 + hill:
            self.no_curve.setdefault("too few doses", []).append(who)
            return
        found = emax(y, d, hill=hill, confidence=self.confidence)
        if not found.fit.converged:
            why = "the maximum effect cannot be estimated from these doses"
            self.no_curve.setdefault(why, []).append(who)
            return
        for text in found.notes:
            self.draft.note(text)
        low = float(d.min())
        at = np.linspace(low, float(d.max()), 201)
        if self.draft.x.log:
            above = float(d[d > 0].min())
            at = np.geomspace(above, float(d.max()), 201)
        rows_ = found.predict({"dose": at.tolist()})
        up, under, over = (
            np.array([getattr(r, k) for r in rows_], np.float64)
            for k in ("estimate", "conf_low", "conf_high")
        )
        out.curve = at, up, under, over
        half = next(r for r in found.estimates if r.columns == ("ED50",))
        three = (half.estimate, half.conf_low, half.conf_high)
        a, b, c = (np.nan if v is None else float(v) for v in three)
        out.half = a, b, c


# ---- the drawing


@dataclass
class _Chart:
    draft: Draft
    series: list[Series]
    names: list[str]
    panels: list[str]
    words: Mapping[str, Any]
    trial: _Trial
    fit: str | None = None
    single: bool = False
    beside: str = ""
    """The name of the group that stands apart, if there is one."""
    numbers: Any = True
    """``legend_numbers=``."""
    need: float = 0.0

    def __post_init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.styles = _points.group_looks(self.trial.asked, self.names, self.words)
        self.level = f"{100 * self.trial.confidence:g}% CI"

    # ---- the axis of the doses

    def _places(self) -> None:
        """Where each dose stands. On a log axis there is no 0, so it gets a place."""
        doses = [float(d) for d in self.trial.doses] or [0.0, 1.0]
        self.at = {d: d for d in doses}
        self.zero: float | None = None
        if self.draft.x.log and doses[0] == 0:
            above = doses[1:]
            if not above:
                raise InputError("x_axis=: a log axis needs a dose above 0.")
            step = above[1] / above[0] if len(above) > 1 else 2.0
            self.zero = above[0] / float(np.clip(step, 2, 10))
            self.at[0.0] = self.zero
        ends = [*self.at.values()]
        self.span = min(ends), max(ends)
        self.beside = self.trial.beside_name if self._has_beside() else ""

    def _has_beside(self) -> bool:
        return any(s.dose != s.dose for one in self.series for s in one.spots)

    def _scaled(self, value: float) -> float:
        """0 for the lowest dose, 1 for the highest."""
        low, high = self.span
        if self.draft.x.log:
            value, low, high = np.log(value), np.log(low), np.log(high)
        return (value - low) / (high - low) if high > low else 0.5

    def _moved(self, value: float, by: float) -> float:
        """A place moved by a share of the axis."""
        low, high = self.span
        if self.draft.x.log:
            return float(value * (high / low) ** by) if high > low else value
        return value + by * ((high - low) or 1.0)

    def _axis(self, ax: Any, width: float) -> None:
        """Marks at the doses, if there is room for their texts."""
        draft, places = self.draft, list(self.at.values())
        low, high = self.span
        texts = [_axes.plain_text(d, draft.mark) for d in self.at]
        most = max(
            (wide(str(s.n)) for one in self.series for s in one.spots), default=0
        )
        self.roomy = _fits(
            [self._scaled(v) * width for v in places],
            [max(wide(t), most) for t in texts],
            3,
        )
        says = draft.x
        if "ticks" not in says.said and (self.roomy or self.zero is not None):
            keep = places if self.roomy else places[:1] + places[-1:]
            kept = {t: v for t, v in zip(texts, places, strict=True) if v in keep}
            draft.x = replace(says, ticks=kept)
        room = 0.9 * width
        label = _points.broken(self.trial.asked.data.label(self.trial.dose), room)
        ends = self._moved(low, -0.05), self._moved(high, 0.05)
        if not self.draft.x.log and "min" not in says.said:
            ends = (min(low, 0.0), ends[1])
        most_ = 8 if len(self.panels) == 1 else 4
        draft.axis(ax, "x", low, high, label, most=most_, grid=False)
        draft.x = says
        left, right = sorted(ax.get_xlim())
        left, right = min(left, ends[0]), max(right, ends[1])
        if self.draft.x.log or "min" in says.said:
            pass
        elif low >= 0:
            left = -0.04 * (right - max(left, 0))
        self.right = right
        if self.beside:
            self.beside_at = self._moved(right, 0.09)
            right = self._moved(right, 0.18)
        ax.set_xlim(*((right, left) if says.reverse else (left, right)))

    # ---- everything else

    def draw(self) -> None:
        draft = self.draft
        across, down = draft.grid(len(self.panels))
        width = 0.72 * 72 * draft.size[0] / across
        names = max(wide(n) for n in [*self.names, "Number of subjects"])
        self.table = across == 1 and names < 0.35 * 72 * draft.size[0]
        height = 0.7 * 72 * draft.size[1] / down
        self._places()
        axes = draft.page([_points.broken(p, width) for p in self.panels])
        label = f"{self.trial.label}, {self.level}"
        low, high = self._ends()
        for p, ax in enumerate(axes):
            self._axis(ax, width)
            draft.axis(
                ax, "y", low, high, _points.broken(label, height), most=6,
                percent=self.trial.event is not None,
            )  # fmt: skip
            if self.beside:
                ax.axvline(self.right, color=HAIR, lw=0.8, zorder=1)
                put(ax, self.beside, self.beside_at, 0, 0, -9 - SIZE / 2, up="axes")
            here = [s for s in self.series if s.panel == p]
            if self.single:
                self._subjects(ax, p)
            for i, one in enumerate(here):
                self._one(ax, i, one)
            self._below(ax, here)
        self._say()

    def _ends(self) -> tuple[float, float]:
        values = [v for one in self.series for s in one.spots
                  for v in (s.value, s.low, s.high)]  # fmt: skip
        for one in self.series:
            if one.curve is not None:
                values += [
                    v for part in one.curve[1:] for v in (part.min(), part.max())
                ]
        if self.single:
            values += self.trial.y[self.trial.shown].tolist()
        values = [float(v) for v in values if np.isfinite(v)]
        if self.trial.event is not None:
            values.append(0.0)
        return (min(values), max(values)) if values else (0.0, 1.0)

    def _x(self, dose: float) -> float:
        return self.at[dose] if dose == dose else self.beside_at

    def _subjects(self, ax: Any, panel: int) -> None:
        trial = self.trial
        rows = np.flatnonzero(trial.shown & (trial.panel == panel))
        look = point_look("o", SOFT, False) | {
            "markersize": 3.2, "markeredgewidth": 0.6, "alpha": 0.55, "zorder": 2,
        }  # fmt: skip
        if len(rows):
            x = [self._x(d) for d in trial.d[rows].tolist()]
            self.draft.points(ax, "subjects", x, trial.y[rows], look)
        self.draft.count("subjects", len(rows))

    def _one(self, ax: Any, i: int, one: Series) -> None:
        style = self.styles[one.name]
        many = len(self.names)
        by = (i - (many - 1) / 2) * min(0.02, 0.07 / many)
        look = _look(style, many == 1)
        inside = [s for s in one.spots if s.dose == s.dose]
        if one.curve is not None:
            at, up, low, high = one.curve
            ax.plot(at, up, color=style.line, ls=style.dash, zorder=2.4)
            if np.isfinite(low).all():
                ax.fill_between(at, low, high, color=style.line, alpha=0.14, lw=0)
        elif self.fit is None:
            x = [self._moved(self._x(s.dose), by) for s in inside]
            line: Any = {"color": style.line, "ls": style.dash, "lw": 1.0}
            ax.plot(x, [s.value for s in inside], zorder=2.3, **line)
        for s in one.spots:
            x_ = self._moved(self._x(s.dose), by)
            tip = f"{one.name}, {self.beside if s.dose != s.dose else f'{s.dose:g}'}: "
            tip += f"{s.value:.3g}, n = {s.n}"
            self.draft.points(ax, "doses", [x_], [s.value], look, tip)
            self.draft.count("doses", 1)
            if np.isfinite([s.low, s.high]).all():
                (bar,) = ax.plot(
                    [x_, x_], [s.low, s.high], color=style.line, lw=1.0, zorder=2.6,
                    marker="_", markersize=CAP, markeredgewidth=1.0,
                )  # fmt: skip
                self.draft.tag(bar, "bars")
                self.draft.count("bars", 2)
            half = one.half or (np.nan, np.nan, np.nan)
            self.rows.append(
                {
                    "panel": self.panels[one.panel], "group": one.name,
                    "dose": s.dose, "apart": self.beside if s.dose != s.dose else "",
                    "n": s.n, "value": s.value, "low": s.low, "high": s.high,
                }
                | (dict(zip(HALF, half, strict=True)) if self.fit else {})
            )  # fmt: skip

    def _below(self, ax: Any, here: Sequence[Series]) -> None:
        """How many subjects each symbol stands for."""
        if self.words.get("numbers_below") is False:
            return
        at = [*self.at.values()] + ([self.beside_at] if self.beside else [])
        doses = [*self.at] + ([np.nan] if self.beside else [])
        known = [_axes.plain_text(d, self.draft.mark) for d in self.at] + [self.beside]
        known = known[: len(at)]
        rows = {}
        for one in here:
            n = {self._x(s.dose): str(s.n) for s in one.spots}
            rows[one.name if len(here) > 1 else "n"] = [
                n.get(self._x(d), "0") for d in doses
            ]
        if self.table and self.roomy:
            rows_below(ax, {"Number of subjects" if len(here) > 1 else "": rows}, at)
            return
        for name, texts in rows.items():
            head = self.panels[here[0].panel]
            who = _who(name if len(here) > 1 else "", head)
            counts = ", ".join(
                f"{t} ({name})" for name, t in zip(known, texts, strict=True)
            )
            self.draft.note(f"n (dose){who}: {counts}.")

    def _say(self) -> None:
        kind = "t interval" if self.trial.event is None else "Wilson"
        self.draft.note(f"Error bars = {self.level} ({kind}).")
        if any(s.curve is not None for s in self.series):
            assert self.fit is not None
            text = f"Curve = {FITS[self.fit]} model with {self.level} for the mean"
            here = len(self.panels) > 1 or len(self.series) == 1
            if here or prints(self.numbers, "ed50"):
                text += ". ED50 = dose with 50% of the maximum effect"
            if here:
                each = [
                    self._half(s)
                    + _who(s.name, self.panels[s.panel]).replace(" of ", " for ", 1)
                    for s in self.series
                    if s.half is not None
                ]
                text += f": {'; '.join(each)}"
            self.draft.note(text + ".")
        for why, whose in self.trial.no_curve.items():
            names = "; ".join(w.removeprefix(" of ") for w in whose if w)
            self.draft.note(f"No curve{' for ' + names if names else ''}: {why}.")
        if self.zero is not None:
            self.draft.note("Dose 0 is placed at the left end of the log axis.")
        if self.single:
            self.draft.note("Gray points = individual subjects.")

    def _half(self, one: Series) -> str:
        assert one.half is not None
        text = _points.with_interval(self.draft, *one.half, _points.digits(one.half[0]))
        return text.replace("(", f"({self.level} ")

    def legend(self, label: str) -> None:
        if not self.draft.tells(self.names):
            _points.no_table(self.numbers)
            return
        known, needs = {}, {}
        if self.fit is None:
            needs["ed50"] = 'fit=, such as fit="emax"'
        elif len(self.panels) > 1:
            needs["ed50"] = "one plot, not panels="
        else:
            halves = [s.half for s in self.series]
            places = _points.digits(*(h[0] for h in halves if h is not None))
            texts = [
                "NE" if h is None else _points.with_interval(self.draft, *h, places)
                for h in halves
            ]
            head = f"ED50 ({self.level})"
            known["ed50"] = [estimates("ed50", head, texts, halves, places)]
        many = len(self.names)
        heads, cells = beside_names(self.draft, self.numbers, known, needs, many)
        entries = []
        for name, beside in zip(self.names, cells, strict=True):
            style = self.styles[name]
            look = {**_look(style, False), "linestyle": style.dash}
            entries.append(Entry(name, "line", look, beside))
        self.need = _points.small_table(self.draft, entries, heads, label)


def _who(group: str, panel: str) -> str:
    """The words that tell one series from the others."""
    names = [n for n in (panel, group) if n and n != _points.EVERYBODY]
    return f" of {', '.join(names)}" if names else ""


def _look(style: Style, alone: bool) -> dict[str, Any]:
    full = alone or style.own or style.place % 2 == 0
    look = point_look(style.marker, style.line, full)
    return look | {"zorder": 3.2, "markeredgecolor": look["markeredgecolor"] or INK}


def _fits(places: Sequence[float], widths: Sequence[float], gap: float) -> bool:
    """Can all texts stand under their marks?"""
    order = np.argsort(places)
    at, half = np.asarray(places)[order], np.asarray(widths)[order] / 2
    return bool((np.diff(at) >= half[1:] + half[:-1] + gap).all())
