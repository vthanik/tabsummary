"""The rows of ``.add_survival()``: how long until something happens."""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import takewhile
from typing import TYPE_CHECKING, Any

import numpy as np

from . import _print
from ._add_count import _share
from ._adjust import listed
from ._arrange import Body, Leaf, Line, Pairs, RowStep, level_of, set_apart
from ._ask import condition, event_of
from ._board import Have
from ._cells import Records
from ._compare import Source
from ._data import Data, Mask
from ._errors import InputError, one_of
from ._explain import Behind
from ._groups import Group, many
from ._rates import unit_of
from ._survival import DAYS, Times, _moments, _percent
from ._words import Pattern, Slot, StatName, ci, joined_name, read_cells, said_elsewhere

if TYPE_CHECKING:
    from .stat._answer import Answer
    from .stat.survival import Curve

ROWS = ("events (%)", "censored (%)", "median (ci)", "q1, q3", "event-free (ci)")
"""The rows if nothing is written. The last one needs ``times=``."""
SHARES = (("median", 0.5), ("q1", 0.25), ("q3", 0.75))
CURVE = {"median", "q1", "q3", "event-free"}
COUNTED = {"n", "N", "events", "censored", "percent"}
TIMED = {"median", "q1", "q3", "min", "max", "follow-up", "mean time"}
AT = {"at risk", "cumulative events", "event-free", "se"}
"""Statistics that are read from the curve."""


# ---- what a pattern asks for

_END = re.compile(r"mean[ _]time\s+to\s+(\d+(?:\.\d+)?)", re.IGNORECASE)


def _end(pattern: Pattern) -> float | None:
    """The 12 of ``"mean time to 12 (ci)"``."""
    found = _END.search(pattern.text)
    return float(found[1]) if found else None


def _until(pattern: Pattern) -> Pattern:
    """``"mean time to 12 (ci)"``: the 12 belongs to the name, not to the cell."""
    if "mean time" not in pattern.names:
        return pattern
    if _end(pattern) is None:
        raise InputError(
            "add_survival(): a mean time needs its end, because not everybody had the "
            'event. Write for example "mean time to 12 (ci)".'
        )
    parts = [
        re.sub(r"^\s+to\s+\d+(\.\d+)?", "", p) if isinstance(p, str) else p
        for p in pattern.parts
    ]
    return replace(pattern, parts=tuple(p for p in parts if p != ""))


def _unfit(pattern: Pattern) -> str:
    """The first word that makes no sense here, or ``""``."""
    if pattern.call is not None:
        return pattern.text
    words = [s.base for s in pattern.slots]
    if "percent" in words and not {"events", "censored"} & {*words}:
        return "%"
    if "se" in words and "event-free" not in words:
        return "se"
    return next((w for w in words if not _kind_of(w)), "")


def _kind_of(word: str) -> str:
    kinds = {"count": COUNTED, "time": TIMED, "at": AT}
    return next((k for k, words in kinds.items() if word in words), "")


def _kind(pattern: Pattern) -> str:
    return _kind_of(pattern.slots[0].base)


def _limits(answer: Answer) -> tuple[float | None, float | None]:
    return answer.conf_low, answer.conf_high


@dataclass(frozen=True, eq=False)
class Survival(RowStep):
    """``.add_survival()``."""

    times: Times
    stats: tuple[Pattern, ...]
    note: str | None = None
    """How long a month is."""
    event: Mapping[str, Any] | None = None
    heading: str | bool = True
    text: str | None = None
    blocks = 1
    kinds = frozenset({"survival"})

    @property
    def tells_size(self) -> bool:
        return all(
            {"n", "N"} & {*p.names} and {"events", "censored"} & {*p.names}
            for p in self.stats
        )

    def goes_on(self, before: RowStep) -> bool:
        return (
            isinstance(before, Survival)
            and self.heading is before.heading is True
            and before.times.column == self.times.column
            and np.array_equal(before.times.happened, self.times.happened)
        )

    def lines(self, body: Body, scope: Pairs) -> list[Line]:
        return _Rows(body, self, scope).lines()


