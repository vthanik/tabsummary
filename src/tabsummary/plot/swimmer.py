"""One lane for each subject: how long, and what happened when."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Floats, Mask, text_of
from .._errors import InputError, nearest
from .._groups import many
from .._order import sort_of
from .._package_words import SortNames, Word
from . import _events, _marks, _one_subject, _read, _rows
from ._base import even_pages
from ._colors import EDGE, Style, styles
from ._parts import parts_of
from ._spec import SHORTEST, Axis, Entry, Mark, Panel, Spec, TextColumn, no_values
from .figure import Figure, of_study

KEYS = ("data", "start", "end", "color", "where", "id")
UNKNOWN = "Not recorded"
PLAIN, EMPTY, THIN = "#8FB1DC", "#FFFFFF", "#33415C"
"""A lane without groups, one without a value, and inner bars without a color."""
HALF = {"bars": 0.34, "inner_bars": 0.18}
"""Half the height of a bar, as a share of its lane."""
ON_A_PAGE = 20
NAMED = 50
"""More lanes than this in a picture are thin, and have no names beside them."""
LANE, SYMBOL, HIGHEST = 14.0, 7.2, 420.0
"""In points: a lane, the room of a symbol in it, and lanes that need more height."""


@dataclass(frozen=True)
class Piece:
    """A bar in a lane, in the unit of the axis."""

    subject: int
    start: float
    end: float
    level: str | None = None


@dataclass(frozen=True)
class _Bars:
    """All bars of one kind, and what their colors mean."""

    part: str
    pieces: Sequence[Piece]
    split: _read.Split | None = None
    of_subject: bool = False
    """Does the color say something about the subject, and not about a piece?"""
    name: str = ""
    """What the legend calls bars without a color."""
    lengths: bool = False
    """Only their lengths are known. A length of 0 is no bar."""

    @property
    def word(self) -> str:
        """In the data frames of the figure: ``"inner bar"``."""
        return self.part[:-1].replace("_", " ")


@of_study
def swimmer(
    data: IntoDataFrame | None = None,
    bars: str | Mapping[str, Any] | None = None,
    *,
    color: str | Mapping[str, Any] | None = None,
    inner_bars: str | Mapping[str, Any] | None = None,
    marks: Mapping[str, str | Mapping[str, Any]] | None = None,
    ongoing: Mapping[str, Any] | None = None,
    columns: str | Sequence[str] | Mapping[str, str] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    sort: Literal["alphabetical"] | None = None,
    sort_by: SortNames | None = None,
    ascending: bool | Sequence[bool] | None = None,
    id: str | None = None,
    by: str | Sequence[str] | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    display_unit: Literal["days", "weeks", "months", "years"] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a swimmer plot: one lane for each subject, the longest at the top.

    The lanes usually show the time on treatment. ``marks`` adds events such as a
    response or a death, and ``ongoing`` an arrow for subjects still on treatment. To
    change a part, call the method with its name: ``.marks(group="Death",
    marker="square")``, ``.x_axis(ticks="every 3")``, ``.group("CR", color="green")``.

    Args:
        data: Data frame with one row for each subject. After ``ts.subject_data`` you
            can leave it out: ``patients.plot.swimmer("months")``.
        bars: The lanes: a variable with their length, for example ``bars="months"``.
            For several bars in a lane, such as doses, a dictionary with the variables:
            ``bars={"data": doses, "start": "first_day", "end": "last_day", "color":
            "dose"}``. ``"where"`` and ``"id"`` choose the rows. With dates, the axis is
            a calendar.
        color: Variable with the color of the lanes, for example ``color="response"``.
            Or a dictionary for a value in another data frame, ``{"data": scans,
            "value": "best"}``. Default: the groups of ``by``.
        inner_bars: Thinner bars on the lanes, such as the time in response, for example
            ``inner_bars={"data": responses, "start": "first", "end": "last"}``. A
            variable or a dictionary, as in ``bars``.
        marks: Events as symbols in the lanes: for each its name and the variable with
            its time, for example ``marks={"Death": "month_of_death"}``. A dictionary
            has the words ``"data"``, ``"day"``, ``"where"``, ``"keep"``, ``"split"``,
            ``"text"`` and ``"id"``.
        ongoing: Which subjects are still on treatment, for example ``ongoing={"status":
            "ONGOING"}``. An arrow stands at the end of their lanes.
        columns: Further variables of text beside the lanes, for example
            ``columns=["age", "sex"]``, or with a label ``{"age": "Age"}``.
            ``.text_columns()`` moves them.
        panels: Variable that splits the figure, one plot for each value, for example
            ``panels="arm"``.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: Number of lanes in one picture. Default: up to 20, divided evenly. A
            report gets a page for each picture.
        sort: ``"alphabetical"``: the lanes in the order of the ids. Default: the
            longest lane first, which also decides between equal values of ``sort_by``.
        sort_by: In place of ``sort``: a variable of the subjects, for example
            ``sort_by="response"``, or a list.
        ascending: The direction. ``True``: smallest value first, or the first level. A
            list has a value for each variable. Without ``sort`` and ``sort_by``,
            ``ascending=True`` puts the shortest lane first.
        id: Variable that identifies the subject, for example ``id="patient"``.
        by: Variable with the group of the subject, for example ``by="arm"``. It sets
            the color, unless there is ``color``.
        where: Selects rows, for example ``where={"arm": "Drug"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        time_unit: Unit of the time in the data, for example ``time_unit="months"``. It
            stands in the label of the axis. With days and a start, a bar includes its
            last day.
        display_unit: Unit to convert the times to, for example
            ``display_unit="months"``. A month has 30.4375 days.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the values of a variable, for example
            ``levels={"dose": ["Low", "High"]}``. A list for the variable in ``id``
            chooses the subjects and their order.
        labels: Labels for your variables, for example
            ``labels={"patient": "Patient"}``.

    Returns:
        A `Figure`. ``.numbers`` has a row for each bar, symbol and arrow.

    Raises:
        InputError: A variable or a value does not exist, a bar ends before it starts,
            or a subject has two lengths.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame(
        ...     {"id": ["a", "b"], "weeks": [12, 30], "died": [9, None]}
        ... )
        >>> plot = ts.plot.swimmer(people, "weeks", id="id", marks={"Death": "died"})
        >>> list(plot.numbers["subject"])
        ['b', 'a', 'a']
    """
    data, bars = _read.split_first(data, bars)
    if bars is None:
        raise InputError('swimmer(): say how long the lanes are: bars="months".')
    if per_page is not None and (not isinstance(per_page, int) or per_page < 1):
        raise InputError(f"per_page=: write a number of lanes, 25, not {per_page!r}.")
    words = {
        "id": id, "by": by, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels, "marks": marks,
    }  # fmt: skip
    asked = _read.question("swimmer", data, words, bars, color, inner_bars)
    time, clock = _read.time_of(time_unit, display_unit), _events.Clock()
    for text in asked.people.notes:
        clock.note(text)
    kinds = [_read_bars(asked, bars, color, "bars", time, clock)]
    if inner_bars is not None:
        kinds.append(_read_bars(asked, inner_bars, None, "inner_bars", time, clock))
    if clock.dated["x"]:
        _read.no_unit(time_unit, display_unit, None)
    order = sort_of(sort, sort_by, (Word.ALPHABETICAL,))
    figure = _Swimmer(asked, kinds, time, clock, panels, order, ascending)
    figure.read_events(marks, ongoing)
    figure.read_columns(columns)
    label = "Date" if clock.dated["x"] else _label(asked, bars, time)
    return Figure._of(figure.spec(label, per_page))


