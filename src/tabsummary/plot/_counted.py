"""How many subjects of each group have a value of a variable, and how many could.

A subject counts once in each line, however many rows it has there.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from copy import copy
from dataclasses import dataclass, field, replace
from itertools import chain
from typing import Any

import numpy as np

from .._ask import Ask, Block, block_levels, check_rows_above, condition
from .._cells import unknown_risk
from .._data import Codes, Data, Mask, text_of
from .._errors import InputError, nearest, warn
from .._groups import NO_VALUE, Level, levels_of, many, natural
from .._order import (
    check_sort,
    frequent,
    last_of,
    least_of,
    single_groups,
    weight,
    words_of,
)
from .._package_words import FIGURE_DENOMINATORS, Word, rule_instead
from . import _levels

NO_ROWS: Codes = np.zeros(0, np.int64)
Rules = Mapping[str, Any]
GROUP, ANY = Word.COLUMN_N, Word.WITH_RECORD
"""The rules of ``denominator=``. A text is a variable, ``denominator_by=``."""


@dataclass(frozen=True)
class Count:
    """So many subjects of so many."""

    n: int
    denominator: int

    @property
    def percent(self) -> float:
        return 100 * self.n / self.denominator if self.denominator else float("nan")


@dataclass
class Term:
    """One line: an adverse event, or a class of them."""

    name: str
    heading: str = ""
    """The class that it belongs to."""
    panel: str = ""
    is_heading: bool = False
    counts: dict[str, Count] = field(default_factory=dict)
    """By key of the group."""
    parts: dict[str, dict[str, int]] = field(default_factory=dict)
    """For ``stack=``: level, then key of the group."""
    rows: Codes = field(default_factory=lambda: NO_ROWS, repr=False)
    """The places of its rows in the data, also those of subjects without a group."""
    events: dict[str, int] = field(default_factory=dict)
    """Rows of each group."""
    below: list[Term] = field(default_factory=list, repr=False)
    """The events of a class."""
    missing: bool = False
    """Is it the line of the empty values?"""

    @property
    def label(self) -> str:
        return self.name

    @property
    def n(self) -> dict[str, int]:
        return {key: count.n for key, count in self.counts.items()}


class Counter:
    """Counts the subjects of a question, panel by panel."""

    def __init__(self, asked: Ask, columns: Sequence[str], stack: str | None) -> None:
        """``columns``: the events, below their class if there is one."""
        self.asked, self.columns, self.stack = asked, columns, stack
        self.subject = asked.rows.subject
        self.grouped: Mask = np.any([*asked.rows.groups], axis=0)
        self.elsewhere: dict[str, Mask] = {}
        """Rows with a value that ``levels=`` names only below another line."""
        self.outside: dict[str, set[int]] = {}
        """By line: the subjects with an event that they cannot have."""
        self.ranks = None if stack is None else _levels.ranks(asked, stack)
        check_rows_above(asked, [x.label for c in columns for x in self.all_levels(c)])
        self.base: Any = asked.options["whole"]
        self.base_rows, self.base_people = self._read_base()
        self.risk = self._read_risk()
        self.least = least_of(asked.options["at_least"])
        self.top: int | None = asked.options["top"]
        self.hides = self.more = False
        """Did ``top=`` leave out a line, and keep more than ``top`` of them?"""
        check_sort(asked, columns)
        self.sort = {name: words_of(asked, name) for name in columns}

    # ---- lines

    def levels(self, name: str) -> tuple[list[Level], Level | None]:
        """The values of a variable, and a level for the empty ones if none has them."""

        def read() -> tuple[list[Level], Level | None]:
            levels = levels_of(self.asked.data, name, self.asked.levels)
            codes, values = self.asked.data.codes(name)
            if (codes >= 0).all() or any(one.hits[-1] for one in levels):
                return levels, None
            label, taken = NO_VALUE, {one.label for one in levels}
            while label in taken:
                label += " value"
            hits = np.arange(len(values) + 1) == len(values)
            return levels, Level(label, hits, codes)

        out: tuple[list[Level], Level | None] = self.asked.once(("values", name), read)
        return out

    def all_levels(self, name: str) -> list[Level]:
        levels, empty = self.levels(name)
        return levels if empty is None else [*levels, empty]

    def lines(self, panel: str, block: Block) -> list[Term]:
        """Each class with its events below it."""
        rows = np.flatnonzero(block.mask & (self.subject >= 0))
        out = self._lines(Term("", panel=panel, rows=rows), block, ())
        if self.least is not None:
            out = [x for x in out if self._is_frequent(x)]
        if self.top is None:
            return out
        if len(self.columns) == 1:
            return self._most_frequent(out, self.top)
        for line in out:
            line.below = self._most_frequent(line.below, self.top)
        return out

    def _lines(self, above: Term, block: Block, path: tuple[str, ...]) -> list[Term]:
        name, last = self.columns[len(path)], len(path) == len(self.columns) - 1
        levels, empty = self.levels(name)
        shown = block_levels(self.asked, block, levels, name, path)
        if name in self.asked.below:
            self._note_elsewhere(name, above.rows, shown)
        rows = _by_value(self.asked.data, name, above.rows)
        listed, out = name in self.asked.levels, []
        for one in [*shown, *([] if empty is None else [empty])]:
            keys = (*path, one.label)
            line = Term(one.label, above.name, above.panel, missing=one is empty)
            own = [rows[i] for i in np.flatnonzero(one.hits)]
            found = np.concatenate([NO_ROWS, *own])
            if not self.grouped[found].any() and (line.missing or not listed):
                continue
            line.rows = self._at_risk(found, keys)
            n, line.events = self._count(line.rows)
            whole = self.denominator(block, keys, line.rows)
            line.counts = {key: Count(n[key], whole[key]) for key in n}
            if self.stack is not None:
                line.parts = self._parts(line.rows, block, keys)
            if not last:
                line.heading, line.is_heading = one.label, True
                line.below = self._lines(line, block, keys)
            out.append(line)
        if not listed and not any(len(one) for one in rows[:-1]):
            return []  # nothing is known below this line
        return self._sorted(name, out)

    def _note_elsewhere(self, name: str, rows: Codes, shown: Sequence[Level]) -> None:
        codes, values = self.asked.data.codes(name)
        lost = np.zeros(len(values) + 1, bool)
        for one in self.levels(name)[0]:
            lost |= one.hits
        for one in shown:
            lost &= ~one.hits
        self.elsewhere.setdefault(name, np.zeros(len(codes), bool))[rows] |= lost[
            codes[rows]
        ]

    def _count(self, rows: Codes) -> tuple[dict[str, int], dict[str, int]]:
        """Subjects and rows of each group."""
        n, events = {}, {}
        for g, mask in zip(self.asked.groups, self.asked.rows.groups, strict=True):
            found = self.subject[rows[mask[rows]]]
            n[g.key], events[g.key] = len(np.unique(found)), len(found)
        return n, events

    def _parts(
        self, rows: Codes, block: Block, path: tuple[str, ...]
    ) -> dict[str, dict[str, int]]:
        """The levels of ``stack=``, each subject once at its highest one."""
        assert self.stack is not None and self.ranks is not None
        top = np.full(self.asked.people.count, -1)
        np.maximum.at(top, self.subject[rows], self.ranks[rows])
        rows = rows[self.ranks[rows] == top[self.subject[rows]]]
        levels, empty = self.levels(self.stack)
        shown = block_levels(self.asked, block, levels, self.stack, path)
        out = {one.label: self._count(rows[one[rows]])[0] for one in shown}
        if empty is not None and self.grouped[rows[empty[rows]]].any():
            out[empty.label] = self._count(rows[empty[rows]])[0]
        return out

    # ---- which lines, and their order

    def _is_frequent(self, line: Term) -> bool:
        """Does it reach ``at_least=``? A class does if one of its events does."""
        assert self.least is not None
        known = any(any(one.events.values()) for one in line.below)
        line.below = [one for one in line.below if self._is_frequent(one)]
        if known:
            return bool(line.below)
        whole = {key: count.denominator for key, count in line.counts.items()}
        return frequent(self.asked, line.n, whole.__getitem__, self.least)

    def _most_frequent(self, lines: list[Term], top: int) -> list[Term]:
        """The first ``top`` lines, and those as frequent as the last, as in a table.

        The line of the empty values stays and is not counted among them.
        """
        keys = single_groups(self.asked)
        often = [sum(one.n[k] for k in keys) for one in lines if not one.missing]
        if len(often) <= top:
            return lines
        last = last_of(often, top)
        self.hides = True
        self.more |= sum(one >= last for one in often) > top
        return [x for x in lines if x.missing or sum(x.n[k] for k in keys) >= last]

    def _sorted(self, name: str, lines: list[Term]) -> list[Term]:
        sort = self.asked.options["sort"]
        if isinstance(sort, Mapping):
            by_user = name in sort
        else:  # a rule is for the events, and a class keeps the order of its levels
            by_user = sort is not None and name == self.columns[-1]
        if name in self.asked.levels and not by_user:
            return lines

        def place(line: Term) -> Any:
            how = [weight(self.asked, line, word, up) for word, up in self.sort[name]]
            return line.missing, how, natural(line.name)

        return sorted(lines, key=place)

    def in_order(self, lines: Sequence[Term]) -> list[str]:
        """The names of the lines of all panels, sorted by what all panels have."""
        found: dict[str, list[Term]] = {}
        for line in lines:
            found.setdefault(line.name, []).append(line)
        whole = []
        for same in found.values():
            one = replace(same[0], rows=np.concatenate([x.rows for x in same]))
            n, one.events = self._count(one.rows)
            one.counts = {key: Count(n[key], 0) for key in n}
            whole.append(one)
        return [one.name for one in self._sorted(self.columns[-1], whole)]

    # ---- what 100% is

    def denominator(
        self, block: Block, path: Sequence[str], rows: Codes
    ) -> dict[str, int]:
        """What 100% is in a line, for each group. ``rows``: those of the line."""
        people = self.asked.people
        if risk := [self.risk[name] for name in path if name in self.risk]:
            who, where = self._who_can(risk)
            if where is None:
                return _sizes(block, who)
            return self._count(np.flatnonzero(block.mask & where))[0]
        if self.base == GROUP or (
            self.base == block.name and self.base in people.table.names
        ):
            return _sizes(block)
        if self.base_rows is None or self.base == block.name:
            return self.asked.once(  # type: ignore[no-any-return]
                ("with a row", block.text),
                lambda: self._count(np.flatnonzero(self._inside(block)))[0],
            )
        if not len(rows):  # nobody here has it, so the other panels say what it is
            rows = self._everywhere(path[-1])
        own = self.base == self.columns[-1]
        if not len(rows) and not own:
            rows = np.flatnonzero(self.subject >= 0)
        values = np.unique(self.base_rows[rows])
        if not own:
            values = values[values >= 0]
        if self.base_people is None:
            same = self._inside(block) & np.isin(self.base_rows, values)
            return self._count(np.flatnonzero(same))[0]
        who = np.isin(self.base_people, values)
        return _sizes(block, who | self._with_level(path[-1]) if own else who)

    def _inside(self, block: Block) -> Mask:
        return block.mask & (self.subject >= 0)

    def _everywhere(self, label: str) -> Codes:
        """The rows with this event in all panels."""
        one = next(x for x in self.all_levels(self.columns[-1]) if x.label == label)
        return np.flatnonzero(one.mask & (self.subject >= 0))

    def _with_level(self, label: str) -> Mask:
        """All women for the line of the women, also those without an event."""
        people, name, empty = self.asked.people, self.base, self.levels(self.base)[1]
        table = _subjects(self.asked)
        levels = {x.label: x.mask for x in levels_of(table, name, self.asked.levels)}
        if empty is not None:
            levels.setdefault(empty.label, table.codes(name)[0] < 0)
        out = np.zeros(people.count, bool)
        if label in levels:
            out[people.subject[levels[label]]] = True
        return out

    def _read_base(self) -> tuple[Codes | None, Codes | None]:
        """The value that decides what 100% is: of each row, and of each subject.

        The second one only if it is a variable of the subjects.
        """
        asked, base = self.asked, self.base
        known = [*asked.data.names, *asked.people.table.names]
        if not isinstance(base, Word) and base not in known:
            raise InputError(
                f"denominator_by=: there is no variable {base!r}. "
                + (
                    rule_instead(base, FIGURE_DENOMINATORS, "denominator")
                    or nearest(base, known, "There are")
                )
            )
        if base in (GROUP, ANY):
            return None, None
        each = None
        if asked.of_subject(base):
            each = np.full(asked.people.count, -1)
            each[asked.people.subject] = _by_level(asked, base, _subjects(asked))
            rows = np.append(each, -1)[self.subject]
        else:
            rows = _by_level(asked, base, asked.data)
        if base != self.columns[-1] and base != asked.panels:
            self._check_one_value(rows)
        return rows, each

    def check_no_line(self, lines: Iterable[Term], people: bool) -> None:
        """Each bar is its own 100 %, as in a table: then a percent says nothing.

        With ``stack=`` the parts of a bar are what counts. And if the subjects are in a
        data frame of their own, ``people``, it is the women with an event of all women.
        """
        name = self.columns[-1]
        if self.base != name or self.stack is not None:
            return
        if people and self.asked.of_subject(name):
            return
        counts = [one for line in lines for one in line.counts.values()]
        if all(one.n == one.denominator for one in counts):
            raise InputError(
                f"denominator_by=: {name} is what the figure counts, so each percent "
                "would be 100. For the subjects of the group leave denominator_by= out."
            )

    def _check_one_value(self, base: Codes) -> None:
        """100% is everybody with the same test: then a line needs one test, not two."""
        codes, names = self.asked.data.codes(self.columns[-1])
        ok = (self.subject >= 0) & (codes >= 0)
        pairs = np.unique(np.stack([codes[ok], base[ok]]), axis=1)[0]
        twice = pairs[1:][pairs[1:] == pairs[:-1]]
        if len(twice):
            raise InputError(
                f"denominator_by=: {text_of(names[twice[0]])!r} has more than one "
                f"{self.base}, so 100% is not clear. Write panels={self.base!r}: then "
                "each value has its own panel."
            )

    # ---- who can have it

    def _read_risk(self) -> dict[str, Rules]:
        """``at_risk=`` by the name of the line.

        A value of the data that has another name in ``levels=`` also finds its line.
        """
        said = self.asked.options["at_risk"] or {}
        if not isinstance(said, Mapping):
            raise InputError('at_risk=: write {"Pregnancy": {"sex": "female"}}.')
        lines: dict[str, str] = {}
        joined: dict[str, str] = {}
        for name in self.columns:
            values = self.asked.data.codes(name)[1]
            for one in self.all_levels(name):
                own = {text_of(values[i]) for i in np.flatnonzero(one.hits[:-1])}
                for text in own:
                    (lines if len(own) == 1 else joined).setdefault(text, one.label)
        for name in self.columns:
            lines |= {one.label: one.label for one in self.all_levels(name)}
        out: dict[str, Rules] = {}
        names: dict[str, str] = {}
        for name, rules in said.items():
            if name not in lines and name in joined:
                raise InputError(
                    f"at_risk=: {name!r} is in the row {joined[name]!r} together with "
                    "other values. Write the label of the row: "
                    f"at_risk={{{joined[name]!r}: ...}}."
                )
            if name not in lines:
                shown = sorted({*lines.values()})
                raise InputError(
                    f"at_risk=: there is no row {name!r}. "
                    + nearest(name, shown, "The rows are")
                )
            if lines[name] in out:
                raise InputError(
                    f"at_risk=: {names[lines[name]]!r} and {name!r} are the same row. "
                    "Write one."
                )
            if not isinstance(rules, Mapping):
                raise InputError(
                    f"at_risk=: the condition for {name!r} is a dictionary, for "
                    f'example {{"sex": "female"}}, not {rules!r}.'
                )
            out[lines[name]], names[lines[name]] = rules, name
        return out

    def _who_can(self, risk: Sequence[Rules]) -> tuple[Mask, Mask | None]:
        """The subjects who meet the conditions.

        If a variable is not among the subjects, only the rows say it: then these too.
        """
        people, table = self.asked.people, self.asked.people.table
        rows = np.ones(table.count, bool)
        where: Mask | None = None
        for rules in risk:
            own = {k: v for k, v in rules.items() if k in table.names}
            rows &= table.where(own, "at_risk=")
            if more := {k: v for k, v in rules.items() if k not in own}:
                mask = self.asked.data.where(more, "at_risk=")
                where = mask if where is None else where & mask
        who = np.zeros(people.count, bool)
        who[people.subject[rows]] = True
        return who, None if where is None else where & np.append(who, False)[
            self.subject
        ]

    def _at_risk(self, rows: Codes, path: Sequence[str]) -> Codes:
        """The rows of a line without those of subjects who cannot have it."""
        if path[-1] not in self.risk:
            return rows
        who, where = self._who_can([self.risk[path[-1]]])
        can = who[self.subject[rows]]
        lost = self.subject[rows[~can & self.grouped[rows]]]
        self.outside.setdefault(path[-1], set()).update(lost.tolist())
        return rows[can if where is None else where[rows]]

    def warn_at_risk(self) -> None:
        """Somebody has an event that they cannot have: say it, something is wrong."""
        table = self.asked.people.table
        unknown = (unknown_risk(self.asked.people, one) for one in self.risk.values())
        for text in dict.fromkeys(chain.from_iterable(unknown)):
            warn(text)
        for name, lost in self.outside.items():
            if not lost:
                continue
            said = " and ".join(
                condition(table.label(column), want)
                for column, want in self.risk[name].items()
                if column in table.names
            )
            does, is_ = ("does", "is") if len(lost) == 1 else ("do", "are")
            warn(
                f"at_risk=: {many(len(lost), 'subject')} in the row {name.strip()!r} "
                f"{does} not meet the condition {said} and {is_} not counted. Check "
                "the data and the condition."
            )


def _sizes(block: Block, who: Mask | None = None) -> dict[str, int]:
    """The subjects of each group in a panel, or only those in ``who``."""
    return {
        g.key: g.count if who is None else int((g.members & who).sum())
        for g in block.people.groups
    }


def _by_value(data: Data, name: str, rows: Codes) -> list[Codes]:
    """These rows for each value of a variable. The last ones have none."""
    codes, values = data.codes(name)
    order = rows[np.argsort(codes[rows], kind="stable")]
    starts = np.searchsorted(codes[order], np.arange(len(values)))
    empty, *known = np.split(order, starts)
    return [*known, empty]


def _subjects(asked: Ask) -> Data:
    """The table of the subjects. A value that only the events have is no mistake."""
    out = copy(asked.people.table)
    out.other = None if asked.same_table else asked.data
    return out


def _by_level(asked: Ask, name: str, table: Data) -> Codes:
    """A number for each value, and one for all values of a level of ``levels=``."""
    out: Codes = table.codes(name)[0].copy()
    levels = levels_of(table, name, asked.levels) if name in asked.levels else []
    if levels and np.sum([one.hits for one in levels], axis=0).max() > 1:
        return out  # a value has several levels, such as "Grade 3" and "Any grade"
    start = out.max(initial=-1) + 1
    for i, one in enumerate(levels):
        out[one.mask & (out >= 0)] = start + i
    return out
