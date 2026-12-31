"""``ts.over_time``: the same subjects, visit after visit."""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property, partial
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame
from numpy.typing import NDArray

from . import _print
from ._ask import (
    Ask,
    Block,
    ask,
    block_levels,
    check_rows_above,
    known_line,
    missing_line,
    named,
    one_table,
)
from ._board import Board, Have, Row, RowsBehind, columns_for
from ._compare import Source, Visits
from ._data import Data, Mask, text_of
from ._errors import InputError, nearest, one_of
from ._groups import Group, Level, levels_of, not_shown
from ._names import in_text
from ._result import Result
from ._steps import Look
from ._summary import (
    BASES,
    METHODS,
    Item,
    _joined_name,
    _note_numbers,
    _one,
    add_up,
    cells_of,
    describe,
    known_of,
    share_of,
)
from ._words import CUMULATIVE, Pattern, beside_name, read_times

if TYPE_CHECKING:
    from ._subject_data import SubjectData

ACROSS = ("stats", "values", "levels")
Index = NDArray[np.intp]


def over_time(
    data: IntoDataFrame,
    columns: str | Sequence[str] | Mapping[str, str],
    *,
    time: str | Sequence[str],
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    out_of: IntoDataFrame | SubjectData | None = None,
    within: str | Sequence[str] | Mapping[str, str] | None = None,
    where: Mapping[str, Any] | None = None,
    levels: Mapping[str, Any] | None = None,
    at: str | float | Sequence[str] | Sequence[float] | None = None,
    across: Literal["values", "stats", "levels"] | None = None,
    percent_of: Literal["known", "group", "row"] = "known",
    pool: Mapping[str, Sequence[str]] | None = None,
    total: bool | str = False,
    known: bool | str | Sequence[str] = False,
    missing: bool | str | Sequence[str] = "Missing",
    labels: Mapping[str, str] | None = None,
    confidence: float = 0.95,
) -> Result:
    """Summarize values at each visit, such as vital signs, laboratory values or scores.

    Use it for data with one row for each subject and visit. A numeric column shows its
    statistics at each visit, and a category shows counts and percentages. If a subject
    has two rows at the same visit, an error is raised that names the column in which
    they differ.

    Args:
        data: Data frame with one row for each subject and visit. If it contains several
            tests or scores, select one with ``where``, or use ``within`` for one block
            each.
        columns: Columns to describe at each visit. A change from baseline is not
            calculated; it must be a column of the data.
            - One column, for example ``"AVAL"``.
            - A list of columns, for example ``["AVAL", "CHG"]``. The label is the label
              of the column, or its name.
            - A dictionary with your own labels, for example ``{"AVAL": "Value", "CHG":
              "Change"}``.
        time: Column with the visits or times, for example ``time="AVISIT"``. Each value
            becomes a block of the table. A list of two columns is the visit and the
            time point within it, for example ``time=["AVISIT", "ATPT"]``.
        by: Column that defines the groups, for example the treatment. Each of its
            values becomes a column of the table, with N in the heading. A list of two
            columns gives two levels of headings. Default: one column with all subjects.
        id: Column that identifies the subject, for example ``id="USUBJID"``. Required,
            because each subject has several rows.
        out_of: Data frame with all subjects, one row each. Use it if ``data`` does not
            contain every subject, or does not contain the groups. N and the groups are
            then taken from this data frame.
        within: Column that splits the table into blocks, one below the other, for
            example one for each laboratory test, with ``within="PARAM"``. A list nests
            the blocks. A dictionary, ``{"PARAM": "Test"}``, also names the column above
            the rows.
        where: Selects rows of ``data``, for example ``where={"PARAMCD": "SYSBP"}``. If
            you name several columns, all conditions must be true. Default: all rows.
        levels: Order and names of the values of a column, for the visits, the
            categories, the groups and the blocks. A value that you do not list is
            excluded, and a note counts it.
            - A list sets the order, for example ``{"AVISIT": ["Baseline", "Week
              24"]}``.
            - A dictionary also renames, for example ``{"ANRIND": {"Low": "LOW", "High":
              "HIGH"}}``. The new name comes first, then the value in the data.
            - A list on the right combines values, for example ``{"ANRIND": {"High":
              "HIGH", "Not high": ["LOW", "NORMAL"]}}``.
        at: Times to show. Default: all times.
            - Numbers, for example ``[0, 10, 20]``, or a single number, ``10``.
            - A sequence, for example ``"0 to 12 by 4"``, here 0, 4, 8 and 12.
            - Equal steps up to the last time, for example ``"every 6"``, starting with
              6.
            - Names of visits, for example ``["Baseline", "Week 24"]``.
        across: Places values, statistics or categories in columns of their own below
            each group. Default: everything is in rows.
            - ``"values"``: one column for each of the ``columns``, such as the value
              and its change. All must be numeric.
            - ``"stats"``: one column for each statistic, such as n, mean and SD.
            - ``"levels"``: one column for each category, such as low, normal and high.
              All ``columns`` must be categories.
        percent_of: Denominator of the percentages of a category.
            - ``"known"``: the subjects of the group with a value at this visit.
            - ``"group"``: all subjects of the group, also those who left the study.
            - ``"row"``: all subjects of the row, so that the groups of a row add up to
              100%.
        pool: Adds a column that combines groups, for example ``pool={"Any dose": ["Low
            Dose", "High Dose"]}``. The original groups stay in the table. To replace
            them, use ``levels``.
        total: Adds a column with all subjects at the right. ``True`` labels it "Total";
            a string is your own heading.
        known: Adds a row above the categories of each visit with the number of subjects
            who have a value. ``True`` labels it "n"; a string is your own label, such
            as ``known="Assessed"``. A list names the columns that get the row. Default:
            no such row.
        missing: Label of the row that counts, for a category, the subjects of the group
            without a value at the visit. The row appears only if values are missing.
            ``False``: no such row; a note then says that these subjects are not
            counted. A list names the columns that get the row.
        labels: Labels for your columns, for example ``labels={"AVAL": "Blood pressure
            (mmHg)"}``. Names that the table does not use are ignored. Not needed if the
            data frame has its labels in ``data.attrs["labels"]``.
        confidence: Confidence level of the intervals, between 0 and 1. For example,
            ``confidence=0.90`` gives 90% intervals. It has an effect only if the table
            shows an interval, for example with ``.stats("mean (ci)")``.

    Returns:
        A `Result`, the table. ``.stats()`` and ``.precision()`` change its cells, and
        ``.compare()`` and ``.p_values()`` compare the groups at each visit.

    Raises:
        InputError: A column, a group or a visit does not exist, a subject has two rows
            at the same visit, or two parameters do not fit together.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> lab = pd.DataFrame(
        ...     {"id": [1, 1, 2, 2], "week": [0, 4, 0, 4], "result": [5, 7, 6, 9]}
        ... )
        >>> table = ts.over_time(lab, "result", time="week", id="id")
        >>> table.stats("mean (sd)").cell("4")
        '8.0 (1.41)'
    """
    if id is None:
        raise InputError(
            "id=: name the column with the subject. A table over time has several "
            "rows for each subject, and without it nobody can count the subjects."
        )
    table, people = one_table(
        data, id=id, by=by, out_of=out_of, where=where, levels=levels, pool=pool,
        total=total, labels=labels,
    )  # fmt: skip
    question = ask(
        "over_time", table, people, id=id, within=within, levels=levels,
        confidence=confidence, columns=columns, time=time, at=at, across=across,
        percent_of=percent_of, known=known, missing=missing,
    )  # fmt: skip
    return Result(make, question, Look())


