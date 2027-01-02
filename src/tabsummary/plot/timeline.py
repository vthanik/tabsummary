"""What happened to one subject, and when: adverse events, medicines, doses."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._errors import InputError, nearest
from .._groups import many, natural
from .._order import sort_of, turned
from .._package_words import PeriodRule, SortNames, Word, rule_instead
from . import _dates, _events, _marks, _read, _rows
from . import _one_subject as one
from ._parts import parts_of
from ._spec import Axis, Entry, Mark, Panel, Spec, TextColumn
from .figure import Figure, of_study
from .profile import UNKNOWN, fill_of, spans_mark

DATA = ("bars", "arrows", "marks", "data_labels")
_Order = Mapping[str, tuple[Any, Any]]
"""By heading: the order, and what the user said in ``ascending=``."""
RULES = (Word.START, Word.ALPHABETICAL)


@of_study
def timeline(
    data: IntoDataFrame | None = None,
    subject: str | int | Sequence[str | int] | None = None,
    *,
    bars: Mapping[str, Any] | None = None,
    marks: Mapping[str, str | Mapping[str, Any]] | None = None,
    sort: PeriodRule | Mapping[str, PeriodRule] | None = None,
    sort_by: SortNames | Mapping[str, SortNames] | None = None,
    ascending: bool
    | Sequence[bool]
    | Mapping[str, bool | Sequence[bool]]
    | None = None,
    id: str | None = None,
    by: str | Sequence[str] | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    time_unit: Literal["days", "weeks", "months", "years"] | None = "days",
    display_unit: Literal["days", "weeks", "months", "years"] | None = None,
    start: Any = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw the adverse events, medications and other periods of one subject over time.

    Each period is a bar. An arrow marks a period without a recorded end, or one that
    started before day 1. If the variables hold dates, the axis is a calendar that
    begins at the first date.

    To change a part, call the method with its name: ``.group("Severe", color="red")``
    colors a value, ``.marks(group="Death", marker="square")`` changes a symbol, and
    ``.add_refline(x=57, label="Scan")`` draws a line.

    Args:
        data: Data frame with the subjects, or with the bars. After ``ts.subject_data``,
            you can leave it out and name the data frames in ``bars``.
        subject: Id of the subject, as in the data, for example
            ``subject="01-701-1211"``. A list, ``["01-718-1170", "01-717-1174"]``, makes
            a picture for each, with the same colors, and ``.save("events-{id}.png")``
            writes a file for each. Leave it out if the data hold one subject.
        bars: What to draw. Each row of the data frame is a bar. Words of the
            dictionary: ``"start"``, ``"end"``, ``"text"``, ``"color"``, ``"data"``,
            ``"where"`` and ``"id"``. Several types of bars have a label each:
            ``bars={"Adverse events": {...}, "Medications": {...}}``.
        marks: Events of a single day as symbols, each in a row at the top: a name and
            the variable with the day, for example ``marks={"Death": "death_day"}``. A
            dictionary has the words ``"data"``, ``"day"``, ``"where"``, ``"keep"``,
            ``"split"``, ``"text"`` and ``"id"``.
        sort: Order of the rows: ``"start"``, the earliest first, which is the default
            and also decides between equal values, or ``"alphabetical"``. A dictionary
            has a rule for each label of ``bars``.
        sort_by: In place of ``sort``: a variable of the data frame with the bars, for
            example ``sort_by="severity"``, or a list. Of several bars in a row, the one
            that comes first decides. A dictionary names the label of ``bars``.
        ascending: The direction. ``True``: smallest value first, or A to Z.
        id: Variable that identifies the subject, for example ``id="patient"``.
        by: Variable with the group of the subject, for example ``by="arm"``. The group
            stands beside the id.
        where: Selects rows, for example ``where={"AESER": "Y"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        time_unit: Unit of the time in the data: ``"days"``, ``"weeks"``, ``"months"``
            or ``"years"``. With days, a bar includes its last day, and there is no day
            0. ``None``: the unit is not known. Dates have no unit.
        display_unit: Unit to convert the times to, for example
            ``display_unit="months"``. A month has 30.4375 days, a year 365.25 days.
        start: Where the time axis begins, in the unit that is shown, for example
            ``start=-28``, or a date. Default: day 1 or the first date, or the first
            mark if it is earlier. A period that ended before is counted in a note.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the values of a variable, for example
            ``levels={"severity": ["Mild", "Severe"]}``.
        labels: Labels for your variables, for example ``labels={"sev": "Severity"}``.

    Returns:
        A `Figure`. ``.numbers`` has a row for each bar and symbol.

    Raises:
        InputError: A variable, a subject or a value does not exist, or a bar ends
            before it starts.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> effects = pd.DataFrame({
        ...     "id": [7, 7], "what": ["Rash", "Cough"], "from": [3, 9], "to": [5, None]
        ... })
        >>> plot = ts.plot.timeline(
        ...     effects, 7, id="id", bars={"start": "from", "end": "to", "text": "what"}
        ... )
        >>> plot.notes[-1]
        'Arrow at the end of a bar = no end recorded.'
    """
    data, subject = _read.split_first(data, subject)
    if not isinstance(bars, Mapping) or not bars:
        raise InputError(
            'timeline(): say what to draw: bars={"Adverse events": {"data": effects, '
            '"start": "first_day", "end": "last_day", "text": "term"}}.'
        )
    if not all(isinstance(v, Mapping) for v in bars.values()):
        bars = {"": bars}
    words = {
        "id": id, "by": by, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels, "marks": marks,
    }  # fmt: skip
    asked = _read.question("timeline", data, words, *bars.values())
    who = one.subjects_of(asked, subject)
    time, clock = _read.time_of(time_unit, display_unit), _events.Clock()
    for said in bars.values():
        name = said.get("text")
        if name in (levels or {}) and said.get("color") != name:
            raise InputError(
                f"levels=: {name!r} holds the names of the bars. Their order is that "
                "of sort= or sort_by=."
            )
    reader: Any = clock
    sections = [
        one.read_section(
            asked, str(name), said, who, time, reader,
            f"bars=, {name!r}" if name else "bars=", calendar=True,
        )
        for name, said in bars.items()
    ]  # fmt: skip
    if clock.dated["x"]:
        _read.no_unit(time_unit, display_unit, "days")
        time = _read.Time()
    shown = np.zeros(asked.people.count, bool)
    shown[who] = True
    last = np.full(asked.people.count, np.nan)
    for s in who:
        known = one.times_known(sections, s)
        last[s] = clock.last(max(known) / time.factor) if known else np.nan
        if not clock.dated["x"] and not known:
            last[s] = 0.0
    events = _events.read(asked, marks, clock, shown, last, time)
    names = {k: str(s.split.name) for s in sections if s.split for k in s.split.levels}
    for name in names:
        _events.unlike(events, [name], names[name])
    begin = _begin(start, clock)
    look = one.looks(sections)
    own = {str(k): v for k, v in bars.items()}
    order = _by_heading(sort_of(sort, sort_by, RULES), ascending, [*own])
    chart = _Chart(asked, sections, events, time, clock, look, own, order)
    pages = []
    common = clock.notes
    for s in who:
        clock.notes = [*one.codes_of(asked, s), *common]
        pages.append(chart.spec(s, begin))
    groups = tuple(dict.fromkeys(g for p in pages for g in p.groups))
    parts = {k: v for p in pages for k, v in p.parts.items()}
    pages = [replace(p, groups=groups, parts=parts) for p in pages]
    return Figure._of(replace(pages[0], others=tuple(pages[1:])))


