"""Laboratory values: baseline and the highest, lowest or last value after it."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from operator import attrgetter
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Floats, Mask
from .._errors import InputError, one_of
from . import _points, _read
from ._base import Draft
from ._colors import styles
from ._layout import EVERYBODY
from ._limits import limit
from ._parts import parts_of
from ._spec import Axis, Entry, Mark, Panel, PartNote, Ref, Results, Spec, no_values
from .figure import Figure, of_study
from .scatter import LOOKS, _heaps

LIMIT = {"low": "lln", "high": "uln"}
"""What a subject became, and the limit of it."""
TAKE = {"highest": "Highest", "lowest": "Lowest", "last": "Last"}


@of_study
def shift(
    data: IntoDataFrame | None = None,
    y: str | None = None,
    *,
    baseline: str | Mapping[str, Any] | None = None,
    per_subject: Literal["highest", "lowest", "last"] = "highest",
    time: str | None = None,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    lln: str | float | None = None,
    uln: str | float | None = None,
    multiples: bool = False,
    changes: float | Sequence[float] = (),
    label_points: str | Sequence[str] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw the value at baseline against a later value of each subject.

    Points above the thin line are increases. With ``lln`` and ``uln``, the figure
    counts the subjects who became low or high. Both axes are the same: what
    ``.x_axis(scale="log")`` says holds for both.

    To change a part, call the method with its name: ``.reflines(visible=False)``,
    ``.add_stats("high")``, ``.points(markersize=4)``.

    Args:
        data: Data frame with one row for each subject, test and visit. Select a test
            with ``where={"PARAMCD": "ALT"}``, or use ``panels`` for one plot each.
        y: Variable with the measured values, for example ``"AVAL"``. Its label is used
            for both axes, so include the unit in ``labels``.
        baseline: Baseline value of each subject: a variable such as ``"BASE"``, or the
            rows that hold it, such as ``baseline={"AVISIT": "Baseline"}``.
        per_subject: Later value to show: ``"highest"``, ``"lowest"`` or ``"last"``.
        time: Variable with the day or the number of the visit, for example ``"ADY"``.
            Required for ``per_subject="last"``. If ``baseline`` selects rows, only
            later values are then used.
        by: Variable with the groups, for example ``"TRT01A"``.
        id: Variable that identifies the subject. Without it, each row counts as one.
        where: Selects rows, for example ``where={"PARAMCD": "ALT"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        lln: Lower limit of normal, a number or a variable, for example ``lln=2.1``. The
            figure then shows how many of those who were not low became low.
        uln: Upper limit of normal, for example ``uln="ANRHI"``. If a limit differs
            between subjects, a band covers the range of the limits.
        multiples: If ``True``, divides the values of each subject by their upper limit
            of normal, so that 2 means twice the limit. Requires ``uln``.
        changes: Dotted lines at the same change for all subjects, for example
            ``changes=[-20, 20]``.
        label_points: Subjects with their id beside the point, for example
            ``label_points=["1015", "1022"]``. Requires ``id``. With ``panels``, in each
            plot.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels, for example
            ``{"ARM": ["Placebo", "Low Dose"]}``.
        labels: Labels for your variables, for example ``{"AVAL": "ALT (U/L)"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or a subject has
            several values at baseline.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> labs = pd.DataFrame(
        ...     {"id": [1, 1, 2, 2], "alt": [20, 55, 30, 28], "base": [18, 18, 31, 31]}
        ... )
        >>> plot = ts.plot.shift(labs, "alt", id="id", baseline="base", uln=40)
        >>> plot.numbers["later"].to_list()
        [55.0, 30.0]
    """
    one_of(per_subject, tuple(TAKE), "per_subject")
    if per_subject == "last" and time is None:
        raise InputError(
            'shift(): per_subject="last" needs time=, the day of each value.'
        )
    if multiples and uln is None:
        raise InputError("shift(): multiples=True needs uln=, the upper limit.")
    data, y = _read.split_first(data, y)
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels,
    }  # fmt: skip
    asked = _read.question("shift", data, words)
    y = _read.column(asked, y, 'y, such as "result".')
    chart = _Shift(asked, panels, per_subject, {"lln": lln, "uln": uln})
    chart.changes = _changes(changes)
    chart.read(y, baseline, time)
    if multiples:
        chart.divide()
    chart.name(label_points)
    return Figure._of(chart.spec(asked.data.label(y)))


