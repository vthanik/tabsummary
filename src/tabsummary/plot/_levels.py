"""The order of the levels of a variable, and their colors.

The same value has the same color in each figure that asks here. Severity and amounts
go from light to dark.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from .._ask import Ask
from .._data import Codes, Data, _number, text_of
from .._errors import InputError
from .._groups import Level, levels_of, many, natural
from . import _read
from ._colors import POINTS, RESPONSES, UNKNOWN, Style, styles

SEVERITY = {
    "none": "#F4F1EA", "mild": "#FBE0B5", "moderate": "#EFA25A", "severe": "#C8442B",
    "life threatening": "#7E1D16", "fatal": "#2E0B0B",
}  # fmt: skip
"""How bad an adverse event is, in order. ``Grade 0`` to ``Grade 5`` are the same."""


def severity(name: str) -> int | None:
    """The place of ``Moderate`` or ``Grade 2`` in the order of severity."""
    text = " ".join(name.casefold().replace("-", " ").split())
    if text in SEVERITY:
        return [*SEVERITY].index(text)
    found = re.fullmatch(r"grade ([0-5])", text)
    return int(found[1]) if found else None


ROMAN = re.compile(r"(\w+ )?(I{1,3}|IV|V)[A-D]?")
"""``Stage IIIA``. Up to V, the alphabet has the same order."""


def in_order(asked: Ask, table: Data, name: str) -> list[Level]:
    """As `_read.values_in_order`, and mild before moderate before severe."""
    levels = _read.values_in_order(asked, table, name)
    if name not in asked.levels and all(severity(v.label) is not None for v in levels):
        levels.sort(key=lambda v: severity(v.label) or 0)
    return levels


def known_order(table: Data, name: str) -> list[Any] | None:
    """The values, if everybody reads them in one order. ``None``: nobody knows it.

    CR stands before PR, mild before severe, ``Week 8`` before ``Week 12``, and stage
    III before IV.
    """
    if table.is_yes_no(name):
        return None
    if (declared := table.declared(name)) is not None:
        return [v for v in declared if v is not None]
    values = [v for v in table.codes(name)[1] if v is not None]
    texts = [text_of(v) for v in values]
    if {*texts} <= {*RESPONSES}:
        return sorted(values, key=lambda v: [*RESPONSES].index(text_of(v)))
    if all(severity(t) is not None for t in texts):
        return sorted(values, key=lambda v: severity(text_of(v)) or 0)
    if all(re.search(r"\d", t) for t in texts):
        return sorted(values, key=natural)
    if all(ROMAN.fullmatch(t) for t in texts):
        return sorted(values, key=text_of)
    return None


def in_known_order(names: Sequence[str]) -> bool:
    """Are these responses or grades of severity, with colors that everybody knows?"""
    real = {*names} - {"Not recorded", "Missing"}
    return bool(real) and (
        real <= {*RESPONSES} or all(severity(n) is not None for n in real)
    )


# ---- the highest level of a subject


def ranks(asked: Ask, name: str) -> Codes:
    """The place of each row in the order of ``stack=``, from 0. -1 without a value."""
    codes, values = asked.data.codes(name)
    order = _rising(asked, name, values)
    if left := [v for v in values if v not in order]:
        _check_order_known(asked, name, order, left)
    place = {v: i for i, v in enumerate([*order, *left])}
    out: Codes = np.array([*(place[v] for v in values), -1])[codes]
    return out


def _rising(asked: Ask, name: str, values: list[Any]) -> list[Any]:
    """The values from the lowest to the highest.

    Those that ``levels=`` does not name are in it too, if the data know their place:
    grade 4 is not grade 2 because 4 is not shown.
    """
    data, said = asked.data, asked.levels.get(name)
    numbers = all(isinstance(v, int | float) for v in values)
    # Below and above 0: is -3 or 2 the worst one?
    both = numbers and any(v < 0 for v in values) and any(v > 0 for v in values)
    if numbers and not both:
        return sorted(values)
    has_order = data.declared(name) is not None
    has_order = has_order or data.partner(name, strict=True) is not None
    if said is None:
        if both:
            raise InputError(
                f"stack=: {name} has values below and above 0, so it is not clear "
                "which one is the highest. Write the order from the lowest to the "
                f'highest: levels={{{name!r}: {{"Up to 30": "<=30", "Above 30": '
                '">30"}}.'
            )
        if not has_order and any(_number(v) is None for v in values):
            listed = [repr(text_of(v)) for v in sorted(values, key=natural)]
            more = ", ..." if len(listed) > 12 else ""
            raise InputError(
                f"stack=: the order of {name} is not known, because it is text. It "
                f"holds {', '.join(listed[:12])}{more}. Write all of them in "
                f"levels={{{name!r}: [...]}}, the lowest first."
            )
        return _by_class(values, levels_of(data, name))
    levels = levels_of(data, name, asked.levels)
    out = _by_class(values, levels)
    if both and not _are_limits(name, said, levels):
        return out
    if all(_number(v) is not None for v in out):
        known = [v for v in values if _number(v) is not None]
        return sorted(known, key=lambda v: _number(v) or 0.0)
    if has_order:
        every = _by_class(values, levels_of(data, name))
        if [v for v in every if v in out] == out:
            return every
    return out


def _by_class(values: list[Any], levels: Sequence[Level]) -> list[Any]:
    """The values, class after class.

    One that is in several classes belongs to the narrowest: 3 to "Grade 3" and not to
    "Any grade".
    """
    found: dict[int, tuple[int, int]] = {}
    for k, one in enumerate(levels):
        own = np.flatnonzero(one.hits[:-1])
        for i in own:
            found[int(i)] = min(found.get(int(i), (len(own), k)), (len(own), k))
    return [values[i] for i in sorted(found, key=lambda i: (found[i][1], i))]


def _are_limits(name: str, said: Any, levels: Sequence[Level]) -> bool:
    """Is it ``{"Up to 30": "<=30", "Above 30": ">30"}``, the lowest first?"""
    if isinstance(said, str):
        return False
    rules = [*(said.values() if isinstance(said, Mapping) else said)]
    hits = [one.hits for one in levels]
    # A class that holds another one, such as "Any", says nothing about the order
    signs = [
        str(rule).strip()[:1]
        for rule, own in zip(rules, hits, strict=True)
        if not any(x.any() and (x <= own).all() and (x < own).any() for x in hits)
    ]
    if signs and (signs[0], signs[-1]) == (">", "<"):
        raise InputError(
            f"stack=: levels= starts with the highest values of {name}. Write them "
            "from the lowest to the highest."
        )
    return {*signs} <= {"<", ">"}


def _check_order_known(
    asked: Ask, name: str, order: list[Any], left: list[Any]
) -> None:
    """Stop if a text that ``levels=`` does not name could be the highest one.

    Somebody with a mild and an "other" event is not mild at the highest: nobody knows.
    """
    codes, values = asked.data.codes(name)
    inside = np.any([*asked.rows.groups], axis=0) & (asked.rows.subject >= 0)

    def who(some: list[Any]) -> set[int]:
        hit = np.array([v in some for v in values] + [False])[codes]
        return {*asked.rows.subject[hit & inside].tolist()}

    if not (both := who(left) & who(order)):
        return
    names = [text_of(v) for v in left]
    rules = [f"!={text}" for text in names]
    raise InputError(
        f"stack=: {name} also holds {', '.join(map(repr, names[:5]))}. levels= does "
        "not say where in the order, so the highest value of "
        f"{many(len(both), 'subject')} is not known. Name all values in levels=, the "
        "lowest first. To leave these rows out, write "
        f"where={{{name!r}: {rules[0] if len(rules) == 1 else rules[:5]!r}}}."
    )


# ---- colors


def kind_of(split: _read.Split) -> str:
    """Which family of colors these levels get."""
    names = split.levels
    if names and set(names) <= set(RESPONSES):
        return "response"
    if names and all(severity(n) is not None for n in names):
        return "severity"
    return "amount" if split.number else "name"


def styles_of(kind: str, names: Sequence[str]) -> dict[str, Style]:
    """The colors of a family of levels."""
    if kind == "severity":
        out = {}
        for name in names:
            place = severity(name) or 0
            color = [*SEVERITY.values()][place]
            out[name] = Style(color, color, POINTS[place])
        return out
    return styles(names, number=kind == "amount")


def part_styles(levels: list[str], ordered: bool = False) -> dict[str, Style]:
    """Colors of the parts.

    From light to dark, if they have an order. Severity has the same colors as in the
    other figures.
    """
    known = [n for n in levels if n != "Missing"]
    look = styles(known, number=ordered)
    if ordered and known and all(severity(n) is not None for n in known):
        look = styles_of("severity", known)
    if "Missing" in levels:
        look["Missing"] = Style(UNKNOWN, UNKNOWN, "circle")
    return look
