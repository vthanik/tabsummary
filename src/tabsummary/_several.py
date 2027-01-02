"""One call for several variables, or for one inside another.

``add_count("SEX", "RACE")`` is ``add_count("SEX").add_count("RACE")``. What stands
inside another variable has a word of its own, ``inside=``: a class and its terms below
each other look almost like the terms within their class.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import permutations
from typing import Any

import numpy as np

from ._cells import Records
from ._errors import InputError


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
    records: Records, names: Sequence[str], outer: Sequence[str],
    groups: Sequence[str], step: str,
) -> None:  # fmt: skip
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
        if name in groups:
            raise InputError(
                f"{step}(): {name} has its names above the rows already, because of "
                "row_groups=. Leave it out there to count it in a row of its own, or "
                "leave out inside=."
            )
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
    """Does each value of one variable belong to one value of the other, as terms do?

    In a small study two variables can look so by chance, and a right program would
    stop. So the values of ``inner`` have to repeat: if the variables had nothing to do
    with each other, this pattern would have a probability below 1 %.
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


def _nested(step: str, outer: Sequence[str], inner: str) -> str:
    said = f'"{outer[0]}"' if len(outer) == 1 else str([*outer]).replace("'", '"')
    return f'{step}("{inner}", inside={said})'
