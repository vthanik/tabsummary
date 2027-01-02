"""All events at once: how large each difference is, and its p-value."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._errors import InputError, nearest, one_of
from .._groups import Group, many
from .._print import rounded
from . import _axes, _points
from ._colors import INK, styles
from ._comparison import NOT_BESIDE, P
from ._decimals import p_printed
from ._parts import parts_of
from ._read import people_text
from ._spec import Axis, Entry, Mark, Panel, PartNote, Ref, Spec, no_values
from ._terms import (
    MEASURES,
    Count,
    Terms,
    drawn_effect,
    effect,
    effect_label,
    limits_of_effects,
    read_terms,
    reference_group,
)
from ._visits import group_name
from .dots import not_compared
from .figure import Figure, of_study

TESTS = {"fisher": "Fisher exact test", "chi-square": "Pearson chi-square test"}
EDGE = (
    "Triangle at the left or right edge = event in only one of the two groups, so "
    "there is no ratio."
)


@of_study
def volcano(
    data: IntoDataFrame | None = None,
    column: str | None = None,
    *,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    one_row_per_subject: bool = False,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    reference: str | None = None,
    tests: Literal["fisher", "chi-square"] = "fisher",
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    measure: Literal["difference", "risk ratio", "odds ratio"] = "difference",
    p_line: float | None = 0.05,
    label_points: int | str | Sequence[str] = 10,
    at_least: int | str | None = None,
    top: int | None = None,
    at_risk: Mapping[str, Mapping[str, Any]] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a volcano plot of events: the effect against the p-value.

    Each point is an event. Events at the right are more frequent than in the reference
    group, and events at the top have the smallest p-values.

    To change a part, call the method with its name: ``.points(markersize=4)`` draws
    smaller symbols, ``.data_labels(fontsize=7)`` smaller names, and
    ``.y_axis(scale="linear")`` an axis from 0 to 1.

    Args:
        data: Data frame with one row for each event. Subjects without an event are not
            in it, so the figure also needs all subjects, from ``ts.subject_data`` or
            with ``id`` and ``subject_data``.
        column: Variable with the events, for example ``"AEDECOD"``. A subject with the
            same event several times is counted once.
        by: Variable with the groups, for example ``"TRT01A"``.
        id: Variable that identifies the subject, for example ``"USUBJID"``.
        one_row_per_subject: ``True`` in place of ``id``, if each row of the data is one
            subject and no variable identifies the subject.
        where: Selects rows, for example ``where={"TRTEMFL": "Y"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        reference: The group that the others are compared with, for example
            ``"Placebo"``. Required, because the figure is itself a comparison. Each
            other group has its own color.
        tests: Test for the p-values, ``"fisher"`` or ``"chi-square"``. They are not
            adjusted for multiple testing.
        panels: Variable whose values each get a plot, for example ``"SEX"``.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        measure: How two groups are compared: ``"difference"`` of the percentages,
            ``"risk ratio"`` or ``"odds ratio"``.
        p_line: P-value of the dashed line. Events with a smaller p-value have filled
            symbols. ``None``: no line, and all symbols are filled.
        label_points: Events with their name beside the point: so many with the smallest
            p-values above the line, or a list of events.
        at_least: Shows only events that reach this frequency in at least one group:
            ``at_least="5%"``, or a number of subjects, ``at_least=10``.
        top: Shows only the most frequent events over all groups, ``top=8`` for eight
            of them. Those as frequent as the last one are shown too.
        at_risk: For events that only some subjects can have, for example
            ``{"Prostate cancer": {"SEX": "M"}}``.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels, for example
            ``{"TRT01A": ["Placebo", "High Dose"]}``.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a group with all subjects, for example ``"All patients"``.
        labels: Labels for your variables, for example ``{"SEX": "Sex"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or the data do not
            have the required rows.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"id": range(8), "arm": ["A", "B"] * 4})
        >>> events = pd.DataFrame({"id": [1, 3, 5, 7], "term": ["Rash"] * 4})
        >>> plot = ts.plot.volcano(
        ...     events, "term", id="id", by="arm", subject_data=people, reference="A"
        ... )
        >>> plot.numbers["estimate"].tolist()[1]
        100.0
    """
    one_of(measure, tuple(MEASURES), "measure")
    one_of(tests, tuple(TESTS), "tests")
    if reference is None:
        raise InputError(
            "volcano(): reference=: write the group that the others are compared with, "
            'for example reference="Placebo".'
        )
    number = isinstance(p_line, int | float) and not isinstance(p_line, bool)
    if p_line is not None and not (number and 0 < p_line < 1):
        raise InputError(f"p_line=: write a p-value such as 0.05, not {p_line!r}.")
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "total": total, "labels": labels, "panels": panels,
        "one_row_per_subject": one_row_per_subject,
    }  # fmt: skip
    terms, draft = read_terms(
        "volcano", data, column, words, at_least=at_least, top=top, at_risk=at_risk,
        line="event",
    )  # fmt: skip
    if panels in terms.asked.people.by:
        raise InputError(f"volcano(): {NOT_BESIDE}")
    once = "Each subject is counted once "
    row = f"{once}in each row and can be in more than one row."
    notes = [n.replace(row, f"{once}for each event.") for n in draft.notes]
    chart = _Volcano(terms, notes, reference, measure, tests, p_line)
    chart.name(label_points)
    return Figure._of(chart.spec())


