"""One call for several variables, for one inside another, or for several rows.

``add_count("SEX", "RACE")`` is ``add_count("SEX").add_count("RACE")``. What stands
inside another variable has a word of its own, ``inside=``: a class and its terms below
each other look almost like the terms within their class.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import permutations
from typing import Any

import numpy as np

from ._cells import Records
from ._errors import InputError, nearest

Call = tuple[tuple[str, ...], dict[str, Any]]
"""The names and the words of one step."""


def several(
    records: Records, names: tuple[str, ...], outer: Sequence[str], rows: Any,
    words: Mapping[str, Any], step: str,
) -> list[Call]:  # fmt: skip
    """The steps that a call stands for. Empty if it is one step already."""
    if rows is not None:
        return each_row(rows, {**words, "inside": [*names, *outer] or None}, step)
    if outer:
        check_inside(records, names, outer, step)
    if len(names) < 2:
        return []
    check_words(words, step)
    check_separate(records, names, step)
    return [((name,), {**words}) for name in names]


def no_nested_list(names: Sequence[Any], step: str) -> None:
    """``[["A", "B"], "C"]``: brackets do not say what stands inside."""
    for one in names:
        if isinstance(one, list | tuple):
            call = f'{step}("sex", "race")'
            if len(one) > 1 and all(isinstance(name, str) for name in one):
                call = _nested(step, one[:-1], one[-1])
            raise InputError(
                f"{step}(): a list inside the names says nothing. For one variable "
                f"inside another use inside=: {call}. Several names stand below each "
                "other."
            )


def check_inside(
    records: Records, names: Sequence[str], outer: Sequence[str], step: str
) -> None:
    """The word ``inside=`` belongs to one variable, and the outer one stands in it."""
    if len(names) != 1:
        each = ".".join(_nested(step, outer, one) for one in names or ["term"])
        raise InputError(
            f"{step}(): inside= belongs to one variable, and this call has "
            f"{len(names) or 'none'}. Write {each}."
        )
    if names[0] in outer:
        raise InputError(f"{step}(): {names[0]} is listed twice, also in inside=.")
    for name in outer:
        if is_within(records, name, names[0]):
            raise InputError(
                f"{step}(): each {name} belongs to one {names[0]}, so it is the inner "
                f"one. Write {_nested(step, names, name)}."
            )


def check_separate(records: Records, names: Sequence[str], step: str) -> None:
    """Terms below their classes, in two lists, are nearly always a forgotten word."""
    for outer, inner in permutations(names, 2):
        if is_within(records, inner, outer):
            raise InputError(
                f"{step}(): each {inner} belongs to one {outer}. For rows inside the "
                f"other write {_nested(step, [outer], inner)}. For two lists below "
                f'each other write two steps: {step}("{outer}").{step}("{inner}").'
            )


def is_within(records: Records, inner: str, outer: str) -> bool:
    """Does each value of one column belong to one value of the other, as terms do?

    In a small study two columns can look so by chance, and a right program would stop.
    So the values of ``inner`` have to repeat: if the columns had nothing to do with
    each other, this pattern would have a probability below 1 %.
    """
    codes = [records.codes(name)[0] for name in (outer, inner)]
    seen = np.unique(np.stack([records.subject, *codes]), axis=1)[1:]
    classes, terms = seen[:, (seen >= 0).all(axis=0)]
    if not 1 < len(np.unique(classes)) < len(np.unique(terms)):
        return False
    if len(np.unique(np.stack([classes, terms]), axis=1).T) > len(np.unique(terms)):
        return False
    share = np.unique(classes, return_counts=True)[1] / len(classes)
    often = np.unique(terms, return_counts=True)[1]
    return bool(np.prod([(share**n).sum() for n in often]) < 0.01)


def check_words(words: Mapping[str, Any], step: str) -> None:
    """Words that name one heading, or rows of one variable."""
    if words.get("label"):
        raise InputError(
            f"{step}(): label= is the heading of one variable. For several write "
            'them in the table: .table(..., labels={"sex": "Sex", "race": "Race"}).'
        )
    if words.get("at_risk"):
        raise InputError(
            f"{step}(): at_risk= names rows of one variable. Write one step for each."
        )


def each_row(rows: Any, words: Mapping[str, Any], step: str) -> list[Call]:
    """``rows={"Related": {"AEREL": "Y"}}``: one step for each text."""
    example = '{"Any event": {}, "Related": {"related": "Y"}}'
    if any(words.get(one) is not None for one in _NOT_WITH_ROWS):
        raise InputError(
            f"{step}(): rows= has the text and the condition of each row, so it stands "
            f"without columns, label=, inside=, at_least= and sort=: rows={example}."
        )
    if not (
        isinstance(rows, Mapping)
        and rows
        and all(isinstance(one, Mapping) for one in rows.values())
    ):
        raise InputError(
            f"{step}(): rows= needs a dictionary with the text of each row and its "
            f"condition, {example}. An empty condition counts all."
        )
    words = {k: v for k, v in words.items() if k not in _NOT_WITH_ROWS}
    general, at_risk = words.get("where") or {}, words.pop("at_risk", None) or {}
    for text in at_risk:
        if text not in rows:
            raise InputError(
                f"at_risk=: no row has the text {text!r}. "
                + nearest(text, [*rows], "The rows are")
            )
    out: list[Call] = []
    for text, own in rows.items():
        if twice := [name for name in own if name in general]:
            raise InputError(
                f"{step}(): where= and the row {text!r} both choose {twice[0]}. Write "
                "it in one of them."
            )
        more = {"at_risk": {text: at_risk[text]}} if text in at_risk else {}
        where = {**general, **own} or None
        out.append(((), {**words, **more, "label": text, "where": where}))
    return out


_NOT_WITH_ROWS = ("label", "inside", "at_least", "sort")


def _nested(step: str, outer: Sequence[str], inner: str) -> str:
    said = f'"{outer[0]}"' if len(outer) == 1 else str([*outer]).replace("'", '"')
    return f'{step}("{inner}", inside={said})'
