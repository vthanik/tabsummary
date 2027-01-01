"""Who is counted, and in which group.

A group is a set of subjects from the first reading on. So a subject that is in two
groups that were joined counts once, and nobody is lost when two groups get the
same name.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from copy import copy
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

import numpy as np

from ._data import Codes, Data, Mask, plain, same_value, text_of
from ._errors import InputError, nearest
from ._names import in_text, is_code

if TYPE_CHECKING:
    from ._ask import Ask

SINGLE, JOINED, TOTAL = "single", "joined", "total"
NO_VALUE = "Missing"
"""The name of the empty values."""


@dataclass(frozen=True)
class Level:
    """One name in a table, and the values of the data that it stands for."""

    label: str
    hits: Mask
    """For each different value of the column; the last one is "no value"."""
    codes: Codes

    @property
    def mask(self) -> Mask:
        """The rows of the data."""
        out: Mask = self.hits[self.codes]
        return out

    def __getitem__(self, rows: Any) -> Mask:
        """Do these rows have it? ``mask`` holds all rows, and this only those."""
        out: Mask = self.hits[self.codes[rows]]
        return out


def natural(value: Any) -> list[tuple[int, float, str]]:
    """Sort as people do: ``<65`` before ``65``, ``Week 4`` before ``Week 12``."""
    text = str(value)
    sign = -1 if text[:1] in "<≤" else 1 if text[:1] in ">≥" else 0
    bare = text.lstrip("<>=≤≥ ") if sign else text
    out: list[tuple[int, float, str]] = []
    for part in re.split(r"(\d+(?:\.\d+)?)", bare):
        if part and part[0].isdigit():
            out += [(0, float(part), ""), (0, sign, "")]
        elif part:
            out.append((1, 0.0, part.casefold()))
    return [*out, (2, 0.0, text)]


def levels_of(
    data: Data, name: str, levels: Mapping[str, Any] | None = None
) -> list[Level]:
    """The names of a column in order.

    First what ``levels=`` says; then the order that the column itself has; then a
    number column with the same name and N or NUM; then from A to Z.
    """
    codes, values = data.codes(name, "levels=")
    want = (levels or {}).get(name)
    if isinstance(want, str):
        want = order_from([data], name, want)
    turned: Mapping[Any, Any] = {}
    spots = {v: i for i, v in enumerate(values)} if want is None else None
    if want is None:
        want = [*_own_levels(data, name, values).items()]
    elif isinstance(want, Mapping):
        turned = want
        want = [(str(k), v) for k, v in want.items()]
    elif isinstance(want, list | tuple):
        want = _with_names(want)
    else:
        raise InputError(
            f"levels=: write a list for {name}, or a dictionary with your text first: "
            f'{{"{name}": {{"Women": "F", "Men": "M"}}}}.'
        )
    if not want and name in (levels or {}):
        raise InputError(f"levels=: the list for {name} is empty.")
    out = []
    listed: set[str] = set()
    if spots is None:
        for _, meant in want:
            own = isinstance(meant, list | tuple | set | frozenset)
            listed |= {text_of(one) for one in (meant if own else [meant])}
    for label, meant in want:
        several = isinstance(meant, list | tuple | set | frozenset)
        hits = np.zeros(len(values) + 1, bool)
        if spots is None:
            keep = data.without(name, meant, "levels=")
            hits = hits if keep is None else keep
            meant = meant if keep is None else []
            several |= keep is not None
        for one in meant if several else [meant]:
            if spots is None:
                hits |= data._hits(
                    name, plain(one), values, "levels=", quiet=True,
                    so="its row shows 0", listed=listed,
                )  # fmt: skip
            elif one in spots:  # its own values, so there is nothing to search
                hits[spots[one]] = True
        out.append(Level(label, hits, codes))
    if turned and not any(one.hits.any() for one in out):
        _check_not_turned(name, turned, values)
    names = [one.label for one in out]
    if len(set(names)) < len(names):
        twice = next(n for n in names if names.count(n) > 1)
        raise InputError(
            f"levels=: {twice!r} is listed twice for {name}. To join two values write "
            f"{{{twice!r}: [first, second]}}."
        )
    return out


def _own_levels(data: Data, name: str, values: list[Any]) -> dict[str, list[Any]]:
    """By name of a level the values of the data, in order, without ``levels=``."""
    if data.is_yes_no(name):
        return {"Yes": [True], "No": [False]}
    out: dict[str, list[Any]] = {}
    for value in _order(data, name, values):  # "1" and 1, or "A" and "A ", are one
        out.setdefault(text_of(value), []).append(value)
    return out


def values_by_level(data: Data, name: str) -> dict[str, list[Any]]:
    """The values of the data that each level of a column stands for."""
    values = data.codes(name, "levels=")[1]
    spots = {v: i for i, v in enumerate(values)}
    return {
        label: sorted((v for v in many if v in spots), key=spots.__getitem__)
        for label, many in _own_levels(data, name, values).items()
    }


def _with_names(values: Sequence[Any]) -> list[tuple[str, Any]]:
    """The values of a list with their own texts. ``None`` is called "Missing"."""
    texts = {text_of(v) for v in values if plain(v) is not None}
    empty = NO_VALUE if NO_VALUE not in texts else f"{NO_VALUE} value"
    return [(empty if plain(v) is None else text_of(v), v) for v in values]


def order_from(frames: Sequence[Data], name: str, said: str) -> list[Any]:
    """``levels={"AVISIT": "AVISITN"}``: the values, sorted by another column."""
    for column in (name, said):
        if not any(column in data.names for data in frames):
            known = dict.fromkeys(n for data in frames for n in data.names)
            raise InputError(
                f"levels=: write a list for {name}, or a dictionary with your text "
                f'first: {{"{name}": {{"Women": "F", "Men": "M"}}}}. Another column '
                f"can sort it too, but there is no column {column!r}. "
                f"{nearest(column, known)}"
            )
    data = next((d for d in frames if {name, said} <= {*d.names}), None)
    if data is None:
        raise InputError(
            f"levels=: {name} and {said} must stand in the same data frame."
        )
    codes, values = data.codes(name)
    order, numbers = data.codes(said)
    found: dict[Any, set[Any]] = {}
    for i, j in {*zip(codes.tolist(), order.tolist(), strict=True)}:
        if i >= 0:
            found.setdefault(values[i], set()).add(numbers[j] if j >= 0 else None)
    for value, own in found.items():
        if len(own) != 1 or own == {None}:
            what = "no value" if own == {None} else f"{len(own)} values"
            raise InputError(
                f"levels=: {value!r} of {name} has {what} in {said}, so its place "
                f"is not clear. Write a list: levels={{{name!r}: [...]}}."
            )
    places = {value: next(iter(own)) for value, own in found.items()}
    if all(isinstance(place, int | float) for place in places.values()):
        return sorted(places, key=lambda v: (places[v], natural(v)))
    return sorted(places, key=lambda v: natural(places[v]))


def _check_not_turned(name: str, want: Mapping[Any, Any], values: list[Any]) -> None:
    """``{"F": "Women"}`` in place of ``{"Women": "F"}`` would count nobody."""
    if any(same_value(v, plain(k)) for v in values for k in want):
        right = {v: k for k, v in want.items() if isinstance(v, str | int | float)}
        raise InputError(
            f"levels=: no value of {name} fits. In the dictionary your text stands "
            f"first, then the value of the data: {{{name!r}: {right}}}."
        )


def _order(data: Data, name: str, values: list[Any]) -> list[Any]:
    declared = data.declared(name)
    if declared is not None:
        return [v for v in declared if v is not None]
    values = [v for v in data.categories(name) or values if v is not None]
    if all(isinstance(v, int | float) for v in values):
        return sorted(values)
    pairs = data.partner(name)
    if pairs is not None:
        known = sorted(pairs, key=lambda v: (pairs[v], natural(v)))
        return known + [v for v in values if v not in pairs]
    return sorted(values, key=natural)


def unnamed(data: Data, name: str, levels: Sequence[Level]) -> Mask:
    """Rows with a value that no level names."""
    codes, values = data.codes(name)
    known = np.zeros(len(values) + 1, bool)
    for one in levels:
        known |= one.hits
    out: Mask = (codes >= 0) & ~known[codes]
    return out


def contains(a: Mask, b: Mask) -> bool:
    return not (b & ~a).any()


def are_apart(levels: Sequence[Level]) -> bool:
    """Does each value belong to one level? So it is without classes."""
    often = np.zeros(len(levels[0].hits) if levels else 0, int)
    for one in levels:
        often += one.hits
    return not (often > 1).any()


def kinds_of(levels: Sequence[Level]) -> list[tuple[str, tuple[str, ...]]]:
    """A class that contains other ones, such as "Any dose", is no group of its own."""
    if are_apart(levels):
        return [(SINGLE, (one.label,)) for one in levels]
    out = []
    for one in levels:
        inside = tuple(
            other.label
            for other in levels
            if other is not one
            and other.hits.any()
            and contains(one.hits, other.hits)
            and one.hits.sum() > other.hits.sum()
        )
        out.append((JOINED, inside) if inside else (SINGLE, (one.label,)))
    return out


def many(count: int, what: str) -> str:
    """``"1 subject"``, ``"2 subjects"``."""
    return f"{count} {what}{'' if count == 1 else 's'}"


def not_shown(
    ask: Ask, name: str, levels: Sequence[Level], rows: Mask, label: str,
    section: str = "", also: Mask | None = None,
) -> str | None:  # fmt: skip
    """The note for values that ``levels=`` does not name.

    ``section``: the block of the table that the rows are in. ``also``: rows with a
    value that it names only below another row.
    """
    data = ask.data
    other = rows & unnamed(data, name, levels)
    if also is not None:
        other = other | (rows & also)
    if not other.any():
        return None
    codes, values = data.codes(name)
    found = sorted({text_of(values[c]) for c in np.unique(codes[other])}, key=natural)
    if data.is_number(name):  # nobody reads the values of a measurement here
        found = [f"{float(x):.4g}" for x in found] if len(found) <= 5 else []
    what = ", ".join(found[:3]) + ", ..." * (len(found) > 3)
    what = f" ({what})" if what else ""
    count = ask.who(other, records=True)
    where = f" ({section})" if section else ""
    return f"Not shown{where}: {count} with another value of {in_text(label)}{what}."


def _check_words(levels: Any, total: Any) -> None:
    if levels is not None and not isinstance(levels, Mapping):
        raise InputError('levels=: write {"sex": ["female", "male"]}.')
    if not isinstance(total, bool | str) or total == "":
        raise InputError(f"total=: write True, or the heading as text, not {total!r}.")


@dataclass(frozen=True)
class Group:
    """One column of the table."""

    names: tuple[str, ...]
    """From the outer heading to the inner one."""
    kind: str
    members: Mask
    """For each subject."""
    parts: tuple[str, ...] = ()
    """The groups of the data that it consists of."""

    @property
    def key(self) -> str:
        return " | ".join(self.names)

    @property
    def count(self) -> int:
        return int(self.members.sum())


class People:
    """The subjects: their number, their groups, and how other tables find them."""

    single = False
    """Do they come from ``ts.table(data)``, without ``ts.subject_data``?"""

    def __init__(
        self,
        table: Data,
        *,
        id: str | None = None,
        by: str | Sequence[str] | None = None,
        where: Mapping[str, Any] | None = None,
        also: Mapping[str, Any] | None = None,
        levels: Mapping[str, Any] | None = None,
        total: bool | str = False,
    ) -> None:
        self.id = id
        self.by = [by] if isinstance(by, str) else [*(by or ())]
        if len(self.by) > 2:
            raise InputError("by=: at most two columns, the outer heading first.")
        if len(set(self.by)) < len(self.by):
            raise InputError(f"by=: {self.by[0]} is listed twice.")
        _check_words(levels, total)
        for one in self.by:
            table.need(one, "by=")
        if id is not None:
            table.need(id, "id=")
        self.everybody = table
        self.where = where or {}
        keep = table.where(where) & table.where(also)
        self.notes: list[str] = []
        self.table = table.keep(keep)
        if where and self.table is not table:
            self.table.before = (table, where)
        self.levels = dict(levels or {})
        self._index(id)
        self.groups = self._make_groups(total)

    # ---- subjects

    def _index(self, id: str | None) -> None:
        if id is None:
            self.subject = np.arange(self.table.count)
            self.count = self.table.count
            self.position: dict[Any, int] = {}
            return
        codes, values = self.table.codes(id, "id=")
        if (codes < 0).any():
            raise InputError(
                f"id=: {id} is empty in {many(int((codes < 0).sum()), 'row')} of the "
                "subjects."
            )
        self.subject, self.count = codes, len(values)
        self.position = {v: i for i, v in enumerate(values)}

    @property
    def twice(self) -> bool:
        """Does a subject have more than one row?"""
        return self.count < self.table.count

    def check_one_row(self) -> None:
        """For `ts.subject_data`: one row for each subject."""
        if not self.twice:
            return
        codes, ids = self.table.codes(str(self.id))
        often = np.bincount(codes[codes >= 0]) > 1
        more = sorted(str(ids[i]) for i in np.flatnonzero(often))
        raise InputError(
            f"The data must have one row for each subject, but {len(more)} "
            f"{'has' if len(more) == 1 else 'have'} more: {', '.join(more[:3])}"
            f"{', ...' if len(more) > 3 else ''}. Keep one row for each {self.id}. "
            "If each subject had several treatments one after the other, write "
            "crossover=True."
        )

    # ---- groups

    def _make_groups(self, total: bool | str) -> list[Group]:
        everybody = np.ones(self.count, bool)
        if not self.by:
            return [Group(("All",), TOTAL, everybody)]
        self.by_levels = [levels_of(self.table, b, self.levels) for b in self.by]
        for name, levels in zip(self.by, self.by_levels, strict=True):
            other = self._members(unnamed(self.table, name, levels))
            none = self._members(self.table.codes(name)[0] < 0)
            shown = np.zeros(self.count, bool)
            for one in levels:
                shown |= self._members(one.mask)
            if self.count and not shown.any() and not other.any():
                raise InputError(f"by=: {name} is empty for all subjects.")
            label = in_text(self.table.label(name))
            words = (f"with another value of {label}", f"with missing {label}")
            if is_code(self.table, name):
                words = ("in other groups", "without a group")
            for lost, what in zip((other, none & ~other), words, strict=True):
                if gone := int((lost & ~shown).sum()):
                    self.notes.append(f"Excluded: {many(gone, 'subject')} {what}.")
        kinds = [kinds_of(levels) for levels in self.by_levels]
        outer: list[tuple[str, str, Mask, tuple[str, ...]]] = [
            (one.label, kind, one.mask, inside)
            for one, (kind, inside) in zip(self.by_levels[0], kinds[0], strict=True)
        ]
        if self.twice:
            self.moving = [
                name
                for name, own in zip(self.by, self.by_levels, strict=True)
                if self._in_two(unnamed(self.table, name, own), own).any()
            ]
        known = {label: mask for label, _, mask, _ in outer}
        if total:
            label = total if isinstance(total, str) else "Total"
            if label in known:
                raise InputError(
                    f"total=: there is already a group {label!r}. "
                    "Write another name: total='All'."
                )
            anybody = np.zeros(self.table.count, bool)
            for mask in known.values():
                anybody |= mask
            outer.append((label, TOTAL, anybody, tuple(known)))
        if not outer:
            raise InputError(
                f"by=: nobody is left to count, so {self.by[0]} has no groups. For an "
                "empty table name them in levels=."
            )
        if len(self.by) == 1:
            return [
                Group((label,), kind, self._members(mask), parts)
                for label, kind, mask, parts in outer
            ]
        # Both values stand in one row: period 1 with 50 mg, not period 1 and, in
        # another period, 50 mg
        return [
            Group((label, one.label), kind if own == SINGLE else own,
                  self._members(mask & one.mask), parts)
            for label, kind, mask, parts in outer
            for one, (own, _) in zip(self.by_levels[1], kinds[1], strict=True)
        ]  # fmt: skip

    def _in_two(self, other: Mask, levels: Sequence[Level]) -> Mask:
        """The subjects with two values. ``other``: rows whose value is not named."""
        each = [self._members(rows) for rows in (*(o.mask for o in levels), other)]
        out: Mask = np.sum(each, axis=0) > 1
        return out

    moving: Sequence[str] = ()
    """The columns of ``by=`` with two values for a subject, as in a crossover."""

    before: People | None = None
    """The same subjects as ``ts.subject_data`` has them, if this call regroups them."""

    @property
    def places(self) -> dict[str, int]:
        """The place of each group among all groups of the data, by its heading.

        Figures take the color from it. So a group keeps its color when ``where=`` or
        ``levels=`` leaves another one out.
        """
        names = [", ".join(g.names) for g in self.groups]
        if self.before is not None and {*names} <= {*(old := self.before.places)}:
            return old
        order = [self._order(name) for name in self.by]
        out = {}
        for g, name in zip(self.groups, names, strict=True):
            place = 0
            for own, label in zip(order, g.names, strict=False):
                own.setdefault(label, max(own.values(), default=-1) + 1)
                place = place * len(own) + own[label]
            out[name] = place
        return out

    def _order(self, name: str) -> dict[str, int]:
        """The levels of a column in the whole table. An own order of the user wins."""
        known = levels_of(self.everybody, name)
        said = levels_of(self.everybody, name, self.levels)
        at = [[i for i, k in enumerate(known) if (k.hits & v.hits).any()] for v in said]
        firsts = [i[0] if i else -1 for i in at]
        if firsts and firsts[0] >= 0 and firsts == sorted({*firsts}):
            return {v.label: i for v, i in zip(said, firsts, strict=True)}
        return {v.label: i for i, v in enumerate(said)}

    def _members(self, rows: Mask) -> Mask:
        out = np.zeros(self.count, bool)
        out[self.subject[rows]] = True
        return out

    def only(self, subjects: Mask) -> People:
        """The same groups, with a part of the subjects."""
        new = object.__new__(People)
        new.__dict__.update(self.__dict__)
        new.groups = [replace(g, members=g.members & subjects) for g in self.groups]
        return new

    def named(self, labels: Mapping[str, str]) -> People:
        """The same groups, with other names for the columns."""
        new = object.__new__(People)
        new.__dict__.update(self.__dict__)
        new.table = copy(self.table)
        new.table.labels = {**self.table.labels, **labels}
        return new

    def group(self, heading: str) -> Group:
        """The group that ``to=`` of a figure names, as the figure writes it."""
        known = {", ".join(g.names): g for g in self.groups}
        if heading not in known:
            raise InputError(
                f"to=: there is no group {heading!r}. "
                + nearest(heading, known, "The groups are")
            )
        return known[heading]

    # ---- rows of another table

    def rows(self, data: Data, id: str | None = None) -> Rows:
        """Find the subject and the groups of every row of ``data``."""
        if data is self.table:
            return Rows(self, data, self.subject, self._row_groups(data, self.subject))
        subject = self.find(data, id)
        return Rows(self, data, subject, self._row_groups(data, subject))

    def find(self, data: Data, id: str | None = None) -> Codes:
        """The number of the subject of every row. -1: ``where=`` leaves it out."""
        id = id or self.id
        if id is None or self.id is None:
            raise InputError(
                "id=: name the column with the subject. "
                "Both tables must have it, so that they fit together."
            )
        if id == self.id and id not in data.names:
            raise InputError(self._other_id(data))
        codes, values = data.codes(id, "id=")
        position = np.array([self.position.get(v, -1) for v in values] + [-1])
        subject = position[codes]
        if (codes < 0).any():
            raise InputError(
                f"id=: {id} is empty in {many(int((codes < 0).sum()), 'row')} of the "
                "data. Write whose rows they are, or leave them out."
            )
        self._check_unknown(values, position[:-1], id)
        return subject

    def _other_id(self, data: Data) -> str:
        """The records name the subject in another way: find the column with the ids."""
        known = {*self.everybody.codes(str(self.id))[1]}
        shared = {n: len(known.intersection(data.codes(n)[1])) for n in data.names}
        best = max(shared, key=lambda n: shared[n], default="...")
        new = f'{{"{best if shared.get(best) else "..."}": "{self.id}"}}'
        return (
            f"id=: the subjects are in {self.id}, and these data have no column of "
            "this name. Give the column with the subject the same name: "
            f"data.rename({'columns=' if data.is_pandas else ''}{new})."
        )

    def _check_unknown(self, values: list[Any], position: Any, id: str) -> None:
        lost = [v for v, p in zip(values, position, strict=True) if p < 0]
        if not lost:
            return
        known = set(self.everybody.codes(str(self.id))[1])
        strange = sorted((text_of(v) for v in lost if v not in known), key=natural)
        if not strange:
            return
        if len(strange) == len(values) and known:
            here = self.everybody.codes(str(self.id))[1][0]
            there = next(v for v in lost if v not in known)
            if isinstance(here, str) != isinstance(there, str):
                text, number = "text", "numbers"
                if isinstance(here, str):
                    text, number = number, text
                raise InputError(
                    f"id=: {id} holds {text} in the data, {there!r}, and {number} "
                    f"among the subjects, {here!r}. Write both the same way."
                )
            raise InputError(
                f"id=: no {id} of the data is among the subjects. The data have "
                f"{strange[0]!r}, the subjects {text_of(here)!r}. Are the ids written "
                "differently?"
            )
        raise InputError(
            f"id=: {many(len(strange), 'subject')} of the data "
            f"{'is' if len(strange) == 1 else 'are'} not in the table of all subjects: "
            f"{', '.join(strange[:3])}{', ...' if len(strange) > 3 else ''}. "
            "Add them there, or leave their rows out. To leave out subjects "
            "in all tables, use where= of ts.subject_data."
        )

    def _row_groups(self, data: Data, subject: Codes) -> list[Mask]:
        self._check_same_group(data, subject)
        members = [np.append(g.members, False)[subject] for g in self.groups]
        if not self.moving:
            return members
        own: dict[int, dict[str, Mask]] = {}
        for i, name in enumerate(self.by):
            if name in self.moving and name in data.names:
                spelled = {name: self._spelled_out(i)}
                own[i] = {o.label: o.mask for o in levels_of(data, name, spelled)}
        out = []
        for g, mine in zip(self.groups, members, strict=True):
            if 0 in own:
                mine = mine & np.any([own[0][part] for part in g.parts], axis=0)
            if 1 in own:
                mine = mine & own[1][g.names[1]]
            out.append(mine)
        missing = [name for name in self.moving if name not in data.names]
        single = [m for g, m in zip(self.groups, out, strict=True) if g.kind == SINGLE]
        open_ = bool(missing) and bool((np.sum(single, axis=0) > 1).any())
        if missing and not own:  # nothing says it, also not for a group left out
            levels = self.by_levels[self.by.index(missing[0])]
            two = self._in_two(unnamed(self.table, missing[0], levels), levels)
            open_ |= bool(np.append(two, False)[subject].any())
        if open_:
            name = missing[0]
            raise InputError(
                f"by=: some subjects have more than one {name}, so every row of the "
                f"data must say which one. Add the column {name} to the data."
            )
        return out

    def _spelled_out(self, which: int) -> dict[str, list[Any]]:
        name = self.by[which]
        values = self.table.codes(name)[1]
        return {
            one.label: [v for v, hit in zip(values, one.hits, strict=False) if hit]
            for one in self.by_levels[which]
        }

    def _check_same_group(self, data: Data, subject: Codes) -> None:
        """Two tables with the same column must not disagree."""
        first = np.zeros(self.count + 1, int)
        first[self.subject[::-1]] = np.arange(self.table.count)[::-1]
        for name in self.by:
            if name not in data.names:
                continue
            here, mine = data.codes(name)
            there, yours = self.table.codes(name)
            if (there != there[first[self.subject]]).any():
                continue  # a subject has two values, so there is nothing to compare
            at = {text_of(v): i for i, v in enumerate(yours)}
            there = np.array([at[text_of(v)] for v in yours] + [-1])[there]
            same = np.array([at.get(text_of(v), -2) for v in mine] + [-3])[here]
            known = (subject >= 0) & (here >= 0)
            theirs = there[first[subject]] if len(there) else np.full(len(here), -1)
            known &= theirs >= 0
            wrong = np.flatnonzero(known & (same != theirs))
            if len(wrong):
                i = int(wrong[0])
                raise InputError(
                    f"by=: the two tables disagree about {name}. Subject "
                    f"{self.table.codes(str(self.id))[1][int(subject[i])]!r} has "
                    f"{mine[here[i]]!r} in the data and "
                    f"{yours[theirs[i]]!r} among the subjects."
                )


@dataclass(frozen=True)
class Rows:
    """The rows of a table, each with its subject and its groups."""

    people: People
    data: Data
    subject: Codes
    """The number of the subject, -1 for one that is left out."""
    groups: list[Mask]

    def subjects(self, rows: Mask) -> int:
        """How many different subjects."""
        found = self.subject[rows]
        return len(np.unique(found[found >= 0]))
