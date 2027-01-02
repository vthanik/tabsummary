"""Means of each group at each place of an axis, with their intervals."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._data import text_of
from .._errors import InputError, nearest, one_of
from .._groups import Group
from .._print import rounded
from .._statistics import METHODS
from .._words import interval
from ..stat._answer import Answer
from . import _read
from ._axes import signed
from ._cells import STATISTICS, Visited, comparable_cells, p_of, read_cells
from ._colors import INK, styles
from ._comparison import Comparison
from ._limits import limits_of
from ._parts import Say, parts_of
from ._spec import Axis, Entry, Mark, Panel, PartNote, Ref, Spec, no_values
from ._visits import (
    Cell,
    Show,
    Visits,
    check_logarithms,
    group_name,
    joined_label,
    read_show,
)
from .figure import Figure, of_study

STEP = 7.0
"""Between two groups at one place, in points."""


@of_study
def means(
    data: IntoDataFrame | None = None,
    y: str | None = None,
    *,
    x: str | None = None,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    lln: str | float | None = None,
    uln: str | float | None = None,
    stats: str = "mean (ci)",
    reference: str | bool | None = None,
    error_bars: Literal["both", "upper"] = "both",
    apart: str | Sequence[str] | Mapping[str, str] | None = None,
    confidence: float | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw the mean of each group with its interval, over time or for categories.

    The number of subjects stands below the axis. To change a part, call the method with
    its name: ``.lines(visible=False)`` leaves out the lines, ``.points(marker="s")``
    changes the symbols, ``.axis_table("n", "mean (sd)")`` chooses the rows below.

    Args:
        data: Data frame with one row for each value, for example the laboratory data.
        y: Variable with the values, for example ``"AVAL"``, or ``"CHG"``, the change
            from baseline, which is not calculated for you.
        x: Variable with the places on the x axis: visits, categories, numbers or dates,
            for example ``"AVISIT"``. Default: one mean for each group.
            - Numbers, dates and names with a time, such as ``"Week 8"``, are drawn to
              scale. If the visits are too close for that, they stand at equal
              distances, and a note says so.
            - Lines join the means if the places have an order: numbers, dates, names
              with a time, or a variable in ``levels``. ``.lines()`` draws them always.
        by: Variable with the groups, for example ``"TRT01A"``.
        id: Variable that identifies the subject, for example ``"USUBJID"``. It is then
            checked that a subject has one value at each place. Without it, each row
            counts as one.
        where: Selects rows, for example ``where={"PARAMCD": "ALT"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value, for example
            ``"PARAM"``.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        lln: Lower limit of normal, a number or a variable, for example ``lln="lower"``.
            Each panel gets a dashed line at its own limit. A panel whose values have
            different limits is an error, because one line would be wrong.
        uln: Upper limit of normal, for example ``uln=40``.
        stats: Estimate and interval: ``"mean (ci)"``, ``"mean (se)"``, ``"mean (sd)"``,
            ``"median (q1, q3)"``, ``"median (ci)"``, ``"geometric mean (ci)"``, or
            without an interval ``"mean"``. A note says what the error bars are. The
            level stands in the word: ``"mean (90% ci)"``.
        reference: Reference group, for example ``"Placebo"``. The figure then shows
            how much each other group differs from it: the difference of the means, the
            Hodges-Lehmann estimate for medians, or the ratio of the geometric means.
            ``True`` uses the first group. P-values are in ``plot.results``, and
            ``.axis_table("n", "p-value")`` prints them below the axis.
        error_bars: ``"upper"`` draws only the upper half of each error bar.
        apart: Visits that are no point in time, such as the last value of each subject.
            They stand at the right, behind a dotted line, for example
            ``apart="End of treatment"``. ``{"Last value": "99"}`` gives a new name.
        confidence: Confidence level of the comparison with ``reference``, between 0
            and 1, if ``stats`` names no interval. Default: 0.95.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups, places and panels, for example
            ``{"AVISIT": ["Baseline", "Week 8"]}``.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a group of all subjects, for example ``"All patients"``.
        labels: Labels for your variables, for example ``{"AVAL": "ALT (U/L)"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or a subject has two
            values at one place.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> lab = pd.DataFrame(
        ...     {"id": [1, 1, 2, 2], "week": [0, 4, 0, 4], "result": [5, 7, 6, 9]}
        ... )
        >>> plot = ts.plot.means(lab, "result", x="week", id="id")
        >>> plot.numbers["value"].tolist()
        [5.5, 8.0]
    """
    upper = one_of(error_bars, ("both", "upper"), "error_bars") == "upper"
    show = replace(read_show(stats), up=upper)
    if apart is not None and x is None:
        raise InputError("apart=: name the variable with the visits, x=.")
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "total": total, "labels": labels,
    }  # fmt: skip
    seen, notes = read_cells(
        "means", data, y, x, panels, words, apart=apart,
        confidence=_read.level_of(
            "means", f'stats="{show.centre} ({{}}% ci)"', show.pattern.level,
            confidence, named=reference in (None, False),
        ),
    )  # fmt: skip
    ref = None
    if reference not in (None, False):
        ref = _reference(seen, reference)
        if lln is not None or uln is not None:
            raise InputError(
                "lln= and uln= are limits of the values, and here the figure shows "
                "how much the groups differ. Leave them out, or leave out reference=."
            )
    # The first test fits what is drawn.
    tests = (
        ("wilcoxon", "t test") if show.centre == "median" else ("t test", "wilcoxon")
    )
    no = "reference= compares with a group already. "
    no += '.axis_table("n", "p-value") prints its p-values.'

    def draw(how: Comparison | None) -> Figure:
        chart = _Means(seen, [*notes], x, show, ref)
        chart.normal = limits_of(seen, chart.note, lln=lln, uln=uln)
        return chart.figure(how)

    return comparable_cells(draw, seen, x, tests, "" if ref is None else no)


