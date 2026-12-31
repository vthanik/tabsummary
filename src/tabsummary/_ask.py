"""What every question needs first: the data, the subjects, the blocks."""

from __future__ import annotations

import re
import warnings
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import product
from typing import Any

import numpy as np

from ._board import Board, RowsBehind
from ._data import (
    Data,
    Mask,
    is_frame,
    limits_of,
    plain,
    same_value,
    text_of,
    warn_every_number,
)  # fmt: skip
from ._errors import InputError, nearest, one_of, warn
from ._groups import Group, Level, People, Rows, levels_of, many
from ._names import in_text, with_missing
from ._steps import Look
from ._weights import Words

Conditions = Mapping[str, Any]
Columns = str | Sequence[str] | Mapping[str, str] | None
Part = tuple[str, Mask, Mask | None]
"""A value of a column of ``within=``, its rows, and its subjects if it is theirs."""
MISSING = "with missing"


@dataclass(frozen=True)
class Block:
    """One value of ``within=``: a part of the table with its own rows."""

    labels: tuple[str, ...]
    names: tuple[str, ...]
    mask: Mask
    people: People
    sizes: tuple[dict[str, int], ...] = ()
    """The N of every group for each label. Empty if it is no part of the subjects."""
    skips: tuple[int, ...] = ()
    """How many columns of ``within=`` are empty behind each label: a visit without a
    time point has no label for it."""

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
    block_labels: Mapping[str, str] = field(default_factory=dict)
    """The labels that the user wrote for the columns of ``within=``."""
    lost: list[str] = field(default_factory=list)
    """Notes about rows that are in no block."""
    below: Mapping[str, Mapping[str, list[str]]] = field(default_factory=dict)
    """The levels of a column by the row or the block above them, if ``levels=`` names
    them like this: ``{"SUBREASON": {"Adverse event": ["Related", "Other"]}}``."""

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

    def who(self, rows: Mask, records: bool = False, data: Data | None = None) -> str:
        """Who is in these rows: ``"4 subjects"``, or with ``unit=`` ``"4 events"``.

        ``records``: only these rows are left out, not everything of the subjects, so
        it says ``"9 records of 4 subjects"``. ``data``: the table before ``where=``.
        """
        count = int(rows.sum())
        if unit := unit_of(self):
            return f"{count} {unit}"
        if self.people.id is None:
            return many(count, "record" if _has_repeats(self.data) else "subject")
        if data is None:
            subjects = self.rows.subjects(rows)
        else:
            subjects = len(np.unique(data.codes(self.people.id)[0][rows]))
        text = many(subjects, "subject")
        return f"{count} records of {text}" if records and count > subjects else text

    def blocks(self) -> list[Block]:
        out: list[Block] = self.once("blocks", self._blocks)
        return out

    def _blocks(self) -> list[Block]:
        everybody = np.ones(self.data.count, bool)
        if not self.within:
            return [Block((), (), everybody, self.people)]
        lost: list[tuple[str, str, Mask]] = []
        parts = [self._parts(name, lost) for name in self.within]
        several = sum(all(s is None for _, _, s in part) for part in parts) > 1
        out, short = [], np.zeros(self.data.count, bool)
        for chosen in product(*self._with_none(parts, lost)):
            mask, who = everybody, np.ones(self.people.count, bool)
            sizes: list[dict[str, int]] = []
            labels: dict[str, str] = {}
            skips: list[int] = []
            fits = True
            for name, (label, rows, subjects) in zip(self.within, chosen, strict=True):
                if label is None:
                    fits = fits and not (mask & ~rows).any()
                    mask = mask & rows
                    skips[-1] += 1
                    continue
                labels[name] = label
                skips.append(0)
                mask = mask & rows
                who = who if subjects is None else who & subjects
                sizes.append({} if subjects is None else self._sizes(who, mask))
            some = who.any() and any(subjects is not None for _, _, subjects in chosen)
            if not fits or (not mask.any() and (not some or any(skips))):
                continue
            if several and some:
                own = [rows for _, rows, subjects in chosen if subjects is None]
                if not np.logical_and.reduce(own).any():
                    continue  # no such time point at this visit, in any group
            people = self.people.only(who)
            if any(skips):
                short |= mask
            out.append(
                Block(
                    (*labels.values(),), (*labels,), mask, people, (*sizes,), (*skips,)
                )
            )
        for label, what, rows in lost:
            if (gone := rows & ~short).any():
                count = self.who(gone, records=True)
                self.lost.append(f"Excluded: {count} {what} {in_text(label)}.")
        return out

    def _with_none(
        self, parts: list[list[Part]], lost: list[tuple[str, str, Mask]]
    ) -> list[list[tuple[str | None, Mask, Mask | None]]]:
        """A visit without any time point is a block too, with no name for the time."""
        out: list[list[tuple[str | None, Mask, Mask | None]]] = []
        inner = False
        for name, part in zip(self.within, parts, strict=True):
            of_data = not self.of_subject(name)
            label = self.data.label(name)
            empty = [m for own, what, m in lost if (own, what) == (label, MISSING)]
            first = [(None, m, None) for m in empty] if inner and of_data else []
            out.append([*first, *part])
            inner |= of_data
        return out

    def _sizes(self, who: Mask, rows: Mask) -> dict[str, int]:
        """The N of every group among these subjects."""
        weights = self.people.weights
        if weights is None:
            return {g.key: int((g.members & who).sum()) for g in self.groups}
        keys = [g.key for g in self.groups]
        return {
            key: weights.heading(own & rows)
            for key, own in zip(keys, self.rows.groups, strict=True)
        }

    def _parts(self, name: str, gone: list[tuple[str, str, Mask]]) -> list[Part]:
        """The values of one ``within=`` column, from the subjects if they have it.

        ``gone`` collects the rows without one of these values.
        """
        subjects = self.people.table
        out: list[Part] = []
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
        for rows, what in (
            (lost & empty, MISSING),
            (lost & ~empty, "with another value of"),
        ):
            if rows.any():
                gone.append((label, what, rows))
        return out

    def of_subject(self, name: str) -> bool:
        """Has every subject one value of this column? A laboratory test has not."""
        people = self.people
        if name not in people.table.names:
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
        self._note_no_group(out)
        self._note_no_number(out)
        blocks = self.within and self.people.id is None and self.people.by
        if blocks and not _one_row_each(self.data):
            out.note("N = number of rows; a subject with two rows is counted twice.")
        return out

    def _note_no_number(self, out: Board) -> None:
        """A rule such as ``">=0"`` drops the rows without a number."""
        if self.data.before is None:
            return
        full, rules = self.data.before
        for name, want in rules.items():
            if not isinstance(want, str) or want.lstrip()[:1] not in ("<", ">"):
                continue
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                others = full.where({k: v for k, v in rules.items() if k != name})
            if (empty := others & (full.codes(name)[0] < 0)).any():
                known = full if self.people.id in full.names else None
                who = self.who(empty, True, known) if known or not self.people.id else (
                    many(int(empty.sum()), "record")
                )
                label = in_text(full.label(name))
                out.note(f"Excluded: {who} with missing {label}.")

    def _note_no_group(self, out: Board) -> None:
        """The other table has the column of ``by=`` too, but some of it is empty."""
        for name in self.people.by if not self.same_table else ():
            if name not in self.data.names:
                continue
            empty = (self.data.codes(name)[0] < 0) & (self.rows.subject >= 0)
            if not empty.any():
                continue
            text = self.who(empty, records=True)
            text += f" with missing {in_text(self.data.label(name))}"
            if name in self.people.moving:
                out.note(f"Excluded: {text}.")
            else:
                out.note(f"Counted in the group of the subject: {text}.")

    def check_numbers(self, out: Board, name: str, label: str) -> None:
        """What a mean does not say: values that are only text, and other units."""
        data = self.data
        inside = np.any([*self.rows.groups], axis=0)
        known = np.isfinite(self.once(("floats", name), lambda: data.floats(name)))
        if text := data.beside(name, "C"):
            codes, values = data.codes(text)
            only = inside & ~known & (codes >= 0)
            if only.any():
                kinds = [text_of(values[c]) for c in np.unique(codes[only])]
                more = ", ..." if len(kinds) > 3 else ""
                out.note(
                    f"Excluded: {self.who(only, records=True)} with a text and no "
                    f"number in {in_text(label)} ({', '.join(kinds[:3])}{more})."
                )
        if unit := data.beside(name, "U"):
            codes, values = data.codes(unit)
            for block in self.blocks():
                here = codes[block.mask & inside & known]
                kinds = [text_of(values[c]) for c in np.unique(here[here >= 0])]
                if len(kinds) > 1:
                    where = f" for {', '.join(block.labels)}" if block.labels else ""
                    warn(
                        f"{name} has {len(kinds)} units{where}: "
                        f"{', '.join(kinds[:4])}. One mean of both is wrong. Choose "
                        f"one with where={{{unit!r}: {kinds[0]!r}}}."
                    )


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