# ---- reading


def _read_bars(
    asked: Ask, said: Any, color: Any, part: str, time: _read.Time,
    clock: _events.Clock,
) -> _Bars:  # fmt: skip
    word = f"{part}="
    if isinstance(said, str):
        out = _lengths(asked, said, color, part, time, clock)
    elif not isinstance(said, Mapping):
        raise InputError(f'{word} write a variable, or {{"start": ..., "end": ...}}.')
    elif color is not None:
        raise InputError('color=: with a dictionary in bars=, write "color" in it.')
    else:
        for key in said:
            if key not in KEYS:
                raise InputError(
                    f"{word}: {key!r} is not known. {nearest(key, KEYS)}"
                )
        if said.get("end") is None:
            raise InputError(f'{word}: name the variable with the "end".')
        out = periods(asked, said, part, time, clock)
    if hidden := _hidden(out.pieces):
        clock.note(f"Not visible: {many(hidden, 'bar')} behind another bar ({word}).")
    return out


def _lengths(
    asked: Ask, name: str, color: Any, part: str, time: _read.Time,
    clock: _events.Clock,
) -> _Bars:  # fmt: skip
    """One bar for each subject. It starts at 0."""
    word = f"{part}="
    table = asked.people.table if name in asked.people.table.names else asked.data
    if name in table.names and table.is_date(name):
        raise InputError(
            f"{word}: {name} holds dates, so a bar needs its start too: "
            f'{word}{{"start": "first_date", "end": "{name}"}}.'
        )
    clock.holds("x", False, f"{word}: {name}")
    length = _read.subject_numbers(asked, name, word) * time.factor
    if (length < 0).any():
        raise InputError(f"{word}: {name} holds a length below 0.")
    split = None
    if part == "bars":
        split = _read.group_split(asked) if color is None else (
            _read.split_by(asked, color, "color="))  # fmt: skip
    pieces = [
        Piece(int(i), 0.0, float(length[i]), split.of(int(i)) if split else None)
        for i in np.flatnonzero(~np.isnan(length) & _read.in_groups(asked))
    ]
    return _Bars(part, pieces, split, part == "bars", table.label(name), True)