@dataclass
class _Point:
    """One event in one comparison."""

    event: str
    panel: str
    group: str
    x: float
    """Infinite, up or down: a ratio with nobody in one of the two groups."""
    p: float
    full: bool
    """Is its p-value below the line?"""
    tip: str
    label: str = ""


class _Volcano:
    """All events with their comparisons."""

    def __init__(
        self, terms: Terms, notes: list[str], to: str, measure: str, test: str,
        p_line: float | None,
    ) -> None:  # fmt: skip
        self.terms, self.notes, self.p_line = terms, notes, p_line
        self.measure, self.test = measure, test
        self.ref, self.others = reference_group(terms, to)
        self.names = [group_name(g) for g in self.others]
        self.notes += not_compared(terms, self.ref, self.others)
        self.look = styles([group_name(g) for g in terms.groups],
                           places=terms.asked.people.places)  # fmt: skip
        self.points: list[_Point] = []
        self.numbers: list[dict[str, Any]] = []
        self.statistics: list[dict[str, Any]] = []
        self.listed = False
        self.nobody = self.every = self.few = self.unnamed = 0
        for term in terms.lines:
            for g in terms.groups:
                self._compare(term.panel, term.name, g, term.counts)

    @property
    def ratio(self) -> bool:
        return self.measure != "difference"

    # ---- numbers

    def _compare(
        self, panel: str, event: str, g: Group, counts: Mapping[str, Count]
    ) -> None:
        a, b, name = counts[g.key], counts[self.ref.key], group_name(g)
        x = p = float("nan")
        if g in self.others and a.n + b.n == 0:
            self.nobody += 1
        elif g in self.others and a.denominator and b.denominator:
            x = drawn_effect(self.measure, a, b, effect(self.measure, a, b, 0.95))[0]
            p = self._p(a, b)
            self.every += p != p
        where = {"panel": panel, "name": event, "group": name}
        found = {
            "n": a.n,
            "N": a.denominator,
            "percent": a.percent,
            "estimate": x,
            P: p,
        }
        self.numbers.append(where | {"p_value" if k == P else k: v
                                     for k, v in found.items()})  # fmt: skip
        places = 2 if self.ratio else 1
        texts = {
            "n": str(a.n), "N": str(a.denominator),
            "percent": rounded(a.percent, 1) if a.denominator else "",
            "estimate": rounded(x, places) if np.isfinite(x) else str(x),
            P: p_printed(p) if p == p else "",
        }  # fmt: skip
        self.statistics += [
            {**where, "statistic": self.measure if k == "estimate" else k,
             "value": float(v), "text": texts[k],
             "versus": group_name(self.ref) if k in ("estimate", P) else None,
             "method": TESTS[self.test] if k == P else None}
            for k, v in found.items() if v == v
        ]  # fmt: skip
        if p != p:
            return
        tip = ", ".join(
            f"{who} {c.n} of {c.denominator} ({rounded(c.percent, 1)}%)"
            for who, c in ((name, a), (group_name(self.ref), b))
        )
        if np.isfinite(x) and not (self.ratio and x == 0):
            tip += f", {self.measure} {texts['estimate']}"
        elif x == 0:
            x = -np.inf
        text = texts[P] if texts[P][0] in "<>" else f"= {texts[P]}"
        full = self.p_line is None or p < self.p_line
        self.points.append(
            _Point(event, panel, name, x, p, full, f"{tip}, p {text}")
        )  # fmt: skip

    def _p(self, a: Count, b: Count) -> float:
        from ..stat import shares  # it loads scipy, so not at the top

        call: Any = shares.fisher if self.test == "fisher" else shares.chi_square
        out = call([a.n, b.n], denominator=[a.denominator, b.denominator])
        self.few += "expected count below 5" in (out.note or "")
        return float("nan") if out.p_value is None else float(out.p_value)

    # ---- which events have a name

    def name(self, named: int | str | Sequence[str]) -> None:
        if isinstance(named, int) and not isinstance(named, bool) and named >= 0:
            above = [p for p in self.points if p.full]
            above.sort(key=lambda p: (p.p, -abs(p.x), p.event))
            for panel in self.terms.panels:
                here = [p for p in above if p.panel == panel]
                self.unnamed += len(here[named:]) * (self.p_line is not None)
                for point in here[:named]:
                    point.label = point.event
            return
        self.listed = True
        some = [named] if isinstance(named, str) else named
        if not isinstance(some, Sequence) or not all(isinstance(v, str) for v in some):
            raise InputError(
                "label_points=: write how many events have their name beside the "
                f"point, or a list of events, not {named!r}."
            )
        events = list(dict.fromkeys(t.name for t in self.terms.lines))
        for one in some:
            if one not in events:
                raise InputError(
                    f"label_points=: {one!r} is not among the events. "
                    + nearest(one, events, "They are")
                )
        for point in self.points:
            if point.event in some:
                point.label = point.event

    # ---- the figure

    def spec(self) -> Spec:
        x, y = self._x_axis(), self._y_axis()
        panels = []
        for name in self.terms.panels:
            here = [p for p in self.points if p.panel == name]
            marks = (*self._symbols(here), *self._names(here)) or (no_values(x, y),)
            panels.append(Panel(name, marks, x, y))
        self._explain()
        null = Ref("x", (1.0 if self.ratio else 0.0,),
                   own={"color": INK, "linestyle": "solid"})  # fmt: skip
        refs = [null]
        if self.p_line is not None:
            text = f"p = {_axes.plain_text(self.p_line, '.')}"
            refs.append(Ref("y", (self.p_line,), text))
        count = len({t.name for t in self.terms.lines})
        alt = (
            f"{MEASURES[self.measure].partition(' (')[0]} and p-value of "
            f"{many(count, 'event')}, {self.terms.label}: {', '.join(self.names)} "
            f"against {group_name(self.ref)}, {people_text(self.terms.people)}"
        )
        return Spec(
            "volcano", parts_of("volcano"), tuple(panels), groups=tuple(self.names),
            entries=tuple(self._entries()), notes=tuple(self.notes), alt=alt,
            numbers=self.numbers, statistics=self.statistics,
            data=self.terms.asked.data, refs=tuple(refs),
            part_notes=tuple(self._part_notes()),
        )  # fmt: skip

    def _x_axis(self) -> Axis:
        low, high = limits_of_effects(self.measure, [p.x for p in self.points])
        label = effect_label(self.measure, group_name(self.ref), self.names)
        if self.ratio:  # those with no ratio are arrows at the edge
            low, high = low / 1.15, high * 1.15
        return Axis(label, low=low, high=high, exact=self.ratio, log=self.ratio,
                    doubling=self.ratio, most=6)  # fmt: skip

    def _y_axis(self) -> Axis:
        """Small values on top, and apart from each other."""
        found = [p.p for p in self.points]
        least = min([0.05, *(p for p in found if p > 0)])
        return Axis("p-value", low=0.0 if 0 in found else least, high=1.0, least=least,
                    log=True, zero=True, reverse=True)  # fmt: skip

    def _own(self, name: str, full: bool, x: float = 0.0) -> dict[str, Any]:
        look = self.look[name]
        marker = look.marker
        if np.isinf(x):
            marker = ">" if x > 0 else "<"
        return {"color": look.line, "marker": marker, "open": not full,
                "markersize": 6.0 if full else 4.8}  # fmt: skip

    def _symbols(self, here: Sequence[_Point]) -> list[Mark]:
        """Events with the same counts lie at one place, and are one symbol there."""
        places: dict[tuple[str, float, float], list[_Point]] = {}
        for q in here:
            places.setdefault((q.group, q.x, q.p), []).append(q)
        kinds: dict[tuple[bool, str, float], list[list[_Point]]] = {}
        for (group, x, _), same in places.items():
            side = x if np.isinf(x) else 0.0
            kinds.setdefault((same[0].full, group, side), []).append(same)
        # Those below the line are drawn first, so that they cover nothing.
        return [
            Mark("points", "points", np.array([s[0].x for s in some]),
                 np.array([s[0].p for s in some]), group=group,
                 own=self._own(group, full, side),
                 texts=[f"{'; '.join(q.event for q in s)}: {s[0].tip}" for s in some])
            for (full, group, side), some in sorted(
                kinds.items(), key=lambda v: (v[0][0], self.names.index(v[0][1])))
        ]  # fmt: skip

    def _names(self, here: Sequence[_Point]) -> list[Mark]:
        """The smallest p-value has the first choice of a place."""
        some = sorted((q for q in here if q.label), key=lambda q: (q.p, q.event))
        points = [_points.Named(q.x, q.p, q.group, q.label) for q in some]
        return _points.name_marks(points, must=self.listed)

    def _entries(self) -> list[Entry]:
        """One comparison is named by the axis and the notes."""
        if len(self.others) == 1:
            return []
        out = []
        for g, name in zip(self.others, self.names, strict=True):
            known = {self.terms.whole(p, g) for p in self.terms.panels}
            n = known.pop() if len(known) == 1 and self.terms.lines else None
            text = name if n is None else f"{name} (N = {n})"
            out.append(Entry(text, "points", name, self._own(name, True)))
        return out

    # ---- notes

    def _explain(self) -> None:
        count = len(self.points)
        text = f"p-value: {TESTS[self.test]}, two-sided"
        if count > 1:
            text += f", not adjusted for multiple testing ({count} comparisons)"
        self.notes.append(f"{text}.")
        if self.few:
            self.notes.append(
                f"{many(self.few, 'comparison')} with an expected count below 5; an "
                "exact test may be more appropriate."
            )
        if self.nobody:
            what = many(self.nobody, "comparison")
            self.notes.append(f"Not shown: {what} with no events.")
        if self.every:
            what = many(self.every, "comparison")
            self.notes.append(f"Not shown: {what} where all subjects have the event.")

    def _part_notes(self) -> list[PartNote]:
        out, count = [], len(self.points)
        if self.p_line is not None and any(p.full for p in self.points):
            line = _axes.plain_text(self.p_line, ".")
            out.append(PartNote("points", f"Filled symbol = p <{line}."))
        if any(np.isinf(p.x) for p in self.points):
            out.append(PartNote("points", EDGE))
        places = {(p.panel, p.x, p.p) for p in self.points}
        if len(places) < count:
            out.append(PartNote("points",
                f"Events with the same numbers coincide: {count} points at "
                f"{many(len(places), 'position')}."))  # fmt: skip
        if self.unnamed:
            more = many(self.unnamed, "more event")
            out.append(PartNote("data_labels", f"{more} above the line not labeled."))
        return out
