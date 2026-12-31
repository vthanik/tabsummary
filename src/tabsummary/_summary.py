"""``ts.summary``: describe groups."""

from __future__ import annotations

import datetime as dt
import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import partial
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from . import _print
from ._ask import (  # fmt: skip
    Ask,
    Block,
    ask,
    asks_for_missing,
    blank_is_no,
    block_levels,
    check_flags,
    check_rows_above,
    columns_of,
    known_line,
    missing_line,
    names_people,
    note_empty,
    one_table,
    unit_of,
)
from ._board import Board, Column, Have, Row, columns_for
from ._compare import Source
from ._data import Data, Mask, text_of
from ._errors import InputError, one_of
from ._groups import Group, Level, levels_of, many, natural, not_shown
from ._names import in_text
from ._order import (
    check_sort,
    frequent,
    least_of,
    note_least,
    others_of,
    turned,
    weight,
    words_of,
)
from ._result import Result
from ._steps import Look
from ._weights import METHODS as SURVEY
from ._weights import UNWEIGHTED, Weighted, check_words
from ._words import (
    BOTH_WAYS,
    COUNTED,
    CUMULATIVE,
    OF_PAIRS,
    PERCENTILE,
    SUMS,
    Pattern,
    beside_name,
    ci,
    read,
)

if TYPE_CHECKING:
    from ._subject_data import SubjectData

MANY = 50
"""More different values than this is no category."""
CATEGORIES = {"n", "N", "percent", "events", *CUMULATIVE, *UNWEIGHTED}
_ISO = re.compile(r"\d{4}-\d\d-\d\d([T ]|$)")
MIDDLE = {"mean", "median", "q1", "q3"}
"""What a column of dates has as well, always a date again. Also percentiles."""
DATES = {"n", "N", "missing", "missing percent", "min", "max", *MIDDLE, *UNWEIGHTED}
BASES = ("known", "group", "row")


def summary(
    data: IntoDataFrame,
    columns: str | Sequence[str] | Mapping[str, str] | None = None,
    *,
    by: str | Sequence[str] | None = None,
    flags: Mapping[str, Mapping[str, Any]] | None = None,
    where: Mapping[str, Any] | None = None,
    within: str | Sequence[str] | Mapping[str, str] | None = None,
    sort: str | Sequence[str] | Mapping[str, str | Sequence[str]] | None = None,
    ascending: bool
    | Sequence[bool]
    | Mapping[str, bool | Sequence[bool]]
    | None = None,
    at_least: int | str | None = None,
    others: str | None = None,
    sum_of: str | None = None,
    unit: str | None = None,
    levels: Mapping[str, Any] | None = None,
    pool: Mapping[str, Sequence[str]] | None = None,
    total: bool | str = False,
    percent_of: Literal["known", "group", "row"] = "known",
    known: bool | str | Sequence[str] = False,
    missing: bool | str | Sequence[str] | None = None,
    missing_column: bool | str = False,
    across: Literal["stats", "levels"] | None = None,
    labels: Mapping[str, str] | None = None,
    id: str | None = None,
    out_of: IntoDataFrame | SubjectData | None = None,
    weights: str | None = None,
    strata: str | None = None,
    clusters: str | None = None,
    confidence: float = 0.95,
) -> Result:
    """Summarize columns of the subjects, such as age, sex and race.

    Use it for tables with one row of data for each subject, such as demographics and
    baseline characteristics. Each group becomes a column. A numeric column shows n,
    mean (SD), median, minimum and maximum, and a category shows the number and percent
    of subjects.

    Args:
        data: Data frame to describe, with one row for each subject. If a subject has
            several rows, also pass ``id``.
        columns: Columns to describe. Each one becomes a block of rows, in the given
            order. Default: every column, except identifiers and free text.
            - A list of columns, for example ``["AGE", "SEX"]``. The row label is the
              label of the column, or its name.
            - A dictionary with your own labels, for example ``{"AGE": "Age (years)"}``.
        by: Column that defines the groups, for example the treatment. Each of its
            values becomes a column of the table, with N in the heading. A list of two
            columns gives two levels of headings, for example ``by=["TRT01A", "SEX"]``.
            Default: one column with all subjects.
        flags: Rows that count the subjects who meet a condition, for example
            ``flags={"Older than 75": {"AGE": ">75"}}``. The key is the label of the
            row. If you name several columns, all conditions must be true.
        where: Selects rows of ``data``, for example one population, with
            ``where={"EFFFL": "Y"}``. N counts only the selected subjects, unless you
            use ``out_of``. Default: all rows.
        within: Column that splits the table into blocks, one below the other.
            ``within="SEX"`` repeats all rows for women and for men. A list nests the
            blocks. A dictionary, ``{"SEX": "Sex"}``, also names the column above the
            rows.
        sort: Order of the categories. Default: the order of the values.
            - ``"subjects"``: most subjects first, over all groups.
            - ``"events"``: most rows of the data first, if a subject can have several.
            - ``"alphabet"``: alphabetical.
            - ``"sum"``: the largest sum first. Requires ``sum_of``.
            - The name of one of your groups, for example ``"Placebo"``: most subjects
              in this group first.
            - The name of a numeric column of your data: the smallest value first.
            - A list of these, for example ``["Placebo", "alphabet"]``: the second rule
              breaks ties of the first.
            - A dictionary with a rule for each column, for example ``{"RACE":
              "subjects"}``.
        ascending: Direction of ``sort``, as in `ts.counts`: ``True`` for the smallest
            number first or A to Z, ``False`` for the opposite. Default: the direction
            that ``sort`` describes.
        at_least: Shows only categories that reach this frequency in at least one group:
            a percent, ``at_least="5%"``, or a number of subjects, ``at_least=10``. The
            other percentages do not change. A note states the limit.
        others: Label of a row that combines the categories excluded by ``at_least``,
            for example ``others="Other"``.
        sum_of: Column to add up, such as a cost, for example ``sum_of="cost"``. Each
            row then shows the sum of this column and its percent of the total. Not
            available together with ``weights``.
        unit: What one row of ``data`` is, if you want to summarize all rows and not one
            row for each subject, for example ``unit="events"``. The mean, n and the
            percentages then refer to the events, and N in the heading stays the number
            of subjects. Requires ``id``. The word is used in the notes.
        levels: Order and names of the values of a column, for the rows, the groups and
            the blocks. A value that you list is always shown, with 0 if nobody has it.
            A value that you do not list is excluded, and a note counts it.
            - A list sets the order, for example ``{"SEX": ["M", "F"]}``.
            - A dictionary also renames, for example ``{"SEX": {"Women": "F", "Men":
              "M"}}``. The new name comes first, then the value in the data.
            - A list on the right combines values, for example ``{"RACE": {"White":
              "White", "Another": ["Black", "Asian"]}}``.
        pool: Adds a column that combines groups, for example ``pool={"Any dose": ["Low
            Dose", "High Dose"]}``. The original groups stay in the table. To replace
            them, use ``levels``.
        total: Adds a column with all subjects at the right. ``True`` labels it "Total";
            a string is your own heading.
        percent_of: Denominator of the percentages.
            - ``"known"``: the subjects of the group with a value.
            - ``"group"``: all subjects of the group, which is the N in the heading.
            - ``"row"``: all subjects of the row, so that the groups of a row add up to
              100%.
        known: Adds a row above the categories with the number of subjects who have a
            value. ``True`` labels it "n"; a string is your own label, such as
            ``known="Assessed"``. A list names the columns that get the row, for example
            ``known=["RACE"]``. Default: no such row.
        missing: Label of the row that counts missing values. The row appears only if
            values are missing. Default: categories have the row "Missing", and for a
            numeric column without ``n`` in the table a note counts them. ``True``: a
            numeric column has the row too, also below ``n``. ``False``: no such row,
            only a note. A list names the columns that get the row, for example
            ``missing=["RACE"]``.
        missing_column: Adds a column with the number of subjects without a value for
            each variable, over all groups. It replaces the rows and notes that count
            them. ``True`` labels it "Missing"; a string is your own heading.
        across: Places statistics or categories in columns of their own below each
            group. Default: everything is in rows.
            - ``"stats"``: one column for each statistic, such as n, mean and SD.
            - ``"levels"``: one column for each category, such as women and men. All
              ``columns`` must be categories.
        labels: Labels for your columns, for example ``labels={"AGE": "Age (years)"}``.
            Names that the table does not use are ignored. Not needed if the data frame
            has its labels in ``data.attrs["labels"]``.
        id: Column that identifies the subject. Required if a subject has several rows,
            or if you use ``out_of``. The table then counts subjects, not rows.
        out_of: Data frame with all subjects, one row each. Use it if ``data`` does not
            contain every subject, or does not contain the groups. N and the groups are
            then taken from this data frame.
        weights: Column with the survey weight of each row, that is, how many people it
            represents. The results then estimate the whole population. Select rows with
            ``where`` instead of filtering the data frame first, because the standard
            errors need the full sample.
        strata: Column with the survey strata: the parts of the population that were
            sampled separately. It affects intervals and p-values, not the estimates.
        clusters: Column with the primary sampling units of a survey, such as schools or
            towns.
        confidence: Confidence level of the intervals, between 0 and 1. For example,
            ``confidence=0.90`` gives 90% intervals. It has an effect only if the table
            shows an interval, for example with ``.stats("mean (ci)")``.

    Returns:
        A `Result`, the table. ``.stats()`` and ``.precision()`` change its cells, and
        ``.compare()`` and ``.p_values()`` compare the groups.

    Raises:
        InputError: A column, a group or a value does not exist, a subject has two rows,
            or two parameters do not fit together.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame(
        ...     {"arm": ["A", "A", "B", "B"], "age": [61, 70, 58, 66]}
        ... )
        >>> ts.summary(people, ["age"], by="arm").stats("mean (sd)").cell(
        ...     "age, mean (SD)", "A"
        ... )
        '65.5 (6.36)'
    """
    table, people = one_table(
        data, id=id, by=by, out_of=out_of, where=where, levels=levels, pool=pool,
        total=total, labels=labels, survey=(weights, strata, clusters),
    )  # fmt: skip
    question = ask(
        "summary", table, people, id=id, within=within, levels=levels,
        confidence=confidence, columns=columns, flags=flags, percent_of=percent_of,
        known=known, missing=missing, missing_column=missing_column, across=across,
        sort=sort, ascending=ascending, at_least=at_least, others=others,
        sum_of=sum_of, unit=unit,
    )  # fmt: skip
    return Result(make, question, Look())


