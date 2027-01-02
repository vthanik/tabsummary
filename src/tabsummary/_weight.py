"""``weight="count"``: data that are counted already, one row for so many subjects.

Each row is repeated, so every step calculates as if each subject had a row.
"""

from __future__ import annotations

from collections.abc import Collection
from json import dumps
from typing import Any

import narwhals.stable.v2 as nw
import numpy as np

from ._data import Codes, Data, Mask, as_code, limits_of, text_of
from ._errors import InputError
from ._groups import levels_of, many

WORD = "weight="
MOST = 5_000_000
"""Persons that need about 1 GB of memory."""


class Seen(list[Any]):
    """All values of a variable, also those with a count of 0. It is no order."""


def repeated(data: Data, name: str) -> tuple[Data, dict[str, Seen]]:
    """The rows, and the values of the variables that only rows with 0 have."""
    often = _counts(data, data.need(name, WORD))
    if (total := int(often.sum())) > MOST:
        raise InputError(
            f"{WORD}: {name} stands for {total:,} persons, and a table calculates with "
            f"at most {MOST:,}, because each of them needs a place in the memory. "
            "Calculate the numbers in your data frame, and print them with "
            "ts.table().add_numbers(...)."
        )
    rows = np.repeat(np.arange(data.count), often)
    frame = nw.maybe_reset_index(data.frame.drop(name)[rows])
    out = Data(frame.to_native(), data.labels)
    out.short = data, rows
    out.emptied = {k: (x, at[rows]) for k, (x, at) in data.emptied.items()}
    levels, gone = {}, {}
    for column in out.names:
        codes, values = data.codes(column)
        known = {*codes[often > 0].tolist()}
        lost = [value for i, value in enumerate(values) if i not in known]
        if not lost:
            continue
        gone[column] = lost
        if not data.is_number(column):
            levels[column] = Seen(
                values[i] for one in levels_of(data, column)
                for i in np.flatnonzero(one.hits[:-1])
            )  # fmt: skip
    note = (
        f"The data are counted already: {many(data.count, 'row')} stand for "
        f"{many(len(rows), 'subject')} ({data.label(name)})."
    )
    out.weighed = name, note, gone
    return out, levels


def note_of(data: Data, used: Collection[str]) -> str | None:
    """``used``: the variables whose values print in the table."""
    if data.weighed is None:
        return None
    _, note, gone = data.weighed
    each = [
        f"{data.label(name)} {', '.join(map(text_of, lost[:3]))}"
        + ", ..." * (len(lost) > 3)
        for name, lost in gone.items() if name in used
    ]  # fmt: skip
    return note + f" Only rows with a count of 0 have {'; '.join(each)}." * bool(each)


def filter_line(data: Data, name: str, want: Any, hits: Mask) -> str:
    """``: data = data[data["sex"] == "F"]``, or nothing if it is not that short."""
    polars = nw.dependencies.is_polars_dataframe(data.native)
    column = "pl.col" if polars else "pc.field"
    one = f'data["{name}"]' if data.is_pandas else f'{column}("{name}")'
    codes, values = data.codes(name)
    found = [values[i] for i in np.unique(codes[hits]) if i >= 0]
    each = [dumps(x, ensure_ascii=False) if isinstance(x, str) else as_code(x)
            for x in found]  # fmt: skip
    rules = None
    if isinstance(want, str) and "*" not in want and data.is_number(name):
        rules = limits_of(want)
    if rules and name not in data.emptied:
        rule = " & ".join(f"({one} {sign} {limit})" for sign, limit in rules)
        rule = rule if len(rules) > 1 else rule[1:-1]
    elif not 0 < len(found) < 9 or (codes[hits] < 0).any() or not all(
        isinstance(x, str | int | float) for x in found
    ):  # fmt: skip
        return ""
    elif len(each) == 1:
        rule = f"{one} == {each[0]}"
    else:
        rule = f"{one}.{'is_in' if polars else 'isin'}([{', '.join(each)}])"
    return f": data = {f'data[{rule}]' if data.is_pandas else f'data.filter({rule})'}"


def _counts(data: Data, name: str) -> Codes:
    """Whole numbers from 0. Anything else is no number of subjects."""
    values = data.values(name)
    empty = sum(one is None for one in values)
    if empty:
        raise InputError(
            f"{WORD}: {name} is empty in {many(empty, 'row')}. Write the number of "
            "subjects, or 0."
        )
    for one in values:
        if isinstance(one, bool) or not isinstance(one, int | float):
            raise InputError(
                f"{WORD}: {name} must hold the number of subjects of each row, but it "
                f"holds {one!r}."
            )
        if one < 0 or one != int(one):
            raise InputError(
                f"{WORD}: {name} holds {one:g}, and a number of subjects is a whole "
                "number from 0. Weights of a survey or of an analysis change the "
                "standard errors too, and this table does not calculate them."
            )
    return np.array(values, np.int64)