def _has_repeats(data: Data) -> bool:
    """Does a column with an id stand there, but no value of it only once?"""
    ids = any(names_people(n) or n.lower().endswith("id") for n in data.names)
    return ids and not _one_row_each(data)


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
        return table.chosen(where), people
    people = People(table, id=id, where=where, **common)
    return people.table, people


def ask(
    name: str,
    data: Data,
    people: People,
    *,
    id: str | None = None,
    within: Columns = None,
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
        raise InputError(f"within=: {names[0]} is listed twice.")
    both = {**people.levels, **(levels or {})}
    for one in levels or {}:
        if one not in people.table.names:
            data.need(one, "levels=")
    for column, said in both.items():
        for one in said.values() if isinstance(said, Mapping) else ():
            if isinstance(one, list | tuple):
                warn_every_number(column, one, "levels=")
    if name in ("crosstab", "counts"):
        data, both, options["of_subjects"] = _with_sides(data, people, both, options)
    both, below = _by_row_above(both)
    if data is not people.table:
        data.other = people.table
    return Ask(
        name,
        data,
        people,
        people.rows(data, id),
        both,
        names,
        options | {"id": id},
        confidence_level(confidence),
        below=below,
        block_labels={str(k): str(v) for k, v in within.items()}
        if isinstance(within, Mapping)
        else {},
    )


def _with_sides(
    data: Data, people: People, levels: dict[str, Any], options: Mapping[str, Any]
) -> tuple[Data, dict[str, Any], list[str]]:
    """Counts of a column that only the subjects have, such as their region."""
    from ._model import _with_subjects

    sides = [options.get("rows"), options["columns"]]
    names = [
        x
        for one in sides
        if one is not None
        for x in ([one] if isinstance(one, str) else [*one])
    ]
    new = [x for x in names if x in people.table.names and x not in data.names]
    if not new:
        return data, levels, []
    subject = people.rows(data).subject
    out, order = _with_subjects(data, subject, people, new, levels)
    out.before = data.before
    if options.get("rows") is None:
        order = levels  # the most frequent first, as for a column of the data
    return out, order, new


def _by_row_above(
    levels: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, dict[str, list[str]]]]:
    """Read ``{"SUBREASON": {"Adverse event": {"Related": "REL"}}}``.

    A dictionary in the dictionary of a column holds the levels below one row or block.
    Returns all levels of each column, and the names of those below each row.
    """
    out, below = dict(levels), {}
    for name, said in levels.items():
        if not isinstance(said, Mapping):
            continue
        inner = [isinstance(one, Mapping) for one in said.values()]
        if not any(inner):
            continue
        if not all(inner) or not all(said.values()):
            raise InputError(
                f"levels=: some levels of {name} stand below a row, and others do not. "
                "Write the name of the row above first, for each of them: "
                f'{{{name!r}: {{"Adverse event": {{"Related": "RELATED"}}, '
                '"Other": {"Lost": "LOST"}}}.'
            )
        every: dict[str, Any] = {}
        for own in said.values():
            for text, value in own.items():
                if every.setdefault(str(text), value) != value:
                    raise InputError(
                        f"levels=: {text!r} of {name} means {every[str(text)]!r} below "
                        f"one row and {value!r} below another. Use two names."
                    )
        out[name] = every
        below[name] = {str(k): [str(t) for t in own] for k, own in said.items()}
    return out, below


