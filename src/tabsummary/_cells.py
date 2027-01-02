"""Who is counted in a cell, and what 100 % is.

A cell stands where several conditions meet: its page, its row group, its column and its
row. Each condition is a `Cut`: a set of subjects, which gives N, and a set of records,
which gives the count. The order is always the same: page and row group, the filter of
the table, the condition of the row, one value for each subject, and then the count.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from copy import copy
from dataclasses import dataclass, replace
from functools import cached_property, partial
from itertools import groupby
from typing import Any

import narwhals.stable.v2 as nw
import numpy as np
from numpy.typing import NDArray

from ._data import (
    Codes,
    Data,
    Floats,
    Mask,
    _number,
    as_list,
    can_meet,
    plain,
    text_of,
    warn_every_number,
)
from ._errors import InputError, nearest
from ._groups import (
    NO_VALUE,
    SINGLE,
    TOTAL,
    Group,
    Level,
    People,
    are_apart,
    contains,
    kinds_of,
    levels_of,
    many,
    natural,
    not_counted,
    only_in_broad,
    order_from,
    spelled_apart,
    unfit,
    unnamed,
    with_classes,
)
from ._missing import count_in
from ._names import in_text
from ._patterns import spread
from ._weight import Seen, filter_line

Places = NDArray[np.intp]
"""The numbers of some records."""
Rules = Mapping[str, Any]
Rows = Mask | Level
"""Which records: one mark for each, or a value of a variable."""

Note = tuple[str | None, str]
"""The variable that it is about, and the text."""

MISSING = NO_VALUE
EMPTY = "missing"
"""The kind of a cut for empty values."""
PICKS = ("highest", "lowest", "each")
SAID = ("!=", "not missing")
"""Conditions that leave the empty values out on purpose."""


@dataclass(frozen=True)
class Cut:
    """One value of a variable that splits the table."""

    name: str
    label: str
    who: Mask
    """The rows of the subject data. They give N."""
    rows: Mask
    """The records. They give the count."""
    of_subject: bool = True
    """Does it change N? The sex does, a visit does not."""
    kind: str = SINGLE
    parts: tuple[str, ...] = ()
    listed: bool = False
    """Does ``levels=`` name it? Then it prints without subjects too."""


@dataclass(frozen=True)
class Chosen:
    """The records that meet some conditions."""

    records: Records
    at: Places
    after: tuple[Rows, ...] = ()
    """Conditions on a variable of ``per_subject=``: they act on the chosen value."""

    def and_(self, name: str, rows: Rows) -> Chosen:
        """Those that meet one more condition, about the variable ``name``."""
        if name in self.records.ranks:
            return replace(self, after=(*self.after, rows))
        return replace(self, at=self.at[rows[self.at]])

    def without(self, lost: Mask | None) -> Chosen:
        """These records do not take part when one value is chosen."""
        return self if lost is None else replace(self, at=self.at[~lost[self.at]])

    def with_class(self, name: str) -> Chosen:
        """Where the classes of this column count, a value without one is no choice.

        For a mean it is: 90 is the highest value, also without its limit.
        """
        ranked = self.records.ranks.get(name) is not None
        return self.without(self.records.no_class(name)) if ranked else self

    def then(self, rows: Rows) -> Chosen:
        """Those whose chosen value is one of these records."""
        return replace(self, after=(*self.after, rows))

    @cached_property
    def rows(self) -> Places:
        """The records that are left, one value for each subject."""
        at, subject = self.at, self.records.subject
        for name, rank in self.records.ranks.items():
            if rank is None or not len(at):
                continue
            top = np.full(self.records.people.count, np.iinfo(np.int64).min)
            np.maximum.at(top, subject[at], rank[at])
            at = at[rank[at] == top[subject[at]]]
            if self.after:
                self.records.check_one_class(name, at)
        for rows in self.after:
            at = at[rows[at]]
        return at

    @cached_property
    def subjects(self) -> Codes:
        return np.unique(self.records.subject[self.rows])

    @property
    def count(self) -> int:
        """How many different subjects."""
        return len(self.subjects)


class Records:
    """The records of some steps of the table, each with its subject."""

    def __init__(
        self,
        people: People,
        data: Data | None,
        *,
        where: Rules | None = None,
        also: Rules | None = None,
        levels: Mapping[str, Any] | None = None,
        usual: Mapping[str, Any] | None = None,
        per_subject: Mapping[str, Any] | None = None,
        labels: Mapping[str, str] | None = None,
        crossover: bool = False,
    ) -> None:
        """``usual``: the levels of the subject data, for all tables that have it."""
        self.people, self.crossover = people, crossover
        self.table = copy(people.table)
        self.table.labels = {**people.table.labels, **(labels or {})}
        self.own_unit = False
        self.own_people = False
        """Has the step an ``id=`` of its own that is the one of the subjects?"""
        """Are the "subjects" here something else, such as events: ``id=`` of a step?"""
        self.own = data is None
        """Is the subject data itself the source of the records?"""
        self.data = self.table if data is None else copy(data)
        self.data.labels = {**self.table.labels, **self.data.labels, **(labels or {})}
        self._unclear: dict[str, str] = {}
        """Columns whose usual levels do not fit these data, and why. See `need`."""
        said = self._of_columns(levels)
        ours = {k: v for k, v in self._of_columns(usual).items() if k not in said}
        by_pattern = {k: v for k, v in said.items() if k not in (levels or {})}
        self.levels = self._usual({**ours, **by_pattern})
        self.levels |= {
            k: self._ordered(k, v) for k, v in said.items() if k not in by_pattern
        }
        self.by_column = {k for k, v in {**ours, **said}.items() if isinstance(v, str)}
        """Columns with another one that holds their order."""
        for name, classes in self.levels.items():
            for one in classes.values() if isinstance(classes, Mapping) else ():
                if isinstance(one, list | tuple):
                    warn_every_number(name, one, "levels=")
        for one in (self.table, self.data):
            one.strict = {k: _said(v) for k, v in self.levels.items()}
        self._take_limits()
        for _, text in unfit(levels, self.levels, (self.data, self.table)):
            raise InputError(text)
        of_others = {k: v for k, v in self.levels.items() if k not in said}
        for name, text in unfit(usual, of_others, (self.data, self.table)):
            self._unclear[name] = text
        self.subject = people.subject if self.own else self._find()
        self._same: set[str] = set()
        self._constant: dict[str, bool] = {}
        self._cuts: dict[str, dict[str, Cut]] = {}
        self._allowed: dict[tuple[str, str, int], tuple[bool, Any]] = {}
        self.where = {} if where is None else where
        self.also = {} if also is None else also
        """The filters: of the table, and of a step."""
        known = self.subject >= 0
        self.outside = int((~known).sum())
        """Records of subjects that ``where=`` of the subject data leaves out."""
        self.kept = known & self._table_filter(self.where) & self.meets(also, "where=")
        self._levels: dict[str, list[Level]] = {}
        self._floats: dict[str, Floats] = {}
        self.ranks: dict[str, Codes | None] = {}
        self._by_class = False
        """Does ``per_subject=`` choose the highest class, and not the highest value?"""
        self.pick: tuple[str, Any] | None = None
        """The variable of which one value counts, and which: ``("grade", "highest")``,
        or the values in their order."""
        for name, said in (per_subject or {}).items():
            rank = self._rank(name, said)
            if rank is not None:
                self.pick = name, said
            self.ranks[name] = rank
        chosen = [name for name, rank in self.ranks.items() if rank is not None]
        if len(chosen) > 1:
            raise InputError(
                f"per_subject=: {chosen[0]} and {chosen[1]} would each choose another "
                "record of a subject. Choose by one variable here, and write the "
                f"other one in the step that needs it: .add_count({chosen[1]!r}, "
                f"per_subject={{{chosen[1]!r}: ...}})."
            )

    def expect(self, name: str, value: Any) -> None:
        """Nobody has this value yet, and that is no typing mistake."""
        for one in (self.table, self.data):
            known = one.strict or {}
            one.strict = {**known, name: {*known.get(name, ()), text_of(value)}}

    def _take_limits(self) -> None:
        """Classes with a limit that stands beside the value, perhaps in one file."""
        for name, said in self.levels.items():
            stops = []
            frames = [x for x in {id(self.data): self.data, id(self.table): self.table}
                      .values() if name in x.names]  # fmt: skip
            for one in frames:
                try:
                    one.take_limits({name: said})
                except InputError as error:
                    stops.append(str(error))
            if stops and len(stops) == len(frames):
                self._unclear[name] = stops[0]

    def _find(self) -> Codes:
        """The subject of each record."""
        return self.people.find(self.data)

    # ---- columns

    def has(self, name: str) -> bool:
        return name in self.table.names or name in self.data.names

    @property
    def names(self) -> list[str]:
        """All variables: first those of the records."""
        return [*dict.fromkeys([*self.data.names, *self.table.names])]

    def _of_columns(self, levels: Mapping[str, Any] | None) -> dict[str, Any]:
        """The levels of the variables that exist here, also those of a pattern."""
        found = spread(levels or {}, self.names, "levels=")
        return {k: v for k, v in found.items() if self.has(k)}

    def need(self, name: Any, word: str) -> str:
        if not isinstance(name, str):
            raise InputError(f"{word}: write the name of a variable, not {name!r}.")
        if not self.has(name):
            both = copy(self.data)
            both.names = self.names
            both.need(name, word)
        if name in self._unclear:
            raise InputError(self._unclear[name])
        return name

    @property
    def counts_records(self) -> bool:
        """Is each record counted for itself, ``count_rows=True``?"""
        return self.people.counts_rows or (self.own_unit and not self.own_people)

    def label(self, name: str) -> str:
        return (self.data if name in self.data.names else self.table).label(name)

    def written(self, name: str) -> str | None:
        """The label that the user wrote for a variable, if there is one."""
        return (self.data if name in self.data.names else self.table).labels.get(name)

    def emptied(self, name: str, used: Sequence[Sequence[Rules | None]]) -> Any:
        """What ``na_values=`` took out of a variable, in the records that are used.

        ``used``: the conditions of each step with the variable. One on the variable
        itself leaves out each of its codes, so it does not act here.
        """

        def other(rules: Rules | None) -> Rules:
            return {k: v for k, v in (rules or {}).items() if k != name}

        data, rows, meets = self.origin(name), self.subject >= 0, self.meets
        rules = [self.where, self.also]
        if data is self.table:  # where= of the subject data left out the codes
            data, own = data.before or (data, {})
            data = copy(data)
            rows, data.strict = data.where(other(own)), self.table.strict
            meets = partial(data.where, tell=False)
            if not self.own:  # the conditions are about the records
                rules, used = [], [()]
        for one in rules:
            rows = rows & meets(other(one), "where=")
        steps = [[meets(other(one), "where=") for one in step] for step in used]
        rows = rows & np.any([np.all([rows, *own], axis=0) for own in steps], axis=0)
        return count_in(data, name, rows, self.label(name))

    def of_subject(self, name: str) -> bool:
        """Is it a variable of the subjects, with one value for each of them?"""
        if name not in self.table.names:
            return False
        return self._is_constant(name) or self.crossover

    def is_one_each(self, name: str) -> bool:
        """Has each subject of N one value of it, perhaps an empty one?"""
        return name in self.table.names and self._is_constant(name)

    def _is_constant(self, name: str) -> bool:
        if name not in self._constant:
            pairs = np.stack([self.people.subject, self.table.codes(name)[0]])
            rows = len(np.unique(pairs, axis=1).T)
            self._constant[name] = rows == self.people.count
        return self._constant[name]

    def _from_subjects(self, name: str) -> bool:
        """Does the value of a record come from its subject?"""
        return not self.own and name in self.table.names and self._is_constant(name)

    @cached_property
    def _first(self) -> Codes:
        """A row of the subject data for each subject."""
        out = np.zeros(self.people.count + 1, np.int64)
        out[self.people.subject[::-1]] = np.arange(self.table.count)[::-1]
        return out

    def with_subjects(self) -> Any:
        """The records of these subjects, with the variables of the subject data."""
        known = self.subject >= 0
        rows = self._first[self.subject[known]].tolist()
        frame = self.data.frame.filter(known.tolist())
        own = nw.get_native_namespace(frame)
        more = []
        for name in self.table.names:
            if name in self.data.names or not self._is_constant(name):
                continue
            values = self.table.frame[name][rows]
            if nw.get_native_namespace(values) is not own:
                values = nw.new_series(name, values.to_list(), backend=own)
            more.append(values)
        return frame.with_columns(*more).to_native()

    def codes(self, name: str, word: str = "columns") -> tuple[Codes, list[Any]]:
        """The value of each record, as a number, and the values."""
        self.need(name, word)
        if not self._from_subjects(name):
            if name not in self.data.names:
                raise InputError(
                    f"{word}: some subjects have more than one {name}, so every record "
                    f"must say which one. Add the variable {name} to the data."
                )
            return self.data.codes(name, word)
        self._agree(name, word)
        codes, values = self.table.codes(name, word)
        found = np.append(codes, -1)[self._first[self.subject]]
        return np.where(self.subject >= 0, found, -1), values

    def _agree(self, name: str, word: str) -> None:
        """The same variable in both files must hold the same values."""
        if name in self._same or name not in self.data.names:
            return
        self._same.add(name)
        here, mine = self.data.codes(name)
        there, yours = self.table.codes(name)
        at = {text_of(v): i for i, v in enumerate(yours)}
        mine_as = np.array([at.get(text_of(v), -2) for v in mine] + [-1])[here]
        there = np.array([at[text_of(v)] for v in yours] + [-1])[there]  # 50 twice
        theirs = np.append(there, -1)[self._first[self.subject]]
        both = (self.subject >= 0) & (here >= 0) & (theirs >= 0)
        wrong = np.flatnonzero(both & (mine_as != theirs))
        if len(wrong):
            i = int(wrong[0])
            count = len(np.unique(self.subject[wrong]))
            raise InputError(
                f"{word}: {name} stands in both files with different values, for "
                f"{many(count, 'subject')}. Subject {self.person(i)!r} has "
                f"{mine[here[i]]!r} in the data and {yours[theirs[i]]!r} in the "
                "subject data. Rename or remove one of the two variables."
            )

    def repeats(self, name: str, other: str) -> bool:
        """Does a variable of the records only say again what the subject data say?"""
        if self.of_subject(name) or not self._from_subjects(other):
            return False
        here, mine = self.data.codes(name)
        there, yours = self.codes(other)
        both = (self.subject >= 0) & (here >= 0) & (there >= 0)
        pairs = np.unique(np.column_stack([here, there])[both], axis=0)
        return len(pairs) > 1 and all(
            text_of(mine[a]) == text_of(yours[b]) for a, b in pairs
        )

    def origin(self, name: str) -> Data:
        """The file that the values come from."""
        return self.table if self._from_subjects(name) else self.data

    def several(self, rows: Any) -> tuple[Any, int] | None:
        """The subject with the most of these records, if one has more than one."""
        _, first, often = np.unique(
            self.subject[rows], return_index=True, return_counts=True
        )
        if len(first) == len(rows):
            return None
        return self.person(int(rows[first[often.argmax()]])), int(often.max())

    def one_of_equal(self, rows: Any, names: Iterable[str], step: str) -> Any:
        """One record of each subject who has the value of ``per_subject=`` in several.

        ``names``: the variables that the step uses. They must be the same in these
        records, or the order of the data would decide which one counts.
        """
        if self.pick is None:
            return rows
        _, first, own = np.unique(
            self.subject[rows], return_index=True, return_inverse=True
        )
        for name in names:
            codes = self.codes(name)[0][rows]
            unlike = np.flatnonzero(codes != codes[first][own])
            if len(unlike):
                raise InputError(
                    f"{step}: subject {self.person(int(rows[unlike[0]]))!r} has "
                    f"several records with the chosen value of {self.pick[0]}, and "
                    f"{name} differs in them. Choose one record with where= or "
                    "row_groups=."
                )
        return rows[np.sort(first)]

    def person(self, record: int) -> Any:
        if self.people.id is None:
            return f"row {int(self.subject[record]) + 1}"
        return self.table.codes(self.people.id)[1][int(self.subject[record])]

    def floats(self, name: str, word: str) -> Floats:
        if name not in self._floats:
            self._floats[name] = self._read_floats(name, word)
        return self._floats[name]

    def _read_floats(self, name: str, word: str) -> Floats:
        data = self.origin(name)
        if data.is_date(name):
            return np.zeros(self.data.count)
        data.no_text(
            name, word, " For the number of subjects with each value write "
            f".add_count({name!r}).",
        )  # fmt: skip
        codes, values = self.codes(name, word)
        numbers = np.array([*map(float, values), np.nan])
        return numbers[codes]

    # ---- conditions

    def meets(self, rules: Rules | None, word: str) -> Mask:
        """The records that meet all conditions."""
        out = np.ones(self.data.count, bool)
        if rules is None:
            return out
        if not isinstance(rules, Mapping):
            self.data.where(rules, word)  # stops, and shows the dictionary
        for name, want in rules.items():
            self.codes(self.need(name, word), word)
            data = self.origin(name)
            mask = data.where({name: want}, word, tell=False)
            if data is not self.data:
                mask = np.append(mask, False)[self._first[self.subject]]
                mask &= self.subject >= 0
            out &= mask
        return out

    def _table_filter(self, rules: Rules) -> Mask:
        """``where=`` of the table filters records. It must not look as if it set N."""
        out = self.meets(rules, "where=")
        for name in rules:
            if not self.of_subject(name):
                continue
            mask = self.meets({name: rules[name]}, "where=")
            if (mask | (self.subject < 0)).all():
                continue  # it holds for every subject, so N is right
            if self.table.weighed or self.people.counts_rows:
                line = filter_line(self.table, name, rules[name], mask)
                all_, word = ("records", "count_rows=True") if (
                    self.people.counts_rows) else ("persons", "weight=")  # fmt: skip
                raise InputError(
                    f"where=: {name} says who is counted, and where= in table() "
                    f"filters records only, so N would still count all {all_}. With "
                    f"{word} filter the data frame first{line}. To count only them in "
                    "one row, write the same where= in add_count() or add_summary()."
                )
            if self.people.single:
                id = self.people.id
                who = f"id={id!r}" if id else "one_row_per_subject=True"
                raise InputError(
                    f"where=: {name} says who is counted, and where= in table() "
                    "filters records only, so N would still count all subjects. To "
                    f"count other subjects write ts.subject_data(data, {who}, "
                    f"where={{{name!r}: {rules[name]!r}}}).table(). To count only them "
                    "in one row, write the same where= in add_count() or add_summary()."
                )
            raise InputError(
                f"where=: {name} is a variable of the subject data, and where= in "
                "table() filters records only, so N would still count all "
                f"subjects. To count other subjects in N, write where={{{name!r}: "
                f"{rules[name]!r}}} in ts.subject_data(). To count only them in "
                "one row, write the same where= in add_count() or add_summary()."
            )
        return out

    def allows(self, name: str, label: str, want: Any) -> bool:
        """Can a record with this value of a split meet the condition ``want``?"""
        key = name, label, id(want)
        if key not in self._allowed:
            self._allowed[key] = self._can_meet(name, label, want), want
        return self._allowed[key][0]

    def _can_meet(self, name: str, label: str, want: Any) -> bool:
        cut = self.cuts(name, "where=").get(label)
        if cut is None:  # a total, or a value of another part
            return True
        if (rows := cut.rows & (self.subject >= 0)).any():
            return bool((rows & self.meets({name: want}, "where=")).any())
        if cut.of_subject and cut.who.any():
            return bool((cut.who & self.table.where({name: want})).any())
        said = self.levels.get(name)  # nobody has it, so only levels= knows it
        own = said.get(label) if isinstance(said, Mapping) else label
        data = self.origin(name)
        wants = [data.in_full(name, plain(one)) for one in as_list(want)]
        return any(can_meet(one, wants) for one in as_list(own))

    def notes_of_empty(self, rules: Rules, rows: Mask) -> Iterator[Note]:
        """``"!=NOT RELATED"`` keeps the empty values. Say how many there are."""
        for name in filter(lambda one: lets_empty(rules[one]), rules):
            count = int((rows & self.kept & (self.codes(name)[0] < 0)).sum())
            for text in self._empty_counted(name, count, "record"):
                yield name, text
        yield from self._notes_of_left_out(rules)

    def _notes_of_left_out(self, rules: Rules) -> Iterator[Note]:
        """Records that a condition leaves out: no limit, or ``f`` in place of F."""
        for name, want in rules.items():
            here = self.subject >= 0
            others = [one for one in (self.where, self.also) if one is not rules]
            for more in ({k: v for k, v in rules.items() if k != name}, *others):
                here &= self.meets(more, "where=")
            found = [*self._spelled_apart(
                name, here, partial(self.meets, {name: want}, "where=")
            )]  # fmt: skip
            if (lost := self.without_limit(name, want)) is not None:
                found += self._limitless(name, want, lost & here)
            yield from ((name, text) for text in found)

    def _spelled_apart(
        self, name: str, rows: Mask, hit: Callable[[], Mask] | None = None
    ) -> Iterator[str]:
        """``F`` and ``f`` of a variable. Of the subjects, also without a record."""
        data, label = self.origin(name), self.label(name)
        if data is not self.data and hit is None:
            everybody = np.ones(data.count, bool)
            yield from spelled_apart(data.codes(name), label, everybody)
            return
        of = self.subject if self.of_subject(name) else None
        unit = "record" if of is None else "subject"
        yield from spelled_apart(self.codes(name), label, rows, unit, hit, of)

    def without_limit(self, name: str, want: Any) -> Mask | None:
        """The records with a value, but without the limit of this condition."""
        data = self.origin(name)
        lost = data.without_limit(name, want)
        if lost is None or data is self.data:
            return None if lost is None else lost & (self.subject >= 0)
        out: Mask = np.append(lost, False)[self._first[self.subject]]
        return out & (self.subject >= 0)

    def _limitless(self, name: str, wants: Any, rows: Mask) -> Iterator[str]:
        who, unit = self.subject[rows], "record"
        if self.of_subject(name):
            who, unit = np.unique(who), "subject"
        data = self.origin(name)
        if len(who):
            yield not_counted(data, name, wants, len(who), unit, self.label(name))

    def _empty_counted(self, name: str, count: int, unit: str) -> Iterator[str]:
        if count:
            is_ = "is" if count == 1 else "are"
            what = f"{many(count, unit)} with a missing value {is_} counted."
            yield f"{self.label(name)}: {what}"

    def notes_of_filters(self) -> Iterator[Note]:
        """The same for ``where=`` of the subject data, the table and the part."""
        rules = {} if self.own_unit else self.people.where
        for name in filter(lambda one: lets_empty(rules[one]), rules):
            empty = self.people.table.codes(name)[0] < 0
            count = len(np.unique(self.people.subject[empty]))
            for text in self._empty_counted(name, count, "subject"):
                yield None, text
        for text in () if self.own_unit else self.people.left_out:
            yield None, text
        for own in (self.where, self.also):
            yield from self.notes_of_empty(own, self.kept)

    # ---- values

    def _usual(self, levels: Mapping[str, Any]) -> dict[str, Any]:
        """Levels that do not fit stop only the tables that use the variable."""
        out = {}
        for name, said in levels.items():
            try:
                out[name] = self._ordered(name, said)
            except InputError as error:
                self._unclear[name] = str(error)
        return out

    def _ordered(self, name: str, said: Any) -> Any:
        """``levels={"AVISIT": "AVISITN"}``: the variable that holds the order."""
        if not isinstance(said, str):
            return with_classes(name, said)
        return order_from((self.data, self.table), name, said)

    def levels_of(self, name: str, word: str = "levels=") -> list[Level]:
        """The values that print, in order. Their codes are those of the records."""
        if name not in self._levels:
            codes, _ = self.codes(name, word)
            levels = levels_of(self.origin(name), name, self.levels)
            if self.ranks.get(name, 0) is not None:  # not with "each"
                _check_overlap(name, levels, self.origin(name).codes(name)[1])
            self._levels[name] = [replace(one, codes=codes) for one in levels]
        return self._levels[name]

    def no_value(self, name: str) -> Level:
        """The records without a value, with a name that no value has."""
        codes, values = self.codes(name)
        label, taken = MISSING, {one.label for one in self.levels_of(name)}
        while label in taken:
            label = f"{label} value"
        return Level(label, np.array([False] * len(values) + [True]), codes)

    def missing(self, name: str) -> str:
        """The text for the records without a value, also one from ``levels=``."""
        named = (one.label for one in self.levels_of(name) if one.hits[-1])
        return next(named, self.no_value(name).label)

    def is_listed(self, name: str) -> bool:
        """Does the user name the values? A variable with the order names none."""
        return name in self.levels and name not in self.by_column

    def prints_all(self, name: str) -> bool:
        """Has a value without a record a row too, such as one with a weight of 0?"""
        return self.is_listed(name) or bool(self.origin(name).unseen(name))

    def unnamed(self, name: str) -> Mask:
        """Records with a value that ``levels=`` does not name."""
        codes, values = self.codes(name)
        known = np.zeros(len(values) + 1, bool)
        for one in self.levels_of(name):
            known |= one.hits
        out: Mask = (codes >= 0) & ~known[codes] & self.kept
        return out

    def has_order(self, name: str) -> bool:
        """Is one value more than another: a grade, but not a term?

        A list of terms in ``levels=`` is no order: it says which rows print.
        """
        data = self.origin(name)
        return (
            data.declared(name) is not None
            or name in self.by_column
            or all(_number(v) is not None for v in data.codes(name)[1])
        )

    # ---- splits

    def cuts(self, name: str, word: str) -> dict[str, Cut]:
        """The values of a variable that splits the table, by their labels."""
        if name not in self._cuts:
            self._cuts[name] = self._make_cuts(name, word)
        return self._cuts[name]

    def _make_cuts(self, name: str, word: str) -> dict[str, Cut]:
        self.need(name, word)
        of_subject, listed = self.of_subject(name), self.prints_all(name)
        everybody = np.ones(self.table.count, bool)
        out: dict[str, Cut] = {}
        if of_subject:
            levels = levels_of(self.table, name, self.levels)
            values = self.table.codes(name)[1]
            _check_overlap(name, levels, values)
            records = self._levels_in_records(name, levels, values, word)
        else:
            levels = records = self.levels_of(name, word)
        kinds = kinds_of(levels)
        for one, own, (kind, parts) in zip(levels, records, kinds, strict=True):
            who = one.mask if of_subject else everybody
            out[one.label] = Cut(
                name, one.label, who, own.mask, of_subject, kind, parts, listed
            )
        if any(one.hits[-1] for one in levels):
            return out
        empty = self.codes(name, word)[0] < 0
        who = self.table.codes(name)[0] < 0 if of_subject else everybody
        if (who if of_subject else empty & self.kept).any():
            if name in self.people.by:
                count = len(np.unique(self.people.subject[who]))
                raise InputError(
                    f"{word}: {many(count, 'subject')} without a value in {name}. "
                    "Nobody can say in which column they belong. Leave them out with "
                    f'where={{{name!r}: "not missing"}} in ts.subject_data(), or fill '
                    "the variable."
                )
            label = self.no_value(name).label
            out[label] = Cut(name, label, who, empty, of_subject, EMPTY)
        return out

    def _levels_in_records(
        self, name: str, levels: list[Level], values: list[Any], word: str
    ) -> list[Level]:
        """The same values, for the records."""
        codes, mine = self.codes(name, word)
        if self.own or self._from_subjects(name):
            return [replace(one, codes=codes) for one in levels]
        if name in self.table.limitless:
            raise InputError(
                f"{word}: some subjects have more than one {name}, so its classes "
                "cannot take a limit from another variable. Calculate a variable with "
                "the classes first."
            )
        spelled = {text_of(v): i for i, v in enumerate(values)}
        place = [spelled.get(text_of(v), -2) for v in mine]
        pairs = {*zip(self.people.subject.tolist(), self.table.codes(name)[0].tolist(),
                      strict=True)}  # fmt: skip
        for i in np.flatnonzero((self.subject >= 0) & (codes >= 0)):
            if (int(self.subject[i]), place[codes[i]]) not in pairs:
                raise InputError(
                    f"{word}: subject {self.person(int(i))!r} has a record with {name} "
                    f"{mine[codes[i]]!r}, and the subject data have no such row."
                )
        hits = [
            np.array([p >= 0 and one.hits[p] for p in place] + [False])
            for one in levels
        ]
        return [
            replace(one, hits=own, codes=codes)
            for one, own in zip(levels, hits, strict=True)
        ]

    def total(self, name: str, label: str, word: str) -> Cut:
        """Everybody who is in one of the values of this variable."""
        cuts = [*self.cuts(name, word).values()]
        if label in self.cuts(name, word):
            raise InputError(
                f"total=: {name} already has a value {label!r}. Write another text."
            )
        who = np.any([one.who for one in cuts], axis=0)
        rows = np.any([one.rows for one in cuts], axis=0)
        names = tuple(one.label for one in cuts)
        return Cut(name, label, who, rows, True, TOTAL, names, True)

    def hides_n(self, name: str) -> bool:
        """Do the records alone hold a variable that has one value for each subject?

        Then it may be the sex, and nobody can say who has no record.
        """
        if name in self.table.names or name not in self.data.names:
            return False
        codes = self.data.codes(name)[0]
        rows = np.flatnonzero(self.kept & (codes >= 0))
        pairs = np.unique(np.stack([self.subject[rows], codes[rows]]), axis=1)
        people, values = (len(np.unique(one)) for one in pairs)
        return values > 1 and pairs.shape[1] == people

    # ---- one value for each subject

    def _rank(self, name: str, said: Any) -> Codes | None:
        """The place of each record in the order. The largest one counts."""
        word = "per_subject="
        codes, values = self.codes(self.need(name, word), word)
        if isinstance(said, str) and said not in PICKS:
            raise InputError(
                f"{word}: write 'highest', 'lowest' or 'each' for {name}, or its "
                f"values in a list, the lowest first, not {said!r}."
            )
        if said == "each":
            return None
        if isinstance(said, str):
            order = self._natural_order(name, values, word, said)
        elif isinstance(said, list | tuple):
            if self._names_classes(name, said):
                self._by_class = True
                return self._place_of_class(name, [*said], word)[codes]
            order = self._written_order(name, values, [*said], word)
        else:
            raise InputError(
                f"{word}: write a text or a list for {name}: "
                f'{{{name!r}: "highest"}}, not {said!r}.'
            )
        place = {v: i for i, v in enumerate(order)}
        # Without None in the list a missing value counts only if there is no other.
        ranks = np.array([place.get(v, -1) for v in [*values, None]], np.int64)
        if said == "lowest":
            ranks = np.where(ranks >= 0, len(order) - ranks, -1)
        out: Codes = ranks[codes]
        return out

    def _names_classes(self, name: str, said: Any) -> bool:
        """Does the list hold classes of ``levels=``, and not the values of the data?"""
        if not self.is_listed(name):
            return False
        texts = {text_of(plain(one)) for one in said}
        if all(text_of(one) in texts for one in self.codes(name)[1]):
            return False
        return any(one.label in texts for one in self.levels_of(name))

    def _place_of_class(self, name: str, said: list[Any], word: str) -> Codes:
        """The place of each value, and of no value, in a list of the classes."""
        classes = {one.label: one.hits for one in self.levels_of(name)}
        texts = [None if plain(one) is None else text_of(plain(one)) for one in said]
        for text in texts:
            if text is not None and text not in classes:
                raise InputError(
                    f"{word}: {name} has no class {text!r}. "
                    + nearest(text, [*classes], "The classes of levels= are")
                )
        if lost := [label for label in classes if label not in texts]:
            raise InputError(
                f"{word}: the list for {name} does not name the class {lost[0]!r}. "
                "Write all classes of levels=, the lowest first."
            )
        out = np.full(len(self.codes(name)[1]) + 1, -1, np.int64)
        for i, text in enumerate(texts):
            if text is None:
                out[-1] = i
            else:
                out[classes[text]] = i
        return out

    def check_one_class(self, name: str, at: Places) -> None:
        """The highest value, 50, can stand beside two limits: then in which class?"""
        if name not in self.origin(name).limitless or self._by_class:
            return
        codes, values = self.codes(name)
        at = at[codes[at] >= 0]
        pairs = np.unique(np.stack([self.subject[at], codes[at]]), axis=1)
        who, often = np.unique(pairs[0], return_counts=True)
        if (often > 1).any():
            one = at[self.subject[at] == who[often > 1][0]][0]
            raise InputError(
                f"per_subject=: Subject {self.person(int(one))!r} has the value "
                f"{text_of(values[codes[one]])} of {name} twice, with different "
                "limits, so it would count in two classes. Choose one of the records "
                "first, such as one visit with where=. Or count the highest class of "
                "each subject: write the classes, the lowest first: per_subject="
                f"{ {name: [one.label for one in self.levels_of(name)]} }."
            )

    def knows_order(self, name: str) -> bool:
        """Do the values themselves say which one is higher: numbers, or dates?"""
        data = self.origin(name)
        return (
            all(_number(v) is not None for v in self.codes(name)[1])
            or data.is_date(name)
            or data.declared(name) is not None
        )

    def is_ordered(self, name: str) -> bool:
        """Has the variable an order that ``sort=`` leaves: a grade, but not a term?

        From ``levels=`` or ``per_subject=``, or from the data: dates, an ordered
        category, or a variable with the numbers of the texts. Numbers alone say
        nothing: 701 may be the name of a site.
        """
        data = self.origin(name)
        return (
            (name in self.levels and not isinstance(self.levels[name], Seen))
            or self.ranks.get(name) is not None
            or data.is_date(name)
            or data.declared(name) is not None
            or data.partner(name) is not None
        )

    def _natural_order(
        self, name: str, values: list[Any], word: str, pick: str = "highest"
    ) -> list[Any]:
        data = self.origin(name)
        if all(_number(v) is not None for v in values):
            return sorted(values, key=lambda v: _number(v) or 0.0)
        if data.is_date(name):
            return sorted(values)
        if (said := data.declared(name)) is not None:
            return [plain(v) for v in said if plain(v) in values]
        shown = sorted(map(text_of, values), key=natural)
        raise InputError(
            f"{word}: {name} is text, so the program cannot know which value is the "
            f"{pick}. From A to Z it holds {', '.join(map(repr, shown[:8]))}. Write "
            f"them in your order, the lowest first: {{{name!r}: [...]}}."
        )

    def _written_order(
        self, name: str, values: list[Any], said: list[Any], word: str
    ) -> list[Any]:
        """The values of the data in this order. ``None`` is the missing value."""
        texts = [None if plain(v) is None else text_of(plain(v)) for v in said]
        known: dict[str | None, Any] = {text_of(v): v for v in values}
        codes = {*map(text_of, self.origin(name).emptied.get(name, ((),))[0])}
        if code := next((x for x in texts if x in codes and x not in known), None):
            new = dict.fromkeys(None if x in codes else v
                                for x, v in zip(texts, said, strict=True))  # fmt: skip
            raise InputError(
                f"{word}: {code!r} of {name} is a missing value, because na_values= "
                "says so. For the missing values write None: "
                f"{word}{ {name: [*new]} }."
            )
        if lost := [text for text in map(text_of, values) if text not in texts]:
            classes = self.levels.get(name)
            if isinstance(classes, Mapping) and {*texts} <= {*map(str, classes)}:
                raise InputError(
                    f"{word}: the list for {name} names classes, and here the value "
                    "itself is chosen, before it gets a class. Write "
                    f"{word}{ {name: 'highest'} }. To choose the worst class, "
                    "calculate a variable with the classes first."
                )
            raise InputError(
                f"{word}: the list for {name} does not name "
                f"{', '.join(map(repr, sorted(lost, key=natural)[:5]))}. Write all "
                "values, the lowest first."
            )
        if (self.codes(name)[0] < 0).any():
            known[None] = None
        return [known[text] for text in dict.fromkeys(texts) if text in known]

    # ---- counts

    @property
    def all(self) -> Chosen:
        return Chosen(self, np.flatnonzero(self.kept))

    def persons(self, who: Mask) -> int:
        """How many subjects these rows of the subject data are: N."""
        return len(np.unique(self.people.subject[who]))

    def who(self, name: str, value: Any) -> Mask:
        """The rows of the subject data with this value, or with its label."""
        if name not in self.table.names:
            raise InputError(
                f"the subject data have no variable {name!r}. Add it to them, with one "
                "value for each subject."
            )
        codes, values = self.table.codes(name)
        text = MISSING if text_of(plain(value)) in ("", "None", "nan") else value
        cuts, said = self.cuts(name, name), text_of(plain(text))
        if said in cuts:
            return cuts[said].who
        for i, one in enumerate(values):
            if text_of(one) == said:
                out: Mask = codes == i
                return out
        raise InputError(
            f"nobody has {said!r} in {name}. " + nearest(said, cuts, "The values are")
        )

    def group(self, names: tuple[str, ...], kind: str, who: Mask) -> Group:
        """A column of the table, as a comparison needs it."""
        members = np.zeros(self.people.count, bool)
        members[self.people.subject[who]] = True
        return Group(names, kind, members)

    @property
    def picked(self) -> str | None:
        """The note about ``per_subject=``."""
        if self.pick is None:
            return None
        name, word = self.pick
        if not isinstance(word, str) and self._is_rising(name, word):
            word = "highest"
        if not isinstance(word, str):
            shown = ", ".join(self._shown_order(name, word))
            what = in_text(self.written(name) or "")
            once = f"once for {what}" if what else "once"
            unit = "class" if self._by_class else "value"
            return (
                f"Each subject is counted {once}, at the last {unit} in this "
                f"order: {shown}."
            )
        return f"Each subject is counted at the {word} level."

    def _is_rising(self, name: str, said: Sequence[Any]) -> bool:
        """Is the list 1, 2, 3, so that "highest" says it?"""
        if not self.knows_order(name) or self._by_class:
            return False
        values, word = self.codes(name)[1], "per_subject="
        ours = self._natural_order(name, values, word)
        return self._written_order(name, values, [*said], word) == ours

    def _shown_order(self, name: str, said: Sequence[Any]) -> list[str]:
        """The values of the user, with the names that ``levels=`` gives them."""
        levels, values = self.levels_of(name), self.codes(name)[1]
        if name in self.origin(name).limitless:
            levels = []  # 50 has no class of its own
        if self._by_class:
            return [EMPTY if plain(one) is None else text_of(one) for one in said]
        order = self._written_order(name, values, [*said], "per_subject=")
        names: dict[Any, str] = {None: EMPTY}
        for one, (kind, _) in zip(levels, kinds_of(levels), strict=True):
            if kind == SINGLE:
                both = zip([*values, None], one.hits, strict=True)
                own = [v for v, hit in both if hit]
                names |= dict.fromkeys(own, one.label)
        shown = [names.get(value, text_of(value)) for value in order]
        # A class joins neighbors. Else only the values themselves say the order.
        joined = [label for label, _ in groupby(shown)]
        if len({*joined}) == len(joined):
            return joined
        return [EMPTY if value is None else text_of(value) for value in order]

    def also_empty(self, at: Places, within: Sequence[str]) -> str | None:
        """Who has a chosen value, and among these records also one without a value.

        ``within``: the variables in which the value is chosen again, such as a visit.
        """
        if self.pick is None:
            return None
        name, said = self.pick
        if not isinstance(said, str) and any(plain(one) is None for one in said):
            return None  # then the list says what it counts as
        which = self._choices(at, within)
        known = self.codes(name)[0][at] >= 0
        twice = np.isin(which, which[known]) & ~known
        count = len(np.unique(self.subject[at[twice]]))
        what = self.label(name).strip() or name
        if not count:
            return None
        return (
            f"{many(count, 'subject')} also {'has' if count == 1 else 'have'} a record "
            f"with a missing value of {what}."
        )

    def _choices(self, at: Places, within: Sequence[str]) -> Codes:
        """A number for each subject and place, where one value is chosen."""
        place = [self.subject[at]]
        for other in within:
            own = np.full(self.data.count, -1)
            for i, cut in enumerate(self.cuts(other, "per_subject=").values()):
                own[cut.rows] = i
            place.append(own[at])
        which: Codes = np.unique(np.stack(place), axis=1, return_inverse=True)[1]
        return which.ravel()

    def higher_class(self, at: Places, within: Sequence[str]) -> str | None:
        """Who has a record in a higher class than the one with the highest value.

        50 beside a limit of 10 is more than 60 beside 30, and 60 is counted. Is the
        first class of ``levels=`` the lowest? The values themselves say it.
        """
        if self.pick is None:
            return None
        name, said = self.pick
        if name not in self.origin(name).limitless:
            return None
        if (lost := self.no_class(name)) is not None:
            at = at[~lost[at]]
        kind = np.full(self.data.count, np.nan)
        for i, one in enumerate(self.levels_of(name)):
            kind[one.mask] = i
        kind, rank = kind[at], np.asarray(self.ranks[name])[at]
        if not (has := ~np.isnan(kind)).any():
            return None
        if np.sum((rank[has] - rank[has].mean()) * kind[has]) < 0:
            kind = -kind
        which = self._choices(at, within)
        top = np.full(len(at), -1, np.int64)
        np.maximum.at(top, which, rank)
        chosen, own = rank == top[which], np.full(len(at), np.nan)
        own[which[chosen]] = kind[chosen]
        count = len(np.unique(self.subject[at[kind > own[which]]]))
        if not count:
            return None
        word = "lowest" if said == "lowest" else "highest"
        return (
            f"{self.label(name).strip() or name}: the {word} value of a subject "
            f"decides its class. {many(count, 'subject')} "
            f"{'has' if count == 1 else 'have'} another record in a "
            f"{'lower' if said == 'lowest' else 'higher'} class, because the limit "
            "differs."
        )

    def notes_of(self, name: str, rows: Mask | None = None) -> list[str]:
        """What ``levels=`` leaves out, and the empty values that it counts.

        ``rows``: the records of one step. ``None``: all of the table.
        """
        notes = [self.lost(name, rows), self._counted_empty(name, rows)]
        kept = self.kept if rows is None else rows
        if (lost := self.no_class(name)) is not None:
            said = self.levels[name]
            wants = [*said.values()] if isinstance(said, Mapping) else said
            wants = [x for one in wants for x in as_list(one)]
            notes += self._limitless(name, wants, lost & kept)
        notes += self.spelled_apart(name, kept)
        return [text for text in notes if text]

    def spelled_apart(self, name: str, rows: Mask) -> Iterator[str]:
        """The note on ``F`` and ``f``. A list in ``levels=`` has both on purpose."""
        if not self.is_listed(name) or isinstance(self.levels[name], Seen):
            yield from self._spelled_apart(name, rows)

    def no_class(self, name: str) -> Mask | None:
        """Records that no class of ``levels=`` takes: their limit is missing."""
        data = self.origin(name)
        if (lost := data.limitless.get(name)) is None:
            return None
        codes, _ = self.codes(name)
        known = np.any([one.hits for one in self.levels_of(name)], axis=0)
        if data is not self.data:
            lost = np.append(lost, False)[self._first[self.subject]]
        out: Mask = lost & (codes >= 0) & ~known[codes]
        return out

    def knows(self, name: str, want: Any = None) -> Mask:
        """The records with a value, and with the limit if the condition needs it."""
        known = self.codes(name)[0] >= 0
        for lost in (self.without_limit(name, want), self.no_class(name)):
            if lost is not None:
                known = known & ~lost
        return known

    def _of_step(self, rows: Mask | None) -> Mask:
        """The rows of the subject data, those of the subjects with these records."""
        if rows is None:
            return np.ones(self.table.count, bool)
        return np.isin(self.people.subject, self.subject[rows])

    def lacks_limit(self, name: str, want: Any = None) -> bool:
        """Does a value not count, because its limit is missing?"""
        known = self.codes(name)[0] >= 0
        return bool((known & ~self.knows(name, want)).any())

    def _counted_empty(self, name: str, rows: Mask | None = None) -> str | None:
        """``{"Other": "!=White"}`` also holds the empty values. Say how many."""
        if not self.is_listed(name):
            return None
        own = [one for one in self.levels_of(name)
               if one.hits[-1] and not _names_empty([one.said])]  # fmt: skip
        if not own:
            return None
        if self.of_subject(name):
            empty = (self.table.codes(name)[0] < 0) & self._of_step(rows)
            subjects = self.people.subject[empty]
        else:
            empty = self.codes(name)[0] < 0
            subjects = self.subject[empty & (self.kept if rows is None else rows)]
        if not (count := len(np.unique(subjects))):
            return None
        who = f"{many(count, 'subject')} with a missing value"
        return (
            f"{own[0].label}: {who} of {self.label(name).strip() or name} "
            f"{'is' if count == 1 else 'are'} counted."
        )

    def mixes_empty(self, name: str) -> str | None:
        """The first class with empty values and others. It has no 100 % of a value."""
        for one in self.levels_of(name):
            if one.hits[-1] and one.hits[:-1].any():
                return one.label
        return None

    def lost(self, name: str, rows: Mask | None = None) -> str | None:
        """The note about values that ``levels=`` leaves out, or only a class holds."""
        if not self.is_listed(name):
            return None
        if self.of_subject(name):
            own = levels_of(self.table, name, self.levels)
            (codes, values), person = self.table.codes(name), self.people.subject
            gone, inside = unnamed(self.table, name, own), only_in_broad(own)[codes]
            kept = self._of_step(rows)
        else:
            own, (codes, values) = self.levels_of(name), self.codes(name)
            person, gone = self.subject, self.unnamed(name)
            inside = only_in_broad(own)[codes] & self.kept
            kept = self.kept if rows is None else rows
        if (limitless := self.origin(name).limitless.get(name)) is not None:
            gone = gone & ~limitless  # another note names them
        out, of = [], f" with another value of {self.label(name)}"
        for head, at in ((LEFT, gone & kept), (NO_PLACE, inside & kept)):
            if at.any():
                found = sorted({text_of(values[c]) for c in codes[at]}, key=natural)
                who = many(len(np.unique(person[at])), "subject")
                what = ", ".join(found[:3]) + ", ..." * (len(found) > 3)
                out.append(f"{head}: {who}{of} ({what}).")
                of = ""
        return " ".join(out) or None


LEFT = "Not shown"
NO_PLACE = "No column or row of their own"
"""Of values that count in a class around others, such as "Any dose", and only there."""


def _said(levels: Any) -> set[str]:
    """The values that ``levels=`` names for a variable. Nobody needs to have them."""
    if isinstance(levels, str):  # a column with the order names no value
        return set()
    many_ = levels.values() if isinstance(levels, Mapping) else levels
    out: set[str] = set()
    for one in many_ if isinstance(many_, Sequence | type({}.values())) else ():
        own = one if isinstance(one, list | tuple | set | frozenset) else [one]
        out |= {text_of(plain(v)) for v in own}
    return out


def lets_empty(want: Any) -> bool:
    """Does ``where=`` keep the empty values, as ``"!=White"`` does?"""
    wants = want if isinstance(want, list | tuple | set) else [want]
    return all(isinstance(x, str) and x[:2] == "!=" and x[2:] for x in wants)


def counts_empty(want: Any) -> bool:
    """Does a condition of ``where=`` count the empty values, in either way?"""
    return lets_empty(want) or _names_empty([want])


def _names_empty(levels: Any) -> bool:
    """Does the user name the empty values, or leave them out?"""
    many_ = levels.values() if isinstance(levels, Mapping) else levels
    return any(plain(x) is None for one in many_ for x in as_list(one))


def _check_overlap(name: str, levels: Sequence[Level], values: list[Any]) -> None:
    """Two classes may share values only if one contains the other."""
    if are_apart(levels):
        return
    for i, one in enumerate(levels):
        for other in levels[i + 1 :]:
            both = one.hits & other.hits
            if not both.any():
                continue
            if contains(one.hits, other.hits) or contains(other.hits, one.hits):
                continue
            shared = [text_of(values[k]) for k in np.flatnonzero(both[:-1])][:3]
            raise InputError(
                f"levels=: {one.label!r} and {other.label!r} of {name} both hold "
                f"{', '.join(shared) or 'the empty values'}, so these subjects would "
                "count twice. Change one of the two. A class may contain a whole other "
                "one."
            )


def unknown_risk(people: People, rules: Rules) -> Iterator[str]:
    """Nobody knows if a subject without a sex can have it. Say how many there are.

    With ``"not missing"`` the user says it.
    """
    table = people.table
    rules = {name: want for name, want in rules.items() if name in table.names}
    out = ~table.where(rules, "at_risk=")
    for name in (x for x in rules if {*map(str, as_list(rules[x]))}.isdisjoint(SAID)):
        empty = people.subject[out & (table.codes(name)[0] < 0)]
        if count := len(np.unique(empty)):
            counts = "counts" if count == 1 else "count"
            yield (
                f"{table.label(name)}: {many(count, 'subject')} with a missing value "
                f"{counts} as not at risk."
            )