# ---- when


@dataclass(frozen=True)
class Moment:
    """One visit, or one time point in a visit."""

    levels: tuple[Level, ...]
    """One for each column of ``time=``. Without a time point, only the visit."""
    names: tuple[str, ...]
    mask: Mask

    @property
    def labels(self) -> tuple[str, ...]:
        return tuple(one.label for one in self.levels)

    @property
    def text(self) -> str:
        pairs = zip(self.names, self.labels, strict=True)
        return ", ".join(f"{name} = {label}" for name, label in pairs)


def _time_names(ask: Ask) -> list[str]:
    time = ask.options["time"]
    if not isinstance(time, str | list | tuple) or not time:
        raise InputError('time=: name the column with the visit, for example "visit".')
    names = [time] if isinstance(time, str) else [*time]
    for name in names:
        ask.data.need(name, "time=")
        if name in ask.within:
            raise InputError(f"{name} is in time= and in within=. Name it once.")
    return names


def _moments(ask: Ask, names: list[str]) -> tuple[list[Moment], list[str]]:
    """All visits in their order, and what the reader must know about them."""
    first, notes = _only_at(ask, names[0], levels_of(ask.data, names[0], ask.levels))

    def inside(above: tuple[Level, ...], mask: Mask) -> Iterator[Moment]:
        deep = len(above)
        if deep == len(names):
            yield Moment(above, tuple(names), mask)
            return
        empty = ask.data.codes(names[deep])[0] < 0
        if (mask & empty).any():  # a visit without a time point, such as the first one
            yield Moment(above, tuple(names[:deep]), mask & empty)
        for one in levels_of(ask.data, names[deep], ask.levels):
            yield from inside((*above, one), mask & one.mask)

    return [m for one in first for m in inside((one,), one.mask)], notes


def _only_at(ask: Ask, name: str, levels: list[Level]) -> tuple[list[Level], list[str]]:
    """What ``at=`` leaves over."""
    at, data = ask.options["at"], ask.data
    if at is None or not levels:
        return levels, []
    numbers = _numbers_of(data, name, levels)
    if isinstance(at, str) and any(one.label == at for one in levels):
        at = [at]
    if isinstance(at, list | tuple) and at and all(isinstance(a, str) for a in at):
        known = {one.label: one for one in levels}
        for text in at:
            if text not in known:
                raise InputError(
                    f"at=: {name} never holds {text!r}. "
                    + nearest(text, known, "It holds")
                )
        return [one for one in levels if one.label in at], []
    if numbers is None:
        raise InputError(
            f"at=: {name} is text, so {at!r} does not fit. Write the visits as they "
            f"print, at=[{levels[0].label!r}], or name a column of numbers in time=."
        )
    named = not data.is_number(name) and not data.is_date(name)
    if named and isinstance(at, str) and not re.search(r"\bevery\b|\bby\b", at, re.I):
        raise InputError(
            f"at=: {name} never holds {at!r}. "
            + nearest(at, [one.label for one in levels], "It holds")
        )
    asked = read_times(at, max((max(x, default=0.0) for x in numbers), default=0.0))
    kept, seen = [], set()
    for one, own in zip(levels, numbers, strict=True):
        near = {t for t in asked if any(abs(t - x) < 1e-9 for x in own)}
        if near:
            kept.append(one)
            seen |= near
    if not kept:
        raise InputError(
            f"at=: there is no value at any of these times. {name} holds "
            f"{', '.join(one.label for one in levels[:12])}."
        )
    gone = [text_of(t) for t in asked if t not in seen]
    return kept, [f"No values at {', '.join(gone)}."] if gone else []


