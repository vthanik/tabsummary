"""``ts.counts``: how many had an event, a medicine, a reason."""

from __future__ import annotations

import re
import warnings
from collections.abc import Callable, Mapping, Sequence
from copy import copy
from dataclasses import dataclass, field, replace
from functools import partial
from itertools import groupby
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from ._ask import (
    Ask,
    Block,
    ask,
    asks_for_missing,
    block_levels,
    check_flags,
    check_rows_above,
    columns_of,
    condition,
    levels_inside,
    listed,
    missing_line,
    named,
    note_empty,
    one_table,
    said_as,
    unit_of,
)  # fmt: skip
from ._board import Board, Column, Row, RowsBehind, columns_for
from ._compare import Source
from ._data import Codes, Data, Mask, text_of
from ._errors import InputError, nearest, one_of, warn
from ._groups import Group, Level, levels_of, many, natural, not_shown
from ._names import with_missing
from ._order import (
    check_sort,
    frequent,
    least_of,
    note_least,
    others_of,
    single_groups,
    weight,
    words_of,
)
from ._rates import RATES, WORDS, Exposure, exposure, rate_words, years_of
from ._result import Result
from ._steps import Look
from ._summary import add_up, no_same_whole, only_counts, share_of
from ._words import CUMULATIVE, Pattern, read_all

if TYPE_CHECKING:
    from ._subject_data import SubjectData

BASES = ("group", "any event", "row")
TOP = {
    "any": "one or more",
    "overall": "one or more, once above all blocks",
    "events": "number of events",
    "none": "nobody",
    "n": "the number of subjects, without a percent",
}
ONE_NUMBER = ("events", "n", "distinct")
"""Lines at the top with a number only: no percent, no levels below, no comparison."""


def counts(
    data: IntoDataFrame,
    columns: str | Sequence[str] | Mapping[str, str] | None = None,
    *,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    out_of: IntoDataFrame | SubjectData | None = None,
    flags: Mapping[str, Mapping[str, Any]] | None = None,
    where: Mapping[str, Any] | None = None,
    within: str | Sequence[str] | Mapping[str, str] | None = None,
    highest: str | None = None,
    lowest: str | None = None,
    top_rows: Mapping[str, Any] | None = None,
    sort: str | Sequence[str] | Mapping[str, str | Sequence[str]] | None = None,
    ascending: bool
    | Sequence[bool]
    | Mapping[str, bool | Sequence[bool]]
    | None = None,
    at_least: int | str | None = None,
    others: str | None = None,
    keep: Callable[[Any], Any] | None = None,
    percent_of: str | Sequence[str] = "group",
    at_risk: Mapping[str, Mapping[str, Any]] | None = None,
    time_at_risk: str | None = None,
    until: str | None = None,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    per: float = 100,
    unit: str | None = None,
    levels: Mapping[str, Any] | None = None,
    pool: Mapping[str, Sequence[str]] | None = None,
    total: bool | str | Mapping[str, str] = False,
    missing: bool | str | Sequence[str] = "Missing",
    missing_first: bool = False,
    across: Literal["stats", "levels"] | Sequence[str] | None = None,
    place: Literal["beside", "below"] = "beside",
    labels: Mapping[str, str] | None = None,
    confidence: float = 0.95,
) -> Result:
    """Count subjects with an event, such as an adverse event or a medication.

    Use it for data with several rows for each subject. A subject with the same event
    three times is counted once in its row, and the percentages refer to all subjects of
    the group.

    Args:
        data: Data frame with one row for each event, such as an adverse event, a
            medication or a laboratory result. A subject can have many rows.
        columns: Columns that define the rows of the table, from the broadest to the
            most detailed. You can leave it out if you use ``flags``.
            - A dictionary with one column, for example ``{"AEDECOD": "Adverse
              event"}``: one row for each term. The value is the heading.
            - A dictionary with two columns, for example ``{"AEBODSYS": "Class",
              "AEDECOD": "Adverse event"}``: the terms are nested in their class.
            - A list of columns, for example ``["AEBODSYS", "AEDECOD"]``. The heading is
              the label of the column, or its name.
        by: Column that defines the groups, for example the treatment. It is a column of
            the subjects in ``out_of``, not of the events. A list of two columns gives
            two levels of headings. Default: one column with all subjects.
        id: Column that identifies the subject, in both data frames, for example
            ``id="USUBJID"``.
        out_of: Data frame with all subjects, also those without an event. N, the groups
            and the percentages are based on it.
        flags: Rows that count the subjects with an event that meets a condition, for
            example ``flags={"Serious": {"AESER": "Y"}}``. The key is the label of the
            row. An empty condition, ``{"Any": {}}``, counts any event. If you name
            several columns, the same event must meet all conditions.
        where: Selects events, for example ``where={"TRTEMFL": "Y"}``. N and the
            denominator do not change. Default: all events.
        within: Column that splits the table into blocks, one below the other. For a
            column of the subjects, the denominator is the subjects of the block. For a
            column of the events, it is all subjects of the group. A dictionary,
            ``{"AESEV": "Severity"}``, also names the column above the rows.
        highest: Counts each subject once, at the highest value of this column, for
            example the worst severity, with ``highest="AESEV"``. For text, set the
            order in ``levels``, from the lowest to the highest, and name all values.
            The highest of all values counts, also if ``levels`` does not show it.
        lowest: Same as ``highest``, but at the lowest value. You can use only one of
            the two.
        top_rows: Rows above the list. The key is the label, for example ``{"Any adverse
            event": "any", "Number of events": "events"}``. The value is one of:
            - ``"any"``: subjects with at least one event, in each block of ``within``.
            - ``"overall"``: the same once, above all blocks.
            - ``"events"``: number of events.
            - ``"none"``: subjects without an event.
            - ``"n"``: number of subjects with a row in the data, without a percent.
            - A dictionary with a column and ``"distinct"``, for example ``{"SITEID":
              "distinct"}``: number of distinct values of this column.
        sort: Order of the rows. Default: ``"subjects"``, most subjects first, over all
            groups.
            - ``"events"``: most events first.
            - ``"alphabet"``: alphabetical.
            - ``"effect"``: the largest difference or ratio of the first comparison
              first. Requires ``.compare()``.
            - The name of one of your groups, for example ``"High Dose"``: most subjects
              in this group first.
            - The name of a numeric column of your data: the smallest value first.
            - A list of these, for example ``["High Dose", "events"]``: the second rule
              breaks ties of the first.
            - A dictionary with a rule for each column, for example ``{"AEBODSYS":
              "alphabet"}``. It can also name the column of ``within``, to sort the
              blocks.
        ascending: Direction of ``sort``. ``True``: smallest number first, or A to Z.
            ``False``: largest number first, or Z to A. Default: the direction that
            ``sort`` describes for each rule.
            - With a list in ``sort``, a list with one value for each rule, for example
              ``[False, True]``.
            - With a dictionary in ``sort``, a dictionary with the same columns, for
              example ``{"AEBODSYS": False}``.
        at_least: Shows only rows that reach this frequency in at least one group: a
            percent, ``at_least="5%"``, or a number of subjects, ``at_least=10``. The
            rule is for the last column, the terms: a class is shown if one of its terms
            is. A note states the limit.
        others: Label of a row that combines the rows excluded by ``at_least`` or
            ``keep``, for example ``others="Other"``. A subject with two of them is
            counted once.
        keep: Function that decides which rows are shown, for example ``keep=lambda row:
            row.n["Placebo"] > 0``. A row has ``label``, and ``n``, ``percent`` and
            ``events`` for each group.
        percent_of: Denominator of the percentages.
            - ``"group"``: all subjects of the group, also those without an event.
            - ``"any event"``: the subjects of the group with at least one event.
            - ``"row"``: all subjects of the row, so that the groups of a row add up to
              100%.
            - The name of one of your columns, for example ``"PARAM"``: the subjects of
              the group with the same value in this column.
            - A list of columns, for example ``["PARAM", "AVISIT"]``: the subjects of
              the group with a row for the same laboratory test at the same visit.
        at_risk: For events that only some subjects can have: the name of the row, then
            the condition for the subjects who can have it, for example
            ``at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}}``. This row and the
            rows below it then count only the men, in both numbers of ``n/N``. If
            another subject has the event, a warning says so. Not the same as
            ``time_at_risk``.
        time_at_risk: Column of the subjects with the time under observation, the
            denominator of a rate, for example ``time_at_risk="TRTDURD"``. Also set
            ``time_unit``, and ask for a rate, for example with ``.stats("event rate
            (ci)")``. If a subject has several rows in ``out_of``, one for each period
            or interval, the times of the same group and block are added up.
        until: Column of the events with the day of the event, counted from the start of
            the observation. With it, ``.stats("rate (ci)")`` gives subjects with an
            event, divided by the time to the first event. Without it, the full time
            counts, also after the event.
        time_unit: Unit of ``time_at_risk`` and ``until``: ``"days"``, ``"weeks"``,
            ``"months"`` or ``"years"``.
        per: Number of years that a rate refers to. For example, ``per=100`` gives
            events per 100 years.
        unit: What one row of ``data`` is, if you want to count rows and not subjects,
            for example ``unit="doses"``. n and the percentages then refer to the doses,
            and N in the heading stays the number of subjects. The word is used in the
            notes.
        levels: Order and names of the values of a column, for the rows, the groups and
            the blocks. A value that you list is always shown, with 0 if nobody has it.
            A value that you do not list is excluded, and a note counts it.
            - A list sets the order, for example ``{"AESEV": ["MILD", "MODERATE",
              "SEVERE"]}``.
            - A dictionary also renames, for example ``{"AESEV": {"Mild": "MILD",
              "Severe": "SEVERE"}}``. The new name comes first, then the value in the
              data.
            - A list on the right combines values, for example ``{"AEDECOD": {"Itching":
              ["Pruritus", "Pruritus generalised"]}}``.
            - A dictionary in the dictionary holds the values below one row or in one
              block, for example ``{"DCSREAS": {"Adverse event": {"Related":
              "RELATED"}}}``.
        pool: Adds a column that combines groups, for example ``pool={"Any dose": ["Low
            Dose", "High Dose"]}``. The original groups stay in the table. To replace
            them, use ``levels``.
        total: Adds a column with all subjects at the right. ``True`` labels it "Total";
            a string is your own heading. With ``across="levels"``, a dictionary adds a
            column with the number of subjects that are 100% in the row, for example
            ``{"first column": "N"}``. ``"last column"`` puts it at the right.
        missing: Label of the row that counts events with an empty cell in ``columns``.
            The row appears only if there are empty cells. ``False``: no such row; a
            note then counts them. A list names the columns that get the row, for
            example ``missing=["DCSREAS"]``.
        missing_first: ``True`` puts the row for missing values at the top. Default:
            at the bottom, whatever ``sort`` and ``ascending`` say.
        across: Places statistics or categories in columns of their own below each
            group. Default: everything is in rows.
            - ``"stats"``: one column for each statistic, such as subjects and events.
            - ``"levels"``: one column for each value of the last of the ``columns``,
              such as the severities.
            - ``["levels", "stats"]``: both, the statistics below each value.
        place: Position of the groups if ``across`` shows the values as columns:
            ``"beside"`` each other, or ``"below"`` each other as rows, with N behind
            the name of the group.
        labels: Labels for your columns, for example ``labels={"AEDECOD": "Adverse
            event"}``. Not needed if the data frame has its labels in
            ``data.attrs["labels"]``.
        confidence: Confidence level of the intervals, between 0 and 1. For example,
            ``confidence=0.90`` gives 90% intervals. It has an effect only if the table
            shows an interval, for example with ``.stats("n (%) (ci)")``.

    Returns:
        A `Result`, the table. ``.stats()`` and ``.precision()`` change its cells, and
        ``.compare()`` and ``.p_values()`` compare the groups.

    Raises:
        InputError: A column, a group or a value does not exist, the number of all
            subjects is not known because ``out_of`` is missing, or two parameters do
            not fit together.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"id": [1, 2, 3, 4], "arm": ["A", "A", "B", "B"]})
        >>> effects = pd.DataFrame(
        ...     {"id": [1, 1, 3], "effect": ["Headache", "Headache", "Nausea"]}
        ... )
        >>> table = ts.counts(effects, "effect", id="id", by="arm", out_of=people)
        >>> table.cell("Headache", "A")
        '1 (50.0)'
    """
    totals = total if isinstance(total, Mapping) else {}
    total = False if isinstance(total, Mapping) else total
    table, people = one_table(
        data, id=id, by=by, out_of=out_of, where=where, levels=levels, pool=pool,
        total=total, labels=labels,
    )  # fmt: skip
    if out_of is None and id is not None and people.twice:
        raise InputError(
            "out_of=: give the table with all subjects. The data have several rows for "
            "a subject, and nobody without an event is in them, so 100% is not known."
        )
    question = ask(
        "counts", table, people, id=id, within=within, levels=levels,
        confidence=confidence, columns=columns, flags=flags, highest=highest,
        lowest=lowest, top_rows=top_rows, sort=sort, ascending=ascending,
        missing_first=missing_first, at_least=at_least, others=others,
        percent_of=percent_of, at_risk=at_risk, missing=missing, across=across,
        keep=keep, time_at_risk=time_at_risk, until=until, time_unit=time_unit, per=per,
        unit=unit, place=place, totals=totals,
    )  # fmt: skip
    return Result(make, question, Look())


