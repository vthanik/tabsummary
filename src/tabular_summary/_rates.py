"""Rates in ``ts.counts``: events for the time that people were watched."""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import numpy as np

from ._ask import Ask, Block
from ._board import Board, Have
from ._data import Codes, Floats, Mask, text_of
from ._errors import InputError, one_of
from ._groups import SINGLE, levels_of, many
from ._words import Pattern, ci

if TYPE_CHECKING:
    from ._counts import Counter, Line

YEARS = {"days": 365.25, "weeks": 365.25 / 7, "months": 12.0, "years": 1.0}
"""How many of them are a year."""
WORDS = ("rate", "event rate", "at risk", "years")
RATES = {"rate", "event rate"}


def rate_words(patterns: Sequence[Pattern]) -> set[str]:
    return {s.base for p in patterns for s in p.slots if s.base in WORDS}


@dataclass
class Exposure:
    """The time of each subject, and the day of each event."""

    ask: Ask
    values: Floats
    """For each row of the subjects in the unit of the data, ``nan`` if not known."""
    day: Floats | None
    """For each row of the data."""
    unit: str
    per: float
    memo: dict[str, dict[str, Floats]] = field(default_factory=dict)
    added: bool = False
    """Did a subject have several rows in one group?"""

    def times(self, block: Block) -> dict[str, Floats]:
        """For each group the time of each subject, ``nan`` without one.

        A subject with several rows, such as one for each period of a crossover, has
        the sum of those rows that belong to the group and to the block.
        """
        if block.text not in self.memo:
            self.memo[block.text] = self._times(block)
        return self.memo[block.text]

    def _times(self, block: Block) -> dict[str, Floats]:
        ask, people = self.ask, self.ask.people
        if not people.twice:
            one = np.full(people.count, np.nan)
            one[people.subject] = self.values
            return {g.key: one for g in ask.groups}
        inside = np.ones(people.table.count, bool)
        for name, label in block.also.items():
            if name in people.table.names and not ask.of_subject(name):
                levels = levels_of(people.table, name, ask.levels)
                inside &= next(x.mask for x in levels if x.label == label)
        out = {}
        for g, rows in zip(ask.groups, people.rows(people.table).groups, strict=True):
            own = np.flatnonzero(rows & inside)
            if g.kind == SINGLE or not people.by:
                self._check_parts(own)
            time, count = np.zeros(people.count), np.zeros(people.count)
            np.add.at(time, people.subject[own], self.values[own])
            np.add.at(count, people.subject[own], 1)
            self.added |= bool((count > 1).any())
            out[g.key] = np.where(count > 0, time, np.nan)
        return out

    def _check_parts(self, rows: Codes) -> None:
        """One time, repeated in each row of a subject, is nothing to add up."""
        who, x = self.ask.people.subject[rows], self.values[rows]
        order = np.argsort(who, kind="stable")
        who, x = who[order], x[order]
        again = who[1:] == who[:-1]
        if not again.any() or (again & (x[1:] != x[:-1])).any():
            return
        name = self.ask.options["time_at_risk"]
        raise InputError(
            f"time_at_risk=: a subject has several rows in the table of the subjects, "
            f"and {name} is the same in all of them. It looks like one time that is "
            "repeated, and the rows of a subject are added up. Keep one row for each "
            "subject, or write the time of each part."
        )

    def of(self, counter: Counter, line: Line, key: str, who: Mask) -> dict[str, Any]:
        """Events and years of one cell. ``who``: the subjects that can have it."""
        time = self.times(counter.block)[key]
        who = who & np.isfinite(time)
        subject = self.ask.rows.subject
        rows = np.flatnonzero(counter.groups[key] & line.rows)
        rows = rows[who[subject[rows]]]
        whole = float(time[who].sum()) / YEARS[self.unit]
        years = whole
        if self.day is not None:
            # Without a day, or after the end, the event counts with the whole time
            first = time.copy()
            day = np.where(np.isnan(self.day[rows]), np.inf, self.day[rows])
            np.minimum.at(first, subject[rows], day)
            years = float(first[who].sum()) / YEARS[self.unit]
        return {
            "at risk": int(who.sum()),
            "event rate": (len(rows), whole),
            "rate": (len(np.unique(subject[rows])), years),
        }

    def add(
        self,
        have: Have,
        found: Mapping[str, Any],
        confidence: float,
        years: str | None = None,
        method: str = "exact",
    ) -> None:
        """The words of the rates for a cell. ``years``: those of this rate."""
        from .stat.rates import rate

        have.values["at risk"] = found["at risk"]
        if years is not None:
            have.values["years"] = found[years][1]
        for word in ("rate", "event rate"):
            events, time = found[word]
            answer = rate(events, time, self.per, method, confidence)
            have.values[word] = answer.estimate
            have.values[f"{word} ci"] = (answer.conf_low, answer.conf_high)
            have.methods = {**have.methods, f"{word} ci": str(answer.conf_method)}

    def _rows_with_day(self, rows: Mask) -> tuple[Mask, Mask]:
        """The counted events with a day, and those after the end of their time."""
        assert self.day is not None
        late = np.zeros(len(rows), bool)
        ask = self.ask
        single = [g.kind == SINGLE or not ask.people.by for g in ask.groups]
        for block in ask.blocks():
            times = self.times(block)
            for g, own, use in zip(ask.groups, ask.rows.groups, single, strict=True):
                if use:
                    here = np.flatnonzero(rows & own & block.mask)
                    end = times[g.key][ask.rows.subject[here]]
                    with np.errstate(invalid="ignore"):
                        late[here] |= self.day[here] > end
        return rows & ~np.isnan(self.day), late

    def note(
        self, board: Board, words: set[str], rows: Mask, interval: str = "",
        years: Collection[str] = (),
    ) -> None:  # fmt: skip
        """Note the rate, its time, and what was not obvious.

        ``rows``: the counted rows. ``interval``: its method, if it is shown.
        ``years``: the rates whose years are printed.
        """
        per, ask = f"{self.per:g} subject-year{'' if self.per == 1 else 's'}", self.ask
        rows = rows & (ask.rows.subject >= 0)
        # Without a single day no time ends at an event
        ends = self.day is not None and bool((rows & ~np.isnan(self.day)).any())
        if "rate" in words:
            how = "Time at risk ends at the first event."
            if not ends:
                how = "The full time at risk counts, also after the event."
            board.note(f"Rate = subjects with the event per {per} at risk. {how}")
        if "event rate" in words:
            board.note(
                f"Event rate = all events, including repeated events, per {per} at "
                "risk."
            )
        if len(years) == 1:
            what = "total time at risk of all subjects."
            if "rate" in years and ends:
                what = (
                    "total time at risk of all subjects. Time at risk ends at the "
                    "first event."
                )
            board.note(f"Years = {what}")
        if self.unit in ("days", "weeks"):
            board.note("1 year = 365.25 days.")
        if interval:
            board.note(f"{ci(ask.confidence)} for rates: {interval}.")
        column = ask.options["time_at_risk"]
        name = ask.people.table.label(column)
        time = "the time at risk" if name == column else name
        missing = "time at risk" if name == column else name
        if self.added:
            start = "Time at risk" if name == column else name
            same = "the rows of a subject in the same group are added up"
            board.note(f"{start}: {same}.")
        empty_time = np.isnan(self.values)
        lost = len(np.unique(ask.people.subject[empty_time]))
        if lost:
            what = f"{many(lost, 'subject')} with missing {missing}"
            board.note(f"Excluded from the rates: {what}.")
        if self.day is None or not ends or "rate" not in {*words, *years}:
            return
        known, late = self._rows_with_day(rows)
        until = ask.data.label(ask.options["until"])
        until = "day of the event" if until == ask.options["until"] else until
        for count, what in (
            (
                int(late.sum()),
                f"after the end of {time}: included, with the full time at risk",
            ),
            (
                int((rows & ~known).sum()),
                f"with missing {until}: included, with the full time at risk",
            ),
            (
                int((rows & (self.day == 0)).sum()),
                f"with {until} = 0: included, with no time at risk",
            ),
        ):
            if count:
                board.note(f"{many(count, 'event')} {what}.")


