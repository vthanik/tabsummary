"""Events as dots: the percent of each group, and beside it how much they differ."""

from __future__ import annotations

import functools
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._compare import _interval
from .._data import Floats
from .._errors import InputError
from .._groups import Group, many
from .._order import directions
from .._package_words import SortNames, SortRules
from .._print import rounded
from .._words import ci
from ._colors import INK, styles
from ._comparison import Comparison, comparable
from ._parts import parts_of
from ._read import people_text
from ._spec import (
    Axis,
    Entry,
    Labels,
    Mark,
    Panel,
    PartNote,
    Ref,
    Spec,
    TextColumn,
    no_values,
)
from ._terms import (
    MEASURES,
    Term,
    Terms,
    Triple,
    drawn_effect,
    effect,
    effect_label,
    limits_of_effects,
    read_terms,
    reference_group,
)
from ._visits import group_name
from .figure import Figure, of_study
from .forest import Item, _estimate, _places, _step

PERCENT, EFFECT = "percent", "effect"
"""The names of the two plots, for ``x_axis(panel="effect")``."""
SIDE = 0.6
"""With ``favors=`` the shorter side of the line has this share of the longer one."""
ONE_SIDED = "Open triangle = event in only one of the two groups, so there is no ratio."


@of_study
def dots(
    data: IntoDataFrame | None = None,
    column: str | None = None,
    *,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    one_row_per_subject: bool = False,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    pages: str | Sequence[str] | None = None,
    row_groups: str | None = None,
    at_least: int | str | None = None,
    top: int | None = None,
    sort: SortRules | Mapping[str, SortRules] | None = None,
    sort_by: SortNames | Mapping[str, SortNames] | None = None,
    ascending: bool
    | Sequence[bool]
    | Mapping[str, bool | Sequence[bool]]
    | None = None,
    at_risk: Mapping[str, Mapping[str, Any]] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
    per_page: int | None = None,
) -> Figure:
    """Draw the percent of subjects with each event as dots, one row for each event.

    ``.add_comparison("difference (ci)", reference="Placebo")`` adds a second plot at
    the right. It shows how much each group differs from that one, with the confidence
    interval and the printed numbers. The events with the largest effect then stand
    first, unless ``sort`` or ``levels`` say another order.

    To change a part, call the method with its name: ``.data_labels()`` prints each
    percent beside its dot, ``.text_columns("estimate", visible=False)`` leaves the
    printed effects out, ``.x_axis(limits=(-20, 40), panel="effect")`` sets the axis of
    the right plot. The left one is ``panel="percent"``.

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
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        row_groups: Variable with the class of the event, for example ``"AEBODSYS"``.
            Each class is a bold label with its events below it, and ``sort`` applies
            within each class.
        at_least: Shows only events that reach this frequency in at least one group:
            ``at_least="5%"``, or a number of subjects, ``at_least=10``.
        top: Shows only the most frequent events over all groups, ``top=8`` for eight
            of them. Those as frequent as the last one are shown too. With
            ``row_groups=``: the most frequent ones within each class.
        sort: Order of the events:
            ``"frequency"``, most subjects first, ``"events"``, most events first, or
            ``"alphabetical"``. Default: the order of ``levels``, or most subjects
            first, or with a comparison the largest effect first.
        sort_by: In place of ``sort``: the name of a group, whose largest number stands
            first, a variable with numbers, or a list of these.
        ascending: Direction of ``sort``. ``True``: smallest number first, or A to Z.
        at_risk: For events that only some subjects can have, for example
            ``{"Prostate cancer": {"SEX": "M"}}``.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and events, for example
            ``{"TRT01A": ["Placebo", "High Dose"]}``.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a group with all subjects, for example ``"All patients"``.
        labels: Labels for your variables, for example ``{"AEDECOD": "Adverse event"}``.
        per_page: Number of rows in one picture, with the labels. Default: up to 20,
            or fewer with three or more groups, divided evenly.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or the data do not
            have the required rows.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"id": range(8), "arm": ["A", "B"] * 4})
        >>> events = pd.DataFrame({"id": [1, 3, 5, 0], "term": ["Rash"] * 4})
        >>> plot = ts.plot.dots(events, "term", id="id", by="arm", subject_data=people)
        >>> plot = plot.add_comparison("difference (ci)", reference="A")
        >>> plot.numbers["percent"].tolist()
        [25.0, 75.0]
    """
    if sort == "effect":
        raise InputError(
            'dots(): "effect" is no order that you write. After .add_comparison() '
            "the largest effect stands first. Leave sort= out."
        )
    if per_page is not None and (not isinstance(per_page, int) or per_page < 1):
        raise InputError(f"per_page=: write a number of rows, 15, not {per_page!r}.")
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "total": total, "labels": labels,
        "one_row_per_subject": one_row_per_subject,
    }  # fmt: skip

    @functools.cache
    def read(by_effect: bool, level: float) -> tuple[Terms, list[str]]:
        terms, draft = read_terms(
            "dots", data, column, words, heading=row_groups, at_least=at_least, top=top,
            sort=sort, sort_by=sort_by, at_risk=at_risk,
            ascending=None if by_effect else ascending,
            confidence=level, line="row",
        )  # fmt: skip
        return terms, draft.notes

    def draw(how: Comparison | None) -> Figure:
        own = (sort, sort_by) != (None, None) or column in (levels or {})
        by_effect = how is not None and not own
        level = (how.level if how else None) or 0.95
        terms, notes = read(by_effect, level)
        chart = _Dots(terms, [*notes], how)
        if by_effect:
            chart.sort(directions(ascending, 1)[0] is True)
        return Figure._of(chart.pages(how.favors if how else None, per_page))

    terms, _ = read(False, 0.95)
    return comparable(
        draw, terms.groups, sides=True,
        statistics=tuple(f"{word} (ci)" for word in MEASURES),
    )  # fmt: skip