def _numbers_of(
    data: Data, name: str, levels: Sequence[Level]
) -> list[list[float]] | None:
    """The time of each level as a number, from the column or its number column."""
    source = name if data.is_number(name) else data.number_column(name)
    if source is None:
        return None
    x = data.floats(source)
    out = []
    for one in levels:
        found = np.unique(x[one.mask])
        out.append([float(v) for v in found[np.isfinite(found)]])
    return out


# ---- one column at one visit


@dataclass(frozen=True)
class Spot:
    """One column at one visit, for all groups."""

    ask: Ask
    block: Block
    moment: Moment
    item: Item
    rows: Index
    """The rows of the data, also without a value."""
    values: Any
    """The whole column, as numbers. ``None`` for text."""
    places: _print.Places
    of_group: Mapping[str, Index]
    """The rows with a value."""
    visits: Visits

    @property
    def text(self) -> str:
        return ", ".join(x for x in (self.block.text, self.moment.text) if x)

    @property
    def is_text(self) -> bool:
        return self.item.kind == "categories"

    @cached_property
    def has_values(self) -> bool:
        return any(len(rows) for rows in self.of_group.values())

    @cached_property
    def behind(self) -> RowsBehind:
        moment = self.moment
        also = {
            **self.block.also,
            **dict(zip(moment.names, moment.labels, strict=True)),
        }
        return RowsBehind(self.ask.data, self.mask(self.rows), also)

    def mask(self, rows: Index) -> Mask:
        out = np.zeros(self.ask.data.count, bool)
        out[rows] = True
        return out

    def patterns(self, look: Look, level: Level | None = None) -> tuple[Pattern, ...]:
        kind = "numbers" if self.item.kind == "numbers" else "categories"
        behind = self.behind
        if level is not None:
            rows = behind.mask & level.mask
            behind = RowsBehind(behind.data, rows, behind.also)
        found = look.patterns(kind, self.item.name, behind) or ()
        if kind == "numbers":
            return found
        return cells_of(self.ask, found, self.item)

    def everybody(self, g: Group) -> int:
        """All subjects of the group, also without a value."""
        return next(o.count for o in self.block.people.groups if o.key == g.key)

    # ---- counting

    def gone(self) -> dict[str, int]:
        """How many subjects of each group have no value at this visit."""
        return {
            g.key: self.everybody(g) - self.subjects(self.of_group[g.key])
            for g in self.ask.groups
        }

    def subjects(self, rows: Index) -> int:
        return len(np.unique(self.ask.rows.subject[rows]))

    def share(self, g: Group, level: Level | None) -> tuple[int, int]:
        hit = self.item.hit if level is None else level.mask
        assert hit is not None
        return self.share_of_rows(g, hit)

    def share_up_to(self, g: Group, level: Level) -> tuple[int, int]:
        """This value and all that print above it."""
        lines = _levels_here(self)
        masks = [one.mask for one in lines[: lines.index(level) + 1]]
        return self.share_of_rows(g, np.any(masks, axis=0))

    def share_of_rows(self, g: Group, hit: Mask) -> tuple[int, int]:

        def count(key: str) -> int:
            rows = self.of_group[key]
            return self.subjects(rows[hit[rows]])

        base = self.ask.options["percent_of"]
        if base == "group":
            return count(g.key), self.everybody(g)
        if base == "row":
            single = [o for o in self.ask.groups if o.kind == "single"]
            return count(g.key), sum(count(o.key) for o in single or self.ask.groups)
        return count(g.key), self.subjects(self.of_group[g.key])

    def have(self, g: Group, names: tuple[str, ...], level: Level | None) -> Have:
        confidence = self.ask.confidence
        if self.item.kind != "numbers":
            have = share_of(*self.share(g, level), confidence)
            if level is not None and {*names} & {*CUMULATIVE}:
                add_up(have, *self.share_up_to(g, level))
            return have
        x = self.values[self.of_group[g.key]]
        key = ("over time", self.text, self.item.name, g.key, names)
        found = self.ask.once(key, partial(describe, x, names, confidence))
        whole = self.everybody(g)
        gone = whole - len(x)
        values = found | {
            "n": len(x), "N": whole, "missing": gone,
            "missing percent": 100 * gone / whole if whole else None,
        }  # fmt: skip
        return Have(
            values, places=self.places, methods=METHODS, confidence=confidence,
            parts={"missing percent": (gone, whole)},
        )  # fmt: skip

    def write(
        self, board: Board, p: Pattern, g: Group, level: Level | None = None
    ) -> str:
        names = tuple(sorted({s.name for s in p.slots}))
        x = self.ask.data.floats(self.item.name) if self.values is not None else None
        rows = self.of_group[g.key]
        return board.write(
            p, self.have(g, names, level), self.behind, table="over_time",
            column=self.item.name, level=None if level is None else level.label,
            within=self.text, group=g.key,
            rows=lambda: None if x is None else x[rows],
        )  # fmt: skip

    # ---- what the next steps need

    def source(self, names: Sequence[str] = (), level: Level | None = None) -> Source:
        """The row for ``.compare()`` and ``.p_values()``.

        ``of``: the numbers or counts of a group at this visit. ``rows``: its rows of
        the data. ``visits``: all visits of the block, for a model over time.
        """
        item = self.item
        common: dict[str, Any] = {
            "column": item.name, "within": self.text, "behind": self.behind,
            "places": self.places, "names": tuple(names), "visits": self.visits,
            "label": item.label,
            "rows": lambda g: self.mask(self.of_group[g.key]),
        }  # fmt: skip
        if item.kind == "numbers":
            return Source(
                "numbers", lambda g: self.values[self.of_group[g.key]], **common
            )
        if self.is_text and level is None:
            return Source(
                "table",
                lambda g: [self.share(g, one)[0] for one in item.levels],
                levels=tuple(one.mask for one in item.levels),
                **common,
            )
        return Source(
            "share",
            lambda g: self.share(g, level),
            level=None if level is None else level.label,
            hit=item.hit if level is None else level.mask,
            **common,
        )

    def rows_behind(self, level: Level | None = None) -> dict[str, Callable[[], Mask]]:
        def rows(key: str) -> Mask:
            out = self.mask(self.of_group[key])
            hit = self.item.hit if level is None else level.mask
            return out if hit is None else out & hit

        return {g.key: partial(rows, g.key) for g in self.ask.groups}


