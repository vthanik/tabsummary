"""Bars: how many subjects of each group have which category or event."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._board import Board, Have
from .._errors import InputError, one_of
from .._groups import Group, many
from .._package_words import FigureDenominator, SortNames, SortRules
from .._precision import Look
from .._print import rounded
from .._words import Pattern, read, read_cells
from ._base import as_pages, rows_of_a_page
from ._colors import INK, styles
from ._comparison import (
    NEEDS_COMPARISON,
    NO_ROWS,
    NOT_ESTIMABLE,
    PAIRS,
    Comparison,
    P,
    comparable,
    not_tested,
    p_notes,
)
from ._counted import GROUP
from ._decimals import p_printed
from ._levels import part_styles, severity
from ._measure import Font, lines, width
from ._own import Source, both_names, inside
from ._parts import parts_of
from ._read import in_text, level_of, people_text
from ._spec import Axis, Below, Entry, Labels, Mark, Panel, PartNote, Spec, no_values
from ._terms import Count, Term, Terms, read_panels
from ._times import NE
from ._visits import group_name
from .figure import WIDE, Figure, of_study

TESTS = ("chi-square", "fisher")
SHARE = 0.8
"""Of the distance between two categories, so much is for the bars."""
WIDEST = 42.0
"""An upright bar gets no wider, in points."""
THICK = {1: 11.0, 2: 9.5}
"""A horizontal bar, by the number of bars side by side. More than two: 8.6."""
FEW = "Expected counts below 5, so the chi-square test is only approximate."


@of_study
def bars(
    data: IntoDataFrame | None = None,
    column: str | None = None,
    *,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    one_row_per_subject: bool = False,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    stack: bool | str = False,
    stats: str = "percent",
    horizontal: bool | None = None,
    at_least: int | str | None = None,
    top: int | None = None,
    sort: SortRules | None = None,
    sort_by: SortNames | None = None,
    ascending: bool | Sequence[bool] | None = None,
    at_risk: Mapping[str, Mapping[str, Any]] | None = None,
    denominator: FigureDenominator | None = None,
    denominator_by: str | None = None,
    percent_ci: str = "wilson",
    confidence: float | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a bar chart: the percent of subjects in each category.

    Give a variable to count, for example the best response or the adverse event. Each
    value has a bar for each group, and the number stands at the bar. A subject with the
    same event several times is counted once.

    To change a part, call the method with its name: ``.error_bars()`` adds the
    confidence intervals, ``.group("Placebo", color="gray")`` colors a group,
    ``.data_labels(visible=False)`` removes the numbers.

    Args:
        data: Data frame with one row for each subject, or one row for each event. For
            events, the figure also needs all subjects, from ``ts.subject_data`` or with
            ``id`` and ``subject_data``.
        column: Variable to count, for example ``"BOR"`` or ``"AEDECOD"``.
        by: Variable with the groups, for example ``"TRT01A"``. Their bars stand side by
            side.
        id: Variable that identifies the subject, for example ``"USUBJID"``.
        one_row_per_subject: ``True`` in place of ``id``, if each row of the data is one
            subject and no variable identifies the subject.
        where: Selects rows, for example ``where={"SAFFL": "Y"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value, for example
            ``"SEX"``. The variable of ``by`` gives a plot for each group.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: Number of categories in one picture. The others are in the next
            pictures, with the same axis.
        stack: ``True`` puts all categories of a group into one bar, up to 100%. The
            name of a variable, for example ``"AESEV"``, divides each bar by its values.
            A subject is counted once, at the highest value.
        stats: What the bars show: ``"percent"`` of subjects or ``"n"``, their number.
            ``"percent (ci)"`` also draws the confidence intervals, with a level and a
            method as in the tables: ``"percent (90% exact ci)"``.
        horizontal: Direction of the bars. Default: upright if all names have room below
            the bars, otherwise horizontal.
        at_least: Shows only categories that reach this frequency in at least one group:
            ``at_least="5%"``, or a number of subjects, ``at_least=10``.
        top: Shows only the most frequent categories over all groups, ``top=8`` for
            eight of them. Those as frequent as the last one are shown too.
        sort: Order of the categories:
            ``"frequency"``, most subjects first, ``"events"``, most events first, or
            ``"alphabetical"``. Default: the order of ``levels``, or a known order such
            as CR, PR, SD, PD, or most subjects first.
        sort_by: In place of ``sort``: the name of a group, whose largest number stands
            first, a variable with numbers, or a list of these.
        ascending: Direction of ``sort``. ``True``: smallest number first, or A to Z.
        at_risk: For events that only some subjects can have, for example
            ``{"Prostate cancer": {"SEX": "M"}}``.
        denominator: What 100% is: ``"column_n"``, all subjects of the group, which is
            the default, or ``"with_record"``, those with a row in the data.
        denominator_by: A variable of the subjects in its place, such as ``"STAGE"``:
            100% is the subjects with the same value of it.
        percent_ci: Method of the confidence interval: ``"wilson"``, ``"exact"``,
            ``"wald"`` or another one of the tables.
        confidence: Confidence level of ``.error_bars()``, between 0 and 1, if ``stats``
            names no interval. Default: 0.95.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the categories, groups and panels, for example
            ``{"BOR": ["CR", "PR", "SD", "PD"]}``.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a group with all subjects, for example ``"All patients"``.
        labels: Labels for your variables, for example ``{"BOR": "Best response"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or the data do not
            have the required rows.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> trial = pd.DataFrame(
        ...     {"arm": ["A", "A", "B", "B"], "answer": ["yes", "no", "yes", "yes"]}
        ... )
        >>> plot = ts.plot.bars(trial, "answer", one_row_per_subject=True, by="arm")
        >>> plot.numbers["percent"].tolist()
        [50.0, 100.0, 50.0, 0.0]
    """
    drawn, own = _shown(stats)
    if own and own.method:
        if percent_ci not in ("wilson", own.method):
            raise InputError(
                f"bars(): {own.method!r} and {percent_ci!r} are two methods for one "
                "interval. Leave out percent_ci=."
            )
        percent_ci = own.method
    if not isinstance(stack, bool | str):
        raise InputError('stack=: write True, or one variable such as "severity".')
    if horizontal not in (None, True, False):
        raise InputError(f"horizontal=: write True or False, not {horizontal!r}.")
    for word, value in (("at_least", at_least), ("top", top)):
        if stack is True and value is not None:
            raise InputError(f"{word}=: with stack=True all parts must be there.")
    if percent_ci != "wilson":
        from ..stat.shares import SHARE_INTERVALS

        one_of(percent_ci, SHARE_INTERVALS, "percent_ci")
    level = level_of(
        "bars", 'stats="percent ({}% ci)"', own.level if own else None, confidence,
        named=own is not None,
    )  # fmt: skip
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "total": total, "labels": labels, "panels": panels,
        "one_row_per_subject": one_row_per_subject,
    }  # fmt: skip
    options = {
        "at_least": at_least, "top": top,
        "sort": sort, "sort_by": sort_by, "ascending": ascending,
        "at_risk": at_risk, "denominator": denominator,
        "denominator_by": denominator_by, "confidence": level,
        "stack": stack if isinstance(stack, str) else None,
    }  # fmt: skip
    terms, notes, names, apart = _counted(data, column, words, options)

    rows_of_a_page(per_page, "categories, 30")
    if per_page and stack is True:
        raise InputError(
            "per_page=: with stack=True each bar is a group with all its categories. "
            "Leave out per_page=."
        )

    def chart_of(some: list[str] = names, level: bool | None = horizontal) -> _Bars:
        chart = _Bars(terms, [*notes], some, apart, stack, drawn)
        chart.turn(level)
        return chart

    chart = chart_of()
    if (why := chart.needs().get("error_bars")) and (
        own or percent_ci != "wilson" or confidence is not None
    ):
        word = "confidence" if percent_ci == "wilson" else "percent_ci"
        raise InputError(f"{'stats' if own else word}=: {why}")
    size = per_page or max(len(names), 1)
    parts = [names[i : i + size] for i in range(0, len(names), size)]

    def draw(how: Comparison | None) -> Figure:
        def one(some: list[str], lying: bool | None) -> Figure:
            chart = chart_of(some, lying)
            return chart.figure(how, percent_ci, level, own is not None)

        if len(parts) < 2:
            return one(names, horizontal)
        lying = any(chart_of(some).level for some in parts)
        whole = one(names, lying)
        return _in_pages(whole, [one(some, lying)._spec for some in parts])

    return comparable(
        draw,
        terms.groups, statistics=(P,), tests=TESTS, pairs=True, no=chart.no_test(),
    )  # fmt: skip