def check_rows_above(ask: Ask, rows: Sequence[str] = ()) -> None:
    """Is there a row or a block for each name of ``Ask.below``?"""
    known = [*dict.fromkeys([*(x for b in ask.blocks() for x in b.labels), *rows])]
    for name, own in ask.below.items():
        for text in own:
            if text not in known:
                raise InputError(
                    f"levels=: {name} has levels below {text!r}, and there is no such "
                    "row or block above it. " + nearest(text, known, "There are")
                )


def levels_inside(ask: Ask, name: str, above: Sequence[str]) -> list[str] | None:
    """The levels that ``levels=`` names below these rows. ``None``: it names no row."""
    own = ask.below.get(name)
    if own is None:
        return None
    return next((own[text] for text in reversed(above) if text in own), [])


def named(columns: Any, data: Data, word: str = "columns") -> dict[str, str]:
    """``["AGE"]``, ``"AGE"`` or ``{"AGE": "Age (years)"}`` with labels."""
    if columns is None:
        return {}
    if is_frame(columns):
        raise InputError(f"{word}: write names of columns here, not a table.")
    if isinstance(columns, Mapping):
        for name, label in columns.items():
            if isinstance(label, Mapping):
                raise InputError(
                    f"{word}: the label of {name} must be a text. Names for its values "
                    f"belong into levels={{{name!r}: {dict(label)}}}."
                )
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
    return any(
        v is None or v != v or (isinstance(v, str) and v.lstrip().startswith("!="))
        for v in many  # nan is not nan, and "!=N" is also true for an empty cell
    )