# ---- the lines


@dataclass
class Line:
    """One row before it is written: which rows of the data it counts."""

    label: str
    column: str | None
    level: str | None
    depth: int
    kind: str
    rows: Mask
    """Rows of the data, of all groups."""
    n: dict[str, int]
    events: dict[str, int]
    keys: tuple[str, ...] = ()
    """The levels above and its own, the outermost first."""
    inside: Mask | None = None
    """The rows of the line above."""
    risk: tuple[Mapping[str, Any], ...] = ()
    """Who can have it: the conditions of the lines above it and its own."""
    bases: Mapping[str, Mask] = field(default_factory=dict)
    """The columns of the lines above it, each with the rows of its line."""
    top: bool = False
    others: bool = False
    """Is it the line of ``others=``?"""
    joins: Callable[[str], bool] | None = None
    """The line of ``others=``: does it hold this level?"""
    above: Mask | None = None
    """For cumulative numbers: its rows and those of the lines above it. Only where a
    subject is in one line."""


class Counter:
    """Counts of one block, for all groups at once."""

    def __init__(self, ask: Ask, block: Block) -> None:
        self.ask, self.block = ask, block
        pairs = zip(ask.groups, ask.rows.groups, strict=True)
        self.groups = {g.key: rows & block.mask for g, rows in pairs}
        self.subject = ask.rows.subject
        self.size = ask.people.count
        self.unit = unit_of(ask)
        self.people = {g.key: g.members for g in block.people.groups}
        self.single = single_groups(ask)

    def of(self, rows: Mask) -> tuple[dict[str, int], dict[str, int]]:
        """Subjects and events."""
        n, events = {}, {}
        for key, mask in self.groups.items():
            found = self.subject[mask & rows]
            events[key] = len(found)
            n[key] = len(np.unique(found)) if self.unit is None else len(found)
        return n, events

    def size_of(self, rows: Mask) -> int:
        """The subjects in these rows, or with ``unit=`` the rows."""
        if self.unit is None:
            return self.ask.rows.subjects(rows)
        return int((rows & (self.subject >= 0)).sum())

    def everybody(self, key: str, who: Mask | None = None) -> int:
        """The subjects of a group in this block, or with ``unit=`` all their rows.

        A block of the data, such as one test, does not make it smaller.
        """
        people = self.people[key] if who is None else self.people[key] & who
        if self.unit is None:
            return int(people.sum())
        place = [g.key for g in self.ask.groups].index(key)
        of_people = np.append(people, False)[self.subject]
        return self.size_of(self.ask.rows.groups[place] & of_people)

    def by_code(self, codes: Codes, size: int) -> tuple[dict[str, Any], dict[str, Any]]:
        """The same for each code at once: fast for many terms."""
        n, events = {}, {}
        for key, mask in self.groups.items():
            rows = mask & (codes >= 0)
            code, who = codes[rows], self.subject[rows]
            events[key] = np.bincount(code, minlength=size)
            if self.unit is not None:
                n[key] = events[key]
                continue
            pairs = np.unique(code.astype(np.int64) * self.size + who)
            n[key] = np.bincount(pairs // max(self.size, 1), minlength=size)
        return n, events


def make(ask: Ask, look: Look) -> Board:
    board = ask.board(look)
    options = ask.options
    columns = columns_of(ask, options["columns"])
    flags = _flat(check_flags(options["flags"]))
    if not columns and not flags and not options["top_rows"]:
        raise InputError(
            "Name at least one column, or a row with flags= or top_rows=."
        )
    sides = _sides(ask)
    extreme = _extreme(ask, columns)
    if extreme is not None and not extreme.shown and not flags:
        word = "highest" if options["highest"] is not None else "lowest"
        names = [*columns, extreme.column]
        raise InputError(
            f"{word}=: {extreme.column} is not one of the columns of the table, so "
            f"{word}= changes nothing. Make it the last one: {names}."
        )
    path = [c for c in columns if extreme is None or c != extreme.column]
    _check_words(ask, path, flags)
    counts = {g.key: g.count for g in ask.groups}
    time: Exposure | None = ask.once("time", partial(exposure, ask))
    last = path[-1] if path else None
    patterns = look.patterns("categories", last, _all(ask), True) or ()
    inner = None
    stats = [(p.label(ask.confidence), p.label(ask.confidence)) for p in patterns]
    sums = _sums(ask, sides)
    if "levels" in sides:
        inner = [(x.label, x.label) for x in _levels_beside(ask, path, extreme)]
        if both := {*sums.values()} & {x for x, _ in inner}:
            raise InputError(
                f"total=: {min(both)!r} is a level of the last column too. Write "
                "another name for the column with the number of subjects."
            )
        for place, name in sums.items():
            inner.insert(0 if place == "first column" else len(inner), (name, name))
    elif sides:
        inner = stats
    board.columns = columns_for(ask.groups, counts, inner)
    for c in board.columns:
        if inner and c.label in sums.values():
            c.role = "n"
    if len(sides) == 2:
        board.columns = [
            replace(
                c, key=f"{c.key} | {key}", label=text, spanners=(*c.spanners, c.label)
            )
            for c in board.columns
            for key, text in stats
        ]
    rows = [*columns][:-1] if "levels" in sides else [*columns]
    board.stub = "\n".join("  " * i + columns[c] for i, c in enumerate(rows))
    board.heads = [columns[c] for c in rows]
    if "stats" not in sides:
        said = [board.stub, *(options["top_rows"] or ())]
        said += [name for names in flags for name in names]
        text = _what_cells_show(ask, look, [*columns], bool(flags))
        if text and not any(text in one for one in said):
            _show_cells(ask, board, text)  # "Preferred term, n (%)" says it already
    if _is_below(ask):
        _groups_below(ask, board, columns)
    joined = several = False
    # The depth of the last column, where the levels of highest= stand
    bottom = len(ask.within) + bool(flags) + len(path)
    if ask.within:
        for counter, line in _overall(ask):
            _write(ask, board, look, counter, line, extreme, time, bottom)
    for word in ("sort", "ascending"):
        if extreme is None or not extreme.shown:
            break
        if isinstance(options[word], Mapping) and extreme.column in options[word]:
            raise InputError(
                f"{word}=: the rows of {extreme.column} stand from the lowest to the "
                f"highest value, because highest= or lowest= names it. Leave "
                f"{extreme.column} out of {word}=."
            )
    check_sort(ask, [*ask.within, *path])
    _check_directions(ask, path)
    for block in _blocks_in_order(ask):
        counter = ask.once(("counter", block.text), partial(Counter, ask, block))
        lines = ask.once(
            ("lines", block.text),
            partial(_lines, ask, counter, path, flags, extreme),
        )
        shown = _sorted(ask, board, counter, lines, path)
        _look_above(ask, shown, path)
        joined |= any(line.others for line in shown)
        several = several or (extreme is None and _in_several(ask, shown, path))
        if block.labels and options["at_least"] is not None and (path or flags):
            if all(line.top for line in shown):
                continue  # as a class without a frequent term
        if block.labels and (shown or not lines):
            board.block_heading(block)
        for line in shown:
            _write(ask, board, look, counter, line, extreme, time, bottom)
    terms = columns[path[-1]] if path and (ask.within or len(path) > 1) else None
    _notes(ask, board, columns, patterns, extreme, joined, terms, several)
    if time is not None:
        _note_rates(ask, board, time, patterns, look)
    if not any(r.cells for r in board.rows):
        every = Block((), (), np.ones(ask.data.count, bool), ask.people)
        counter, inside = Counter(ask, every), ask.rows.subject >= 0
        n, events = counter.of(inside)
        line = Line("Any event", "any", None, 0, "any", inside, n, events, top=True)
        _write(ask, board, look, counter, line, extreme, time, bottom)
    return board


def _what_cells_show(ask: Ask, look: Look, columns: Sequence[str], flags: bool) -> str:
    """The text of the cells for the headings, such as "n (%)"."""
    own = ask.data.names
    if any(len(p) > 1 and p[0] in own for _, w, p in look.paths() if w == ".stats()"):
        return ""  # some rows have a cell of their own
    seen = set()
    for column in [*columns, *([None] if flags or not columns else [])]:
        found = look.patterns("categories", column, _all(ask), True)
        if found is None:
            return "n (%)"
        if len(found) != 1:
            return ""  # several rows that have names
        seen.add(found[0].label(ask.confidence))
    return seen.pop() if len(seen) == 1 else ""


def _show_cells(ask: Ask, board: Board, text: str) -> None:
    """Below "N = 86", once for each group, or behind the name of the levels."""
    beside = [c for c in board.columns if c.count is None and c.spanners]
    if not beside:
        board.cell_text = text
    for c in beside:
        c.spanners = (*c.spanners[:-1], f"{c.spanners[-1]}\n{text}")


def _in_several(ask: Ask, lines: Sequence[Line], path: Sequence[str]) -> bool:
    """Is a subject in two of the printed rows of the innermost column?"""
    if ask.people.id is None or unit_of(ask) is not None:
        return False
    inside = np.any([*ask.rows.groups], axis=0) & (ask.rows.subject >= 0)
    own = [line for line in lines if line.column in path and not line.top]
    if not own:
        return False
    last = max(path.index(str(line.column)) for line in own)
    times: dict[tuple[str, ...], Any] = {}
    for line in own:
        if line.column == path[last]:
            above = line.keys[: len(line.keys) - last - 1]
            count = times.setdefault(above, np.zeros(ask.people.count, int))
            count[np.unique(ask.rows.subject[inside & line.rows])] += 1
    return any((count > 1).any() for count in times.values())


def _groups_below(ask: Ask, board: Board, columns: Mapping[str, str]) -> None:
    """With ``place="below"`` the groups are rows, so the levels stand alone above."""
    out: dict[str, Column] = {}
    title = [*columns.values()][-1]
    for c in board.columns:
        key = c.key.removeprefix(f"{ask.groups[0].key} | ")
        if key != c.key:
            text = "".join(f", {x}" for x in c.spanners[-1].split("\n")[2:])
            above = (f"{title}{text}", *c.spanners[len(ask.people.by) :])
            out[key] = replace(c, key=key, spanners=above, group=None)
    board.columns = [*out.values()]


def _overall(ask: Ask) -> list[tuple[Counter, Line]]:
    """The lines of ``"overall"``: everybody who is in one of the blocks."""
    texts = [t for t, w in (ask.options["top_rows"] or {}).items() if w == "overall"]
    blocks = ask.blocks()
    if not texts or not blocks:
        return []
    who = np.any([np.any([g.members for g in b.people.groups], 0) for b in blocks], 0)
    rows = np.any([b.mask for b in blocks], axis=0)
    every = Block((), (), rows, ask.people.only(who))
    counter = ask.once(("counter", "overall"), partial(Counter, ask, every))
    inside = rows & (ask.rows.subject >= 0)
    n, events = counter.of(inside)
    return [
        (counter, Line(text, "any", None, 0, "any", inside, n, events, top=True))
        for text in texts
    ]


def _check_directions(ask: Ask, path: Sequence[str]) -> None:
    """``ascending=`` turns an order that ``sort=`` makes, and no other one."""
    sort, ascending = ask.options["sort"], ask.options["ascending"]
    if not isinstance(ask.options["missing_first"], bool | np.bool_):
        raise InputError("missing_first=: write True or False.")
    for name in ascending if isinstance(ascending, Mapping) else ():
        if isinstance(sort, Mapping) and name in sort:
            continue
        if name in ask.levels or name not in path:
            why = "levels= gives" if name in ask.levels else "the data give"
            raise InputError(
                f"ascending=: {why} the order of {name}. To sort it, name it in sort= "
                f'too: sort={{{name!r}: "alphabet"}}.'
            )


def _blocks_in_order(ask: Ask) -> list[Block]:
    """The blocks as ``sort=`` wants them, if it names a column of ``within=``."""
    sort, blocks = ask.options["sort"], ask.blocks()
    asked = [n for n in ask.within if isinstance(sort, Mapping) and n in sort]
    if not asked:
        return blocks
    whole = Counter(ask, Block((), (), np.ones(ask.data.count, bool), ask.people))
    weights: dict[tuple[str, ...], Any] = {}

    def position(block: Block) -> list[Any]:
        out = []
        for i, name in enumerate(block.names):
            keys = block.labels[: i + 1]
            if keys not in weights:
                same = [b for b in blocks if b.labels[: i + 1] == keys]
                rows = np.any([b.mask for b in same], axis=0)
                line = Line(keys[-1], name, None, 0, "", rows, *whole.of(rows))
                words = words_of(ask, name) if name in asked else []
                weights[keys] = (
                    [weight(ask, line, word, up) for word, up in words],
                    blocks.index(same[0]) if name not in asked else 0,
                    natural(line.label) if name in asked else natural(""),
                )
            out.append(weights[keys])
        return out

    return sorted(blocks, key=position)


def _sides(ask: Ask) -> tuple[str, ...]:
    """What stands in columns of its own: ``("levels", "stats")``."""

    def read() -> tuple[str, ...]:
        said = ask.options["across"]
        if said is None:
            return ()
        if isinstance(said, list | tuple):
            if tuple(said) == ("levels", "stats"):
                return ("levels", "stats")
            raise InputError(
                'across=: a list is for both, across=["levels", "stats"]: the '
                f"statistics stand below each level. Not {said!r}."
            )
        return (one_of(said, ("stats", "levels"), "across"),)

    out: tuple[str, ...] = ask.once("across", read)
    return out


def _sums(ask: Ask, sides: tuple[str, ...]) -> dict[str, str]:
    """Where the column with the number of subjects stands, and its name."""
    said = ask.options.get("totals") or {}
    if not said:
        return {}
    if not {*said} <= {"first column", "last column"} or not all(
        isinstance(x, str) and x for x in said.values()
    ):
        raise InputError(
            'total=: write True, a heading, or {"first column": "N"} for a column with '
            'the number of subjects. The other place is "last column".'
        )
    if sides != ("levels",):
        raise InputError(
            f"total={said!r}: this column stands beside the levels of the last column. "
            'Write across="levels". Without it, top_rows={"N": "n"} is a row with this '
            "number."
        )
    return dict(said)


def _is_below(ask: Ask) -> bool:
    """Are the groups rows? Figures ask for counts without this option."""
    place = ask.options.get("place", "beside")
    return one_of(place, ("beside", "below"), "place") == "below"


def _all(ask: Ask) -> RowsBehind:
    return RowsBehind(ask.data, np.ones(ask.data.count, bool))


def _flat(
    flags: Mapping[str, Any], above: tuple[str, ...] = ()
) -> dict[tuple[str, ...], dict[str, Any]]:
    """The rows of ``flags=`` with the names above them, and their own conditions.

    A dictionary in a condition is a row below: ``{"Serious": {"serious": "Y", "Fatal":
    {"died": "Y"}}}``.
    """
    out = {}
    for text, rules in flags.items():
        keys = (*above, str(text))
        out[keys] = {k: v for k, v in rules.items() if not isinstance(v, Mapping)}
        below = {k: v for k, v in rules.items() if isinstance(v, Mapping)}
        out |= _flat(below, keys)
    return out


def _check_words(
    ask: Ask, path: list[str], flags: Mapping[tuple[str, ...], Any]
) -> None:
    options = ask.options
    missing_line(ask)
    if _is_below(ask) and "levels" not in _sides(ask):
        raise InputError(
            'place="below" puts the groups in rows, and something must stand in the '
            'columns: across="levels", or across=["levels", "stats"].'
        )
    _check_unit(ask)
    check_rows_above(
        ask,
        [*(keys[-1] for keys in flags)]
        + [x.label for name in path for x in _path_levels(ask, name)],
    )
    _check_lists_below(ask, path)
    if path and any(len(keys) > 1 for keys in flags):
        deep = next(keys for keys in flags if len(keys) > 1)
        raise InputError(
            f"flags=: {deep[-1]!r} stands below another one, {deep[-2]!r}, and "
            f"{path[0]!r} should too. Leave out one of them: make a table for each and "
            "join them with ts.combine()."
        )
    if not isinstance(options["top_rows"] or {}, Mapping):
        raise InputError('top_rows=: write {"Any event": "any", "Events": "events"}.')
    for what in (options["top_rows"] or {}).values():
        if isinstance(what, Mapping):
            what = _check_distinct(ask, what)
        elif what == "distinct":
            raise InputError(
                "top_rows=: say which column has the distinct values: "
                '{"Countries": {"country": "distinct"}}.'
            )
        else:
            one_of(what, TOP, "top_rows")
        if "levels" in _sides(ask) and what not in ("any", "overall"):
            raise InputError(
                f"top_rows=: {what!r} is one number for a group, and with "
                'across="levels" each group has a column for each level. Only "any" '
                'works there. Leave out the row, or across="levels".'
            )
    options["percent_of"] = _read_base(options["percent_of"])
    if options["percent_of"] not in BASES:
        for name in _base_columns(options["percent_of"]):
            _check_base(ask, path, name)
    ask.once("risk", partial(_risks, ask, path, flags))


def _check_lists_below(ask: Ask, path: list[str]) -> None:
    """``{"REASON": {"Discontinued": ["Death"]}}`` joins values, and names no row."""
    for i, name in enumerate(path):
        said = ask.levels.get(name)
        if not i or name in ask.below or not isinstance(said, Mapping):
            continue
        above = {x.label for one in path[:i] for x in _path_levels(ask, one)}
        for text, values in said.items():
            if text in above and isinstance(values, list | tuple):
                own = ", ".join(f"{str(v)!r}: {v!r}" for v in values)
                raise InputError(
                    f"levels=: {text!r} is a row above {name}. For the levels below "
                    f"it write a dictionary: {{{name!r}: {{{text!r}: {{{own}}}}}}}. A "
                    "list joins its values in one row."
                )


def _check_unit(ask: Ask) -> None:
    """What counts each subject once has no meaning if rows are counted."""
    unit, said = unit_of(ask), ask.options
    if unit is None:
        return
    for word in ("highest", "lowest", "time_at_risk"):
        if said[word] is not None:
            raise InputError(
                f"unit={unit!r} counts rows of the data, and {word}= is about "
                "subjects. Leave one of them out."
            )
    if "none" in [w for w in (said["top_rows"] or {}).values() if isinstance(w, str)]:
        raise InputError(
            f'top_rows=: "none" counts subjects, and unit={unit!r} counts rows of the '
            "data. Leave one of them out."
        )


def _check_distinct(ask: Ask, what: Mapping[str, Any]) -> str:
    """``{"SITEID": "distinct"}``: a column of the data or of the subjects."""
    if len(what) != 1:
        raise InputError(
            "top_rows=: a row counts the distinct values of one column: "
            '{"Countries": {"country": "distinct"}}.'
        )
    ((name, word),) = what.items()
    if name not in ask.people.table.names:
        ask.data.need(name, "top_rows=")
    if word != "distinct":
        raise InputError(f"top_rows=: behind a column stands 'distinct', not {word!r}.")
    return "distinct"


def _distinct(ask: Ask, counter: Counter, label: str, name: str, inside: Mask) -> Line:
    """Count the different values of a column.

    In the counted rows of the data, or in the table of the subjects if only that one
    has the column.
    """
    if name in ask.data.names:
        codes = ask.data.codes(name)[0]
        rows = inside & (codes >= 0)
        found = {k: codes[mask & rows] for k, mask in counter.groups.items()}
    else:
        people = ask.people
        codes, rows = people.table.codes(name)[0], inside
        found = {
            k: codes[mask[people.subject] & (codes >= 0)]
            for k, mask in counter.people.items()
        }
    values = {k: len(np.unique(own)) for k, own in found.items()}
    n = counter.of(rows)[0]
    return Line(label, name, None, 0, "distinct", rows, n, values, top=True)


def _read_base(base: Any) -> Any:
    """One column in a list is that column. Several are kept together."""
    if not isinstance(base, list | tuple):
        return base
    if not base:
        raise InputError("percent_of=: name at least one column.")
    if len(base) == 1:
        return base[0]
    for name in base:
        if name in BASES:
            raise InputError(
                f"percent_of=: {name!r} stands alone. A list holds only columns: "
                'percent_of=["test", "visit"].'
            )
    return tuple(dict.fromkeys(base))


def _base_columns(base: Any) -> tuple[str, ...]:
    return base if isinstance(base, tuple) else (base,)


def _joined_base(ask: Ask, names: tuple[str, ...]) -> Codes:
    """One number for each combination of these columns, -1 if one is empty."""
    table = np.stack([_base_of_rows(ask, name) for name in names], axis=1)
    out: Codes = np.unique(table, axis=0, return_inverse=True)[1].reshape(-1)
    return np.where((table < 0).any(axis=1), -1, out)


def _check_base(ask: Ask, path: list[str], base: Any) -> None:
    """100% is everybody with the same test: then a line needs one test, not two."""
    known = [*BASES, *ask.data.names, *ask.people.table.names]
    if base not in known:
        raise InputError(
            f"percent_of=: {base!r} is not known. Write 'group', 'any event', "
            "'row', or a column of the data. " + nearest(base, known)
        )
    if base in path or base in ask.within:
        return
    mine = _base_of_rows(ask, base)
    lines, names = ask.data.codes(path[-1]) if path else (np.zeros_like(mine), [""])
    ok = (ask.rows.subject >= 0) & (lines >= 0)
    pairs = np.unique(np.stack([lines[ok], mine[ok]]), axis=1)[0]
    twice = pairs[1:][pairs[1:] == pairs[:-1]]
    if len(twice):
        what = f"{text_of(names[twice[0]])!r} has" if path else "The rows have"
        raise InputError(
            f"percent_of=: {what} more than one {base}, so 100% is not clear. Write "
            f"within={base!r}, or make {base} the first of the columns."
        )


def _base_of_rows(ask: Ask, base: str) -> Codes:
    """What each row has in this column, from its subject if the subjects have it."""
    if not ask.of_subject(base):
        return _by_level(ask, base, ask.data)
    out: Codes = np.append(_base_of_people(ask, base), -1)[ask.rows.subject]
    return out


def _base_of_people(ask: Ask, base: str) -> Codes:
    out: Codes = np.full(ask.people.count, -1)
    out[ask.people.subject] = _by_level(ask, base, _subjects(ask))
    return out


def _subjects(ask: Ask) -> Data:
    """The table of the subjects. A value that only the events have is no mistake."""

    def table() -> Data:
        out = copy(ask.people.table)
        out.other = None if ask.same_table else ask.data
        return out

    found: Data = ask.once("subjects", table)
    return found


def _by_level(ask: Ask, name: str, table: Data) -> Codes:
    """A number for each value, and one for all values of a level of ``levels=``."""

    def codes() -> Codes:
        out: Codes = table.codes(name)[0].copy()
        levels = levels_of(table, name, ask.levels) if name in ask.levels else []
        if levels and np.sum([one.mask for one in levels], axis=0).max(initial=0) > 1:
            return out  # a row has several levels, such as "Grade 3" and "Any grade"
        start = out.max(initial=-1) + 1
        for i, one in enumerate(levels):
            out[one.mask & (out >= 0)] = start + i
        return out

    found: Codes = ask.once(("codes by level", name, table is ask.data), codes)
    return found


# ---- the highest level


@dataclass(frozen=True)
class Extreme:
    """``highest=`` or ``lowest=``."""

    column: str
    levels: list[Level]
    rank: Codes
    """For each row; -1 without a value. The larger one counts."""
    shown: bool
    """Is it one of the columns of the table?"""


def _extreme(ask: Ask, columns: Mapping[str, str]) -> Extreme | None:
    high, low = ask.options["highest"], ask.options["lowest"]
    if high is None and low is None:
        return None
    if high is not None and low is not None:
        raise InputError("Write highest= or lowest=, not both.")
    word, name = ("highest=", high) if high is not None else ("lowest=", low)
    ask.data.need(name, word)
    shown = name in columns
    if shown and [*columns][-1] != name:
        raise InputError(f"{word}: {name} must be the last of the columns.")
    codes, values = ask.data.codes(name)
    order = _ranked(ask, name, word, values, shown)
    if left := [v for v in values if v not in order]:
        _check_order_known(ask, name, word, order, left)
        order = [*order, *left]
    position = {v: i for i, v in enumerate(order)}
    ranks = np.array([position.get(v, -1) for v in values] + [-1])
    if low is not None:
        ranks = np.where(ranks >= 0, len(order) - ranks, -1)
    levels = _path_levels(ask, name) if shown else []
    return Extreme(name, levels, ranks[codes], shown)


def _check_order_known(
    ask: Ask, name: str, word: str, order: list[Any], left: list[Any]
) -> None:
    """Stop if a text that ``levels=`` does not name could be the highest one.

    Somebody with a mild and an "other" event is not mild at the highest: nobody knows.
    """
    codes, values = ask.data.codes(name)
    subject = np.where(np.any(ask.rows.groups, axis=0), ask.rows.subject, -1)

    def who(some: list[Any]) -> set[int]:
        hit = np.array([v in some for v in values] + [False])[codes]
        return {*subject[hit & (subject >= 0)].tolist()}

    both = who(left) & who(order)
    if not both:
        return
    names = [text_of(v) for v in left]
    rules = [f"!={text}" for text in names]
    rule = rules[0] if len(rules) == 1 else rules[:5]
    kind = word.rstrip("=")
    raise InputError(
        f"{word}: {name} also holds {', '.join(map(repr, names[:5]))}. levels= does "
        f"not say where in the order, so the {kind} value of "
        f"{many(len(both), 'subject')} is not known. Name all values in "
        "levels=, the lowest first. To leave these "
        f"rows out, write where={{{name!r}: {rule!r}}}."
    )


def _ranked(
    ask: Ask, name: str, word: str, values: list[Any], shown: bool
) -> list[Any]:
    """The values from the lowest to the highest.

    Values that ``levels=`` does not name are in it too, if the data know their place.
    The highest of all values counts: grade 4 is not grade 2 because 4 is not shown.
    """
    both = False  # below and above 0: is -3 or 2 the worst grade?
    if all(isinstance(v, int | float) for v in values):
        both = shown and any(v < 0 for v in values) and any(v > 0 for v in values)
        if both and name not in ask.levels:
            raise InputError(
                f"{word}: {name} has values below and above 0, so it is not clear "
                "which one is the highest. Write the order from the lowest to the "
                f'highest: levels={{{name!r}: {{"Up to 30": "<=30", "Above 30": '
                '">30"}}.'
            )
        if not both:
            return sorted(values)
    data = ask.data
    if name in ask.levels:
        said = ask.levels[name]
        rules = [*(said.values() if isinstance(said, Mapping) else said)]
        hits = [one.hits[:-1] for one in levels_of(data, name, ask.levels)]
        out = [values[i] for i in _by_class(hits)]
        # A class that holds another one, such as "Any", says nothing about the order
        narrow = [
            str(rule).strip()[:1]
            for rule, own in zip(rules, hits, strict=True)
            if not any(x.any() and (x <= own).all() and (x < own).any() for x in hits)
        ]
        if both and narrow and (narrow[0], narrow[-1]) == (">", "<"):
            raise InputError(
                f"{word}: levels= starts with the highest values of {name}. Write "
                "them from the lowest to the highest."
            )
        ranges = both and all(str(x).strip().startswith((">", "<")) for x in rules)
        if (ranges or not both) and all(_number(v) is not None for v in out):
            out += [v for v in values if v not in out and _number(v) is not None]
            out.sort(key=lambda v: _number(v) or 0.0)
        elif len(out) < len(values) and _has_order(data, name):
            all_of = _in_order_of(data, name, values)
            if [v for v in all_of if v in out] == out:
                return all_of
        return out
    ordered = _has_order(data, name)
    numbers = all(_number(v) is not None for v in values)
    if not ordered and not numbers:
        listed = [repr(text_of(v)) for v in sorted(values, key=natural)]
        more = ", ..." if len(listed) > 12 else ""
        raise InputError(
            f"{word}: the order of {name} is not known, because it is text. It holds "
            f"{', '.join(listed[:12])}{more}. Write all of them in "
            f"levels={{{name!r}: [...]}}, the lowest first."
        )
    return _in_order_of(data, name, values)


def _has_order(data: Data, name: str) -> bool:
    """Do the data say which text is the higher one?"""
    return (
        data.declared(name) is not None or data.partner(name, strict=True) is not None
    )


def _in_order_of(data: Data, name: str, values: list[Any]) -> list[Any]:
    levels = levels_of(data, name)
    return [
        v for one in levels for v, hit in zip(values, one.hits, strict=False) if hit
    ]


def _by_class(hits: list[Mask]) -> list[int]:
    """The places of the values, class after class.

    A value that is in several classes belongs to the narrowest: 3 to "Grade 3" and not
    to "Any grade".
    """
    if not hits:
        return []
    size = np.array([own.sum() for own in hits])
    table = np.array(hits)
    of = np.where(table, size[:, None], table.shape[1] + 1).argmin(axis=0)
    return [
        int(i) for k in range(len(hits)) for i in np.flatnonzero(table[k] & (of == k))
    ]


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _chosen(extreme: Extreme, key: Codes, subject: Codes, size: int) -> Mask:
    """Rows at the highest level of their subject, for each line."""
    ok = (key >= 0) & (subject >= 0)
    out = np.zeros(len(key), bool)
    if not ok.any():
        return out
    pair = key[ok].astype(np.int64) * max(size, 1) + subject[ok]
    _, where = np.unique(pair, return_inverse=True)
    top = np.full(where.max() + 1, -1)
    np.maximum.at(top, where, extreme.rank[ok])
    out[ok] = extreme.rank[ok] == top[where]
    return out


def _levels_beside(ask: Ask, path: list[str], extreme: Extreme | None) -> list[Level]:
    if extreme is not None and extreme.shown:
        return extreme.levels
    if len(path) < 2:
        raise InputError(
            'across="levels" puts the levels of the last column beside each other, '
            "so it needs one more column for the rows."
        )
    return _path_levels(ask, path[-1])


# ---- all lines of a block


def _lines(
    ask: Ask,
    counter: Counter,
    path: list[str],
    flags: Mapping[tuple[str, ...], Mapping[str, Any]],
    extreme: Extreme | None,
) -> list[Line]:
    data, block = ask.data, counter.block
    out: list[Line] = []
    inside = block.mask & (ask.rows.subject >= 0)
    path = path[:-1] if _beside(ask, extreme) else path
    for text, what in (ask.options["top_rows"] or {}).items():
        if isinstance(what, Mapping):
            (name,) = what
            out.append(_distinct(ask, counter, text, name, inside))
            continue
        if what == "overall":
            if ask.within:
                continue  # it stands above the blocks
            what = "any"
        n, events = counter.of(inside)
        if what == "none":
            n = {k: int(counter.people[k].sum()) - v for k, v in n.items()}
        out.append(Line(text, what, None, 0, what, inside, n, events, top=True))
    base = inside
    if extreme is not None and not extreme.shown:
        base = inside & _chosen(
            extreme, np.where(inside, 0, -1), ask.rows.subject, counter.size
        )
    if not flags and not path and extreme is not None and extreme.shown:
        name = extreme.column
        if any(line.kind == "any" for line in out):
            return out  # the levels stand below this row
        text = named(ask.options["columns"], data)[name]
        whole = Line(text, name, None, 0, "level", inside, *counter.of(inside), (text,))
        if "levels" in _sides(ask):
            return [*out, whole]
        for label, rows in _parts(ask, counter, whole, extreme, False):
            found = counter.of(rows)
            out.append(Line(label, name, label, 0, "part", rows, *found, (label,)))
        return out
    if not flags:
        out += _tree(ask, counter, path, inside, (), 0)
        return out
    whole_of: dict[tuple[str, ...], Mask] = {(): base}
    for keys, rules in flags.items():
        text, deep = keys[-1], len(keys) - 1
        inside = whole_of[keys[:-1]]
        rows = whole_of[keys] = inside & data.where(rules, "flags=")
        rows = _with_risk(ask, keys, rows)
        n, events = counter.of(rows)
        risk = _risk(ask, keys)
        line = Line(text, None, text, deep, "flag", rows, n, events, keys, inside, risk)
        out.append(line)
        out += _tree(ask, counter, path, rows, keys, deep + 1)
    return out


def _beside(ask: Ask, extreme: Extreme | None) -> bool:
    """Is the last column of the path shown as columns?"""
    across = "levels" in _sides(ask)
    return across and (extreme is None or not extreme.shown)


def _tree(
    ask: Ask,
    counter: Counter,
    path: list[str],
    rows: Mask,
    above: tuple[str, ...],
    depth: int,
    bases: Mapping[str, Mask] | None = None,
) -> list[Line]:
    """Class, and below it its terms, as one flat list."""
    bases = bases or {}
    if not path:
        return []
    levels, codes, fast = ask.once(
        ("levels", path[0], counter.block.text),
        lambda: _coded(ask, counter.block, path[0]),
    )
    codes = np.where(rows, codes, -1)
    order = [*range(len(levels))]
    inside = levels_inside(ask, path[0], (*counter.block.labels, *above))
    if inside is not None:
        place = {one.label: i for i, one in enumerate(levels)}
        order = [place[text] for text in inside]
        others = [i for i in range(len(levels)) if i not in order]
        added = [i for i in others if _is_added_level(ask, path[0], levels[i])]
        empty = [i for i in added if not (rows & levels[i].mask).any()]
        # Values that belong below another row. The note counts them
        lost = np.zeros(ask.data.count, bool)
        for i in others:
            if i not in added:
                lost |= rows & levels[i].mask
        some = ask.once(("elsewhere", path[0]), lambda: {})
        some[counter.block.text, above] = lost
        if order or np.any(lost):
            order += [i for i in added if i not in empty]
    n, events = counter.by_code(codes, len(levels)) if fast else ({}, {})
    out = []
    named = path[0] in ask.levels
    missing = levels[-1].label if levels and levels[-1].hits[-1] else None
    if not named and missing is not None and len(np.unique(codes[codes >= 0])) == 1:
        if codes.max() == len(levels) - 1:
            return []  # nothing is known below this line, so there is no row
    for i in order:
        one = levels[i]
        own_n = {k: int(v[i]) for k, v in n.items()}
        own_events = {k: int(v[i]) for k, v in events.items()}
        if fast and not named and not any(own_events.values()):
            continue  # before the mask, which looks at every row of the data
        mask = codes == i if fast else rows & one.mask
        if not fast:
            own_n, own_events = counter.of(mask)
        keys = (*above, one.label)
        if one.label in ask.memo["risk"]:
            mask = _with_risk(ask, keys, mask)
            own_n, own_events = counter.of(mask)
        kind = "outer" if len(path) > 1 else "level"
        out.append(
            Line(
                one.label,
                path[0],
                one.label,
                depth,
                kind,
                mask,
                own_n,
                own_events,
                keys,
                rows,
                _risk(ask, keys),
                bases,
            )
        )
        below = {**bases, path[0]: mask}
        out += _tree(ask, counter, path[1:], mask, keys, depth + 1, below)
    return out


def _coded(ask: Ask, block: Block, name: str) -> tuple[list[Level], Codes, bool]:
    """The levels of a column in this block, and the level of each row.

    Also says whether each row has one level only.
    """
    levels = _path_levels(ask, name)
    if name not in ask.below:
        levels = block_levels(ask, block, levels, name)
    codes, values = ask.data.codes(name)
    level = np.full(len(values) + 1, -1)
    often = np.zeros(len(values) + 1, int)
    for i, one in enumerate(levels):
        level[one.hits] = i
        often += one.hits
    return levels, level[codes], often.max() <= 1


def _is_added_level(ask: Ask, name: str, one: Level) -> bool:
    """Is it the line of the empty values, which ``levels=`` does not name?"""
    own = ask.levels.get(name)
    said = own if isinstance(own, Mapping) else map(text_of, own or ())
    return bool(one.hits[-1]) and one.label not in said


def _path_levels(ask: Ask, name: str) -> list[Level]:
    levels = levels_of(ask.data, name, ask.levels)
    codes, values = ask.data.codes(name)
    label = missing_line(ask, name)
    known = any(one.hits[-1] for one in levels)
    if (codes < 0).any() and label is not None and not known:
        hits = np.zeros(len(values) + 1, bool)
        hits[-1] = True
        levels = [*levels, Level(label, hits, codes)]
    return levels


# ---- who can have it


def _risks(
    ask: Ask, path: list[str], flags: Mapping[tuple[str, ...], Any]
) -> dict[str, Any]:
    """``at_risk=`` by the name that the line prints.

    A value of the data that has another name in ``levels=`` also finds its line.
    """
    said = ask.options["at_risk"] or {}
    if not isinstance(said, Mapping):
        raise InputError(
            'at_risk=: write {"Pregnancy": {"sex": "female"}}. For a column with the '
            "time of each subject, use time_at_risk=."
        )
    if not said:
        return {}
    lines: dict[str, None] = dict.fromkeys(keys[-1] for keys in flags)
    values: dict[str, tuple[str, bool]] = {}  # the line of a value; is it alone there?
    for name in path:
        known = ask.data.codes(name)[1]
        for one in _path_levels(ask, name):
            lines[one.label] = None
            own = [text_of(v) for v, hit in zip(known, one.hits, strict=False) if hit]
            if len({*own}) == 1:
                values[own[0]] = (one.label, True)
            for text in own:
                values.setdefault(text, (one.label, False))
    out: dict[str, Any] = {}
    names: dict[str, str] = {}
    for name, rules in said.items():
        line, alone = (name, True) if name in lines else values.get(name, (None, True))
        if line is None:
            raise InputError(
                f"at_risk=: there is no row {name!r}. "
                + nearest(name, sorted(lines), "The rows are")
            )
        if not alone:
            raise InputError(
                f"at_risk=: {name!r} is in the row {line!r} together with other "
                f"values. "
                f"Write the label of the row: at_risk={{{line!r}: ...}}."
            )
        if line in out:
            raise InputError(
                f"at_risk=: {names[line]!r} and {name!r} are the same row. Write one."
            )
        if not isinstance(rules, Mapping):
            raise InputError(
                f"at_risk=: the condition for {name!r} is a dictionary, for example "
                f'{{"sex": "female"}}, not {rules!r}.'
            )
        out[line], names[line] = rules, name
    return out


Risk = tuple[Mapping[str, Any], ...]


def _risk(ask: Ask, keys: Sequence[str]) -> Risk:
    """The conditions for a line: those of the lines above it and its own."""
    said = ask.memo["risk"]
    return tuple(said[text] for text in keys if text in said)


def _with_risk(ask: Ask, keys: tuple[str, ...], rows: Mask) -> Mask:
    """The rows of a line without those of subjects who cannot have it.

    Remembers who is left out, for the warning.
    """
    risk = _risk(ask, keys)
    if not risk:
        return rows
    if keys[-1] in ask.memo["risk"]:
        can = np.append(_risk_people(ask, risk[-1:]), True)[ask.rows.subject]
        gone = ask.rows.subject[rows & ~can & np.any(ask.rows.groups, axis=0)]
        ask.once("outside", dict).setdefault(keys[-1], set()).update(gone.tolist())
    return rows & _risk_rows(ask, risk)


def _warn_risks(ask: Ask) -> None:
    """An event of someone who cannot have it: the data or the condition is wrong."""
    table = ask.people.table
    for text, gone in ask.memo.pop("outside", {}).items():
        if not gone:
            continue
        rules = ask.memo["risk"][text]
        said = " and ".join(
            condition(table.label(name), want)
            for name, want in rules.items()
            if name in table.names
        )
        one = len(gone) == 1
        warn(
            f"at_risk=: {many(len(gone), 'subject')} in the row {text.strip()!r} "
            f"{'does' if one else 'do'} not meet the condition {said} and "
            f"{'is' if one else 'are'} not counted. Check the data and the condition."
        )


def _risk_rows(ask: Ask, risk: Risk) -> Mask:
    """The rows of the data where it is true.

    The table of the subjects comes first: it also has the men without an event.
    """
    out: Mask = np.append(_risk_people(ask, risk), False)[ask.rows.subject]
    for rules in _of_data(ask, risk):
        out = out & ask.data.where(rules, "at_risk=")
    return out


def _of_data(ask: Ask, risk: Risk) -> list[dict[str, Any]]:
    """The conditions on columns that the table of the subjects does not have."""
    names = ask.people.table.names
    split = [{k: v for k, v in rules.items() if k not in names} for rules in risk]
    return [rules for rules in split if rules]


def _of_people(ask: Ask, rules: Mapping[str, Any]) -> bool:
    return all(name in ask.people.table.names for name in rules)


def _risk_people(ask: Ask, risk: Risk) -> Mask:
    """The subjects for whom it is true, from the table of the subjects."""
    people = ask.people
    rows = np.ones(people.table.count, bool)
    for rules in risk:
        own = {k: v for k, v in rules.items() if k in people.table.names}
        rows &= people.table.where(own, "at_risk=")
    out = np.zeros(people.count, bool)
    out[people.subject[rows]] = True
    return out


def _who(ask: Ask, counter: Counter, line: Line, key: str) -> Mask:
    """The subjects that can have it, for the time at risk."""
    who = counter.people[key]
    if not line.risk:
        base = _base_columns(ask.options["percent_of"])
        if line.top or not all(ask.of_subject(name) for name in base):
            return who
        names = [name for name in base if name not in counter.block.names]
        return who & _same_people(ask, line, names)
    if not _of_data(ask, line.risk):
        return who & _risk_people(ask, line.risk)
    rows = _risk_rows(ask, line.risk) & counter.groups[key]
    out = np.zeros(ask.people.count, bool)
    out[ask.rows.subject[rows]] = True
    return who & out


def _out_of(ask: Ask, counter: Counter, line: Line, key: str) -> int:
    """What 100% is in this cell."""
    base = ask.options["percent_of"]
    block, group = counter.block, counter.groups[key]
    if line.risk:
        if _of_data(ask, line.risk):
            return counter.size_of(_risk_rows(ask, line.risk) & group)
        return counter.everybody(key, _risk_people(ask, line.risk))
    if line.top or base == "group":
        return counter.everybody(key)
    if base == "row":
        return sum(line.n[k] for k in counter.single)
    if base == "any event":
        return counter.size_of(group)
    if base in block.names and base in ask.people.table.names:
        return counter.everybody(key)
    names = tuple(n for n in _base_columns(base) if n not in block.names)
    if all(ask.of_subject(name) for name in _base_columns(base)):
        return counter.everybody(key, _same_people(ask, line, names))
    for name in names:
        group = group & _same_level(ask, line, name)
    known = _levels_of(ask, line)
    names = tuple(name for name in names if name not in known)
    if names:
        codes = ask.once(("base", names), partial(_joined_base, ask, names))
        rows = _seen(line, names)
        group = group & np.isin(codes, np.unique(codes[rows & (codes >= 0)]))
    return counter.size_of(group)


def _part_of(ask: Ask, line: Line, name: str, level: str) -> Line:
    """A level inside a line, below it or in a column of its own, as a line."""
    bases = dict(line.bases)
    if line.column is not None and line.level is not None:
        bases[line.column] = line.rows
    one = replace(
        line, column=name, level=level, keys=(*line.keys, level), bases=bases,
        inside=line.rows, joins=None,
    )  # fmt: skip
    one.rows = line.rows & _in_level(ask, one, name, ask.data)
    return one


def _levels_of(ask: Ask, line: Line) -> dict[str, str | None]:
    """The columns of the table, each with the level that this line has.

    ``None``: the line has all levels of the column, as "Rash" above "Women" and "Men".
    """
    out: dict[str, str | None] = dict.fromkeys(
        named(ask.options["columns"], ask.data) if ask.options["columns"] else ()
    )
    names, keys = [*line.bases], [*line.keys]
    if line.column is not None:
        out[line.column] = line.level
        keys = keys[:-1]
    return out | dict(zip(reversed(names), reversed(keys), strict=False))


def _seen(line: Line, names: Sequence[str]) -> Mask:
    """The rows that say what 100% is: those of the line, or of the line above."""
    if not line.rows.any() and line.inside is not None and line.column not in names:
        return line.inside
    return line.rows


def _same_level(ask: Ask, line: Line, name: str) -> Mask:
    """The rows of the data with the level that this line has in the column ``name``.

    The level says which values it holds, also those that no row of this line has.
    """
    levels = _levels_of(ask, line)
    if name not in levels or levels[name] is None:
        return np.broadcast_to(np.True_, ask.data.count)
    if ask.of_subject(name):
        who = np.append(_same_people(ask, line, [name]), False)
        return np.asarray(who[ask.rows.subject])
    return _in_level(ask, line, name, ask.data)


def _in_level(ask: Ask, line: Line, name: str, table: Data) -> Mask:
    """The rows of a table with the level that this line has in the column ``name``."""

    def masks() -> dict[str, Mask]:
        found = {x.label: x.mask for x in levels_of(table, name, ask.levels)}
        empty = missing_line(ask, name)
        if empty is not None:
            found.setdefault(empty, table.codes(name)[0] < 0)
        return found

    found: dict[str, Mask] = ask.once(("level", name, table is ask.data), masks)
    label = _levels_of(ask, line)[name]
    if line.joins is not None and name == line.column:
        left = [mask for text, mask in found.items() if line.joins(text)]
        return np.any(left, axis=0) if left else np.zeros(table.count, bool)
    return found.get(str(label), np.zeros(table.count, bool))


def _same_people(ask: Ask, line: Line, names: Sequence[str]) -> Mask:
    """All women for a line of women, also those without a row of the data."""
    levels = _levels_of(ask, line)
    who = np.ones(ask.people.count, bool)
    for name in names:
        if name not in levels:
            who &= _with_values_of(ask, name, _seen(line, [name]))
        elif levels[name] is None:
            continue
        elif line.joins is not None and name == line.column:
            who &= _with_level(ask, line, name)
        else:
            who &= ask.once(
                ("people of", name, levels[name]),
                partial(_with_level, ask, line, name),
            )
    return who


def _with_level(ask: Ask, line: Line, name: str) -> Mask:
    out = np.zeros(ask.people.count, bool)
    out[ask.people.subject[_in_level(ask, line, name, _subjects(ask))]] = True
    if name in ask.data.names and ask.data is not ask.people.table:
        # The data can spell a value in another way than the table of the subjects
        out |= _with_values_of(ask, name, _in_level(ask, line, name, ask.data))
    return out


def _with_values_of(ask: Ask, name: str, rows: Mask) -> Mask:
    """The subjects with the same values as those of these rows."""
    mine = _base_of_people(ask, name)
    values = np.append(mine, -1)[ask.rows.subject[rows]]
    return np.isin(mine, np.unique(values[values >= 0]))


# ---- the order


def _sorted(
    ask: Ask, board: Board, counter: Counter, lines: list[Line], path: list[str]
) -> list[Line]:
    top = [line for line in lines if line.top]
    rest = [line for line in lines if not line.top]
    last = path[-1] if path else None
    if _beside_path(ask):
        last = path[-2] if len(path) > 1 else None
    rest = _frequent_ones(ask, board, counter, rest, last)
    sort = ask.options["sort"]
    order = {name: _words_of(ask, name) for name in path}
    at_missing = -1 if ask.options["missing_first"] else 2
    fixed = {n for n in ask.levels if not (isinstance(sort, Mapping) and n in sort)}
    by_keys = {line.keys: line for line in rest}
    place = {line.keys: i for i, line in enumerate(rest)}

    def position(line: Line) -> list[Any]:
        out: list[Any] = []
        for i in range(1, len(line.keys) + 1):
            one = by_keys[line.keys[:i]]
            if one.column not in order or one.column in fixed:
                end = 1 if one.others else 2 if _is_added_line(ask, one) else 0
                out.append((end, [place[one.keys]], natural("")))
                continue
            empty = one.rows.any() and _is_missing(ask, one)
            words = order[str(one.column)]
            end = 1 if one.others else at_missing if empty else 0
            how = [weight(ask, one, word, up) for word, up in words]
            out.append((end, how, natural(one.label)))
        return out

    return [*top, *sorted(rest, key=position)]


def _words_of(ask: Ask, name: str) -> list[tuple[str, bool | None]]:
    """The rules of ``sort=``. The comparison comes later, see `by_effect`."""
    words = words_of(ask, name, ["effect"])
    if "effect" not in [word for word, _ in words]:
        return words
    if words[0][0] != "effect":
        raise InputError(
            'sort=: "effect" stands first in a list. The words behind it order the '
            "rows with the same difference."
        )
    return words[1:] or [("subjects", None)]


def _is_by_effect(ask: Ask, line: Line) -> bool:
    """Does the comparison decide where this line stands?"""
    name, sort = line.column, ask.options["sort"]
    if name is None or name not in columns_of(ask, ask.options["columns"]):
        return False
    said = sort.get(name) if isinstance(sort, Mapping) else sort
    if "effect" not in (said if isinstance(said, list | tuple) else [said]):
        return False
    if name in ask.levels and not (isinstance(sort, Mapping) and name in sort):
        return False
    return not (line.others or line.top or _is_missing(ask, line))


def by_effect(ask: Ask, board: Board) -> str | None:
    """Put the rows of ``sort="effect"`` in the order of the comparison.

    Returns what to write if there is no comparison yet.
    """
    sort = ask.options.get("sort")
    said = [*sort.values()] if isinstance(sort, Mapping) else [sort]
    words = [w for x in said for w in (x if isinstance(x, list | tuple) else [x])]
    if ask.name != "counts" or "effect" not in words or "subgroups" in board.tables:
        return None
    found = board.tables.get("comparisons", {}).get("rows", [])
    if not found:
        return (
            'sort="effect" puts the row with the largest difference first. '
            "The table needs a comparison: "
            'ts.counts(..., sort="effect").compare("Placebo").'
        )
    first = {key: found[0][key] for key in ("group", "reference", "measure")}
    size: dict[tuple[Any, ...], float] = {}
    for one in found:
        value = one["estimate"]
        if value is None or value != value or first.items() - one.items():
            continue
        size.setdefault((one["column"], one["level"], one["within"]), value)

    up = {
        name: words_of(ask, name, ["effect"])[0][1] is True
        for name in {r.source.column for r in board.rows if r.by_effect and r.source}
    }

    def place(row: Row) -> tuple[bool, float]:
        """A row without a difference stands last in both directions."""
        at = row.source
        found = size.get((at.column, at.level, at.within))
        if found is None:
            return True, 0
        return False, found if up[at.column] else -found

    def arrange(rows: list[Row]) -> list[Row]:
        """Each row with all that stands below it. The other rows keep their place."""
        blocks: list[list[Row]] = []
        for row in rows:
            if not blocks or row.indent <= blocks[-1][0].indent:
                blocks.append([])
            blocks[-1].append(row)
        blocks = [[own[0], *arrange(own[1:])] for own in blocks]
        out: list[list[Row]] = []
        for moves, some in groupby(blocks, lambda own: own[0].by_effect):
            if moves:
                out += sorted(some, key=lambda own: place(own[0]))
            else:
                out += some
        return [row for own in out for row in own]

    if not any(row.by_effect for row in board.rows):
        return None  # ``levels=`` gives the order of all rows
    board.rows = arrange(board.rows)
    what = first["measure"]
    several = len({(one["group"], one["reference"]) for one in found}) > 1
    of = f" for {first['group']}" if several else ""
    order = columns_of(ask, ask.options["columns"])
    for way, first_one in ((False, "largest"), (True, "smallest")):
        own = [text for name, text in order.items() if up.get(name) is way]
        if own:
            rows = "Rows" if len(own) == len(order) else f"{_some(own)}: rows"
            board.note(f"{rows} are ordered by the {what}{of}, {first_one} first.")
    return None


def _frequent_ones(
    ask: Ask, board: Board, counter: Counter, lines: list[Line], last: str | None
) -> list[Line]:
    """The lines that ``at_least=`` and ``keep=`` let stand, and that of ``others=``."""
    rule, others = ask.options["keep"], others_of(ask)
    if rule is not None and not callable(rule):
        raise InputError(
            'keep=: write a rule for a row: keep=lambda row: row.n["Placebo"] > 0.'
        )
    least = least_of(ask.options["at_least"])
    if least is None and rule is None:
        return lines
    keep: set[tuple[str, ...]] = set()
    gone: list[str] = []
    # Below these stands somebody. A line without that is judged itself
    inner = {line.keys[:-1] for line in lines if any(line.events.values())}
    for line in lines:
        above = {line.keys[:i] for i in range(1, len(line.keys) + 1)}
        out_of = partial(_out_of, ask, counter, line)
        fits = least is None or frequent(ask, line.n, out_of, least)
        if line.kind == "flag" and last is not None:
            keep.add(line.keys)  # this line was asked for by name
        elif line.keys not in inner:
            if others is not None and _is_missing(ask, line):
                keep |= above  # an empty value is not another term
            elif fits and (rule is None or rule(_facts(ask, counter, line))):
                keep |= above
            elif fits:
                gone.append(line.label)  # the note of `at_least=` tells the others
        elif others is not None and least is not None and fits:
            keep |= above  # a frequent class stays, also if all its terms are rare
    if gone:
        names = ", ".join(gone[:5]) + (" and more" if len(gone) > 5 else "")
        block = counter.block
        said = [
            f"{ask.block_labels.get(name) or ask.data.label(name)} = {text}"
            for name, text in zip(block.names, block.labels, strict=True)
        ]
        where = f", {', '.join(said)}" if said else ""
        what = "Not shown:" if others is None else f"{others} includes"
        board.note(f"{what} {names} ({many(len(gone), 'row')}{where}).")
    joined = [] if others is None else _joined(ask, counter, lines, keep, others)
    return [line for line in lines if line.keys in keep] + joined


def _joined(
    ask: Ask,
    counter: Counter,
    lines: list[Line],
    keep: set[tuple[str, ...]],
    others: str,
) -> list[Line]:
    """One line for all that would be left out, for each class and for the table.

    A value of the data with the same name goes into it.
    """
    rare: dict[tuple[str, ...], list[Line]] = {}
    inner = {line.keys[:-1] for line in lines}
    for line in lines:
        above = line.keys[:-1]
        if above and above not in keep:
            continue
        if line.keys in keep and line.label == others:
            if line.keys in inner:
                raise InputError(
                    f"others=: the data have a row {others!r} already, with rows "
                    'below it. Write another name, for example others="All others".'
                )
            keep.discard(line.keys)
        if line.keys not in keep:
            rare.setdefault(above, []).append(line)
    out = []
    for above, some in rare.items():
        rows = np.any([line.rows for line in some], axis=0)
        first = some[0]
        kind = "level" if first.kind == "outer" else first.kind
        out.append(
            Line(
                others, first.column, others, first.depth, kind, rows,
                *counter.of(rows), (*above, others), first.inside, _risk(ask, above),
                first.bases,
                others=True, joins=_left_out(ask, counter, first, keep),
            )
        )  # fmt: skip
    keep |= {line.keys for line in out}
    return [line for line in out if any(line.events.values())]


def _left_out(
    ask: Ask, counter: Counter, line: Line, keep: set[tuple[str, ...]]
) -> Callable[[str], bool]:
    """The levels without a row of their own beside this line, but not the empty one."""
    name, above = str(line.column), line.keys[:-1]
    inside = levels_inside(ask, name, (*counter.block.labels, *above))
    shown = {keys[-1] for keys in keep if keys and keys[:-1] == above}
    shown |= {str(missing_line(ask, name))}

    def out(text: str) -> bool:
        return text not in shown and (inside is None or text in inside)

    return out


def _look_above(ask: Ask, lines: list[Line], path: list[str]) -> None:
    """For cumulative numbers: join each line with those above it, in the printed order.

    Only where no subject can be in two lines.
    """
    together: dict[tuple[str, ...], Mask] = {}
    for line in lines:
        single = line.column in path and _one_line_each(ask)
        if line.top or not (single or line.kind == "part"):
            continue
        above = line.keys[:-1]
        rows = line.rows
        if above in together:
            rows = rows | together[above]
        together[above] = line.above = rows


def _one_line_each(ask: Ask) -> bool:
    """Has every subject one row, and so one line? A row of the data always has."""
    return unit_of(ask) is not None or (ask.same_table and not ask.people.twice)


def _beside_path(ask: Ask) -> bool:
    return "levels" in _sides(ask) and not (
        ask.options["highest"] or ask.options["lowest"]
    )


def _is_missing(ask: Ask, line: Line) -> bool:
    if line.column not in ask.data.names or not line.rows.any():
        return False
    codes = ask.data.codes(line.column)[0]
    return bool(codes[int(np.argmax(line.rows))] < 0)


def _is_added_line(ask: Ask, line: Line) -> bool:
    """Is it the line of the missing values, which nobody named in ``levels=``?"""
    own = ask.levels.get(str(line.column))
    said = own if isinstance(own, Mapping) else map(text_of, own or ())
    return _is_missing(ask, line) and line.label not in said


class _ByGroup(dict[str, float]):
    """One number for each group. A wrong name stops with help."""

    def __missing__(self, key: str) -> float:
        raise InputError(
            f"keep=: there is no group {key!r}. " + nearest(key, self, "The groups are")
        )


@dataclass(frozen=True)
class Facts:
    """What ``keep=`` sees of a row."""

    label: str
    n: Mapping[str, float]
    percent: Mapping[str, float]
    events: Mapping[str, float]
    rates: Callable[[str], Mapping[str, float]] = field(repr=False)

    @property
    def rate(self) -> Mapping[str, float]:
        """Subjects with the event for ``per=`` years."""
        return self.rates("rate")

    @property
    def event_rate(self) -> Mapping[str, float]:
        """All events for ``per=`` years."""
        return self.rates("event rate")


def _facts(ask: Ask, counter: Counter, line: Line) -> Facts:
    whole = {key: _out_of(ask, counter, line, key) for key in counter.groups}
    percent = {k: 100 * line.n[k] / v if v else 0.0 for k, v in whole.items()}

    def named(values: Mapping[str, float]) -> _ByGroup:
        return _ByGroup(values)

    def rates(word: str) -> _ByGroup:
        time: Exposure | None = ask.memo["time"]
        if time is None:
            raise InputError(
                f"keep=: row.{word.replace(' ', '_')} needs the time of each subject: "
                'time_at_risk="days_followed", time_unit="days".'
            )
        out = {}
        for key in counter.groups:
            who = _who(ask, counter, line, key)
            events, years = time.of(counter, line, key, who)[word]
            out[key] = events / years * time.per if years else 0.0
        return named(out)

    return Facts(line.label, named(line.n), named(percent), named(line.events), rates)


# ---- writing


def _cells(
    look: Look, line: Line, behind: RowsBehind, time: Exposure | None
) -> tuple[Pattern, ...] | None:
    """What stands in the cells. A mean, or a rate without a time, stops with help."""
    found = look.patterns("categories", line.column, behind, True)
    words = rate_words(found or ())
    if words and time is None:
        raise InputError(
            f".stats(): {sorted(words)[0]!r} needs the time of each subject: "
            'time_at_risk="days_followed", time_unit="days".'
        )
    only_counts(
        tuple(
            p
            for p in found or ()
            if p.call is not None or not {s.base for s in p.slots} & {*WORDS}
        ),
        line.column or line.label,
    )
    return found


def _write(
    ask: Ask,
    board: Board,
    look: Look,
    counter: Counter,
    line: Line,
    extreme: Extreme | None,
    time: Exposure | None,
    bottom: int,
) -> None:
    """Write one line, and what stands inside it.

    ``bottom``: the depth of the last column. The levels of ``highest=`` stand there in
    every line, so that they line up below a class and below a term.
    """
    block, deep = counter.block, len(counter.block.labels) + line.depth
    behind = ask.behind(block, line.rows)
    patterns = _cells(look, line, behind, time)
    if line.kind in ONE_NUMBER:
        patterns = read_all(line.kind, "percent")
    if line.kind == "none" and patterns and rate_words(patterns):
        # Who has no event has no rate
        plain = tuple(p for p in patterns if not rate_words([p]))
        patterns = plain or read_all("n")
    sides = _sides(ask)
    beside = "levels" in sides
    inside = patterns  # of the levels inside the line
    if patterns and any(p.has(CUMULATIVE) for p in patterns):
        _check_cumulative(ask, counter, patterns, extreme)
        if line.above is None:
            patterns = tuple(p for p in patterns if not p.has(CUMULATIVE))
    together = None if line.above is None else counter.of(line.above)[0]
    name = line.keys[0] if line.keys else line.label
    name = f"{block.text}|{name}"
    whole = {k: _out_of(ask, counter, line, k) for k in counter.groups}

    parts: dict[str, tuple[Line, dict[str, int]]] = {}

    def of_level(
        part: str, level: str | None, rows: Callable[[], Mask]
    ) -> tuple[Line, dict[str, int]]:
        """What says who 100% is for a level inside the line, and the numbers.

        It is the line itself, but not if ``percent_of=`` names the column of the
        levels, or the row. A line at the top has the whole group, and the levels below
        it do not: they have the same 100% as without this line.
        """
        base = ask.options["percent_of"]
        own = part in _base_columns(base) or (base == "row" and not beside)
        if line.top:
            columns = (*counter.block.names, part, "any event", "row")
            own = not beside and all(name in columns for name in _base_columns(base))
        if not part or level is None or line.risk or not own:
            return line, whole
        if level not in parts:
            one = _part_of(ask, replace(line, top=False), part, level)
            if base == "row":
                one.n = counter.of(rows())[0]
            out_of = {key: _out_of(ask, counter, one, key) for key in counter.groups}
            parts[level] = one, out_of
        return parts[level]

    def rates(key: str, rows: Mask, one: Line = line) -> dict[str, Any]:
        assert time is not None
        who = _who(ask, counter, one, key)
        return time.of(counter, replace(line, rows=rows), key, who)

    def write(
        p: Pattern, g: Group, n: int, events: int, level: str | None, part: str = "",
        rows: Mask | None = None, so_far: Mapping[str, int] | None = together,
    ) -> str:  # fmt: skip
        """Fill one cell.

        ``part``: the column whose levels stand inside the line. ``so_far``: the
        subjects of this line and of those above it.
        """
        own = line.rows if rows is None else rows
        one, everybody = of_level(part, level, lambda: own)
        have = share_of(n, everybody[g.key], ask.confidence)
        have.values["events"] = have.values["distinct"] = events
        if so_far is not None:
            add_up(have, so_far[g.key], everybody[g.key])
        words = rate_words([p])
        found: dict[str, Any] = {}
        if time is not None and words and line.kind != "none":
            found = rates(g.key, own, one)
            years = years_of(p, patterns or (), time) if "years" in words else None
            time.add(have, found, ask.confidence, years, look.rate_ci)
        text = board.write(
            p, have, behind, table="counts", column=part or line.column, level=level,
            within=_where(block, line, bool(part)), group=g.key,
        )  # fmt: skip
        for word in sorted(words & RATES) if found else ():
            # What is behind a rate does not print, but stands in the numbers
            for name, value in zip(("events", "years"), found[word], strict=True):
                entry = {"statistic": f"{name} of the {word}", "value": float(value)}
                blank = {"text": "", "method": None, "confidence": None}
                board.numbers.append(board.numbers[-1] | entry | blank)
        return text

    cells: dict[str, str] = {}
    first, more = _split(patterns or (), sides)
    if not beside:
        for g in ask.groups:
            for p in first:
                key = _inner(ask, board, g, p, line.kind) if sides else g.key
                n, events = line.n[g.key], line.events[g.key]
                cells[key] = write(p, g, n, events, line.level)

    def comparable(
        n: Mapping[str, int], rows: Callable[[], Mask], level: str | None,
        part: str = "",
    ) -> tuple[Source, Callable[[Pattern], Source | None]]:  # fmt: skip
        """What a comparison of this line needs: its shares, and its rates if any.

        ``rows`` makes the mask of its rows: many of them would fill the memory.
        """
        one, everybody = of_level(part, level, rows)
        source = Source(
            "share", lambda g: (n[g.key], everybody[g.key]), column=part or line.column,
            level=level, within=_where(block, line, bool(part)), behind=behind,
            rows=lambda g: counter.groups[g.key] & rows(),
            hit=np.broadcast_to(np.True_, ask.data.count),  # all of these rows
            label=line.label if (line.top or line.column is None) and not part else "",
        )  # fmt: skip

        def of_rates(p: Pattern) -> Source | None:
            """A row with a rate compares rates."""
            words = rate_words([p]) & RATES
            if not words or time is None or line.kind == "none":
                return None
            word = "rate" if "rate" in words else "event rate"

            def of(g: Group) -> tuple[int, float]:
                events, years = rates(g.key, rows(), one)[word]
                return events, years * 100 / time.per  # a difference prints for ``per``

            return replace(source, kind="rate", of=of)

        if first:
            main = first[0]
            if sides and not any(s.base == "percent" for p in first for s in p.slots):
                main = next((p for p in first if rate_words([p]) & RATES), main)
            source = of_rates(main) or source
        return source, of_rates

    rows_behind: dict[str, Callable[[], Mask]] = {
        g.key: partial(np.logical_and, counter.groups[g.key], line.rows)
        for g in ask.groups
    }
    source, of_rates = comparable(line.n, lambda: line.rows, line.level)
    usable = source if line.kind not in ONE_NUMBER and patterns is not None else None
    if more and not first and of_rates(more[0]):
        usable = None  # the first statistic has a row of its own
    text = line.label
    if not text and first and more:  # flags={"": {...}}: each statistic has its name
        text = first[0].label(ask.confidence)
    row = Row(text, cells, deep, line.kind, name, usable, rows_behind)
    row.by_effect = usable is not None and _is_by_effect(ask, line)
    if line.top:
        row.kind = "any"
    if text or cells or not more:
        board.rows.append(row)
    deep -= bool(more) and not line.label
    if beside:
        _beside_cells(
            ask, board, counter, line, extreme, inside or (), row, write, whole
        )
        return
    for p in more:
        cells = {
            g.key: write(p, g, line.n[g.key], line.events[g.key], line.level)
            for g in ask.groups
        }
        text = p.label(ask.confidence)
        board.rows.append(Row(text, cells, deep + 1, "value", name, of_rates(p)))
    if (
        extreme is not None
        and extreme.shown
        and line.kind not in (*ONE_NUMBER, "none", "part")
    ):
        deep = max(deep + 1, bottom)
        _below_cells(
            ask, board, counter, line, extreme, inside or (), name, write, comparable,
            deep,
        )  # fmt: skip


def _split(
    patterns: Sequence[Pattern], sides: Sequence[str]
) -> tuple[Sequence[Pattern], Sequence[Pattern]]:
    """The cells beside the name of a row, and those in rows of their own below it.

    The first one stands beside the name. If the user gave it a name of its own, as in
    ``["Complete: n", "Expected: N"]``, that name needs a row too.
    """
    if "stats" in sides:
        return patterns, ()
    if len(patterns) > 1 and patterns[0].own_label is not None:
        return (), patterns
    return patterns[:1], patterns[1:]


def _check_cumulative(
    ask: Ask, counter: Counter, patterns: Sequence[Pattern], extreme: Extreme | None
) -> None:
    """Lines can be added up only if nobody stands in two of them."""
    in_levels = extreme is not None and extreme.shown
    if not in_levels and (not _one_line_each(ask) or not ask.options["columns"]):
        raise InputError(
            ".stats(): a cumulative number adds up the rows, and here a subject can "
            "be in several rows, so it would count twice. It works where each subject "
            "is in one "
            "row: with highest= or lowest=, or in ts.summary()."
        )
    base = ask.options["percent_of"]
    whole = ("group", "any event", *counter.block.names)
    same = all(name in whole for name in _base_columns(base))
    same &= in_levels or not ask.memo["risk"]
    if any(p.has(["cumulative percent"]) for p in patterns) and not same:
        raise InputError(no_same_whole(base))


def _where(block: Block, line: Line, inside: bool = False) -> str:
    above = " > ".join(line.keys if inside else line.keys[:-1])
    return " | ".join(x for x in (block.text, above) if x)


def _inner(
    ask: Ask, board: Board, g: Group, p: Pattern, kind: str, level: str | None = None
) -> str:
    """The column of this statistic. A line with its own ``.stats()`` can add one.

    ``level``: with ``across=["levels", "stats"]``, the level above the statistic.
    """
    label = p.label(ask.confidence)
    own = [
        c
        for c in board.columns
        if c.group is not None
        and c.group.key == g.key
        and (level is None or c.spanners[-1:] == (level,))
    ]
    found = next((c for c in own if c.label == label), None)
    if found is not None:
        return found.key
    if kind in ONE_NUMBER:  # its name says what it counts
        return next((c for c in own if c.label.startswith(f"{kind} ")), own[0]).key
    key = " | ".join(x for x in (g.key, level, label) if x is not None)
    new = replace(own[-1], key=key, label=label)
    place = next(i for i, c in enumerate(board.columns) if c is own[-1])
    board.columns.insert(place + 1, new)
    return new.key


def _parts(
    ask: Ask, counter: Counter, line: Line, extreme: Extreme | None, beside: bool
) -> list[tuple[str, Mask]]:
    """The levels inside a line, each subject once if ``highest=``.

    ``beside``: they are columns, and those are the same in the whole table.
    """
    if extreme is not None and extreme.shown:
        key = np.where(line.rows, 0, -1)
        chosen = _chosen(extreme, key, ask.rows.subject, counter.size)
        levels, name = extreme.levels, extreme.column
        if not beside:
            levels = [
                one
                for one in block_levels(ask, counter.block, levels, name, line.keys)
                if not _is_added(ask, name, one, chosen)
            ]
        return [(one.label, chosen & one.mask) for one in levels]
    levels = _path_levels(ask, _last(ask))
    return [(o.label, line.rows & o.mask) for o in levels]


def _is_added(ask: Ask, name: str, one: Level, rows: Mask) -> bool:
    """Is it the line of the missing values, which nobody asked for, and empty?"""
    return _is_added_level(ask, name, one) and not (rows & one.mask).any()


def _last(ask: Ask) -> str:
    return [*named(ask.options["columns"], ask.data)][-1]


def _beside_cells(
    ask: Ask,
    board: Board,
    counter: Counter,
    line: Line,
    extreme: Extreme | None,
    patterns: Sequence[Pattern],
    row: Row,
    write: Callable[..., str],
    whole: Mapping[str, int],
) -> None:
    """The levels as columns, in the row of the line and in rows below it.

    With ``place="below"`` every group has a row, and its N stands behind its name.
    ``whole``: how many subjects are 100% in this line.
    """
    if not patterns:
        return
    sides, below = _sides(ask), _is_below(ask)
    part, above = _last(ask), np.zeros(ask.data.count, bool)
    found: dict[tuple[str, Pattern], dict[str, str]] = {}
    for label, rows in _parts(ask, counter, line, extreme, True):
        n, events = counter.of(rows)
        above |= rows
        so_far = counter.of(above)[0]
        for g in ask.groups:
            for p in patterns:
                text = write(p, g, n[g.key], events[g.key], label, part, rows, so_far)
                key = label if below else f"{g.key} | {label}"
                if below and "stats" in sides:
                    key = f"{label} | {p.label(ask.confidence)}"
                elif "stats" in sides:
                    key = _inner(ask, board, g, p, line.kind, label)
                found.setdefault((g.key, p), {})[key] = text
    first, more = _split(patterns, sides)
    for name in _sums(ask, sides).values():
        for g in ask.groups:
            text = write(read_all("n")[0], g, whole[g.key], whole[g.key], name, part)
            key = name if below else f"{g.key} | {name}"
            found.setdefault((g.key, first[0]), {})[key] = text

    def cells(groups: Sequence[Group], some: Sequence[Pattern]) -> dict[str, str]:
        out: dict[str, str] = {}
        for g in groups:
            for p in some:
                out |= found.get((g.key, p), {})
        return out

    def rest(groups: Sequence[Group], deep: int) -> None:
        for p in more:
            text = p.label(ask.confidence)
            own = cells(groups, [p])
            board.rows.append(Row(text, own, deep, "value", row.block))

    if not below:
        row.cells = cells(ask.groups, first)
        rest(ask.groups, row.indent + 1)
        return
    for g in ask.groups:
        text = f"{g.key} (N = {int(counter.people[g.key].sum())})"
        board.rows.append(
            Row(text, cells([g], first), row.indent + 1, "level", row.block)
        )
        rest([g], row.indent + 2)


def _below_cells(
    ask: Ask,
    board: Board,
    counter: Counter,
    line: Line,
    extreme: Extreme,
    patterns: Sequence[Pattern],
    name: str,
    write: Callable[..., str],
    comparable: Callable[..., tuple[Source, Callable[[Pattern], Source | None]]],
    deep: int,
) -> None:
    if not patterns:
        return
    sides = _sides(ask)
    first, more = _split(patterns, sides)
    above = np.zeros(ask.data.count, bool)
    for label, rows in _parts(ask, counter, line, extreme, False):
        n, events = counter.of(rows)
        above |= rows
        together = counter.of(above)[0]

        def own(
            p: Pattern, label: str = label, rows: Mask = rows, n: Any = n,
            events: Any = events, so_far: Any = together,
        ) -> dict[str, str]:  # fmt: skip
            part = extreme.column
            return {
                g.key: write(p, g, n[g.key], events[g.key], label, part, rows, so_far)
                for g in ask.groups
            }

        cells: dict[str, str] = {}
        for p in first:
            one = own(p)
            for g in ask.groups:
                key = _inner(ask, board, g, p, "part") if sides else g.key
                cells[key] = one[g.key]
        where = np.flatnonzero(rows)  # a mask for each part would fill the memory
        behind: dict[str, Callable[[], Mask]] = {
            g.key: partial(_only, counter.groups[g.key], where) for g in ask.groups
        }
        everybody = np.broadcast_to(np.True_, ask.data.count)
        source, of_rates = comparable(
            n, partial(_only, everybody, where), label, extreme.column
        )
        usable = None if more and not first and of_rates(more[0]) else source
        board.rows.append(Row(label, cells, deep, "part", name, usable, behind))
        for p in more:
            text = p.label(ask.confidence)
            board.rows.append(Row(text, own(p), deep + 1, "value", name, of_rates(p)))


def _only(group: Mask, rows: Codes) -> Mask:
    out = np.zeros(len(group), bool)
    out[rows] = group[rows]
    return out


# ---- notes


def _notes(
    ask: Ask,
    board: Board,
    columns: Mapping[str, str],
    patterns: Sequence[Pattern],
    extreme: Extreme | None,
    joined: bool,
    terms: str | None,
    several: bool,
) -> None:
    options, unit = ask.options, unit_of(ask)
    if unit is not None:
        heads = [board.cell_text, board.stub, *(c.label for c in board.columns)]
        n = any(re.search(r"\bn\b", text) for text in heads)
        board.note(f"n = number of {unit}." if n else f"Counts are numbers of {unit}.")
    elif extreme is not None and (not ask.same_table or ask.people.twice):
        word = "highest" if options["highest"] else "lowest"
        level = _name_of_extreme(ask, columns, extreme, word)
        board.note(f"Each subject is counted at the {word} {level}.")
    elif ask.people.id is None:
        board.note("Each row of the data is counted as one subject.")
    names = {s.name for p in patterns for s in p.slots}
    if several and (not names or any(n == "n" or "percent" in n for n in names)):
        board.note(
            "Each subject is counted once in each row and can be in more than one row."
        )
    shares = any("percent" in name or name == "N" for name in names)
    if shares and (said := _base_text(ask, columns, unit)):
        if not _row_shows_base(ask):
            board.note(f"Percentages are based on {said}.")
        # The rows at the top have another 100%
        tops = [
            text.strip()
            for text, what in (options["top_rows"] or {}).items()
            if what in ("any", "overall", "none")
        ]
        if tops and any("percent" in name for name in names):
            whole = f"all {unit or 'subjects'}" + " in the group" * bool(ask.people.by)
            board.note(f"{_some(tops)}: percentages are based on {whole}.")
    flat = _flat(check_flags(options["flags"]))
    note_empty(ask, board, {keys[-1]: _flat_rules(flat, keys) for keys in flat})
    if shares:
        _note_no_value(ask, board, flat, unit)
    _note_risks(ask, board, unit, shares)
    note_least(board, ask, joined, unit, terms)
    counted = np.any([*ask.rows.groups], axis=0)
    for name in columns:
        own = name in ask.levels
        levels = levels_of(ask.data, name, ask.levels) if own else []
        gone = int((counted & _lost_empty(ask, [*columns], name, extreme)).sum())
        if gone and missing_line(ask, name) is None:
            if not any(one.hits[-1] for one in levels):
                # All of them, not only those beside another value
                empty = counted & (ask.data.codes(name)[0] < 0)
                board.note(f"{columns[name]}: missing in {ask.who(empty)}.")
        if own:
            also = [*ask.memo.get(("elsewhere", name), {}).values()]
            elsewhere = np.any(also, axis=0) if also else None
            more = not_shown(ask, name, levels, counted, columns[name], also=elsewhere)
            if more and extreme is not None and extreme.column == name:
                word = "highest" if options["highest"] else "lowest"
                other = "lower" if options["highest"] else "higher"
                more += (
                    f" A subject whose {word} value is one of them is not shown at a "
                    f"{other} one."
                )
            if more:
                board.note(more)
    if any(n.startswith("percent ci") for n in names):
        board.note_percent_ci(ask.confidence)


def _note_risks(ask: Ask, board: Board, unit: str | None, shares: bool) -> None:
    """Who 100% is in the rows of ``at_risk=``: one note for all rows that are alike."""
    _warn_risks(ask)

    def label(name: str) -> str:
        table = ask.data if name in ask.data.names else ask.people.table
        return table.label(name)

    alike: dict[Any, dict[str, Mapping[str, Any]]] = {}
    for text, rules in ask.memo["risk"].items():
        kind: Any = tuple(rules)
        if _of_people(ask, rules):  # "sex = F" does not follow from the row
            kind = tuple((name, said_as(want)) for name, want in rules.items())
        alike.setdefault(kind, {})[text.strip()] = rules
    for own in alike.values():
        columns = [*next(iter(own.values()))]
        said = {n: {said_as(rules[n]) for rules in own.values()} for n in columns}
        same = " and ".join(label(n) for n, texts in said.items() if len(texts) > 1)
        what = [f"the same {same}"] if same else []
        first = next(iter(own.values()))
        what += [condition(label(n), first[n]) for n in columns if len(said[n]) == 1]
        who = f"{unit or 'subjects'} with {', '.join(what)}"
        text = f"percentages are based only on {who}"
        if not shares:
            text = f"only {who} are counted"
        board.note(f"{_some([*own])}: {text}.")


def _note_no_value(
    ask: Ask, board: Board, flat: Mapping[tuple[str, ...], Any], unit: str | None
) -> None:
    """``{"Low": {"value": "<3"}}``: who has no value is in 100%, and not in the row."""
    if ask.options["percent_of"] == "row":
        return
    gone: dict[str, dict[str, Mask]] = {}
    subject = ask.rows.subject
    last = [keys[-1] for keys in flat]
    for keys in flat:
        rules = _flat_rules(flat, keys)
        for name, want in flat[keys].items():
            if not _is_limit(want):
                continue
            others = {k: v for k, v in rules.items() if k != name}
            known = ask.data.codes(name)[0] >= 0
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # the counts have said it
                rows = ask.data.where(others, "flags=") & (subject >= 0)
            rows = rows & _risk_rows(ask, _risk(ask, keys))
            for block in ask.blocks():
                here = rows & block.mask & np.any(ask.rows.groups, axis=0)
                lost = here & ~known
                if unit is None:
                    who = np.zeros(ask.people.count + 1, bool)
                    who[subject[lost]] = True
                    who[subject[here & known]] = False
                    lost = who[:-1]
                if lost.any():
                    path = keys if last.count(keys[-1]) > 1 else keys[-1:]
                    text = ", ".join([*block.labels, *map(str.strip, path)])
                    gone.setdefault(name, {})[text] = lost
    for name, own in gone.items():
        sizes = [int(lost.sum()) for lost in own.values()]
        empty, what = with_missing(ask.data, name), unit or "subjects"
        first, *more = own.values()
        if all((first == lost).all() for lost in more):
            size = many(sizes[0], "subject") if unit is None else f"{sizes[0]} {unit}"
            text = f"{size} {empty}"
        elif len(sizes) > 5:
            text = (
                f"{what} {empty}: {min(sizes)} to {max(sizes)} in "
                f"{len(sizes)} rows"
            )
        else:
            each = ", ".join(f"{k} ({v})" for k, v in zip(own, sizes, strict=True))
            text = f"{what} {empty}: {each}"
        board.note(f"Percentages include {text}.")


def _is_limit(want: Any) -> bool:
    """Is it a rule such as ``"<-2"``, which an empty cell cannot meet or miss?"""
    said = want if isinstance(want, list | tuple | set | frozenset) else [want]
    limits = [
        isinstance(one, range)
        or (isinstance(one, str) and one.lstrip()[:1] in ("<", ">", "≤", "≥"))
        for one in said
    ]
    return any(limits) and not asks_for_missing(want)


def _flat_rules(
    flags: Mapping[tuple[str, ...], dict[str, Any]], keys: tuple[str, ...]
) -> dict[str, Any]:
    """The conditions of a row together with those of the rows above it."""
    out: dict[str, Any] = {}
    for i in range(1, len(keys) + 1):
        out |= flags[keys[:i]]
    return out


def _name_of_extreme(
    ask: Ask, columns: Mapping[str, str], extreme: Extreme, word: str
) -> str:
    """How the note calls the column of ``highest=``, without a second "highest"."""
    name = extreme.column
    label = ask.data.label(name)
    if len(columns) > 1:
        label = columns.get(name, label)
    elif label == name and columns.get(name, name) != name:
        label = "level"  # "Worst grade" is a title, not the name of a grade
    bare = re.sub(rf"(?i)^({word}|maximum|minimum|worst)\s+", "", label.strip())
    return bare or "level"


def _base_text(ask: Ask, columns: Mapping[str, str], unit: str | None) -> str:
    """What 100% is, if it is not the N of the heading."""
    base, who = ask.options["percent_of"], unit or "subjects"

    def named(name: str) -> str:
        return ask.block_labels.get(name) or columns.get(name) or ask.data.label(name)

    if base == "group":
        if unit is None:
            return ""
        return f"all {unit}" + " in the group" * bool(ask.people.by)
    if base == "row":
        return f"all {who} in the row"
    if base == "any event":
        # A block of the data, such as one test, has its own
        own = [x for x in ask.within if not ask.of_subject(x)]
        same = listed(map(named, own))
        same = f" for the same {same}" if same else ""
        if unit is not None:
            return f"all {unit}{same}" + " in the group" * bool(ask.people.by)
        return f"subjects with at least one record in the data{same}"
    names = _base_columns(base)
    # Columns of the subjects have all of them, whatever where= says
    every = all(ask.of_subject(name) for name in names)
    cut = [] if every else _cut_whole(ask, names)
    text = listed([*map(named, names), *cut])
    return f"{who} with the same {text}"


def _row_shows_base(ask: Ask) -> bool:
    """Does a row with ``"n"`` at the top show in each block how many are 100%?"""
    base = ask.options["percent_of"]
    if "n" not in (ask.options["top_rows"] or {}).values() or base in ("group", "row"):
        return False
    if base == "any event":
        return True
    names = _base_columns(base)
    return set(names) <= {*ask.within} and not (
        any(map(ask.of_subject, names)) or _cut_whole(ask, names)
    )


def _some(labels: Sequence[str]) -> str:
    """``"A, B and C"``, and not more than five."""
    if len(labels) > 5:
        return f"{', '.join(labels[:4])} and {len(labels) - 4} more rows"
    return " and ".join(x for x in (", ".join(labels[:-1]), labels[-1]) if x)


def _lost_empty(
    ask: Ask, columns: Sequence[str], name: str, extreme: Extreme | None
) -> Mask:
    """The rows without a value in this column, where others beside them have one.

    A reason that has no subreasons ends there, so nothing is missing.
    """
    codes = ask.data.codes(name)[0]
    empty: Mask = codes < 0
    above = columns[: columns.index(name)]
    if not above or (extreme is not None and extreme.column == name):
        return empty
    table = np.stack([ask.data.codes(one)[0] for one in above], axis=1)
    branch = np.unique(table, axis=0, return_inverse=True)[1].reshape(-1)
    return empty & np.isin(branch, np.unique(branch[~empty]))


def _note_rates(
    ask: Ask, board: Board, time: Exposure, patterns: Sequence[Pattern], look: Look
) -> None:
    from .stat.rates import RATE_INTERVALS

    words = rate_words(patterns)
    if words:
        rows = np.any([block.mask for block in ask.blocks()], axis=0)
        names = {name for p in patterns for name in p.names}
        shown = any(f"{word} ci" in name for word in words for name in names)
        interval = RATE_INTERVALS[look.rate_ci][1] if shown else ""
        if interval != "Byar":  # a name
            interval = interval[:1].lower() + interval[1:]
        with_years = [p for p in patterns if p.has(["years"])]
        years = {years_of(p, patterns, time) for p in with_years}
        time.note(board, words, rows, interval, years)
        return
    word = "event rate" if time.day is None else "rate"
    board.note(f'No cell shows a rate. Write .stats("{word} (ci)").')


def _cut_whole(ask: Ask, base: Sequence[str]) -> list[str]:
    """The conditions of ``where=`` that also took subjects out of the 100%."""
    who = ask.options.get("id") or ask.people.id
    if ask.data.before is None or who is None:
        return []
    full, rules = ask.data.before
    if any(name not in full.names for name in base):
        return []
    codes = np.c_[tuple(full.codes(name)[0] for name in (*base, who))]
    _, pair = np.unique(codes, axis=0, return_inverse=True)
    _, whole = np.unique(codes[:, :-1], axis=0, return_inverse=True)
    pair, whole = pair.ravel(), whole.ravel()
    said = []
    for name, want in rules.items():
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            kept = full.where({name: want})
        same = np.isin(whole, whole[kept])
        if len(np.unique(pair[same])) > len(np.unique(pair[kept])):
            said.append(condition(ask.data.label(name), want))
    return said
