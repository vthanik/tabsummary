"""The rows of ``.add_rate()``: events for the time that the subjects were watched."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from ._add_count import Condition, Count, _Counted
from ._arrange import Arranged, Body, Leaf, Line, Pairs, Side, level_of
from ._board import Have
from ._cells import Records
from ._compare import Source
from ._data import Floats, Mask, text_of
from ._errors import InputError, one_of
from ._groups import many
from ._rates import YEARS, unit_of, until_first
from ._words import Pattern, ci

SUBJECTS, EVENTS = "subjects", "events"
RATES = {"rate", "years", "at risk"}
"""What only ``.add_rate()`` can print."""
_PER = re.compile(
    r"\s*(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(?:(?:patient|person|subject)[- ])?"
    r"(hour|day|week|month|year)s?\s*",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Clock:
    """The time of each subject, and what the rate refers to."""

    time: str
    unit: str
    until: str | None
    per: float
    per_unit: str

    def in_units(self, time: float, unit: str) -> float:
        """A time of the data in another unit."""
        return time if unit == self.unit else time / YEARS[self.unit] * YEARS[unit]


@dataclass(frozen=True, kw_only=True)
class Rate(Count):
    """``.add_rate()``. It has the rows of ``.add_count()``, and more in its cells."""

    counted: str
    clock: Clock
    has_missing = False

    @property
    def kinds(self) -> frozenset[str]:  # type: ignore[override]
        found = {"rate"} if any(p.has({"rate"}) for p in self.stats) else set()
        if any(p.has(("percent",)) for p in self.stats):
            found |= super().kinds
        return frozenset(found)

    def within(self, body: Body, scope: Pairs) -> _Rated:
        return _Rated(body, self, scope)

    def finish(self, table: Arranged) -> None:
        key = ("rate", self.clock)
        for page, odd in table.kept.get(key, {}).items():
            odd.note(table, page)


# ---- what the user writes


def read_clock(
    records: Records, count: Any, time: Any, unit: Any, until: Any, per: Any
) -> Clock:
    """Check the words of ``.add_rate()``."""
    if count is None:
        raise InputError(
            'add_rate(): say what is counted: count="subjects" for the subjects with a '
            'first event, or count="events" for all events.'
        )
    one_of(count, (SUBJECTS, EVENTS), "count")
    if time is None:
        raise InputError(
            "add_rate(): name the variable of the subject data with the time of each "
            'subject: time="days_treated", time_unit="days".'
        )
    _check_time(records, time)
    if unit is None:
        raise InputError(
            f'add_rate(): write what {time} counts, for example time_unit="days".'
        )
    if until is not None:
        _check_until(records, count, until)
    number, per_unit = _read_per(per)
    unit = one_of(unit_of(unit), YEARS, "time_unit")
    return Clock(time, unit, until, number, per_unit)


def _check_time(records: Records, name: Any) -> None:
    records.need(name, "time=")
    if name not in records.table.names:
        raise InputError(
            f"time=: {name} stands in the records only, so nobody knows the time of "
            "subjects without an event. It must be a variable of ts.subject_data()."
        )
    x = records.table.floats(name, "time=")
    records.table.no_text(name, "time=")
    if (x < 0).any():
        raise InputError(f"time=: {name} holds a time below 0.")
    if not records.of_subject(name):
        raise InputError(
            f"time=: some subjects have several values of {name}. A rate needs one "
            "time for each subject."
        )
    if not records.crossover:
        records.codes(name, "time=")  # stops if both files have it and differ


def _check_until(records: Records, count: str, name: Any) -> None:
    if count == EVENTS:
        raise InputError(
            'until= ends the time at the first event, but count="events" also counts '
            'the later ones. Leave until= out, or write count="subjects".'
        )
    data = records.origin(records.need(name, "until="))
    data.floats(name, "until=")
    data.no_text(name, "until=")


def _read_per(said: Any) -> tuple[float, str]:
    found = _PER.fullmatch(said) if isinstance(said, str) else None
    number = float(found[1].replace(",", "")) if found else 0.0
    if found is None or number == 0:
        raise InputError(
            f'per=: write a number and its unit, per="100 years", not {said!r}.'
        )
    return number, f"{found[2].lower()}s"


def not_here(p: Pattern, step: str) -> None:
    """Another step cannot print a rate."""
    if p.has(RATES):
        raise InputError(
            f"{step}(): {p.text!r} needs the time of the subjects. Write "
            '.add_rate(..., count="subjects", time="days_treated", '
            f'time_unit="days", stats={p.text!r}).'
        )


def check_cells(cells: Sequence[Pattern]) -> None:
    known = {"n", "N", "percent", EVENTS, *RATES}
    for p in cells:
        if p.call is not None:
            raise InputError(
                "add_rate(): a function calculates with numbers, so it belongs to "
                ".add_summary()."
            )
        for name in {s.base for s in p.slots} - known:
            hint = 'Here you can write "rate (ci)", "n", "n (%)", "events" or "years".'
            if name == "event rate":
                hint = 'Write count="events" and stats="rate (ci)".'
            raise InputError(f"add_rate(): {name!r} in {p.text!r} is no rate. {hint}")


# ---- the rows


class _Rated(_Counted):
    """The rows of one ``add_rate()`` in one section."""

    step: Rate
    kind = "rate"

    def __init__(self, body: Body, step: Rate, scope: Pairs) -> None:
        super().__init__(body, step, scope)
        self.clock = step.clock
        self.names = {s.base for p in step.stats for s in p.slots}
        self.only_events = step.counted == EVENTS
        self.odd = _odd(self.table, step.clock, body.page)

    def lines(self) -> list[Line]:
        if self.step.counted == EVENTS:
            self._check_events()
        self._note_rates()
        return super().lines()

    def _more(
        self, have: Have, p: Pattern, rows: Any, path: Sequence[Condition], leaf: Leaf
    ) -> None:  # fmt: skip
        if not p.has(RATES):
            return
        from .stat.rates import RATE_INTERVALS, rate

        time = self._times(path, leaf.splits)
        have.values["at risk"] = int(np.isfinite(time).sum())
        if "rate" in self.names:
            self.odd.count(self.records, rows, time, self.names)
        events, whole = self._events(rows, time)
        have.values["years"] = self.clock.in_units(whole, "years")
        whole = self.clock.in_units(whole, self.clock.per_unit)
        method = p.method or "exact"
        found = rate(events, whole, self.clock.per, method, level_of(p))
        have.values["rate"] = found.estimate
        have.values["rate ci"] = (found.conf_low, found.conf_high)
        have.made = {"rate": (events, whole)}
        have.methods = {**have.methods, "rate ci": RATE_INTERVALS[method][1]}
        if any(s.base == "rate" != s.name for s in p.slots):
            name = RATE_INTERVALS[method][1]
            self.table.note(f"{ci(level_of(p))} for rates: {name}.")

    def _whole_in_words(self, path: tuple[Condition, ...], leaf: Leaf) -> list[str]:
        time = self._times(path, leaf.splits)
        _, whole = self._events(self._rows(path, leaf.splits), time)
        text = f"Time at risk: {text_of(whole)} {self.clock.unit}"
        text += f" of {many(int(np.isfinite(time).sum()), 'subject')}"
        rows = self._rows(path, leaf.splits)
        subject = self.records.subject[rows]
        known = np.isfinite(time[subject])
        used, whole_, what = int(known.sum()), len(rows), "event"
        if self.step.counted == SUBJECTS:
            used, whole_ = len(np.unique(subject[known])), len(np.unique(subject))
            what = "subject"
        if self.clock.until is not None:
            name = self.records.label(self.clock.until)
            text += f". It ends at the first event of a subject in this row, see {name}"
        if used < whole_ and "rate" in self.names:
            text += (
                f". The rate uses {used} of {many(whole_, what)}, because the others "
                "have no time"
            )
        shares = any(p.has(("percent",)) for p in self.step.stats)
        return [f"{text}.", *(super()._whole_in_words(path, leaf) if shares else [])]

    def _events(self, found: Any, time: Floats) -> tuple[int, float]:
        """The events of the subjects with a known time, and the time of all."""
        known = np.isfinite(time[self.records.subject[found]])
        rows = found[known]
        subject = self.records.subject[rows]
        if self.clock.until is not None:
            day = self._days(found)[known]
            self.odd.late |= {*rows[day > time[subject]].tolist()}
            self.odd.start |= {*rows[day == 0].tolist()}
            time = until_first(time, subject, day)
        count = len(rows) if self.step.counted == EVENTS else len(np.unique(subject))
        return count, float(np.nansum(time))

    def _times(self, path: Sequence[Condition], splits: Pairs) -> Floats:
        """The time of each subject of a column, ``nan`` for all others.

        A row of the women has the time of the women.
        In a crossover, a subject has a row for each treatment. A column with several
        treatments adds them up.
        """
        pairs = self.table.subjects_only(self.scope + splits)
        own = self._own_of_subjects(path)
        if self.records.own:  # the cause of death is counted, and it says not who
            own = tuple(p for p in own if p[0] != self.step.variables[-1])
        key = ("time", self.clock, pairs, own)
        kept = self.body.kept
        if key not in kept:
            records, count = self.records, self.records.people.count
            rows = np.flatnonzero(self.table.who(pairs) & self._who_in(own))
            x = self._all_times[rows]
            subject, time = records.people.subject[rows], np.full(count, np.nan)
            if records.crossover:
                often = np.bincount(subject, minlength=count)
                several = bool((often > 1).any())
                if several and self.clock.until is not None:
                    raise InputError(
                        f"until=: a column with several treatments adds up "
                        f"{self.clock.time} of a subject, so nobody knows on which day "
                        "of this sum an event was. Leave until= out, or leave total= "
                        "out."
                    )
                self.odd.added |= several
                time = np.where(often > 0, np.bincount(subject, x, count), np.nan)
            else:
                time[subject] = x
            self.odd.lost |= {*subject[np.isnan(x)].tolist()}
            kept[key] = time
        out: Floats = kept[key]
        return out

    @property
    def _all_times(self) -> Floats:
        """The time in each row of the subject data, read once for the whole table."""
        kept, key = self.table.kept, ("times", id(self.records), self.clock.time)
        if key not in kept:
            kept[key] = self.records.table.floats(self.clock.time, "time=")
        out: Floats = kept[key]
        return out

    def _days(self, rows: Any) -> Floats:
        """The day of each of these events. Without one, nobody knows the time."""
        name, records = str(self.clock.until), self.records
        day: Floats = records.floats(name, "until=")[rows]
        wrong = np.flatnonzero(~(day >= 0))
        if len(wrong):
            first = int(wrong[0])
            who = records.person(int(rows[first]))
            if np.isnan(day[first]):
                raise InputError(
                    f"until=: {name} is empty for an event of subject {who!r}, so "
                    "nobody knows when the time ends. Fill in the day, or leave these "
                    f'events out: where={{{name!r}: "not missing"}}.'
                )
            raise InputError(
                f"until=: subject {who!r} has an event on day {text_of(day[first])} "
                f"({name}), before the first dose. Keep only the events after it: "
                f'where={{{name!r}: ">=0"}}.'
            )
        return day

    # ---- for a comparison

    def _source(
        self, label: str, path: tuple[Condition, ...], stats: Sequence[Pattern]
    ) -> Source | None:
        """A row with a rate compares rates, and one with a percentage subjects."""
        if not any(p.has({"rate"}) for p in stats):
            shares = any(p.has(("percent",)) for p in stats)
            return super()._source(label, path, stats) if shares else None
        clock = self.clock

        def of(side: Side) -> tuple[int, float]:
            events, whole = self._events(
                self._rows(path, side.splits), self._times(path, side.splits)
            )
            # the formulas give events for 100, and the table prints them for ``per``
            return events, clock.in_units(whole, clock.per_unit) * 100 / clock.per

        return Source(
            "rate", of, path[-1].name if path else None, label, self._within(path),
            names=tuple(name for p in stats for name in p.names),
            label=self.records.label(path[-1].name) if path else label,
            above=self.step.above,
        )  # fmt: skip

    # ---- notes

    def _note_rates(self) -> None:
        clock, note = self.clock, self.table.note
        ends = clock.until is not None
        unit = clock.per_unit if clock.per != 1 else clock.per_unit[:-1]
        per = f"{text_of(clock.per)} subject-{unit}"
        if "rate" in self.names and self.step.counted == EVENTS:
            note(f"Rate = all events, including repeated events, per {per} at risk.")
            if "n" in self.names and EVENTS not in self.names:
                note("n = subjects with the event.")  # a reader divides what he sees
        elif "rate" in self.names:
            how = "The full time at risk counts, also after the event."
            if ends:
                how = "Time at risk ends at the first event."
            note(f"Rate = subjects with the event per {per} at risk. {how}")
        elif "years" in self.names and ends:
            note("Years: time at risk ends at the first event.")
        used = {clock.unit}
        used |= {clock.per_unit} if "rate" in self.names else set()
        used |= {"years"} if "years" in self.names else set()
        if used & {"hours", "days", "weeks"} and used & {"months", "years"}:
            note("1 year = 365.25 days.")


# ---- what was not obvious


@dataclass
class Odd:
    """Subjects and events that a reader must know of, collected on one page."""

    name: str
    """What the time is called."""
    lost: set[int] = field(default_factory=set)
    """Subjects without a time."""
    late: set[int] = field(default_factory=set)
    """Events after the end of the time."""
    start: set[int] = field(default_factory=set)
    """Events on day 0."""
    added: bool = False
    events: dict[int, tuple[Any, Mask, Mask]] = field(default_factory=dict)
    """For the records of each part: the subject of each, which of them stand in a cell
    with counts, and which of those stand in its rate."""
    counts: set[str] = field(default_factory=set)
    """What stands beside the rates."""

    def count(self, records: Records, rows: Any, time: Floats, names: set[str]) -> None:
        """These events stand in a cell, some perhaps not in its rate."""
        if id(records) not in self.events:
            none = np.zeros(records.data.count, bool)
            self.events[id(records)] = records.subject, none, none.copy()
        subject, counted, used = self.events[id(records)]
        counted[rows] = True
        used[rows[np.isfinite(time[subject[rows]])]] = True
        self.counts |= names & {"n", "percent", "events"}

    def _counts(self) -> str:
        """How many events the counts hold, and how many of them the rates."""
        if not self.counts:
            return ""
        found = self.events.values()
        counted = np.concatenate([subject[all_] for subject, all_, _ in found])
        used = np.concatenate([subject[some] for subject, _, some in found])
        if len(counted) == len(used):
            return ""
        rest, said = "of them in the rates", []
        if "events" in self.counts:
            said.append(f"{many(len(counted), 'event')}, {len(used)} {rest}")
        if self.counts - {"events"}:
            who = many(len(np.unique(counted)), "subject")
            said.append(f"{who} with an event, {len(np.unique(used))} {rest}")
        whom = "this subject" if len(self.lost) == 1 else "these subjects"
        return f" The counts include {whom}: {'; '.join(said)}."

    def note(self, table: Arranged, page: Pairs) -> None:
        if self.added:
            table.note(f"{self.name}: the periods of a subject are added up.")
        if self.lost:
            who = many(len(self.lost), "subject")
            table.note(
                f"Excluded from the rates: {who} with missing {self.name}."
                + self._counts(),
                page=page,
            )
        if self.late:
            table.note(
                f"{many(len(self.late), 'event')} after the end of {self.name}: "
                "included. They do not shorten the time at risk.",
                page=page,
            )
        if self.start:
            table.note(
                f"{many(len(self.start), 'event')} on day 0: included, with no time "
                "at risk.",
                page=page,
            )


def _odd(table: Arranged, clock: Clock, page: Pairs) -> Odd:
    """One for all steps with the same time, so that no event is named twice."""
    own: dict[Pairs, Odd] = table.kept.setdefault(("rate", clock), {})
    if page not in own:
        own[page] = Odd(table.first.table.label(clock.time).strip() or clock.time)
    return own[page]
