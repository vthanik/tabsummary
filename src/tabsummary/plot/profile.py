"""One subject in several panels above each other, all on one time axis."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import text_of
from .._errors import InputError, nearest
from .._groups import many
from . import _one_subject as one
from . import _read
from ._colors import EDGE, INK, LINES, Style
from ._parts import parts_of
from ._spec import SHORTEST, Axis, Entry, Mark, Panel, Spec
from .figure import Figure, of_study

COMMON = ("data", "where", "id", "color", "text")
WORDS = {
    "value": (*COMMON, "value", "day", "lln", "uln"),
    "amount": ("data", "where", "id", "color", "value", "start", "end"),
    "bar": (*COMMON, "start", "end"),
    "event": (*COMMON, "day"),
}
"""The kinds of panels, and the words that each of them knows."""
HEIGHT = {"value": 56.0, "amount": 36.0}
"""Of a panel with numbers, in points. The others are as high as their rows."""
MOST = 6
"""More levels of an event than this have one color."""
UNKNOWN = "Not recorded"
SIDES = {"": "o", "above": "^", "below": "v"}
"""Symbols of values in, above and below the normal range."""


@of_study
def profile(
    data: IntoDataFrame | None = None,
    subject: str | int | Sequence[str | int] | None = None,
    *,
    panels: Mapping[str, Mapping[str, Any]],
    id: str | None = None,
    by: str | Sequence[str] | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    time_unit: Literal["days", "weeks", "months", "years"] | None = "days",
    display_unit: Literal["days", "weeks", "months", "years"] | None = None,
    start: float | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a patient profile: everything of one subject on one time axis.

    Each panel shows one type of data: bars for periods such as adverse events, lines
    for values such as laboratory results, symbols for events of one day. To change a
    part, call the method with its name: ``.bars(color="gray")``,
    ``.y_axis(panel="ALT (U/L)", scale="log")``, ``.add_refline(x=57, label="Scan")``.

    Args:
        data: Data frame with the subjects, or the one that the panels use. After
            ``ts.subject_data`` you can leave it out and name a data frame in each
            panel.
        subject: The id of the subject, for example ``subject="01-701-1239"``. A list,
            for example ``["01-701-1239", "01-709-1102"]``, makes a picture for each,
            and ``.save("profile-{id}.png")`` writes a file for each. Leave it out if
            the data hold one subject.
        panels: The panels from top to bottom: for each its label and its variables, for
            example ``panels={"ALT (U/L)": {"value": "alt", "day": "day"}}``.
            ``"value"`` and ``"day"`` draw a line, ``"start"`` and ``"end"`` draw bars,
            all three draw bars as high as the value, for example a dose. ``"day"``
            alone draws a symbol. ``"lln"`` and ``"uln"``, each a variable or a number,
            are the limits of normal. ``"text"`` names the rows of the bars, or stands
            beside the points. ``"color"`` is a variable that sets the color.
            ``"data"``, ``"where"`` and ``"id"`` choose the rows of this panel.
        id: Variable that identifies the subject, for example ``id="patient"``.
        by: Variable with the group of the subject, for example ``by="arm"``. The group
            stands beside the id.
        where: Selects rows, for example ``where={"visit": ["Week 2", "Week 4"]}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        time_unit: Unit of the time in the data, for example ``time_unit="weeks"``. With
            days, a bar includes its last day, and there is no day 0. ``None``: the unit
            is not known.
        display_unit: Unit to convert the times to, for example
            ``display_unit="months"``. A month has 30.4375 days.
        start: Where the time axis begins, in the unit that is shown, for example
            ``start=-30``. Default: 0, or the first value if it is earlier. A period
            that ended before is counted in a note.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the values of a variable, for example
            ``levels={"severity": ["Mild", "Severe"]}``.
        labels: Labels for your variables, for example ``labels={"sev": "Severity"}``.

    Returns:
        A `Figure`. ``.numbers`` has a row for each bar and symbol.

    Raises:
        InputError: A variable or a subject does not exist, or the words of a panel do
            not fit together.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> labs = pd.DataFrame({"id": 7, "day": [1, 8, 15], "alt": [22, 90, 41]})
        >>> plot = ts.plot.profile(labs, 7, id="id", panels={
        ...     "ALT (U/L)": {"value": "alt", "day": "day", "lln": 0, "uln": 45},
        ... })
        >>> list(plot.numbers["range"])
        ['', 'above', '']
    """
    data, subject = _read.split_first(data, subject)
    if not isinstance(panels, Mapping) or not panels:
        raise InputError(
            'profile(): say what to draw: panels={"Weight (kg)": {"data": visits, '
            '"value": "weight", "day": "day"}}.'
        )
    words = {
        "id": id, "by": by, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels,
    }  # fmt: skip
    asked = _read.question("profile", data, words, *panels.values())
    who = one.subjects_of(asked, subject)
    time = _read.time_of(time_unit, display_unit)

    def read(subjects: Sequence[int]) -> tuple[list[_Part], _Notes]:
        notes = _Notes(one.codes_of(asked, subjects[0]))
        return [
            _read_part(asked, str(name), said, subjects, time, notes)
            for name, said in panels.items()
        ], notes

    every, _ = read(who)  # a level has the same color for every subject
    look = one.looks([p.section for p in every])
    pages = [_Page(asked, s, *read([s]), look, time, start).spec() for s in who]
    groups = tuple(dict.fromkeys(g for p in pages for g in p.groups))
    parts = {k: v for p in pages for k, v in p.parts.items()}
    pages = [replace(p, groups=groups, parts=parts) for p in pages]
    return Figure._of(replace(pages[0], others=tuple(pages[1:])))


