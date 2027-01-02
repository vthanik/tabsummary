"""A variable of dates, of dates with a time, or of times, and the conditions on it.

The variable holds real dates, or text such as ``2024-03-09``, ``2024-03-09 08:30`` or
``08:30``. Each value becomes a text of ISO 8601, and such texts sort as the dates do.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from ._date_texts import COMPLETE, WRONG, form_of

Mask = NDArray[np.bool_]
DateRules = list[tuple[str, str]]
"""The signs and the limits, ``[(">=", "2024-01"), ("<", "2024-07")]``."""

_DAY = r"\d{4}(?:-\d\d(?:-\d\d(?:[T ]\d\d(?::\d\d(?::\d\d)?)?)?)?)?"
_CLOCK = r"(?:(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?|24:00(?::00)?)"
DATE_RULE = re.compile(rf"\s*(>=|<=|>|<)\s*({_DAY}|{_CLOCK})\s*")
ISO = re.compile(rf"{_DAY}(?:[.,]\d+)?(?:Z|[-+]\d\d:?\d\d)?")
_TIME = re.compile(rf"{_CLOCK}(?:[.,]\d+)?")
_ZONE = re.compile(r"(?<=T)([\d:.,]+)(?:Z|[-+]\d\d:?\d\d)$")
_SIGNS = {
    ">=": np.greater_equal,
    "<=": np.less_equal,
    ">": np.greater,
    "<": np.less,
}
DATES, TIMES = "dates", "times"


def date_rules(text: str) -> DateRules | None:
    """``">=2024-01-31"``. A number of four digits is a year only beside a date."""
    found = [DATE_RULE.fullmatch(part) for part in text.split(",")]
    if None in found:
        return None
    return [(m[1], _iso(m[2])) for m in found if m is not None]


def are_times(rules: DateRules) -> bool:
    return all(_TIME.fullmatch(limit) for _, limit in rules)


def one_date(want: Any) -> tuple[str, str] | None:
    """One date or time without a sign: its text, and ``DATES`` or ``TIMES``.

    A `datetime` at midnight is the day, because this is how it prints. ``None``: it
    is none, or it is more exact than a second.
    """
    if isinstance(want, int | float) and not isinstance(want, bool):
        return (f"{want:.0f}", DATES) if want in range(1000, 10000) else None
    if isinstance(want, dt.datetime):
        if want.time() == dt.time():
            return want.date().isoformat(), DATES
        exact = want.microsecond or getattr(want, "nanosecond", 0) or want.tzinfo
        return None if exact else (want.isoformat(), DATES)
    if isinstance(want, dt.date):
        return want.isoformat(), DATES
    if isinstance(want, dt.time):
        return None if want.microsecond or want.tzinfo else (want.isoformat(), TIMES)
    text = want.strip() if isinstance(want, str) else ""
    if re.fullmatch(_CLOCK, text):
        return _iso(text), TIMES
    if not re.fullmatch(_DAY, text) or form_of(text).state == WRONG:
        return None
    return _iso(text), DATES


def _iso(text: str) -> str:
    """``8:30`` is ``08:30``, and a ``T`` stands between the date and the time."""
    text = text.strip().replace(" ", "T")
    return f"0{text}" if text[1:2] == ":" else text


@dataclass(frozen=True)
class Dates:
    """The different values of a variable, each read once."""

    texts: NDArray[np.str_]
    """Without a time zone: a time counts as it is written. Of 2024---15 and of a time
    between two dates only the year is left, and nothing if there are two or none."""
    size: NDArray[np.int64]
    wrong: Mask
    """The values that are no date, or no time."""
    known: bool
    """Does the variable hold dates, or times? At least half of its values are some, and
    one is a whole day of our time. So the years 2024 and 2025 are texts, and so are
    the numbers of patients, such as 1001-01."""

    @classmethod
    def of(cls, values: Sequence[Any], kind: str) -> Dates:
        found = [_as_date(v) if kind == DATES else _as_time(v) for v in values]
        texts = np.array([one[0] for one in found], np.str_)
        wrong = np.array([one[1] for one in found], bool)
        known = any(one[2] for one in found) and 2 * wrong.sum() <= len(values)
        return cls(texts, np.char.str_len(texts), wrong, bool(known))

    @property
    def are_days(self) -> bool:
        """Is each one a whole day, without a time?"""
        return bool((self.size[~self.wrong] == 10).all())

    def meet(self, rules: DateRules) -> tuple[Mask, Mask]:
        """The values that fulfil all rules, and those that say too little for it."""
        hit, no = np.ones(len(self.texts), bool), np.zeros(len(self.texts), bool)
        for sign, limit in rules:
            fits, unclear = self._fit(sign, limit)
            hit &= fits & ~unclear
            no |= ~fits & ~unclear
        return hit & ~self.wrong, ~hit & ~no & ~self.wrong

    def _fit(self, sign: str, limit: str) -> tuple[Mask, Mask]:
        """Compare as much as the limit says: 2024-03-09 08:30 is in 2024-03."""
        cut = self.texts.astype(f"<U{len(limit)}")
        unclear = np.zeros(len(cut), bool)
        for size in np.unique(self.size[self.size < len(limit)]):
            unclear |= (self.size == size) & (cut == limit[:size])
        return _SIGNS[sign](cut, limit), unclear


def _as_date(value: Any) -> tuple[str, bool, bool]:
    """The text of a date. Is it wrong, and is it a whole day?"""
    if isinstance(value, dt.date):
        return value.isoformat(), False, True
    text = _iso(value) if isinstance(value, str) else ""
    form = form_of(text)
    if form.state == WRONG:
        return "", True, False
    if ISO.fullmatch(text) is None:
        years = {f"{end.year:04d}" if end else "" for end in (form.first, form.last)}
        return years.pop() if len(years) == 1 else "", False, False
    first = form.first if form.state == COMPLETE else None
    ours = first is not None and 1800 <= first.year < 2200
    return _ZONE.sub(r"\1", text), False, ours


def _as_time(value: Any) -> tuple[str, bool, bool]:
    """The same for a time of the day."""
    text = value.isoformat() if isinstance(value, dt.time) else value
    text = _iso(text) if isinstance(text, str) else ""
    right = _TIME.fullmatch(text) is not None
    return text if right else "", not right, right