# ---- what was asked


def read_survival(
    records: Records, time: Any, time_unit: Any, display_unit: Any, event: Any, at: Any,
    stats: Any, heading: str | bool = True, text: str | None = None,
) -> Survival:  # fmt: skip
    """Check all words.

    ``heading``: the text above the rows, or if one prints. ``text``: the name of the
    only row, in place of that of the variable with the time.
    """
    if time is None or event is None:
        raise InputError(
            "add_survival(): write the variable with the time and what the event is: "
            '.add_survival(time="days", time_unit="days", event={"died": 1}).'
        )
    if time_unit is None:
        raise InputError(
            "add_survival(): say in which unit the time stands in the data, "
            'time_unit="days". The times of times= are in the same unit, or in that of '
            "display_unit=."
        )
    records.need(time, "time=")
    unit, factor, note = _units(time_unit, display_unit)
    records.origin(time).times(time)
    values = records.floats(time, "time=") / factor
    happened, known = read_event(records, event)
    known &= ~np.isnan(values)
    own = values[known & records.kept]
    moments = _moments(at, float(own.max()) if len(own) else 0.0)
    cells = _cells(stats, moments, unit)
    label = heading if isinstance(heading, str) else text or records.label(time)
    kinds = {_kind(p) for p in cells}
    # A number of subjects has no unit, and a text of the user gets it for a time.
    has_unit = kinds != {"count"} and ("time" in kinds or not isinstance(heading, str))
    if has_unit and unit.casefold() not in label.casefold():
        label = f"{label}, {unit}" if label.strip() else unit[:1].upper() + unit[1:]
    places = _print.places(own)
    times = Times(
        time, label, np.where(known, values, np.nan), happened & known, known, moments,
        unit, _print.Places(places.same, places.same, places.same),
    )  # fmt: skip
    if isinstance(heading, str):
        heading = label
    if heading is not True:  # each statistic has a row with its name
        cells = tuple(replace(p, listed=True) for p in cells)
    return Survival(times, cells, note, event, heading, text)


def _units(have: Any, want: Any) -> tuple[str, float, str | None]:
    """The unit that prints, its length in that of the data, and what to say of it.

    Any text is a unit, but only the known ones can be converted.
    """
    if not isinstance(have, str) or not have.strip():
        raise InputError(f'time_unit=: write a text, time_unit="days", not {have!r}.')
    have = unit_of(have)
    want = have if want is None else unit_of(want)
    if want == have:
        return have, 1.0, None
    one_of(want, DAYS, "display_unit")
    if have not in DAYS:
        raise InputError(
            f"display_unit= converts days, weeks, months and years, and time_unit= is "
            f"{have!r}. Leave display_unit= out."
        )
    note = None
    if {have, want} & {"days", "weeks"}:  # 12 months are a year of any length
        for long in {have, want} & {"months", "years"}:
            note = f"1 {long[:-1]} = {DAYS[long]:g} days."
    return want, DAYS[want] / DAYS[have], note


def read_event(records: Records, event: Any) -> tuple[Mask, Mask]:
    """Where the event happened, and where it is known."""
    if not isinstance(event, Mapping) or not event or any(
        isinstance(v, Mapping) or None in (v if isinstance(v, list | tuple) else [v])
        for v in event.values()
    ):  # fmt: skip
        event_of(records.data, event)  # stops, and shows the dictionary
    known = np.ones(records.data.count, bool)
    for name in event:
        known &= records.codes(name, "event=")[0] >= 0
    happened = records.meets(event, "event=") & known
    here, gone = happened & records.kept, ~known & records.kept
    if gone.any() and here.any() and not (records.kept & known & ~happened).any():
        raise InputError(
            f"event=: {many(int(here.sum()), 'record')} with the event, "
            f"{int(gone.sum())} with an empty cell, and none without the event. If "
            "empty means that it did not happen, fill the variable first."
        )
    return happened, known


