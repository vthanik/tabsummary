"""What every question needs first: the data, the subjects, the blocks."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import product
from typing import Any

import numpy as np

from ._board import Board, RowsBehind
from ._data import Data, Mask, is_frame
from ._errors import InputError, one_of
from ._groups import Group, Level, People, Rows, levels_of, many
from ._steps import Look
from ._weights import Words

Conditions = Mapping[str, Any]


@dataclass(frozen=True)
class Block:
    """One value of ``within=``: a part of the table with its own rows."""

    labels: tuple[str, ...]
    names: tuple[str, ...]
    mask: Mask
    people: People

    @property
    def text(self) -> str:
        pairs = zip(self.names, self.labels, strict=True)
        return ", ".join(f"{name} = {label}" for name, label in pairs)

    @property
    def also(self) -> dict[str, str]:
        return dict(zip(self.names, self.labels, strict=True))


@dataclass
class Ask:
    """A question about a table."""

    name: str
    data: Data
    people: People
    rows: Rows
    levels: Mapping[str, Any]
    within: list[str]
    options: dict[str, Any]
    confidence: float = 0.95
    memo: dict[Any, Any] = field(default_factory=dict)
    lost: list[str] = field(default_factory=list)
    """Notes about rows that are in no block."""

    def once(self, key: Any, make: Callable[[], Any]) -> Any:
        """Calculate a thing once, however many steps follow."""
        if key not in self.memo:
            self.memo[key] = make()
        return self.memo[key]

    @property
    def groups(self) -> list[Group]:
        return self.people.groups

    @property
    def same_table(self) -> bool:
        """Is the table itself the list of subjects?"""
        return self.data is self.people.table

    def blocks(self) -> list[Block]:
        out: list[Block] = self.once("blocks", self._blocks)
        return out

    def _blocks(self) -> list[Block]:
        everybody = np.ones(self.data.count, bool)
        if not self.within:
            return [Block((), (), everybody, self.people)]
        parts = [self._parts(name) for name in self.within]
        out = []
        for chosen in product(*parts):
            mask, who = everybody, np.ones(self.people.count, bool)
            for _, rows, subjects in chosen:
                mask = mask & rows
                who = who if subjects is None else who & subjects
            some = who.any() and any(subjects is not None for _, _, subjects in chosen)
            if not mask.any() and not some:
                continue
            people = self.people.only(who)
            labels = tuple(label for label, _, _ in chosen)
            out.append(Block(labels, tuple(self.within), mask, people))
        return out

    def _parts(self, name: str) -> list[tuple[str, Mask, Mask | None]]:
        """The values of one ``within=`` column, from the subjects if they have it."""
        subjects = self.people.table
        out: list[tuple[str, Mask, Mask | None]] = []
        if self.of_subject(name):
            for one in levels_of(subjects, name, self.levels):
                who = np.zeros(self.people.count, bool)
                who[self.people.subject[one.mask]] = True
                out.append((one.label, self._rows_of(who), who))
            who = np.zeros(self.people.count, bool)
            who[self.people.subject[subjects.codes(name)[0] < 0]] = True
            empty = self._rows_of(who)
        else:
            for one in levels_of(self.data, name, self.levels):
                out.append((one.label, one.mask, None))
            empty = self.data.codes(name, "within=")[0] < 0
        shown = np.any([mask for _, mask, _ in out], axis=0) if out else ~empty
        lost = (self.rows.subject >= 0) & ~shown
        label = self.data.label(name)
        for rows, what in ((lost & empty, "without"), (lost & ~empty, "with another")):
            if rows.any():
                count = many(int(rows.sum()), "row")
                self.lost.append(f"Left out: {count} {what} {label}.")
        return out

    def of_subject(self, name: str) -> bool:
        """Has every subject one value of this column? A laboratory test has not."""
        people = self.people
        if name not in people.table.names or people.moves:
            return False
        if not people.twice:
            return True
        pairs = np.stack([people.subject, people.table.codes(name)[0]])
        return len(np.unique(pairs, axis=1).T) == len(np.unique(people.subject))

    def _rows_of(self, who: Mask) -> Mask:
        """The rows of these subjects."""
        out: Mask = np.append(who, False)[self.rows.subject]
        return out

    def behind(self, block: Block, mask: Mask | None = None) -> RowsBehind:
        rows = block.mask if mask is None else block.mask & mask
        return RowsBehind(self.data, rows, block.also)

    def board(self, look: Look) -> Board:
        out = Board(look, self.confidence)
        self.blocks()
        for text in [*self.people.notes, *self.lost]:
            out.note(text)
        blocks = self.within and self.people.id is None and self.people.by
        if blocks and not _one_row_each(self.data):
            out.note("N is the number of rows: a subject with two rows counts twice.")
        return out


def names_people(name: str) -> bool:
    """Is it a name such as ``patient``, ``subject_id`` or ``personNo``?"""
    words = {w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+", name)}
    who = {"id", "patient", "subject", "person", "participant"}
    return bool(words & who) and words <= who | {"no", "nr", "number"}


def _one_row_each(data: Data) -> bool:
    """Has every row another subject? Nobody said it, but a column can show it."""
    return any(
        data.frame[name].n_unique() == data.count
        for name in data.names
        if names_people(name) or name.lower().endswith("id")
    )


def one_table(
    data: Any,
    *,
    id: str | None,
    by: str | Sequence[str] | None,
    out_of: Any,
    where: Conditions | None,
    levels: Mapping[str, Any] | None,
    pool: Any,
    total: bool | str,
    labels: Mapping[str, str] | None,
    survey: Words | None = None,
) -> tuple[Data, People]:
    """For a call without `ts.subject_data`: who are the subjects?"""
    table = Data(data, labels)
    common = {
        "by": by, "levels": levels, "pool": pool, "total": total, "survey": survey,
    }  # fmt: skip
    if out_of is not None:
        if id is None:
            raise InputError(
                "id=: name the column with the subject, because out_of= is another "
                "table. Both tables must have it."
            )
        people = People(Data(out_of, labels), id=id, **common)
        return table.keep(table.where(where)), people
    people = People(table, id=id, where=where, **common)
    return people.table, people


def ask(
    name: str,
    data: Data,
    people: People,
    *,
    id: str | None = None,
    within: str | Sequence[str] | None = None,
    levels: Mapping[str, Any] | None = None,
    confidence: float = 0.95,
    **options: Any,
) -> Ask:
    from .stat._input import confidence_level

    if people.weights is not None:
        people.weights.check_question(name, data is people.table, people.twice)
    names = [within] if isinstance(within, str) else [*(within or ())]
    for one in names:
        if one not in data.names and one not in people.table.names:
            data.need(one, "within=")
    if len(set(names)) < len(names):
        raise InputError(f"within=: {names[0]} stands twice.")
    both = {**people.levels, **(levels or {})}
    for one in levels or {}:
        if one not in people.table.names:
            data.need(one, "levels=")
    return Ask(
        name,
        data,
        people,
        people.rows(data, id),
        both,
        names,
        options | {"id": id},
        confidence_level(confidence),
    )


def named(columns: Any, data: Data, word: str = "columns") -> dict[str, str]:
    """``["AGE"]``, ``"AGE"`` or ``{"AGE": "Age (years)"}`` with labels."""
    if columns is None:
        return {}
    if is_frame(columns):
        raise InputError(f"{word}: write names of columns here, not a table.")
    if isinstance(columns, Mapping):
        out = {str(k): str(v) for k, v in columns.items()}
    else:
        many_names = [columns] if isinstance(columns, str | int) else columns
        out = {str(c): data.label(str(c)) for c in many_names}
    for one in out:
        data.need(one, word)
    return out


def columns_of(ask: Ask, said: Any) -> dict[str, str]:
    """``named`` for ``columns=``. A column of the subjects belongs to other words."""
    people = ask.people.table
    names = [said] if isinstance(said, str) else said
    for name in names if isinstance(names, list | tuple | Mapping) else ():
        if name not in ask.data.names and name in people.names:
            raise InputError(
                f"columns: {name} is a column of the subjects, not of this table. For "
                f"a block for each of its values write within={name!r}, for a column "
                f"for each write by={name!r}."
            )
    return named(said, ask.data)


def asks_for_missing(want: Any) -> bool:
    """Does this rule of ``flags=`` name the empty cells?"""
    many = want if isinstance(want, list | tuple | set | frozenset) else [want]
    return any(v is None or v != v for v in many)  # nan is not nan


def note_empty(ask: Ask, board: Board, flags: Mapping[str, Conditions]) -> None:
    """``["PROBABLE", None]`` also counts who gave no answer: the reader must know."""
    for text, rules in flags.items():
        for name, want in rules.items():
            if want is None or not asks_for_missing(want):
                continue
            hit = ask.data.where(rules, "flags=") & (ask.rows.subject >= 0)
            count = int((hit & (ask.data.codes(name)[0] < 0)).sum())
            if count:
                what = f"{many(count, 'row')} without {ask.data.label(name)}"
                board.note(f"{text}: {what} {'is' if count == 1 else 'are'} counted.")


def block_levels(ask: Ask, block: Block, levels: list[Level]) -> list[Level]:
    """A laboratory test prints only the levels that it has.

    Parts of the subjects, such as women and men, print all.
    """
    if all(ask.of_subject(name) for name in block.names):
        return levels
    return [one for one in levels if (one.mask & block.mask).any()]


def missing_line(ask: Ask) -> str | None:
    """The name of the line for empty values, ``None`` if there is to be none."""
    text = ask.options["missing"]
    if text is False:
        return None
    if text is not True and (not isinstance(text, str) or not text.strip()):
        raise InputError(
            "missing=: write the name of the line as text, or False for no line, "
            f"not {text!r}."
        )
    return "Missing" if text is True else str(text)


def check_flags(flags: Any) -> dict[str, Conditions]:
    if flags is None:
        return {}
    ok = isinstance(flags, Mapping) and all(
        isinstance(v, Mapping) for v in flags.values()
    )
    if not ok:
        raise InputError(
            "flags=: write your text first, then what must be true: "
            '{"Married": {"status": "married"}}.'
        )
    return dict(flags)


def event_of(
    data: Data, event: Any, empty: str | None = None
) -> tuple[Mask, Mask, dict[str, int]]:
    """Return where the event happened and where it is known.

    The last value is the number of cells of each column without this information.
    """
    if not isinstance(event, Mapping) or not event:
        name = event if isinstance(event, str) else "died"
        raise InputError(
            "event=: write the column and the value that mean it happened: "
            f'{{"{name}": 1}}.'
        )
    if any(isinstance(v, Mapping) for v in event.values()):
        raise InputError(
            "event=: one kind of event at a time. For events that compete, such as "
            "relapse and death, use ts.stat.cumulative_incidence()."
        )
    if empty is not None:
        one_of(empty, ("no",), "empty")
    known, gone = np.ones(data.count, bool), {}
    for name in event:
        filled = data.codes(data.need(name, "event="), "event=")[0] >= 0
        known &= filled
        gone[name] = 0 if empty else int((~filled).sum())
    happened: Mask = data.where(event, "event=") & known
    if empty:
        return happened, np.ones(data.count, bool), gone
    if not known.all() and happened[known].all() and happened.any():
        wanted = " and ".join(f"{n} is {_shown_value(v)}" for n, v in event.items())
        raise InputError(
            f"event=: {wanted} for {many(int(happened.sum()), 'row')} and empty for "
            f'{int((~known).sum())}. If empty means no event, add empty="no". If '
            "nobody knows, leave these rows out with where=."
        )
    return happened, known, gone


def _shown_value(value: Any) -> str:
    if isinstance(value, list | tuple | set | frozenset):
        return " or ".join(map(repr, value))
    return repr(value)
