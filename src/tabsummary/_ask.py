"""What every question needs first: the data, the subjects, the blocks."""

from __future__ import annotations

import re
import warnings
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from ._data import Data, Mask, as_code, limits_of, plain, text_of, warn_every_number
from ._errors import InputError, nearest, one_of, warn
from ._groups import (
    Group,
    Level,
    People,
    Rows,
    in_a_class,
    levels_of,
    many,
    with_classes,
)
from ._missing import note_on_codes
from ._names import in_text
from ._patterns import spread

Conditions = Mapping[str, Any]
Part = tuple[str, Mask, Mask | None]
"""A value of the variable of ``panels=``, its rows, and its subjects if theirs."""
MISSING = "with missing"


@dataclass(frozen=True)
class Block:
    """One value of ``panels=``: a plot with its own rows. Or all rows together."""

    label: str
    name: str | None
    mask: Mask
    people: People

    @property
    def text(self) -> str:
        return f"{self.name} = {self.label}" if self.name else ""


@dataclass
class Ask:
    """What a figure or a model asks about the data."""

    name: str
    data: Data
    people: People
    rows: Rows
    levels: Mapping[str, Any]
    options: dict[str, Any]
    confidence: float = 0.95
    memo: dict[Any, Any] = field(default_factory=dict)
    panels: str | None = None
    """The variable that splits a figure."""
    lost: list[str] = field(default_factory=list)
    """Notes about rows that are in no plot."""
    below: Mapping[str, Mapping[str, list[str]]] = field(default_factory=dict)
    """The levels of a variable by the row or the plot above them, if ``levels=`` names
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
        """Who is in these rows: ``"4 subjects"``.

        ``records``: only these rows are left out, not everything of the subjects, so
        it says ``"9 records of 4 subjects"``. ``data``: the table before ``where=``.
        """
        count = int(rows.sum())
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
        if self.panels is None:
            return [Block("", None, everybody, self.people)]
        return [
            Block(
                label, self.panels, rows,
                self.people if subjects is None else self.people.only(subjects),
            )
            for label, rows, subjects in self._parts(self.panels)
            if rows.any() or (subjects is not None and subjects.any())
        ]  # fmt: skip

    def _parts(self, name: str) -> list[Part]:
        """The values of a variable, from the subjects if they have it.

        A note says how many rows have none of these values.
        """
        subjects = self.people.table
        out: list[Part] = []

        def in_figure(rows: Mask) -> str | None:
            """Who of them is in the figure. ``rows``: of the table that has it."""
            if theirs:
                members = np.zeros(self.people.count, bool)
                members[self.people.subject[rows]] = True
                rows = self._rows_of(members)
            rows = rows & (self.rows.subject >= 0)
            return self.who(rows) if rows.any() else None

        theirs = self.of_subject(name)
        table = subjects if theirs else self.data
        levels = levels_of(table, name, self.levels)
        if name in self.levels:
            self.lost += in_a_class(table, name, levels, in_figure)
        if theirs:
            for one in levels:
                who = np.zeros(self.people.count, bool)
                who[self.people.subject[one.mask]] = True
                out.append((one.label, self._rows_of(who), who))
            who = np.zeros(self.people.count, bool)
            who[self.people.subject[subjects.codes(name)[0] < 0]] = True
            empty = self._rows_of(who)
        else:
            for one in levels:
                out.append((one.label, one.mask, None))
            empty = self.data.codes(name, "panels=")[0] < 0
        shown = np.any([mask for _, mask, _ in out], axis=0) if out else ~empty
        lost = (self.rows.subject >= 0) & ~shown
        label = self.data.label(name)
        for rows, what in (
            (lost & empty, MISSING),
            (lost & ~empty, "with another value of"),
        ):
            if rows.any():
                count = self.who(rows, records=True)
                self.lost.append(f"Excluded: {count} {what} {in_text(label)}.")
        return out

    def of_subject(self, name: str) -> bool:
        """Has every subject one value of this variable? A laboratory test has not."""
        return self.people.have_one(name)

    def _rows_of(self, who: Mask) -> Mask:
        """The rows of these subjects."""
        out: Mask = np.append(who, False)[self.rows.subject]
        return out

    def notes(self) -> list[str]:
        """What a reader must know about the subjects, and about rows left out."""
        self.blocks()
        out = [*self.people.notes, *self.lost, *self._no_group(), *self._no_number()]
        split = self.panels and self.people.id is None and self.people.by
        if split and not _one_row_each(self.data):
            out.append("N = number of rows; a subject with two rows is counted twice.")
        return [*dict.fromkeys(out)]

    def _no_number(self) -> Iterator[str]:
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
                who = (
                    self.who(empty, True, known)
                    if known or not self.people.id
                    else (many(int(empty.sum()), "record"))
                )
                label = in_text(full.label(name))
                yield f"Excluded: {who} with missing {label}."

    def _no_group(self) -> Iterator[str]:
        """The other table has the variable of ``by=`` too, but some of it is empty."""
        for name in self.people.by if not self.same_table else ():
            if name not in self.data.names:
                continue
            empty = (self.data.codes(name)[0] < 0) & (self.rows.subject >= 0)
            if not empty.any():
                continue
            text = self.who(empty, records=True)
            text += f" with missing {in_text(self.data.label(name))}"
            if name in self.people.moving:
                yield f"Excluded: {text}."
            else:
                yield f"Counted in the group of the subject: {text}."


def group_masks(ask: Ask, block: Block) -> dict[str, Mask]:
    """The rows of each group in this plot."""
    pairs = zip(ask.groups, ask.rows.groups, strict=True)
    return {g.key: rows & block.mask for g, rows in pairs}


def names_people(name: str) -> bool:
    """Is it a name such as ``patient``, ``subject_id`` or ``personNo``?"""
    words = {w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+", name)}
    who = {"id", "patient", "subject", "person", "participant"}
    return bool(words & who) and words <= who | {"no", "nr", "number"}


def _one_row_each(data: Data) -> bool:
    """Has every row another subject? Nobody said it, but a variable can show it."""
    return any(
        data.frame[name].n_unique() == data.count
        for name in data.names
        if names_people(name) or name.lower().endswith("id")
    )


def _has_repeats(data: Data) -> bool:
    """Does a variable with an id stand there, but no value of it only once?"""
    ids = any(names_people(n) or n.lower().endswith("id") for n in data.names)
    return ids and not _one_row_each(data)


def one_table(
    data: Any,
    *,
    id: str | None,
    by: str | Sequence[str] | None,
    subject_data: Any,
    where: Conditions | None,
    levels: Mapping[str, Any] | None,
    total: bool | str,
    labels: Mapping[str, str] | None,
) -> tuple[Data, People]:
    """For a call without `ts.subject_data`: who are the subjects?"""
    table = Data(data, labels)
    who: Any = {"by": by, "levels": levels, "total": total}
    if subject_data is not None:
        if id is None:
            raise InputError(
                "id=: name the variable with the subject, because subject_data= is "
                "another table. Both tables must have it."
            )
        people = People(Data(subject_data, labels), id=id, **who)
        table = table.chosen(where)
    else:
        people = People(table, id=id, where=where, **who)
        table = people.table
    people.notes = [*people.notes, *note_on_codes(table, people.table)]
    return table, people


def ask(
    name: str,
    data: Data,
    people: People,
    *,
    id: str | None = None,
    levels: Mapping[str, Any] | None = None,
    confidence: float = 0.95,
    **options: Any,
) -> Ask:
    from .stat._input import confidence_level

    both = spread({**people.levels, **(levels or {})}, data.names, "levels=")
    both = {name: with_classes(name, said) for name, said in both.items()}
    for one in levels or {}:
        if one not in people.table.names:
            data.need(one, "levels=")
    for column, said in both.items():
        for one in said.values() if isinstance(said, Mapping) else ():
            if isinstance(one, list | tuple):
                warn_every_number(column, one, "levels=")
    both, below = _by_row_above(both)
    rows = people.rows(data, id)
    if data is not people.table:
        data.other, data.whose = people.table, (rows, str(id or people.id))
    return Ask(
        name,
        data,
        people,
        rows,
        both,
        options | {"id": id},
        confidence_level(confidence),
        below=below,
    )


def _by_row_above(
    levels: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, dict[str, list[str]]]]:
    """Read ``{"SUBREASON": {"Adverse event": {"Related": "REL"}}}``.

    A dictionary in the dictionary of a variable holds the levels below one row or plot.
    Returns all levels of each variable, and the names of those below each row.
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
    """Is there a row or a plot for each name of ``Ask.below``?"""
    known = [*dict.fromkeys([*(b.label for b in ask.blocks() if b.name), *rows])]
    for name, own in ask.below.items():
        for text in own:
            if text not in known:
                raise InputError(
                    f"levels=: {name} has levels below {text!r}, and there is no such "
                    "row or plot above it. " + nearest(text, known, "There are")
                )


