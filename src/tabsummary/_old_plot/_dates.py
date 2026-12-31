"""Dates on an axis: read a column, find the marks of a calendar, and print them.

Between these functions a date is a number, the days since 1 January 1970. So the
figures draw, compare and sort dates as they do with all other numbers.
"""

from __future__ import annotations

import datetime as dt
import math
import re
from collections.abc import Sequence
from itertools import pairwise
from typing import Any

import numpy as np

from .._data import Data, Floats
from .._errors import InputError

ZERO = dt.datetime(1970, 1, 1)
DAY = dt.timedelta(days=1)
MONTHS = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)  # fmt: skip
SIZES = {"minute": 1 / 1440, "hour": 1 / 24, "day": 1.0, "week": 7.0}
"""In days. Months and years are not equally long."""
MONDAY = 4
"""5 January 1970 was a Monday."""
Step = tuple[int, str]
"""``(3, "month")``."""
AUTO: tuple[Step, ...] = (
    (1, "minute"), (5, "minute"), (15, "minute"), (30, "minute"),
    (1, "hour"), (3, "hour"), (6, "hour"), (12, "hour"),
    (1, "day"), (2, "day"), (1, "week"), (2, "week"),
    (1, "month"), (3, "month"), (6, "month"),
    *((n * m, "year") for m in (1, 10, 100) for n in (1, 2, 5)),
)  # fmt: skip
"""Steps that people expect on a calendar. The first one with room is taken."""
FULL_DAY = AUTO.index((1, "day"))
_STEP = re.compile(r"(?:(\d+)\s+)?(day|week|month|year)s?")
_DATE = re.compile(r"\d{4}-\d\d-\d\d(?:[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?)?")
_TEXT = re.compile(r"\d{4}-\d\d(?:-\d\d.*)?")


# ---- between dates and numbers


def number_of(date: dt.date) -> float:
    """The clock of a time zone stays as it is written."""
    if not isinstance(date, dt.datetime):
        date = dt.datetime.combine(date, dt.time())
    return float((date.replace(tzinfo=None) - ZERO) / DAY)


def date_of(number: float) -> dt.datetime:
    return ZERO + dt.timedelta(milliseconds=round(number * 86_400_000))


def text_of(number: float) -> str:
    """``2024-06-01``, and the time if there is one."""
    date = date_of(number)
    if date.time() == dt.time():
        return date.date().isoformat()
    return date.isoformat(" ", "seconds" if date.second else "minutes")


def written(value: Any) -> float | None:
    """A date in the words of the user: a date object, or ``"2024-06-01"``."""
    if isinstance(value, np.datetime64):
        value = value.astype("datetime64[us]").item()
    if isinstance(value, str) and _DATE.fullmatch(value.strip()):
        try:
            value = dt.datetime.fromisoformat(value.strip())
        except ValueError:
            return None
    if not isinstance(value, dt.date) or value != value:
        return None
    return number_of(value)


def objects(values: Sequence[float | None]) -> list[dt.date | None]:
    """The dates for ``.numbers``: days, or moments if one of them has a time."""
    dates = [None if v is None or v != v else date_of(v) for v in values]
    if any(d is not None and d.time() != dt.time() for d in dates):
        return [*dates]
    return [None if d is None else d.date() for d in dates]


def read(data: Data, name: str, word: str) -> tuple[Floats, bool | None]:
    """A column for an axis, and if it holds dates. ``None``: it holds nothing."""
    codes, values = data.codes(name, word)
    if not values:
        return np.full(data.count, np.nan), None
    if data.is_date(name):
        return np.array([*map(number_of, values), np.nan])[codes], True
    refuse_text(name, values, word)
    return data.floats(name, word), False


def is_text(value: Any) -> bool:
    """A whole date as text."""
    return isinstance(value, str) and _DATE.match(value.strip()) is not None


def refuse_text(name: str, values: Sequence[Any], word: str, more: str = "") -> None:
    """Text such as ``2024-01-31`` is no date yet."""
    text = next((v for v in values if isinstance(v, str)), "")
    if _TEXT.fullmatch(text.strip()):
        raise InputError(
            f"{word}: {name} holds text such as {text!r}, not dates. Convert it first: "
            f'df["{name}"] = pd.to_datetime(df["{name}"]), or in Polars '
            f'pl.col("{name}").str.to_date().{more}'
        )


# ---- the marks


def step_of(said: Any) -> Step | None:
    """Read ``"month"`` or ``"3 months"``."""
    found = _STEP.fullmatch(said.strip()) if isinstance(said, str) else None
    if found is None or found[1] == "0":
        return None
    return int(found[1] or 1), found[2]


def step_text(step: Step) -> str:
    count, unit = step
    return f"{count} {unit}{'' if count == 1 else 's'}"


def length(step: Step) -> float:
    """About how many days it has."""
    return step[0] * {**SIZES, "month": 30.4375, "year": 365.25}[step[1]]


