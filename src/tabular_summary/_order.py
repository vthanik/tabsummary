"""The order of the lines, and which of them are frequent enough to print."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any, Protocol

import numpy as np

from ._ask import Ask
from ._board import Board
from ._data import Mask
from ._errors import InputError, nearest
from ._groups import SINGLE, many, natural

Least = tuple[float, bool]
"""``at_least=``: the limit, and whether it is a percent."""


class Counted(Protocol):
    """A line that can be put in order."""

    @property
    def label(self) -> str: ...
    @property
    def rows(self) -> Mask:
        """Its rows of the data."""

    @property
    def n(self) -> Mapping[str, float]:
        """The subjects of each group."""

    @property
    def events(self) -> Mapping[str, float]: ...


def single_groups(ask: Ask) -> list[str]:
    """The groups of the data, without those that ``pool=`` and ``total=`` add."""
    return [g.key for g in ask.groups if g.kind == SINGLE] or [
        g.key for g in ask.groups
    ]


def check_sort(sort: Any, columns: Iterable[str]) -> None:
    """A dictionary in ``sort=`` names columns of the table."""
    names = [*columns]
    for one in sort if isinstance(sort, Mapping) else ():
        if one not in names:
            raise InputError(
                f"sort=: {one!r} is not one of the columns of the table. "
                + nearest(one, names, "They are")
            )


def words_of(ask: Ask, name: str, more: Sequence[str] = ()) -> list[str]:
    """What ``sort=`` says for this column. ``more``: other words that work here."""
    sort = ask.options["sort"]
    if isinstance(sort, Mapping):
        sort = sort.get(name)
    words = ["subjects"] if sort is None else sort
    words = [*words] if isinstance(words, list | tuple) and words else [words]
    groups = {g.key for g in ask.groups} | {g.names[-1] for g in ask.groups}
    known = ["subjects", "events", "alphabet", *more, *sorted(groups)]
    for one in words:
        if one not in known and one not in ask.data.names:
            raise InputError(
                f"sort=: {one!r} is not known. Write a group, 'subjects', 'events', "
                "'alphabet', or a column with numbers. "
                + nearest(one, known, "Known are")
            )
    return list(words)


def weight(ask: Ask, line: Counted, word: str) -> Any:
    """The smallest one stands first."""
    if word == "alphabet":
        return natural(line.label)
    if word == "subjects":
        return -sum(line.n[k] for k in single_groups(ask))
    if word == "events":
        return -sum(line.events[k] for k in single_groups(ask))
    for g in ask.groups:
        if word in (g.key, g.names[-1]):
            return -line.n[g.key]
    if not line.rows.any():
        return (True, 0)
    found = ask.data.values(word)[int(np.argmax(line.rows))]
    return (found is None, natural(found) if isinstance(found, str) else found or 0)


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


def others_of(ask: Ask) -> str | None:
    """The name of the line for all that is too rare to stand alone."""
    others = ask.options.get("others")
    if others is None:
        return None
    if not isinstance(others, str) or not others.strip():
        raise InputError(
            f'others=: write the name of the line, others="Other", not {others!r}.'
        )
    if ask.options.get("at_least") is None and ask.options.get("keep") is None:
        raise InputError(
            'others=: say which lines go into it, for example at_least="5%".'
        )
    return others


def least_text(value: Any, unit: str | None = None) -> str:
    """``"5%"``, ``"10 subjects"``."""
    if isinstance(value, str):
        return value.strip()
    return many(value, "subject") if unit is None else f"{value} {unit}"


def note_least(board: Board, ask: Ask, joined: bool, unit: str | None = None) -> None:
    """What ``at_least=`` left out, or put into the line of ``others=``."""
    least = ask.options["at_least"]
    if least is None:
        return
    text, grouped = least_text(least, unit), bool(ask.people.by)
    if (others := others_of(ask)) is None:
        where = " in any group" if grouped else ""
        board.note(f"Rows with at least {text}{where} are shown.")
    elif joined:
        where = " in every group" if grouped else ""
        board.note(f"{others} includes all rows below {text}{where}.")