def _in_pages(whole: Figure, pages: Sequence[Spec]) -> Figure:
    """All pictures with the axis that the values of all bars need."""
    value = "x" if whole._spec.horizontal else "y"
    axis: dict[str, Any] = {value: getattr(whole._spec.panels[0], value)}
    same = [replace(s, panels=tuple(replace(p, **axis) for p in s.panels))
            for s in pages]  # fmt: skip
    return whole._with(_spec=as_pages(whole._spec, same))


def _shown(stats: Any) -> tuple[str, Pattern | None]:
    """What the bars show, and the word of their interval, ``"percent (90% ci)"``."""
    if isinstance(stats, str) and stats not in ("percent", "n"):
        if re.search(r"ci\)$", stats.strip(), re.IGNORECASE):
            (cell,) = read_cells(stats, "stats=", "percent")
            if cell.names == ("percent", "percent ci"):
                return "percent", cell
    return one_of(stats, ("percent", "n"), "stats"), None


def _counted(
    data: Any, column: Any, words: dict[str, Any], options: dict[str, Any]
) -> tuple[Terms, list[str], list[str], bool]:
    """The counts, their notes, the categories, and: is each group a panel?"""

    def read() -> tuple[Terms, Any, list[str]]:
        return read_panels(
            "bars", data, column, words, line="bar", known_order=True, **options
        )

    terms, draft, names = read()
    apart = [words["panels"]] == [*terms.asked.people.by]
    if apart:  # the groups themselves, with those that combine others
        words = {**words, "panels": None}
        terms, draft, names = read()
    row = "Each subject is counted once in each row and can be in more than one row."
    notes = [n.replace(row, row.replace("row", "bar")) for n in draft.notes]
    return terms, notes, names, apart