@dataclass(frozen=True)
class Part:
    """One value of ``within=`` with all its visits."""

    block: Block
    visits: list[tuple[Moment, list[Spot]]]

    @property
    def spots(self) -> Iterator[Spot]:
        return (spot for _, spots in self.visits for spot in spots)


def _parts(
    ask: Ask, names: list[str], items: list[Item]
) -> tuple[list[Part], list[str]]:
    moments, notes = _moments(ask, names)
    data = ask.data
    inside = np.logical_or.reduce(ask.rows.groups)
    always = len(names) == 1 and not ask.within and names[0] in ask.levels
    out = []
    test = [name for name in ask.within if not ask.of_subject(name)]
    alike: dict[tuple[str, ...], Mask] = {}  # one test has the same decimals everywhere
    for block in ask.blocks():
        key = tuple(block.also.get(name, "") for name in test)
        alike[key] = alike.get(key, False) | (block.mask & inside)
    for block in ask.blocks():
        rows = np.flatnonzero(block.mask & inside)
        same = alike[tuple(block.also.get(name, "") for name in test)]
        places = _places(ask, np.flatnonzero(same), items)
        visits = []
        for moment in moments:
            here = rows[moment.mask[rows]]
            if len(here) or always:
                spots = [
                    _spot(ask, block, moment, moments, item, here, places[item.name])
                    for item in items
                ]
                visits.append((moment, spots))
        if visits:
            out.append(Part(block, visits))
    if (empty := inside & (data.codes(names[0])[0] < 0)).any():
        count, label = ask.who(empty, records=True), in_text(data.label(names[0]))
        notes.append(f"Excluded: {count} with missing {label}.")
    return out, notes


def _spot(
    ask: Ask,
    block: Block,
    moment: Moment,
    moments: Sequence[Moment],
    item: Item,
    rows: Index,
    places: _print.Places,
) -> Spot:
    known = rows[known_of(item, ask.data.codes(item.name)[0])[rows]]
    groups = zip(ask.groups, ask.rows.groups, strict=True)
    of_group = {g.key: known[mask[known]] for g, mask in groups}
    for g in ask.groups:
        if g.kind == "single" or item.kind == "numbers" or not ask.people.by:
            _one_row_each(ask, block, moment, item, g, of_group[g.key])
    visits = Visits(
        time=moment.names[0],
        label=moment.labels[0],
        levels=tuple({m.labels[0]: m.levels[0] for m in moments}.values()),
        rows=np.logical_and.reduce([block.mask, *(o.mask for o in moment.levels[1:])]),
    )
    values = (
        ask.once(("floats", item.name), partial(ask.data.floats, item.name))
        if item.kind == "numbers"
        else None
    )
    return Spot(ask, block, moment, item, rows, values, places, of_group, visits)


# ---- one row for each subject


