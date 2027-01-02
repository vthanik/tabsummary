"""Is a text a class, or a number that was read as text?

A model takes a text as classes. Of "25", "26", "27" it would make a class of each age,
and of "<0.5" beside numbers one of its own, without a word. A variable of categories
(pandas ``category``, Polars ``Categorical`` and ``Enum``) is a class by its type.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from itertools import pairwise

import numpy as np

from ._adjust import first_ten, listed
from ._cells import Records
from ._errors import InputError
from ._groups import natural

NEARLY = 0.75
"""A text with so many numbers among its different values was meant as a number."""
NUMBER = r"[+-]?\d+(?:[.,]\d+)?"
LIMIT = re.compile(rf"(<=|>=|[<>≤≥])\s*({NUMBER})")
MANY = 10
"""So many values stand in a message as a list that can be copied."""
RANGE = re.compile(rf"{NUMBER}\s*(?:-|to|\u2013)\s*(?:[<>≤≥]=?\s*)?{NUMBER}")


def is_text(records: Records, name: str, word: str) -> bool:
    data = records.origin(name)
    if data.is_category(name):
        return True
    if data.is_date(name):
        raise InputError(
            f"{word}: {name} is a date. Make a number of it first, for example the "
            "days since the start."
        )
    return bool(data.codes(name)[1]) and (
        not data.is_number(name) or data.is_yes_no(name)
    )


def check_text(records: Records, name: str, word: str) -> None:
    """Stop at "12,5" or "<0.5" among numbers, if nobody says that they are classes."""
    if records.origin(name).is_category(name):
        return
    here = _values(records, name)
    numbers = [x for x in here if _reads_as_number(x.replace(",", "."))]
    limits = [x for x in here if LIMIT.fullmatch(x.strip())]
    repair = "repair these values first and make the variable numeric"
    if here and len(numbers) >= NEARLY * len(here):
        commas = [x for x in numbers if "," in x]
        if odd := [x for x in here if x not in numbers]:
            what = f"nearly all its values are numbers. These are not: {_some(odd)}"
        else:
            what = "all its values are numbers"
            what += "" if commas else f", such as {_some(here[:2])}"
            repair = "make the variable numeric, such as .astype(float)"
        if commas:
            has = "has" if len(commas) == 1 else "have"
            what += f", and {_some(commas)} {has} a comma"
            if not odd:
                repair = (
                    "write a decimal point in place of the comma and make the variable "
                    "numeric"
                )
    elif numbers and limits and not _is_scale(here, numbers):
        what = f"{_some(limits)} beside numbers looks like a limit of a measurement"
    else:
        return
    how = f"write classes={[name]!r}"
    if word != "predictors=":
        how = f"list its values in table(), levels={{{name!r}: {here!r}}}"
    if word != "predictors=" and len(here) > MANY:
        how = (
            'change the type of the variable: .astype("category") in pandas, '
            ".cast(pl.Categorical) in Polars"
        )
    raise InputError(
        f"{word}: {name} is text, but {what}. Is it a class or a number? For a class "
        f"{how}. For a number {repair}."
    )


def used_as_classes(records: Records, name: str) -> str | None:
    """The note on a text with some numbers, such as "0.5", "1.0" and "BLQ"."""
    if name in records.levels or records.origin(name).is_category(name):
        return None  # the user said that they are classes
    here = _values(records, name)
    if not any(_reads_as_number(x.replace(",", ".")) for x in here):
        return None
    return f"{records.label(name)} is used as classes ({first_ten(here)})."


def _values(records: Records, name: str) -> list[str]:
    """The different values of those who are counted, numbers in their order."""
    codes, values = records.codes(name)
    here = [str(values[i]) for i in np.unique(codes[records.kept & (codes >= 0)])]
    numbers = all(_reads_as_number(x.replace(",", ".")) for x in here)
    return sorted(here, key=_number if numbers else natural)


def _is_scale(here: Sequence[str], numbers: Sequence[str]) -> bool:
    """``"0", "1-2", ">2"`` or ``"0", "1", ">=2"``: whole numbers without a gap."""
    if any(RANGE.fullmatch(x.strip()) for x in here):
        return True
    found = [one for x in here if (one := LIMIT.fullmatch(x.strip()))]
    said = [_number(x) for x in (*numbers, *(one[2] for one in found))]
    if not all(x.is_integer() for x in said):
        return False
    low = [_number(x[2]) - (x[1] == "<") for x in found if x[1] in ("<", "<=", "≤")]
    high = [_number(x[2]) + (x[1] == ">") for x in found if x[1] in (">", ">=", "≥")]
    below, above = max(low, default=-math.inf), min(high, default=math.inf)
    between = sorted(x for x in map(_number, numbers) if below < x < above)
    steps = [x for x in (below, *between, above) if math.isfinite(x)]
    return len(steps) > 1 and all(b - a <= 1 for a, b in pairwise(steps))


def _number(text: str) -> float:
    return float(text.replace(",", "."))


def _reads_as_number(text: str) -> bool:
    try:
        return math.isfinite(float(text))
    except ValueError:
        return False


def _some(values: Sequence[str]) -> str:
    rest = [f"{len(values) - 5} more"] * (len(values) > 5)
    return listed([*map(repr, values[:5]), *rest])


__all__ = ["check_text", "is_text", "used_as_classes"]
