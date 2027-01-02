"""The order of the lines, and which of them are frequent enough to print."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any, Protocol

import numpy as np

from ._ask import Ask
from ._data import Codes, Mask
from ._errors import InputError, nearest
from ._groups import SINGLE, many, natural
from ._package_words import ALPHABET, EVENTS, FREQUENCY, SORT_WORDS, read_word

Least = tuple[float, bool]
"""``at_least=``: the limit, and whether it is a percent."""


class Counted(Protocol):
    """A line that can be put in order."""

    @property
    def label(self) -> str: ...
    @property
    def rows(self) -> Mask | Codes:
        """Its rows of the data."""

    @property
    def n(self) -> Mapping[str, float]:
        """The subjects of each group."""

    @property
    def events(self) -> Mapping[str, float]: ...


def single_groups(ask: Ask) -> list[str]:
    """The groups of the data, without the one that ``total=`` adds."""
    return [g.key for g in ask.groups if g.kind == SINGLE] or [
        g.key for g in ask.groups
    ]


class _Down:
    """A value that stands where its opposite would stand, also a text."""

    __slots__ = ("value",)

    def __init__(self, value: Any) -> None:
        self.value = value

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _Down) and bool(self.value == other.value)

    def __lt__(self, other: _Down) -> bool:
        return bool(other.value < self.value)

    __hash__ = None  # type: ignore[assignment]


def turned(value: Any, up: bool) -> Any:
    """``value`` for a sort with the smallest first, or with the largest first."""
    return value if up else _Down(value)


def check_sort(ask: Ask, columns: Iterable[str]) -> None:
    """A dictionary in ``sort=`` or ``ascending=`` names variables of the table."""
    sort, ascending, names = ask.options["sort"], ask.options["ascending"], [*columns]
    for word, said in {"sort": sort, "ascending": ascending}.items():
        for one in said if isinstance(said, Mapping) else ():
            if one not in names:
                raise InputError(
                    f"{word}=: {one!r} is not one of the variables of the table. "
                    + nearest(one, names, "They are")
                )
    if isinstance(sort, Mapping) and not isinstance(ascending, Mapping | None):
        raise InputError(
            "ascending=: sort= has a rule for each variable, so write the variable "
            f"here too: ascending={{{next(iter(sort), names[0])!r}: True}}."
        )


def directions(said: Any, rules: int) -> list[bool | None]:
    """``ascending=`` for each rule of ``sort=``. None: the usual direction."""
    if said is None:
        return [None] * rules
    each = [*said] if isinstance(said, list | tuple) else [said]
    if not all(isinstance(one, bool | np.bool_) for one in each):
        raise InputError(f"ascending=: write True or False, not {said!r}.")
    if len(each) != rules:
        example = [i % 2 == 0 for i in range(rules)]
        raise InputError(
            f"ascending=: sort= has {many(rules, 'rule')}, so write one value for "
            f"each: ascending={example if rules > 1 else True}."
        )
    return [bool(one) for one in each]


def not_a_direction(word: str) -> None:
    """``sort="descending"`` says a direction, but not what to sort."""
    if word in ("ascending", "descending", "asc", "desc"):
        raise InputError(
            "sort=: write the direction on its own: "
            f"ascending={word.startswith('asc')}."
        )


def words_of(ask: Ask, name: str) -> list[tuple[str, bool | None]]:
    """What ``sort=`` and ``ascending=`` say for this variable."""
    sort, ascending = ask.options["sort"], ask.options["ascending"]
    if isinstance(ascending, Mapping):
        ascending = ascending.get(name)
    if isinstance(sort, Mapping):
        sort = sort.get(name)
    said = [FREQUENCY] if sort is None else sort
    said = [*said] if isinstance(said, list | tuple) and said else [said]
    groups = {g.key for g in ask.groups} | {g.names[-1] for g in ask.groups}
    columns = {*ask.data.names}
    words: list[str] = [
        read_word(w, SORT_WORDS, lambda w: w in groups | columns, "sort=:")
        for w in said
    ]
    known = [*map(str, SORT_WORDS), *sorted(groups)]
    for one in words:
        if one not in known and one not in ask.data.names:
            not_a_direction(one)
            raise InputError(
                f"sort=: {one!r} is not known. Write a group, {FREQUENCY}, "
                f"{EVENTS}, {ALPHABET}, or a variable with numbers. "
                + nearest(one, known, "Known are")
            )
    return list(zip(words, directions(ascending, len(words)), strict=True))


def weight(ask: Ask, line: Counted, word: str, up: bool | None = None) -> Any:
    """The smallest one stands first. ``up``: False turns it round.

    None: numbers of subjects and events with the largest first, all others with the
    smallest first. A line without a value stands last in both directions.
    """
    if word == str(ALPHABET):
        return False, turned(natural(line.label), up is not False)
    size = None
    if word == str(FREQUENCY):
        size = sum(line.n[k] for k in single_groups(ask))
    elif word == str(EVENTS):
        size = sum(line.events[k] for k in single_groups(ask))
    else:
        for g in ask.groups:
            if word in (g.key, g.names[-1]):
                size = line.n[g.key]
                break
    if size is not None:
        return False, turned(size, up is True)
    # The smallest one of its rows, so the order of the data does not matter
    known = [
        natural(one) if isinstance(one, str) else one
        for one in {*np.asarray(ask.data.values(word), object)[line.rows]}
        if one is not None and one == one
    ]
    if not known:
        return True, 0
    return False, turned(min(known), up is not False)


def least_of(value: Any) -> Least | None:
    """``"5%"`` or ``10``."""
    if value is None:
        return None
    if isinstance(value, str) and (
        found := re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*%\s*", value)
    ):
        return float(found[1]), True
    if isinstance(value, int) and not isinstance(value, bool):
        return float(value), False
    raise InputError(f'at_least=: write "5%" or a number of subjects, not {value!r}.')


def frequent(
    ask: Ask, n: Mapping[str, float], out_of: Callable[[str], float], least: Least
) -> bool:
    """Does one group reach the limit?"""
    limit, percent = least
    for key in single_groups(ask):
        whole = out_of(key) if percent else 0
        if percent and whole and 100 * n[key] >= limit * whole - 1e-9:
            return True
        if not percent and n[key] >= limit:
            return True
    return False


def least_text(value: Any) -> str:
    """``"5%"``, ``"10 subjects"``."""
    return value.strip() if isinstance(value, str) else many(value, "subject")


def least_note(ask: Ask, terms: str | None) -> str:
    """What ``at_least=`` left out.

    ``terms`` is the variable that the limit looks at, if there are classes above it.
    """
    least = ask.options["at_least"]
    if least is None:
        return ""
    where = " in any group" if ask.people.by else ""
    rows = "Rows" if terms is None else f"{terms}: rows"
    return f"{rows} with at least {least_text(least)}{where} are shown."