def periods(
    asked: Ask, said: Mapping[str, Any], part: str, time: _read.Time,
    clock: _events.Clock, word: str = "", thing: str = "bar",
) -> _Bars:  # fmt: skip
    """Bars with a start and an end, each perhaps in its own color.

    ``word``, ``thing``: how the errors call the argument and one of its bars.
    """
    where, word = "" if word else f" ({part}=)", word or f"{part}="
    table, subject = _one_subject.rows_of(asked, said, word)
    end = clock.column("x", table, said["end"], f"{word}: end")
    start = np.zeros(table.count)
    if said.get("start") is not None:
        start = clock.column("x", table, said["start"], f"{word}: start")
        if (end < start).any():
            i = int(np.flatnonzero(end < start)[0])
            who = text_of(table.values(str(said.get("id") or asked.people.id))[i])
            raise InputError(
                f"{word}: a {thing} of subject {who} ends before it starts."
            )
        if clock.dated["x"]:
            end = clock.through(end)
        elif time.days:  # day 5 to day 7 are three days, and there is no day 0
            start = np.where(start > 0, start - 1, start)
            end = np.where(end < 0, end + 1, end)
    elif clock.dated["x"]:
        raise InputError(
            f'{word}: with dates, a bar needs a "start" too: {{"start": "first_date", '
            f'"end": "{said["end"]}"}}.'
        )
    elif (end < 0).any():
        raise InputError(f"{word}: {said['end']} holds a length below 0.")
    use = (subject >= 0) & _read.in_groups(asked)[subject]
    known = ~(np.isnan(start) | np.isnan(end))
    if lost := int((use & ~known).sum()):
        clock.note(f"Not shown: {many(lost, thing)} with missing start or end{where}.")
    level: list[str | None] = [None] * table.count
    split = None
    if (name := said.get("color")) is not None:
        level, split = _one_subject.levels_in(asked, table, name, f"{word}: color")
    pieces = [
        Piece(int(subject[i]), start[i] * time.factor, end[i] * time.factor, level[i])
        for i in np.flatnonzero(use & known)
    ]
    return _Bars(part, pieces, split, False, table.label(said["end"]))


