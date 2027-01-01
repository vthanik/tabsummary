"""Turn numbers into text. The only place where that happens.

Rounding is half away from zero on the decimal value, as SAS does it.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Context, Decimal
from typing import Any

import numpy as np

_FIXED = re.compile(r",?\.(\d{1,2})(f|%)")
_SHELL = re.compile(r"(x+)(?:\.(x+))?(%?)", re.IGNORECASE)
_DATA = re.compile(r"data(?:\s*\+\s*(\d))?")
_FIGURES = re.compile(r"\.([1-9])g")
_ROOM = Context(prec=400)
"""Enough digits for every number that a computer has."""
_NUMBER = re.compile(r"\d+(?:,\d{3}(?!\d))*(?:\.\d+)*")
"""A number with all its points and commas, also the version ``26.1.2``."""
_BETWEEN = re.compile(r"(?<=[\dE]), (?=[\dN\N{MINUS SIGN}-])")
"""What stands between the two numbers of an interval."""


def with_comma(text: str) -> str:
    """``"1.2, 3.4"`` is "1,2; 3,4", and ``"1,234.5"`` is "1.234,5"."""
    return _NUMBER.sub(_swapped, _BETWEEN.sub("; ", text))


def _swapped(found: re.Match[str]) -> str:
    text = found[0]
    return text if text.count(".") > 1 else text.translate(_SWAP)


_SWAP = str.maketrans(".,", ",.")


def is_precision(text: Any) -> bool:
    """``".1f"``, ``",.1f"``, ``".0%"``, ``"xx.x"``, ``"data+1"`` or ``".3g"``."""
    return isinstance(text, str) and any(
        p.fullmatch(text) for p in (_FIXED, _SHELL, _DATA, _FIGURES)
    )


@dataclass(frozen=True, slots=True)
class Places:
    """How many decimals the data have, and what follows from it."""

    data: int
    """Decimals that 95% of the values need, or what the user said."""
    centre: int
    """For the mean and the median: one more, but not beyond three digits."""
    same: int
    """For the minimum and the maximum: a value of the data as it stands there. Numbers
    with more than three decimals were calculated, and are cut as the mean."""

    @property
    def spread(self) -> int:
        return self.centre + 1


def places(values: Iterable[float], said: int | None = None) -> Places:
    """Look at the values. ``said``: the user knows the decimals of the data."""
    if said is not None:
        return Places(said, said + 1, said)
    x = np.asarray([*values], np.float64)
    x = x[np.isfinite(x)]
    if not len(x):
        return Places(0, 1, 0)
    different, often = np.unique(x, return_counts=True)
    need = np.repeat([_decimals(v) for v in different], often)
    data = int(np.sort(need)[math.ceil(0.95 * len(need)) - 1])
    size = np.abs(x)
    middle = float(np.median(size) or np.median(size[size > 0] if size.any() else 0))
    three = max(1, 2 - math.floor(math.log10(middle))) if middle else data + 1
    centre = min(data + 1, three)
    kept = need[need <= 3]
    as_it_is = len(kept) >= 0.95 * len(need)
    return Places(data, centre, int(kept.max()) if as_it_is else min(data, centre))


def is_change(value: Any, change: Any, subject: Any) -> bool:
    """Is the second column the change of the first one, also in percent?

    Then the value without its change is the baseline value. It is the same at
    every visit of a subject, or one of the values that the subject has.
    """
    ok = np.isfinite(value) & np.isfinite(change) & (change != 0)
    count = int(ok.sum())
    if count < 2:
        return False
    known = np.isfinite(value)
    # Files often keep 8 digits: 127.33333 less -12.666667 is 139.999997, not 140.
    whole = math.floor(math.log10(float(np.median(np.abs(value[ok]))) or 1.0))
    digits = min(6, 5 - whole)
    owner = np.unique(subject, return_inverse=True)[1].ravel()
    own = np.round(value, digits)[known]
    with np.errstate(divide="ignore", invalid="ignore"):
        for start in (value - change, value / (1 + change / 100)):
            start = np.nan_to_num(
                np.round(start[ok], digits), posinf=-1e300, neginf=-1e300
            )
            # A subject and a number are one whole number, which sorts much faster.
            numbers, at = np.unique(np.r_[start, own], return_inverse=True)
            pairs = np.r_[owner[ok], owner[known]] * len(numbers) + at.ravel()
            mine = pairs[:count]
            order = np.sort(mine)
            twice = order[1:][order[1:] == order[:-1]]
            if (np.isin(mine, pairs[count:]) | np.isin(mine, twice)).mean() >= 0.8:
                return True
    return False


def _decimals(value: float) -> int:
    # Fifteen digits: more of them only show how the computer keeps the number.
    whole = len(str(int(abs(value))))
    return len(f"{value:.{min(12, max(1, 15 - whole))}f}".rstrip("0").split(".")[1])


def _exact(value: float, decimals: int) -> Decimal:
    """The decimal value that is meant: 0.285, not 0.28499999999999998.

    Twelve digits, and more only if so many are printed.
    """
    whole = math.floor(math.log10(abs(value))) + 1 if value else 1
    if whole > 15:
        return Decimal(repr(value))
    return Decimal(f"{value:.{min(max(12, whole + decimals + 1), 15)}g}")


def rounded(value: float, decimals: int) -> str:
    """Half away from zero. Never ``-0.0``."""
    number = _exact(value, decimals).quantize(
        Decimal(1).scaleb(-decimals), ROUND_HALF_UP, _ROOM
    )
    text = f"{number:f}"
    return text[1:] if text[0] == "-" and not text.strip("-0.") else text


def figures(value: float, count: int) -> str:
    """Significant figures, never with an exponent: 1230, 2.50, 0.000988."""
    if value == 0:
        return "0"
    exact = Decimal(f"{value:.12g}")
    first = exact.adjusted()
    unit = Decimal(1).scaleb(first - count + 1)
    out = exact.quantize(unit, ROUND_HALF_UP, _ROOM)
    if out.adjusted() > first:  # 0.9996 is 1.00
        out = out.quantize(Decimal(1).scaleb(first - count + 2), context=_ROOM)
    return f"{out:f}"


def number(value: float, precision: str, own: Places) -> str:
    """One number by its precision."""
    if found := _FIGURES.fullmatch(precision):
        return figures(value, int(found[1]))
    decimals, sign = fixed(precision, own)
    text = rounded(value, decimals)
    return (f"{Decimal(text):,f}" if precision[0] == "," else text) + sign


def fixed(precision: str, own: Places) -> tuple[int, str]:
    """Decimals, and ``"%"`` if the sign was asked for."""
    if found := _FIXED.fullmatch(precision):
        return int(found[1]), "%" if found[2] == "%" else ""
    if found := _DATA.fullmatch(precision):
        return own.data + int(found[1] or 0), ""
    if found := _SHELL.fullmatch(precision):
        return len(found[2] or ""), found[3]
    raise ValueError(precision)


def percent(
    count: float,
    out_of: float,
    precision: str,
    own: Places | None = None,
    *,
    short: bool = True,
) -> str:
    """A percent from what it is made of: exact, never 0.0 for somebody.

    ``short``: 0 and 100 have no decimals.
    """
    if found := _FIGURES.fullmatch(precision):
        text = figures(100 * count / out_of, int(found[1]))
        nearly = text.startswith("100") and count < out_of
        return f">{100 - Decimal(1).scaleb(2 - int(found[1])):f}" if nearly else text
    decimals, sign = fixed(precision, own or Places(0, 1, 0))
    unit = Decimal(1).scaleb(-decimals)
    if count in (0, out_of):
        whole = Decimal(0 if count == 0 else 100)
        return f"{whole if short else whole.quantize(unit)}{sign}"
    out = (100 * _whole(count) / _whole(out_of)).quantize(unit, ROUND_HALF_UP)
    if out == 0:
        return f"<{unit}{sign}"
    if out == 100 and count < out_of:
        return f">{100 - unit}{sign}"
    return f"{out:f}{sign}"


def _whole(number: float) -> Decimal:
    """A number of people, or an amount such as 0.1, as it is meant."""
    return Decimal(number) if number == int(number) else Decimal(f"{number:.15g}")


def p_value(value: float, precision: str) -> str:
    """Never 0.000 and never 1.000."""
    if found := _FIGURES.fullmatch(precision):
        return "<0.0001" if value < 1e-4 else figures(value, int(found[1]))
    decimals, _ = fixed(precision, Places(0, 1, 0))
    unit = Decimal(1).scaleb(-decimals)
    if value < unit:
        return f"<{unit}"
    if value > 1 - unit:
        return f">{1 - unit}"
    return rounded(value, decimals)