@dataclass(frozen=True)
class Item:
    """One thing to describe."""

    name: str
    label: str
    kind: str
    """``"numbers"``, ``"categories"``, ``"flag"`` or ``"date"``."""
    levels: tuple[Level, ...] = ()
    hit: Mask | None = None
    known: Mask | None = None
    needs: tuple[str, ...] = ()
    """Columns that must have a value."""
    tested: tuple[Level, ...] = ()
    """The categories of a test: also those that ``at_least=`` hides."""


def make(ask: Ask, look: Look) -> Board:
    """Fill the board."""
    look = _look_of_sums(ask, look)
    board = ask.board(look)
    items, left_out = ask.once("items", lambda: _items(ask))
    for why, names in left_out.items():
        if names:
            board.note(f"Not summarized ({why}): {', '.join(names)}.")
    across = ask.options["across"]
    if across is not None:
        one_of(across, ("stats", "levels"), "across")
    one_of(ask.options["percent_of"], BASES, "percent_of")
    missing_line(ask)
    check_rows_above(ask)
    if unit := _checked_unit(ask):
        board.note(f"n = number of {unit}.")
    if known_line(ask) and items and all(item.kind == "flag" for item in items):
        raise InputError(
            "known= counts the subjects with a value in a column, and this table has "
            "only flags=. Leave known= out, or name a column."
        )
    if not items:
        why = "; ".join(f"{w}: {', '.join(n)}" for w, n in left_out.items() if n)
        raise InputError(
            "Name at least one column, or a line with flags=."
            + (f" Left out, because {why}." if why else "")
        )
    _check_order(ask, items)
    if across == "levels":
        _levels_across(ask, board, look, items)
        _add_missing_column(ask, board)
        _note_sums(ask, board, look, items)
        return board
    counts = _heading(ask, board)
    if across == "stats":
        inner = dict.fromkeys(
            p.label(ask.confidence)
            for block in ask.blocks()
            for item in items
            for rows in [None, *(one.mask for one in item.levels)]
            for p in _patterns(ask, look, item, ask.behind(block, rows))
        )
        board.columns = columns_for(ask.groups, counts, [(x, x) for x in inner])
    else:
        board.columns = columns_for(ask.groups, counts)
    _add_missing_column(ask, board)
    board.heads = ["Characteristic", ""]
    if ask.within and len(items) == 1 and items[0].kind in ("numbers", "date"):
        board.heads = [items[0].label]
        board.stub = items[0].label  # its rows say only "Mean"
    others, joined = others_of(ask), False
    for block in ask.blocks():
        if block.labels:
            board.block_heading(block)
        for item in items:
            if item.kind == "categories":
                own = tuple(block_levels(ask, block, [*item.levels], item.name))
                item = _in_order(ask, block, replace(item, levels=own, tested=own))
                joined |= others in {one.label for one in item.levels} - {None}
            _item(ask, board, look, block, item, alone=len(items) == 1)
    note_empty(ask, board, check_flags(ask.options["flags"]))
    note_least(board, ask, joined)
    _note_sums(ask, board, look, items)
    _note_lost(ask, board, look, items)
    return board


def _checked_unit(ask: Ask) -> str | None:
    """What one row of the data is, if rows are summarized and not subjects."""
    unit = unit_of(ask)
    if unit is None:
        return None
    if ask.people.id is None:
        raise InputError(
            f"unit={unit!r} summarizes all rows of a subject. Name the column with the "
            "subject, id=, so that N stays the number of subjects."
        )
    if ask.options["sum_of"] is not None:
        raise InputError("sum_of= adds up all rows already. Leave unit= out.")
    if ask.people.weights is not None:
        raise InputError(f"unit={unit!r}: weights= is about people, not about rows.")
    return unit


def _shows_n(ask: Ask, look: Look, item: Item) -> bool:
    """Has this thing a row with the number of subjects with a value?"""
    if item.kind == "categories":
        return known_line(ask, item.name) is not None
    behind = ask.behind(ask.blocks()[0])
    return any("n" in p.names for p in _patterns(ask, look, item, behind))


def _note_lost(ask: Ask, board: Board, look: Look, items: Sequence[Item]) -> None:
    """Who has no row at all in another table, and which values are not numbers."""
    counted = ask.options.get("known") and all(_shows_n(ask, look, i) for i in items)
    if (gone := _without_row(ask)) and not counted:
        verb = "has" if gone == 1 else "have"
        board.note(f"{many(gone, 'subject')} {verb} no row in the data.")
    for item in items:
        if item.kind == "numbers":
            ask.check_numbers(board, item.name, item.label)


def _without_row(ask: Ask) -> int:
    """The subjects of the groups who are not in the data."""
    if ask.same_table or unit_of(ask):  # a subject without an event is no gap
        return 0
    everybody = np.any([g.members for g in ask.groups], axis=0)
    everybody[ask.rows.subject[ask.rows.subject >= 0]] = False
    return int(everybody.sum())


