"""``marks=``: events of the subjects, each with its own symbol."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from .._ask import Ask
from .._data import Codes, Data, Floats, Mask, text_of
from .._errors import InputError, one_of
from .._groups import unnamed
from .._names import in_text
from . import _colors
from ._base import Draft
from ._read import other_table, values_in_order

LINES_ONLY = ("|", "_", "+", "x", ".", ",", "1", "2", "3", "4")
"""Signs that look the same with and without a filling."""


_Found = tuple[str, Mapping[str, Any], Codes, Floats, tuple[str, ...]]
"""A mark as it was read: name, words, and for each symbol subject, day and text."""


@dataclass(frozen=True)
class Mark:
    """One entry of the legend, and where it stands."""

    name: str
    marker: str
    color: str
    fill: bool
    subject: Codes
    day: Floats
    """In the unit of the data."""
    texts: tuple[str, ...]
    """What stands beside each symbol, empty for nothing."""

    @property
    def people(self) -> int:
        return len(np.unique(self.subject))


def read_marks(
    asked: Ask, said: Any, draft: Draft, shown: Mask, end: Floats | None
) -> list[Mark]:  # fmt: skip
    """All marks, no two of them alike.

    ``shown``: the subjects in the figure. ``end``: where a mark without ``"day"``
    stands for each subject. ``None``: the figure has no axis of time.
    """
    if said is None:
        return []
    if not isinstance(said, Mapping) or not all(
        isinstance(v, Mapping) for v in said.values()
    ):
        raise InputError(
            'marks=: write a name, then what it is: {"Death": {"day": "day_of_death"}}.'
        )
    found: list[_Found] = []
    for name, one in said.items():
        word = f"marks=, {name!r}"
        found += [*_parts(asked, str(name), one, draft, shown, end, word)]
    return _looks(found)


def _parts(
    asked: Ask, name: str, said: Mapping[str, Any], draft: Draft, shown: Mask,
    end: Floats | None, word: str,
) -> Iterator[_Found]:  # fmt: skip
    """The mark, or one for each value of ``"split"``."""
    own = said.get("data") is not None
    if own:
        table, subject = other_table(asked, said["data"], said.get("id"), said, word)
    else:
        table, subject = _own_table(asked, said, word)
    day = _days(table, subject, said, end, draft, word)
    use = (subject >= 0) & shown[subject]
    lost = use & np.isnan(day)
    if own and lost.any():
        many = int(lost.sum())
        rows = "1 row" if many == 1 else f"{many} rows"
        draft.note(f"{name}: {rows} with a missing day not shown.")
    # An empty day among the subjects means that it did not happen.
    use &= ~np.isnan(day)
    texts = np.full(table.count, "", object)
    if said.get("text") is not None:
        texts[:] = [
            "" if v is None else text_of(v)
            for v in table.values(table.need(said["text"], f"{word}: text"))
        ]
    if said.get("split") is None:
        yield (name, said, *_kept(subject[use], day[use], texts[use], said, word))
        return
    split = table.need(said["split"], f"{word}: split")
    levels = values_in_order(asked, table, split)
    other = int((unnamed(table, split, levels) & use).sum()) if levels else 0
    if other:
        what = f"{other} with another value of {in_text(table.label(split))}"
        draft.note(f"{name}: {what} not shown.")
    empty = int(((table.codes(split)[0] < 0) & use).sum()) if own else 0
    if empty:
        what = f"{empty} with missing {in_text(table.label(split))}"
        draft.note(f"{name}: {what} not shown.")
    for level in levels:
        here = use & level.mask
        if here.any() or split in asked.levels:
            place = _kept(subject[here], day[here], texts[here], said, word)
            yield (f"{name}: {level.label}", said, *place)


def _own_table(asked: Ask, said: Mapping[str, Any], word: str) -> tuple[Data, Codes]:
    """Without ``"data"``: the subjects, or the data of the figure."""
    people = asked.people
    names = [*(said.get("where") or {})]
    names += [said[k] for k in ("day", "split", "text") if said.get(k) is not None]
    first = all(n in people.table.names for n in names)
    table, subject = people.table, people.subject
    if not first and all(n in asked.data.names for n in names):
        table, subject = asked.data, asked.rows.subject
    keep = table.where(said.get("where"), word)
    return table.keep(keep), subject[keep]


def _days(
    table: Data, subject: Codes, said: Mapping[str, Any],
    end: Floats | None, draft: Draft, word: str,
) -> Floats:  # fmt: skip
    name = said.get("day")
    if end is None:
        if name is not None or said.get("keep") is not None:
            raise InputError(
                f'{word}: this figure has no axis of time, so leave out "day" and '
                '"keep".'
            )
        return np.zeros(table.count)
    if name is not None:
        return draft.column("x", table, name, f"{word}: day")
    return np.where(subject >= 0, end[subject], np.nan)


def _kept(
    subject: Codes, day: Floats, texts: Any, said: Mapping[str, Any], word: str
) -> tuple[Codes, Floats, tuple[str, ...]]:
    """Each day of a subject once. ``"keep"``: only the first or the last."""
    keep = said.get("keep")
    if keep is not None:
        one_of(keep, ("first", "last"), f"{word}: keep")
    if not len(subject):
        return subject, day, ()
    pairs = np.unique(np.column_stack([subject.astype(float), day]), axis=0)
    who, when = pairs[:, 0].astype(np.int64), pairs[:, 1]
    if keep is not None:
        change = who[1:] != who[:-1]
        one = np.r_[True, change] if keep == "first" else np.r_[change, True]
        who, when = who[one], when[one]
    here = [(subject == s) & (day == d) for s, d in zip(who, when, strict=True)]
    return who, when, tuple(", ".join(sorted({*texts[v]} - {""})) for v in here)


# ---- no two look the same


def _looks(found: Sequence[_Found]) -> list[Mark]:
    """A symbol and a color for each mark: the ones that are used least."""
    used: list[tuple[str, str, bool]] = []
    for name, *_ in found:
        symbols = [_colors.SYMBOLS[s] for s in _colors.CHOICE]
        symbols.sort(key=[u[0] for u in used].count)
        colors = sorted(_colors.MARKS, key=[u[1] for u in used].count)
        free = (
            (symbol, color, full)
            for full in (True, False)
            for symbol in symbols
            for color in colors
            if (symbol, color, full) not in used and (full or symbol not in LINES_ONLY)
        )
        if (look := next(free, None)) is None:
            raise InputError(f"marks=, {name!r}: too many marks to tell them apart.")
        used.append(look)
    return [
        Mark(name, *look, subject, day, texts)
        for look, (name, _, subject, day, texts) in zip(used, found, strict=True)
    ]