def condition(label: str, want: Any) -> str:
    """A rule in words: ``Sex = F``, ``Age of 65 or more``, ``Change not missing``."""
    many = [*want] if isinstance(want, list | tuple | set | frozenset) else [want]
    out = [
        one.strip()[2:].strip()
        for one in many
        if isinstance(one, str) and one.strip().startswith("!=")
    ]
    if out:
        known = [text for text in out if text]
        other = f"{label} other than {' and '.join(known)}" if known else label
        return other + (" and" * bool(known) + " not missing") * ("" in out)
    limits = [limit_in_words(one) for one in many]
    if not any(limits):
        return f"{label} = {said_as(want)}"
    texts = [x or said_as(one) for x, one in zip(limits, many, strict=True)]
    return f"{label} of {' or '.join(texts)}"


def limit_in_words(want: Any) -> str | None:
    """``">=65, <75"`` is "65 or more and less than 75". ``None``: it is no limit."""
    want = plain(want)
    rules = limits_of(want) if isinstance(want, str) else None
    if not rules:
        return None
    dates = any("-" in limit[1:] for _, limit in rules)
    words = {
        "<": "{} or less", ">": "{} or more", "less": "less than {}",
        "more": "more than {}",
    } if not dates else {
        "<": "{} or earlier", ">": "{} or later", "less": "before {}",
        "more": "after {}",
    }  # fmt: skip
    kinds = {"<=": "<", ">=": ">", "<": "less", ">": "more"}
    return " and ".join(words[kinds[sign]].format(limit) for sign, limit in rules)


def said_as(value: Any) -> str:
    """A value or a list as text: ``F or no value``."""
    if value is None:
        return "no value"
    if isinstance(value, list | tuple):
        return " or ".join(said_as(v) for v in value)
    return text_of(value)


