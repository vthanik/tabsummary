"""``">3*ANRHI"``: a limit that stands in another variable of the same data."""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from ._errors import InputError, nearest

NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
"""How a number is written."""
_SIGN = r"(>=|<=|>|<)"
_MULTIPLE = re.compile(rf"\s*{_SIGN}\s*({NUMBER})\s*\*\s*([^,]+?)\s*")
_NUMBER = re.compile(rf"\s*{_SIGN}\s*({NUMBER})\s*")
_OTHER = re.compile(rf"\s*(!=|{_SIGN[1:-1]}|)\s*(?:({NUMBER})\s*\*\s*)?([^,*]+?)"
                    rf"(?:\s*\*\s*({NUMBER}))?\s*")  # fmt: skip


@dataclass(frozen=True)
class Limit:
    """A part of a condition: a number, or a number times a variable."""

    sign: str
    times: float
    column: str | None = None

    def holds(self, x: NDArray[Any], own: NDArray[Any] | None) -> NDArray[np.bool_]:
        """``own``: the variable. 3.3 is not above 3 * 1.1, or 3.3000000000000003."""
        limit = self.times if own is None else self.times * own
        same = (x == limit) if own is None else np.isclose(x, limit, 1e-9, 0)
        above = x > limit if self.sign[0] == ">" else x < limit
        out: NDArray[np.bool_] = above & ~same
        return out | same if self.sign[-1] == "=" else out


def limits_in(
    want: Any, names: Collection[str], name: str, word: str, text: bool = False
) -> list[Limit]:
    """The parts of ``">1*ANRHI, <=3*ANRHI"``. Empty without a variable in it.

    ``text``: the variable holds texts, and ``"3*ANRHI"`` is perhaps one of them.
    """
    if not isinstance(want, str):
        return []
    parts = [(part, _MULTIPLE.fullmatch(part)) for part in want.split(",")]
    if not any(found for _, found in parts):
        if not text:
            _check_form(want, names, name, word)
        return []
    if own := next((x for x in names if "," in x and x in want), None):
        raise InputError(
            f"{word}: {own!r} has a comma in its name, and a comma stands between two "
            "limits. Rename this variable, then it can be a limit."
        )
    out = []
    for part, found in parts:
        number = _NUMBER.fullmatch(part)
        if found is None and number is None:
            raise InputError(
                f"{word}: {part.strip()!r} in {want!r} is no limit. Write for example "
                f'{name}: ">1*{names_of(parts)[0]}, <100".'
            )
        if found is not None:
            _check_column(found[3], names, name, want, word)
            out.append(Limit(found[1], float(found[2]), found[3]))
        elif number is not None:
            out.append(Limit(number[1], float(number[2])))
    return out


def names_of(parts: Any) -> list[str]:
    return [found[3] for _, found in parts if found]


def is_multiple(want: Any) -> bool:
    """Does a variable stand in the condition?"""
    return isinstance(want, str) and any(
        map(_MULTIPLE.fullmatch, want.split(","))
    )  # fmt: skip


def multiple_in_words(part: str) -> tuple[str, str] | None:
    """The sign, and ``3 x ANRHI``."""
    found = _MULTIPLE.fullmatch(part)
    return (found[1], f"{found[2]} x {found[3]}") if found else None


def _check_column(
    column: str, names: Collection[str], name: str, want: str, word: str
) -> None:
    if column not in names:
        raise InputError(
            f"{word}: {want!r} needs the limit in the same data frame as {name}, and "
            f"there is no variable {column!r}. "
            + nearest(column, names, "The variables are")
        )


def _check_form(want: str, names: Collection[str], name: str, word: str) -> None:
    """``">ANRHI"`` and ``">ANRHI*3"`` are no values, and have one right form."""
    found = _OTHER.fullmatch(want)
    if found is None or found[3] not in names:
        return
    sign, before, column, after = found.groups()
    if sign in ("", "!=") and not before and not after:
        return  # "Y" and "!=Y" may be a value, also if a column has this name
    times = before or after or "1"
    sign = ">=" if sign in ("", "!=") else sign
    raise InputError(
        f"{word}: {want!r} for {name} is no condition. A limit from a variable is a "
        f'number times this variable: write "{sign}{times}*{column}".'
    )
