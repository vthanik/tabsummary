"""Who is counted in a cell, and what 100 % is.

A cell stands where several conditions meet: its page, its section, its column and its
row. Each condition is a `Cut`: a set of subjects, which gives N, and a set of records,
which gives the count. The order is always the same: page and section, the filter of
the table, the condition of the row, one value for each subject, and then the count.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from copy import copy
from dataclasses import dataclass, replace
from functools import cached_property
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
    order_from,
    unnamed,
)
from ._names import in_text

Places = NDArray[np.intp]
"""The numbers of some records."""
Rules = Mapping[str, Any]
Rows = Mask | Level
"""Which records: one mark for each, or a value of a column."""

MISSING = NO_VALUE
EMPTY = "missing"
"""The kind of a cut for empty values."""
PICKS = ("highest", "lowest", "each")


@dataclass(frozen=True)
class Cut:
    """One value of a column that splits the table."""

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
    """Conditions on a column of ``per_subject=``: they act on the chosen value."""

    def and_(self, name: str, rows: Rows) -> Chosen:
        """Those that meet one more condition, about the column ``name``."""
        if name in self.records.ranks:
            return replace(self, after=(*self.after, rows))
        return replace(self, at=self.at[rows[self.at]])

    def then(self, rows: Rows) -> Chosen:
        """Those whose chosen value is one of these records."""
        return replace(self, after=(*self.after, rows))

    @cached_property
    def rows(self) -> Places:
        """The records that are left, one value for each subject."""
        at, subject = self.at, self.records.subject
        for rank in self.records.ranks.values():
            if rank is None or not len(at):
                continue
            top = np.full(self.records.people.count, np.iinfo(np.int64).min)
            np.maximum.at(top, subject[at], rank[at])
            at = at[rank[at] == top[subject[at]]]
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
    """The records of a part of the table, each with its subject."""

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
        """``usual``: the levels of the subject data, for all tables with the column."""
        self.people, self.crossover = people, crossover
        self.table = copy(people.table)
        self.table.labels = {**people.table.labels, **(labels or {})}
        self.own_unit = False
        """Are the "subjects" here something else, such as events: ``id=`` of a part?"""
        self.own = data is None
        """Is the subject data itself the source of the records?"""
        self.data = self.table if data is None else copy(data)
        self.data.labels = {**self.table.labels, **self.data.labels, **(labels or {})}
        self._unclear: dict[str, str] = {}
        """Columns whose usual levels do not fit these data, and why. See `need`."""
        said = {k: v for k, v in (levels or {}).items() if self.has(k)}
        ours = {k: v for k, v in (usual or {}).items() if k not in said}
        self.levels = self._usual({k: v for k, v in ours.items() if self.has(k)})
        self.levels |= {k: self._ordered(k, v) for k, v in said.items()}
        self.by_column = {k for k, v in {**ours, **said}.items() if isinstance(v, str)}
        """Columns with another one that holds their order."""
        for name, classes in self.levels.items():
            for one in classes.values() if isinstance(classes, Mapping) else ():
                if isinstance(one, list | tuple):
                    warn_every_number(name, one, "levels=")
        for one in (self.table, self.data):
            one.strict = {k: _said(v) for k, v in self.levels.items()}
        self.subject = people.subject if self.own else people.find(self.data)
        self._same: set[str] = set()
        self._constant: dict[str, bool] = {}
        self._cuts: dict[str, dict[str, Cut]] = {}
        self._allowed: dict[tuple[str, str, int], tuple[bool, Any]] = {}
        self.where = {} if where is None else where
        self.also = {} if also is None else also
        """The filters: of the table, and of the part."""
        known = self.subject >= 0
        self.outside = int((~known).sum())
        """Records of subjects that ``where=`` of the subject data leaves out."""
        self.kept = known & self._table_filter(self.where) & self.meets(also, "where=")
        self._levels: dict[str, list[Level]] = {}
        self._floats: dict[str, Floats] = {}
        self.ranks: dict[str, Codes | None] = {}
        self.pick: tuple[str, Any] | None = None
        """The column of which one value counts, and which: ``("grade", "highest")``, or
        the values in their order."""
        for name, said in (per_subject or {}).items():
            self.ranks[name] = self._rank(name, said)
            if self.ranks[name] is not None:
                self.pick = name, said
        chosen = [name for name, rank in self.ranks.items() if rank is not None]
        if len(chosen) > 1:
            raise InputError(
                f"per_subject=: {chosen[0]} and {chosen[1]} would each choose another "
                "record of a subject. Choose by one column here, and put the rows of "
                f"the other one into a part: .add_part(..., per_subject={{{chosen[1]!r}"
                ": ...})."
            )

    # ---- columns

    def has(self, name: str) -> bool:
        return name in self.table.names or name in self.data.names

    def need(self, name: Any, word: str) -> str:
        if not isinstance(name, str):
            raise InputError(f"{word}: write the name of a column, not {name!r}.")
        if not self.has(name):
            both = copy(self.data)
            both.names = [*dict.fromkeys([*self.data.names, *self.table.names])]
            both.need(name, word)
        if name in self._unclear:
            raise InputError(self._unclear[name])
        return name

    @property
    def counts_records(self) -> bool:
        """Is each record counted for itself, ``id="row"``?"""
        return self.own_unit or self.people.id is None

    def label(self, name: str) -> str:
        return (self.data if name in self.data.names else self.table).label(name)

    def written(self, name: str) -> str | None:
        """The label that the user wrote for a column, if there is one."""
        return (self.data if name in self.data.names else self.table).labels.get(name)

    def of_subject(self, name: str) -> bool:
        """Is it a column of the subjects, with one value for each of them?"""
        if name not in self.table.names:
            return False
        return self._is_constant(name) or self.crossover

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
        """The records of these subjects, with the columns of the subject data."""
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
                    f"must say which one. Add the column {name} to the data."
                )
            return self.data.codes(name, word)
        self._agree(name, word)
        codes, values = self.table.codes(name, word)
        found = np.append(codes, -1)[self._first[self.subject]]
        return np.where(self.subject >= 0, found, -1), values

    def _agree(self, name: str, word: str) -> None:
        """The same column in both files must hold the same values."""
        if name in self._same or name not in self.data.names:
            return
        self._same.add(name)
        here, mine = self.data.codes(name)
        there, yours = self.table.codes(name)
        at = {text_of(v): i for i, v in enumerate(yours)}
        mine_as = np.array([at.get(text_of(v), -2) for v in mine] + [-1])[here]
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
                "subject data. Rename or remove one of the two columns."
            )

    def repeats(self, name: str, other: str) -> bool:
        """Does a column of the records only say again what the subject data say?"""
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
            mask = data.where({name: want}, word)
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
            if self.people.single:
                who = f"id={self.people.id or 'row'!r}"
                raise InputError(
                    f"where=: {name} says who is counted, and where= in table() "
                    "filters records only, so N would still count all subjects. To "
                    f"count other subjects write ts.subject_data(data, {who}, "
                    f"where={{{name!r}: {rules[name]!r}}}).table(). To count only them "
                    "in one row, write the same where= in add_count() or add_summary()."
                )
            raise InputError(
                f"where=: {name} is a column of the subject data, and where= in "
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
        return any(can_meet(one, want) for one in as_list(own))

    def notes_of_empty(self, rules: Rules, rows: Mask) -> Iterator[str]:
        """``"!=NOT RELATED"`` keeps the empty values. Say how many there are."""
        for name in filter(lambda one: _lets_empty(rules[one]), rules):
            count = int((rows & self.kept & (self.codes(name)[0] < 0)).sum())
            yield from self._empty_counted(name, count, "record")

    def _empty_counted(self, name: str, count: int, unit: str) -> Iterator[str]:
        if count:
            is_ = "is" if count == 1 else "are"
            what = f"{many(count, unit)} with a missing value {is_} counted."
            yield f"{self.label(name)}: {what}"

    def notes_of_filters(self) -> Iterator[str]:
        """The same for ``where=`` of the subject data, the table and the part."""
        rules = {} if self.own_unit else self.people.where
        for name in filter(lambda one: _lets_empty(rules[one]), rules):
            empty = self.people.table.codes(name)[0] < 0
            count = len(np.unique(self.people.subject[empty]))
            yield from self._empty_counted(name, count, "subject")
        for own in (self.where, self.also):
            yield from self.notes_of_empty(own, self.kept)

    # ---- values

    def _usual(self, levels: Mapping[str, Any]) -> dict[str, Any]:
        """Levels that do not fit stop only the tables that use the column."""
        out = {}
        for name, said in levels.items():
            try:
                out[name] = self._ordered(name, said)
            except InputError as error:
                self._unclear[name] = str(error)
        return out

    def _ordered(self, name: str, said: Any) -> Any:
        """``levels={"AVISIT": "AVISITN"}``: the column that holds the order."""
        if not isinstance(said, str):
            return said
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
        """Does the user name the values? A column with the order names none."""
        return name in self.levels and name not in self.by_column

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
        """The values of a column that splits the table, by their labels."""
        if name not in self._cuts:
            self._cuts[name] = self._make_cuts(name, word)
        return self._cuts[name]

    def _make_cuts(self, name: str, word: str) -> dict[str, Cut]:
        self.need(name, word)
        of_subject, listed = self.of_subject(name), self.is_listed(name)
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
                    "the column."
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
        """Everybody who is in one of the values of this column."""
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
        """Do the records alone hold a column that has one value for each subject?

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
            order = self._written_order(name, values, [*said], word)
        else:
            raise InputError(
                f"{word}: write a text or a list for {name}: "
                f'{{{name!r}: "highest"}}, not {said!r}.'
            )
        place = {v: i for i, v in enumerate(order)}
        ranks = np.array([place[v] for v in values] + [-1], np.int64)
        if said == "lowest":
            ranks = np.where(ranks >= 0, len(order) - ranks, -1)
        out: Codes = ranks[codes]
        return out

    def knows_order(self, name: str) -> bool:
        """Do the values themselves say which one is higher: numbers, or dates?"""
        data = self.origin(name)
        return (
            all(_number(v) is not None for v in self.codes(name)[1])
            or data.is_date(name)
            or data.declared(name) is not None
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
        texts = [text_of(plain(v)) for v in said]
        known = {text_of(v): v for v in values}
        if lost := [text for text in known if text not in texts]:
            raise InputError(
                f"{word}: the list for {name} does not name "
                f"{', '.join(map(repr, sorted(lost, key=natural)[:5]))}. Write all "
                "values, the lowest first."
            )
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
                f"the subject data have no column {name!r}. Add it to them, with one "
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
            return (
                f"Each subject is counted {once}, at the last value in this "
                f"order: {shown}."
            )
        return f"Each subject is counted at the {word} level."

    def _is_rising(self, name: str, said: Sequence[Any]) -> bool:
        """Is the list 1, 2, 3, so that "highest" says it?"""
        if not self.knows_order(name):
            return False
        values, word = self.codes(name)[1], "per_subject="
        ours = self._natural_order(name, values, word)
        return self._written_order(name, values, [*said], word) == ours

    def _shown_order(self, name: str, said: Sequence[Any]) -> list[str]:
        """The values of the user, with the names that ``levels=`` gives them."""
        levels, values = self.levels_of(name), self.codes(name)[1]
        order = self._written_order(name, values, [*said], "per_subject=")
        names: dict[Any, str] = {}
        for one, (kind, _) in zip(levels, kinds_of(levels), strict=True):
            if kind == SINGLE:
                own = [v for v, hit in zip(values, one.hits[:-1], strict=True) if hit]
                names |= dict.fromkeys(own, one.label)
        shown = [names.get(value, text_of(value)) for value in order]
        # A class joins neighbors. Else only the values themselves say the order.
        joined = [label for label, _ in groupby(shown)]
        return joined if len({*joined}) == len(joined) else [*map(text_of, order)]

    def notes_of(self, name: str) -> list[str]:
        """What ``levels=`` leaves out, and the empty values that it counts."""
        notes = [self.lost(name), self._counted_empty(name)]
        return [text for text in notes if text]

    def _counted_empty(self, name: str) -> str | None:
        """``{"Other": "!=White"}`` also holds the empty values. Say how many."""
        if not self.is_listed(name) or _names_empty(self.levels[name]):
            return None
        own = [one for one in self.levels_of(name) if one.hits[-1]]
        if not own:
            return None
        if self.of_subject(name):
            subjects = self.people.subject[self.table.codes(name)[0] < 0]
        else:
            subjects = self.subject[(self.codes(name)[0] < 0) & self.kept]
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

    def lost(self, name: str) -> str | None:
        """The note about values that ``levels=`` leaves out."""
        if not self.is_listed(name):
            return None
        if self.of_subject(name):
            own = levels_of(self.table, name, self.levels)
            gone = unnamed(self.table, name, own)
            subjects, codes = self.people.subject[gone], self.table.codes(name)
        else:
            gone = self.unnamed(name)
            subjects, codes = self.subject[gone], self.codes(name)
        if not gone.any():
            return None
        found = sorted({text_of(codes[1][c]) for c in codes[0][gone]}, key=natural)
        more = ", ..." if len(found) > 3 else ""
        return (
            f"Not shown: {many(len(np.unique(subjects)), 'subject')} with another "
            f"value of {self.label(name)} ({', '.join(found[:3])}{more})."
        )


def _said(levels: Any) -> set[str]:
    """The values that ``levels=`` names for a column. Nobody needs to have them."""
    if isinstance(levels, str):  # a column with the order names no value
        return set()
    many_ = levels.values() if isinstance(levels, Mapping) else levels
    out: set[str] = set()
    for one in many_ if isinstance(many_, Sequence | type({}.values())) else ():
        own = one if isinstance(one, list | tuple | set | frozenset) else [one]
        out |= {text_of(plain(v)) for v in own}
    return out


def _lets_empty(want: Any) -> bool:
    """Does ``where=`` keep the empty values, as ``"!=White"`` does?"""
    wants = want if isinstance(want, list | tuple | set) else [want]
    return all(isinstance(x, str) and x[:2] == "!=" and x[2:] for x in wants)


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
