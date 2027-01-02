"""The column of ``.add_missing()``: how many subjects have no value."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from typing import Any

import numpy as np

from ._arrange import (
    VARIABLES,
    Arranged,
    Beside,
    Body,
    ColumnStep,
    Line,
    Pairs,
    Part,
    RowStep,
)
from ._board import Board, Column, Have
from ._errors import InputError
from ._explain import Behind
from ._groups import many
from ._words import read

STEP = "add_missing()"


@dataclass(frozen=True)
class Missing(ColumnStep):
    """``.add_missing()``."""

    label: str
    shows_missing = True

    def start(self, table: Arranged) -> Beside:
        return _Missing(table, self.label)


class _Missing(Beside):
    """One number for each variable, over all columns of the table."""

    def __init__(self, table: Arranged, label: str) -> None:
        self.table, self.label = table, label
        self.boards: list[Board] = []
        self.others: dict[int, dict[str, Any]] = {}
        """The conditions of a step without those on its own variable."""
        if VARIABLES in table.asked.columns:
            raise InputError(
                f"{STEP}: with variables_in_columns=True the variables stand beside "
                "each other, and the column has one number for each of them. Write "
                'stats=["missing", ...] in add_summary().'
            )
        for part in table.parts:
            for step in part.steps:
                self._check(part, step)

    def _check(self, part: Part, step: RowStep) -> None:
        records = part.records
        if part.own_unit:
            raise InputError(
                f"{STEP}: the part {part.heading!r} does not count subjects. Put it "
                "into a table of its own."
            )
        if not step.has_missing:
            raise InputError(
                f"{STEP} counts the empty values of add_summary() and add_count(), and "
                "this table has other rows too. Put them into a table of their own."
            )
        names = step.variables or tuple(step.where or ())
        if len(names) > 1 and (step.by_value or not step.variables):
            what = "the rows" if step.variables else f"the row {step.label!r}"
            raise InputError(
                f"{STEP}: {what} of {' and '.join(names)} stand for several variables, "
                "and the number of empty values belongs to one. Put them into a table "
                "of their own."
            )
        for name in names:
            if not records.is_one_each(name):
                numeric = records.data.is_number(name)
                raise InputError(
                    f"{STEP}: {name} can have several values for one subject, or none "
                    "at all, such as an adverse event or a visit, so nobody knows "
                    "which value is missing. Leave this step out."
                    + f' Write .add_summary({name!r}, stats=["n", "missing"]).'
                    * numeric
                )

    def page(self, board: Board, page: Pairs) -> None:
        self.boards.append(board)

    def needs_heading(self, part: Part) -> bool:
        return any(
            step.by_value or len(step.stats) > 1 or step.stats[0].listed
            for step in part.steps
        )

    def rows(
        self, body: Body, scope: Pairs, made: Sequence[tuple[RowStep, list[Line]]]
    ) -> None:
        for step, lines in made:
            # A row with a text has the empty values of its condition, if it has one.
            only = None if step.variables else next(iter(step.where or ()), None)
            for line in lines:
                if name := line.variable or only:
                    self._write(body, scope, step, line, name)

    def _write(
        self, body: Body, scope: Pairs, step: RowStep, line: Line, name: str
    ) -> None:
        where = self._without(step, name)
        table, board = body.table, body.board
        columns = dict.fromkeys(table.subjects_only(x.splits) for x in body.leaves)
        found = [body.chosen(scope + own, where).rows for own in columns]
        rows = np.unique(np.concatenate(found))
        subject = body.records.subject
        empty = rows[body.records.codes(name)[0][rows] < 0]
        count, whole = (len(np.unique(subject[own])) for own in (empty, rows))
        start = len(board.numbers)
        line.cells[self.label] = board.write(
            read("missing"), Have({"missing": count}, count, whole), kind="missing",
            column=name, within=body.section,
        )  # fmt: skip
        line.numbers[self.label] = start, len(board.numbers)
        label = step.called(body.records, name)
        at = body.where_in_words(scope, where)
        said = (
            f"Counts {many(count, 'subject')} without a value of {label}"
            f"{f': {at}' if at else ''}.",
            f"Looks at {many(whole, 'subject')}: all columns of the table.",
        )
        line.why[self.label] = partial(Behind, said, body.records, empty)

    def _without(self, step: RowStep, name: str) -> dict[str, Any]:
        """``where={"AGE": ">18"}`` must not hide that somebody has no age."""
        if id(step) not in self.others:
            said: Mapping[str, Any] = step.where or {}
            self.others[id(step)] = {k: v for k, v in said.items() if k != name}
        return self.others[id(step)]

    def columns(self) -> None:
        for board in self.boards:
            new = Column(self.label, self.label, role="missing")
            taken = {text for c in board.columns for text in (c.key, c.label)}
            if self.label in taken:
                raise InputError(
                    f"{STEP}: the table has a column {self.label!r} already. Write "
                    'another label, for example .add_missing("No value").'
                )
            board.columns.insert(0, new)


__all__ = ["Missing"]