def _hidden(pieces: Sequence[Piece]) -> int:
    """Bars that a later bar of the same subject covers from start to end."""
    later: dict[int, list[Piece]] = {}
    count = 0
    for one in reversed(pieces):
        seen = later.setdefault(one.subject, [])
        count += any(
            o.start <= one.start and one.end <= o.end and o.level != one.level
            for o in seen
        )
        seen.append(one)
    return count


def _label(asked: Ask, bars: Any, time: _read.Time) -> str:
    label = column = "Time"
    if isinstance(bars, str):
        table = asked.people.table
        column, label = bars, (table if bars in table.names else asked.data).label(bars)
    return _read.time_label(label, column, time.unit)


def _looks(kinds: Sequence[_Bars]) -> list[dict[str, dict[str, Any]]]:
    """By kind of bars: the look of each level. No two levels have the same color."""
    out, before = [], dict[str, Style]()
    for kind in kinds:
        split, inner = kind.split, kind.part == "inner_bars"
        edge = (
            {"edgecolor": "white"} if inner else {"edgecolor": EDGE, "linewidth": 0.5}
        )
        found: dict[str, dict[str, Any]] = {}
        if split is None:
            fill = THIN if inner else PLAIN
            found[kind.name if inner else ""] = {"color": fill, **edge}
        else:
            look = styles(split.levels, number=split.number, places=split.places)
            taken = {s.fill for k, s in before.items() if k not in split.levels}
            if taken & {s.fill for s in look.values()}:
                look = styles([*before, *(k for k in split.levels if k not in before)])
            before |= look
            for name in split.levels:
                own = look[name]
                found[name] = {"color": own.fill, "hatch": own.hatch, **edge}
            found[UNKNOWN] = {"color": EMPTY, **edge, "edgecolor": EDGE}
        out.append(found)
    return out


# ---- what is drawn