# ---- reading


class _Notes(list[str]):
    """What was left out, each once."""

    def note(self, text: str) -> None:
        if text not in self:
            self.append(text)


@dataclass(frozen=True)
class _Point:
    day: float
    value: float = 0.0
    level: str | None = None
    low: float = -np.inf
    high: float = np.inf
    text: str = ""

    @property
    def side(self) -> str:
        """Above or below the normal range, or empty."""
        if self.value > self.high:
            return "above"
        return "below" if self.value < self.low else ""


@dataclass(frozen=True)
class _Part:
    """What one panel holds, before anything is drawn."""

    name: str
    kind: str
    section: one.Section
    """The name, the levels, and the bars if there are any."""
    points: Mapping[int, list[_Point]] = field(default_factory=dict)


def _read_part(
    asked: Ask, name: str, said: Any, who: Sequence[int], time: _read.Time,
    notes: _Notes,
) -> _Part:  # fmt: skip
    word = f"panels=, {name!r}"
    if isinstance(said, Mapping):
        for key, method in (("y_axis", "y_axis("), ("y_lines", "add_refline(y=..., ")):
            if key in said:
                raise InputError(
                    f"{word}: {key!r} is a method now: .{method}panel={name!r})."
                )
    one.check_keys(said, [*dict.fromkeys(k for v in WORDS.values() for k in v)], word)
    kind = _kind(said, word)
    for key in said:
        if key not in WORDS[kind]:
            raise InputError(
                f"{word}: {key!r} has no meaning in this panel. "
                + nearest(key, WORDS[kind])
            )
    draft: Any = notes
    if kind in ("amount", "bar"):
        section = one.read_section(
            asked, name, said, who, time, draft, word, WORDS[kind]
        )
        return _Part(name, kind, section)
    split, points = _read_points(asked, name, kind, said, who, time, notes, word)
    return _Part(name, kind, one.Section(name, {s: [] for s in who}, split), points)


