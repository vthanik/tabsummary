"""The mean or the percent at each dose, with a fitted curve if you ask for one."""

from __future__ import annotations

import textwrap
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._add_survival import every_condition
from .._ask import Ask, event_of
from .._data import Floats, Mask, text_of
from .._errors import InputError, one_of
from ..stat._input import confidence_level
from . import _points, _read
from ._base import Draft
from ._cells import WIDTH
from ._colors import INK, styles
from ._layout import EVERYBODY
from ._own import Source, both_names
from ._parts import parts_of
from ._spec import (
    Axis,
    Below,
    Entry,
    Mark,
    Panel,
    PartNote,
    Ref,
    Results,
    Spec,
    no_values,
)
from ._visits import joined_label
from .figure import Figure, of_study
from .means import STEP

FITS = {"emax": "Emax", "sigmoid emax": "Sigmoid Emax"}
ESTIMATES = {"e0": "E0", "emax": "Emax", "ed50": "ED50", "hill": "Hill"}
ENDS = ("", " ci low", " ci high")
Three = tuple[float, float, float]


@of_study
def dose_response(
    data: IntoDataFrame | None = None,
    y: str | None = None,
    *,
    x: str | None = None,
    event: Mapping[str, Any] | None = None,
    empty: Literal["no"] | None = None,
    fit: Literal["emax", "sigmoid emax"] | None = None,
    apart: Mapping[str, Any] | None = None,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    confidence: float = 0.95,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw the response at each dose, with an optional Emax curve.

    Each point is a mean with its confidence interval, or the percent with an event. The
    number of subjects stands below the axis. To change a part, call the method with its
    name: ``.x_axis(scale="log")`` separates low doses, ``.bands(visible=False)``
    hides the confidence band.

    Args:
        data: Data frame with one row for each subject. If a subject has several rows,
            select one with ``where={"AVISIT": "Week 24"}``.
        y: Numeric variable, for example ``"CHG"``. The figure shows its mean at each
            dose. Leave it out if you use ``event``.
        x: Numeric variable with the dose, drawn to scale: ``0.5``, not ``"0.5 mg"``.
            Placebo is 0. Required.
        event: Condition that defines a response, for example ``event={"AVALC": "Y"}``
            or ``{"CHG": "<=-4"}``. The figure then shows the percent with a response at
            each dose instead of a mean. Not available with ``y`` or ``fit``.
        empty: Meaning of an empty cell in the variable of ``event``. ``"no"``: no
            response, and the subject stays in the denominator. Default: unknown, and
            the subject is excluded.
        fit: Dose-response model, fitted to the individual values: ``"emax"`` or
            ``"sigmoid emax"``. Default: none, with straight lines between the means.
        apart: Condition for subjects without a place on the dose axis, such as an
            active control, for example ``apart={"drug": "Metformin"}``. They stand at
            the right, behind a line, and are not part of the fit. Their dose may be
            empty.
        by: Variable with the groups, for example ``"SEX"``. Each has its own curve.
        id: Variable that identifies the subject. It is then checked that each subject
            has one row.
        where: Selects rows, for example ``where={"AVISIT": "Week 24"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        confidence: Confidence level, between 0 and 1. Means use the t distribution,
            percentages the Wilson method.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a group of all subjects, for example ``"All patients"``.
        labels: Labels for your variables, for example ``{"DOSE": "Dose (mg)"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, a dose is not a
            number, or a subject has several rows.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> trial = pd.DataFrame({"dose": [0, 0, 5, 5], "change": [1, 2, 4, 6]})
        >>> plot = ts.plot.dose_response(trial, "change", x="dose")
        >>> plot.numbers["value"].to_list()
        [1.5, 5.0]
    """
    level = confidence_level(confidence)
    data, y = _read.split_first(data, y)
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "total": total, "labels": labels,
    }  # fmt: skip
    asked = _read.question("dose_response", data, words)
    if y is None and event is None:
        raise InputError(
            'dose_response(): name the variable with the values, y="weight", or say '
            'who responded, event={"better": "yes"}.'
        )
    if y is not None and event is not None:
        raise InputError("dose_response(): write y= or event=, not both.")
    x = _read.column(asked, x, 'x=, such as x="dose".')
    if fit is not None:
        one_of(fit, FITS, "fit")
        if event is not None:
            raise InputError(
                "dose_response(): fit= needs numeric values, y=. There is no curve for "
                "percentages."
            )
    if event is None and empty is not None:
        raise InputError("dose_response(): empty= belongs to event=.")
    return _Doses(asked, x, y, event, empty, fit, apart, panels, level).figure()


@dataclass(frozen=True)
class _Spot:
    """One symbol: a group at one dose."""

    dose: float
    """``nan`` for those who stand apart."""
    n: int
    value: float
    low: float
    high: float


@dataclass(frozen=True)
class _Curve:
    """On the doses, with the limits of the mean."""

    linear: Floats
    log: Floats
    """The same from the lowest dose above 0, in steps for a log axis."""


@dataclass
class _Series:
    """A group in one panel."""

    panel: str
    group: str
    spots: list[_Spot] = field(default_factory=list)
    curve: _Curve | None = None
    found: dict[str, Three] = field(default_factory=dict)
    """The estimates of the model."""


class _Doses:
    """Who got which dose, and what came out."""

    def __init__(
        self, asked: Ask, x: str, y: str | None, event: Mapping[str, Any] | None,
        empty: str | None, fit: str | None, apart: Mapping[str, Any] | None,
        panels: Any, level: float,
    ) -> None:  # fmt: skip
        data = asked.data
        self.asked, self.x, self.fit, self.level = asked, x, fit, level
        self.ci = f"{100 * level:.10g}% CI"
        self.draft = Draft(asked.people.notes)
        self.word = "mean" if event is None else "percent"
        self.dose = data.finite(x, "x=")
        self.beside = np.zeros(data.count, bool)
        self.apart = ""
        if apart is not None:
            self.beside = data.where(apart, "apart=")
            self.apart = ", ".join(
                " or ".join(map(text_of, v)) if isinstance(v, list | tuple)
                else text_of(v) for v in apart.values()
            )  # fmt: skip
            self.dose = np.where(self.beside, np.nan, self.dose)
        if (self.dose < 0).any():
            raise InputError(f"x=: {x} has a dose below 0.")
        if event is None:
            assert y is not None
            what = data.label(y)
            self.y = data.finite(y, "y=")
            self.spread = f" ({self.ci})"
            self.label = joined_label(what, f"mean{self.spread}")
        else:
            happened, known, _ = event_of(data, event, empty)
            self.y = np.where(known, happened, np.nan)
            what = " and ".join(map(data.label, event))
            for text in every_condition(data, event):
                self.draft.note(text)
            self.spread = f", {self.ci}"
            self.label = f"Subjects with response (%){self.spread}"
            if empty and any((data.codes(n)[0] < 0).any() for n in event):
                self.draft.note("Missing values are counted as no event.")
        self.within = panels
        self.panels, panel = _points.row_panels(asked, panels, self.draft)
        subject = asked.rows.subject
        use = (subject >= 0) & (panel >= 0) & _read.in_groups(asked)[subject]
        no_dose = np.isnan(self.dose) & ~self.beside
        lost = {
            f"with missing {_read.in_text(data.label(x))}": no_dose,
            f"with missing {_read.in_text(what)}": np.isnan(self.y),
        }
        _points.say_missing(asked, self.draft, use, lost)
        self.shown = use & ~no_dose & ~np.isnan(self.y)
        _points.one_row_each(asked, np.flatnonzero(self.shown), panel)
        here = self.dose[self.shown & ~self.beside]
        self.doses = [float(d) for d in np.unique(here)]
        if not (self.shown & self.beside).any():
            self.apart = ""
        groups = self._groups()
        self.names = [name for name, _ in groups]
        self.no_curve: dict[str, list[str]] = {}
        self.series = [
            self._series(p, g, rows & (panel == i))
            for i, p in enumerate(self.panels) for g, rows in groups
        ]  # fmt: skip
        self.look = styles(self.names, places=asked.people.places)
        middle = (len(self.names) - 1) / 2
        self.aside = {g: (i - middle) * STEP for i, g in enumerate(self.names)}
        self._places()

    def _groups(self) -> list[tuple[str, Mask]]:
        """The groups. If each one has a single dose, the doses are the groups."""
        if not self.asked.people.by:
            return [(EVERYBODY, self.shown)]
        found = [
            (name, rows & self.shown)
            for name, _, rows in _points.all_groups(self.asked)
        ]
        doses = [np.unique(self.dose[rows & ~self.beside]) for _, rows in found]
        if len(found) > 1 and all(len(d) < 2 for d in doses):
            return [(EVERYBODY, self.shown)]
        return found

    @property
    def alone(self) -> bool:
        return self.names == [EVERYBODY]

    # ---- the numbers

    def _spot(self, rows: Mask, dose: float) -> _Spot:
        from ..stat.numbers import mean_ci
        from ..stat.shares import proportion

        y = self.y[rows]
        if self.word == "mean":
            answer, times = mean_ci(y, self.level), 1
        else:
            answer = proportion(float(y.sum()), len(y), confidence=self.level)
            times = 100
        three = (answer.estimate, answer.conf_low, answer.conf_high)
        a, b, c = (np.nan if v is None else times * float(v) for v in three)
        return _Spot(dose, len(y), a, b, c)

    def _series(self, panel: str, group: str, rows: Mask) -> _Series:
        out = _Series(panel, group)
        for dose in self.doses:
            if (here := rows & (self.dose == dose)).any():
                out.spots.append(self._spot(here, dose))
        if (here := rows & self.beside).any():
            out.spots.append(self._spot(here, np.nan))
        if self.fit is not None and out.spots:
            self._fit(out, rows & ~self.beside)
        return out

    def _fit(self, out: _Series, rows: Mask) -> None:
        from ..stat.other_models import emax

        y, d = self.y[rows], self.dose[rows]
        hill = self.fit == "sigmoid emax"
        who = ", ".join(v for v in (out.panel, out.group) if v not in ("", EVERYBODY))
        if len(np.unique(d)) < 3 + hill:
            self.no_curve.setdefault("too few doses", []).append(who)
            return
        found = emax(y, d, hill=hill, confidence=self.level)
        if not found.fit.converged:
            why = "the maximum effect cannot be estimated from these doses"
            self.no_curve.setdefault(why, []).append(who)
            return
        for text in found.notes:
            self.draft.note(text)

        def curve(at: Floats) -> Floats:
            rows = found.predict({"dose": at.tolist()})
            return np.array(
                [(x, r.estimate, r.conf_low, r.conf_high)
                 for x, r in zip(at, rows, strict=True)], float,
            ).T  # fmt: skip

        high = float(d.max())
        out.curve = _Curve(
            curve(np.linspace(float(d.min()), high, 201)),
            curve(np.geomspace(float(d[d > 0].min()), high, 201)),
        )
        for row in found.estimates:
            three = (row.estimate, row.conf_low, row.conf_high)
            a, b, c = (np.nan if v is None else float(v) for v in three)
            out.found[row.columns[0].lower()] = a, b, c

    # ---- the axis of the doses

    def _places(self) -> None:
        """Those who stand apart have a place behind the highest dose, on each scale.

        Its distance has room for their name.
        """
        doses = self.doses or [0.0, 1.0]
        above = [d for d in doses if d > 0]
        self.on_log: dict[float, float] = {}
        if doses[0] == 0 and above:
            step = above[1] / above[0] if len(above) > 1 else 2.0
            self.on_log[0.0] = above[0] / float(np.clip(step, 2, 10))
        self.name = "\n".join(textwrap.wrap(self.apart, 9, break_long_words=False))
        self.at, self.line = doses[-1], doses[-1]
        if not self.apart:
            return
        wide = WIDTH / (2 if len(self.panels) == 1 else min(len(self.panels), 3))
        half = 2.8 * max(map(len, self.name.split("\n")))
        share = max(0.12, (half + 18) / wide)
        top = doses[-1]
        self.at = top + share * (top or 1.0)
        self.line = top + share / 2 * (top or 1.0)
        if above:
            low = self.on_log.get(0.0, above[0])
            long = np.log(top / low) or 1.0
            self.on_log[self.at] = float(top * np.exp(share * long))
            self.on_log[self.line] = float(top * np.exp(share / 2 * long))

    def _x(self, dose: float) -> float:
        return dose if dose == dose else self.at

    def _x_axis(self) -> Axis:
        doses = self.doses
        places = {f"{d:.10g}": d for d in doses}
        ticks: list[Any] = [*doses]
        if self.apart:
            places |= {self.apart: self.at, self.name: self.at}
            ticks.append(self.name)
        return Axis(
            self.asked.data.label(self.x), low=doses[0] if doses else 0.0,
            high=self.at, ticks=ticks or None, places=places,
            thin=len(ticks) > 1, on_log=self.on_log,
            no_log="" if any(doses) else "it needs a dose above 0.",
        )  # fmt: skip

    def _y_axis(self) -> Axis:
        """The intervals and the band have room only while they are shown.

        A very wide band gets no more than half of the axis on either side.
        """
        percent = self.word == "percent"
        spots = [s for one in self.series for s in one.spots]
        values = [s.value for s in spots] + [0.0] * percent
        if not spots:
            return Axis(self.label, high=100.0 if percent else 1.0, grid=True,
                        spread=self.spread)  # fmt: skip
        ends = [v for s in spots for v in (s.low, s.high) if np.isfinite(v)]
        reach = {"error_bars": (min(ends), max(ends))} if ends else {}
        low, high = min([*values, *ends]), max([*values, *ends])
        room = (high - low) / 2
        for part, of in (("fit_lines", slice(1, 2)), ("bands", slice(2, 4))):
            seen = [one.curve.linear[of] for one in self.series if one.curve]
            seen = [v[np.isfinite(v)] for v in seen]
            if any(map(len, seen)):
                a, b = np.concatenate(seen).min(), np.concatenate(seen).max()
                reach[part] = max(float(a), low - room), min(float(b), high + room)
        return Axis(self.label, low=min(values), high=max(values), grid=True,
                    spread=self.spread,
                    percent=percent, reach=reach)  # fmt: skip

    # ---- the figure

    def figure(self) -> Figure:
        x, y = self._x_axis(), self._y_axis()
        panels = []
        for name in self.panels:
            here = [s for s in self.series if s.panel == name and s.spots]
            marks = [m for part in (self._curve, self._means) for s in here
                     for m in part(s)]  # fmt: skip
            panels.append(Panel(name, tuple(marks) or (no_values(x, y),), x, y))
        self._say()
        title = _points.by_label(self.asked)
        parts = parts_of("dose_response")
        parts["lines"] = self.fit is None
        spec = Spec(
            "dose_response", parts, tuple(panels), groups=tuple(self.names),
            entries=tuple(map(self._entry, self.names)),
            results=self._results(), below=self._below(),
            notes=tuple(self.draft.notes),
            alt=f"{self.label} by {x.label}, {int(self.shown.sum())} subjects",
            numbers=self._numbers(), statistics=self._statistics(),
            data=self.asked.data, refs=self._refs(), needs=self._needs(),
            part_notes=tuple(self._part_notes()),
            # Subjects of add_points() stand beside the interval. "": those of all.
            aside=self.aside | ({"": 0.0} if self.alone else {}),
            legend_title="" if title == " and ".join(self.asked.people.by) else title,
            named="fit_lines" if self.fit else "lines",
            wide=5.6 if len(self.panels) == 1 else 0.0,
        )  # fmt: skip
        return Figure._of(spec)._with(_own=self._source())

    def _source(self) -> Source:
        """Where ``add_points`` finds the dose and the group of a row."""
        groups = tuple(self.asked.people.by)
        by = both_names(groups) or None
        return Source(self.asked.data, self.x, by, self.within, groups=groups)

    def _needs(self) -> dict[str, str]:
        if self.fit is not None:
            return {}
        how = 'no curve was calculated. Write fit="emax" in dose_response().'
        return {"fit_lines": how, "bands": how}

    def _refs(self) -> tuple[Ref, ...]:
        """The line before those who stand apart, and 0 for a change."""
        out = []
        if self.apart:
            out.append(Ref("x", (self.line,), key="reflines-apart", quiet=True,
                           own={"linestyle": "dotted"}))  # fmt: skip
        values = [v for one in self.series for s in one.spots
                  for v in (s.value, s.low, s.high) if np.isfinite(v)]  # fmt: skip
        if values and min(values) < 0 < max(values):
            look = {"color": INK, "linestyle": "solid"}
            out.append(Ref("y", (0.0,), key="reflines-zero", own=look, quiet=True))
        return tuple(out)

    def _own(self, group: str) -> dict[str, Any]:
        look = self.look[group]
        return {"color": look.line, "linewidth": 1.4,
                "linestyle": "solid" if self.fit else look.linestyle}  # fmt: skip

    def _sign(self, group: str) -> dict[str, Any]:
        look = self.look[group]
        return {"color": look.line, "marker": look.marker, "markersize": 5.2}

    def _entry(self, group: str) -> Entry:
        # "All" says nothing beside the symbols of the single subjects.
        label = self.word.capitalize() if self.alone else group
        own = self._own(group) | self._sign(group)
        if self.fit and not any(s.curve for s in self.series):
            return Entry(label, "points", group, own)
        part = "fit_lines" if self.fit else "lines"
        return Entry(label, part, group, own, sign="points")

    def _curve(self, s: _Series) -> list[Mark]:
        if s.curve is None:
            return []
        own, out = self._own(s.group), []
        for only in ("linear", "log"):
            at, line, low, high = getattr(s.curve, only)
            if np.isfinite(low).all():
                out.append(Mark("bands", "area", at, low, y2=high, group=s.group,
                                own=own, only=only))  # fmt: skip
            out.append(Mark("fit_lines", "line", at, line, group=s.group, own=own,
                            only=only))  # fmt: skip
        return out

    def _means(self, s: _Series) -> list[Mark]:
        aside, of = self.aside[s.group], s.group
        at = np.array([self._x(v.dose) for v in s.spots])
        value, low, high = np.array([(v.value, v.low, v.high) for v in s.spots]).T
        some, inside = np.isfinite(low + high), at != self.at if self.apart else at >= 0
        return [
            Mark("lines", "line", at[inside], value[inside], group=of, aside=aside,
                 own=self._own(of) | {"linestyle": self.look[of].linestyle}),
            Mark("error_bars", "segments", at[some], low[some], at[some], high[some],
                 group=of, own={"color": self.look[of].line}, caps=5.0, aside=aside),
            Mark("points", "points", at, value, group=of, own=self._sign(of),
                 aside=aside, texts=[self._tip(s, v) for v in s.spots]),
        ]  # fmt: skip

    def _tip(self, s: _Series, v: _Spot) -> str:
        who = "" if self.alone else f"{s.group}, "
        dose = f"{v.dose:.10g}" if v.dose == v.dose else self.apart
        three = _points.with_interval(
            self.draft, v.value, v.low, v.high, _points.digits(v.value)
        )
        return f"{who}{dose}: {self.word} {three}, n = {v.n}"

    # ---- texts and numbers

    def _say(self) -> None:
        for why, whose in self.no_curve.items():
            names = "; ".join(filter(None, whose))
            self.draft.note(f"No curve{' for ' + names if names else ''}: {why}.")
        spots = [s for one in self.series for s in one.spots]
        if few := sum(not np.isfinite(s.low + s.high) for s in spots):
            what = "1 point has" if few == 1 else f"{few} points have"
            self.draft.note(f"{what} no error bar because of too few distinct values.")

    def _part_notes(self) -> list[PartNote]:
        kind = "t interval" if self.word == "mean" else "Wilson"
        out = [PartNote("error_bars", f"Error bars = {self.ci} ({kind}).")]
        if self.fit is not None:
            out += [PartNote("fit_lines", f"Curve = {FITS[self.fit]} model."),
                    PartNote("bands", f"Band = {self.ci} of the curve.")]  # fmt: skip
        return out

    def _below(self) -> Below:
        many = {
            (one.panel, one.group, self._x(s.dose)): s.n
            for one in self.series for s in one.spots
        }  # fmt: skip

        def count(_: str, panel: str, group: str, at: Sequence[float]) -> list[str]:
            return [str(many.get((panel, group, v), 0)) if many else "" for v in at]

        head = "n" if self.alone else "Number of subjects"
        return Below({"n": head}, count, tuple(self.names), ("n",), "subjects")

    def _texts(self, s: _Series) -> dict[str, str]:
        out = {}
        for name in self._estimates():
            all_ = [o.found[name][0] for o in self.series if name in o.found]
            three = s.found.get(name, (np.nan, np.nan, np.nan))
            places = _points.digits(*all_)
            out[name] = _points.with_interval(self.draft, *three, places)
            for end, v in zip(ENDS[1:], three[1:], strict=True):
                known = np.isfinite(v)
                out[name + end] = self.draft.number(v, places) if known else "NE"
        return out

    def _estimates(self) -> list[str]:
        """What the model estimates."""
        hill = self.fit == "sigmoid emax"
        return [n for n in ESTIMATES if self.fit and (hill or n != "hill")]

    def _results(self) -> Results:
        missing = dict.fromkeys(ESTIMATES, 'fit="emax"')
        missing["hill"] = 'fit="sigmoid emax"'
        have = self._estimates()
        about = {
            "ED50 = dose with 50% of the maximum effect.": ("ed50",),
            "E0 = effect at dose 0, Emax = maximum effect.": ("e0", "emax"),
        }
        if have:
            for note in about:
                self.draft.note(note)
        return Results(
            {n: f"{ESTIMATES[n]} ({self.ci})" for n in have},
            {(s.panel, s.group): self._texts(s) for s in self.series if s.spots},
            ("ed50",) if any(s.found for s in self.series) else (),
            {k: v for k, v in missing.items() if k not in have},
            about if have else {},
        )

    def _statistics(self) -> list[dict[str, Any]]:
        """The rows of ``.results``, not rounded, with the text that is printed."""
        out: list[dict[str, Any]] = []

        def add(s: _Series, x: Any, name: str, v: float, text: str, how: Any) -> None:
            out.append(
                {"panel": s.panel, "group": s.group, "x": x, "statistic": name,
                 "value": float(v) if np.isfinite(v) else None, "text": text,
                 "versus": None, "method": how}
            )  # fmt: skip

        kind = "t interval" if self.word == "mean" else "Wilson"
        for s in self.series:
            for v in s.spots:
                x = f"{v.dose:.10g}" if v.dose == v.dose else self.apart
                places = _points.digits(v.value)
                add(s, x, "n", v.n, str(v.n), None)
                for end, w in zip(ENDS, (v.value, v.low, v.high), strict=True):
                    text = self.draft.number(w, places) if np.isfinite(w) else "NE"
                    add(s, x, self.word + end, w, text, kind if end else None)
            texts = self._texts(s)
            for name, three in s.found.items():
                for end, w in zip(ENDS, three, strict=True):
                    how = f"{FITS[self.fit or 'emax']} model"
                    add(s, None, name + end, w, texts[name + end], how)
        return out

    def _numbers(self) -> list[dict[str, Any]]:
        """A row for each point."""

        def apart(s: _Spot) -> dict[str, str]:
            return {"apart": "" if s.dose == s.dose else self.apart}

        return [
            {"panel": one.panel, "group": one.group, "x": s.dose,
             **(apart(s) if self.apart else {}),
             "n": s.n, "statistic": self.word, "value": s.value, "low": s.low,
             "high": s.high}
            for one in self.series for s in one.spots
        ]  # fmt: skip
