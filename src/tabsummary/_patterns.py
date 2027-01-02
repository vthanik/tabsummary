"""``"LB*"``: one word for many variables. Only ``*`` has a meaning: any letters.

What is written exactly wins over a pattern. A pattern that finds nothing stops, and two
patterns that say something different about one variable stop too.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from json import dumps
from typing import Any

from ._errors import InputError

_ONE_WORD = re.compile(r"[\w.*]+")


def is_pattern(word: object, names: Iterable[str]) -> bool:
    """A variable can have a star in its name. Then the star is a letter."""
    return isinstance(word, str) and "*" in word and word not in names


def fitting(word: str, names: Iterable[str]) -> list[str]:
    rule = re.compile(".*".join(map(re.escape, word.split("*"))), re.DOTALL)
    return [name for name in names if rule.fullmatch(name)]


def each_name(said: Sequence[Any], names: Sequence[str], call: str) -> list[Any]:
    """The variables of a step. One that two words name stands at the first place."""
    out: list[Any] = []
    for word in said:
        if not is_pattern(word, names):
            # the same exact name twice is a mistake, and the step says so
            out += [word] if word not in out or said.count(word) > 1 else []
            continue
        found = fitting(word, names)
        if not found:
            raise InputError(f"{call}: {nothing(word)} {_columns(names)}")
        out += [name for name in found if name not in out]
    return out


def nothing(word: str) -> str:
    return (
        f"no variable fits the pattern {word!r}. A star stands for any letters, and "
        "upper and lower case count."
    )


def _columns(names: Sequence[str]) -> str:
    more = ", ..." * (len(names) > 12)
    return f"The variables are {', '.join(names[:12])}{more}."


def spread(
    said: Mapping[str, Any], names: Iterable[str], word: str,
    key_of: Callable[[Any], Any] = repr,
) -> dict[str, Any]:  # fmt: skip
    """``{"LB*": x}`` with ``"LBALT": x`` and ``"LBAST": x`` too.

    The pattern stays, because other data can have more variables that fit. ``key_of``:
    two patterns agree on a variable if this is the same for both.
    """
    names, out = [*names], {**said}
    by: dict[str, str] = {}
    for key, one in said.items():
        for name in fitting(key, names) if is_pattern(key, names) else ():
            if name in said:
                continue
            if name in by and key_of(out[name]) != key_of(one):
                raise InputError(
                    f"{word}: {dumps(by[name])} and {dumps(key)} say something "
                    f"different about {name}. Name it without a star too, then only "
                    f"this counts: {word}{{{dumps(name)}: ..., ...}}."
                )
            out[name], by[name] = one, by.get(name, key)
    return out


def names_variables(stats: Any, names: Sequence[str]) -> bool:
    """Is a key a pattern, and no text of a row such as ``"Mean (SD) *"``?"""
    return isinstance(stats, Mapping) and any(
        is_pattern(key, names) and (fitting(key, names) or _ONE_WORD.fullmatch(key))
        for key in stats
    )


def by_variable(stats: Any, names: Sequence[str], step: str) -> dict[str, Any] | None:
    """``stats={"LB*": "median (q1, q3)"}``: the statistics of each variable.

    None if the keys are texts of rows, as in ``{"Mean (SD)": ...}``.
    """
    if not names_variables(stats, names):
        return None
    for key in stats:
        if is_pattern(key, names):
            if not fitting(key, names):
                raise InputError(
                    f"{step}(): stats=: {nothing(key)} This step has "
                    f"{', '.join(names)}. If it is the text of a row, write a blank "
                    "before the star."
                )
        elif key not in names:
            raise InputError(
                f"{step}(): stats= has a pattern, so each key is a variable, and this "
                f"step has no variable {key!r}. It has {', '.join(names)}."
            )
    out = spread(stats, names, f"{step}(): stats=")
    return {name: out[name] for name in names if name in out}