def blank_is_no(data: Data, name: str, want: Any) -> bool:
    """Does the column hold ``Y`` or nothing? Then an empty cell means "no"."""
    codes, values = data.codes(name)
    return len(values) == 1 and same_value(values[0], want) and bool((codes < 0).any())


def note_empty(ask: Ask, board: Board, flags: Mapping[str, Conditions]) -> None:
    """``["PROBABLE", None]`` also counts who gave no answer: the reader must know."""
    for text, rules in flags.items():
        for name, want in rules.items():
            if ask.options["percent_of"] == "known" and blank_is_no(
                ask.data, name, want
            ):
                empty = ask.data.codes(name)[0] < 0
                lost = ask.who(empty & (ask.rows.subject >= 0))
                lost = f"{lost} {with_missing(ask.data, name)}"
                board.note(f"{text.strip()}: {lost} count as no.")
            if want is None or not asks_for_missing(want):
                continue
            hit = ask.data.where(rules, "flags=") & (ask.rows.subject >= 0)
            hit &= ask.data.codes(name)[0] < 0
            if hit.any():
                what = f"{ask.who(hit)} {with_missing(ask.data, name)}"
                board.note(f"{text.strip()}: includes {what}.")


def block_levels(
    ask: Ask, block: Block, levels: list[Level], name: str, above: Sequence[str] = ()
) -> list[Level]:
    """The levels of the column ``name`` that print in this block.

    A level that ``levels=`` names always prints, also with 0. There is one exception:
    blocks that have no level in common are of different kinds, such as laboratory
    tests with other results, and each prints only the levels of its kind. Without
    ``levels=`` a block prints what it has. Parts of the subjects, such as women and
    men, print all.
    """
    inside = levels_inside(ask, name, (*block.labels, *above))
    if inside is not None:
        by_name = {one.label: one for one in levels}
        return [by_name[text] for text in inside if text in by_name]
    if all(ask.of_subject(one) for one in block.names):
        return levels
    here = [one for one in levels if (one.mask & block.mask).any()]
    if name not in ask.levels:
        return here
    listed = ask.once(("listed", name), lambda: levels_of(ask.data, name, ask.levels))
    own = {one.label for one in listed}
    for word, kinds in ask.once(
        ("kinds", name), lambda: _kinds(ask, name, listed)
    ).items():
        own &= kinds.get(block.also[word], set())
    return [one for one in levels if one.label in own or one in here]


def _kinds(ask: Ask, name: str, levels: list[Level]) -> dict[str, dict[str, set[str]]]:
    """The columns of ``within=`` whose blocks are of several kinds.

    For each value of such a column, the levels of its kind. Two blocks with a common
    level are of one kind, and so are all that hang together like this.
    """
    out = {}
    known = [one for one in levels if not one.hits[-1]]
    for word in ask.within:
        if ask.of_subject(word):
            continue
        found: dict[str, set[str]] = {}
        for block in ask.blocks():
            own = {one.label for one in known if (one.mask & block.mask).any()}
            if own and word in block.also:
                found.setdefault(block.also[word], set()).update(own)
        kinds: list[set[str]] = []
        for own in found.values():
            apart = [kind for kind in kinds if not kind & own]
            kinds = [*apart, own.union(*(kind for kind in kinds if kind & own))]
        if len(kinds) > 1:
            out[word] = {
                text: next(kind for kind in kinds if own <= kind)
                for text, own in found.items()
            }
    if out:
        word, found = next(iter(out.items()))
        seen = set().union(*found.values())
        for one in known:
            if one.label not in seen:
                first = next(iter(found))
                warn(
                    f"levels=: nobody has {one.label!r}, and each {word} has other "
                    "levels, so no block shows it. Write the name of its block first: "
                    f"levels={{{name!r}: {{{first!r}: {{{one.label!r}: ...}}}}}}."
                )
    return out


