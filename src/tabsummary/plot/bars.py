"""Bars: how many subjects of each group have which category or event."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._board import Board, Have
from .._errors import InputError, one_of
from .._groups import Group, many
from .._print import p_value, rounded
from .._steps import Look
from .._words import read_all
from ._bracket import pairs_of
from ._colors import INK, styles
from ._levels import part_styles, severity
from ._measure import Font, lines, width
from ._own import Source
from ._parts import parts_of
from ._read import in_text, people_text
from ._spec import Axis, Below, Entry, Labels, Mark, Panel, PartNote, Spec, no_values
from ._terms import Count, Term, Terms, read_terms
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
    where: Mapping[str, Any] | None = None,
    panels: str | None = None,
    stack: bool | str = False,
    stats: Literal["percent", "n"] = "percent",
    horizontal: bool | None = None,
    compare: str | bool | None = None,
    test: Literal["chi-square", "fisher"] = "chi-square",
    at_least: int | str | None = None,
    sort: str | Sequence[str] | None = None,
    ascending: bool | Sequence[bool] | None = None,
    at_risk: Mapping[str, Mapping[str, Any]] | None = None,
    percent_of: str = "group",
    percent_ci: str = "wilson",
    confidence: float = 0.95,
    out_of: Any = None,
    levels: Mapping[str, Any] | None = None,
    pool: Mapping[str, Sequence[str]] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a bar chart: the percent of subjects in each category.

    Give a column to count, for example the best response or the adverse event. Each
    value has a bar for each group, and the number stands at the bar. A subject with the
    same event several times is counted once.

    To change a part, call the method with its name: ``.intervals()`` adds the
    confidence intervals, ``.group("Placebo", color="gray")`` colors a group,
    ``.data_labels(visible=False)`` removes the numbers.

    Args:
        data: Data frame with one row for each subject, or one row for each event. For
            events, the figure also needs all subjects, from ``ts.subject_data`` or with
            ``id`` and ``out_of``.
        column: Column to count, for example ``"BOR"`` or ``"AEDECOD"``.
        by: Column with the groups, for example ``"TRT01A"``. Their bars stand side by
            side.
        id: Column that identifies the subject, for example ``"USUBJID"``.
        where: Selects rows, for example ``where={"SAFFL": "Y"}``.
        panels: Column that splits the figure, one plot for each value, for example
            ``"SEX"``. The column of ``by`` gives a plot for each group.
        stack: ``True`` puts all categories of a group into one bar, up to 100%. The
            name of a column, for example ``"AESEV"``, divides each bar by its values.
            A subject is counted once, at the highest value.
        stats: What the bars show: ``"percent"`` of subjects or ``"n"``, their number.
        horizontal: Direction of the bars. Default: upright if all names have room below
            the bars, otherwise horizontal.
        compare: Reference group for p-values, for example ``"Placebo"``. ``True`` uses
            the first group, ``"all pairs"`` compares every two. The p-values are in
            ``plot.results``, and ``.add_bracket("Placebo", "High Dose")`` prints one.
        test: Test for ``compare``: ``"chi-square"`` or ``"fisher"``, the exact test.
        at_least: Shows only categories that reach this frequency in at least one group:
            ``at_least="5%"``, or a number of subjects, ``at_least=10``.
        sort: Order of the categories: ``"subjects"``, ``"events"``, ``"alphabet"``, the
            name of a group or a list of these. Default: the order of ``levels``, or a
            known order such as CR, PR, SD, PD, or most subjects first.
        ascending: Direction of ``sort``. ``True``: smallest number first, or A to Z.
        at_risk: For events that only some subjects can have, for example
            ``{"Prostate cancer": {"SEX": "M"}}``.
        percent_of: What 100% is: ``"group"``, ``"any event"`` or a column of the
            subjects, for example ``"STAGE"``.
        percent_ci: Method of the confidence interval: ``"wilson"``, ``"exact"``,
            ``"wald"`` or another one of the tables.
        confidence: Confidence level, between 0 and 1.
        out_of: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the categories, groups and panels, for example
            ``{"BOR": ["CR", "PR", "SD", "PD"]}``.
        pool: Adds a group that combines others, for example
            ``{"Any dose": ["Low Dose", "High Dose"]}``.
        total: Adds a group with all subjects, for example ``"All patients"``.
        labels: Labels for your columns, for example ``{"BOR": "Best response"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A column, a group or a value does not exist, or the data do not have
            the required rows.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> trial = pd.DataFrame(
        ...     {"arm": ["A", "A", "B", "B"], "answer": ["yes", "no", "yes", "yes"]}
        ... )
        >>> plot = ts.plot.bars(trial, "answer", by="arm")
        >>> plot.numbers["percent"].tolist()
        [50.0, 100.0, 50.0, 0.0]
    """
    if stats not in ("percent", "n") and str(stats).startswith("percent"):
        raise InputError(
            'stats=: write "percent" or "n". To show the confidence intervals, call '
            ".intervals()."
        )
    one_of(stats, ("percent", "n"), "stats")
    one_of(test, TESTS, "test")
    if not isinstance(stack, bool | str):
        raise InputError('stack=: write True, or one column such as "severity".')
    if horizontal not in (None, True, False):
        raise InputError(f"horizontal=: write True or False, not {horizontal!r}.")
    if stack is True and at_least is not None:
        raise InputError("at_least=: with stack=True all parts must be there.")
    if percent_ci != "wilson":
        from ..stat.shares import SHARE_INTERVALS

        one_of(percent_ci, SHARE_INTERVALS, "percent_ci")
    words = {
        "by": by, "id": id, "where": where, "out_of": out_of, "levels": levels,
        "pool": pool, "total": total, "labels": labels, "panels": panels,
    }  # fmt: skip
    options = {
        "at_least": at_least, "sort": sort, "ascending": ascending, "at_risk": at_risk,
        "percent_of": percent_of, "confidence": confidence,
        "stack": stack if isinstance(stack, str) else None,
    }  # fmt: skip
    chart = _Bars(*_counted(data, column, words, options), stack, stats)
    chart.turn(horizontal)
    if (why := chart.needs().get("intervals")) and (
        percent_ci != "wilson" or confidence != 0.95
    ):
        word = "confidence" if percent_ci == "wilson" else "percent_ci"
        raise InputError(f"{word}=: {why}")
    return chart.figure(compare, test, percent_ci, confidence)