def _kind(said: Mapping[str, Any], word: str) -> str:
    """What the variables mean together."""
    has = {k for k in ("value", "day", "start", "end") if said.get(k) is not None}
    if "day" in has and has & {"start", "end"}:
        raise InputError(f'{word}: write "day", or "start" and "end", not both.')
    if "day" in has:
        return "value" if "value" in has else "event"
    if has & {"start", "end"}:
        return "amount" if "value" in has else "bar"
    raise InputError(
        f'{word}: say when: "day" for a value or an event of one day, "start" and '
        '"end" for something that lasts.'
    )


def _read_points(
    asked: Ask, name: str, kind: str, said: Mapping[str, Any], who: Sequence[int],
    time: _read.Time, notes: _Notes, word: str,
) -> tuple[_read.Split | None, dict[int, list[_Point]]]:  # fmt: skip
    table, subject = one.rows_of(asked, said, word)
    keep = np.isin(subject, who)
    table, subject = table.keep(keep), subject[keep]
    day = table.finite(said["day"], f"{word}: day") * time.factor
    value = np.zeros(table.count)
    if kind == "value":
        value = table.finite(said["value"], f"{word}: value")
    lost = np.isnan(day) | np.isnan(value)
    if lost.any():
        what = "a missing day or value" if kind == "value" else "a missing day"
        notes.note(f"{name}: {many(int(lost.sum()), 'record')} with {what} not shown.")
    level: list[str | None] = [None] * table.count
    split = None
    if said.get("color") is not None:
        level, split = one.levels_in(asked, table, said["color"], f"{word}: color")
    text = [""] * table.count
    if said.get("text") is not None:
        own = table.values(table.need(said["text"], f"{word}: text"))
        text = ["" if v is None else text_of(v) for v in own]
    ends = []
    for key, none in (("lln", -np.inf), ("uln", np.inf)):
        at = said.get(key)
        limit = np.full(table.count, none)
        if isinstance(at, int | float) and not isinstance(at, bool):
            limit = np.full(table.count, float(at))
        elif at is not None:
            limit = table.finite(str(at), f"{word}: {key}")
        ends.append(np.where(np.isnan(limit), none, limit))
    points: dict[int, list[_Point]] = {int(s): [] for s in who}
    for i in np.flatnonzero(~lost):
        when, height, low, high = (float(v[i]) for v in (day, value, *ends))
        points[int(subject[i])].append(
            _Point(when, height, level[i], low, high, text[i])
        )
    return split, {
        s: sorted(dict.fromkeys(p), key=lambda p: p.day) for s, p in points.items()
    }


# ---- what is drawn

DATA = ("lines", "points", "bars", "arrows", "marks", "shading", "data_labels")