def every_condition(
    records: Records | Data, event: Any, name: str = ""
) -> Iterator[str]:
    """The note for ``{"death": 1, "stroke": 1}``: both must be true, as in ``where=``.

    ``name``: which rows it is about, if the table has others.
    """
    if event is not None and len(event) > 1:
        each = [condition(records.label(one), want) for one, want in event.items()]
        name = f"{name[0].upper()}{name[1:]}: an" if name else "An"
        yield f"{name} event needs {listed(each)}."


def which_of(step: RowStep, alike: Sequence[RowStep]) -> str:
    """``"2 of 3"``, if several steps of a table have the same name."""
    at = next((i for i, one in enumerate(alike, 1) if one is step), 0)
    return f"{at} of {len(alike)}" if at and len(alike) > 1 else ""


def _cells(stats: Any, at: Sequence[float], unit: str) -> tuple[Pattern, ...]:
    word = "add_survival(): stats="
    said = [r for r in ROWS if at or "event-free" not in r] if stats is None else stats
    out = []
    for p in read_cells(said, word, "median"):
        if (wrong := _unfit(p)) == "se":
            raise InputError(
                f"{word} se belongs to the percentage without the event. Write "
                '"event-free (se)". For a median write "median (ci)".'
            )
        if wrong == "range":
            raise InputError(
                f"{word} the range is one number, the longest time minus the shortest. "
                'For both times write "min, max".'
            )
        if wrong:
            raise InputError(
                f"{word} {wrong!r} does not fit a time to an event, because some "
                'subjects are still without it. Write "events (%)", "censored (%)", '
                '"median (ci)", "q1, q3", "min, max", "follow-up", "mean time to 12", '
                '"event-free (ci)", "at risk" or "cumulative events".'
            )
        if len({_kind_of(s.base) for s in p.slots}) > 1:
            raise InputError(
                f"{word} {p.text!r} holds {p.slots[0].base} and {p.slots[-1].base}. "
                "Write them as two rows, in a list."
            )
        out.append(_labeled(p, unit))
    timed = any(_kind(p) == "at" for p in out)
    if timed and not at:
        raise InputError(
            f'{word} "event-free", "at risk" and "cumulative events" need times. '
            "Write times=[6, 12]."
        )
    if at and not timed:
        raise InputError(
            'times=: no row of stats= shows a time. Add "event-free (ci)", "at risk" '
            'or "cumulative events", or leave times= out.'
        )
    return tuple(out)


def _labeled(p: Pattern, unit: str) -> Pattern:
    """Events, n (%); Event-free, % (95% CI); Mean time to 12 months."""
    p = _until(p)
    if p.own_label is not None:
        return p
    text = p.label(level_of(p))
    if _kind(p) == "count" and "percent" in p.names:
        what = "Events" if "events" in p.names else "Censored"
        parts = [
            Slot("n") if part in (Slot("events"), Slot("censored")) else part
            for part in p.parts
        ]
        text = f"{what}, {replace(p, parts=tuple(parts)).label(level_of(p))}"
    elif "event-free" in p.names:
        text = text.replace("free %", "free, %")
    elif (end := _end(p)) is not None:
        text = text.replace("Mean time", f"Mean time to {_long(end, unit)}")
    else:
        return p
    return replace(p, own_label=text)


def _long(t: float, unit: str) -> str:
    """``12 months``, ``1 month``."""
    return f"{t:g} {unit.removesuffix('s') if t == 1 and unit in DAYS else unit}"


# ---- the rows of one row group


