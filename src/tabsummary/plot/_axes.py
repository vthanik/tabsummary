"""The marks of an axis, ``.x_axis(ticks="every 3")``, and numbers as text."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from itertools import pairwise
from typing import Any

from .._errors import InputError
from . import _dates

_NUMBER = r"[-+]?\d+(?:\.\d+)?"
_EVERY = re.compile(rf"every\s+({_NUMBER})")
_RANGE = re.compile(rf"({_NUMBER})\s+to\s+({_NUMBER})\s+by\s+({_NUMBER})")
MOST = 200
"""More marks than this on an axis are a mistake."""


def _kind_of_ticks(said: Any) -> bool | None:
    """Are these marks dates? ``None`` for names, such as those of visits."""
    if isinstance(said, str):
        return _every(said) is not None or _dates.written(said) is not None
    if isinstance(said, Mapping):
        said = [*_by_name(said).values()]
    elif not (isinstance(said, Sequence) or hasattr(said, "tolist")):
        return None
    if any(_dates.written(v) is not None for v in said):
        return True
    numbers = any(_is_number(v.item() if hasattr(v, "item") else v) for v in said)
    return False if numbers else None


def are_numbers(said: Any) -> bool:
    """Are these marks numbers, and not dates?"""
    return _kind_of_ticks(said) is False


def _by_name(said: Mapping[Any, Any]) -> Mapping[Any, Any]:
    """``{14: "Week 2"}`` is ``{"Week 2": 14}``."""
    if all(map(_is_place, said)) and not any(map(_is_place, said.values())):
        return {text: place for place, text in said.items()}
    return said


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


# ---- ticks


def ticks_of(
    said: Any, low: float, high: float, word: str = "ticks", dates: bool = False
) -> tuple[list[float], list[str] | None]:
    """Return the positions of the ticks, and their labels if there are any.

    ``ticks`` is ``"every 3"``, ``"0 to 24 by 3"``, ``"-5, 10 to 50 by 20, 75"``, a
    list, or ``{"Week 2": 14}``. With ``dates`` it is ``"every 3 months"``, a list of
    dates, or ``{"Start": "2024-01-01"}``.
    """
    texts: list[str] | None = None
    place, spoken = (_date, _calendar) if dates else (_tick, _spoken)
    if isinstance(said, Mapping):
        said = _by_name(said)
        out = [place(v, word) for v in said.values()]
        texts = [str(k) for k in said]
    elif isinstance(said, str):
        out = spoken(said, low, high, word)
    elif isinstance(said, Sequence) or hasattr(said, "tolist"):
        out = [place(v, word) for v in said]
    else:
        raise InputError(f"{word}: {said!r} is not known. {_HELP}")
    if not out:
        raise InputError(f"{word}: {said!r} gives no mark on this axis.")
    if texts is None:
        out = sorted(set(out))
    return out, texts


_HELP = 'Write "every 3", "0 to 24 by 3" or a list, [0, 6, 12].'
DATE_HELP = (
    'Write "every month", "every 3 months", "every 2 weeks", "every year", or a list, '
    '["2024-01-01", "2024-06-01"].'
)


def _is_place(value: Any) -> bool:
    return _is_number(value) or _dates.written(value) is not None


def _date(value: Any, word: str) -> float:
    """A date of the user, or a place that the figure calculated from one."""
    date = float(value) if _is_number(value) else _dates.written(value)
    if date is None:
        raise InputError(f"{word}: {value!r} is not a date. {DATE_HELP}")
    return date


def _every(said: str) -> _dates.Step | None:
    """``"every 3 months"``."""
    first, _, rest = said.strip().partition(" ")
    return _dates.step_of(rest) if first == "every" else None


def _calendar(said: str, low: float, high: float, word: str) -> list[float]:
    step = _every(said)
    if step is None:
        return [_date(said, word)]
    _not_too_many(int((high - low) / _dates.length(step)), said, word)
    return _dates.starts(step, low, high)


def _tick(value: Any, word: str) -> float:
    if hasattr(value, "item"):
        value = value.item()
    if not _is_number(value):
        raise InputError(f"{word}: {value!r} is not a number. {_HELP}")
    return float(value)


def _spoken(said: str, low: float, high: float, word: str) -> list[float]:
    if found := _EVERY.fullmatch(said.strip()):
        step = float(found[1])
        if step <= 0:
            raise InputError(f"{word}: {said!r} must be above 0.")
        first = math.ceil(low / step - 1e-9)
        last = math.floor(high / step + 1e-9)
        _not_too_many(last - first + 1, said, word)
        return [round(i * step, 10) for i in range(first, last + 1)]
    out: list[float] = []
    for part in said.split(","):
        if found := _RANGE.fullmatch(part.strip()):
            a, b, by = (float(v) for v in found.groups())
            count = math.floor((b - a) / by + 1e-9) + 1 if by else 0
            if count < 1:
                raise InputError(f"{word}: {part.strip()!r} goes nowhere. {_HELP}")
            _not_too_many(count, said, word)
            out += [round(a + i * by, 10) for i in range(count)]
        elif re.fullmatch(_NUMBER, part.strip()):
            out.append(float(part))
        else:
            raise InputError(f"{word}: {said!r} is not known. {_HELP}")
    return out


def _not_too_many(count: int, said: str, word: str) -> None:
    if count > MOST:
        raise InputError(f"{word}: {said!r} gives {count} marks. Take a larger step.")


STEPS = {
    "months": (1, 2, 3, 6, 12, 24, 60, 120),
    "weeks": (1, 2, 4, 8, 12, 24, 52, 104),
    "days": (1, 2, 7, 14, 28, 56, 84, 168, 336),
}
"""Steps that people expect on an axis of time."""


def good_ticks(low: float, high: float, most: int = 8, unit: str = "") -> list[float]:
    """Round places for marks, about ``most`` of them, inside the axis."""
    span = high - low
    if not span > 0:
        return [low]
    if unit in STEPS and span <= STEPS[unit][-1] * most and span >= 2:
        step = float(next(s for s in STEPS[unit] if span / s <= most))
    else:
        rough = span / most
        size = 10.0 ** math.floor(math.log10(rough))
        step = next(s * size for s in (1, 2, 2.5, 5, 10) if s * size >= rough * 0.999)
    first = math.ceil(low / step - 1e-9)
    count = math.floor(high / step + 1e-9) - first + 1
    return [round((first + i) * step, 12) for i in range(count)]


def log_ticks(low: float, high: float) -> list[float]:
    """Powers of ten. Too few: also 2 and 5 times a power of ten."""
    a, b = math.ceil(math.log10(low) - 1e-9), math.floor(math.log10(high) + 1e-9)
    out = [_exact(10.0**i) for i in range(a, b + 1)]
    if len(out) < 3:
        tens = [10.0**i for i in range(a - 1, b + 2)]
        out = [_exact(m * t) for t in tens for m in (1, 2, 5)]
        out = [v for v in out if low * (1 - 1e-9) <= v <= high * (1 + 1e-9)]
    if len(out) < 3:  # Less than a factor of about 4.
        out = good_ticks(low, high, 5, "")
    return out


PARTS = (5, 4, 3, 2)
"""How many parts a minor tick can make of the distance between two marks."""


def minor_ticks(
    said: Any, ticks: Sequence[float], low: float, high: float, word: str, *,
    log: bool = False, powers: bool = False, unit: str = "", dates: bool = False,
) -> list[float]:  # fmt: skip
    """The short marks between the others. ``True`` finds them.

    On a log axis they are at 2, 3 ... 9, on one of dates at the next smaller part of
    the calendar. ``powers``: the marks are powers of ten, whatever they look like.
    """
    if said is None or said is True:
        ten = log and (powers or _powers(ticks))
        at = _tens(low, high) if ten else _between(ticks, low, high, word, unit, dates)
    elif said is False:
        return []
    else:
        at, _ = ticks_of(said, low, high, word, dates)
    near = 1e-6 * (high - low)
    return [
        v
        for v in at
        if low - near <= v <= high + near
        and all(abs(v - t) > 1e-6 * (abs(t) if log else high - low) for t in ticks)
    ]


def _tens(low: float, high: float) -> list[float]:
    """2, 3 ... 9 times each power of ten."""
    tens = range(math.floor(math.log10(low)), math.ceil(math.log10(high)))
    return [_exact(m * 10.0**i) for i in tens for m in range(1, 10)]


class UnevenError(InputError):
    """The ticks are not equally far apart, so nothing says where small ones are."""


def _between(
    ticks: Sequence[float], low: float, high: float, word: str, unit: str, dates: bool
) -> list[float]:
    if len(ticks) < 2:
        return []
    if dates:
        gap = min(b - a for a, b in pairwise(ticks))
        part = _dates.smaller(gap)
        return _dates.starts(part, low, high) if part else []
    steps = [b - a for a, b in pairwise(ticks)]
    step = steps[0]
    if any(abs(s - step) > 1e-6 * step for s in steps):
        raise UnevenError(
            f"{word}: the ticks are not equally far apart. Write where the small "
            'ones are, for example minor_ticks="every 1".'
        )
    size = step / _parts(step, bool(unit))
    first = math.ceil((low - ticks[0]) / size - 1e-9)
    last = math.floor((high - ticks[0]) / size + 1e-9)
    _not_too_many(last - first + 1, "True", word)
    return [round(ticks[0] + i * size, 12) for i in range(first, last + 1)]


def _powers(ticks: Sequence[float]) -> bool:
    """Are these 1, 2 or 5 times a power? A short log axis has 0.6, 0.8, 1.0."""
    firsts = [v / 10 ** math.floor(math.log10(v) + 1e-9) for v in ticks]
    return all(min(abs(f - m) for m in (1, 2, 5)) < 1e-6 for f in firsts)


def _parts(step: float, whole: bool) -> int:
    """Round parts of a step: 5 of 10, 4 of 20, 3 of 6. ``whole``: whole numbers."""

    def round_(size: float) -> bool:
        if whole and abs(size - round(size)) > 1e-9:
            return False
        first = size / 10 ** math.floor(math.log10(size) + 1e-9)
        return any(abs(first - m) < 1e-6 for m in (1, 2, 3, 5))

    if good := [n for n in PARTS if round_(step / n)]:
        return good[0]
    return next((n for n in (4, 3, 2, 5, 7) if not round(step / n, 9) % 1), 2)


def _exact(value: float) -> float:
    return float(f"{value:.12g}")


# ---- numbers as text


def tick_texts(values: Sequence[float], percent: bool = False) -> list[str]:
    """All with the same number of decimals."""
    if percent:
        values = [100 * v for v in values]
    need = enough_decimals(values)
    return [signed(f"{v:.{need}f}") + ("%" if percent else "") for v in values]


def enough_decimals(values: Sequence[float]) -> int:
    """So many decimals that each number is right, but not 0.6931471806.

    A calculated number, such as a logarithm, is rounded. The error is then below 1% of
    the smallest distance of two marks, so that nobody sees it.
    """
    need = max((_decimals(v) for v in values), default=0)
    if need <= 4:
        return need
    apart = sorted({*values})
    near = min((b - a for a, b in pairwise(apart)), default=abs(apart[0]))
    for decimals in range(2, need):
        if all(abs(round(v, decimals) - v) < near / 100 for v in apart):
            return decimals
    return need


def plain_text(value: float, mark: str = ".") -> str:
    """As short as possible, never with an exponent."""
    return signed(f"{value:.{_decimals(value)}f}", mark)


def signed(text: str, mark: str = ".") -> str:
    """A real minus sign, no minus zero, and the decimal mark of the reader."""
    if text.startswith("-"):
        text = "\N{MINUS SIGN}" + text[1:] if text.strip("-0.") else text[1:]
    return text.replace(".", mark)


def _decimals(value: float) -> int:
    return len(f"{value:.10f}".rstrip("0").partition(".")[2])
