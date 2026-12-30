"""All adverse events at once: how large each difference is, and its p value."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._errors import InputError, nearest, one_of
from .._groups import Group, many
from . import _axes
from ._base import SIZE, SMALL, Draft, Entry, Figure, figure, point_look, put, wrapped
from ._colors import INK, SOFT, styled
from ._labels import Label, place_labels
from ._read import people_text
from ._terms import (
    MEASURES,
    Count,
    Terms,
    axis_of_effects,
    drawn_effect,
    effect,
    effect_label,
    read_terms,
    reference_group,
)
from ._visits import group_name, legend_text

TESTS = ("fisher", "chi-square")
LONG = 105.0
"""A longer name takes a second line, in points."""


@figure("marks", "numbers_below", "per_page", also=("symbols",))
def volcano(
    data: IntoDataFrame | None = None,
    column: str | None = None,
    *,
    compare: str | None = None,
    measure: Literal["difference", "risk ratio", "odds ratio"] = "difference",
    test: Literal["fisher", "chi-square"] = "fisher",
    p_line: float | None = 0.05,
    named: int | Sequence[str] = 10,
    at_least: int | str | None = None,
    at_risk: Mapping[str, Mapping[str, Any]] | None = None,
    **words: Any,
) -> Figure:
    """Draw a volcano plot of adverse events: effect against p-value.

    Each point is an event. Events at the right are more frequent than in the reference
    group, and events at the top have the smallest p-values.

    Args:
        data: Data frame with one row for each event. A subject with several rows is
            counted once. Subjects without an event are not in it, so the figure also
            needs all subjects, from ``ts.subject_data`` or ``out_of``.
        column: Column with the name of the event, for example ``"AEDECOD"``. Each value
            becomes a point.
        compare: Reference group, for example ``compare="Placebo"``. Required. Points at
            the right are events that were more frequent than in this group. If there
            are several other groups, each has its own color and symbol.
        measure: How two groups are compared. One of ``"difference"``, ``"risk ratio"``
            or ``"odds ratio"``.
        test: Test for the p-values, which are not adjusted for multiple testing. One
            of ``"fisher"`` or ``"chi-square"``.
        p_line: P-value at which a dashed line is drawn, for example ``p_line=0.01``.
            Points above it are filled, points below it are open. ``None`` removes the
            line and fills all points.
        named: Points to label with the name of the event. For example ``named=5``.
        at_least: Shows only events that reach this frequency in at least one group: a
            percent, ``at_least="5%"``, or a number of subjects, ``at_least=10``.
            Default: all events. A note states the limit.
        at_risk: Restricts the denominator of single events to the subjects who can have
            them, for example ``at_risk={"Prostate cancer": {"SEX": "M"}}``. The key is
            the name of the event, the value a condition on columns of the subjects,
            written as in ``where``. Other events keep all subjects as the denominator.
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
        >>> people = pd.DataFrame({"id": range(8), "arm": ["A", "B"] * 4})
        >>> events = pd.DataFrame({"id": [1, 3, 5, 7], "term": ["Rash"] * 4})
        >>> plot = ts.plot.volcano(
        ...     events, "term", id="id", by="arm", out_of=people, compare="A"
        ... )
        >>> plot.numbers["effect"].tolist()[1]
        100.0
    """
    one_of(measure, tuple(MEASURES), "measure")
    one_of(test, TESTS, "test")
    if compare is None:
        raise InputError(
            'volcano(): write the group to compare with, for example compare="Placebo".'
        )
    if p_line is not None and not (isinstance(p_line, int | float) and 0 < p_line < 1):
        raise InputError("p_line=: write a p value such as 0.05, or None.")
    terms, draft = read_terms(
        "volcano", data, column, words, at_least=at_least, at_risk=at_risk
    )
    ref, others = reference_group(terms, compare)
    chart = _Chart(terms, draft, measure, ref, others, words, p_line)
    chart.calculate(test)
    chart.choose(named)
    chart.draw()
    chart.finish(test)
    count = len({t.name for t in terms.lines})
    alt = (
        f"{MEASURES[measure].partition(' (')[0]} and p-value of {many(count, 'event')}"
        f", {terms.label}: {', '.join(map(group_name, others))} against "
        f"{group_name(ref)}"
    )
    out = draft.finish(chart.rows, f"{alt}, {people_text(terms.people)}")
    chart.place_names()
    return out


@dataclass
class _Point:
    """One event in one comparison."""

    event: str
    panel: str
    group: str
    x: float
    """0 or infinite: a ratio with nobody in one of the two groups."""
    p: float
    tip: str
    label: str = ""


class _Chart:
    def __init__(
        self, terms: Terms, draft: Draft, measure: str, ref: Group,
        others: list[Group], words: Mapping[str, Any], p_line: float | None,
    ) -> None:  # fmt: skip
        self.terms, self.draft, self.measure = terms, draft, measure
        self.ref, self.others, self.p_line = ref, others, p_line
        self.look = styled(
            [group_name(g) for g in terms.groups], words,
            places=terms.asked.people.places,
        )  # fmt: skip
        self.rows: list[dict[str, Any]] = []
        self.found: list[_Point] = []
        self.nobody = self.few = self.unnamed = self.no_room = 0
        self.open = False
        self.labels: list[tuple[Any, list[Label]]] = []

    @property
    def ratio(self) -> bool:
        return self.measure != "difference"

    # ---- numbers

    def calculate(self, test: str) -> None:
        for term in self.terms.lines:
            b = term.counts[self.ref.key]
            for g in self.terms.groups:
                a = term.counts[g.key]
                x = p = float("nan")
                if g in self.others and a.n + b.n == 0:
                    self.nobody += 1
                elif g in self.others and a.out_of and b.out_of:
                    x = drawn_effect(
                        self.measure, a, b, effect(self.measure, a, b, 0.95)
                    )[0]
                    p = self._p(test, a, b)
                name = group_name(g)
                self.rows.append(
                    {
                        "panel": term.panel, "event": term.name, "group": name,
                        "n": a.n, "N": a.out_of, "percent": a.percent, "effect": x,
                        "p": p,
                    }
                )  # fmt: skip
                if p == p:
                    self.found.append(
                        _Point(term.name, term.panel, name, x, p, self._tip(name, a, b))
                    )

    def _p(self, test: str, a: Count, b: Count) -> float:
        from ..stat import shares  # it loads scipy, so not at the top

        if test == "fisher":
            out = shares.fisher([a.n, b.n], out_of=[a.out_of, b.out_of])
        else:
            out = shares.chi_square([a.n, b.n], out_of=[a.out_of, b.out_of])
            self.few += "expected count below 5" in (out.note or "")
        return float("nan") if out.p_value is None else out.p_value

    def _tip(self, name: str, a: Count, b: Count) -> str:
        texts = [
            f"{who} {c.n} of {c.out_of} ({self.draft.number(c.percent, 1)}%)"
            for who, c in ((name, a), (group_name(self.ref), b))
        ]
        return ", ".join(texts)

    # ---- which events get a name

    def choose(self, named: int | Sequence[str]) -> None:
        """Set `label` of the points that get one."""
        events = list(dict.fromkeys(t.name for t in self.terms.lines))
        if isinstance(named, int) and not isinstance(named, bool) and named >= 0:
            below = [p for p in self.found if self._full(p)]
            below.sort(key=lambda p: (p.p, -abs(p.x), p.event))
            for panel in self.terms.panels:
                here = [p for p in below if p.panel == panel]
                if self.p_line is not None:
                    self.unnamed += len(here[named:])
                for point in here[:named]:
                    point.label = point.event
            return
        named = [named] if isinstance(named, str) else named
        if not isinstance(named, Sequence) or not all(
            isinstance(v, str) for v in named
        ):
            raise InputError(
                "named=: write how many events get a name, or a list of events."
            )
        for one in named:
            if one not in events:
                raise InputError(
                    f"named=: {one!r} is not among the events. "
                    + nearest(one, events, "They are")
                )
        for point in self.found:
            if point.event in named:
                point.label = point.event

    def _full(self, point: _Point) -> bool:
        return self.p_line is None or point.p < self.p_line

    # ---- drawing

    def draw(self) -> None:
        draft, panels = self.draft, self.terms.panels
        across = draft.grid(len(panels))[0]
        self.width = (72 * draft.size[0] - 60) / across - 14
        titles = ["\n".join(wrapped(p, self.width, SIZE)) for p in panels]
        few = int(min(max(self.width / 40, 3), 8))
        draft.x, limits = axis_of_effects(
            draft.x, self.measure, [p.x for p in self.found]
        )
        names = [group_name(g) for g in self.others]
        label = effect_label(self.measure, group_name(self.ref), names)
        label = "\n".join(wrapped(label, self.width, SIZE))
        low, high = self._p_axis()
        axes = draft.page(titles)
        for i, (ax, panel) in enumerate(zip(axes, panels, strict=True)):
            draft.axis(
                ax, "x", *limits, label, most=few,
                ends="ticks" if self.ratio else "data",
            )  # fmt: skip
            draft.axis(ax, "y", low, high, "P value", ends="data")
            null = 1.0 if self.ratio else 0.0
            ax.axvline(null, color=INK, lw=0.8, zorder=1.6)
            here = [p for p in self.found if p.panel == panel]
            if self.p_line is not None:
                self._line(ax, last=i % across == across - 1 or i == len(panels) - 1)
            if not here:
                put(ax, "No events", 0.5, 0.5, across="axes", up="axes")
            self._points(ax, here)

    def _p_axis(self) -> tuple[float, float]:
        """Small values on top. On a log axis they are apart, near 0 on a normal one."""
        axis: _axes.Axis = self.draft.y
        if "scale" not in axis.said:
            axis = replace(axis, scale="log")
        if "reverse" not in axis.said:
            axis = replace(axis, reverse=True)
        least = min([0.05, *(p.p for p in self.found if p.p > 0)])
        if axis.log and least < 1e-6 and "show" not in axis.said:
            axis = replace(axis, show="power")
        tens = -np.log10(least)
        if axis.log and tens > 8 and not axis.said & {"ticks", "base"}:
            step = int(np.ceil(tens / 7))
            ticks = [10.0**-k for k in range(0, int(tens) + 1, step)]
            axis = replace(axis, ticks=ticks)
        self.draft.y = axis
        return (least / 1.6, 1.12) if axis.log else (0.0, 1.0)

    def _line(self, ax: Any, last: bool) -> None:
        assert self.p_line is not None
        low, high = sorted(ax.get_ylim())
        if not low < self.p_line < high:
            return
        dashed: Any = (0, (4, 3))
        ax.axhline(self.p_line, color=SOFT, lw=0.8, ls=dashed, zorder=1.5)
        if last and self.p_line not in self.draft.lines["y"]:
            text = "p = " + _axes.plain_text(self.p_line, self.draft.mark)
            put(ax, text, 1, self.p_line, 4, 0, across="axes", ha="left")

    def _symbol(self, name: str, full: bool) -> dict[str, Any]:
        look = self.look[name]
        out = point_look(look.marker, look.line, full)
        return out | {"markersize": 6.0 if full else 4.8}

    def _points(self, ax: Any, here: list[_Point]) -> None:
        """Events with the same counts lie at one place, and are one symbol there."""
        places: dict[tuple[str, float, float, bool], list[_Point]] = {}
        for point in here:
            key = (point.group, point.x, point.p, self._full(point))
            places.setdefault(key, []).append(point)
        left, right = sorted(ax.get_xlim())
        # Those that matter are drawn last.
        for (group, x, p, full), same in sorted(
            places.items(), key=lambda v: (v[0][3], -v[0][2])
        ):
            look = self._symbol(group, full)
            if self.ratio and (x == 0 or np.isinf(x)):
                self.open = True
                look["marker"] = ">" if x > 0 else "<"
                x = right if x > 0 else left
            text = self.draft.number(x, 2 if self.ratio else 1)
            names = "; ".join(q.event for q in same)
            tip = f"{names}: {same[0].tip}"
            if look["marker"] not in "<>":
                tip += f", {self.measure} {text}"
            tip += f", p = {p:.2g}"
            self.draft.points(ax, group, [x] * len(same), [p] * len(same), look, tip)
            self.draft.count(group, len(same))
            for q in same:
                q.x = x
        self.labels.append((ax, self._names(ax, here)))

    def _names(self, ax: Any, here: Sequence[_Point]) -> list[Label]:
        (x0, x1), (y0, y1) = sorted(ax.get_xlim()), sorted(ax.get_ylim())
        room = min(LONG, 0.42 * self.width)
        places: dict[tuple[float, float], list[str]] = {}
        for q in sorted(here, key=lambda q: (q.p, q.event)):
            if q.label and x0 <= q.x <= x1 and y0 <= q.p <= y1:
                places.setdefault((q.x, q.p), []).append(q.label)
        return [
            Label("\n".join(wrapped("; ".join(names), room, SMALL)), x, y, len(names))
            for (x, y), said in places.items()
            for names in [list(dict.fromkeys(said))]
        ]

    def place_names(self) -> None:
        """The names stand beside their points, where nothing else is."""
        for ax, labels in self.labels:
            points = [(q.x, q.p) for q in self.found if q.panel == self._panel_of(ax)]
            self.no_room += place_labels(self.draft, ax, labels, points)
        if self.unnamed:
            more = many(self.unnamed, "more event")
            self.draft.note(f"{more} above the line not labeled.")
        if self.no_room:
            self.draft.note(
                f"{many(self.no_room, 'name')} not shown because of limited space."
            )

    def _panel_of(self, ax: Any) -> str:
        return self.terms.panels[[a for a, _ in self.labels].index(ax)]

    # ---- legend and notes

    def finish(self, test: str) -> None:
        draft = self.draft
        how = {
            "fisher": "Fisher exact test", "chi-square": "Pearson chi-square test"
        }[test]  # fmt: skip
        count = len(self.found)
        text = f"p-value: {how}, two-sided"
        if count > 1:
            text += f", not adjusted for multiple testing ({count} comparisons)"
        draft.note(text + ".")
        if self.p_line is not None and any(map(self._full, self.found)):
            line = _axes.plain_text(self.p_line, draft.mark)
            draft.note(f"Filled symbol = p <{line}.")
        if self.open:
            draft.note(
                "Triangle at the edge = event in only one of the two groups; ratio not "
                "estimable."
            )
        places = {(p.panel, p.x, p.p) for p in self.found}
        if len(places) < count:
            draft.note(
                f"Events with the same numbers coincide: {count} points at "
                f"{many(len(places), 'position')}."
            )
        if self.few:
            draft.note(
                f"{many(self.few, 'comparison')} with an expected count below 5; an "
                "exact test may be more appropriate."
            )
        if self.nobody:
            what = many(self.nobody, "comparison")
            draft.note(f"Not shown: {what} with no events.")
        if len(self.others) > 1:
            draft.legend(
                [Entry(legend_text(g), "point", self._symbol(group_name(g), True))
                 for g in self.others]
            )  # fmt: skip