class _Page:
    """The panels of one subject."""

    def __init__(
        self, asked: Ask, subject: int, parts: Sequence[_Part], notes: _Notes,
        look: Mapping[str, Style], time: _read.Time, start: float | None,
    ) -> None:  # fmt: skip
        self.asked, self.subject, self.parts = asked, subject, parts
        self.notes, self.look, self.time = notes, look, time
        self.id = _read.subject_names(asked)[subject]
        self.levels: list[Entry] = []
        self.signs: list[Entry] = []
        """What a symbol or the shaded range means, for all panels."""
        self.rows: list[dict[str, Any]] = []
        self.counts: list[dict[str, Any]] = []
        days = [p.day for part in parts for p in part.points.get(subject, ())]
        self.low = min([0.0, *days]) if start is None else float(start)
        last = one.last_known([p.section for p in parts], subject)
        self.high = max([last, *days, self.low + (7 if time.unit == "days" else 1)])

    def spec(self) -> Spec:
        time, title = self.time, one.title_of(self.asked, self.subject)
        x = Axis(one.time_label(time), low=self.low, high=self.high, unit=time.unit,
                 most=8, grid=True)  # fmt: skip
        panels = tuple(replace(self._panel(p), x=x) for p in self.parts)
        marks = [m for p in panels for m in p.marks]
        entries = (*self.levels, *self.signs)
        seen = {m.part for m in marks} | {"arrows" for m in marks if m.open}
        groups = [m.group for m in marks] + [e.group for e in entries]
        names = ", ".join(p.name for p in self.parts)
        return Spec(
            "profile",
            {
                k: v for k, v in parts_of("profile").items()
                if k in seen or k not in DATA
            },
            panels, groups=tuple(dict.fromkeys(g for g in groups if g)),
            entries=entries, notes=tuple(self.notes),
            alt=f"Profile of {title[0].lower()}{title[1:]}. Panels: {names}",
            numbers=tuple(self.rows), statistics=tuple(self.counts),
            data=self.asked.data, heading=title, stacked=True,
            file={str(self.asked.people.id): self.id},
        )  # fmt: skip

    def _panel(self, part: _Part) -> Panel:
        points = part.points.get(self.subject, [])
        spans = self._shown(part)
        if points:
            self._tell_points(part, points)
        if spans:
            self._tell_spans(part, spans)
        if part.kind == "value" and points:
            return self._values(part, points)
        if part.kind == "event" and points:
            return self._events(part, points)
        if part.kind == "amount" and spans:
            return self._amounts(part, spans)
        if part.kind == "bar" and spans:
            return self._bars(part)
        return _in_rows(part, ["None" if part.kind in ("bar", "event") else "No data"])

    def _group(self, part: _Part, level: str | None) -> str:
        return level or (UNKNOWN if part.section.split else "")

    def _legend(
        self, part: _Part, seen: Iterable[str | None], sample: Callable[[str], Entry]
    ) -> None:
        """The levels of this panel, unless another one has them already."""
        split = part.section.split
        if split is None:
            return
        seen = {*seen}
        for name in [*split.in_legend(seen), *([UNKNOWN] if None in seen else [])]:
            if (new := replace(sample(name), title=split.label)) not in self.levels:
                self.levels.append(new)

    def _sign(self, text: str, part: str, own: Mapping[str, Any]) -> None:
        if not any(e.label == text for e in self.signs):
            self.signs.append(Entry(text, part, own=own))

    # ---- periods

    def _shown(self, part: _Part) -> list[one.Span]:
        """Those that did not end before the axis begins. A note counts the others."""
        spans = part.section.spans[self.subject]
        out = [s for s in spans if not one.gone(s, self.low)]
        if len(out) < len(spans):
            first = f"{self.low:g}".replace("-", "\N{MINUS SIGN}")
            first = "day 1" if self.time.days and not self.low else first
            self.notes.note(
                f"{part.name}: {len(spans) - len(out)} ended before {first}, not shown."
            )
        return out

    def _tell_spans(self, part: _Part, spans: Sequence[one.Span]) -> None:
        for s in spans:
            self._row(part, "bar", s.text, s.level, s.start, s.end, s.value)
        lost = sum(s.start != s.start for s in spans)
        going = sum(s.end != s.end for s in spans)
        self._count(part, {"periods": len(spans), "without a start": lost,
                           "without an end": going})  # fmt: skip
        if lost:
            self.notes.note(
                f"{part.name}: {many(lost, 'bar')} without a recorded start."
            )

    def _bars(self, part: _Part) -> Panel:
        """A row for each name. Bars that would cover each other get two rows."""
        lanes = one.lanes_of(part.section, self.subject, self.low)
        found = [(s, i - 0.31, i + 0.31) for i, v in enumerate(lanes) for s in v.spans]
        marks = [
            self._mark(part, level, [v for v in found if v[0].level == level])
            for level in dict.fromkeys(s.level for s, _, _ in found)
        ]
        return _in_rows(part, [v.text for v in lanes], marks)

    def _amounts(self, part: _Part, spans: Sequence[one.Span]) -> Panel:
        """Bars that are as high as their value. The lower one stands in front."""
        order = sorted(spans, key=lambda s: -(s.value or 0.0))
        marks = [self._mark(part, s.level, [(s, 0.0, s.value or 0.0)]) for s in order]
        y = Axis(high=order[0].value or 1.0, flat=True, most=3, grid=True)
        return Panel(part.name, tuple(marks), y=y, height=HEIGHT["amount"])

    def _mark(
        self, part: _Part, level: str | None,
        found: Sequence[tuple[one.Span, float, float]],
    ) -> Mark:  # fmt: skip
        """Bars of one level. An end that is not known goes on to the edge."""

        def fill(name: str) -> dict[str, Any]:
            return fill_of(self.look[part.name if name in ("", UNKNOWN) else name])

        self._legend(part, {s.level for s in self._shown(part)},
                     lambda name: Entry(name, "bars", name, fill(name)))  # fmt: skip
        group = self._group(part, level)
        return spans_mark(found, group, fill(group))

    # ---- values and events

    def _tell_points(self, part: _Part, points: Sequence[_Point]) -> None:
        value = part.kind == "value"
        for p in points:
            self._row(
                part, part.kind, p.text, p.level, p.day, p.day,
                p.value if value else None, p.low, p.high, p.side if value else None,
            )  # fmt: skip
        count: dict[str, float] = {f"{part.kind}s": len(points)}
        if value:
            count |= {
                "lowest": min(p.value for p in points),
                "highest": max(p.value for p in points),
                "above the range": sum(p.side == "above" for p in points),
                "below the range": sum(p.side == "below" for p in points),
            }
        self._count(part, count)

    def _values(self, part: _Part, points: Sequence[_Point]) -> Panel:
        """A line for each level, over the normal range."""
        marks = self._range(part, points)
        colors: dict[str, str] = {}
        for level in dict.fromkeys(p.level for p in points):
            group, own = (
                self._group(part, level),
                [p for p in points if p.level == level],
            )
            colors[group] = self.look[level].line if level else LINES[0]
            color = {"color": colors[group]}
            x, y = np.array([(p.day, p.value) for p in own]).T
            line = {**color, "linestyle": "solid", "linewidth": 1.4}
            marks.append(
                Mark(
                    "lines", "line", x, y, group=group, own=line, tip=group or part.name
                )
            )
            for side, sign in SIDES.items():
                here = np.array([p.side == side for p in own])
                if here.any():
                    look = {**color, "marker": sign, "markersize": 6.0 if side else 4.5}
                    marks.append(Mark("points", "points", x[here], y[here], group=group,
                                      own=look))  # fmt: skip
        self._legend(
            part, {p.level for p in points},
            lambda name: Entry(name, "lines", name, {"color": colors.get(name, INK),
                               "linewidth": 1.4, "marker": "o"}, sign="points"),
        )  # fmt: skip
        for side in ("above", "below"):
            if any(p.side == side for p in points):
                look = {"color": INK, "marker": SIDES[side], "markersize": 6.0}
                self._sign(f"{side.capitalize()} the normal range", "points", look)
        marks += _texts(points, [p.value for p in points])
        shown = [v for p in points for v in (p.value, p.low, p.high) if np.isfinite(v)]
        low, high = min(shown), max(shown)
        if any(p.text for p in points):  # room for the text of the highest value
            high += 0.25 * (high - low)
        y_ = Axis(low=low, high=high, most=5, grid=True)
        return Panel(part.name, tuple(marks), y=y_, height=HEIGHT["value"])

    def _range(self, part: _Part, points: Sequence[_Point]) -> list[Mark]:
        """The normal range. It can change from day to day, but not between levels."""
        limits = {(p.low, p.high) for p in points}
        if limits == {(-np.inf, np.inf)}:
            return []
        if len(limits) > 1 and len({p.level for p in points}) > 1:
            self.notes.note(
                f"{part.name}: normal ranges not shown because they differ."
            )
            return []
        self._sign("Normal range", "shading", {})
        days = np.array([p.day for p in points])
        ends = [-np.inf, *(days[1:] + days[:-1]) / 2, np.inf]
        found: list[list[float]] = []
        for p, start, end in zip(points, ends, ends[1:], strict=False):
            if found and found[-1][1::2] == [p.low, p.high]:
                found[-1][2] = end
            else:
                found.append([start, p.low, end, p.high])
        return [Mark("shading", "bars", *np.array(found).T)]

    def _events(self, part: _Part, points: Sequence[_Point]) -> Panel:
        """A row for each level, so that no symbol covers another."""
        seen = {p.level for p in points}
        split = part.section.split
        rows = [""] if split is None else split.in_legend(seen)
        rows += [UNKNOWN] if split and None in seen else []
        at = [rows.index(self._group(part, p.level)) for p in points]
        marks = []
        for i, name in enumerate(rows):
            x = np.array([p.day for p, k in zip(points, at, strict=True) if k == i])
            style = self.look[part.name if name in ("", UNKNOWN) else name]
            plain = split is None or len(split.levels) > MOST or name == UNKNOWN
            # Triangles already mean above or below the normal range.
            own = {"color": INK if plain else style.line, "marker": "D"}
            if len(x):
                marks.append(Mark("marks", "points", x, np.full(len(x), float(i)),
                                  group=name, own=own))  # fmt: skip
        return _in_rows(part, rows, [*marks, *_texts(points, at)])

    # ---- the numbers

    def _row(
        self, part: _Part, kind: str, text: str, level: str | None, start: float,
        end: float, value: float | None, low: float = -np.inf, high: float = np.inf,
        side: str | None = None,
    ) -> None:  # fmt: skip
        known = [v if np.isfinite(v) else None for v in (start, end, low, high)]
        self.rows.append(
            {
                "subject": self.id, "panel": part.name, "part": kind, "text": text,
                "group": self._group(part, level), "start": known[0], "end": known[1],
                "value": value, "lln": known[2], "uln": known[3], "range": side,
            }
        )  # fmt: skip

    def _count(self, part: _Part, found: Mapping[str, float]) -> None:
        self.counts += [
            {"subject": self.id, "panel": part.name, "statistic": k, "value": float(v)}
            for k, v in found.items()
        ]