def starts(step: Step, low: float, high: float) -> list[float]:
    """The first moments of days, weeks, months or years from ``low`` to ``high``.

    A week starts on Monday. 2, 3, 4 or 6 months are counted from January.
    """
    count, unit = step
    if unit in SIZES:
        size, shift = SIZES[unit], MONDAY if unit == "week" else 0
        if size < 1:  # 6, 12, 18 hours and not 5, 11, 17
            size, count = size * count, 1
        first = math.ceil((low - shift) / size - 1e-6)
        last = math.floor((high - shift) / size + 1e-6)
        return [round(i * size + shift, 9) for i in range(first, last + 1, count)]
    count *= 12 if unit == "year" else 1
    a, b = date_of(low), date_of(high)
    first, last = (12 * d.year + d.month - 1 for d in (a, b))
    first += number_of(dt.date(a.year, a.month, 1)) < low - 1e-6
    if not 12 % count or not count % 12:
        first = -(-first // count) * count
    months = range(first, last + 1, count)
    return [number_of(dt.date(i // 12, i % 12 + 1, 1)) for i in months]


def good_ticks(low: float, high: float, most: int, hours: bool) -> list[float]:
    """Starts of a calendar, not more than ``most``, and two of them if possible.

    ``hours``: do the dates have a time, so that marks within a day mean something?
    """
    out: list[float] = []
    for step in AUTO[0 if hours and high - low < 2 else FULL_DAY :]:
        if (high - low) / length(step) > 4 * most + 4:
            continue
        found = starts(step, low, high)
        if len(found) < 2 and out:
            break
        out = found or out
        if len(out) <= most:
            break
    return out or [low, high]


def smaller(gap: float) -> Step | None:
    """The part of the calendar for minor ticks between marks so many days apart."""
    parts: tuple[tuple[float, Step], ...] = (
        (30000, (10, "year")), (700, (1, "year")), (360, (3, "month")),
        (50, (1, "month")), (13, (1, "week")), (1.9, (1, "day")), (0.9, (6, "hour")),
        (0.2, (3, "hour")), (0.1, (1, "hour")), (0.04, (15, "minute")),
        (0.02, (10, "minute")), (0.003, (1, "minute")),
    )  # fmt: skip
    return next((step for least, step in parts if gap >= least), None)


def edges(step: Step, low: float, high: float) -> Floats:
    """The ends of equal parts of a calendar that hold all from ``low`` to ``high``."""
    size = length((1, step[1]))
    before = low - size + 1e-3 if step[1] in SIZES else low - 1.1 * length(step)
    out = np.array(starts(step, before, high + 1.1 * length(step)))
    first = int(np.searchsorted(out, low, "right")) - 1
    return out[first : int(np.searchsorted(out, high, "right")) + 1]


def good_step(low: float, high: float, most: int) -> Step:
    """The shortest step that needs not more than ``most`` parts."""
    steps = [s for s in AUTO[FULL_DAY:] if s != (2, "day")]
    return next((s for s in steps if (high - low) / length(s) < most), steps[-1])


# ---- the marks as text


def unit_of(ticks: Sequence[float]) -> str:
    """What the label of a mark must say."""
    dates = [date_of(v) for v in ticks]
    if any(d.time() != dt.time() for d in dates):
        return "hour"
    if any(d.day != 1 for d in dates):
        return "day"
    return "month" if any(d.month != 1 for d in dates) else "year"


def months_apart(ticks: Sequence[float]) -> int:
    """How far the first two marks are apart, if they are starts of months, or 0."""
    if len(ticks) < 2 or unit_of(ticks) != "month":
        return 0
    return round(abs(ticks[1] - ticks[0]) / 30.4375)


def tick_texts(
    ticks: Sequence[float], form: str | None, between: str = "\n", every: int = 1
) -> list[str]:
    """``Jan`` with the year under it, ``Apr``, ``Jul``: the year only where it changes.

    ``ticks``: in the order of reading. ``form``: the format of the user. ``every``: 3
    gives a text to each third mark, and January is one of them.
    """
    dates = [date_of(v) for v in ticks]
    unit = unit_of(ticks)
    whole = every * months_apart(ticks)
    first = next(
        (i for i, d in enumerate(dates) if whole and not (d.month - 1) % whole), 0
    )
    first %= every
    out, before = [], ""
    for i, date in enumerate(dates):
        if (i - first) % every:
            out.append("")
            continue
        if form is not None:
            out.append(date.strftime(form))
            continue
        month = MONTHS[date.month - 1]
        small, large = {
            "hour": (f"{date:%H:%M}", f"{date.day} {month} {date.year}"),
            "day": (f"{date.day} {month}", f"{date.year}"),
            "month": (month, f"{date.year}"),
            "year": (f"{date.year}", ""),
        }[unit]
        out.append(small + between + large if large != before else small)
        before = large
    return out


def fitting(
    ticks: Sequence[float], form: str | None, places: Sequence[float], size: Any,
    between: str = "\n",
) -> list[str]:  # fmt: skip
    """The texts of the marks, as many as have room. ``places``, ``size``: in points."""
    apart = months_apart(ticks)
    out: list[str] = []
    for every in range(1, len(ticks) + 1):
        whole = apart * every
        if whole and not 12 % apart and 12 % whole and whole % 12:
            continue  # January, April, July, and not January, June, November
        out = tick_texts(ticks, form, between, every)
        shown = [(p, size(t) / 2) for p, t in zip(places, out, strict=True) if t]
        if all(abs(b - a) >= h + k for (a, h), (b, k) in pairwise(shown)):
            break
    return out