def _begin(start: Any, clock: _events.Clock) -> float | None:
    if start is None:
        return None
    date = _dates.written(start)
    if clock.dated["x"] and date is None:
        raise InputError(
            f'start=: the axis shows dates. Write a date, "2024-01-31", not {start!r}.'
        )
    if clock.dated["x"]:
        return date
    if isinstance(start, bool) or not isinstance(start, int | float):
        raise InputError(f"start=: write a number such as -28, not {start!r}.")
    return float(start)


def _by_heading(sort: Any, ascending: Any, names: Sequence[str]) -> _Order:
    """What the order and ``ascending=`` say about the bars of each heading."""
    for word, said in {"sort": sort, "ascending": ascending}.items():
        for name in said if isinstance(said, Mapping) else ():
            if name not in names:
                known = nearest(name, names, "They are") if names != [""] else (
                    "There is one kind of bars, so write it without a dictionary."
                )  # fmt: skip
                raise InputError(
                    f"{word}=: {name!r} is not one of the labels in bars=. {known}"
                )
    if isinstance(sort, Mapping) and not isinstance(ascending, Mapping | None):
        raise InputError(
            "ascending=: the order is said for each label, so write the label here "
            f"too: ascending={{{next(iter(sort), names[0])!r}: {ascending!r}}}."
        )
    return {
        name: (
            sort.get(name) if isinstance(sort, Mapping) else sort,
            ascending.get(name) if isinstance(ascending, Mapping) else ascending,
        )
        for name in names
    }


