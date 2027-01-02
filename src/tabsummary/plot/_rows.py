"""The order of the rows: what ``sort=``, ``ascending=`` and ``levels=`` say."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

import numpy as np

from .._ask import Ask
from .._data import Data, Floats, text_of
from .._errors import InputError, nearest
from .._groups import many, natural, unnamed
from .._names import in_text
from .._order import directions, turned
from .._package_words import Word, not_a_direction, rule_instead
from . import _levels, _read

Rules = list[tuple[Any, bool | None]]
"""What to sort by, and whether the smallest comes first. None: the usual direction."""


def rules(
    sort: Any, ascending: Any, usual: Word | str, known: Sequence[str] = ()
) -> Rules:
    """The order with ``ascending=``. ``usual``: the rule if the user says none.

    ``known``: the words, for a figure that does not take variables.
    """
    said = [usual] if sort is None else sort
    said = [*said] if isinstance(said, list | tuple) and said else [said]
    for one in said:
        if isinstance(one, Word):
            continue
        if not isinstance(one, str):
            word, what = ("sort", " or ".join(map(repr, known))) if known else (
                "sort_by", 'a variable, sort_by="age", or a list')  # fmt: skip
            wrong = repr(sort) if isinstance(sort, int | list) else type(sort).__name__
            raise InputError(f"{word}=: write {what}, not {wrong}.")
        not_a_direction(one)
        if known and one not in known:
            raise InputError(
                f"sort=: {one!r} is not known. {nearest(one, known, 'Write one of')}"
            )
    return list(zip(said, directions(ascending, len(said)), strict=True))


def ranks(asked: Ask, table: Data, name: str) -> Floats:
    """The place of each row in the order of this variable, ``nan`` without a value.

    A variable with levels has their order, also CR, PR, SD, PD or mild before severe.
    """
    codes, values = table.codes(table.need(name, "sort_by="))
    out = np.full(len(values) + 1, np.nan)  # the last one is for no value
    if name not in asked.levels and (table.is_number(name) or table.is_date(name)):
        order = [i for i, v in enumerate(values) if v is not None and v == v]
        order.sort(key=values.__getitem__)
        out[order] = np.arange(len(order))
    else:
        for i, level in enumerate(_levels.in_order(asked, table, name)):
            out[level.hits] = i
    found: Floats = out[codes]
    return found


def say_last(
    asked: Ask, table: Data, name: str, lost: int, what: str,
    note: Callable[[str], None], head: str = "",
) -> None:  # fmt: skip
    """The note on rows without a value, or with one that ``levels=`` does not name."""
    if not lost:
        return
    label = in_text(table.label(name))
    why = f"with missing {label}"
    if name in asked.levels:
        levels = _levels.in_order(asked, table, name)
        if unnamed(table, name, levels).any():
            why = f"with missing or other values of {label}"
    verb = "stands" if lost == 1 else "stand"
    note(f"{head}{many(lost, what)} {why} {verb} last.")


# ---- one row for each subject


def names_of(asked: Ask) -> list[str]:
    """The id of each subject, or its name in ``levels={"id": {"Ann": "1015"}}``."""
    names = _read.subject_names(asked)
    for name, subject in _own(asked):
        names[subject] = name
    return names


def subjects_in_order(
    asked: Ask, size: Mapping[int, float], sort: Any, ascending: Any,
    note: Callable[[str], None],
) -> list[int]:  # fmt: skip
    """The subjects of ``size``. The largest stands first, if nothing else is said.

    Subjects that are equal in it stand in this usual order too.
    """
    if own := _own(asked):
        is_rule = isinstance(sort[0] if isinstance(sort, list) else sort, Word)
        word = "sort" if is_rule else "sort_by"
        for what, said in {word: sort, "ascending": ascending}.items():
            if said is not None:
                raise InputError(
                    f"{what}=: levels= says the order of the subjects already. Leave "
                    "one of them out."
                )
        out = [s for _, s in own if s in size]
        if lost := len(size) - len(out):
            is_are = "is" if lost == 1 else "are"
            who = _read.people_text(lost)
            note(f"{who} {is_are} not shown: not among those chosen.")
        return out
    if sort is None and directions(ascending, 1)[0]:
        return sorted(size, key=lambda s: (size[s], s))
    usual = sorted(size, key=lambda s: (-size[s], s))
    if sort is None:
        return usual
    said = sort if isinstance(sort, list | tuple) else [sort]
    columns = {*asked.people.table.names, *asked.data.names}
    for one in {*filter(lambda x: isinstance(x, str), said)} - columns:
        if rule := rule_instead(one, (Word.ALPHABETICAL,), "sort"):
            raise InputError(f"sort_by=: there is no variable {one!r}. {rule}")
    found = [
        _places(asked, name, up is not False, size, note)
        for name, up in rules(sort, ascending, "")
    ]
    return sorted(usual, key=lambda s: [places[s] for places in found])


def _own(asked: Ask) -> list[tuple[str, int]]:
    """The names and the subjects that ``levels=`` lists for the variable of the id."""
    id = asked.people.id
    if id is None or id not in asked.levels:
        return []
    said = asked.levels[id]
    if not isinstance(said, Mapping | list | tuple) or not said:
        raise InputError(
            f'levels=: write a list of subjects for {id}: {{{id!r}: ["1015", "1022"]}}.'
        )
    pairs = said.items() if isinstance(said, Mapping) else [(v, v) for v in said]
    at = {name: i for i, name in enumerate(_read.subject_names(asked))}
    everybody = {text_of(v) for v in asked.people.everybody.codes(id)[1]}
    out: dict[int, str] = {}
    for name, value in pairs:
        if isinstance(value, list | tuple | set):
            raise InputError(
                f"levels=: {str(name)!r} stands for several subjects. Each one has its "
                "own place in this figure."
            )
        if text_of(value) not in everybody:
            raise InputError(
                f"levels=: there is no {id} {text_of(value)!r}. "
                + nearest(text_of(value), [*at], "There are")
            )
        if text_of(value) in at:  # where= can leave some out
            out.setdefault(at[text_of(value)], text_of(name))
    return [(name, subject) for subject, name in out.items()]


def _places(
    asked: Ask, name: Word | str, up: bool, shown: Mapping[int, float],
    note: Callable[[str], None],
) -> dict[int, tuple[bool, Any]]:  # fmt: skip
    """The place of each subject. One without a value stands last in both directions."""
    if isinstance(name, Word):
        texts = _read.subject_names(asked)
        return {s: (False, turned(natural(texts[s]), up)) for s in shown}
    table, subject = _read._table_with(asked, name, "sort_by=")
    rank = ranks(asked, table, name)
    out: dict[int, tuple[bool, Any]] = {}
    first: dict[int, int] = {}
    for i in np.flatnonzero((subject >= 0) & ~np.isnan(rank)):
        s = int(subject[i])
        if rank[first.setdefault(s, int(i))] != rank[i]:
            values = table.values(name)
            who, a, b = names_of(asked)[s], values[first[s]], values[i]
            raise InputError(
                f"sort_by=: subject {who} has two values of {name}, {text_of(a)!r} and "
                f"{text_of(b)!r}. Choose the rows with where=, or sort by a variable "
                "with one value for each subject."
            )
        out[s] = False, turned(rank[i], up)
    lost = [s for s in shown if s not in out]
    say_last(asked, table, name, len(lost), "subject", note)
    return out | dict.fromkeys(lost, (True, 0))
