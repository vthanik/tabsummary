"""``.add_all()``: which variables of the data become rows, and how."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from json import dumps
from typing import Any

import numpy as np

from ._cells import Records
from ._errors import InputError

STEP = "add_all()"
COUNTED, SUMMARIZED = "categorical", "continuous"
"""The two kinds of variables, which are also the words of the step."""
MOST_TEXTS = 20
"""A variable with more different texts holds names, and is not counted."""
MOST_NUMBERS = 100
"""Whole numbers that all differ among more subjects than this are their numbers."""


def choose(
    records: Records, names: Sequence[str], lists: Mapping[str, Sequence[str] | None],
    taken: Mapping[str, str], aside: Collection[str],
) -> tuple[dict[str, str], dict[str, tuple[str, str]]]:  # fmt: skip
    """The kind of each variable that prints, and why others do not.

    ``names``: the variables that the user wrote, or none for all. ``lists``:
    ``categorical=`` and ``continuous=``. ``taken``: variables with another place, and
    which. ``aside``: variables that print only if the user names them.
    """
    said = _said(records, names, lists)
    for name in (*names, *said):
        if name in taken:
            raise InputError(
                f"{STEP}: {name} {taken[name]}, so it cannot stand in the rows too. "
                "Leave it out here."
            )
    every = [x for x in records.table.names if x not in taken]
    out: dict[str, str] = {}
    left: dict[str, tuple[str, str]] = {}
    for name in names or [x for x in every if x in said or x not in aside]:
        kind, why = (said[name], "") if name in said else _kind(records, name)
        listed = lists[kind]
        if name in said or (listed is None and (names or not why)):
            out[name] = kind
        elif listed is None:
            left[name] = kind, why
        elif names:
            raise InputError(
                f"{STEP}: {name} is {kind}, and {kind}= does not name it. Write "
                f"{kind}={_list([*listed, name])}, or leave {name} out."
            )
        elif listed and lists[SUMMARIZED] is None and records.table.is_number(name):
            left[name] = kind, "not in categorical="
    return out, left


def _said(
    records: Records, names: Sequence[str], lists: Mapping[str, Sequence[str] | None]
) -> dict[str, str]:
    """The kind of each variable that the user names in one of the two lists."""
    table = records.table
    counted, summarized = ([*(lists[x] or ())] for x in (COUNTED, SUMMARIZED))
    if both := [name for name in counted if name in summarized]:
        if table.is_number(both[0]):
            counted = [name for name in counted if name not in both]
        else:
            summarized = [name for name in summarized if name not in both]
        raise InputError(
            f"{STEP}: {both[0]} stands in categorical= and in continuous=. Write "
            f"categorical={_list(counted)}, continuous={_list(summarized)}."
        )
    for name in summarized:
        if table.is_number(name) or table.is_date(name) or not table.codes(name)[1]:
            continue
        rest = [one for one in summarized if one != name]
        raise InputError(
            f"{STEP}: {name} in continuous= holds {table.codes(name)[1][0]!r}, which "
            f"is no number. Write categorical={_list([*counted, name])}"
            f"{f', continuous={_list(rest)}' if rest else ''}."
        )
    said = {**dict.fromkeys(counted, COUNTED), **dict.fromkeys(summarized, SUMMARIZED)}
    if names and (more := [name for name in said if name not in names]):
        raise InputError(
            f"{STEP}: {more[0]} stands in {said[more[0]]}=, and not among the "
            f"variables to print. Write .add_all({_list([*names, *more])[1:-1]}, ...)."
        )
    return said


def _kind(records: Records, name: str) -> tuple[str, str]:
    """Is it counted or summarized, and why does it not print by itself?"""
    table = records.table
    codes, values = table.codes(name)
    here = codes[records.people.subject >= 0]
    here = here[here >= 0]
    found = len(np.unique(here))
    number = table.is_number(name)
    if not found:
        return SUMMARIZED if number else COUNTED, "no values"
    if records.is_listed(name):
        return COUNTED, ""
    if table.is_date(name):
        return SUMMARIZED, "dates"
    differ = found == len(here)
    if number and found > 2:
        whole = all(float(values[i]).is_integer() for i in np.unique(here))
        ids = differ and whole and found > MOST_NUMBERS
        return SUMMARIZED, "a number for each subject" if ids else ""
    many = found > MOST_TEXTS or (differ and found > 2)
    return COUNTED, f"{found} different values" if many else ""


def own_stats(records: Records, stats: Any, shown: Mapping[str, str]) -> dict[str, Any]:
    """The statistics of each variable. Those without any have the usual ones."""
    summarized = [name for name, kind in shown.items() if kind == SUMMARIZED]
    if stats is None:
        return {}
    if not isinstance(stats, Mapping):
        if not summarized:
            numbers = [name for name in shown if records.table.is_number(name)][:1]
            other = f", or summarize a number: continuous={_list(numbers)}"
            raise InputError(
                f"{STEP}: stats= is for numbers that are summarized, and none is "
                f"printed here. Leave stats= out{other if numbers else ''}."
            )
        return dict.fromkeys(summarized, stats)
    names = {records.label(name): name for name in shown} | {x: x for x in shown}
    for key in stats:
        if key not in names:
            first = summarized[:1]  # a count has no mean to show
            example = f' Write stats={{"{first[0]}": "mean (sd)"}}.' if first else ""
            raise InputError(
                f"{STEP}: stats= names {key!r}, and no variable with this name is "
                f"printed here. The variables are {', '.join(map(repr, shown))}."
                + example
            )
    return {names[key]: one for key, one in stats.items()}


def told(left: Mapping[str, tuple[str, str]]) -> str:
    """The warning about the variables that do not print."""
    each = ", ".join(f"{name} ({why})" for name, (_, why) in left.items())
    name, (kind, why) = next(iter(left.items()))
    line = f'.add_summary("{name}")'
    if kind == COUNTED:
        line = f'.add_count("{name}"{", top=10" if "different" in why else ""})'
    return f"{STEP} leaves out {each}. To print one of them, add a step: {line}."


def _list(names: Iterable[str]) -> str:
    return dumps([*names], ensure_ascii=False)
