"""What a comparison knows about the table: its data, its subjects, its groups.

`_compare.py` and `_adjust.py` calculate. They ask for a few things of the question
behind a table, and a `Question` has only these.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import numpy as np

from ._adjust import Units
from ._cells import Records
from ._data import Codes, Data, Floats

if TYPE_CHECKING:
    from ._arrange import Body, Side

Counted = tuple[Codes, Floats, Codes | None]
"""The subjects of a group, the value of each, and its row of the data."""


@dataclass(frozen=True)
class Subjects:
    """The subject data, and the variable with the treatment."""

    table: Data
    subject: Codes
    by: tuple[str, ...] = ()


@dataclass(frozen=True)
class Owners:
    subject: Codes
    """The subject of each record."""


@dataclass(frozen=True)
class Question:
    """What stands behind the rows of one part of the table on one page."""

    data: Data
    people: Subjects
    rows: Owners
    levels: Mapping[str, Any]
    groups: Sequence[Side] = ()
    about: Any = None
    """The row that is compared now. Its models are kept apart from those of others."""
    memo: dict[Any, Any] = field(default_factory=dict)

    def once(self, key: Any, make: Callable[[], Any]) -> Any:
        """Calculate a thing once."""
        own = (None if key[0] == "covariate" else self.about, key)
        if own not in self.memo:
            self.memo[own] = make()
        return self.memo[own]


def question_of(body: Body) -> Question:
    """The question behind these rows, always the same one."""
    if "question" not in body.kept:
        records: Records = body.records
        body.kept["question"] = Question(
            records.data, Subjects(records.table, records.people.subject),
            Owners(records.subject), records.levels,
        )  # fmt: skip
    found: Question = body.kept["question"]
    return found


def units_from(
    body: Body, sides: Sequence[Side], counted: Callable[[Side], Counted],
    known: Callable[[Side], Codes] | None = None,
) -> Units:  # fmt: skip
    """One line for each subject of these groups.

    ``known``: records of the group. A covariate of the records is looked up there, if
    a line is a subject and no record.
    """
    parts = [counted(side) for side in sides]
    rows = [part[2] for part in parts if part[2] is not None]
    more = [known(side) for side in sides] if known is not None else []
    return Units(
        question_of(body),  # type: ignore[arg-type]
        tuple(sides),
        np.repeat(np.arange(len(parts)), [len(part[0]) for part in parts]),
        np.concatenate([part[0] for part in parts]).astype(np.intp),
        np.concatenate([part[1] for part in parts]).astype(float),
        np.concatenate(rows).astype(np.intp) if rows else None,
        np.concatenate(more).astype(np.intp) if more else None,
    )