def _one_row_each(
    ask: Ask, block: Block, moment: Moment, item: Item, g: Group, rows: Index
) -> None:
    subject = ask.rows.subject[rows]
    kinds, counts = np.unique(subject, return_counts=True)
    if not len(counts) or counts.max() < 2:
        return
    who = text_of(
        ask.people.table.codes(str(ask.people.id))[1][int(kinds[counts.argmax()])]
    )
    where = ", ".join((*block.labels, *moment.labels))
    start = f"{item.name}: subject {who!r} has {int(counts.max())} values"
    if g.kind != "single" and ask.people.moving:
        raise InputError(
            f"{start} in {g.names[0]!r} at {where}, because subjects change the group. "
            "Leave out pool= and total=, or choose one period with where=."
        )
    block_rows = np.flatnonzero(block.mask & (ask.rows.subject >= 0))
    block_rows = block_rows[known_of(item, ask.data.codes(item.name)[0])[block_rows]]
    found = tell_apart(ask, block_rows, ask.rows.subject[block_rows], item.name,
                       per=moment.names)  # fmt: skip
    if found is None:
        hint = (
            "No single column tells them apart. Keep one row for each subject and "
            "visit with where=."
        )
    elif found.each:
        within = [*ask.within, found.name] if ask.within else found.name
        hint = (
            f"{found.name} tells them apart ({', '.join(found.texts)}). Write "
            f"within={within!r} for one block each, "
            f"time={[*moment.names, found.name]!r} to show each below the visit, "
            f"or keep one: {found.where}."
        )
    else:
        hint = f"Keep one: {found.where} leaves one row for each subject and visit."
    raise InputError(f"{start} at {where}. {hint}")


@dataclass(frozen=True)
class Apart:
    """A column that helps if a subject has several rows."""

    name: str
    texts: list[str]
    """Up to 4 of its values, the best one first."""
    value: str | None
    """With this value nobody has two rows, and few subjects are lost."""
    each: bool
    """Does the column make all rows of a subject different?"""

    @property
    def where(self) -> str:
        return f"where={{{self.name!r}: {self.value!r}}}"


def tell_apart(
    ask: Ask, rows: Index, subject: Any, *known: str, per: Sequence[str] = ()
) -> Apart | None:
    """The column that chooses one row for each subject, and for each ``per``.

    One of its values must keep at least half of them. So a date, a result or a number
    of the row is never the advice.
    """
    data, people = ask.data, ask.people
    used = {*known, *per, *ask.within, *people.by, people.id, ask.options.get("id")}
    codes_per = [data.codes(name)[0][rows] for name in per]
    if codes_per:  # a row without a visit is not in the table
        shown = np.min(codes_per, axis=0) >= 0
        rows, subject = rows[shown], subject[shown]
        codes_per = [codes[shown] for codes in codes_per]
    _, key = np.unique(np.c_[(subject, *codes_per)], axis=0, return_inverse=True)
    key = key.ravel()
    every = int(key.max(initial=-1)) + 1
    found = []
    for name in data.names:
        if name in used:
            continue
        codes, values = data.codes(name)
        own = codes[rows]
        kinds, sizes = np.unique(own, return_counts=True)
        kept = []
        for c, size in zip(kinds, sizes, strict=True):
            if 2 * size >= every and len(np.unique(key[own == c])) == size:
                kept.append((-int(size), -int(c), int(c)))
        if not kept or len(kinds) < 2:
            continue
        best = min(kept)[2]
        each = len(np.unique(np.c_[key, own], axis=0)) == len(rows)
        texts = {int(c): text_of(values[c]) if c >= 0 else "empty" for c in kinds}
        first = [best, *(c for c in reversed(texts) if c != best)][:4]
        number = data.is_number(name) or data.is_date(name)
        long = max(map(len, texts.values()))  # of a code and its long name, the code
        rank = (not each, min(kept)[0], number, len(kinds), long, name)
        value = texts[best] if best >= 0 else None
        found.append((rank, Apart(name, [texts[c] for c in first], value, each)))
    return min(found, key=lambda one: one[0])[1] if found else None


# ---- decimals


def _places(ask: Ask, rows: Index, items: Sequence[Item]) -> dict[str, _print.Places]:
    """The same decimals at all visits of a block, and for a value and its change."""
    out: dict[str, _print.Places] = {}
    first: tuple[Any, _print.Places] | None = None
    for item in items:
        if item.kind != "numbers":
            out[item.name] = _print.Places(0, 1)
            continue
        x = ask.once(("floats", item.name), partial(ask.data.floats, item.name))[rows]
        own = _print.places(x)
        if first is None:
            first = x, own
        elif _is_change(first[0], x, ask.rows.subject[rows]):
            own = first[1]
        out[item.name] = own
    return out


