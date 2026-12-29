"""What `venn` and `upset` share: who belongs to which sets."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from .._ask import Ask
from .._data import Mask, text_of
from .._errors import InputError, nearest
from .._groups import many, unnamed
from . import _read
from ._base import Draft

YES = {"y", "yes", "true", "1"}
NO = {"n", "no", "false", "0"}
KEYS = ("data", "where", "id")
HELP = (
    "Write a column whose values are the sets, a list of columns with yes and no, or "
    '{"Smokers": {"smoker": "yes"}}.'
)


@dataclass(frozen=True)
class Sets:
    names: list[str]
    inside: Mask
    """One row for each subject, one column for each set."""
    ordered: bool
    """Did the user choose the order?"""

    def sizes(self, who: Mask) -> list[int]:
        return [int(n) for n in self.inside[who].sum(axis=0)]

    def combinations(self, who: Mask) -> dict[tuple[bool, ...], int]:
        """How many subjects are exactly in these sets, and in no other."""
        out: dict[tuple[bool, ...], int] = {}
        kinds, counts = np.unique(self.inside[who], axis=0, return_counts=True)
        for kind, count in zip(kinds, counts, strict=True):
            out[tuple(bool(v) for v in kind)] = int(count)
        return out

    def text(self, kind: Sequence[bool]) -> str:
        """``Only A and B``, ``A, B and C`` if these are all, or ``None of them``."""
        names = [n for n, yes in zip(self.names, kind, strict=True) if yes]
        if not names:
            return "None of them"
        text = " and ".join(t for t in (", ".join(names[:-1]), names[-1]) if t)
        return text if all(kind) else f"Only {text}"


def read_sets(asked: Ask, said: Any, draft: Draft) -> Sets:
    """Every way to write sets: a column, some columns, or conditions."""
    if said is None:
        raise InputError(f"{asked.name}(): say what the sets are. {HELP}")
    if isinstance(said, str):
        return _of_column(asked, said, draft)
    if isinstance(said, Mapping):
        found = {str(k): _condition(asked, str(k), v) for k, v in said.items()}
    elif isinstance(said, list | tuple):
        found = {}
        for name in said:
            asked.data.need(name, "sets=")
            label = asked.data.label(name)
            found[name if label in found else label] = _yes(asked, name, draft)
    else:
        raise InputError(f"sets=: {said!r} is not known. {HELP}")
    if len(found) < 2:
        raise InputError(f"sets=: {many(len(found), 'set')} cannot overlap. {HELP}")
    return Sets([*found], np.column_stack([*found.values()]), True)


def _of_column(asked: Ask, name: str, draft: Draft) -> Sets:
    """Each value of a column is a set. A subject can have several rows."""
    data = asked.data
    levels = _read.values_in_order(asked, data, data.need(name, "sets="))
    subject = asked.rows.subject
    known = subject >= 0
    empty = known & (data.codes(name)[0] < 0)
    if empty.any():
        rows = many(int(empty.sum()), "row")
        draft.note(f"{rows} without {data.label(name)} {_belong(empty)} to no set.")
    other = known & unnamed(data, name, levels) if levels else empty
    if levels and other.any():
        rows = many(int(other.sum()), "row")
        draft.note(
            f"{rows} with another {data.label(name)} {_belong(other)} to no set."
        )
    if len(levels) < 2:
        one = "no value" if not levels else f"only {levels[0].label!r}"
        raise InputError(f"sets=: {name} has {one}, so nothing can overlap.")
    if not asked.people.twice and asked.same_table:
        raise InputError(
            f"sets=: each subject has only one row, so the values of {name} never "
            "overlap. Name the column with the subject, id=, if there are several rows."
        )
    inside = np.zeros((asked.people.count, len(levels)), bool)
    for i, level in enumerate(levels):
        inside[subject[known & level.mask], i] = True
    return Sets([v.label for v in levels], inside, name in asked.levels)


def _belong(rows: Mask) -> str:
    return "belongs" if rows.sum() == 1 else "belong"


def _condition(asked: Ask, name: str, said: Any) -> Mask:
    word = f"sets=, {name!r}"
    if not isinstance(said, Mapping):
        raise InputError(
            f'{word}: write a condition, {{"smoker": "yes"}}, not {said!r}.'
        )
    if "data" in said:
        for key in said:
            if key not in KEYS:
                raise InputError(
                    f"{word}: {key!r} is not known. {nearest(key, KEYS, 'Words are')} "
                    'Conditions belong into "where".'
                )
        _, subject = _read.other_table(asked, said["data"], said.get("id"), said, word)
    else:
        first = all(c in asked.data.names for c in said)
        table = asked.data if first else asked.people.table
        rows = asked.rows.subject if first else asked.people.subject
        subject = rows[table.where(said, word)]
    out = np.zeros(asked.people.count, bool)
    out[subject[subject >= 0]] = True
    return out


def _yes(asked: Ask, name: str, draft: Draft) -> Mask:
    """A column with yes and no. One yes is enough for a subject with more rows."""
    codes, values = asked.data.codes(name)
    texts = [text_of(v).casefold() for v in values]
    if strange := [v for v, t in zip(values, texts, strict=True) if t not in YES | NO]:
        raise InputError(
            f"sets=: {name} holds {strange[0]!r}. A list needs columns with yes and "
            f'no. Else write {{"your text": {{"{name}": {strange[0]!r}}}}}.'
        )
    subject = asked.rows.subject
    yes = np.array([t in YES for t in texts] + [False], bool)[codes]
    out = np.zeros(asked.people.count, bool)
    out[subject[(subject >= 0) & yes]] = True
    known = np.zeros(asked.people.count, bool)
    known[subject[(subject >= 0) & (codes >= 0)]] = True
    if gone := int((~known).sum()):
        verb = "counts" if gone == 1 else "count"
        draft.note(
            f"{_read.people_text(gone)} without {asked.data.label(name)} {verb} as no."
        )
    return out


def groups_of(asked: Ask) -> list[tuple[str, Mask]]:
    """The groups of ``by=``, or everybody."""
    if not asked.people.by:
        return [("", np.ones(asked.people.count, bool))]
    return [(", ".join(g.names), g.members) for g in asked.groups]
