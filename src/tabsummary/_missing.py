"""``na_values={"AGE": [999]}``: values that stand for "no value".

They become empty before anything else reads the data. The variable is always named,
because -9 can be a real change in another one.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import fields, is_dataclass
from typing import Any

import narwhals.stable.v2 as nw
import numpy as np

from ._data import Data, Mask, as_code, as_list, limits_of, plain, same_value, text_of
from ._errors import InputError, warn
from ._patterns import fitting, is_pattern, nothing, spread

Codes = Mapping[str, Any]
Count = tuple[str, int, str]
"""The label of a variable, the number of values, and the codes."""
WORD = "na_values="


def check_codes(said: Any) -> None:
    """A dictionary of values, by variable."""
    if said is None:
        return
    if not isinstance(said, Mapping):
        raise InputError(
            f'{WORD}: name the variable, {WORD}{{"age": {as_list(said)!r}}}. The '
            "same number can be a real value in another variable."
        )
    for name, codes in said.items():
        if isinstance(codes, Mapping) or not as_list(codes):
            raise InputError(
                f"{WORD}: write the values that stand for a missing one, "
                f'{WORD}{{"{name}": [999]}}, not {codes!r}.'
            )
        for code in as_list(codes):
            if plain(code) is None:
                raise InputError(
                    f"{WORD}: {code!r} is a missing value already. Leave it out of the "
                    f"list for {name}."
                )


def check_not_of_subjects(said: Codes | None, people: Data) -> None:
    """A variable of the subjects is cleaned once, for all tables and figures."""
    for name in _by_name(said, people):
        if name in people.names:
            raise InputError(
                f"{WORD}: {name} is a variable of the subject data. Write it there, "
                "for all tables and figures: "
                f'ts.subject_data(..., {WORD}{{"{name}": ...}}).'
            )


def without_codes(data: Data, *said: Codes | None) -> Data:
    """The data with empty cells in place of these values. The user's frame stays."""
    for one in said:
        for name, codes in _by_name(one, data).items():
            if name in data.names:
                data = _without(data, name, as_list(codes))
    return data


def _by_name(said: Codes | None, data: Data) -> dict[str, Any]:
    """The values of each variable. Their order says nothing."""
    return spread(said or {}, data.names, WORD, lambda x: {*map(text_of, as_list(x))})


def _without(data: Data, name: str, codes: Sequence[Any]) -> Data:
    at, values = data.codes(name, WORD)
    known, place = data.emptied.get(name, ([], np.full(data.count, -1)))
    known, place = [*known], place.copy()
    for code in map(plain, codes):
        same = np.array([*(same_value(v, code) for v in values), False])
        if data.in_full(name, code) != code:  # all of a day, as in where=
            same |= data._hits(name, code, values, WORD, quiet=True)
        if not same.any() and isinstance(code, str) and _is_rule(code):
            raise InputError(
                f"{WORD}: {code!r} for {name} is a condition. Write each value that "
                f'stands for a missing one, {WORD}{{"{name}": [998, 999]}}.'
            )
        place[same[at]] = len(known)
        known.append(code)
    gone = (place >= 0) & (at >= 0)
    out = Data(_emptied(data, name, gone) if gone.any() else data, data.labels)
    out.emptied = {**data.emptied, name: (known, place)}
    return out


def _is_rule(text: str) -> bool:
    return limits_of(text) is not None or text.lstrip().startswith("!=")


def _emptied(data: Data, name: str, gone: Mask) -> Any:
    """The frame of the user's library. A category that is a code goes too."""
    own = data.native
    if data.is_pandas:
        new = own[name].where(~gone)
        if hasattr(new, "cat"):
            new = new.cat.remove_categories([*{*own[name][gone]}])
        return own.assign(**{name: new})
    column, kind = nw.col(name), data.frame[name].dtype
    backend = nw.get_native_namespace(data.frame)
    left = nw.new_series("left", (~gone).tolist(), nw.Boolean, backend=backend)
    new = nw.when(left).then(
        column.cast(nw.String) if isinstance(kind, nw.Enum) else column
    )
    if isinstance(kind, nw.Enum):
        codes, values = data.codes(name)
        lost = {values[i] for i in {*codes[gone].tolist()}}
        new = new.cast(nw.Enum([c for c in kind.categories if c not in lost]))
    return data.frame.with_columns(new.alias(name)).to_native()