def _heading(ask: Ask, board: Board) -> dict[str, int]:
    """The N of every group."""
    weights = ask.people.weights
    if weights is None:
        return {g.key: g.count for g in ask.groups}
    keys = [g.key for g in ask.groups]
    groups = dict(zip(keys, ask.rows.groups, strict=True))
    board.note(weights.note(groups))
    return {key: weights.heading(rows) for key, rows in groups.items()}


# ---- what is described


def _patterns(ask: Ask, look: Look, item: Item, behind: Any) -> tuple[Pattern, ...]:
    """The cells of this thing. A statistic that does not fit stops with help."""
    numbers = item.kind in ("numbers", "date")
    kind = "numbers" if numbers else "categories"
    found = look.patterns(kind, item.name, behind) or ()
    check_words(ask.people.weights, found)
    if item.kind == "date":
        wrong = {p: [s.name for s in p.slots if not _of_dates(s.name)] for p in found}
        fit = tuple(p for p in found if p.slots and not wrong[p])
        if len(fit) < len(found) and look.names_column(item.name):
            words = [word for p in found for word in wrong[p]]
            raise InputError(
                f".stats(): {words[0] if words else 'your function'!r} does not fit, "
                f"because {item.name} holds dates. Use n, mean, median, q1, q3, min "
                "and max."
            )
        return fit or (read("min, max"),) * bool(found)
    if not numbers:
        return cells_of(ask, found, item)
    from .stat.numbers import WORDS

    for p in found:
        for slot in p.slots:
            own = ("N", "missing percent", *UNWEIGHTED, *WORDS)
            if slot.base not in own and not PERCENTILE.fullmatch(slot.base):
                _check_of_columns(slot.base)
                help = " Write .stats(categories=...)." * (slot.base in COUNTED)
                raise InputError(
                    f".stats(): {slot.base!r} in {p.text!r} does not fit "
                    f"{item.name}, a column of numbers.{help}"
                )
            if slot.base in ("q1", "q3") and slot.name != slot.base:
                raise InputError(
                    f".stats(): {slot.base!r} in {p.text!r} has no interval here. "
                    "Leave 'ci' out behind it, or use 'median (ci)'."
                )
    return found


def _of_dates(name: str) -> bool:
    return name in DATES or PERCENTILE.fullmatch(name) is not None


def cells_of(ask: Ask, found: tuple[Pattern, ...], item: Item) -> tuple[Pattern, ...]:
    """The cells of categories, or of a line that counts a condition."""
    name = item.name
    only_counts(found, name, ask.options.get("sum_of"))
    if ask.options["percent_of"] == "row" and any(
        p.has(["cumulative percent"]) for p in found
    ):
        raise InputError(no_same_whole("row"))
    if item.kind == "categories":
        return found
    # A line of its own, such as "Married", has nothing above it to add
    fit = tuple(p for p in found if not p.has(CUMULATIVE))
    if found and not fit:
        raise InputError(
            f".stats(): a cumulative number adds up the categories of a column, and "
            f"{name} is one line alone. Write a cell for it, .stats({{{name!r}: "
            '"n (%)"}), or name its values in levels=.'
        )
    return fit


def no_same_whole(base: Any) -> str:
    return (
        ".stats(): a cumulative percent needs the same 100% in every line, and with "
        f"percent_of={base!r} each line has its own. Leave percent_of= out, or show "
        "only 'cumulative n'."
    )


def _check_of_columns(word: str) -> None:
    if word in OF_PAIRS:
        raise InputError(f".stats(): {word!r} is a word of ts.correlations().")
    if word in BOTH_WAYS:
        raise InputError(
            f".stats(): {word!r} is a word of ts.crosstab(). Here percent_of= says "
            "what 100% is."
        )


def only_counts(
    found: tuple[Pattern, ...], name: str, sum_of: str | None = None,
    also: Sequence[str] = (),
) -> tuple[Pattern, ...]:  # fmt: skip
    """Cells of categories. A mean of them stops with help.

    ``also``: more words that this table knows.
    """
    for p in found:
        if p.call is not None:
            raise InputError(
                f".stats(): your function {p.text!r} needs numbers, and {name} "
                "has categories."
            )
        for slot in p.slots:
            if slot.base in SUMS and slot.name == slot.base:
                if sum_of is None:
                    raise InputError(
                        f".stats(): {slot.base!r} in {p.text!r} adds up a column of "
                        'numbers. Say which one: ts.summary(..., sum_of="cost").'
                    )
            elif slot.base not in {*CATEGORIES, *also}:
                _check_of_columns(slot.base)
                raise InputError(
                    f".stats(): {slot.base!r} in {p.text!r} does not fit {name}, which "
                    "has categories. Use n, N, %, cumulative n, cumulative %, events, "
                    "ci."
                )
    return found


def _items(ask: Ask) -> tuple[list[Item], dict[str, list[str]]]:
    data, columns = ask.data, ask.options["columns"]
    flags = check_flags(ask.options["flags"])
    left_out: dict[str, list[str]] = {}
    if columns is None and not flags:
        columns, left_out = _every_column(ask)
    items = [_one(ask, n, t) for n, t in columns_of(ask, columns).items()]
    for text, rules in flags.items():
        known = np.ones(data.count, bool)
        needs = tuple(data.need(name, "flags=") for name in rules)
        if any(asks_for_missing(v) for v in rules.values()):
            needs = ()
        needs = tuple(n for n in needs if not blank_is_no(data, n, rules[n]))
        for name in needs:
            known &= data.codes(name)[0] >= 0
        hit = data.where(rules, "flags=")
        items.append(Item(text, text, "flag", hit=hit, known=known, needs=needs))
    return items, left_out


def _one(ask: Ask, name: str, label: str) -> Item:
    data = ask.data
    if name in ask.levels or not (data.is_number(name) or data.is_date(name)):
        if data.is_yes_no(name) and name not in ask.levels:
            codes, values = data.codes(name)
            hit = np.array([v is True for v in values] + [False])[codes]
            return Item(name, label, "flag", hit=hit, known=codes >= 0, needs=(name,))
        levels = tuple(levels_of(data, name, ask.levels))
        few = name in ask.levels or ask.options.get("at_least") is not None
        if len(levels) > MANY and not few:
            if all(_ISO.match(one.label) for one in levels):
                raise InputError(
                    f"{name} holds dates as text. Convert them first: pd.to_datetime("
                    f"data[{name!r}]), or .str.to_date() in Polars."
                )
            raise InputError(
                f"{name} has {len(levels)} different values, too many for a table. "
                "Name the ones to show in levels=, or use ts.counts()."
            )
        # A line for empty values that somebody asked for is a category like others.
        needs = () if any(one.hits[-1] for one in levels) else (name,)
        return Item(name, label, "categories", levels, needs=needs)
    kind = "date" if data.is_date(name) else "numbers"
    return Item(name, label, kind, needs=(name,))


def known_of(item: Item, codes: Any) -> Mask:
    """The rows that have a category. An empty value has one if ``levels=`` names it."""
    out: Mask = codes >= 0
    if any(one.hits[-1] for one in (*item.levels, *item.tested)):
        out = np.ones(len(codes), bool)
    return out