def unit_of(ask: Ask) -> str | None:
    """What ``unit=`` calls a row of the data, ``None`` if subjects are counted."""
    text = ask.options.get("unit")
    if text is None:
        return None
    if not isinstance(text, str) or not text.strip():
        raise InputError(
            f'unit=: write what one row of the data is, such as unit="doses", not '
            f"{text!r}."
        )
    if text in ask.data.names:
        raise InputError(
            f"unit=: write a word for what one row of the data is, such as "
            f'unit="doses". {text!r} is a column.'
        )
    if text.strip().lower() in ("subject", "subjects", "patient", "patients"):
        raise InputError(
            f"unit={text!r}: subjects are counted without unit=. Leave it out."
        )
    return text.strip()


def _alike(ask: Ask) -> bool:
    """Doses of one subject are alike, and the methods here take rows as separate."""
    if unit_of(ask) is None:
        return False
    subject = ask.rows.subject[np.any(ask.rows.groups, axis=0)]
    return len(np.unique(subject)) < len(subject)


def note_alike(ask: Ask, board: Board) -> None:
    """An interval in ``.stats()`` is allowed, and its limit is said."""
    if any(" ci" in n["statistic"] for n in board.numbers) and _alike(ask):
        board.note(
            f"The CI treats the {unit_of(ask)} of one subject as independent, so it "
            "can be too narrow."
        )


def check_unit(ask: Ask, word: str) -> None:
    unit = unit_of(ask)
    if _alike(ask):
        raise InputError(
            f"{word}: unit={unit!r} counts rows, and some subjects have several. Rows "
            "of one subject are not independent, so an interval or a p-value would be "
            "too small. Compare subjects: leave out unit=."
        )


def _only_for(ask: Ask, word: str, name: str | None) -> Any:
    """``missing=`` and ``known=``: a list names the columns that get the row."""
    said = ask.options.get(word, False)
    if not isinstance(said, list | tuple):
        return said
    given = (ask.options.get("rows"), ask.options.get("columns"))
    names = [one for x in given if x is not None for one in named(x, ask.data)]
    for one in said:
        if names and one not in names:
            raise InputError(
                f"{word}=: {one!r} is not one of the columns of the table. "
                + nearest(one, names, "They are")
            )
    return name is None or name in said


def missing_line(ask: Ask, name: str | None = None) -> str | None:
    """The name of the line for empty values, ``None`` if there is to be none.

    ``name``: the column. Without it, this only checks what the user wrote.
    """
    text = _only_for(ask, "missing", name)
    if text is False:
        return None
    if text is None and ask.name == "summary":  # its default
        return "Missing"
    if text is not True and (not isinstance(text, str) or not text.strip()):
        raise InputError(
            "missing=: write the label of the row as text, or False for no row, "
            f"not {text!r}."
        )
    return "Missing" if text is True else str(text)


def listed(words: Iterable[str]) -> str:
    """``"A, B and C"``."""
    each = [*words]
    return " and ".join(filter(None, [", ".join(each[:-1]), *each[-1:]]))


def known_line(ask: Ask, name: str | None = None) -> str | None:
    """The name of the line that counts the subjects with a value, if wanted."""
    text = _only_for(ask, "known", name)
    if text is False or text is None:
        return None
    if text is not True and (not isinstance(text, str) or not text.strip()):
        raise InputError(
            f"known=: write True, or the name of the row as text, not {text!r}."
        )
    if ask.options.get("across") in ("stats", "levels"):
        raise InputError(
            "known= adds a row above the categories, so it does not go with "
            f"across={ask.options['across']!r}."
        )
    return "n" if text is True else str(text)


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
            "relapse and death, use ts.plot.cumulative_incidence()."
        )
    for name, value in event.items():
        if None in (value if isinstance(value, list | tuple) else [value]):
            raise InputError(
                f"event=: an empty cell cannot be the event. Fill the column {name!r} "
                "first, and name the value that you put there."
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