class _Rows:
    def __init__(self, body: Body, step: Survival, scope: Pairs) -> None:
        self.body, self.step, self.scope = body, step, scope
        self.table, self.records, self.times = body.table, body.records, step.times

    def lines(self) -> list[Line]:
        self._notes()
        out = self._across() if self.table.across else self._below()
        if isinstance(self.step.heading, str):
            below = [*set_apart(out)] if self.table.sets_apart else out
            return [Line(self.step.heading, kind="heading", below=below)]
        if not self.step.heading:
            return out
        several = sum(step.blocks for step in self.body.steps) > 1
        if not several or (len(out) == 1 and not self.step.stats[0].listed):
            return out
        name = self.times.label
        if out[0].label == name and out[0].cells:  # beside each other
            return [replace(out[0], below=out[1:])]
        inside = [one.below if one.label == name else [one] for one in out]
        return [Line(name, kind="heading", below=[x for own in inside for x in own])]

    def _across(self) -> list[Line]:
        """Each statistic has a column. A time of ``times=`` has a row."""
        stats, out = self.step.stats, []
        if whole := [p for p in stats if _kind(p) != "at"]:
            out.append(self._line(self.times.label, whole))
        if timed := [p for p in stats if _kind(p) == "at"]:
            out += [self._line(self._at(t), timed, t) for t in self.times.at]
        return out

    def _below(self) -> list[Line]:
        stats, name = self.step.stats, self.times.label
        if len(stats) == 1 and not stats[0].listed:
            (p,) = stats
            one_name = self.table.same is not None
            if _kind(p) == "at":
                head = Line(name if one_name else str(p.own_label), kind="heading")
                head.below = [self._line(self._at(t), [p], t) for t in self.times.at]
                return [head]
            named = said_elsewhere if one_name else joined_name
            label = named(name, p, level_of(p))
            return [self._line(label, [p])]
        out: list[Line] = []
        kind = ""
        for i, p in enumerate(stats):
            if p.below:
                if _kind(p) == "time":  # one with a time stands below its time
                    own = self._line(p.label(level_of(p)), [p])
                    (out[-1].below or out)[-1].below.append(own)
                continue
            before, kind = kind, _kind(p)
            if kind == "at":
                inner = [*takewhile(lambda one: one.below, stats[i + 1 :])]
                out.append(self._at_times(p, inner))
                continue
            if self.step.heading is not True:
                out.append(self._line(self._alone(p), [p]))
                continue
            if kind == "time" and before != "time":
                out.append(Line(name, kind="heading"))
            inside = out[-1].below if kind == "time" else out
            inside.append(self._line(p.label(level_of(p)), [p]))
        return out

    def _alone(self, p: Pattern) -> str:
        """The name of a statistic. If no line above it has the unit, it says it."""
        text, unit = p.label(level_of(p)), self.times.unit
        said = self.step.heading or _kind(p) != "time" or unit in text
        return text if said else StatName(f"{text}, {unit}", "", f"{text}, {unit}")

    def _at_times(self, p: Pattern, inner: Sequence[Pattern]) -> Line:
        """A row for each time, with its interval below it if that has a row."""
        out = Line(p.label(level_of(p)), kind="heading")
        for t in self.times.at:
            row = self._line(self._at(t), [p], t)
            row.below = [self._line(q.label(level_of(q)), [q], t) for q in inner]
            out.below.append(row)
        return out

    def _at(self, t: float) -> str:
        return f"At {_long(t, self.times.unit)}"

    def _line(
        self, label: str, patterns: Sequence[Pattern], at: float | None = None
    ) -> Line:
        level = None if at is None else f"{at:g}"
        said = {label, self.times.label, self.times.column}

        def cell(p: Pattern, leaf: Leaf) -> str:
            if leaf.is_whole:
                return ""
            kind = _kind(p)
            have = (
                self._count(p, leaf) if kind == "count"
                else self._time(p, leaf) if at is None else self._moment(p, leaf, at)
            )  # fmt: skip
            self.body.board.look = self.body.look_of(self.step, said, self.scope, p)
            return self.body.board.write(
                p, have, kind="survival", column=self.times.column,
                level=level, within=self.body.section, group=leaf.key,
            )  # fmt: skip

        def ways(p: Pattern) -> str:
            if _kind(p) == "count":
                return ""
            return f"{self.body.section}|{self.times.column}|{p.text}|{p.names[0]}"

        out = self.body.with_statistics(
            Line(label), [replace(p, listed=False) for p in patterns], cell, ways,
            self._why,
        )  # fmt: skip
        out.source = self._source(patterns, level)
        return out

    # ---- the numbers

    def _rows_of(self, leaf: Leaf) -> Any:
        """The records of a variable with a time: one for each subject."""
        rows = self._best(leaf.splits)
        rows = rows[self.times.known[rows]]
        if (twice := self.records.several(rows)) is None:
            return rows
        who, often = twice
        self._check_crossover(who, rows)
        section = f" ({self.body.section})" if self.body.section else ""
        raise InputError(
            f"add_survival(): subject {who!r} has {often} times in "
            f"{self.times.column} in one column{section}. Choose one endpoint: "
            "with where=, or with row_groups= for each of them."
        )

    def _best(self, splits: Pairs = ()) -> Any:
        """The records, one for each subject if ``per_subject=`` chooses."""
        rows = self.body.chosen(self.scope + splits, None).rows
        names = (self.times.column, *(self.step.event or ()))
        return self.records.one_of_equal(rows, names, "add_survival()")

    def _check_crossover(self, who: Any, rows: Any) -> None:
        """One time for each treatment is right. Only their sum is no curve."""
        records, asked = self.records, self.table.asked
        by = [name for name in records.people.by if records.has(name)]
        codes = [records.codes(name)[0][rows] for name in by]
        each = np.unique(np.stack([records.subject[rows], *codes]), axis=1).shape[1]
        if not records.crossover or each < len(rows):
            return
        raise InputError(
            f"add_survival(): subject {who!r} of this crossover has a time for each "
            "treatment, so one curve for all treatments would count this subject "
            "several times. "
            + ("Leave total= out." if asked.total is not None
               else f"Write columns={by[0]!r}, for a curve of each treatment.")
        )  # fmt: skip

    def _curve(self, leaf: Leaf, level: float) -> Curve:
        from .stat.survival import kaplan_meier

        kept = self.table.kept
        key = ("curve", id(self.step), self.scope, leaf.splits, level)
        if key not in kept:
            rows = self._rows_of(leaf)
            kept[key] = kaplan_meier(
                self.times.time[rows], self.times.happened[rows].astype(float),
                conf_type="log-log", confidence=level,
            )  # fmt: skip
        out: Curve = kept[key]
        return out

    def _count(self, p: Pattern, leaf: Leaf) -> Have:
        rows = self._rows_of(leaf)
        events = int(self.times.happened[rows].sum())
        gone = len(rows) - events
        have = _share(events if "events" in p.names else gone, len(rows), p)
        size = self.table.size(self.table.subjects_only(self.scope + leaf.splits))
        have.values |= {"n": len(rows), "N": size, "events": events, "censored": gone}
        return have

    def _time(self, p: Pattern, leaf: Leaf) -> Have:
        from .stat.survival import follow_up

        level = level_of(p)
        curve, rows = self._curve(leaf, level), self._rows_of(leaf)
        t, d = self.times.time[rows], self.times.happened[rows]
        words = {s.base for s in p.slots}
        values: dict[str, Any] = {}
        marks: dict[str, str] = {}
        for word, share in SHARES:
            if word in words:
                found = curve.quantile(share)
                values |= {word: found.estimate, f"{word} ci": _limits(found)}
        if "follow-up" in words:
            found = follow_up(t, d.astype(float), conf_type="log-log", confidence=level)
            values |= {"follow-up": found.estimate, "follow-up ci": _limits(found)}
        if {"min", "max"} & words and len(t):
            low, high = float(t.min()), float(t.max())
            values |= {"min": low, "max": high}
            for word, end in (("min", low), ("max", high)):
                if word in words and not d[t == end].any():
                    marks |= {word: "+"}
                    self.body.board.note("+ = censored observation.")
        places, until = self._places(), _end(p)
        if until is not None:
            found = curve.mean_until(until)
            values |= {"mean time": found.estimate, "mean time ci": _limits(found)}
            places = replace(places, centre=places.data + 1)
        own = {"mean time": "area under the curve", "follow-up": "reverse Kaplan-Meier"}
        how = "log-log" if until is None else "Wald"
        methods = {w: own.get(w, "Kaplan-Meier") for w in words}
        methods |= {f"{w} ci": f"{methods[w]}, {how}" for w in words}
        return Have(
            values, places=places, methods=methods, confidence=level, marks=marks
        )

    def _moment(self, p: Pattern, leaf: Leaf, t: float) -> Have:
        level = level_of(p)
        curve = self._curve(leaf, level)
        found = curve.at(t)[0]
        low, high = _limits(found)
        return Have(
            {
                "at risk": int(curve.at_risk_at(t)[0]),
                "cumulative events": int(curve.events[curve.time <= t].sum()),
                "event-free": _percent(found.estimate),
                "event-free ci": (_percent(low), _percent(high)),
                "se": _percent(found.std_error),
            },
            effect="share",
            methods={
                "event-free": "Kaplan-Meier", "se": "Kaplan-Meier, Greenwood",
                "event-free ci": "Kaplan-Meier, log-log",
            },
            confidence=level,
        )  # fmt: skip

    def _places(self) -> _print.Places:
        """The decimals of a median, the same in all row groups and pages.

        A median between two days, 33.5, needs one decimal more than the days.
        """
        kept, key = self.table.kept, ("half", id(self.step))
        places = self.times.places
        if key not in kept:
            kept[key] = any(self._between(scope) for scope in self._scopes())
        return replace(places, centre=places.data + 1) if kept[key] else places

    def _scopes(self) -> Iterator[Pairs]:
        """All pages, row groups and subgroups with these rows."""
        table, part = self.table, self.body.part
        for page in table.combinations(table.asked.pages, "pages=", table.parts):
            inside = (part.row_groups, "row_groups=", [part], page)
            for pairs in table.combinations(*inside):
                scope = page + pairs
                yield scope
                for name in table.asked.subgroups:
                    for one in table.combinations([name], "subgroups=", [part], scope):
                        yield scope + one

    def _between(self, scope: Pairs) -> bool:
        step = 10.0**-self.times.places.data
        inner = _Rows(self.body, self.step, scope)
        for leaf in self.body.leaves:
            for level in {level_of(p) for p in self.step.stats}:
                curve = inner._curve(leaf, level)
                for _, share in SHARES:
                    a = curve.quantile(share)
                    for v in (a.estimate, a.conf_low, a.conf_high):
                        if v is None or v != v or np.isclose(curve.time, v).any():
                            continue
                        if abs(v / step - round(v / step)) > 1e-6:
                            return True
        return False

    # ---- for a comparison, and for the reader

    def _source(self, patterns: Sequence[Pattern], level: str | None) -> Source:
        times = self.times
        rows = self._best()
        here = np.zeros(len(times.known), bool)
        here[rows[times.known[rows]]] = True

        def of(group: Group) -> Mask:
            out: Mask = here & np.append(group.members, False)[self.records.subject]
            return out

        def pair(group: Group) -> Any:
            return times.time[of(group)], times.happened[of(group)].astype(float)

        places = times.places
        return Source(
            "survival", pair, column=times.column, level=level,
            within=self.body.section,
            places=replace(places, centre=places.data + 1), middle=self._places(),
            names=tuple(dict.fromkeys(s.base for p in patterns for s in p.slots)),
            rows=of, hit=times.happened, label=times.label, time=times.time,
        )  # fmt: skip

    def _why(self, leaf: Leaf) -> Behind:
        """For ``.explain()``."""
        scope = self.scope + leaf.splits
        rows = self._rows_of(leaf)
        events = int(self.times.happened[rows].sum())
        where = self.body.where_in_words(scope, None)
        lines = [
            f"Uses the time of {many(len(rows), 'subject')}"
            f"{f': {where}' if where else ''}.",
            f"{many(events, 'subject')} with the event, {len(rows) - events} without. "
            f"N is {self.table.size(self.table.subjects_only(scope))}.",
        ]
        return Behind(tuple(lines), self.records, rows)

    def _notes(self) -> None:
        stats, board = self.step.stats, self.body.board
        names = {s.name for p in stats for s in p.slots}
        words = {s.base for p in stats for s in p.slots}
        levels: set[float] = set()
        if words & CURVE:
            levels |= {
                level_of(p) for p in stats for s in p.slots
                if s.base in CURVE and s.name != s.base
            }  # fmt: skip
            how = [f"{ci(level)} (log-log method)" for level in sorted(levels)]
            how += ["SE (Greenwood)"] * ("se" in words)
            board.note(f"Kaplan-Meier estimates{' with ' * bool(how)}"
                       f"{' and '.join(how)}.")  # fmt: skip
        for p in stats:
            if any(s.name.startswith("percent ci") for s in p.slots):
                how_ = _share(0, 1, p).methods["percent ci"]
                board.note(f"{ci(level_of(p))} for percentages: {how_}.")
        if "cumulative events" in words:
            board.note("Cumulative events = subjects with the event up to that time.")
        if "mean time" in words:
            board.note(
                "Mean time = area under the Kaplan-Meier curve"
                f"{'; Wald interval' * ('mean time ci' in names)}."
            )
        if "follow-up" in words:
            own = {level_of(p) for p in stats if "follow-up ci" in p.names} - levels
            how = [f", {ci(level)} (log-log method)" for level in sorted(own)]
            board.note(
                "Follow-up: reverse Kaplan-Meier method (events and censoring "
                f"exchanged){''.join(how)}."
            )
        self._note_lost(bool({"percent", "event-free"} & words))
        if self.step.note:
            board.note(self.step.note)
        heading = self.body.part.heading
        name = heading or self.times.label if len(self.table.steps) > 1 else ""
        which = which_of(self.step, [
            one for one in self.body.steps if isinstance(one, Survival)
            and (heading or one.times.label == self.times.label)
        ])  # fmt: skip
        name += f" ({which})" * bool(which)
        for text in every_condition(self.records, self.step.event, name):
            board.note(text)

    def _note_lost(self, shares: bool) -> None:
        """Who is in N, and not in the percentages."""
        body, table = self.body, self.table
        named = self.step.called(self.records, self.times.column).strip()
        several = f"{self.times.label}: " if named and len(table.steps) > 1 else ""
        rows = body.chosen(body.page, None).rows
        gone = np.unique(self.records.subject[rows[~self.times.known[rows]]])
        if len(gone):
            count = many(len(gone), "subject")
            text = f"{several}excluded: {count} with missing time or event status."
            body.board.note(text[0].upper() + text[1:])
        lost = [
            f"{few} in {leaf.key}" if leaf.key else str(few)
            for leaf in body.leaves
            if not leaf.is_whole and (few := self._lost(leaf))
        ]
        if not lost or not shares:
            return
        text = f"{several}percentages are based on subjects with a time."
        if len(self.scope) == len(body.page):
            text += f" No time: {', '.join(lost)}."
        body.board.note(text[0].upper() + text[1:])

    def _lost(self, leaf: Leaf) -> int:
        scope = self.table.subjects_only(self.scope + leaf.splits)
        return self.table.size(scope) - len(self._rows_of(leaf))


__all__ = ["Survival", "every_condition", "read_event", "read_survival", "which_of"]