# ---- what the user must know


def check_found(said: Codes | None, tables: Sequence[Data]) -> None:
    """Each variable must exist, and a value that nobody has is perhaps a mistake."""
    names = [*dict.fromkeys(name for data in tables for name in data.names)]
    for key, codes in (said or {}).items():
        own = fitting(key, names) if is_pattern(key, names) else [key]
        if not own:
            raise InputError(f"{WORD}: {nothing(key)}")
        for name in own:
            if name not in names:
                tables[0].need(name, WORD)
        found = [data.emptied[n] for data in tables for n in own if n in data.emptied]
        held = [known[i] for known, at in found for i in {*at[at >= 0].tolist()}]
        for code in map(plain, as_list(codes)):
            if not any(same_value(one, code) for one in held):
                warn(f"{WORD}: {key} never holds {as_code(code)}, so nothing changes.")


def count_codes(data: Data, name: str) -> Count | None:
    """The same for the rows of ``where=``.

    A condition on the variable itself leaves out each of its codes, so it does not act.
    """
    data, rules = data.before or (data, {})
    rows = data.where({k: v for k, v in rules.items() if k != name})
    return count_in(data, name, rows, data.label(name))


def count_in(data: Data, name: str, rows: Mask, label: str) -> Count | None:
    """How many values of a variable count as missing in these rows, and which."""
    if name not in data.emptied:
        return None
    known, at = data.emptied[name]
    at = at[rows]
    here = [text_of(known[i]) for i in np.unique(at[at >= 0])]
    return (label, int((at >= 0).sum()), ", ".join(here)) if here else None


def note_of_codes(counts: Iterable[Count | None]) -> str | None:
    said = [*dict.fromkeys(one for one in counts if one)]
    if not said:
        return None
    if len(said) == 1:
        label, count, codes = said[0]
        many = "value counts" if count == 1 else "values count"
        return f"{label}: {count} {many} as missing ({codes})."
    each = first_ten([f"{count} of {label} ({codes})" for label, count, codes in said])
    return f"Values that count as missing: {each}."


EVERY_COLUMN = {"forest": "estimate", "missing": "columns"}
"""Figures that choose their variables themselves if the call leaves out this word."""


def columns_used(name: str, table: Data, words: Codes | None, *more: Any) -> list[str]:
    """The cleaned variables that a figure reads. Only these need a note."""
    if name in EVERY_COLUMN and (words or {}).get(EVERY_COLUMN[name]) is None:
        return [*table.emptied]
    return mentioned(table.emptied, words, *more)


def note_on_codes(*tables: Data) -> list[str]:
    """The note of a figure. A variable of two tables counts in the first."""
    of = {name: one for one in reversed(tables) for name in one.emptied}
    note = note_of_codes(count_codes(one, name) for name, one in of.items())
    return [note] if note else []


def first_ten(variables: Sequence[str]) -> str:
    """A note on many variables must not fill the page."""
    more = len(variables) - 10
    end = [f"and {more} more variable{'s' * (more > 1)}"] if more > 0 else []
    return ", ".join([*variables[:10], *end])


def mentioned(names: Iterable[str], *said: Any) -> list[str]:
    """Which of these variables do the words of a table name, at any place?"""
    found: set[str] = set()
    todo, seen = [*said], set()
    while todo:
        one = todo.pop()
        if isinstance(one, str):
            found.add(one)
        elif id(one) in seen:
            continue
        elif isinstance(one, Mapping):
            todo += [*one.keys(), *one.values()]
        elif isinstance(one, list | tuple | set | frozenset):
            todo += one
        elif is_dataclass(one) and not isinstance(one, type):
            todo += [getattr(one, field.name) for field in fields(one)]
        seen.add(id(one))
    return [name for name in names if name in found]
