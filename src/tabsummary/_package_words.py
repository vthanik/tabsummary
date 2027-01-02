"""The rules of the package, and the names of the data that can stand in their place.

A rule and a name never share a word of a call: ``denominator="row_total"`` is a rule,
and ``denominator_by="BTOXGR"`` the name of a variable. `chosen` joins both to one
value: a rule is a `Word` and a name a text, so no name can be taken for a rule.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from difflib import get_close_matches
from enum import Enum
from typing import Any, Literal

from ._errors import InputError, bare


class Word(Enum):
    """A rule. Its first text is what the user writes, the others are for the errors."""

    FREQUENCY = ("frequency", "subjects", "freq", "n")
    EVENTS = ("events",)
    ALPHABETICAL = ("alphabetical", "alphabet", "a-z", "name", "label")
    START = ("start",)
    COLUMN_N = ("column_n", "column", "col", "N", "all")
    WITH_VALUE = ("with_value", "non-missing", "value", "not_missing", "observed")
    WITH_RECORD = ("with_record", "record", "records", "with_a_record")
    ROW_TOTAL = ("row_total", "row")
    EACH_ROW = ("each row",)

    def __str__(self) -> str:
        return f'"{self.value[0]}"'

    __repr__ = __str__


DENOMINATORS = (Word.COLUMN_N, Word.WITH_VALUE, Word.WITH_RECORD, Word.ROW_TOTAL)
FIGURE_DENOMINATORS = (Word.COLUMN_N, Word.WITH_RECORD)
SORT_RULES = (Word.FREQUENCY, Word.EVENTS, Word.ALPHABETICAL)

Denominator = Literal["column_n", "with_value", "with_record", "row_total"]
FigureDenominator = Literal["column_n", "with_record"]
SortRule = Literal["frequency", "events", "alphabetical"]
SortRules = SortRule | Sequence[SortRule]
PeriodRule = Literal["start", "alphabetical"]
SortNames = str | Sequence[str]
"""``sort_by=`` of a figure."""


def chosen(
    rule: Any, name: Any, allowed: tuple[Word, ...], word: str,
    what: str = "a variable",
) -> Any:  # fmt: skip
    """What ``word=`` and ``word_by=`` say together: a `Word`, a name or None.

    In a figure both can be a list, or a dictionary with one of them for each variable.
    ``what``: what a name can be there.
    """
    if rule is None or name is None:
        return _each(rule, allowed, word, what) if name is None else name
    if isinstance(rule, Mapping) and isinstance(name, Mapping):
        twice = [one for one in rule if one in name]
        if not twice:
            return {**_each(rule, allowed, word, what), **name}
        more = f" for {twice[0]!r}"
    else:
        more = ""
    raise InputError(
        f"{word}= is a rule, and {word}_by= the name of {what}. "
        f"Write only one of them{more}."
    )


def _each(said: Any, allowed: tuple[Word, ...], word: str, what: str) -> Any:
    if isinstance(said, Mapping):
        return {key: _each(one, allowed, word, what) for key, one in said.items()}
    if isinstance(said, list | tuple) and said:
        return [_each(one, allowed, word, what) for one in said]
    for one in allowed:
        if said is None or said == one.value[0]:
            return None if said is None else one
    ways = ", ".join(map(str, allowed))
    if not isinstance(said, str):
        raise InputError(f"{word}=: write {ways}, not {said!r}.")
    if any(said == one.value[0] for one in Word):
        raise InputError(f"{word}={said!r} has no meaning here. The rules are {ways}.")
    if word == "sort":
        not_a_direction(said)
    near = meant(said, allowed)
    raise InputError(
        f"{word}=: {said!r} is no rule. "
        + (f"Did you mean {word}={near}? " if near else f"The rules are {ways}. ")
        + f'If {said!r} is {what}, write {word}_by="{said}".'
    )


def meant(said: object, allowed: tuple[Word, ...]) -> Word | None:
    """The rule that somebody means who writes ``said``."""
    if not isinstance(said, str):
        return None
    texts = {bare(text): one for one in reversed(allowed) for text in one.value}
    near = get_close_matches(bare(said), texts, 1, 0.8)
    return texts[near[0]] if near else None


def not_a_direction(word: Any) -> None:
    """``sort="descending"`` says a direction, but not what to sort."""
    if word in ("ascending", "descending", "asc", "desc"):
        raise InputError(
            "sort=: write the direction on its own: "
            f"ascending={word.startswith('asc')}."
        )


def rule_instead(name: object, allowed: tuple[Word, ...], word: str) -> str:
    """For the error about a name that is not in the data: is it a rule?"""
    rule = meant(name, allowed)
    return f"Write {word}={rule} for this rule." if rule else ""


def chosen_one(rule: Any, name: Any, allowed: tuple[Word, ...], word: str) -> Any:
    """`chosen` for a table, which takes one rule or one name."""
    for said, what in ((rule, word), (name, f"{word}_by")):
        if isinstance(said, Mapping | list | tuple) or (
            said is name and said is not None and not isinstance(said, str)
        ):
            ways = ", ".join(map(str, allowed)) if what == word else "one name as text"
            raise InputError(f"{what}=: write {ways}, not {said!r}.")
    what = "a treatment" if word == "sort" else "a variable"
    return chosen(rule, name, allowed, word, what)


def each_row_or_id(id: Any, **flags: Any) -> Any:
    """``id=``, or `Word.EACH_ROW` if one of these words stands in its place."""
    for word, said in flags.items():
        if not isinstance(said, bool):
            raise InputError(f"{word}=: write True or leave it out, not {said!r}.")
    ways = [f"id={id!r}"] * (id is not None) + [f"{w}=True" for w in flags if flags[w]]
    if len(ways) > 1:
        raise InputError(
            f"{' and '.join(ways)} both say who a row is. Write only one of them."
        )
    return id if id is not None or not ways else Word.EACH_ROW