def _every_column(ask: Ask) -> tuple[list[str], dict[str, list[str]]]:
    data = ask.data
    used = {*ask.people.by, *ask.within, ask.people.id, ask.options["id"]}
    if ask.people.weights is not None:
        used |= {*ask.people.weights.words}
    show: list[str] = []
    differs: list[str] = []
    empty: list[str] = []
    for name in data.names:
        if name in used or _only_orders(data, name):
            continue
        codes, values = data.codes(name)
        filled = int((codes >= 0).sum())
        text = not (data.is_number(name) or data.is_date(name) or name in ask.levels)
        many = min(MANY, max(10, 0.9 * filled))
        if not values:
            empty.append(name)
        elif (text and (len(values) > many or len(values) == filled > 2)) or (
            name not in ask.levels and _numbers_the_rows(data, name)
        ):
            differs.append(name)
        else:
            show.append(name)
    return show, {"nearly all values differ": differs, "no values": empty}


def _only_orders(data: Data, name: str) -> bool:
    """Is this ``AGEGR1N``, the numbers that only sort the texts of ``AGEGR1``?"""
    return any(
        data.number_column(text, values=False) == name
        and not data.is_number(text)
        and data.partner(text) is not None
        for text in data.names
    )


def _numbers_the_rows(data: Data, name: str) -> bool:
    """Is it the number of a patient, and not a measurement?

    Every row has another whole number, and the name says it, or they are 1, 2, 3 and so
    on.
    """
    values = data.codes(name)[1]
    if not data.is_number(name) or not len(values) == data.count > 2:
        return False
    if any(v != v // 1 for v in values):
        return False
    if names_people(name):
        return True
    return len(values) >= 10 and max(values) - min(values) == len(values) - 1


# ---- the order of the categories


@dataclass(frozen=True)
class _Line:
    """A category with its counts, to put it in order."""

    level: Level
    n: Mapping[str, float]
    out_of: Mapping[str, float]
    events: Mapping[str, float]

    @property
    def label(self) -> str:
        return self.level.label

    @property
    def rows(self) -> Mask:
        return self.level.mask


def _check_order(ask: Ask, items: Sequence[Item]) -> None:
    """``sort=``, ``at_least=`` and ``others=`` are for categories."""
    options = ask.options
    names = [item.name for item in items if item.kind == "categories"]
    others_of(ask)
    least_of(options["at_least"])
    if options["ascending"] is not None and options["sort"] is None:
        raise InputError(
            "ascending= needs sort=, for example "
            'sort="subjects", ascending=True: fewest subjects first.'
        )
    asked = [w for w in ("sort", "at_least") if options[w] is not None]
    if not asked:
        return
    if not names:
        raise InputError(
            f"{asked[0]}= is for columns with categories, and this table has none."
        )
    if options["across"] == "levels":
        raise InputError(
            f'{asked[0]}= is about lines, and with across="levels" the categories '
            "stand beside each other. Say in levels= which ones, and in which order."
        )
    check_sort(ask, names)
    if options["sort"] is None:
        return
    if not isinstance(options["sort"], Mapping) and all(n in ask.levels for n in names):
        raise InputError(
            f"sort=: levels= says the order of {names[0]} already. To sort it all the "
            f"same, write sort={{{names[0]!r}: {options['sort']!r}}}."
        )
    for name in names:
        words_of(ask, name, SUMS[:1])


def _in_order(ask: Ask, block: Block, item: Item) -> Item:
    """The categories as they print: sorted, and without the rare ones."""
    sort, least = ask.options["sort"], least_of(ask.options["at_least"])
    if sort is None and least is None:
        return item
    masks = _group_masks(ask, block)
    known = known_of(item, ask.data.codes(item.name)[0])
    lines = []
    for one in item.levels:
        n, out_of, events = {}, {}, {}
        for g in ask.groups:
            share = _share(ask, block, g, masks, one.mask, known, item.needs)
            if share[3] is not None:
                _, n[g.key], out_of[g.key] = share[3](("n",), ask.confidence)
                events[g.key] = n[g.key]
            else:
                n[g.key], out_of[g.key], events[g.key] = share[:3]
        lines.append(_Line(one, n, out_of, events))
    own = isinstance(sort, Mapping) and item.name in sort
    if own or (sort is not None and item.name not in ask.levels):
        if own or not isinstance(sort, Mapping):
            words = words_of(ask, item.name, SUMS[:1])

            def amount(line: _Line) -> float:
                return sum(
                    _amount(ask, masks[g.key] & line.rows) for g in ask.groups
                )

            def place(line: _Line) -> list[Any]:
                how = [
                    turned(amount(line), up is True)
                    if word == "sum"
                    else weight(ask, line, word, up)
                    for word, up in words
                ]
                return [bool(line.level.hits[-1]), how, natural(line.label)]

            lines.sort(key=place)
    levels = tuple(line.level for line in lines)
    if least is None:
        return replace(item, levels=levels)
    others = others_of(ask)
    some = [
        line.level
        for line in lines
        if frequent(ask, line.n, line.out_of.__getitem__, least)
        and line.label != others
    ]
    if others is None:
        return replace(item, levels=tuple(some))
    rare = [one for one in levels if one not in some]
    if rare:
        hits = np.any([one.hits for one in rare], axis=0)
        some.append(Level(others, hits, rare[0].codes))
    return replace(item, levels=tuple(some), tested=tuple(some))


# ---- the sums of ``sum_of=``


def _look_of_sums(ask: Ask, look: Look) -> Look:
    """With ``sum_of=`` a cell shows the sum if nothing else is written."""
    name = ask.options["sum_of"]
    if name is None:
        return look
    if ask.people.weights is not None:
        raise InputError(
            "sum_of= does not work with weights=. In a survey the weights say how many "
            "people a row stands for: take the sum of the column itself, "
            f'.stats({{{name!r}: "sum"}}).'
        )
    ask.data.need(name, "sum_of=")
    ask.once("amounts", lambda: ask.data.floats(name, "sum_of="))
    return replace(
        look, defaults={"categories": "sum (percent of sum)", **look.defaults}
    )


def _amount(ask: Ask, rows: Mask) -> float:
    """The sum of these rows, exact to the last digit."""
    x = ask.memo["amounts"][rows]
    return math.fsum(x[~np.isnan(x)])


def _note_sums(ask: Ask, board: Board, look: Look, items: Sequence[Item]) -> None:
    name = ask.options["sum_of"]
    if name is None:
        return
    text = ask.data.label(name)
    if not any(
        p.has(SUMS)
        for item in items
        if item.kind not in ("numbers", "date")
        for block in ask.blocks()
        for p in _patterns(ask, look, item, ask.behind(block))
    ):
        board.note(
            f"No cell shows the sum of {text}. Write "
            '.stats(categories="sum (percent of sum)").'
        )
        return
    board.note(f"Sum = total of {text}.")
    inside = np.any([*ask.rows.groups], axis=0)
    if (gone := inside & np.isnan(ask.memo["amounts"])).any():
        who = ask.who(gone, records=True)
        board.note(f"Excluded from the sums: {who} with missing {in_text(text)}.")


# ---- one thing


def _item(
    ask: Ask, board: Board, look: Look, block: Block, item: Item, alone: bool
) -> None:
    patterns = _patterns(ask, look, item, ask.behind(block))
    kind = "numbers" if item.kind in ("numbers", "date") else "categories"
    deep = len(block.labels)
    plain = alone and bool(block.labels) and kind == "numbers"
    if kind == "numbers":
        _numbers(ask, board, block, item, patterns, deep, plain)
    elif item.kind == "flag":
        _flag(ask, board, block, item, patterns, deep)
    else:
        _categories(ask, board, look, block, item, patterns, deep)


def _joined_name(label: str, pattern: Pattern, confidence: float) -> str:
    """``"Age, mean (SD)"``."""
    text = pattern.label(confidence)
    if pattern.own_label is None and text[1:2].islower():
        text = text[0].lower() + text[1:]
    if pattern.own_label is None:
        text = re.sub(r"\bM(in|ax)\b", r"m\1", text)
    return f"{label}, {text}"


def _write_rows(
    ask: Ask,
    board: Board,
    block: Block,
    item: Item,
    patterns: Sequence[Pattern],
    deep: int,
    plain: bool,
    cell: Callable[[Pattern, Group], str],
    source: Source,
    behind: dict[str, Callable[[], Mask]],
    of: Callable[[Pattern], dict[str, Callable[[], Mask]] | None] = lambda _: None,
) -> Row:
    """The rows of one thing that has no levels. Returns its first row."""
    name = f"{block.text}|{item.name}"
    counts = item.kind == "flag"
    if ask.options["across"] == "stats":
        cells = {}
        for g in ask.groups:
            for p in patterns:
                cells[f"{g.key} | {p.label(ask.confidence)}"] = cell(p, g)
        above = board.rows[-1] if board.rows and plain else None
        if above is not None and above.kind == "block" and above.block == block.text:
            deep -= 1
            board.rows.pop()
            item = replace(item, label=above.label)
        line = "" if counts else name
        row = Row(item.label, cells, deep, "value", name, source, behind, line)
        row.said = item.label
        board.rows.append(row)
        return row
    if beside_name(patterns) and not plain:
        text = _joined_name(item.label, patterns[0], ask.confidence)
        cells = {g.key: cell(patterns[0], g) for g in ask.groups}
        line = "" if counts else f"{name}|{patterns[0].text}"
        row = Row(text, cells, deep, "value", name, source, behind, line, item.label)
        board.rows.append(row)
        return row
    first: Row | None = None
    plain = plain or not item.label  # {"AGE": ""} leaves the name out
    if not plain:
        first = Row(item.label, {}, deep, "heading", name, source, said=item.label)
        board.rows.append(first)
        deep += 1
    for p in patterns:
        cells = {g.key: cell(p, g) for g in ask.groups}
        extra = 1 if p.below else 0
        row = Row(
            p.label(ask.confidence), cells, deep + extra, "value", name,
            source.named(p.names), of(p) or behind,
            "" if counts else f"{name}|{p.text}",
        )  # fmt: skip
        board.rows.append(row)
        first = first or row
    if first is None:
        first = Row(item.label, {}, deep, "heading", name, said=item.label)
        board.rows.append(first)
    return first


def _numbers(
    ask: Ask,
    board: Board,
    block: Block,
    item: Item,
    patterns: Sequence[Pattern],
    deep: int,
    plain: bool,
) -> None:
    data = ask.data
    date = item.kind == "date"
    known = data.codes(item.name)[0] >= 0
    x = np.zeros(data.count) if date else data.floats(item.name)
    masks = _group_masks(ask, block)
    _one_row_each(ask, block, item, known)
    key = (item.name, block.text)
    own = ask.once(
        ("places", key), lambda: _print.places([] if date else x[block.mask & known])
    )
    names = sorted({s.name for p in patterns for s in p.slots})
    behind, weights = ask.behind(block), ask.people.weights

    def have(g: Group) -> Have:
        rows = masks[g.key] & known
        if weights is not None:
            values = weights.numbers(
                item.name, x, masks[g.key], known, () if date else names, ask.confidence
            )
            values |= _dates(data, item.name, rows, names) if date else {}
            return Have(values, places=own, methods=SURVEY, confidence=ask.confidence)
        found = ask.once(
            ("numbers", key, g.key, tuple(names), ask.confidence),
            lambda: (
                _dates(data, item.name, rows, names)
                if date
                else describe(x[rows], names, ask.confidence)
            ),
        )
        count = int(rows.sum())
        gone = int(masks[g.key].sum()) - count
        whole = _all_of(ask, block, g, masks[g.key])
        values = found | {
            "n": count, "N": whole, "missing": gone,
            "missing percent": 100 * gone / whole if whole else None,
        }  # fmt: skip
        return Have(
            values, places=own, methods=METHODS, confidence=ask.confidence,
            parts={"missing percent": (gone, whole)},
        )  # fmt: skip

    def cell(p: Pattern, g: Group) -> str:
        return board.write(
            p, have(g), behind, table="summary", column=item.name, within=block.text,
            group=g.key, rows=lambda: x[masks[g.key] & known],
        )  # fmt: skip

    source = Source(
        "numbers",
        lambda g: x[masks[g.key] & known],
        column=item.name,
        within=block.text,
        behind=behind,
        places=own,
        names=tuple(names),
        rows=lambda g: masks[g.key] & known,
        label=item.label,
        weighted=_weighted(ask, "numbers", x, masks, known, item.needs),
    )
    rows_behind = {g.key: _lazy(masks[g.key] & known) for g in ask.groups}
    row = _write_rows(
        ask, board, block, item, patterns, deep, plain, cell, source, rows_behind,
        lambda p: {
            g.key: partial(
                rows_of, data, item.name, p, masks[g.key],
                partial(lambda g: have(g).values, g),
            )
            for g in ask.groups
        },
    )  # fmt: skip
    if weights is None:
        _note_numbers(board, names, x, block.mask & known, item.label, ask.confidence)
    else:
        for text in weights.notes(names, ask.confidence):
            board.note(text)
    if _in_column(ask, board, block, item, known, row):
        return
    # ``n`` tells it too, but who asks for the row gets it.
    asked = ask.options["missing"] is not None and bool(missing_line(ask, item.name))
    if not {"missing", "missing percent", *([] if asked else ["n"])} & set(names):
        # The word "Missing" alone is clear below a heading only.
        alone = beside_name(patterns) and not plain
        below = deep if alone or plain else deep + 1
        _missing(ask, board, block, item, masks, known, below, alone=alone)


def rows_of(
    data: Data, name: str, pattern: Pattern, rows: Mask, found: Callable[[], Any]
) -> Mask:
    """The rows behind a statistic: for "Max" those with this value, not all."""
    codes, values = data.codes(name)
    words = {slot.name for slot in pattern.slots}
    if words and words <= {"missing", "missing percent"}:
        return rows & (codes < 0)
    if not words or not words <= {"min", "max"}:
        return rows & (codes >= 0)
    wanted = {found().get(word) for word in words}
    return rows & np.array([*(v in wanted for v in values), False])[codes]


def _of_level(
    shares: Mapping[tuple[str, str], Share], label: str, g: Group
) -> tuple[int, int]:
    return shares[g.key, label][:2]


def _lazy(mask: Mask) -> Callable[[], Mask]:
    return lambda: mask


def _flag(
    ask: Ask,
    board: Board,
    block: Block,
    item: Item,
    patterns: Sequence[Pattern],
    deep: int,
) -> None:
    assert item.hit is not None and item.known is not None
    masks = _group_masks(ask, block)
    share = {
        g.key: _share(ask, block, g, masks, item.hit, item.known, item.needs)
        for g in ask.groups
    }
    behind = ask.behind(block)

    def cell(p: Pattern, g: Group) -> str:
        have = _have_share(ask, p, share[g.key])
        _add_sums(ask, have, p, g, masks, hit, known)
        return board.write(
            p, have, behind, table="summary",
            column=item.name, within=block.text, group=g.key,
        )  # fmt: skip

    hit, known = item.hit, item.known
    source = Source(
        "share", lambda g: share[g.key][:2], column=item.name, within=block.text,
        behind=behind, rows=lambda g: masks[g.key] & known, hit=hit,
        label=item.label,
        weighted=_weighted(ask, "share", hit, masks, known, item.needs),
    )  # fmt: skip
    rows_behind = {g.key: _lazy(masks[g.key] & hit) for g in ask.groups}
    row = _write_rows(
        ask, board, block, item, patterns, deep, False, cell, source, rows_behind
    )
    _in_column(ask, board, block, item, known, row)
    _note_shares(ask, board, patterns, bool((block.mask & ~item.known).any()))


def _categories(
    ask: Ask,
    board: Board,
    look: Look,
    block: Block,
    item: Item,
    patterns: Sequence[Pattern],
    deep: int,
) -> None:
    masks = _group_masks(ask, block)
    codes = ask.data.codes(item.name)[0]
    known = known_of(item, codes)
    # A sum adds up all rows. Then a subject can be in several categories
    single = ask.options["sum_of"] is None or _has_one_row(ask, block, known)
    if single:
        _one_row_each(ask, block, item, known)
    behind = ask.behind(block)
    name = f"{block.text}|{item.name}"
    shares = {
        (g.key, one.label): _share(ask, block, g, masks, one.mask, known, item.needs)
        for g in ask.groups
        for one in {one.label: one for one in (*item.tested, *item.levels)}.values()
    }
    place = np.full(ask.data.count, -1)
    for i, one in enumerate(item.tested):
        place[one.mask] = i
    table = Source(
        "table",
        lambda g: [shares[g.key, one.label][0] for one in item.tested],
        column=item.name,
        within=block.text,
        behind=behind,
        rows=lambda g: masks[g.key] & known,
        levels=tuple(one.mask for one in item.tested),
        label=item.label,
        weighted=_weighted(ask, "table", place, masks, known, item.needs),
    )
    stats = ask.options["across"] == "stats"
    so_far = np.zeros(ask.data.count, bool)
    text = item.label
    if patterns and len(patterns) == 1 and not stats:
        text = _joined_name(item.label, patterns[0], ask.confidence)
    source = table if single else None
    row = Row(text, {}, deep, "heading", name, source, said=item.label)
    board.rows.append(row)
    if label := known_line(ask, item.name):
        # levels= can give the empty cells a row, and they are no values even so
        value = ask.data.codes(item.name)[0] >= 0
        have = {key: mask & known & value for key, mask in masks.items()}
        _known(ask, board, block, item, have, label, deep + 1)
    in_column = _in_column(ask, board, block, item, known, row)
    for one in item.levels:
        cells: dict[str, str] = {}
        so_far = so_far | one.mask
        used = _patterns(ask, look, item, ask.behind(block, one.mask))
        below = len(used) > 1 and not stats
        source = Source(
            "share", partial(_of_level, shares, one.label), column=item.name,
            level=one.label, within=block.text, behind=behind,
            rows=lambda g: masks[g.key] & known, hit=one.mask, label=item.label,
            weighted=_weighted(ask, "share", one.mask, masks, known, item.needs),
        )  # fmt: skip
        rows_behind = {g.key: _lazy(masks[g.key] & one.mask) for g in ask.groups}

        def cell(p: Pattern, g: Group, one: Level = one, to: Mask = so_far) -> str:
            have = _have_share(ask, p, shares[g.key, one.label])
            _add_lines_above(ask, have, p, block, g, masks, to, known, item.needs)
            _add_sums(ask, have, p, g, masks, one.mask, known)
            return board.write(
                p, have, behind, table="summary", column=item.name, level=one.label,
                within=block.text, group=g.key,
            )  # fmt: skip

        if stats:
            for g in ask.groups:
                for p in used:
                    cells[f"{g.key} | {p.label(ask.confidence)}"] = cell(p, g)
        elif not below and used:
            cells = {g.key: cell(used[0], g) for g in ask.groups}
        board.rows.append(
            Row(one.label, cells, deep + 1, "level", name, source, rows_behind)
        )
        if below:
            for p in used:
                cells = {g.key: cell(p, g) for g in ask.groups}
                label = p.label(ask.confidence)
                board.rows.append(Row(label, cells, deep + 2, "value", name))
    inside = np.any([*masks.values()], axis=0)
    if said := not_shown(ask, item.name, item.tested, inside, item.label, block.text):
        board.note(said)
    share = patterns if ask.options["percent_of"] != "known" else ()
    empty = bool((inside & ~known).any())
    if not in_column:
        _missing(
            ask, board, block, item, masks, known, deep + 1, share=share, above=so_far
        )
    _note_shares(ask, board, patterns, empty, known_line(ask, item.name) is not None)


def _known(
    ask: Ask, board: Board, block: Block, item: Item, have: dict[str, Mask],
    label: str, deep: int,
) -> None:  # fmt: skip
    """The line that counts the subjects with a value."""
    weights = ask.people.weights
    counts = {
        key: weights.heading(mask) if weights else int(mask.sum())
        for key, mask in have.items()
    }
    for key, count in counts.items():
        board.numbers.append(
            {
                "table": "summary", "column": item.name, "within": block.text,
                "group": key, "statistic": "known", "value": count,
                "text": str(count), "count": count,
            }
        )  # fmt: skip
    cells = {key: str(count) for key, count in counts.items()}
    behind = {key: _lazy(mask) for key, mask in have.items()}
    name = f"{block.text}|{item.name}"
    board.rows.append(Row(label, cells, deep, "known", name, None, behind))


def _missing_heading(ask: Ask) -> str | None:
    """The heading of ``missing_column=``, ``None`` if there is to be none."""
    text = ask.options.get("missing_column", False)
    if text is False:
        return None
    if text is not True and (not isinstance(text, str) or not text.strip()):
        raise InputError(
            "missing_column=: write True, or the heading of the column as text, not "
            f"{text!r}."
        )
    said = ask.options["missing"]
    if isinstance(said, str) and said != "Missing":
        raise InputError(
            f"missing={ask.options['missing']!r} names a row, and with missing_column= "
            "there is no such row. Write your heading in missing_column= and leave "
            "missing= out."
        )
    return "Missing" if text is True else text


def _add_missing_column(ask: Ask, board: Board) -> None:
    """The column of ``missing_column=`` stands directly behind the names."""
    text = _missing_heading(ask)
    if text is None:
        return
    if any(c.key == text for c in board.columns):
        raise InputError(
            f"missing_column=: a group is called {text!r} too. Write another heading, "
            'missing_column="Missing, n".'
        )
    board.columns.insert(0, Column(text, text, role="missing", align="all rows"))


def _in_column(
    ask: Ask, board: Board, block: Block, item: Item, known: Mask, row: Row
) -> bool:
    """Write into this row how many subjects have no value, over all groups.

    Is there such a column?
    """
    heading = _missing_heading(ask)
    if heading is None:
        return False
    inside = np.any([*_group_masks(ask, block).values()], axis=0)
    empty = inside & ~known
    if ask.people.weights is not None:
        count = ask.people.weights.heading(empty)
    else:
        count = ask.rows.subjects(inside) - ask.rows.subjects(inside & known)
        if unit_of(ask):
            count = int((inside & ~known).sum())
    cell = board.write(
        read("missing"), Have({"missing": count}), ask.behind(block), table="summary",
        column=item.name, within=block.text,
    )  # fmt: skip
    row.cells = {heading: cell, **row.cells}
    row.behind = {**row.behind, heading: _lazy(empty)}
    return True


def _missing(
    ask: Ask, board: Board, block: Block, item: Item, masks: dict[str, Mask],
    known: Mask, deep: int, *, alone: bool = False, share: Sequence[Pattern] = (),
    above: Mask | None = None,
) -> bool:  # fmt: skip
    """The line that counts empty values. Are there any?

    ``alone``: no heading stands above it, so it says whose values are missing.
    ``share``: they belong to the 100%, so they print like the levels ``above``.
    """
    label = missing_line(ask, item.name)
    if item.kind != "categories" and ask.options["missing"] is None:
        label = None  # nobody asked for this row, so a note is enough
    empty = {key: mask & ~known for key, mask in masks.items()}
    weights = ask.people.weights
    gone = {
        key: weights.heading(mask) if weights else int(mask.sum())
        for key, mask in empty.items()
    }
    if not any(mask.any() for mask in empty.values()):
        return False
    cells = {}
    for g in ask.groups:
        cells[g.key] = str(gone[g.key])
        board.numbers.append(
            {
                "table": "summary", "column": item.name, "within": block.text,
                "group": g.key, "statistic": "missing", "value": gone[g.key],
                "text": str(gone[g.key]), "count": gone[g.key],
            }
        )  # fmt: skip
    stats = ask.options["across"] == "stats"
    if label is None or (stats and not share):
        count = ask.who(np.any([*empty.values()], axis=0))
        some = [g for g in ask.groups if g.kind != "total" and gone[g.key]]
        each = ", ".join(f"{', '.join(g.names)}: {gone[g.key]}" for g in some)
        each = each if ask.people.by else ""
        where = "; ".join(filter(None, (block.text, each)))
        where = f" ({where})" if where else ""
        name = item.label.strip() or item.name
        board.note(f"{name}: missing in {count}{where}.")
        return True
    name = f"{block.text}|{item.name}"
    behind = {key: _lazy(mask) for key, mask in empty.items()}
    text = label
    if alone:
        text = f"{item.label}, {'missing' if label == 'Missing' else label}"
    row = Row(text, cells, deep, "missing", name, None, behind, said=label)
    board.rows.append(row)
    if share:
        row.cells = {}
    for p in share:
        cells = {}
        for g in ask.groups:
            have = _have_share(ask, p, _share(ask, block, g, masks, ~known, known, ()))
            if above is not None:
                to = above | ~known
                _add_lines_above(ask, have, p, block, g, masks, to, known, ())
            _add_sums(ask, have, p, g, masks, ~known, known)
            cells[g.key] = board.write(
                p, have, ask.behind(block, ~known), table="summary", column=item.name,
                level=label, within=block.text, group=g.key,
            )  # fmt: skip
        if stats:
            text = p.label(ask.confidence)
            row.cells |= {f"{key} | {text}": cell for key, cell in cells.items()}
        elif len(share) == 1:
            row.cells = cells
        else:
            board.rows.append(
                Row(p.label(ask.confidence), cells, deep + 1, "value", name)
            )
    return True


# ---- counting


def _group_masks(ask: Ask, block: Block) -> dict[str, Mask]:
    def masks() -> dict[str, Mask]:
        pairs = zip(ask.groups, ask.rows.groups, strict=True)
        return {g.key: rows & block.mask for g, rows in pairs}

    out: dict[str, Mask] = ask.once(("masks", block.text), masks)
    return out


def _all_of(ask: Ask, block: Block, g: Group, rows: Mask) -> int:
    """Everybody of the group in this block."""
    if unit_of(ask) or (ask.same_table and not ask.people.twice):
        return int(rows.sum())
    whole = next(o for o in block.people.groups if o.key == g.key)
    return whole.count


Share = tuple[int, int, int, Any]
"""Subjects, what 100% is, rows, and in a survey what makes the cell."""


def _share(
    ask: Ask, block: Block, g: Group, masks: dict[str, Mask], hit: Mask, known: Mask,
    needs: tuple[str, ...],
) -> Share:  # fmt: skip
    rows = ask.rows
    base = ask.options["percent_of"]
    if ask.people.weights is not None:
        whole = masks[g.key] & (known | (base == "group"))
        if base == "row":
            single = [o for o in ask.groups if o.kind == "single"] or ask.groups
            whole = np.any([masks[o.key] & hit for o in single], axis=0)
        cell = partial(
            ask.people.weights.share, masks[g.key] & hit, whole,
            needs if base == "known" else (),
        )  # fmt: skip
        return 0, 0, 0, cell

    def size(mask: Mask) -> int:
        return int(mask.sum()) if unit_of(ask) else rows.subjects(mask)

    count = size(masks[g.key] & hit)
    events = int((masks[g.key] & hit).sum())
    if base == "group":
        return count, _all_of(ask, block, g, masks[g.key]), events, None
    if base == "row":
        single = [o for o in ask.groups if o.kind == "single"] or ask.groups
        whole = sum(size(masks[o.key] & hit) for o in single)
        return count, whole, events, None
    return count, size(masks[g.key] & known), events, None


def _weighted(
    ask: Ask, kind: str, values: Any, masks: dict[str, Mask], known: Mask,
    needs: tuple[str, ...],
) -> Weighted | None:  # fmt: skip
    """What a comparison needs in a survey."""
    if ask.people.weights is None:
        return None
    base = ask.options["percent_of"] if kind != "numbers" else "known"
    everybody = base == "group" and kind == "share"
    return Weighted(
        ask.people.weights, kind, values,
        (lambda g: masks[g.key]) if everybody else (lambda g: masks[g.key] & known),
        () if everybody else needs, base == "row" and kind == "share",
    )  # fmt: skip


def _have_share(ask: Ask, pattern: Pattern, share: Share) -> Have:
    count, out_of, events, weighted = share
    if weighted is not None:
        values, count, out_of = weighted(pattern.names, ask.confidence)
        return Have(values, count, out_of, methods=SURVEY, confidence=ask.confidence)
    have = share_of(count, out_of, ask.confidence)
    have.values["events"] = events
    return have


def add_up(have: Have, together: float, out_of: float) -> None:
    """The cumulative numbers of a line: it and all lines above, divided once."""
    have.values = {
        **have.values, "cumulative n": together,
        "cumulative percent": 100 * together / out_of if out_of else None,
    }  # fmt: skip
    have.parts = {**have.parts, **dict.fromkeys(CUMULATIVE, (together, out_of))}


def _add_lines_above(
    ask: Ask, have: Have, pattern: Pattern, block: Block, g: Group,
    masks: dict[str, Mask], together: Mask, known: Mask, needs: tuple[str, ...],
) -> None:  # fmt: skip
    """``together``: the rows of this line and of all above it, as they print."""
    if not pattern.has(CUMULATIVE):
        return
    share = _share(ask, block, g, masks, together, known, needs)
    if share[3] is None:
        add_up(have, share[0], share[1])
    else:
        add_up(have, *share[3](("n",), ask.confidence)[1:])


def _add_sums(
    ask: Ask, have: Have, pattern: Pattern, g: Group, masks: dict[str, Mask],
    hit: Mask, known: Mask,
) -> None:  # fmt: skip
    """The sum of ``sum_of=`` in this cell, and its share of the whole."""
    if not pattern.has(SUMS):
        return
    base, x = ask.options["percent_of"], ask.memo["amounts"]
    rows = masks[g.key] & hit
    whole = masks[g.key] & (known | (base == "group"))
    if base == "row":
        single = [o for o in ask.groups if o.kind == "single"] or ask.groups
        whole = np.any([masks[o.key] & hit for o in single], axis=0)
    some = not np.isnan(x[rows]).all() or not rows.any()
    part, total = _amount(ask, rows), _amount(ask, whole)
    have.values["sum"] = part if some else None
    have.values["percent of sum"] = 100 * part / total if some and total else None
    have.parts = {**have.parts, "percent of sum": (part, total)}
    have.amount = ask.options["sum_of"]
    have.places = ask.once("places of the sum", lambda: _print.places(x))


def share_of(count: int, out_of: int, confidence: float) -> Have:
    """n, N, percent and its interval."""
    from .stat.shares import proportion

    low = high = float("nan")
    if out_of:
        found = proportion(count, out_of, confidence=confidence)
        low, high = (
            100 * float(v) for v in (found.conf_low, found.conf_high) if v is not None
        )
    return Have(
        {
            "n": count,
            "N": out_of,
            "percent": 100 * count / out_of if out_of else None,
            "percent ci": (low, high),
        },
        count=count,
        out_of=out_of,
        methods={"percent ci": "Wilson"},
        confidence=confidence,
    )


METHODS = {
    "mean ci": "t interval",
    "sd ci": "chi-square",
    "median ci": "order statistics",
    "geometric mean ci": "t interval on the log scale",
    "q1": "empirical distribution function with averaging",
    "q3": "empirical distribution function with averaging",
    "median": "empirical distribution function with averaging",
}


def describe(x: Any, names: Sequence[str], confidence: float) -> dict[str, Any]:
    """Only what the table needs."""
    from .stat.numbers import calculate

    words = {n.removesuffix(" low").removesuffix(" high") for n in names}
    words = {w for w in words if w not in ("n", "N", "events")}
    words = {w for w in words if not w.startswith("missing")}
    if not len(x) or not words:
        return {}
    return dict(calculate(x, sorted(words), confidence))


def _dates(data: Data, name: str, rows: Mask, names: Sequence[str]) -> dict[str, Any]:
    """The middle of dates is a date again. Without times of day, it is a whole day."""
    values = data.values(name)
    found = [values[i] for i in np.flatnonzero(rows)]
    if not found:
        return {}
    first, day = min(found), dt.timedelta(days=1)
    x = np.asarray([(value - first) / day for value in found])
    whole = bool((x == np.floor(x)).all())
    words = [n for n in names if _of_dates(n) and n not in ("min", "max")]

    def date(days: float) -> Any:
        if whole:
            return first + math.floor(days) * day
        return first + dt.timedelta(seconds=round(days * 86400))

    middle = {k: date(v) for k, v in describe(x, words, 0.95).items() if k in words}
    return {"min": first, "max": max(found), **middle}


def _has_one_row(ask: Ask, block: Block, known: Mask) -> bool:
    """Has no subject two rows with a value in one group of this block?"""
    for rows in ask.rows.groups:
        found = ask.rows.subject[rows & block.mask & known]
        if len(np.unique(found)) < len(found):
            return False
    return True


def _one_row_each(ask: Ask, block: Block, item: Item, known: Mask) -> None:
    """A mean needs one value for each subject."""
    if ask.people.id is None or (ask.same_table and not ask.people.twice):
        return
    if unit_of(ask):
        return
    for g, rows in zip(ask.groups, ask.rows.groups, strict=True):
        found = ask.rows.subject[rows & block.mask & known]
        kinds, counts = np.unique(found, return_counts=True)
        if len(counts) and counts.max() > 1:
            who = text_of(
                ask.people.table.codes(str(ask.people.id))[1][
                    int(kinds[counts.argmax()])
                ]
            )
            more = " in both groups" if g.kind == "joined" else ""
            unit = ' If each row is an event of its own, write unit="events".'
            raise InputError(
                f"{item.name}: subject {who!r} has {int(counts.max())} values{more}"
                f"{f' ({block.text})' if block.text else ''}. Keep one row for each "
                "subject: use where=, or make a block for each value with within=."
                + unit * ("unit" in ask.options)
            )


# ---- notes


def _is(count: int) -> str:
    return "is" if count == 1 else "are"


def no_logarithm(values: Any) -> str:
    """Why a geometric mean cannot be calculated. Empty if all values are above 0."""
    zero, negative = int((values == 0).sum()), int((values < 0).sum())
    said = [f"{many(zero, 'value')} {_is(zero)} 0"] if zero else []
    if negative:
        count = str(negative) if zero else many(negative, "value")
        said.append(f"{count} {_is(negative)} negative")
    return f"{' and '.join(said)}; the logarithm is not defined." if said else ""


def _note_numbers(
    board: Board,
    names: Sequence[str],
    x: Any,
    rows: Mask,
    label: str,
    confidence: float,
) -> None:
    if any(n.startswith("geometric") for n in names):
        if said := no_logarithm(x[rows]):
            board.note(f"{label}: {said}")
    level = ci(confidence)
    if any(n.startswith("mean ci") for n in names):
        board.note(f"{level} for means: t interval.")
    if any(n.startswith("sd ci") for n in names):
        board.note(f"{level} for SDs: chi-square distribution.")
    if any(n.startswith("median ci") for n in names):
        board.note(f"{level} for medians: order statistics (distribution-free).")
    if any(n.startswith("geometric mean ci") for n in names):
        board.note(f"{level} for geometric means: t interval on the log scale.")


def _note_shares(
    ask: Ask, board: Board, patterns: Sequence[Pattern], missing: bool,
    counted: bool = False,
) -> None:  # fmt: skip
    """``counted``: a row of the table shows how many subjects have a value."""
    base = ask.options["percent_of"]
    if not missing and not ask.same_table:
        missing = _without_row(ask) > 0 and any(
            name == "N" or "percent" in name for p in patterns for name in p.names
        )
    if missing and base == "known" and not counted:
        who = unit_of(ask) or "subjects"
        board.note(f"Percentages are based on {who} with a non-missing value.")
    if missing and base == "group" and ask.options.get("missing_column"):
        board.note(
            f"Percentages are based on all {unit_of(ask) or 'subjects'} of the group, "
            "also those with a missing value."
        )
    if base == "row":
        who = unit_of(ask) or "subjects"
        board.note(f"Percentages are based on all {who} in the row.")
    if any(s.name.startswith("percent ci") for p in patterns for s in p.slots):
        if ask.people.weights is not None:
            board.note(*ask.people.weights.notes(["percent ci"], ask.confidence))
            return
        board.note_percent_ci(ask.confidence)


# ---- answers as columns


def _levels_across(ask: Ask, board: Board, look: Look, items: list[Item]) -> None:
    if any(i.kind != "categories" for i in items):
        raise InputError('across="levels" needs columns with categories.')
    labels = list(dict.fromkeys(one.label for i in items for one in i.levels))
    counts = _heading(ask, board)
    board.columns = columns_for(ask.groups, counts, [(x, x) for x in labels])
    for block in ask.blocks():
        if block.labels:
            board.block_heading(block)
        masks = _group_masks(ask, block)
        for item in items:
            known = known_of(item, ask.data.codes(item.name)[0])
            if ask.options["sum_of"] is None:
                _one_row_each(ask, block, item, known)
            inside = np.any([*masks.values()], axis=0)
            if said := not_shown(
                ask, item.name, item.levels, inside, item.label, block.text
            ):
                board.note(said)
            behind = ask.behind(block)
            patterns = _patterns(ask, look, item, behind)
            text = {p: p.label(ask.confidence) for p in patterns}
            for p in patterns:
                cells = {}
                for g in ask.groups:
                    so_far = np.zeros(ask.data.count, bool)
                    for one in item.levels:
                        needs, so_far = item.needs, so_far | one.mask
                        share = _share(ask, block, g, masks, one.mask, known, needs)
                        have = _have_share(ask, p, share)
                        _add_lines_above(
                            ask, have, p, block, g, masks, so_far, known, needs
                        )
                        _add_sums(ask, have, p, g, masks, one.mask, known)
                        cells[f"{g.key} | {one.label}"] = board.write(
                            p, have, behind, table="summary",
                            column=item.name, level=one.label, within=block.text,
                            group=g.key,
                        )  # fmt: skip
                label = item.label if len(patterns) == 1 else f"{item.label}, {text[p]}"
                row = Row(label, cells, len(block.labels), "value", "all")
                board.rows.append(row)
                if p is patterns[0]:
                    _in_column(ask, board, block, item, known, row)
            _note_shares(ask, board, patterns, bool((block.mask & ~known).any()))