@dataclass
class _Row:
    term: Term
    effects: dict[str, Triple] = field(default_factory=dict)
    """By key of the group: estimate, low, high. For a percent in percentage points."""


class _Dots:
    """All rows with their percents and comparisons."""

    def __init__(self, terms: Terms, notes: list[str], how: Comparison | None) -> None:
        self.terms, self.notes = terms, notes
        self.measure = how.statistics[0] if how else "difference"
        self.rows = [_Row(t) for t in terms.lines]
        self.names = {g.key: group_name(g) for g in terms.groups}
        self.look = styles([*self.names.values()], places=terms.asked.people.places)
        self.ref: Group | None = None
        self.others: list[Group] = []
        self.methods: dict[str, None] = {}
        if how:
            self._compare(how.to, how.method)
        self._explain()

    def _compare(self, to: str, method: str | None) -> None:
        terms, measure = self.terms, self.measure
        self.ref, self.others = reference_group(terms, to)
        self.notes += not_compared(terms, self.ref, self.others)
        for row in self.rows:
            for g in self.others if not row.term.is_heading else ():
                a, b = row.term.counts[g.key], row.term.counts[self.ref.key]
                if a.denominator and b.denominator:
                    found = effect(measure, a, b, terms.asked.confidence, method)
                    row.effects[g.key] = drawn_effect(measure, a, b, found)
                    self.methods |= (
                        {found.conf_method: None} if found.conf_method else {}
                    )

    def sort(self, up: bool) -> None:
        """The largest effect at the top, or the smallest, inside each class."""

        def place(row: _Row) -> tuple[bool, float]:
            found = [v[0] for v in row.effects.values() if v[0] == v[0]]
            if not found:
                return True, 0.0
            return False, min(found) if up else -max(found)

        blocks: list[list[_Row]] = [[]]
        for row in self.rows:
            if row.term.is_heading:
                blocks.append([])
            blocks[-1].append(row)
        self.rows = [
            row for block in blocks
            for part in ([r for r in block if r.term.is_heading],
                         sorted((r for r in block if not r.term.is_heading), key=place))
            for row in part
        ]  # fmt: skip

    # ---- the figure

    @property
    def ratio(self) -> bool:
        return self.measure != "difference"

    @property
    def null(self) -> float:
        return 1.0 if self.ratio else 0.0

    @property
    def level(self) -> str:
        return ci(self.terms.asked.confidence)

    def pages(self, favors: Sequence[str] | None, per_page: int | None) -> Spec:
        """One picture, or several with the same axes, legend and notes."""
        whole = self.spec(favors)
        every = self.rows
        most = per_page or 40 // max(len(self.names), 2) or 1
        pages = _split(every, most)
        if per_page is None:  # as many pages, but none of them nearly empty
            pages = next(p for n in range(1, most + 1)
                         if len(p := _split(every, n)) <= len(pages))  # fmt: skip
        if len(pages) < 2:
            return whole
        out = []
        for i, self.rows in enumerate(pages):
            one = self.spec(favors)
            panels = tuple(
                replace(p, x=q.x) for p, q in zip(one.panels, whole.panels, strict=True)
            )
            out.append(
                replace(
                    whole, panels=panels, numbers=one.numbers,
                    statistics=one.statistics, file={"page": str(i + 1)},
                    alt=f"{whole.alt}, picture {i + 1} of {len(pages)}",
                )
            )  # fmt: skip
        self.rows = every
        return replace(out[0], others=tuple(out[1:]))

    def spec(self, favors: Sequence[str] | None) -> Spec:
        items = [
            Item(r.term.name, int(bool(r.term.heading) and not r.term.is_heading),
                 r.term.is_heading, group=r.term.heading)
            for r in self.rows
        ]  # fmt: skip
        count = max(len(items), 1)
        y = Axis(kind="none", low=-0.5, high=count - 0.5, exact=True, reverse=True,
                 names=_places(items))  # fmt: skip
        first = TextColumn(
            self.terms.title, [i.label for i in items], range(len(items)), "left",
            "left", [i.heading for i in items], [i.indent for i in items], "label",
            first=True, once=True,
        )  # fmt: skip
        compared = self.ref is not None
        panels = [
            Panel(PERCENT if compared else "", self._percents(), self._percent_axis(),
                  y, (first, *self._counts()), count)
        ]  # fmt: skip
        if compared:
            x = self._effect_axis(bool(favors))
            corners = zip(("left", "right"), map(str, favors or ()), strict=False)
            panels.append(
                Panel(EFFECT, self._effects() or (_nothing(x, y),), x, y,
                      (first, self._estimates()), count, corners=tuple(corners),
                      middle=self.null)
            )  # fmt: skip
        needs = {} if compared else {
            "error_bars": "an interval belongs to a comparison. Write "
            '.add_comparison("difference (ci)", reference="Placebo") before.'
        }  # fmt: skip
        parts = parts_of("dots")
        if not compared:
            del parts["error_bars"], parts["reflines"]
        line = Ref("x", (self.null,), panel=EFFECT, key="reflines-0",
                   own={"color": INK, "linestyle": "solid"})  # fmt: skip
        return Spec(
            "dots", parts, tuple(panels),
            groups=tuple(self.names.values()), entries=tuple(self._entries()),
            notes=tuple(self.notes), alt=self._alt(), numbers=tuple(self._numbers()),
            statistics=tuple(self._statistics()), data=self.terms.asked.data,
            refs=(line,) if compared and items else (), needs=needs, shared=False,
            across=2,
            labels=Labels("percent"),
            part_notes=(PartNote("points", ONE_SIDED),) if self._one_sided() else (),
        )  # fmt: skip

    # ---- the plot of the percents

    def _percent_axis(self) -> Axis:
        counts = [
            c for r in self.rows for c in r.term.counts.values()
            if c.denominator and not r.term.is_heading
        ]  # fmt: skip
        high = max((c.percent for c in counts), default=0.0) or 10.0
        # A number beside the first or the last dot needs room.
        room = {"data_labels": (-0.15 * high, 1.15 * high)}
        return Axis("Subjects (%)", high=high, percent=True, most=6, grid=True,
                    reach=room)  # fmt: skip

    def _own(self, name: str) -> dict[str, Any]:
        """How a group looks. Of two in one row, the second is larger and open."""
        look = self.look[name]
        out = {"color": look.line, "marker": look.marker, "markersize": 5.0}
        if len(self.names) == 2 and name != next(iter(self.look)):
            out |= {"marker": f"open {look.marker}", "markersize": 6.8}
        return out

    def _percents(self) -> tuple[Mark, ...]:
        """More than two groups stand above each other in a row."""
        count = len(self.names)
        step = 0.8 / count if count > 2 else 0.0
        out, texts = [], []
        for k, (key, name) in enumerate(self.names.items()):
            rows = [
                (i, r.term, r.term.counts[key]) for i, r in enumerate(self.rows)
                if not r.term.is_heading and r.term.counts[key].denominator
            ]  # fmt: skip
            if not rows:
                continue
            x = np.array([c.percent for _, _, c in rows])
            y = np.array([i + (k - (count - 1) / 2) * step for i, _, _ in rows])
            said = [rounded(v, 1) for v in x]
            tips = [f"{t.name}, {name}: {c.n} of {c.denominator} ({v}%)"
                    for (_, t, c), v in zip(rows, said, strict=True)]  # fmt: skip
            out.append(Mark("points", "points", x, y, group=name, own=self._own(name),
                            texts=tips))  # fmt: skip
            left = np.array([self._is_lower(t, key) for _, t, _ in rows], bool)
            raw = [(c.n, c.denominator) for _, _, c in rows]
            texts += _beside(name, x, y, said, left, raw)
        # The first group lies on top, so that two equal percents are both seen.
        return (*reversed(out), *texts) or (_nothing(self._percent_axis()),)

    def _is_lower(self, term: Term, key: str) -> bool:
        """Of two dots in one line, the lower has its number at the left."""
        both = [(c.percent, k) for k, c in term.counts.items() if c.denominator]
        return len(self.names) == 2 == len(both) and min(both)[1] == key

    def _counts(self) -> list[TextColumn]:
        """``8 (9.3)`` for each group, if ``text_columns()`` asks for it."""

        def text(term: Term, key: str) -> str:
            c = term.counts[key]
            if term.is_heading:
                return ""
            return f"{c.n} ({rounded(c.percent, 1)})" if c.denominator else "NE"

        at = range(len(self.rows))
        return [
            TextColumn(f"{name}\nn (%)", [text(r.term, key) for r in self.rows], at,
                       key=name, hidden=True, groups=[name] * len(self.rows))
            for key, name in self.names.items()
        ]  # fmt: skip

    # ---- the plot of the comparisons

    def _effect_axis(self, sides: bool) -> Axis:
        """``sides``: a text stands at each side of the line, and needs room there."""
        assert self.ref is not None
        found = [v for r in self.rows for v in r.effects.values()]
        low, high = limits_of_effects(
            self.measure, [v[0] for v in found], [e for v in found for e in v[1:]]
        )
        if sides:
            way: Any = np.log if self.ratio else float
            left, right = way(self.null) - way(low), way(high) - way(self.null)
            back: Any = np.exp if self.ratio else float
            low = float(back(way(self.null) - max(left, SIDE * right)))
            high = float(back(way(self.null) + max(right, SIDE * left)))
        others = [self.names[g.key] for g in self.others]
        label = effect_label(self.measure, self.names[self.ref.key], others)
        zero = self.ratio and any(v == 0 for three in found for v in three)
        return Axis(label, low=low, high=high, exact=True, log=self.ratio,
                    doubling=self.ratio, zero=zero, most=6, grid=True)  # fmt: skip

    def _each(self) -> Iterable[tuple[float, _Row, Group, Triple | None]]:
        """Each comparison with its place: those of one event below each other."""
        count = len(self.others)
        for i, row in enumerate(self.rows):
            for k, g in enumerate(self.others if not row.term.is_heading else ()):
                at = i + (k - (count - 1) / 2) * _step(count)
                yield at, row, g, row.effects.get(g.key)

    def _effects(self) -> tuple[Mark, ...]:
        lines, signs = [], []
        for at, row, g, three in self._each():
            if three is None or three[0] != three[0]:
                continue
            name, y = self.names[g.key], np.array([at])
            x, low, high = (np.array([v]) for v in three)
            color = INK if len(self.others) == 1 else self.look[name].line
            tip = f"{row.term.name}, {name}: {self._text(g, three)}"
            sign = "s" if len(self.others) == 1 else self.look[name].marker
            if self.ratio and x[0] in (0, np.inf):
                sign, x = ("open >", x) if x[0] else ("open <", -np.inf * (x + 1))
            elif low[0] == low[0] and high[0] == high[0]:
                own = {"color": color, "linewidth": 1.1}
                lines.append(Mark("error_bars", "segments", low, y, high, y, name, own,
                                  tip=tip))  # fmt: skip
            own = {"color": color, "marker": sign, "markersize": 5.0}
            signs.append(Mark("points", "points", x, y, group=name, own=own, tip=tip))
        return (*lines, *signs)

    def _one_sided(self) -> bool:
        found = [v[0] for r in self.rows for v in r.effects.values()]
        return self.ratio and any(v in (0, np.inf) for v in found)

    def _text(self, g: Group, three: Triple | None) -> str:
        assert self.ref is not None
        if three is None:
            return ""
        if three[0] != three[0]:
            return "no events"
        if self.ratio and three[0] in (0, np.inf):
            name = self.names[(g if three[0] else self.ref).key]
            return f"only in {name}" if len(name) < 16 else "one group only"
        places = 2 if self.ratio else 1
        if three[1] != three[1] and three[2] != three[2]:
            return rounded(three[0], places)
        return _estimate(three, lambda v: rounded(v, places))

    def _estimates(self) -> TextColumn:
        each = [*self._each()]
        head = MEASURES[self.measure].split(" (")[0]
        return TextColumn(
            f"{head}\n({self.level})", [self._text(g, v) for _, _, g, v in each],
            [at for at, _, _, _ in each], "right", "left", key="estimate",
            groups=[self.names[g.key] for _, _, g, _ in each],
        )  # fmt: skip

    # ---- texts and numbers

    def _whole(self, g: Group) -> int | None:
        return self.terms.whole(self.terms.panels[0], g) if self.rows else None

    def _entries(self) -> list[Entry]:
        out = []
        for g in self.terms.groups:
            name, n = self.names[g.key], self._whole(g)
            text = name if n is None else f"{name} (N = {n})"
            out.append(Entry(text, "points", name, self._own(name)))
        return out

    def _explain(self) -> None:
        for method in self.methods:
            self.notes.append(
                f"{self.level} for the {self.measure}: {_interval(method)}."
            )
        if len(self.names) == 1 and (n := self._whole(self.terms.groups[0])):
            self.notes.append(f"Percentages are of {many(n, 'subject')}.")

    def _alt(self) -> str:
        count = len({r.term.name for r in self.rows if not r.term.is_heading})
        out = f"Percent of subjects with each of {many(count, 'event')}, "
        out += self.terms.label
        if len(self.names) > 1:
            out += ", by group: " + ", ".join(self.names.values())
        if self.ref is not None:
            out += f", with the {self.measure} to {self.names[self.ref.key]}"
        return f"{out}, {people_text(self.terms.people)}"

    def _numbers(self) -> list[dict[str, Any]]:
        out = []
        for r in self.rows:
            for key, name in self.names.items() if not r.term.is_heading else ():
                c = r.term.counts[key]
                row = {
                    "row_group": r.term.heading, "name": r.term.name, "group": name,
                    "n": c.n, "N": c.denominator, "percent": c.percent,
                }  # fmt: skip
                if self.ref is not None:
                    three = r.effects.get(key, (float("nan"),) * 3)
                    row |= dict(
                        zip(("estimate", "conf_low", "conf_high"), three, strict=True)
                    )
                out.append(row)
        return out

    def _statistics(self) -> list[dict[str, Any]]:
        out = []
        ends = ("estimate", ""), ("conf_low", " ci low"), ("conf_high", " ci high")
        texts = {(r.term.heading, r.term.name, self.names[g.key]): self._text(g, v)
                 for _, r, g, v in self._each()}  # fmt: skip
        versus = self.names[self.ref.key] if self.ref else None
        for row in self._numbers():
            where = {k: row[k] for k in ("row_group", "name", "group")}
            found: list[tuple[str, Any, str, str | None]]
            found = [(k, row[k], str(row[k]), None) for k in ("n", "N")]
            found.append((PERCENT, row["percent"], rounded(row["percent"], 1), None))
            found += [
                (f"{self.measure}{end}", row[k], texts.get(tuple(where.values()), ""),
                 versus)
                for k, end in ends if k in row
            ]  # fmt: skip
            out += [
                {**where, "statistic": k, "value": float(v), "text": text,
                 "versus": group,
                 "method": next(iter(self.methods), None) if " ci " in k else None}
                for k, v, text, group in found if v == v
            ]  # fmt: skip
        return out