def levels_inside(ask: Ask, name: str, above: Sequence[str]) -> list[str] | None:
    """The levels that ``levels=`` names below these rows. ``None``: it names no row."""
    own = ask.below.get(name)
    if own is None:
        return None
    return next((own[text] for text in reversed(above) if text in own), [])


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
    dates = any("-" in limit[1:] for _, limit in rules) and "*" not in want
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


def block_levels(
    ask: Ask, block: Block, levels: list[Level], name: str, above: Sequence[str] = ()
) -> list[Level]:
    """The levels of the variable ``name`` that print in this plot.

    A level that ``levels=`` names always prints, also with 0. There is one exception:
    plots that have no level in common are of different kinds, such as laboratory tests
    with other results, and each prints only the levels of its kind. Without
    ``levels=`` a plot prints what it has. Parts of the subjects, such as women and men,
    print all.
    """
    inside = levels_inside(ask, name, (block.label, *above))
    if inside is not None:
        by_name = {one.label: one for one in levels}
        return [by_name[text] for text in inside if text in by_name]
    if block.name is None or ask.of_subject(block.name):
        return levels
    here = [one for one in levels if (one.mask & block.mask).any()]
    if name not in ask.levels:
        return here
    listed = ask.once(("listed", name), lambda: levels_of(ask.data, name, ask.levels))
    own = {one.label for one in listed}
    if kinds := ask.once(("kinds", name), lambda: _kinds(ask, name, listed)):
        own &= kinds.get(block.label, set())
    return [one for one in levels if one.label in own or one in here]