def _changes(said: Any) -> tuple[float, ...]:
    many = [said] if isinstance(said, int | float) else said
    ok = isinstance(many, list | tuple) and all(
        isinstance(v, int | float) and not isinstance(v, bool) and v for v in many
    )
    if not ok:
        raise InputError(
            "changes=: write a number other than 0, or a list of them: [-20, 20], "
            f"not {said!r}."
        )
    return tuple(sorted(float(v) for v in many))


@dataclass(frozen=True)
class _Pair:
    """One point: a subject, or a subject in one panel."""

    name: str
    panel: str
    group: str
    baseline: float
    later: float
    lln: float
    """The limits of normal of this subject, ``nan`` if there is none."""
    uln: float
    lowest: float
    """The lowest and the highest value after baseline, whichever is drawn."""
    highest: float


class _Shift:
    """The subjects with both values, and what is known about them."""

    changes: tuple[float, ...] = ()
    unit = ""
    named: Sequence[str] | None = None
    """The subjects with their names. ``None``: nobody asked for names."""

    def __init__(
        self, asked: Ask, panels: Any, per_subject: str, limits: Mapping[str, Any]
    ) -> None:
        self.asked, self.per_subject, self.limits = asked, per_subject, limits
        self.draft = Draft(asked.people.notes)
        self.names, self.group = _points.single_groups(asked)
        if not asked.people.by:
            self.names = [EVERYBODY]
        self.panels, self.panel = _points.row_panels(asked, panels, self.draft)
        self.look = styles(self.names, places=asked.people.places)
        self.pairs: list[_Pair] = []

    # ---- what is read

    def read(self, column: str, baseline: Any, time: str | None) -> None:
        asked, subject = self.asked, self.asked.rows.subject
        data = asked.data
        y = data.finite(column, "y")
        day = np.zeros(len(y))
        if time is not None:
            day = data.floats(data.need(time, "time="), "time=")
        lln, uln = (limit(data, w, self.limits[w]) for w in ("lln", "uln"))
        first, later = self._baseline(baseline, y)
        use = (subject >= 0) & (self.group >= 0) & (self.panel >= 0)
        who = _read.subject_names(asked)
        reasons = {"with no baseline value": 0, "with no later value": 0}
        seen = np.unique(np.column_stack([self.panel[use], subject[use]]), axis=0)
        for p, s in seen.tolist():
            rows = use & (self.panel == p) & (subject == s)
            begin = _one(first[rows], who[s], "baseline value")
            after = rows & later & ~np.isnan(y)
            if time is not None and isinstance(baseline, Mapping):
                began = day[rows & ~later]
                after &= day > (began.max() if len(began) else -np.inf)
            if np.isnan(begin) or not after.any():
                reasons[[*reasons][int(not np.isnan(begin))]] += 1
                continue
            place = _place(y, day, after, self.per_subject)
            self.pairs.append(
                _Pair(
                    who[s], self.panels[p], self.names[self.group[place]], begin,
                    float(y[place]), _one(lln[rows], who[s], "lower limit"),
                    _one(uln[rows], who[s], "upper limit"),
                    float(y[after].min()), float(y[after].max()),
                )
            )  # fmt: skip
        self._say_lost(use, reasons, len(seen))

    def _baseline(self, baseline: Any, y: Floats) -> tuple[Floats, Mask]:
        """The baseline value in its rows, and which rows are later values."""
        data = self.asked.data
        if isinstance(baseline, Mapping):
            rows = data.where(baseline, "baseline=")
            return np.where(rows, y, np.nan), ~rows
        if baseline is None:
            raise InputError(
                'shift(): baseline= is the variable with the baseline value, "base", '
                'or says which rows have it: {"visit": "Baseline"}.'
            )
        column = data.need(baseline, "baseline=")
        return data.finite(column, "baseline="), np.ones(data.count, bool)

    def _say_lost(self, use: Mask, reasons: dict[str, int], pairs: int) -> None:
        """Without panels, count subjects. With them, one counts in each panel."""
        inside = _read.in_groups(self.asked)
        here = np.zeros(self.asked.people.count, bool)
        here[self.asked.rows.subject[use]] = True
        none = {"with no row in the data": int((inside & ~here).sum())}
        if pairs == int(here.sum()):
            self.draft.note(_read.not_shown(int(inside.sum()), none | reasons))
            return
        self.draft.note(_read.not_shown(int(inside.sum()), none))
        if gone := {k: n for k, n in reasons.items() if n}:
            why = ", ".join(f"{n} {reason}" for reason, n in gone.items())
            self.draft.note(
                f"In all panels combined, {sum(gone.values())} points are missing: "
                f"{why}."
            )

    def divide(self) -> None:
        """Multiples of the upper limit of each subject."""
        some = [p for p in self.pairs if p.uln > 0]
        if lost := len(self.pairs) - len(some):
            self.draft.note(f"Not shown: {lost} with no upper limit.")
        self.pairs = [
            replace(p, uln=1.0, **{
                k: getattr(p, k) / p.uln
                for k in ("baseline", "later", "lln", "lowest", "highest")
            })
            for p in some
        ]  # fmt: skip
        self.unit = " (times the upper limit)"

    def name(self, said: Any) -> None:
        drawn = {p.name for p in self.pairs}
        self.named = _points.named_subjects(self.asked, said, drawn, self.draft.note)

    # ---- the figure

    def spec(self, label: str) -> Spec:
        label += self.unit
        axis = self._axis()
        x = replace(axis, label=f"{label} at baseline")
        y = replace(axis, label=f"{TAKE[self.per_subject]} {label} after baseline")
        heaps = {
            (panel, name): self._heaps(panel, name)
            for panel in self.panels for name in self.names
        }  # fmt: skip
        most = max((int(n.max()) for _, _, n in heaps.values() if len(n)), default=0)
        panels = []
        for panel in self.panels:
            marks = [
                m for name in self.names
                for m in self._symbols(name, *heaps[panel, name], most)
            ]  # fmt: skip
            lines = self._lines(axis) if marks else [no_values(x, y)]
            marks += _points.name_marks(
                _points.Named(p.baseline, p.later, p.group, p.name)
                for p in self.pairs if p.panel == panel and p.name in (self.named or ())
            )  # fmt: skip
            panels.append(Panel(panel, (*lines, *marks), x, y, square=True))
        ends = {w: self._ends(w) for w in ("lln", "uln")}
        refs = [Ref(a, at) for at in ends.values() if at for a in "xy"]
        title = _points.by_label(self.asked)
        many = _read.people_text(len({p.name for p in self.pairs}))
        return Spec(
            "shift", parts_of("shift"), tuple(panels), groups=tuple(self.names),
            entries=tuple(
                Entry(name, "points", name, {"color": self.look[name].line,
                      "marker": self.look[name].marker, "markersize": LOOKS[0][1]})
                for name in self.names
            ),
            results=self._results(), notes=tuple(self.draft.notes),
            alt=f"{TAKE[self.per_subject]} {label} after baseline versus baseline, "
                f"{many}",
            numbers=self._numbers(), statistics=self._statistics(),
            data=self.asked.data, refs=tuple(refs),
            needs={} if self.named is not None else {
                "data_labels": _points.NO_NAMES.format("shift")
            },
            part_notes=tuple(self._part_notes(ends, most)),
            legend_title="" if title == " and ".join(self.asked.people.by) else title,
            wide=4.8 if len(self.panels) == 1 else 0.0,
        )  # fmt: skip

    def _axis(self) -> Axis:
        """Both axes go from the lowest to the highest value and limit."""
        seen = [v for p in self.pairs for v in (p.baseline, p.later, p.lln, p.uln)
                if v == v] or [0.0, 1.0]  # fmt: skip
        least = min((v for v in seen if v > 0), default=1.0)
        return Axis(low=min(seen), high=max(seen), least=least, grid=True)

    def _of(self, panel: str, group: str) -> list[_Pair]:
        return [p for p in self.pairs if (p.panel, p.group) == (panel, group)]

    def _ends(self, which: str) -> tuple[float, ...]:
        """The different limits: none, one, or the smallest and the largest."""
        found = sorted({v for p in self.pairs if (v := getattr(p, which)) == v})
        return tuple(found if len(found) < 2 else [found[0], found[-1]])

    # ---- what is drawn

    def _lines(self, axis: Axis) -> list[Mark]:
        """No change, and lines at the same change. On a log axis these are curves."""
        room = (axis.high - axis.low) * 0.5
        low, high = axis.low - room, axis.high + room
        at = np.linspace(low, high, 301)
        if high > 0:  # close enough for a log axis too
            at = np.union1d(at, np.geomspace(min(axis.least, high) / 10, high, 301))
        out = []
        for change in (0.0, *self.changes):
            if abs(change) >= axis.high - axis.low:
                raise InputError(
                    f"changes=: a change of {change:g} lies beyond the axes."
                )
            style = "dotted" if change else "solid"
            out.append(Mark("reflines", "line", at, at + change,
                            own={"linestyle": style}))  # fmt: skip
        return out

    def _heaps(self, panel: str, group: str) -> tuple[list[_Pair], Any, Any]:
        own = self._of(panel, group)
        x, y = (np.array([getattr(p, k) for p in own]) for k in ("baseline", "later"))
        return own, *_heaps(x, y)

    def _symbols(
        self, group: str, own: list[_Pair], first: Any, count: Any, most: int
    ) -> list[Mark]:
        """One symbol for each place. Its area shows how many subjects are there."""
        if not own:
            return []
        look = self.look[group]
        size, solid = next((s, a) for n, s, a in LOOKS if len(self.pairs) <= n)
        order = np.argsort(-count, kind="stable")  # the large ones lie below
        some = [own[i] for i in first[order]]
        tips = [
            f"{p.name}: {p.baseline:g} to {p.later:g}" + f" ({n} points)" * int(n > 1)
            for p, n in zip(some, count[order], strict=True)
        ]
        area = 1 + (min(most, 18) - 1) * (count[order] - 1) / max(most - 1, 1)
        return [
            Mark("points", "points", np.array([p.baseline for p in some]),
                 np.array([p.later for p in some]), group=group,
                 own={"color": look.line, "marker": look.marker, "markersize": size,
                      "alpha": solid},
                 texts=tips if len(self.pairs) <= _points.CLOSE else (),
                 sizes=np.sqrt(area))
        ]  # fmt: skip

    # ---- texts and numbers

    def _part_notes(self, ends: Mapping[str, Any], most: int) -> list[PartNote]:
        """What the lines are, with their numbers."""
        out = [PartNote("reflines", "Thin line = no change.")]
        if self.changes:
            many = [_points.short(v) for v in self.changes]
            line = "Dotted lines" if len(many) > 1 else "Dotted line"
            out.append(PartNote("reflines", f"{line} = change by "
                                            f"{' and '.join(many)}."))  # fmt: skip
        for which, name in (("lln", "lower"), ("uln", "upper")):
            at = [_points.short(v) for v in ends[which]]
            what = f"{name} limit of normal ({' to '.join(at)})."
            if len(at) == 1:
                out.append(PartNote("reflines", f"Dashed line = {what}"))
            elif at:
                out.append(
                    PartNote(
                        "shading", f"Shaded = {what} Each subject is compared with its "
                        "own limit.",
                    )
                )  # fmt: skip
        if most > 1:
            up = "2 points" if most == 2 else f"up to {most} points"
            text = f"Larger symbols = {up} at the same position."
            out.append(PartNote("points", text))
        return out

    def _became(self, pairs: Sequence[_Pair], which: str) -> tuple[int, int]:
        """How many went over their own limit, and how many could.

        Each side is counted at its own end of the values, also if the other end is
        drawn. With the last value, only that one counts.
        """
        sign, end = (1, "highest") if which == "high" else (-1, "lowest")
        end = "later" if self.per_subject == "last" else end
        limit_ = attrgetter(LIMIT[which])
        known = [p for p in pairs if limit_(p) == limit_(p)]
        could = [p for p in known if sign * (p.baseline - limit_(p)) <= 0]
        went = [p for p in could if sign * (getattr(p, end) - limit_(p)) > 0]
        return len(went), len(could)

    def _results(self) -> Results:
        have = [w for w in ("high", "low") if self.limits[LIMIT[w]] is not None]
        texts = {}
        for panel in self.panels:
            for name in self.names:
                own = self._of(panel, name)
                if not own and len(self.panels) > 1:
                    continue  # a group that is not in this panel
                texts[panel, name] = {"n": str(len(own))}
                for w in have:
                    went, could = self._became(own, w)
                    texts[panel, name][w] = f"{went} of {could}"
        about = {}
        for w, side, other in (("high", "above", "upper"), ("low", "below", "lower")):
            if w in have:
                end = self.per_subject if self.per_subject == "last" else f"{w}est"
                about[
                    f"Became {w} = {end} value after baseline {side} the {other} "
                    f"limit, among subjects not {side} it at baseline."
                ] = (w,)
        for note in about:
            self.draft.note(note)
        return Results(
            {"n": "n"} | {w: f"Became {w}" for w in have}, texts,
            ("n", *have) if self.pairs else (),
            {w: f"{LIMIT[w]}=, the limit" for w in LIMIT if w not in have}, about,
        )  # fmt: skip

    def _statistics(self) -> list[dict[str, Any]]:
        """The rows of ``.results``: who became high or low, and who could."""
        out = []
        for panel in self.panels:
            for name in self.names:
                own = self._of(panel, name)
                found = {"n": len(own)}
                for w in ("high", "low"):
                    if self.limits[LIMIT[w]] is not None:
                        found[w], found[f"{w} of"] = self._became(own, w)
                out += [
                    {"panel": panel, "group": name, "statistic": k, "value": float(n),
                     "text": str(n), "versus": None, "method": None}
                    for k, n in found.items()
                ]  # fmt: skip
        return out

    def _numbers(self) -> list[dict[str, Any]]:
        def known(v: float) -> float | None:
            return v if v == v else None

        return [
            {
                "panel": p.panel, "group": p.group, "subject": p.name,
                "baseline": p.baseline, "later": p.later, "lln": known(p.lln),
                "uln": known(p.uln), "lowest": p.lowest, "highest": p.highest,
            }
            for p in self.pairs
        ]  # fmt: skip


def _one(values: Floats, who: str, what: str) -> float:
    """The one value that all these rows have."""
    different = np.unique(values[~np.isnan(values)])
    if len(different) > 1:
        raise InputError(
            f"Subject {who} has more than one {what}: {different[0]:g} and "
            f"{different[1]:g}. Choose one test with where=, or one plot for each with "
            "panels=."
        )
    return float(different[0]) if len(different) else np.nan


def _place(y: Floats, day: Floats, rows: Mask, per_subject: str) -> int:
    """The row with the value to show."""
    key = {"highest": y, "lowest": -y, "last": day}[per_subject]
    found = np.flatnonzero(rows)
    key = np.where(np.isnan(key[found]), -np.inf, key[found])
    best = found[key == key.max()]
    if per_subject == "last" and len(np.unique(y[best])) > 1:
        raise InputError(
            'per_subject="last": a subject has two values at its last time. Choose one '
            "of them with where=."
        )
    return int(best[0])