def fill_of(style: Style) -> dict[str, Any]:
    """The look of bars in this color."""
    return {
        "color": style.fill,
        "hatch": style.hatch,
        "edgecolor": EDGE,
        "linewidth": 0.5,
    }


def spans_mark(
    found: Sequence[tuple[one.Span, float, float]], group: str, own: Mapping[str, Any]
) -> Mark:
    """Periods as bars, each from one height to another."""
    start, end, y, y2 = np.array([(s.start, s.end, a, b) for s, a, b in found]).T
    texts = [
        ", ".join(filter(None, (s.text, s.level, _amount(s.value))))
        for s, _, _ in found
    ]
    return Mark(
        "bars", "bars", np.where(np.isnan(start), -np.inf, start), y,
        np.where(np.isnan(end), np.inf, end), y2, group, own, texts=texts, open=True,
        least=np.full(len(found), SHORTEST),
    )  # fmt: skip


def _in_rows(part: _Part, names: Sequence[str], marks: Sequence[Mark] = ()) -> Panel:
    """A panel without numbers: a row for each name, from top to bottom."""
    y = Axis(kind="names", names=tuple(names), reverse=True)
    return Panel(part.name, tuple(marks), y=y, rows=len(names))


def _texts(points: Sequence[_Point], at: Sequence[float]) -> list[Mark]:
    """The texts of ``"text"``, beside their points."""
    if not any(p.text for p in points):
        return []
    x, y = np.array([p.day for p in points]), np.array(at, float)
    texts = [p.text for p in points]
    return [Mark("data_labels", "text", x, y, texts=texts, free=True)]


def _amount(value: float | None) -> str:
    return "" if value is None else f"{value:g}"