@dataclass(frozen=True)
class _Bar:
    panel: str
    name: str
    group: str
    n: int
    denominator: int
    at: int
    """Its place on the axis."""
    side: int
    """Which one of the bars there."""
    parts: Mapping[str, int]
    """Of a stacked bar, in its order: how many subjects."""


class _Bars:
    """All bars, where they stand, and what is known about them."""

    def __init__(
        self, terms: Terms, notes: list[str], names: list[str], apart: bool,
        stack: bool | str, stats: str,
    ) -> None:  # fmt: skip
        self.terms, self.notes, self.names = terms, notes, names
        self.apart, self.stack, self.stats = apart, stack, stats
        self.found = {(t.panel, t.name): t for t in terms.lines}
        groups = terms.groups
        if apart:
            groups = [g for g in groups if g.count] or groups
        self.all = [group_name(g) for g in groups]
        self.members = dict(zip(self.all, groups, strict=True))
        whole = stack is True
        self.levels = names if whole else terms.levels if stack else []
        """What the parts of a bar are."""
        self.shaded = bool(terms.levels) and len(groups) > 1 and not apart
        """Each part of a bar in a shade of the color of its group."""
        self.crowd = 1 if whole or apart else max(len(groups), 1)
        self.panels: dict[str, tuple[str, list[str]]] = (
            {g: ("", [g]) for g in self.all} if apart
            else {p: (p, self.all) for p in terms.panels}
        )  # fmt: skip
        """By heading: the block of the counts, and its groups."""
        self.look = styles(self.all, places=terms.asked.people.places)
        if self.levels and not self.shaded:
            self.look = part_styles(self.levels, ordered=not whole)
        self.bars = [b for p in self.panels for b in (
            self._whole(p) if whole else self._single(p))]  # fmt: skip
        self.slots = self.all if whole else names
        self.tested: dict[tuple[str, str, int], str] = {}
        """The p-values as they are printed below the axis, by their place."""
        self.versus, self.methods = "", list[str]()
        self.no_p = NEEDS_COMPARISON

    # ---- what is counted

    def _count(self, block: str, name: str, group: str) -> tuple[Count, dict[str, int]]:
        """Without a line there is nobody, of as many as in the other lines."""
        g = self.members[group]
        term = self.found.get((block, name)) or Term(name)
        count = term.counts.get(g.key) or Count(
            0, self.terms.denominator(block, g, name)
        )
        parts = {v: term.parts.get(v, {}).get(g.key, 0) for v in self.terms.levels}
        return count, parts

    def _single(self, panel: str) -> list[_Bar]:
        """A bar for each category and group."""
        out = []
        block, groups = self.panels[panel]
        for i, name in enumerate(self.names):
            for k, group in enumerate(groups):
                count, parts = self._count(block, name, group)
                out.append(
                    _Bar(panel, name, group, count.n, count.denominator, i, k, parts)
                )
        return out

    def _whole(self, panel: str) -> list[_Bar]:
        """A bar for each group, with all categories."""
        out = []
        block, groups = self.panels[panel]
        for i, group in enumerate(groups):
            each = {v: self._count(block, v, group)[0] for v in self.names}
            if len({c.denominator for c in each.values()}) > 1:
                raise InputError(
                    "stack=True: the parts of a bar need the same 100%, and here each "
                    f"has its own. Leave out stack=, or write denominator={GROUP} "
                    "without at_risk=."
                )
            n, of = sum(c.n for c in each.values()), max(
                (c.denominator for c in each.values()), default=0)  # fmt: skip
            self._only_one_each(block, self.members[group], n)
            parts = {v: c.n for v, c in each.items()}
            out.append(_Bar(panel, "", group, n, of, i, 0, parts))
        return out

    def _only_one_each(self, panel: str, group: Group, parts: int) -> None:
        """Parts of one bar must not share a subject."""
        asked = self.terms.asked
        block = asked.blocks()[self.terms.panels.index(panel)]
        rows = asked.rows.groups[asked.groups.index(group)]
        if parts > asked.rows.subjects(rows & block.mask):
            raise InputError(
                f"stack=True: some subjects of {group_name(group)} have more than one "
                f"{self.terms.label}, so the parts would not add up. Choose one row "
                "for each subject with where=, or leave out stack=."
            )

    def _size(self, n: int, of: int) -> float:
        return float(n) if self.stats == "n" else 100 * n / of if of else 0.0

    # ---- where the bars stand

    def turn(self, horizontal: bool | None) -> None:
        """Upright, or horizontal where the names have no room below."""
        count, slots, font = len(self.panels), max(len(self.slots), 1), Font()
        across = 2 if count == 4 else min(count, 3)
        slot = ((72 * WIDE - 50) / across - 14) / slots
        self.texts = [*self.slots]
        if self.stack is True and count == 1:
            self.texts = [f"{b.group}\n(N = {b.denominator})" for b in self.bars]
        names = [lines(t, font, slot - 4) for t in self.texts]
        fits = SHARE * slot / self.crowd >= 6 and all(
            len(v) <= 3 and max(width(x, font) for x in v) <= slot - 4 for v in names
        )
        self.level = not fits if horizontal is None else horizontal
        if self.level:
            self.texts = [t.replace("\n", " ") for t in self.texts]
        self.thick = THICK.get(self.crowd, 8.6)
        self.high = self.crowd * self.thick + (5.5 if self.crowd == 1 else 8.0)
        """Of one category, if the bars are horizontal."""
        self.wide = self.thick / self.high if self.level else SHARE / self.crowd
        """Of one bar, where the distance of two categories is 1."""

    def _rectangles(
        self, part: str, shape: Any, bars: Sequence[_Bar], start: Any, end: Any,
        **more: Any,
    ) -> Mark:  # fmt: skip
        """From ``start`` to ``end`` of the value, each at its place."""
        about = np.array([float(b.at) for b in bars])
        side = np.array([b.side - (self.crowd - 1) / 2 for b in bars]) * self.wide
        half = 0.0 if shape == "segments" else self.wide / 2
        a, b = about + side - half, about + side + half
        low, high = np.asarray(start, float), np.asarray(end, float)
        if self.level:
            return Mark(part, shape, low, a, high, b, **more)
        return Mark(part, shape, a, low, b, high, about=about, **more)

    def _marks(self, panel: str) -> list[Mark]:
        here = [b for b in self.bars if b.panel == panel]
        if not any(b.denominator for b in here):
            return [no_values(*self._axes())]
        out: list[Mark] = []
        groups = [*dict.fromkeys(b.group for b in here)]
        if not self.levels:
            for g in groups:
                out += self._plain(g, [b for b in here if b.group == g])
            return out
        start = dict.fromkeys(map(id, here), 0.0)
        for i, level in enumerate(self.levels):
            for group in self.all if self.shaded else ("",):
                bars = [b for b in here if b.group == group or not self.shaded]
                bars = [b for b in bars if b.parts[level]]
                a = np.array([start[id(b)] for b in bars])
                size = np.array(
                    [self._size(b.parts[level], b.denominator) for b in bars]
                )
                start |= {id(b): v for b, v in zip(bars, a + size, strict=True)}
                if not bars:
                    continue
                name, own = group or level, self._fill(group or level, i)
                tips = [self._tip(b, level) for b in bars]
                out.append(
                    self._rectangles("bars", "bars", bars, a, a + size, group=name,
                                     own=own, texts=tips)
                )  # fmt: skip
                # One part alone is the whole bar, and its number stands at its end.
                some = [
                    self.stack is True or sum(v > 0 for v in b.parts.values()) > 1
                    for b in bars
                ]
                inside = [b for b, k in zip(bars, some, strict=True) if k]
                if inside:
                    texts = [self._text(b.parts[level], b.denominator) for b in inside]
                    raw = [(b.parts[level], b.denominator) for b in inside]
                    out.append(
                        self._rectangles("data_labels", "text", inside, a[some],
                                         (a + size)[some], group=name, texts=texts,
                                         raw=raw,
                                         at_bar="middle", over=("bars", own))
                    )  # fmt: skip
        if self.stack is not True:
            for g in groups:
                bars = [b for b in here if b.group == g]
                out.append(self._ends(g if self.shaded else "", bars))
        return out

    def _plain(self, group: str, bars: Sequence[_Bar]) -> list[Mark]:
        """The bars of one group, with their intervals and numbers."""
        some = [b for b in bars if b.n]
        size = np.array([self._size(b.n, b.denominator) for b in some])
        out = []
        if some:
            tips = [self._tip(b) for b in some]
            out.append(
                self._rectangles("bars", "bars", some, 0 * size, size, group=group,
                                 own=self._fill(group), texts=tips)
            )  # fmt: skip
        known = [b for b in bars if id(b) in self.limits]
        if known:
            low, high = np.array([self.limits[id(b)] for b in known]).T
            out.append(
                self._rectangles("error_bars", "segments", known, low, high,
                                 group=group, own={"color": INK, "linewidth": 0.9},
                                 caps=5.0)
            )  # fmt: skip
        return [*out, self._ends(group, bars)]

    def _ends(self, group: str, bars: Sequence[_Bar]) -> Mark:
        """The number at the end of each bar."""
        bars = [b for b in bars if b.denominator]
        size = np.array([self._size(b.n, b.denominator) for b in bars])
        texts = [self._text(b.n, b.denominator) for b in bars]
        return self._rectangles("data_labels", "text", bars, 0 * size, size,
                                group=group, texts=texts, at_bar="end",
                                raw=[(b.n, b.denominator) for b in bars])  # fmt: skip

    def _fill(self, name: str, level: int = 0) -> dict[str, Any]:
        """The color of a group or a part. A shade goes from the color to white."""
        look = self.look[name]
        if not self.shaded:
            return {"color": look.fill, "hatch": look.hatch}
        return {"color": look.line, "tint": self._tint(level)}

    def _tint(self, level: int) -> float:
        """How severe goes from light to dark, anything else from dark to light."""
        share = level / max(len(self.levels) - 1, 1)
        if all(severity(v) is not None for v in self.levels):
            return 0.8 * (1 - share) if len(self.levels) > 1 else 0.0
        return share

    # ---- the figure

    def figure(
        self, how: Comparison | None, method: str, confidence: float, limits: bool
    ) -> Figure:
        """``limits``: does the user ask for the intervals with ``stats=``?"""
        self.limits = self._intervals(method, confidence)
        tests = self._tests(how) if how else []
        parts, needs = parts_of("bars"), self.needs()
        parts["axis_table"], parts["error_bars"] = bool(self.tested), limits
        x, y = self._axes()
        size = (0.0, 0.0) if self.level else (self.wide, WIDEST)
        panels = [
            Panel(p, tuple(self._marks(p)), x, y, more=self._sizes(p), widest=size,
                  height=max(len(self.slots), 1) * self.high if self.level else 0.0)
            for p in self.panels
        ]  # fmt: skip
        self._explain()
        beside = {
            g: (i - (self.crowd - 1) / 2) * self.wide
            for i, g in enumerate(self.all) if self.crowd > 1
        }  # fmt: skip
        spec = Spec(
            "bars", {k: v for k, v in parts.items() if k not in needs}, tuple(panels),
            groups=tuple(self.levels if self.levels and not self.shaded else self.all),
            entries=tuple(self._entries()), notes=tuple(self.notes), alt=self._alt(),
            below=None if "axis_table" in needs else self._below(),
            legend_title=self._stack_label() if not self.shaded else "", needs=needs,
            numbers=tuple(self._numbers()), beside=beside, horizontal=self.level,
            statistics=(*self._statistics(method), *tests), data=self.terms.asked.data,
            part_notes=() if "error_bars" in needs else (self._about(method),),
            labels=Labels("n" if self.stats == "n" else "percent", self._all_of()),
        )  # fmt: skip
        return Figure._of(spec)._with(_own=self._source())

    def _axes(self) -> tuple[Axis, Axis]:
        """Of the names and of the numbers, as x and y."""
        most = max((self._size(b.n, b.denominator) for b in self.bars), default=0.0)
        percent = self.stats == "percent"
        full = percent and (self.stack is True or most > 96 or not most)
        value = Axis(
            "Subjects (%)" if percent else "Number of subjects",
            high=100.0 if full else most or 10.0, exact=full, flat=True, grid=True,
            percent=percent, most=6,
            reach={
                "error_bars": max((v[1] for v in self.limits.values()), default=0.0),
            },
        )  # fmt: skip
        names = Axis(
            "" if self.stack is True else self._title(), "names",
            names=tuple(self.slots), reverse=self.level,
            texts=tuple(self.texts) if self.texts != self.slots else (),
        )  # fmt: skip
        return (value, names) if self.level else (names, value)

    def _title(self) -> str:
        """Of the categories. ``Rash`` needs no variable name below it, but 3 does."""
        column, labels = self.terms.label, self.terms.asked.data.labels
        numbers = all(n.replace(".", "", 1).isdigit() for n in self.names)
        return self.terms.title or (column if numbers and column not in labels else "")

    def needs(self) -> dict[str, str]:
        """Parts that this figure cannot have as it is asked for."""
        out = {}
        if self.stack:
            out["error_bars"] = (
                "an interval belongs to a bar that is not divided. Leave out stack=."
            )
        elif self.stats == "n":
            out["error_bars"] = (
                'the interval is that of a percent. Write stats="percent".'
            )
        if self.stack is True:
            out["axis_table"] = (
                "with stack=True a bar is a whole group, and its N stands at its name."
            )
        return out

    def _whole_of(self, panel: str) -> list[int]:
        """The number that is 100% of each group. Nothing, if each bar has its own."""
        if not self.terms.asked.blocks():  # no rows, so no panels either
            return []
        block, groups = self.panels[panel]
        found = [self.terms.whole(block, self.members[g]) for g in groups]
        return [] if None in found else [n for n in found if n is not None]

    def _sizes(self, panel: str) -> str:
        """The second line of a heading: ``N = 12, 14``, in the order of the bars."""
        found = self._whole_of(panel) if panel else []
        return f"N = {', '.join(map(str, found))}" if found else ""

    def _stack_label(self) -> str:
        if not isinstance(self.stack, str):
            return ""
        return self.terms.asked.data.label(self.stack)

    def _entries(self) -> list[Entry]:
        if self.levels and not self.shaded:
            return [Entry(v, "bars", v, self._fill(v)) for v in self.levels]
        if self.apart:
            return []
        known = self._whole_of(next(iter(self.panels))) if len(self.panels) == 1 else []
        texts = [
            f"{g} (N = {n})" for g, n in zip(self.all, known, strict=False)
        ] or self.all  # fmt: skip
        own = {"tint": 0.0} if self.shaded else {}
        out = [
            Entry(t, "bars", g, {**self._fill(g), **own})
            for g, t in zip(self.all, texts, strict=True)
        ]
        if self.shaded:
            gray = "#5F6672"
            out += [
                Entry(v, "bars", own={"color": gray, "tint": self._tint(i)},
                      title=self._stack_label())
                for i, v in enumerate(self.levels)
            ]  # fmt: skip
        return out

    def _explain(self) -> None:
        """What 100% is, where neither a legend nor a name says it."""
        if lost := sum(b.denominator - b.n for b in self.bars) * (self.stack is True):
            self.notes.append(
                f"Remainder of the bar = {many(lost, 'subject')} with missing "
                f"{in_text(self.terms.label)}."
            )
        several = len(self.panels) > 1 and len(self.all) > 1 and not self.apart
        if several and any(map(self._sizes, self.panels)):
            order = "bars" if self.stack is True else "legend"
            self.notes.append(
                f"N = number of subjects in each group, in the order of the {order}."
            )
        alone = len(self.panels) == 1 and len(self.all) == 1 and self.stack is not True
        if alone and self.stats == "percent":
            for n in self._whole_of(next(iter(self.panels))):
                self.notes.append(f"Percentages are of {many(n, 'subject')}.")

    def _all_of(self) -> str:
        """What 100% of a label is, where the axis does not count in percent."""
        if self.stats != "n" or self.terms.asked.options["whole"] != GROUP:
            return ""
        if len(self.all) > 1 or len(self.panels) > 1:
            return "the subjects in each group"
        return people_text(self.terms.people)

    def _alt(self) -> str:
        what = "Number" if self.stats == "n" else "Percent"
        out = f"{what} of subjects by {self.terms.label}, "
        out += "1 category" if len(self.names) == 1 else f"{len(self.names)} categories"
        if len(self.all) > 1:
            out += ", by group: " + ", ".join(self.all)
        if self.levels:
            out += ", in parts: " + ", ".join(self.levels)
        return f"{out}, {people_text(self.terms.people)}"

    def _source(self) -> Source:
        """Where ``add_points`` finds the place and the group of a row."""
        asked = self.terms.asked
        groups = tuple(asked.people.by)
        by = both_names(groups) or None
        x = next(iter(asked.options["columns"]))
        if self.stack is True:
            x, by = by, None
        apart = self.members if self.apart else {}
        own = {name: inside(asked.people, group) for name, group in apart.items()}
        return Source(asked.data, x, by, asked.panels, inside=own, groups=groups)

    # ---- texts and numbers

    def _text(self, n: int, of: int) -> str:
        return str(n) if self.stats == "n" else rounded(100 * n / of, 1)

    def _tip(self, bar: _Bar, part: str = "") -> str:
        n = bar.parts[part] if part else bar.n
        name = ", ".join(t for t in (bar.name, bar.group, part) if t)
        percent = rounded(100 * n / bar.denominator, 1)
        return f"{name}: {n} of {bar.denominator} ({percent}%)"

    def _rows(self) -> list[tuple[_Bar, str, str, int]]:
        """Each number that is drawn: its bar, category, part and count."""
        if self.stack is True:
            return [(b, v, "", n) for b in self.bars for v, n in b.parts.items()]
        if self.stack:
            return [(b, b.name, v, n) for b in self.bars for v, n in b.parts.items()]
        return [(b, b.name, "", b.n) for b in self.bars]

    def _numbers(self) -> list[dict[str, Any]]:
        out = []
        for bar, name, part, n in self._rows():
            row: dict[str, Any] = {
                "panel": bar.panel, "name": name, "group": bar.group, "part": part,
                "n": n, "N": bar.denominator,
                "percent": Count(n, bar.denominator).percent,
            }  # fmt: skip
            if "error_bars" not in self.needs():
                low, high = self.limits.get(id(bar), (None, None))
                row |= {"conf_low": low, "conf_high": high}
            out.append(row)
        return out

    def _statistics(self, method: str) -> list[dict[str, Any]]:
        out = []
        for row in self._numbers():
            where = {k: row[k] for k in ("panel", "group", "name", "part")}
            for word in ("n", "N", "percent", "conf_low", "conf_high"):
                value = row.get(word)
                if value is None or value != value:
                    continue
                text = str(value) if word in "nN" else rounded(value, 1)
                rule = self._method(method) if word[:4] == "conf" else None
                out.append({**where, "statistic": word, "value": float(value),
                            "text": text, "versus": None, "method": rule})  # fmt: skip
        return out

    def _below(self) -> Below:
        """Rows of numbers under upright bars, or columns beside horizontal ones."""
        board, one = Board(Look()), self.crowd == 1
        cells = {(b.panel, "" if one else b.group, b.at): b for b in self.bars}
        tested = {g for _, g, _ in self.tested}

        def count(word: str, panel: str, group: str, at: Sequence[float]) -> list[str]:
            if word == P:
                return [self.tested.get((panel, group, round(v)), "") for v in at]
            pattern = read(word, "percent", "axis_table()")
            out = []
            for v in at:
                b = cells[panel, group, round(v)]
                percent = Count(b.n, b.denominator).percent
                have = Have({"n": b.n, "N": b.denominator, "percent": percent}, b.n,
                            b.denominator)  # fmt: skip
                out.append(board.write(pattern, have, kind="figure"))
            return out

        heads = _Heads({w: _head(w) for w in ("n", "n/N", "n (%)", "percent")})
        if self.level:
            heads["n"] = "n"
        if tested:
            heads[P] = f"p-value vs {self.versus}"
        return Below(
            heads, count, ("",) if one else tuple(self.all), (P,) if tested else ("n",),
            only={P: [g for g in self.all if g in tested]},
            needs={} if tested else {P: self.no_p}, notes={P: self.methods},
        )  # fmt: skip

    # ---- statistics

    def _method(self, method: str) -> str:
        from ..stat.shares import SHARE_INTERVALS

        return str(SHARE_INTERVALS[method][0])

    def _about(self, method: str) -> PartNote:
        level = f"{100 * self.terms.asked.confidence:.10g}% CI"
        text = f"Error bars = {level} for the percentage ({self._method(method)})."
        return PartNote("error_bars", text)

    def _intervals(
        self, method: str, confidence: float
    ) -> dict[int, tuple[float, float]]:
        """By bar. Nothing where both ends are the same, such as Wald at 100%."""
        if "error_bars" in self.needs():
            return {}
        from ..stat.shares import proportion  # it loads scipy, which is slow

        out = {}
        for bar in self.bars:
            if bar.denominator:
                found = proportion(bar.n, bar.denominator, method, confidence)
                assert found.conf_low is not None and found.conf_high is not None
                if found.conf_low < found.conf_high:
                    out[id(bar)] = 100 * found.conf_low, 100 * found.conf_high
        return out

    def no_test(self) -> str:
        """Why the groups of this figure cannot be compared."""
        if self.stack is True:
            return ("with stack=True no bars of two groups stand side by side. Leave "
                    "out stack=.")  # fmt: skip
        return ""

    def _tests(self, how: Comparison) -> list[dict[str, Any]]:
        """A p-value for two groups in each category."""
        from ..stat import chi_square, fisher  # it loads scipy, which is slow

        out: list[dict[str, Any]] = []
        bars = {(b.panel, b.name, b.group): b for b in self.bars}
        for first, second in how.pairs:
            if (self.members[first].members & self.members[second].members).any():
                self.notes.append(
                    f"Not compared, because of common subjects: {first} and {second}."
                )
                continue
            for (panel, name, group), b in bars.items():
                if group != second:
                    continue
                a = bars[panel, name, first]
                if not b.denominator:
                    continue
                call: Any = chi_square if how.test == "chi-square" else fisher
                p, row = None, NOT_ESTIMABLE
                if a.denominator:
                    found = call([a.n, b.n], denominator=[a.denominator, b.denominator])
                    p = found.p_value
                if p is not None and p == p:
                    row = {
                        "statistic": P, "value": float(p), "text": p_printed(p),
                        "method": found.method, "note": FEW if found.note else None,
                    }  # fmt: skip
                if how.to != PAIRS:
                    self.tested[panel, second, b.at] = row["text"]
                where = {"panel": panel, "group": second, "name": name, "part": ""}
                out.append({**where, "versus": first, **row})
        if "NE" in self.tested.values():
            self.notes.append(NE)
        self.versus = how.to
        self.methods = p_notes(out, not_tested([*self.members.values()]))
        self.no_p = NO_ROWS if how.to == PAIRS else ""
        return out


def _head(word: str) -> str:
    if word == "n":
        return "Number of subjects"
    pattern = read(word, "percent", "axis_table()")
    return str(pattern.label())


class _Heads(dict[str, str]):
    """The heading of each row of numbers, also of every other pattern of a count."""

    def __contains__(self, word: object) -> bool:
        try:
            pattern = read(str(word), "percent", "axis_table()")
        except InputError:
            return False
        return {*pattern.names} <= {"n", "N", "percent"}

    def __missing__(self, word: str) -> str:
        return _head(word)