@dataclass
class _Chart:
    """The rows of one subject after the other."""

    asked: Ask
    sections: Sequence[one.Section]
    events: Sequence[_marks.Mark]
    time: _read.Time
    clock: _events.Clock
    look: Mapping[str, Any]
    bars: Mapping[str, Mapping[str, Any]]
    order: _Order

    def spec(self, subject: int, start: float | None) -> Spec:
        clock, dated = self.clock, bool(self.clock.dated["x"])
        self.id = _read.subject_names(self.asked)[subject]
        self.rows: list[dict[str, Any]] = []
        self.counts: list[dict[str, Any]] = []
        self.entries: list[Entry] = []
        self.names: list[tuple[str, bool, int]] = []
        """The text of each row, if it is a heading, and how far it is indented."""
        here = [
            replace(m, subject=m.subject[k], day=m.day[k],
                    texts=tuple(t for t, v in zip(m.texts, k, strict=True) if v))
            for m in self.events for k in (m.subject == subject,)
        ]  # fmt: skip
        days = [float(d) for m in here for d in m.day]
        known = one.times_known(self.sections, subject)
        first = min([*known, *days], default=0.0) if dated else min([0.0, *days])
        low = first if start is None else start
        high = max([low + (7 if self.time.unit == "days" or dated else 1),
                    *known, *days])  # fmt: skip
        # A bar without an end needs some length also if it starts on the last day.
        high += one.room_for_open(self.sections, subject, high - low)
        headed = any(s.name for s in self.sections)
        marks = self._events(here, subject, headed)
        for section in self.sections:
            marks += self._section(section, subject, low, headed)
        names = self.names or [("None", False, 0)]
        texts, bold, indent = zip(*names, strict=True)
        x = Axis(
            "Date" if dated else one.time_label(self.time),
            "date" if dated else "number", low=low, high=high, unit=self.time.unit,
            most=8, grid=True,
        )  # fmt: skip
        count = len(names)
        y = Axis(kind="none", low=-0.5, high=count - 0.5, exact=True, reverse=True,
                 names=texts)  # fmt: skip
        column = TextColumn("", texts, range(count), "left", "left", bold=bold,
                            indent=indent, first=True)  # fmt: skip
        seen = {m.part for m in marks} | {"arrows" for m in marks if m.open}
        title = one.title_of(self.asked, subject)
        bars = sum(r["part"] == "bar" for r in self.rows)
        return Spec(
            "timeline",
            {k: v for k, v in parts_of("timeline").items()
             if k in seen or k not in DATA},
            (Panel("", tuple(marks), x, y, (column,), count),),
            groups=tuple(dict.fromkeys(m.group for m in marks if m.group)),
            entries=tuple(self.entries), notes=tuple(clock.notes),
            alt=f"Timeline of {title}: {many(bars, 'bar')}",
            numbers=tuple(self.rows), statistics=tuple(self.counts),
            data=self.asked.data, heading=title,
            dates=frozenset({"start", "end"} if dated else ()),
            file={str(self.asked.people.id): self.id},
        )  # fmt: skip

    # ---- events of one day

    def _events(
        self, marks: Sequence[_marks.Mark], subject: int, headed: bool
    ) -> list[Mark]:
        """A row for each kind of event, with its name beside it."""
        out: list[Mark] = []
        marks = [m for m in marks if len(m.day)]
        if marks and headed:
            self.names.append(("Events", True, 0))
        for m in marks:
            row = float(len(self.names))
            self.names.append((m.name, False, int(headed)))
            out += _events.symbols([m], {subject: row}, self._tip)
            self._count("Events", {"events": len(m.day)}, m.name)
            for day, text in zip(m.day, m.texts, strict=True):
                self._row("Events", "mark", text, m.name, float(day), float(day))
        return out

    def _tip(self, subject: int, name: str, day: float) -> str:
        return f"{name}, {self.clock.plain_place('x', day)}"

    # ---- periods

    def _section(
        self, section: one.Section, subject: int, low: float, headed: bool
    ) -> list[Mark]:
        """A row for each name. Bars that would cover each other get two rows."""
        spans, name = section.spans[subject], section.name
        shown = [s for s in spans if not one.gone(s, low)]
        head = f"{name}: " if name else ""
        if lost := len(spans) - len(shown):
            self.clock.note(f"{head}{lost} ended before {self._first(low)}, not shown.")
        unknown = sum(s.start != s.start for s in shown)
        if unknown:
            self.clock.note(f"{head}{many(unknown, 'bar')} without a recorded start.")
        self._count(name, {
            "periods": len(shown), "without a start": unknown,
            "without an end": sum(s.end != s.end for s in shown),
        })  # fmt: skip
        if name:
            self.names.append((name, True, 0))
            if not shown:
                self.names.append(("None", False, 1))
        found = []
        place = self._place(name, subject, {s.text for s in shown}, head)
        for lane in one.lanes_of(section, subject, low, place):
            row = float(len(self.names))
            self.names.append((lane.text, False, int(headed)))
            found += [(s, row - 0.31, row + 0.31) for s in lane.spans]
        for s, _, _ in found:
            self._row(name, "bar", s.text, self._group(section, s.level), s.start,
                      self.clock.last(s.end))  # fmt: skip
        self._legend(section, {s.level for s in shown})
        out = []
        for level in dict.fromkeys(s.level for s, _, _ in found):
            own = [v for v in found if v[0].level == level]
            out.append(spans_mark(own, self._group(section, level),
                                  fill_of(self.look[level or name])))  # fmt: skip
        return out

    def _place(
        self, name: str, subject: int, texts: set[str], head: str
    ) -> Callable[[str, float], Any]:
        """Where a row stands, from its name and its first day."""
        sort, ascending = self.order[name]
        rules = [
            (rule, up is not False)
            for rule, up in _rows.rules(sort, ascending, Word.START)
        ]
        columns = {
            rule: self._by_column(name, self.bars[name], rule, up, subject, texts, head)
            for rule, up in rules
            if not isinstance(rule, Word)
        }

        def place(text: str, start: float) -> list[Any]:
            own = {Word.START: start, Word.ALPHABETICAL: natural(text)}
            return [
                columns[rule][text] if rule in columns else turned(own[rule], up)
                for rule, up in rules
            ]

        return place

    def _by_column(
        self, name: str, said: Mapping[str, Any], rule: str, up: bool, subject: int,
        texts: set[str], head: str,
    ) -> dict[str, tuple[bool, Any]]:  # fmt: skip
        """The place of each row: that of its first bar in this direction."""
        table, who = one.rows_of(self.asked, said, "bars=")
        for heading, other in self.bars.items() if rule not in table.names else ():
            if rule in one.rows_of(self.asked, other, "bars=")[0].names:
                raise InputError(
                    f"sort_by=: the data of {name!r} have no variable {rule!r}. Say "
                    f"for which label it is: sort_by={{{heading!r}: {rule!r}}}."
                )
        instead = rule_instead(rule, RULES, "sort")
        if rule not in table.names and instead:
            raise InputError(f"sort_by=: there is no variable {rule!r}. {instead}")
        rank = _rows.ranks(self.asked, table, rule)
        names = one.texts_of(table, said, name, "bars=")
        found: dict[str, list[float]] = {}
        for i in np.flatnonzero((who == subject) & ~np.isnan(rank)):
            found.setdefault(names[i], []).append(float(rank[i]))
        lost = len(texts - {*found})
        _rows.say_last(self.asked, table, rule, lost, "row", self.clock.note, head)
        return dict.fromkeys(texts, (True, 0)) | {
            text: (False, turned(min(own) if up else max(own), up))
            for text, own in found.items()
        }

    def _first(self, low: float) -> str:
        """The name of the place where the axis begins."""
        if self.time.days and not low:
            return "day 1"
        text = self.clock.plain_place("x", low)
        return text if self.clock.dated["x"] else text.replace("-", "\N{MINUS SIGN}")

    @staticmethod
    def _group(section: one.Section, level: str | None) -> str:
        return level or (UNKNOWN if section.split else section.name)

    def _legend(self, section: one.Section, seen: set[str | None]) -> None:
        """The levels of these bars, unless another section has them already."""
        split = section.split
        if split is None:
            return
        for name in [*split.in_legend(seen), *([UNKNOWN] if None in seen else [])]:
            look = fill_of(self.look[section.name if name == UNKNOWN else name])
            new = Entry(name, "bars", name, look, title=split.label)
            if new not in self.entries:
                self.entries.append(new)

    # ---- the numbers

    def _row(
        self, section: str, part: str, text: str, group: str, start: float, end: float
    ) -> None:
        a, b = (None if v != v else float(v) for v in (start, end))
        self.rows.append(
            {
                "subject": self.id, "row_group": section, "part": part, "text": text,
                "group": group, "start": a, "end": b,
            }
        )  # fmt: skip

    def _count(self, section: str, found: Mapping[str, int], group: str = "") -> None:
        self.counts += [
            {"subject": self.id, "row_group": section, "group": group, "statistic": k,
             "value": float(v)}
            for k, v in Counter(found).items()
        ]  # fmt: skip