def not_compared(terms: Terms, ref: Group, others: Sequence[Group]) -> list[str]:
    """A note for each group that shares subjects with the reference."""
    return [
        f"Not compared, because of common subjects: {group_name(g)} and "
        f"{group_name(ref)}."
        for g in terms.groups if g not in others and g.key != ref.key
    ]  # fmt: skip


def _split(rows: Sequence[_Row], most: int) -> list[list[_Row]]:
    """A class that goes on on the next page has its heading there again."""
    pages: list[list[_Row]] = [[]]
    head: _Row | None = None
    for row in rows:
        if row.term.is_heading:
            head = row
            continue
        new = [row] if head is None or head in pages[-1] else [head, row]
        if pages[-1] and len(pages[-1]) + len(new) > most:
            pages.append([])
            new = [row] if head is None else [head, row]
        pages[-1] += new
    return pages


def _nothing(x: Axis, y: Axis | None = None) -> Mark:
    """A key, because it is seen also while the numbers at the dots are not."""
    return replace(no_values(x, y or Axis(low=0, high=0)), key="nothing")


def _beside(
    name: str,
    x: Floats,
    y: Floats,
    texts: Sequence[str],
    left: Any,
    raw: Sequence[tuple[int, int]],
) -> list[Mark]:
    """The percent at each dot, at its left or right."""
    out = []
    for here, align, away in ((left, "right", -5.0), (~left, "left", 5.0)):
        if here.any():
            some = [t for t, k in zip(texts, here, strict=True) if k]
            own = [r for r, k in zip(raw, here, strict=True) if k]
            out.append(
                Mark("data_labels", "text", x[here], y[here], group=name, texts=some,
                     away=(away, 0.0), align=align, raw=own)
            )  # fmt: skip
    return out
