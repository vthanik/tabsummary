"""The order of the lines, and which of them are frequent enough to print."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from numbers import Integral
from typing import Any, Protocol

import numpy as np

from ._ask import Ask
from ._data import Codes, Mask
from ._errors import InputError, nearest
from ._groups import SINGLE, many, natural
from ._package_words import (
    SORT_RULES,
    Word,
    chosen,
    meant,
    not_a_direction,
    rule_instead,
)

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
    """A dictionary for the order or for ``ascending=`` names variables of the table."""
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
            "ascending=: the order is said for each variable, so write the variable "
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
            f"ascending=: the order has {many(rules, 'rule')}, so write one value for "
            f"each: ascending={example if rules > 1 else True}."
        )
    return [bool(one) for one in each]


def sort_of(
    sort: Any, sort_by: Any, allowed: tuple[Word, ...] = SORT_RULES,
    what: str = "a variable",
) -> Any:  # fmt: skip
    """``sort=`` and ``sort_by=`` of a figure together: rules, and names of the data."""
    for said in sort.values() if isinstance(sort, Mapping) else [sort]:
        for one in said if isinstance(said, list | tuple) else [said]:
            not_a_direction(one)
    return chosen(sort, sort_by, allowed, "sort", what)


def _rule_in_a_list(one: object, name: str, said: Sequence[Any]) -> str:
    """``sort_by=["A", "alphabetical"]``: the variable itself does the same.

    The other rules count subjects, and a group and such a rule do not go together.
    """
    rule = meant(one, SORT_RULES)
    if len(said) < 2 or rule is None:
        return ""
    if rule is not Word.ALPHABETICAL:
        return (
            f"{rule} is a rule and goes into sort=, and names and rules do not go "
            f"together. Write only one of them: sort={rule}, or "
            f"sort_by={[x for x in said if x is not one]}."
        )
    right = [name if x is one else x for x in said]
    return f"For the order of the alphabet write the variable itself: sort_by={right}."


def words_of(ask: Ask, name: str) -> list[tuple[Word | str, bool | None]]:
    """What ``sort=`` and ``ascending=`` say for this variable."""
    sort, ascending = ask.options["sort"], ask.options["ascending"]
    if isinstance(ascending, Mapping):
        ascending = ascending.get(name)
    if isinstance(sort, Mapping):
        sort = sort.get(name)
    said = [Word.FREQUENCY] if sort is None else sort
    said = [*said] if isinstance(said, list | tuple) and said else [said]
    groups = {g.key for g in ask.groups} | {g.names[-1] for g in ask.groups}
    for one in said:
        if isinstance(one, Word) or one in groups or one in ask.data.names:
            continue
        not_a_direction(one)
        raise InputError(
            f"sort_by=: {one!r} is no group and no variable. "
            + (
                _rule_in_a_list(one, name, said)
                or rule_instead(one, SORT_RULES, "sort")
                or nearest(one, sorted(groups), "The groups are")
            )
        )
    return list(zip(said, directions(ascending, len(said)), strict=True))


def weight(ask: Ask, line: Counted, word: Word | str, up: bool | None = None) -> Any:
    """The smallest one stands first. ``up``: False turns it round.

    None: numbers of subjects and events with the largest first, all others with the
    smallest first. A line without a value stands last in both directions.
    """
    if word is Word.ALPHABETICAL:
        return False, turned(natural(line.label), up is not False)
    size = None
    if word is Word.FREQUENCY:
        size = sum(line.n[k] for k in single_groups(ask))
    elif word is Word.EVENTS:
        size = sum(line.events[k] for k in single_groups(ask))
    else:
        for g in ask.groups:
            if word in (g.key, g.names[-1]):
                size = line.n[g.key]
                break
    if size is not None:
        return False, turned(size, up is True)
    assert isinstance(word, str)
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
    ask: Ask, n: Mapping[str, float], denominator: Callable[[str], float], least: Least
) -> bool:
    """Does one group reach the limit?"""
    limit, percent = least
    for key in single_groups(ask):
        whole = denominator(key) if percent else 0
        if percent and whole and 100 * n[key] >= limit * whole - 1e-9:
            return True
        if not percent and n[key] >= limit:
            return True
    return False


def check_top(step: str, top: Any) -> None:
    """Stop if ``top=`` is no number of rows."""
    if top is None:
        return
    if isinstance(top, bool) or not isinstance(top, Integral) or top < 1:
        raise InputError(
            f"{step}(): top= is how many values are shown, not {top!r}. Write "
            'top=5, or at_least="5%" for a limit in percent.'
        )


def last_of(often: Iterable[int], top: int) -> int:
    """How frequent the last of the ``top`` rows is. A row that nobody has is none."""
    return max(sorted(often, reverse=True)[top - 1], 1)


def top_notes(
    term: str, top: int, outer: str | None, more: bool, panel: str | None = None
) -> list[str]:
    """What ``top=`` left out. ``more``: are there more, as frequent as the last?

    ``panel``: what is frequent in one panel has its percent in all of them.
    """
    which, are = (f"{top} most frequent values", "are")
    if top == 1:
        which, are = "most frequent one", "is"
    each = f" in each {outer}" if outer else ""
    notes = [f"{term}: only the {which} {are} shown{each}."]
    if panel:
        which += f"{each} of each {panel}"
        notes = [f"{term}: the {which} {are} shown in every {panel}."]
    if more:
        notes.append(f"{term}: values as frequent as the last are shown too.")
    return notes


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