def _kinds(ask: Ask, name: str, levels: list[Level]) -> dict[str, set[str]]:
    """For each plot the levels of its kind. Empty if all plots are of one kind.

    Two plots with a common level are of one kind, and so are all that hang together
    like this.
    """
    known = [one for one in levels if not one.hits[-1]]
    found: dict[str, set[str]] = {}
    for block in ask.blocks():
        if own := {one.label for one in known if (one.mask & block.mask).any()}:
            found[block.label] = own
    kinds: list[set[str]] = []
    for own in found.values():
        apart = [kind for kind in kinds if not kind & own]
        kinds = [*apart, own.union(*(kind for kind in kinds if kind & own))]
    if len(kinds) < 2:
        return {}
    for one in known:
        if not any(one.label in kind for kind in kinds):
            warn(
                f"levels=: nobody has {one.label!r}, and each {ask.panels} has other "
                "levels, so no plot shows it. Write the name of its plot first: "
                f"levels={{{name!r}: {{{next(iter(found))!r}: "
                f"{{{one.label!r}: ...}}}}}}."
            )
    return {
        text: next(kind for kind in kinds if own <= kind) for text, own in found.items()
    }


def listed(words: Iterable[str]) -> str:
    """``"A, B and C"``."""
    each = [*words]
    return " and ".join(filter(None, [", ".join(each[:-1]), *each[-1:]]))


def event_of(
    data: Data, event: Any, empty: str | None = None
) -> tuple[Mask, Mask, dict[str, int]]:
    """Return where the event happened and where it is known.

    The last value is the number of cells of each variable without this information.
    """
    if not isinstance(event, Mapping) or not event:
        if isinstance(event, str) and event in data.names:
            values = sorted(data.codes(event)[1], key=str)
            shown = " and ".join(map(as_code, values[:2])) if len(values) < 3 else ""
            raise InputError(
                f"event=: {event} holds {shown or 'several values'}. Write the value "
                "that means it happened, not the one for censored: "
                f'{{"{event}": ...}}.'
            )
        raise InputError(
            "event=: write the variable and the value that mean it happened: "
            '{"died": 1}.'
        )
    if any(isinstance(v, Mapping) for v in event.values()):
        raise InputError(
            "event=: one kind of event at a time. For events that compete, such as "
            "relapse and death, use ts.plot.cumulative_incidence()."
        )
    for name, value in event.items():
        if None in (value if isinstance(value, list | tuple) else [value]):
            raise InputError(
                f"event=: an empty cell cannot be the event. Fill the variable "
                f"{name!r} first, and name the value that you put there."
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
