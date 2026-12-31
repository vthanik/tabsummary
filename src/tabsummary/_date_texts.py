"""Dates that are still text, as in SDTM: which parts are known, and which are wrong.

The forms are those of ISO 8601, ``2003-12-15T13:14:17``, and what is left of them if a
part is unknown: ``2003-12``, ``2003``, ``2003---15``, ``--12-15``, ``-----T07:15``.
Nothing is ever filled in.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Sequence
from dataclasses import dataclass

COMPLETE, INCOMPLETE, WRONG = "Complete", "Incomplete", "Not a valid date"
DATE, MOMENT = "Date", "Date and time"
FORMS = {
    COMPLETE: (DATE, MOMENT),
    INCOMPLETE: (
        "Day missing", "Month and day missing", "Month missing", "Year missing",
        "Part of the time missing", "Time without a date", "Interval",
    ),
}  # fmt: skip
IMPOSSIBLE, OTHER, NONE = "impossible", "other format", "no date"

_DATE = re.compile(
    r"(?:(?P<y>\d{4})(?:-(?P<m>\d\d|-)(?:-(?P<d>\d\d))?)?"
    r"|-(?:-(?P<m2>\d\d|-)-(?P<d2>\d\d)|----(?=T)))"
    r"(?:[T ](?P<H>\d\d|-)(?::(?P<M>\d\d|-)(?::(?P<S>\d\d)(?:[.,]\d+)?)?)?"
    r"(?:Z|[+-]\d\d:?\d\d)?)?"
)
_NUMBER = r"\d+(?:\.\d+)?"
DURATION = re.compile(
    rf"-?P(?=[\dT])(?:{_NUMBER}W|(?:{_NUMBER}Y)?(?:{_NUMBER}M)?(?:{_NUMBER}D)?"
    rf"(?:T(?=\d)(?:{_NUMBER}H)?(?:{_NUMBER}M)?(?:{_NUMBER}S)?)?)"
)
TIME = re.compile(r"T?([01]\d|2[0-3]):[0-5]\d(:[0-5]\d(\.\d+)?)?")
_MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
_OTHER = re.compile(
    rf"\d{{1,2}}[ -]?(?:{_MONTHS})[a-z]*[ -]?\d{{2,4}}\b.*"
    r"|\d{1,2}[/.]\d{1,2}[/.](?:\d{4}|\d\d)\b.*"
    r"|\d{4}[/.]\d{1,2}[/.]\d{1,2}|\d{4}-\d{1,2}-\d{1,2}",
    re.IGNORECASE,
)
_EIGHT = re.compile(r"((?:18|19|20|21)\d\d)(\d\d)(\d\d)(?:T\d{4,6})?")


@dataclass(frozen=True)
class Form:
    """What a text says about a date."""

    state: str
    name: str
    first: dt.datetime | None = None
    """The first moment that it can mean: 2003-12 begins on 1 December."""
    last: dt.datetime | None = None


def form_of(text: str) -> Form:
    """Which form of a date this is."""
    if text != text.strip():
        inside = form_of(text.strip())
        return Form(WRONG, NONE if inside.name == NONE else OTHER)
    if "/" in text and not _OTHER.fullmatch(text):
        return _interval(*text.partition("/")[::2])
    found = _DATE.fullmatch(text)
    if found is None:
        known = _OTHER.fullmatch(text) or _is_day(_EIGHT.fullmatch(text))
        return Form(WRONG, OTHER if known else NONE)
    return _with_parts(found)


def _is_day(found: re.Match[str] | None) -> bool:
    """Eight digits are a date only if there is such a day."""
    if found is None:
        return False
    try:
        dt.date(*(int(part) for part in found.groups()))
    except ValueError:
        return False
    return True


def _interval(a: str, b: str) -> Form:
    """``2003-12-01/2003-12-10``, or a duration on one side."""
    length = Form(INCOMPLETE, "")
    sides = [length if DURATION.fullmatch(x) else form_of(x) for x in (a, b)]
    if any(x.state == WRONG for x in sides) or not any(x.name for x in sides):
        wrong = IMPOSSIBLE in [x.name for x in sides]
        return Form(WRONG, IMPOSSIBLE if wrong else NONE)
    return Form(INCOMPLETE, "Interval", sides[0].first, sides[1].last)


def _with_parts(found: re.Match[str]) -> Form:
    part = found.groupdict()
    year, month, day = part["y"], part["m"] or part["m2"], part["d"] or part["d2"]
    clock = [part[name] for name in "HMS"]
    hour, minute, second = clock
    lone = (month == "-" and not day) or (minute == "-" and not second)
    if lone or (hour and year and not day) or (hour == "-" and minute in (None, "-")):
        return Form(WRONG, NONE)  # a hyphen stands only in front of something known
    y, m, d, *time = (
        None if x in (None, "-") else int(x) for x in (year, month, day, *clock)
    )
    try:  # 2000 has a 29 February
        dt.date(y or 2000, m or 1, d or 1)
        _time(time, 0)
    except ValueError:
        return Form(WRONG, IMPOSSIBLE)
    if y == 0:
        return Form(WRONG, IMPOSSIBLE)
    if y is None:
        return Form(INCOMPLETE, "Year missing" if d else "Time without a date")
    if month == "-":
        ends = dt.datetime(y, 1, d or 1), _end(y, 12, d)
        return Form(INCOMPLETE, "Month missing", *ends)
    ends = dt.datetime(y, m or 1, d or 1), _end(y, m or 12, d)
    if m is None or d is None:
        name = "Day missing" if m else "Month and day missing"
        return Form(INCOMPLETE, name, *ends)
    if "-" in clock:
        return Form(INCOMPLETE, "Part of the time missing", *ends)
    if hour is None:
        return Form(COMPLETE, DATE, *ends)
    first, last = (
        dt.datetime.combine(dt.date(y, m, d), _time(time, rest)) for rest in (0, 59)
    )
    return Form(COMPLETE, MOMENT, first, last)


def _time(parts: Sequence[int | None], rest: int) -> dt.time:
    hour, minute, second = (rest if x is None else x for x in parts)
    return dt.time(hour, minute, second)


def _end(year: int, month: int, day: int | None) -> dt.datetime:
    """The last second of this day, or of the month."""
    if day is not None:
        return dt.datetime(year, month, day, 23, 59, 59)
    ahead = dt.date(year, month, 28) + dt.timedelta(days=4)
    last = (ahead - dt.timedelta(days=ahead.day)).day
    return dt.datetime(year, month, last, 23, 59, 59)


def forms_of(texts: Sequence[str], counts: Sequence[int]) -> list[Form] | None:
    """The form of each text, or ``None`` if the column does not hold dates.

    At least half of the rows look like a date, and one of them is a whole day of our
    time. Otherwise the numbers of patients, such as 1001-01, would be dates.
    """
    out = [form_of(text) for text in texts]
    whole = any(
        x.state == COMPLETE and x.first and 1800 <= x.first.year < 2200 for x in out
    )
    like = sum(n for x, n in zip(out, counts, strict=True) if x.name != NONE)
    return out if whole and 2 * like >= sum(counts) else None
