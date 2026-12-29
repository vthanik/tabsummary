"""Rates in ``ts.counts``: events for the time that people were watched."""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property
from typing import TYPE_CHECKING, Any

import numpy as np

from ._ask import Ask
from ._board import Board, Have
from ._data import Floats, Mask, text_of
from ._errors import InputError, one_of
from ._groups import many
from ._words import Pattern, ci

if TYPE_CHECKING:
    from ._counts import Counter, Line

YEARS = {"days": 365.25, "weeks": 365.25 / 7, "months": 12.0, "years": 1.0}
"""How many of them are a year."""
WORDS = ("rate", "event rate", "at risk", "years")
RATES = {"rate", "event rate"}


def rate_words(patterns: Sequence[Pattern]) -> set[str]:
    return {s.base for p in patterns for s in p.slots if s.base in WORDS}


@dataclass(frozen=True)
class Exposure:
    """The time of each subject, and the day of each event."""

    ask: Ask
    time: Floats
    """For each subject in the unit of the data, ``nan`` if it is not known."""
    day: Floats | None
    """For each row of the data."""
    unit: str
    per: float

    @cached_property
    def known(self) -> Mask:
        out: Mask = np.isfinite(self.time)
        return out

    def of(self, counter: Counter, line: Line, key: str, who: Mask) -> dict[str, Any]:
        """Events and years of one cell. ``who``: the subjects that can have it."""
        who = who & self.known
        subject = self.ask.rows.subject
        rows = np.flatnonzero(counter.groups[key] & line.rows)
        rows = rows[who[subject[rows]]]
        whole = float(self.time[who].sum()) / YEARS[self.unit]
        out = {
            "at risk": int(who.sum()),
            "event rate": (len(rows), whole),
            "rate": None,
        }
        if self.day is not None:
            # Without a day, or after the end, the event counts with the whole time
            first = self.time.copy()
            day = np.where(np.isnan(self.day[rows]), np.inf, self.day[rows])
            np.minimum.at(first, subject[rows], day)
            years = float(first[who].sum()) / YEARS[self.unit]
            out["rate"] = (len(np.unique(subject[rows])), years)
        return out

    def add(
        self,
        have: Have,
        found: Mapping[str, Any],
        confidence: float,
        years: str | None = None,
    ) -> None:
        """The words of the rates for a cell. ``years``: those of this rate."""
        from .stat.rates import rate

        have.values["at risk"] = found["at risk"]
        if years is not None:
            have.values["years"] = found[years][1]
        exact = "Exact Poisson"
        have.methods = {**have.methods, "rate ci": exact, "event rate ci": exact}
        for word in ("rate", "event rate"):
            if found[word] is None:
                continue
            events, time = found[word]
            answer = rate(events, time, per=self.per, confidence=confidence)
            have.values[word] = answer.estimate
            have.values[f"{word} ci"] = (answer.conf_low, answer.conf_high)

    def note(
        self, board: Board, words: set[str], rows: Mask, interval: bool = True,
        years: Collection[str] = (),
    ) -> None:  # fmt: skip
        """Note the rate, its time, and what was not obvious.

        ``rows``: the counted rows. ``years``: the rates whose years are printed.
        """
        per, ask = f"{self.per:g} subject-year{'' if self.per == 1 else 's'}", self.ask
        if "rate" in words:
            board.note(
                f"Rate = subjects with the event per {per} at risk. Time at risk ends "
                "at the first event."
            )
        if "event rate" in words:
            board.note(
                f"Event rate = all events, including repeated events, per {per} at "
                "risk."
            )
        if len(years) == 1:
            what = "total time at risk of all subjects."
            if "rate" in years:
                what = (
                    "total time at risk of all subjects. Time at risk ends at the "
                    "first event."
                )
            board.note(f"Years = {what}")
        if self.unit in ("days", "weeks"):
            board.note("1 year = 365.25 days.")
        if interval:
            board.note(f"{ci(ask.confidence)} for rates: exact Poisson.")
        lost = int((~self.known).sum())
        name = ask.people.table.label(ask.options["time_at_risk"])
        if lost:
            what = f"{many(lost, 'subject')} with missing {name}"
            board.note(f"Excluded from the rates: {what}.")
        if self.day is None or "rate" not in {*words, *years}:
            return
        rows = rows & (ask.rows.subject >= 0)
        end = self.time[ask.rows.subject]
        with np.errstate(invalid="ignore"):
            late = int((rows & (self.day > end)).sum())
        empty = int((rows & np.isnan(self.day)).sum())
        until = ask.data.label(ask.options["until"])
        for count, what in (
            (late, f"after the end of {name}: included, with the full time at risk"),
            (empty, f"with missing {until}: included, with the full time at risk"),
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
    if people.twice:
        raise InputError(
            f"time_at_risk=: a subject has several rows in the table of the subjects, "
            f"so the {name} is not clear. Keep one row for each subject."
        )
    time = np.full(people.count, np.nan)
    time[people.subject] = people.table.floats(name, "time_at_risk=")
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