class _Swimmer:
    def __init__(
        self, asked: Ask, kinds: Sequence[_Bars], time: _read.Time,
        clock: _events.Clock, panels: str | None, sort: Any, ascending: Any,
    ) -> None:  # fmt: skip
        self.asked, self.kinds, self.time, self.clock = asked, kinds, time, clock
        self.names = _rows.names_of(asked)
        self.looks = _looks(kinds)
        first, end = (np.full(len(self.names), v) for v in (np.inf, np.nan))
        for p in kinds[0].pieces:
            first[p.subject] = min(first[p.subject], p.start)
            end[p.subject] = np.nanmax([end[p.subject], p.end])
        self.end: Floats = end
        length = end - first if clock.dated["x"] else end
        inside = _read.in_groups(asked)
        self.shown: Mask = ~np.isnan(end) & inside
        self.panels, split = _read.panels_of(asked, panels, [kinds[0].split])
        self.panel_of = split.code if split else np.zeros(len(end), int)
        self.shown &= self.panel_of >= 0
        lost = {"with no bar": int((inside & ~self.shown).sum())}
        clock.note(_read.not_shown(int(inside.sum()), lost))
        self.order = _rows.subjects_in_order(
            asked, {int(s): float(length[s]) for s in np.flatnonzero(self.shown)},
            sort, ascending, clock.note,
        )  # fmt: skip
        self.shown = np.isin(np.arange(len(end)), self.order)
        self.marks: list[_marks.Mark] = []
        self.going: Mask = np.zeros(len(end), bool)
        self.rows: list[dict[str, Any]] = []

    def read_events(self, marks: Any, ongoing: Any) -> None:
        last = np.array([self.clock.last(v / self.time.factor) for v in self.end])
        self.marks = _events.read(
            self.asked, marks, self.clock, self.shown, last, self.time
        )
        for kind in self.kinds:
            if kind.split is not None:
                _events.unlike(self.marks, kind.split.levels, kind.split.name)
        if ongoing is None:
            return
        if not isinstance(ongoing, Mapping) or not ongoing:
            raise InputError(
                "ongoing=: say which subjects are still on treatment, for example "
                'ongoing={"status": "ONGOING"}.'
            )
        _, subject = _marks._own_table(self.asked, {"where": ongoing}, "ongoing=")
        self.going[subject[subject >= 0]] = True
        self.going &= self.shown

    def read_columns(self, said: Any) -> None:
        """The id first, then what the user names."""
        table, id = self.asked.people.table, self.asked.people.id
        self.columns = [("subject", table.label(id) if id else "Subject", self.names)]
        if isinstance(said, str):
            said = [said]
        if not isinstance(said, Mapping):
            said = {
                name: (table if name in table.names else self.asked.data).label(name)
                for name in said or ()
            }
        for name, head in said.items():
            texts = _read.subject_text(self.asked, name, "columns=")
            self.columns.append((name, str(head), texts))

    def spec(self, label: str, per_page: int | None) -> Spec:
        lists = [
            [s for s in self.order if self.panel_of[s] == i]
            for i in range(len(self.panels))
        ]
        longest = max(1, *map(len, lists))
        down = -(-len(lists) // 2)
        # Without a word of the user: pages of the same length, none nearly empty.
        each = per_page or even_pages(longest, max(ON_A_PAGE // down, 1))
        slots, pages = min(each, longest), -(-longest // each)
        x = self._axis(label)
        entries, groups = self._legend(), self._groups()
        if pages > 1 and any(e.label.endswith(")") for e in entries):
            self.clock.note("The numbers in the legend are those of all pictures.")
        found = []
        for page in range(pages):
            self.rows = []
            panels = tuple(
                self._panel(name, own[page * each : (page + 1) * each], own, slots, x)
                for name, own in zip(self.panels, lists, strict=True)
            )
            seen = {m.part for p in panels for m in p.marks}
            found.append((page, panels, seen, tuple(self.rows)))
        every = set().union(*(seen for _, _, seen, _ in found))
        alone = slots > NAMED
        optional = {"inner_bars", "marks", "data_labels"}
        optional |= {"text_columns"} if alone else set()
        parts = {
            k: v for k, v in parts_of("swimmer").items()
            if k in every or k not in optional
        }  # fmt: skip
        alone_ = "Beside so many lanes there is no room for text. Write per_page=50."
        if alone:
            self.clock.note(
                f"The names of the subjects are not shown beside {slots} lanes."
            )
        who = _read.people_text(int(self.shown.sum()))
        alt = f"Swimmer plot, {who}"
        specs = [
            Spec(
                "swimmer", parts, panels, groups=groups, entries=entries,
                notes=tuple(self.clock.notes),
                alt=alt + (f", picture {page + 1} of {pages}" if pages > 1 else ""),
                numbers=rows, statistics=self._statistics() if not page else (),
                data=self.asked.data, across=2,
                dates=frozenset({"start", "end"} if self.clock.dated["x"] else ()),
                needs={"text_columns": alone_} if alone else {},
                file={"page": str(page + 1)} if pages > 1 else {},
            )
            for page, panels, _, rows in found
        ]  # fmt: skip
        return replace(specs[0], others=tuple(specs[1:]))

    def _axis(self, label: str) -> Axis:
        """From 0, or from the first date, to a little beyond the last thing."""
        dated = bool(self.clock.dated["x"])
        pieces = [p for k in self.kinds for p in k.pieces if self.shown[p.subject]]
        days = [float(d) for m in self.marks for d in m.day]
        low = min([*([] if dated else [0.0]), *(p.start for p in pieces), *days],
                  default=0.0)  # fmt: skip
        high = max([low, *(p.end for p in pieces), *days])
        high = high if high > low else low + 1
        far = max(self.end[self.going], default=low) + 0.045 * (high - low)
        high = max(high + 0.015 * (high - low), far)
        return Axis(label, "date" if dated else "number", low, high, exact=True,
                    unit=self.time.unit, most=8, grid=True)  # fmt: skip

    def _panel(
        self, name: str, subjects: Sequence[int], everybody: Sequence[int], slots: int,
        x: Axis,
    ) -> Panel:  # fmt: skip
        """``slots``: so many lanes have room, also in a panel with fewer subjects."""
        ids, thin = [self.names[s] for s in subjects], slots > NAMED
        row = {s: float(i) for i, s in enumerate(subjects)}
        y = Axis(kind="none", low=-0.5, high=slots - 0.5, exact=True, reverse=True,
                 names=tuple(ids))  # fmt: skip
        marks = [
            m for kind, look in zip(self.kinds, self.looks, strict=True)
            for m in self._bars(kind, look, name, row, thin)
        ]  # fmt: skip
        going = [s for s in subjects if self.going[s]]
        if going:
            ends, at = self.end[going], np.array([row[s] for s in going])
            marks.append(Mark("arrows", "arrows", ends, at, group="Ongoing",
                              caps=3.0 if thin else 5.0))  # fmt: skip
            for s in going:
                last = self.clock.last(self.end[s])
                self._row(s, name, "ongoing", "Ongoing", "", last, last)
        marks += _events.symbols(self.marks, row, self._tip)
        for m in self.marks:
            for s, day, text in zip(m.subject, m.day, m.texts, strict=True):
                if int(s) in row:
                    self._row(int(s), name, "mark", m.name, text, day, day)
        if not subjects:
            empty = no_values(x, y)
            says = "No more subjects" if everybody else "No values"
            return Panel(name, (replace(empty, texts=(says,)),), x, y, rows=slots)
        columns = () if thin else tuple(
            TextColumn(head, [texts[s] for s in subjects], range(len(subjects)),
                       "left", "center" if i else "left", key=key, first=not i)
            for i, (key, head, texts) in enumerate(self.columns)
        )  # fmt: skip
        high = 4.0 * slots if thin else 0.0
        if not thin and (most := self._together(row, 0.015 * (x.high - x.low))) > 2:
            high = max(most * SYMBOL, LANE) * slots
        most_ = HIGHEST if thin else max(HIGHEST, LANE * slots)
        return Panel(name, tuple(marks), x, y, columns, 0 if thin else slots,
                     height=min(high, most_))  # fmt: skip

    def _together(self, row: Mapping[int, float], near: float) -> int:
        """The most symbols at one place of a lane: they stand above each other."""
        lanes: dict[int, list[float]] = {}
        for m in self.marks:
            for s, day in zip(m.subject, m.day, strict=True):
                if int(s) in row:
                    lanes.setdefault(int(s), []).append(float(day))
        return max((sum(0 <= other - day < near for other in own)
                    for own in lanes.values() for day in own), default=0)  # fmt: skip

    def _bars(
        self, kind: _Bars, look: Mapping[str, Mapping[str, Any]], panel: str,
        row: Mapping[int, float], thin: bool,
    ) -> list[Mark]:  # fmt: skip
        """A later bar of a subject lies on the earlier ones."""
        here = [p for p in kind.pieces if p.subject in row]
        plain = UNKNOWN if kind.split else next(iter(look))
        for p in sorted(here, key=lambda p: row[p.subject]):
            group = p.level or (plain if kind.split else "")
            self._row(p.subject, panel, kind.word, group, "", p.start,
                      self.clock.last(p.end))  # fmt: skip
        half, out = HALF[kind.part], []
        for level, own in _in_layers(here):
            group = level or plain
            a, b, y = np.array([(p.start, p.end, row[p.subject]) for p in own]).T
            least = SHORTEST * ((b > a) | (not kind.lengths))
            tips = [self._length(p, group if kind.split else "") for p in own]
            out.append(Mark(kind.part, "bars", a, y - half, b, y + half, group,
                            {**look[group], **({"linewidth": 0.0} if thin else {})},
                            texts=tips, open=True, least=least))  # fmt: skip
        return out

    def _length(self, p: Piece, level: str) -> str:
        """What the mouse shows at a bar."""
        clock, end = self.clock, self.clock.last(p.end)
        text = f"{p.end - p.start:.4g} {self.time.unit}".strip()
        if clock.dated["x"]:
            text = f"{clock.plain_place('x', p.start)} to {clock.plain_place('x', end)}"
        text = f"{self.names[p.subject]}: {text}"
        return f"{text}, {level}" if level else text

    def _tip(self, subject: int, name: str, day: float) -> str:
        return f"{self.names[subject]}: {name}, {self.clock.plain_place('x', day)}"

    def _row(
        self, subject: int, panel: str, part: str, group: str, text: str,
        start: float, end: float,
    ) -> None:  # fmt: skip
        self.rows.append(
            {
                "subject": self.names[subject], "panel": panel, "part": part,
                "group": group, "text": text, "start": float(start), "end": float(end),
            }
        )  # fmt: skip

    # ---- what stands around it

    def _groups(self) -> tuple[str, ...]:
        there = {e.group for e in self._legend()}
        names = [k for look in self.looks for k in look
                 if k and (k != UNKNOWN or k in there)]  # fmt: skip
        names += ["Ongoing"] if self.going.any() else []
        return tuple(dict.fromkeys([*names, *(m.name for m in self.marks)]))

    def _legend(self) -> tuple[Entry, ...]:
        """The colors, then the events. Where each subject has one, their number."""
        out: list[Entry] = []
        for kind, look in zip(self.kinds, self.looks, strict=True):
            split = kind.split
            if split is None:
                if kind.part == "inner_bars" and kind.pieces:
                    out.append(Entry(kind.name, kind.part, kind.name, look[kind.name],
                                     said=True))  # fmt: skip
                continue
            here = [p for p in kind.pieces if self.shown[p.subject]]
            seen = {p.level for p in here}
            for name in [*split.in_legend(seen), *([UNKNOWN] if None in seen else [])]:
                level = None if name == UNKNOWN and None in seen else name
                count = len({p.subject for p in here if p.level == level})
                label = f"{name} ({count})" if kind.of_subject else name
                new = Entry(label, kind.part, name, look[name], title=split.label)
                if not any(e.group == name and e.title == split.label for e in out):
                    out.append(new)
        if going := int(self.going.sum()):
            out.append(Entry(f"Ongoing ({going})", "arrows", "Ongoing", title="Events",
                             said=True))  # fmt: skip
        return (*out, *map(_events.entry, self.marks))

    def _statistics(self) -> tuple[dict[str, Any], ...]:
        """How many subjects have each color and each event, by panel."""
        out = []
        for i, panel in enumerate(self.panels):
            here = self.shown & (self.panel_of == i)
            found: list[tuple[str, str, int, int | None]]
            found = [("bar", "", int(here.sum()), None)]
            for kind in self.kinds:
                for name in kind.split.levels if kind.split else ():
                    own = [p.subject for p in kind.pieces
                           if p.level == name and here[p.subject]]  # fmt: skip
                    found.append((kind.word, name, len({*own}), len(own)))
            if self.going.any():
                found.append(
                    ("ongoing", "Ongoing", int((here & self.going).sum()), None)
                )
            for m in self.marks:
                own = [int(s) for s in m.subject if here[s]]
                found.append(("mark", m.name, len({*own}), len(own)))
            for part, group, people, events in found:
                row = {"panel": panel, "part": part, "group": group}
                out.append({**row, "statistic": "subjects", "value": float(people)})
                if events is not None and not (
                    part == "bar" and self.kinds[0].of_subject
                ):
                    out.append({**row, "statistic": "events", "value": float(events)})
        return tuple(out)


def _in_layers(pieces: Sequence[Piece]) -> list[tuple[str | None, list[Piece]]]:
    """Bars of one level together. What a later bar covers is in a layer before it."""
    layers: list[tuple[str | None, list[Piece]]] = []
    lanes: dict[int, list[tuple[Piece, int]]] = {}
    for one in pieces:
        own = lanes.setdefault(one.subject, [])
        least = max((i for o, i in own if o.start < one.end and one.start < o.end),
                    default=0)  # fmt: skip
        at = next((i for i, (level, _) in enumerate(layers)
                   if i >= least and level == one.level), len(layers))  # fmt: skip
        if at == len(layers):
            layers.append((one.level, []))
        layers[at][1].append(one)
        own.append((one, at))
    return layers