def _counted(
    data: Any, column: Any, words: dict[str, Any], options: dict[str, Any]
) -> tuple[Terms, list[str], list[str], bool]:
    """The counts, their notes, the categories, and: is each group a panel?"""

    def read() -> tuple[Terms, Any]:
        return read_terms(
            "bars", data, column, words, line="bar", known_order=True, **options
        )

    try:
        terms, draft = read()
        apart = [words["panels"]] == [*terms.asked.people.by]
        if apart:  # the groups themselves, with those of pool= and total=
            words = {**words, "panels": None}
            terms, draft = read()
    except InputError as error:
        if str(error).startswith("highest="):  # as the tables call it
            raise InputError("stack=" + str(error).removeprefix("highest=")) from None
        raise
    names = list(dict.fromkeys(t.name for t in terms.lines))
    if options["at_least"] is not None and len(terms.panels) > 1:
        # What is frequent in one panel is shown in all of them.
        options = {**options, "at_least": None}
        terms = read()[0]
    row = "Each subject is counted once in each row and can be in more than one row."
    notes = [n.replace(row, row.replace("row", "bar")) for n in draft.notes]
    return terms, notes, names, apart


@dataclass(frozen=True)
class _Bar:
    panel: str
    name: str
    group: str
    n: int
    out_of: int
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

    # ---- what is counted

    def _count(self, block: str, name: str, group: str) -> tuple[Count, dict[str, int]]:
        """Without a line there is nobody, of as many as in the other lines."""
        g = self.members[group]
        term = self.found.get((block, name)) or Term(name)
        count = term.counts.get(g.key) or Count(0, self.terms.out_of(block, g, name))
        parts = {v: term.parts.get(v, {}).get(g.key, 0) for v in self.terms.levels}
        return count, parts

    def _single(self, panel: str) -> list[_Bar]:
        """A bar for each category and group."""
        out = []
        block, groups = self.panels[panel]
        for i, name in enumerate(self.names):
            for k, group in enumerate(groups):
                count, parts = self._count(block, name, group)
                out.append(_Bar(panel, name, group, count.n, count.out_of, i, k, parts))
        return out

    def _whole(self, panel: str) -> list[_Bar]:
        """A bar for each group, with all categories."""
        out = []
        block, groups = self.panels[panel]
        for i, group in enumerate(groups):
            each = {v: self._count(block, v, group)[0] for v in self.names}
            if len({c.out_of for c in each.values()}) > 1:
                raise InputError(
                    "stack=True: the parts of a bar need the same 100%, and here each "
                    'has its own. Leave out stack=, or write percent_of="group" '
                    "without at_risk=."
                )
            n, of = sum(c.n for c in each.values()), max(
                (c.out_of for c in each.values()), default=0)  # fmt: skip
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
            self.texts = [f"{b.group}\n(N = {b.out_of})" for b in self.bars]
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
        if not any(b.out_of for b in here):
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
                size = np.array([self._size(b.parts[level], b.out_of) for b in bars])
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
                    texts = [self._text(b.parts[level], b.out_of) for b in inside]
                    raw = [(b.parts[level], b.out_of) for b in inside]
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
        size = np.array([self._size(b.n, b.out_of) for b in some])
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
                self._rectangles("intervals", "segments", known, low, high, group=group,
                                 own={"color": INK, "linewidth": 0.9}, caps=5.0)
            )  # fmt: skip
        return [*out, self._ends(group, bars)]

    def _ends(self, group: str, bars: Sequence[_Bar]) -> Mark:
        """The number at the end of each bar."""
        bars = [b for b in bars if b.out_of]
        size = np.array([self._size(b.n, b.out_of) for b in bars])
        texts = [self._text(b.n, b.out_of) for b in bars]
        return self._rectangles("data_labels", "text", bars, 0 * size, size,
                                group=group, texts=texts, at_bar="end",
                                raw=[(b.n, b.out_of) for b in bars])  # fmt: skip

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

    def figure(self, compare: Any, test: str, method: str, confidence: float) -> Figure:
        self.limits = self._intervals(method, confidence)
        tests = self._tests(compare, test) if compare not in (None, False) else []
        parts, needs = parts_of("bars"), self.needs()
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
            part_notes=() if "intervals" in needs else (self._about(method),),
            labels=Labels("n" if self.stats == "n" else "percent", self._all_of()),
        )  # fmt: skip
        return Figure._of(spec)._with(_own=self._source())

    def _axes(self) -> tuple[Axis, Axis]:
        """Of the names and of the numbers, as x and y."""
        most = max((self._size(b.n, b.out_of) for b in self.bars), default=0.0)
        percent = self.stats == "percent"
        full = percent and (self.stack is True or most > 96 or not most)
        value = Axis(
            "Subjects (%)" if percent else "Number of subjects",
            high=100.0 if full else most or 10.0, exact=full, flat=True, grid=True,
            percent=percent, most=6,
            reach={"intervals": max((v[1] for v in self.limits.values()), default=0.0)},
        )  # fmt: skip
        names = Axis(
            "" if self.stack is True else self._title(), "names",
            names=tuple(self.slots), reverse=self.level,
            texts=tuple(self.texts) if self.texts != self.slots else (),
        )  # fmt: skip
        return (value, names) if self.level else (names, value)

    def _title(self) -> str:
        """Of the categories. ``Rash`` needs no column name below it, but 3 does."""
        column, labels = self.terms.label, self.terms.asked.data.labels
        numbers = all(n.replace(".", "", 1).isdigit() for n in self.names)
        return self.terms.title or (column if numbers and column not in labels else "")

    def needs(self) -> dict[str, str]:
        """Parts that this figure cannot have as it is asked for."""
        out = {}
        if self.stack:
            out["intervals"] = (
                "an interval belongs to a bar that is not divided. Leave out stack=."
            )
        elif self.stats == "n":
            out["intervals"] = (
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
        if lost := sum(b.out_of - b.n for b in self.bars) * (self.stack is True):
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
        if self.stats != "n" or self.terms.asked.options["percent_of"] != "group":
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
        of = asked.people.by
        by = of[0] if len(of) == 1 else None
        panels = by if self.apart else next(iter(asked.within), None)
        x = next(iter(asked.options["columns"]))
        if self.stack is True:
            x, by = by, None
        return Source(asked.data, x, by, panels)

    # ---- texts and numbers

    def _text(self, n: int, of: int) -> str:
        return str(n) if self.stats == "n" else rounded(100 * n / of, 1)

    def _tip(self, bar: _Bar, part: str = "") -> str:
        n = bar.parts[part] if part else bar.n
        name = ", ".join(t for t in (bar.name, bar.group, part) if t)
        return f"{name}: {n} of {bar.out_of} ({rounded(100 * n / bar.out_of, 1)}%)"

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
                "n": n, "N": bar.out_of, "percent": Count(n, bar.out_of).percent,
            }  # fmt: skip
            if "intervals" not in self.needs():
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

        def count(word: str, panel: str, group: str, at: Sequence[float]) -> list[str]:
            (pattern,) = read_all(word, "percent", "axis_table()")
            out = []
            for v in at:
                b = cells[panel, group, round(v)]
                percent = Count(b.n, b.out_of).percent
                have = Have({"n": b.n, "N": b.out_of, "percent": percent}, b.n,
                            b.out_of)  # fmt: skip
                out.append(board.write(pattern, have, {}, table="figure"))
            return out

        heads = _Heads({w: _head(w) for w in ("n", "n/N", "n (%)", "percent")})
        if self.level:
            heads["n"] = "n"
        return Below(heads, count, ("",) if one else tuple(self.all), ("n",))

    # ---- statistics

    def _method(self, method: str) -> str:
        from ..stat.shares import SHARE_INTERVALS

        return str(SHARE_INTERVALS[method][0])

    def _about(self, method: str) -> PartNote:
        level = f"{100 * self.terms.asked.confidence:.10g}% CI"
        text = f"Error bars = {level} for the percentage ({self._method(method)})."
        return PartNote("intervals", text)

    def _intervals(
        self, method: str, confidence: float
    ) -> dict[int, tuple[float, float]]:
        """By bar. Nothing where both ends are the same, such as Wald at 100%."""
        if "intervals" in self.needs():
            return {}
        from ..stat.shares import proportion  # it loads scipy, which is slow

        out = {}
        for bar in self.bars:
            if bar.out_of:
                found = proportion(bar.n, bar.out_of, method, confidence)
                assert found.conf_low is not None and found.conf_high is not None
                if found.conf_low < found.conf_high:
                    out[id(bar)] = 100 * found.conf_low, 100 * found.conf_high
        return out

    def _tests(self, compare: Any, test: str) -> list[dict[str, Any]]:
        """A p-value for two groups in each category."""
        if self.stack is True or self.apart or len(self.all) < 2:
            raise InputError(
                "compare=: the groups must stand side by side. "
                + ("Leave out stack=True." if self.stack is True else
                   "Leave out panels=." if self.apart else
                   "Name the column with the groups, by=.")
            )  # fmt: skip
        from ..stat import chi_square, fisher  # it loads scipy, which is slow

        out: list[dict[str, Any]] = []
        for first, second in pairs_of(compare, self.all):
            if (self.members[first].members & self.members[second].members).any():
                self.notes.append(
                    f"Not compared, because of common subjects: {first} and {second}."
                )
                continue
            bars = {(b.panel, b.name, b.group): b for b in self.bars}
            for (panel, name, group), b in bars.items():
                if group != second:
                    continue
                a = bars[panel, name, first]
                if not a.out_of or not b.out_of:
                    continue
                call: Any = chi_square if test == "chi-square" else fisher
                found = call([a.n, b.n], out_of=[a.out_of, b.out_of])
                if found.p_value is None or found.p_value != found.p_value:
                    continue
                out.append(
                    {
                        "panel": panel, "group": second, "name": name, "part": "",
                        "statistic": "p", "value": float(found.p_value),
                        "text": p_value(found.p_value, ".3f"), "versus": first,
                        "method": found.method, "note": FEW if found.note else None,
                    }
                )  # fmt: skip
        return out


def _head(word: str) -> str:
    if word == "n":
        return "Number of subjects"
    (pattern,) = read_all(word, "percent", "axis_table()")
    return str(pattern.label())


class _Heads(dict[str, str]):
    """The heading of each row of numbers, also of every other pattern of a count."""

    def __contains__(self, word: object) -> bool:
        try:
            (pattern,) = read_all(str(word), "percent", "axis_table()")
        except InputError:
            return False
        return {*pattern.names} <= {"n", "N", "percent"}

    def __missing__(self, word: str) -> str:
        return _head(word)
