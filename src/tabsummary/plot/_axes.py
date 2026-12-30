"""The words for the axes: ``x_axis={"ticks": "every 3", "label": "Months"}``."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import pairwise
from typing import Any

from .._errors import InputError, nearest, one_of
from . import _dates

KEYS = (
    "ticks", "label", "min", "max", "scale", "base", "show", "reverse", "format",
)  # fmt: skip
SCALES = ("linear", "log", "steps")
"""``"steps"`` is for visits only: each at the same distance from the next."""
SHOW = ("number", "percent", "power", "exponent")
LOG_ONLY = ("power", "exponent")
_NUMBER = r"[-+]?\d+(?:\.\d+)?"
_EVERY = re.compile(rf"every\s+({_NUMBER})")
_RANGE = re.compile(rf"({_NUMBER})\s+to\s+({_NUMBER})\s+by\s+({_NUMBER})")
MOST = 200
"""More marks than this on an axis are a mistake."""


@dataclass(frozen=True)
class Axis:
    """What the user said about one axis."""

    word: str
    ticks: Any = None
    label: str | None = None
    min: float | None = None
    max: float | None = None
    scale: str = "linear"
    base: float = 10
    show: str = "number"
    reverse: bool = False
    format: str | None = None
    """How dates are written, ``"%d %b %Y"``."""
    said: frozenset[str] = field(default_factory=frozenset)
    dates: Mapping[str, bool] = field(default_factory=dict)
    """For ``ticks``, ``min`` and ``max``: is it a date, or a number?"""

    @property
    def log(self) -> bool:
        return self.scale == "log"

    @property
    def linear(self) -> Axis:
        """For the linear one of two axes: without the words for the log one."""
        if self.show not in LOG_ONLY:
            return self
        return replace(self, show="number", said=self.said - {"show"})

    def check_log(self) -> None:
        """Some words mean something on a log axis only."""
        if self.log or not ("base" in self.said or self.show in LOG_ONLY):
            return
        word = "base" if "base" in self.said else "show"
        raise InputError(
            f'{self.word}=: "{word}": {getattr(self, word)!r} is for a log axis. Leave '
            'it out, or write "scale": "log" too.'
        )

    def check(self, dates: bool) -> None:
        """Do these words fit an axis of dates, or one of numbers?"""
        word = self.word
        if not dates:
            wrong = [k for k, date in self.dates.items() if date]
            if wrong or self.format is not None:
                key = wrong[0] if wrong else "format"
                instead = {
                    "ticks": 'Write "every 3" or [0, 6, 12].',
                    "format": "Leave it out.",
                }
                raise InputError(
                    f'{word}=: "{key}" is written for dates, but this axis holds none. '
                    + instead.get(key, f'Write a number, "{key}": 0.')
                )
            return
        if self.log:
            raise InputError(
                f'{word}=: dates have no log scale. Leave out "scale", or calculate '
                'the days first: df["days"] = df["date"] - df["start"].'
            )
        if more := sorted(self.said & {"base", "show"}):
            raise InputError(
                f'{word}=: "{more[0]}" is for numbers, but this axis holds dates. '
                'Write for example "format": "%d %b %Y".'
            )
        for key, date in self.dates.items():
            if not date:
                raise InputError(
                    f'{word}=: "{key}" is written for numbers, but this axis holds '
                    "dates. "
                    + (DATE_HELP if key == "ticks" else f'Write "{key}": "2024-01-31".')
                )


def read_axis(said: Any, word: str) -> Axis:
    """Check the dictionary. ``"log"`` alone is short for the scale."""
    if said is None:
        return Axis(word)
    if isinstance(said, str) and said in SCALES:
        said = {"scale": said}
    if not isinstance(said, Mapping):
        raise InputError(
            f'{word}=: write a dictionary, for example {{"ticks": "every 3", '
            f'"label": "Months"}}, not {said!r}.'
        )
    for key in said:
        if key not in KEYS:
            raise InputError(
                f"{word}=: {key!r} is not known. {nearest(key, KEYS, 'Words are')}"
            )
    said = dict(said)
    kinds: dict[str, bool] = {}
    for key in ("min", "max", "base"):
        if key not in said:
            continue
        date = None if key == "base" else _dates.written(said[key])
        if date is None and not _is_number(said[key]):
            more = "" if key == "base" else ', or a date such as "2024-01-31"'
            raise InputError(
                f"{word}=: {key!r} must be a number{more}, not {said[key]!r}."
            )
        if key != "base":
            kinds[key] = date is not None
        said[key] = said[key] if date is None else date
    if len({*kinds.values()}) > 1:
        raise InputError(f"{word}=: min and max must both be dates, or both numbers.")
    if (kind := _kind_of_ticks(said.get("ticks"))) is not None:
        kinds["ticks"] = kind
    form = said.get("format", "%Y")
    if not isinstance(form, str) or "%" not in form:
        raise InputError(
            f'{word}=: "format" says how a date is written, such as "%d %b %Y" for '
            f"31 Jan 2024, not {form!r}."
        )
    one_of(said.get("scale", "linear"), SCALES, f"{word}: scale")
    one_of(said.get("show", "number"), SHOW, f"{word}: show")
    low, high = said.get("min"), said.get("max")
    if low is not None and high is not None and low >= high:
        a, b = map(_dates.text_of, (low, high)) if kinds["min"] else (low, high)
        raise InputError(
            f"{word}=: min ({a}) must be below max ({b}). To turn the axis "
            'round, write "reverse": True.'
        )
    if said.get("base", 10) <= 1:
        raise InputError(f"{word}=: the base of a log axis must be above 1.")
    return Axis(word, **said, said=frozenset(said), dates=kinds)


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


def _by_name(said: Mapping[Any, Any]) -> Mapping[Any, Any]:
    """``{14: "Week 2"}``, written as in ``x_lines=``, is ``{"Week 2": 14}``."""
    if all(map(_is_place, said)) and not any(map(_is_place, said.values())):
        return {text: place for place, text in said.items()}
    return said


def _is_number(value: Any) -> bool:
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def read_lines(said: Any, word: str) -> dict[float, str]:
    """``{20: "+20%"}`` or ``[20, -30]``: where a line stands, and its text."""
    if said is None:
        return {}
    if _is_number(said) or _dates.written(said) is not None:
        said = [said]
    if not isinstance(said, Mapping):
        said = dict.fromkeys(said, "") if isinstance(said, list | tuple) else said
    if not isinstance(said, Mapping) or (said and lines_hold_dates(said) is None):
        raise InputError(
            f'{word}=: write the place first, then the text: {{20: "+20%"}}, or for '
            'dates {"2024-06-01": "Amendment"}.'
        )
    if lines_hold_dates(said):
        return {_dates.written(k) or 0.0: str(v or "") for k, v in said.items()}
    return {float(k): str(v or "") for k, v in said.items()}


def lines_hold_dates(said: Any) -> bool | None:
    """``x_lines=`` at dates, or at numbers? ``None``: at nothing, or at both."""
    many = [*said] if isinstance(said, Mapping | list | tuple) else [said]
    if many and all(_dates.written(v) is not None for v in many):
        return True
    return False if many and all(map(_is_number, many)) else None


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


def log_ticks(low: float, high: float, base: float = 10) -> list[float]:
    """Powers of the base. Too few: also 2 and 5 times a power of ten."""
    a = math.ceil(math.log(low, base) - 1e-9)
    b = math.floor(math.log(high, base) + 1e-9)
    out = [_exact(base**i) for i in range(a, b + 1)]
    if base == 10 and len(out) < 3:
        tens = [10.0**i for i in range(a - 1, b + 2)]
        out = [_exact(m * t) for t in tens for m in (1, 2, 5)]
        out = [v for v in out if low * (1 - 1e-9) <= v <= high * (1 + 1e-9)]
    if base == 10 and len(out) < 3:  # Less than a factor of about 4.
        out = good_ticks(low, high, 5, "")
    return out


def near_ends(low: float, high: float) -> tuple[float, float]:
    """The next 1, 2 or 5 times a power of ten below and above.

    From power to power, a log axis would be half empty.
    """
    steps = [
        _exact(m * 10.0**i)
        for i in range(math.floor(math.log10(low)) - 1, math.ceil(math.log10(high)) + 2)
        for m in (1, 2, 5)
    ]
    below = max(v for v in steps if v <= low * (1 + 1e-9))
    return below, min(v for v in steps if v >= high * (1 - 1e-9) and v > below)


def _exact(value: float) -> float:
    return float(f"{value:.12g}")


# ---- numbers as text


def tick_texts(
    values: Sequence[float], show: str = "number", mark: str = ".", base: float = 10
) -> list[str]:
    """All with the same number of decimals, unless they lie on a log axis."""
    if show == "exponent":
        return [plain_text(math.log(v, base), mark) for v in values]
    if show == "power":
        return [
            f"$\\mathregular{{{base:g}^{{{math.log(v, base):.6g}}}}}$" for v in values
        ]
    if show == "percent":
        values = [100 * v for v in values]
    need = enough_decimals(values)
    sign = "%" if show == "percent" else ""
    return [signed(f"{v:.{need}f}", mark) + sign for v in values]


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


def rounded(text: str, decimals: int) -> str:
    """A number as text with at most so many decimals."""
    if len(text.partition(".")[2]) <= max(decimals, 4):
        return text
    return f"{float(text):.{decimals}f}"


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