def _is_change(value: Any, change: Any, subject: Any) -> bool:
    """Is the second column the change of the first one, also in percent?

    Then the value without its change is the value at the start. It is the same at
    every visit of a subject, or one of the values that the subject has.
    """
    ok = np.isfinite(value) & np.isfinite(change) & (change != 0)
    count = int(ok.sum())
    if count < 2:
        return False
    known = np.isfinite(value)
    # Files often keep 8 digits: 127.33333 less -12.666667 is 139.999997, not 140.
    whole = math.floor(math.log10(float(np.median(np.abs(value[ok]))) or 1.0))
    digits = min(6, 5 - whole)
    own = np.unique(np.c_[subject, np.round(value, digits)][known], axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        for start in (value - change, value / (1 + change / 100)):
            start = np.nan_to_num(
                np.round(start[ok], digits), posinf=-1e300, neginf=-1e300
            )
            pairs = np.r_[np.c_[subject[ok], start], own]
            _, at, seen = np.unique(
                pairs, axis=0, return_inverse=True, return_counts=True
            )
            if (seen[at.ravel()][:count] > 1).mean() >= 0.8:
                return True
    return False


# ---- the table


def make(ask: Ask, look: Look) -> Board:
    """Fill the board."""
    board = ask.board(look)
    across = ask.options["across"]
    if across is not None:
        one_of(across, ACROSS, "across")
    one_of(ask.options["percent_of"], BASES, "percent_of")
    missing_line(ask)
    known_line(ask)
    check_rows_above(ask)
    names = _time_names(ask)
    items: list[Item] = ask.once("items", lambda: _items(ask))
    parts, notes = ask.once("parts", lambda: _parts(ask, names, items))
    fill = {None: _below, "stats": _stats, "values": _values, "levels": _levels}
    inner = fill[across](Page(board, look, parts, items))
    counts = {g.key: g.count for g in ask.groups}
    board.columns = columns_for(ask.groups, counts, inner)
    board.write_sizes()
    if ask.data.is_number(names[0]):
        time = ask.data.label(names[0])
        board.stub = f"{board.stub}\n  {time}" if board.stub else time
        if board.plain_stub is not None:
            board.plain_stub = f"{board.plain_stub}\n  {time}".strip("\n")
    _name_columns(ask, board, names, items)
    if not board.rows:
        board.rows.append(Row("No values", {}, 0, "empty"))
    _notes(ask, board, look, parts, items, notes)
    return board


def _name_columns(
    ask: Ask, board: Board, names: Sequence[str], items: Sequence[Item]
) -> None:
    """For ``.headings("column")``. The statistic of all rows is above the visits."""
    visits = [ask.data.label(name) for name in names]
    if board.plain_stub is not None:
        said = board.stub.partition("\n")[0]
        board.heads = [*visits[:-1], f"{said}\n{visits[-1]}" if said else visits[-1]]
    elif len(items) == 1:
        board.heads = [*visits, items[0].label]
    else:
        board.heads = [*visits, "Measurement", "Statistic"]


def _items(ask: Ask) -> list[Item]:
    columns = named(ask.options["columns"], ask.data)
    if not columns:
        raise InputError('Name at least one column, for example "weight".')
    out = [_one(ask, name, label) for name, label in columns.items()]
    for one in out:
        if one.kind == "date":
            raise InputError(f"{one.name} holds dates. Use ts.summary() for them.")
    return out


Inner = list[tuple[str, str]] | None
"""The columns inside each group."""


class Page:
    """The rows while they are written: headings, and what stands in them."""

    def __init__(
        self, board: Board, look: Look, parts: list[Part], items: Sequence[Item]
    ) -> None:
        self.board, self.look, self.parts, self.items = board, look, parts, items
        self.single = len(items) == 1
        self.times = max((len(m.names) for p in parts for m, _ in p.visits), default=1)

    def label(self, p: Pattern) -> str:
        return p.label(self.board.confidence)

    def with_name(self, text: str, p: Pattern) -> str:
        """``"Weight, mean (SD)"``."""
        return _joined_name(text, p, self.board.confidence) if text else self.label(p)

    def only(self, part: Part) -> Pattern | None:
        """The one cell of all visits, if there is one. Then a visit is one row."""
        found = {p.text: p for s in part.spots for p in s.patterns(self.look)}
        several = any(
            len(cells := s.patterns(self.look)) != 1
            or (not s.is_text and not beside_name(cells))
            for s in part.spots
        )
        return None if several or len(found) != 1 else next(iter(found.values()))

    def walk(
        self, name: str, collapse: bool
    ) -> Iterator[tuple[Part, Pattern | None, int, str, list[Spot]]]:
        """Visit by visit, with the headings above it.

        ``name``: what the table is about, for the heading above the row names. The one
        cell of all visits is named there too, or beside the block if blocks differ.
        """
        only = {i: self.only(p) if collapse else None for i, p in enumerate(self.parts)}
        texts = {None if p is None else self.label(p) for p in only.values()}
        first = only.get(0)
        everywhere = len(texts) == 1 and first is not None
        self.board.stub = (
            self.with_name(name, first) if everywhere and first is not None else name
        )
        self.board.plain_stub = name if everywhere else None
        for i, part in enumerate(self.parts):
            one, deep = only[i], len(part.block.labels)
            if deep:
                self.board.block_heading(part.block)
                if one is not None and not everywhere:
                    last = self.board.rows[-1]
                    last.said, last.label = last.label, self.with_name(last.label, one)
            before: tuple[str, ...] = ()
            for moment, spots in part.visits:
                *above, label = moment.labels
                for k, text in enumerate(above):
                    if before[: k + 1] != moment.labels[: k + 1]:
                        self.add(Row(text, {}, deep + k, "heading", part.block.text))
                before = moment.labels
                start = len(self.board.rows)
                yield part, one, deep + len(above), label, spots
                # Without a time point, the column of the time points stays empty.
                self.board.rows[start].skip = self.times - len(moment.names)

    def add(self, row: Row) -> Row:
        self.board.rows.append(row)
        return row

    def heading(self, label: str, deep: int, spot: Spot, source: bool) -> None:
        names = [s.name for p in spot.patterns(self.look) for s in p.slots]
        own = spot.source(names) if source else None
        self.add(Row(label, {}, deep, "heading", spot.text, own))

    # ---- one row

    def row(
        self, spot: Spot, label: str, p: Pattern, deep: int, *, folded: bool = False
    ) -> None:
        """One statistic, all groups. ``folded``: the label is only the visit."""
        cells = {g.key: spot.write(self.board, p, g) for g in spot.ask.groups}
        self.add(
            Row(
                label, cells, deep, "value", spot.text, spot.source(p.names),
                spot.rows_behind(), _line(spot, p.text),
                statistic=self.label(p) if folded else "",
            )
        )  # fmt: skip

    def inside(self, spot: Spot, deep: int) -> None:
        """The statistics, or the values of a text column."""
        if not spot.is_text:
            patterns = spot.patterns(self.look)
            for p in patterns:
                extra = 1 if p.below else 0
                self.row(spot, self.label(p), p, deep + extra)
            return
        if label := known_line(spot.ask, spot.item.name):
            have = {k: spot.subjects(rows) for k, rows in spot.of_group.items()}
            self.count(spot, label, have, deep, "known")
        for level in _levels_here(spot):
            patterns = spot.patterns(self.look, level)
            cells = [
                {g.key: spot.write(self.board, p, g, level) for g in spot.ask.groups}
                for p in patterns
            ]
            several = len(cells) > 1
            self.add(
                Row(
                    level.label, cells[0] if len(cells) == 1 else {}, deep, "level",
                    spot.text, spot.source(level=level), spot.rows_behind(level),
                )
            )  # fmt: skip
            for p, own in zip(patterns, cells, strict=True):
                if several:
                    self.add(Row(self.label(p), own, deep + 1, "value", spot.text))
        self.missing(spot, deep)

    def missing(self, spot: Spot, deep: int) -> None:
        label = missing_line(spot.ask, spot.item.name)
        gone = spot.gone()
        if not any(gone.values()):
            return
        if label is None:
            return
        self.count(spot, label, gone, deep, "missing")

    def count(
        self, spot: Spot, label: str, counts: Mapping[str, int], deep: int, what: str
    ) -> None:
        """A row of whole numbers: the subjects with a value, or without one."""
        for key, count in counts.items():
            self.board.numbers.append(
                {
                    "table": "over_time", "column": spot.item.name,
                    "within": spot.text, "group": key, "statistic": what,
                    "value": count, "text": str(count), "count": count,
                }
            )  # fmt: skip
        cells = {key: str(count) for key, count in counts.items()}
        self.add(Row(label, cells, deep, what, spot.text))


def _line(spot: Spot, text: str) -> str:
    """The same number of all visits lines up. Counts line up in the whole table."""
    if spot.item.kind != "numbers":
        return ""
    return f"{spot.block.text}|{spot.item.name}|{text}"


def _levels_here(spot: Spot) -> list[Level]:
    """The rows of a block are the same at each visit."""
    return block_levels(spot.ask, spot.block, [*spot.item.levels], spot.item.name)


def _shown(spots: list[Spot]) -> list[Spot]:
    """There is no change at the start, so there is no empty row for it."""
    return [s for s in spots if s.has_values] or spots


def _below(page: Page) -> Inner:
    """Everything below each other."""
    single, name = page.single, page.items[0].label if page.single else ""
    for _, one, deep, label, spots in page.walk(name, single):
        spot = spots[0]
        if single and one is not None and not spot.is_text:
            page.row(spot, label, one, deep, folded=True)
            continue
        page.heading(label, deep, spot, source=single)
        if single:
            page.inside(spot, deep + 1)
            continue
        for spot in _shown(spots):
            patterns = spot.patterns(page.look)
            text = spot.item.label
            lone = beside_name(patterns)
            if lone or (len(patterns) == 1 and spot.is_text):
                text = page.with_name(text, patterns[0])
            if lone and not spot.is_text:
                page.row(spot, text, patterns[0], deep + 1)
                continue
            page.heading(text, deep + 1, spot, source=True)
            page.inside(spot, deep + 2)
    return None


def _stats(page: Page) -> Inner:
    """n, mean and SD as columns."""
    single, name = page.single, page.items[0].label if page.single else ""
    labels: dict[str, None] = {}

    def add(spot: Spot, label: str, level: Level | None, deep: int) -> None:
        patterns = spot.patterns(page.look, level)
        labels.update(dict.fromkeys(page.label(p) for p in patterns))
        cells = {
            f"{g.key} | {page.label(p)}": spot.write(page.board, p, g, level)
            for g in spot.ask.groups
            for p in patterns
        }
        names = [s.name for p in patterns for s in p.slots]
        kind = "value" if level is None else "level"
        page.add(
            Row(
                label, cells, deep, kind, spot.text, spot.source(names, level),
                spot.rows_behind(level), _line(spot, ""),
            )
        )  # fmt: skip

    for _, _, deep, label, spots in page.walk(name, False):
        if single and not spots[0].is_text:
            add(spots[0], label, None, deep)
            continue
        page.heading(label, deep, spots[0], source=False)
        for spot in _shown(spots):
            if not spot.is_text:
                add(spot, spot.item.label, None, deep + 1)
                continue
            if not single:
                page.heading(spot.item.label, deep + 1, spot, source=False)
            for level in _levels_here(spot):
                add(spot, level.label, level, deep + (1 if single else 2))
    return [(x, x) for x in labels]


def _values(page: Page) -> Inner:
    """Value and change as columns."""
    texts = [item.name for item in page.items if item.kind == "categories"]
    if texts:
        raise InputError(
            'across="values" puts columns of numbers beside each other, and '
            f'{texts[0]} is text. Leave it out, or write across="levels".'
        )
    labels = [item.label for item in page.items]
    twice = len(set(labels)) < len(labels)
    keys = {i.name: i.name if twice else i.label for i in page.items}
    for part, one, deep, label, spots in page.walk("", True):
        if one is None:
            page.heading(label, deep, spots[0], source=False)
        rows: dict[str, dict[str, str]] = {}
        sources: dict[str, dict[str, Source]] = {}
        for spot in spots:
            for p in spot.patterns(page.look):
                own = sources.setdefault(page.label(p), {})
                own[spot.item.name] = spot.source(p.names)
                cells = rows.setdefault(page.label(p), {})
                empty = not _shown(spots)[0].has_values
                # An empty cell stays empty, but not if .stats(no_value=) has a text
                if spot.has_values or empty or page.look.said_no_value:
                    for g in spot.ask.groups:
                        key = f"{g.key} | {keys[spot.item.name]}"
                        cells[key] = spot.write(page.board, p, g)
        for text, cells in rows.items():
            page.add(
                Row(
                    text if one is None else label, cells, deep + (one is None),
                    "value", spots[0].text, line=f"{part.block.text}|{text}",
                    others=sources[text],
                )
            )  # fmt: skip
    return [(keys[item.name], item.label) for item in page.items]


def _levels(page: Page) -> Inner:
    """CR, PR and SD as columns."""
    for item in page.items:
        if item.kind != "categories":
            raise InputError(
                f'across="levels" needs columns with text, and {item.name} holds '
                'numbers. Write across="stats" or across="values".'
            )
    single, name = page.single, page.items[0].label if page.single else ""
    for _, one, deep, label, spots in page.walk(name, True):
        lone = single and one is not None
        if not lone:
            page.heading(label, deep, spots[0], source=False)
        for spot in spots:
            for i, p in enumerate(patterns := spot.patterns(page.look)):
                parts = [] if single else [spot.item.label]
                parts += [page.label(p)] if len(patterns) > 1 else []
                text = label if lone else ", ".join(parts)
                cells = {
                    f"{g.key} | {level.label}": spot.write(page.board, p, g, level)
                    for g in spot.ask.groups
                    for level in spot.item.levels
                }
                source = spot.source() if i == 0 else None
                page.add(
                    Row(text, cells, deep + (not lone), "value", spot.text, source)
                )
    found = dict.fromkeys(one.label for i in page.items for one in i.levels)
    return [(x, x) for x in found]


# ---- notes


def _notes(
    ask: Ask,
    board: Board,
    look: Look,
    parts: list[Part],
    items: Sequence[Item],
    notes: Sequence[str],
) -> None:
    names: dict[str, set[str]] = {item.name: set() for item in items}
    rows = {item.name: np.zeros(ask.data.count, bool) for item in items}
    for spot in (s for part in parts for s in part.spots):
        found = {s.name for p in spot.patterns(look) for s in p.slots}
        names[spot.item.name] |= found
        for own in spot.of_group.values():
            rows[spot.item.name][own] = True
    if any(
        "percent" in n or n == "N"
        for item in items if item.kind != "numbers"
        for n in names[item.name]
    ):  # fmt: skip
        named = [one.hits[-1] for item in items for one in item.levels]
        who = (
            "a row" if any(named) else "a non-missing value"
        )  # an empty value has its own line
        text = {
            "known": f"Percentages are based on subjects with {who} at that visit.",
            "group": "Percentages are based on all subjects in the group.",
            "row": "Percentages are based on all subjects in the row.",
        }
        base = ask.options["percent_of"]
        shares = [item for item in items if item.kind != "numbers"]
        if base != "known" or not all(known_line(ask, i.name) for i in shares):
            board.note(text[base])
    for note in notes:
        board.note(note)
    for item in items:
        used = sorted(names[item.name])
        if item.kind == "numbers":
            x = ask.once(("floats", item.name), partial(ask.data.floats, item.name))
            ask.check_numbers(board, item.name, item.label)
            _note_numbers(board, used, x, rows[item.name], item.label, ask.confidence)
        elif any(n.startswith("percent ci") for n in used):
            board.note_percent_ci(ask.confidence)
        if item.kind == "categories":
            seen = rows[item.name]
            if said := not_shown(ask, item.name, item.levels, seen, item.label):
                board.note(said)
    board.note_no_value(text for row in board.rows for text in row.cells.values())