def years_of(cell: Pattern, cells: Sequence[Pattern], time: Exposure) -> str:
    """Find the rate whose time ``"years"`` prints.

    It is the one in the same cell, or the only one of the row. Without a rate,
    ``until`` decides.
    """
    known = rate_words([cell]) & RATES or rate_words(cells) & RATES
    if len(known) > 1:
        raise InputError(
            '.stats(): "rate" and "event rate" have different years. Write "years" in '
            'the cell of its rate: ["{rate} ({years})", "{event rate} ({years})"].'
        )
    return next(iter(known), "event rate" if time.day is None else "rate")


def exposure(ask: Ask) -> Exposure | None:
    """Read ``time_at_risk=``, ``until=``, ``time_unit=`` and ``per=``."""
    said = ask.options
    name, until, unit, per = (
        said[k] for k in ("time_at_risk", "until", "time_unit", "per")
    )
    people = ask.people
    if name is None:
        if until is not None:
            raise InputError(
                "until= needs the time of each subject: "
                'time_at_risk="days_followed", time_unit="days".'
            )
        return None
    people.table.need(name, "time_at_risk=")
    if unit is None:
        raise InputError(
            f'time_at_risk=: write what {name} counts, for example time_unit="days".'
        )
    one_of(unit, YEARS, "time_unit")
    if isinstance(per, bool) or not isinstance(per, int | float) or not per > 0:
        raise InputError(
            f"per= is a number of years above 0, such as 100, not {per!r}."
        )
    time = people.table.floats(name, "time_at_risk=")
    if (time < 0).any():
        raise InputError(f"time_at_risk=: {name} holds a time below 0.")
    day = None
    if until is not None:
        ask.data.need(until, "until=")
        day = ask.data.floats(until, "until=")
        _check_days(ask, until, day)
    return Exposure(ask, time, day, unit, float(per))


def _check_days(ask: Ask, until: str, day: Floats) -> None:
    """An event before the start is none of this treatment. Day 0 is the start."""
    with np.errstate(invalid="ignore"):
        early = (day < 0) & (ask.rows.subject >= 0)
    if not early.any():
        return
    first = int(np.argmax(early))
    who = text_of(
        ask.people.table.codes(str(ask.people.id))[1][ask.rows.subject[first]]
    )
    raise InputError(
        f"until=: {many(int(early.sum()), 'event')} before the start, the first one of "
        f"subject {who!r} with {until} {text_of(float(day[first]))}. Keep only the "
        f"events after the start: where={{{until!r}: ['>=0', None]}}. "
        "None keeps the events without a day."
    )