def _reference(seen: Visits, said: Any) -> Group:
    if seen.names == ["All"]:
        raise InputError("reference=: name the variable with the groups, by=.")
    if said is True:
        return seen.groups[0]
    for group in seen.groups:
        if group_name(group) == said:
            return group
    raise InputError(
        f"reference=: there is no group {said!r}. "
        + nearest(said, seen.names, "The groups are")
    )


@dataclass(frozen=True)
class Point:
    """What is drawn for one group at one place."""

    cell: Cell
    name: str
    at: float
    value: float
    low: float
    high: float
    answer: Answer | None = None
    """The comparison with the reference."""


class _Means(Visited):
    name, compares = "means", True

    def __init__(
        self, seen: Visits, notes: list[str], x: str | None, show: Show,
        ref: Group | None,
    ) -> None:  # fmt: skip
        super().__init__(seen, notes, x)
        self.show, self.ref = show, ref
        self.look = styles(self.names, places=seen.asked.people.places)
        self.grouped = x is not None and len(self.names) > 1
        drawn = seen.groups
        if ref is not None:
            drawn = [g for g in drawn if not (g.members & ref.members).any()]
            if not drawn:
                raise InputError(
                    f"reference=: no group can be compared with {group_name(ref)!r}."
                )
            self.note(_read.not_compared(ref, seen.groups))
        self.drawn = [group_name(g) for g in drawn]
        middle = (len(drawn) - 1) / 2
        self.aside = {
            g: (i - middle) * STEP if self.grouped and seen.crowd > 1 else 0.0
            for i, g in enumerate(self.drawn)
        }
        self.points = [
            p for panel in seen.panels for g in self.drawn
            for c in seen.of(panel) if group_name(c.group) == g
            if (p := self._point(c, g)).value == p.value
        ]  # fmt: skip
        check_logarithms(seen, show, self, bool(self.points))  # type: ignore[arg-type]

    # ---- the numbers

    def _point(self, cell: Cell, name: str) -> Point:
        level = self.seen.asked.confidence
        nan = float("nan")
        if self.ref is None:
            three = nan, nan, nan
            if len(cell.values):
                three = self.show.of(cell.find(self.show.names, level))
            return Point(cell, name, self.at(cell), *three)
        other = self.seen.cell(cell.panel, self.ref, cell.visit)
        if min(len(cell.values), len(other.values)) < 2:
            return Point(cell, name, self.at(cell), nan, nan, nan)
        found = _difference(self.show, cell.values, other.values, level)
        value, low, high = (
            nan if v is None else float(v)
            for v in (found.estimate, found.conf_low, found.conf_high)
        )
        if not (np.isfinite(low) and np.isfinite(high)):
            low = high = nan
        return Point(cell, name, self.at(cell), value, low, high, found)

    @property
    def _word(self) -> str:
        """The statistic that is drawn, as the tables call it."""
        if self.ref is None:
            return self.show.centre
        return {"mean": "difference", "median": "median difference"}.get(
            self.show.centre, "mean ratio"
        )

    @property
    def _null(self) -> float:
        return 1.0 if self._word == "mean ratio" else 0.0

    def _label(self) -> tuple[str, str]:
        """The label of the y axis, and its end that is about the intervals."""
        level = self.seen.asked.confidence
        text = self.show.pattern.label(level)
        _, _, spread = text.lower().partition(self.show.centre)
        spread = text[len(text) - len(spread) :]
        if self.ref is not None:
            what = "ratio" if self._null else "difference"
            spread = f" ({level * 100:.10g}% CI)"
            text = f"{self.show.centre} {what} to {group_name(self.ref)}{spread}"
        return joined_label(self.seen.label, text), spread

    # ---- the figure

    def _test(self, said: str = "") -> str:
        """The test that fits what is drawn: of geometric means, of the logarithms."""
        said = said or ("wilcoxon" if self.show.centre == "median" else "t test")
        logs = said == "t test" and self.show.centre == "geometric mean"
        return "t test of logarithms" if logs else said

    def figure(self, how: Comparison | None = None) -> Figure:
        seen = self.seen
        if self.ref is not None:
            tests = self._comparisons(self.ref, self._test())
        else:
            tests = self._tests(how, self._test(how.test)) if how else []
        parts = parts_of(self.name)
        if self.x is None:
            del parts["lines"], parts["legend"]
        else:
            parts["lines"] = self._ordered()
        if not self._bars():
            del parts["error_bars"]
        if self._needs():
            del parts["bands"]
        out = [
            Panel(name, tuple(self._marks(name)), self._x_axis(), self._y_axis([name]))
            for name in seen.panels
        ]
        says = []
        if self._own_scales():
            says = [Say("y_axis", {"shared": False})]
        if few := sum(p.low != p.low for p in self.points) if self._bars() else 0:
            what = "1 point has" if few == 1 else f"{few} points have"
            self.note(f"{what} no error bar because of too few distinct values.")
        alt, _ = self._label()
        alt += f" by {seen.time_label}" if self.x is not None else ""
        alt += f", {_read.people_text(seen.shown())}"
        if len(self.names) > 1:
            alt += ", by group: " + ", ".join(self.names)
        dates = self.bare and self._kind() == "date"
        named = self.x is not None and self.names != ["All"]
        spec = Spec(
            self.name, parts | self.normal.parts, tuple(out), groups=tuple(self.names),
            entries=tuple(Entry(g, "lines", g, self._own(g), "points")
                          for g in self.drawn if named),
            below=self._below(), notes=tuple(self.notes),
            part_notes=(*self._part_notes(), *self.normal.notes), alt=alt,
            of_panels=self.normal.of_panels,
            numbers=tuple(self._numbers()),
            statistics=(*self._statistics(), *tests),
            data=seen.asked.data, dates=frozenset(["x"] if dates else []),
            refs=self._refs(), aside=self.aside, needs=self._needs(),
        )  # fmt: skip
        return Figure._of(spec, says)._with(_own=self._source(seen.asked.data))

    def _needs(self) -> dict[str, str]:
        """Why there can be no shaded areas."""
        if not self._bars():
            word = self.show.centre
            why = f"stats={word!r} has no interval. Write for example "
            why += f'stats="{word} (ci)" in {self.name}().'
        elif self.x is None:
            why = "here is one mean for each group, so there is nothing to join. Name "
            why += "the variable with the visits, x=."
        elif len({*self.place} - self.apart) < 2:
            why = "here is one visit, so there is nothing to join."
        elif not self._ordered():
            why = f"{self.x!r} has no order, so nothing lies between its values. If it "
            why += f"has one, write levels={{{self.x!r}: [...]}} in {self.name}()."
        else:
            return {}
        return {"bands": why}

    def _bars(self) -> bool:
        return bool(self.show.spread) or self.ref is not None

    def _y_axis(self, panels: Sequence[str]) -> Axis:
        found = [
            v for p in self.points if p.cell.panel in panels
            for v in (p.value, p.value if self.show.up else p.low, p.high) if v == v
        ]  # fmt: skip
        low, high = (min(found), max(found)) if found else (0.0, 1.0)
        label, spread = self._label()
        return Axis(label, low=low, high=high, grid=True, spread=spread)

    def _refs(self) -> tuple[Ref, ...]:
        out = self._zero()
        look = {"color": INK, "linestyle": "solid"}
        if self.ref is not None:
            out = (Ref("y", (self._null,), key="reflines-null", own=look),)
        out += self.normal.refs
        return out + (self._before_apart() if self.points else ())

    def _own(self, group: str) -> dict[str, Any]:
        look = self.look[group]
        return {"color": look.line, "linestyle": look.linestyle, "linewidth": 1.4,
                "marker": look.marker, "markersize": 5.2}  # fmt: skip

    def _marks(self, panel: str) -> list[Mark]:
        here = [p for p in self.points if p.cell.panel == panel]
        if not here:
            return [no_values(self._x_axis(), self._y_axis(self.seen.panels))]
        areas, lines, bars, signs = [], [], [], []
        up, ordered = self.show.up, not self._needs()
        for g in self.drawn:
            own = sorted((p for p in here if p.name == g), key=lambda p: p.at)
            if not own:
                continue
            of = "" if self.x is None else g
            color = {"color": self.look[g].line}
            joined = [(p.at, p.value, p.value + 0 * p.low if up else p.low, p.high)
                      for p in own if p.cell.visit.label not in self.apart]  # fmt: skip
            have = [(at, value) for at, value, *_ in joined]
            nan = np.nan
            joined += [(v, nan, nan, nan) for v in self._gaps(panel, g, have)]
            if self.x is not None and joined:
                a, b, low, high = np.array(sorted(joined)).T
                if ordered:
                    areas.append(Mark("bands", "area", a, low, y2=high, group=g,
                                      own=color, aside=self.aside[g]))  # fmt: skip
                look = {k: self._own(g)[k] for k in ("color", "linestyle", "linewidth")}
                lines.append(Mark("lines", "line", a, b, group=g, own=look,
                                  aside=self.aside[g]))  # fmt: skip
            if some := [p for p in own if p.low == p.low]:
                at, value, low, high = np.array(
                    [(p.at, p.value, p.low, p.high) for p in some]
                ).T
                bars.append(
                    Mark("error_bars", "segments", at, value if up else low,
                         at, high, group=g, own=color, caps=5.0,
                         caps_at="end" if up else "both",
                         aside=self.aside[g], tip=of, unless="bands")
                )  # fmt: skip
            at, value = np.array([(p.at, p.value) for p in own]).T
            sign = {"marker": self.look[g].marker, "markersize": 5.2}
            signs.append(
                Mark("points", "points", at, value, group=g, own={**color, **sign},
                     aside=self.aside[g], texts=[self._tip(p) for p in own])
            )  # fmt: skip
        return [*areas, *lines, *bars, *signs]

    def _gaps(
        self, panel: str, group: str, have: Sequence[tuple[float, float]]
    ) -> list[float]:
        """The visits between the first and the last that this group has missed.

        Nobody must have been there on day 56. But an empty value in a row of the data
        was a visit.
        """
        if self.x is None or not have:
            return []
        first, last = min(have)[0], max(have)[0]
        there = {at for at, _ in have}
        lost = {
            k: v
            for k, v in self.place.items()
            if k not in self.apart and first < v < last and v not in there
        }
        if not self.bare or not lost:
            return [*lost.values()]
        asked = self.seen.asked
        codes, values = asked.data.codes(self.x)
        names = np.array([*map(text_of, values), ""], object)[codes]
        rows = asked.rows.groups[self.names.index(group)]
        for block in asked.blocks():
            if block.label == panel:
                rows = rows & block.mask
        return [v for k, v in lost.items() if (rows & (names == k)).any()]

    # ---- texts and numbers

    def _decimals(self, value: float) -> str:
        most = max(p.centre for p in self.seen.places.values())
        return signed(rounded(value, 2 if self._null else most))

    def _tip(self, p: Point) -> str:
        name = ", ".join(t for t in (p.name, p.cell.visit.label) if t)
        text = f"{name}: {self._word} {self._decimals(p.value)}"
        if p.low == p.low:
            text += f" ({self._decimals(p.low)}, {self._decimals(p.high)})"
        return f"{text}, n = {len(p.cell.values)}"

    def _part_notes(self) -> list[PartNote]:
        level = self.seen.asked.confidence
        text = self.show.note(level)
        if self.ref is not None:
            how = {interval(p.answer.conf_method): None for p in self.points
                   if p.answer and p.answer.conf_method}  # fmt: skip
            of = f" ({', '.join(how)})" if how else ""
            text = f"{{Bars}} = {level * 100:.10g}% CI for the comparison{of}."
        return [PartNote("error_bars", text)] if text else []

    def _numbers(self) -> list[dict[str, Any]]:
        return [
            {**self._where(p.cell), "n": len(p.cell.values), "statistic": self._word,
             "value": p.value, "low": p.low, "high": p.high}
            for p in self.points
        ]  # fmt: skip

    def _statistics(self) -> list[dict[str, Any]]:
        out = super()._statistics()
        level = self.seen.asked.confidence
        more = [w for w in self.show.names if w not in STATISTICS]
        for cell in self.seen.cells.values() if more else ():
            if not len(cell.values):
                continue
            found = cell.find(more, level)
            for word in more:
                if (value := found.get(word)) is None:
                    continue
                pair = isinstance(value, tuple)
                ends = [(f"{word} low", value[0]), (f"{word} high", value[1])] if (
                    pair) else [(word, value)]  # fmt: skip
                out += [
                    {**self._where(cell), "statistic": k, "value": float(v),
                     "text": self._text(cell, word), "versus": None,
                     "method": METHODS.get(word)}
                    for k, v in ends
                ]  # fmt: skip
        return out

    def _comparisons(self, ref: Group, test: str) -> list[dict[str, Any]]:
        """The differences and their p-values, as the rows of the tables."""
        for cell in self.seen.cells.values():
            if group_name(cell.group) in self.drawn and cell.whole:
                self.tested[self._key(cell)] = "NE"
        out, tests = [], []
        for p in self.points:
            if (a := p.answer) is None:
                continue
            shown = self._decimals(p.value)
            rows: list[tuple[Any, ...]] = [(self._word, p.value, shown, None)]
            if p.low == p.low:
                both = f"{self._decimals(p.low)}, {self._decimals(p.high)}"
                rows += [(f"{self._word} ci {k}", v, both, a.conf_method)
                         for k, v in (("low", p.low), ("high", p.high))]  # fmt: skip
            other = self.seen.cell(p.cell.panel, ref, p.cell.visit)
            if found := p_of(test, p.cell.values, other.values):
                tests.append(found)
                self.tested[self._key(p.cell)] = found["text"]
                rows.append(tuple(found.values()))
            out += [
                {**self._where(p.cell), "statistic": k, "value": v, "text": t,
                 "versus": group_name(ref), "method": how}
                for k, v, t, how in rows
            ]  # fmt: skip
        self._say_tests(tests, group_name(ref))
        return out


def _difference(show: Show, a: Any, b: Any, confidence: float) -> Answer:
    """The comparison of the tables: ``.add_comparison()`` uses the same functions."""
    from ..stat import numbers, ranks

    if show.centre == "median":
        return ranks.hodges_lehmann(a, b, confidence=confidence)
    if show.centre == "geometric mean":
        return numbers.geometric_mean_ratio(a, b, confidence=confidence)
    return numbers.t_test(a, b, confidence=confidence)
