"""``ts.describe``: a quick look at a whole table, or at one column in full."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
from copy import copy
from dataclasses import dataclass, replace
from functools import cached_property, partial
from typing import Any, Literal

import narwhals.stable.v2 as nw
import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from . import _print, _summary
from ._ask import Ask, ask, columns_of, one_table
from ._board import Board, Column, Have, Row
from ._data import Data, Mask, text_of
from ._errors import InputError, nearest
from ._groups import Rows, _order, levels_of, many, natural
from ._order import directions, frequent, least_of, least_text, turned
from ._result import Result
from ._steps import Look
from ._summary import MANY, METHODS, _note_numbers, _numbers_the_rows
from ._summary import describe as numbers_of
from ._words import PERCENTILE, Pattern

CELLS = (
    "n", "missing (missing %)", "mean (sd)", "min", "median (q1, q3)", "max",
    "distinct", "most frequent",
)  # fmt: skip
"""The columns of the table, if nothing is written."""
NUMBERS, CATEGORIES, DATES = "Numbers", "Categories", "Dates"
YES_NO, LISTS = "True or false", "Lists"
KINDS = (NUMBERS, CATEGORIES, DATES, YES_NO, LISTS)
COUNTS = ("n", "N", "missing", "missing percent")
SEVEN = ("mean", "sd", "min", "q1", "median", "q3", "max")
MOMENTS = (*SEVEN, "sum", "se", "variance", "cv", "skewness", "kurtosis")
PERCENTS = (1, 5, 10, 25, 50, 75, 90, 95, 99)
IN_FULL = {
    "numbers": (
        "n", "missing", "mean", "sd", "min", "p1", "p5", "p10", "q1", "median", "q3",
        "p90", "p95", "p99", "max",
    ),
    "categories": ("n", "percent", "cumulative n", "cumulative percent"),
}  # fmt: skip
"""The cells of one column alone."""
ENDS = 5
"""So many of the lowest and of the highest values are shown."""
SHOWN, LONG = 3, 30
"""So many of the most frequent values stand in a cell, and so long is each at most."""


def describe(
    data: IntoDataFrame,
    columns: str | Sequence[str] | Mapping[str, str] | None = None,
    *,
    by: str | Sequence[str] | None = None,
    where: Mapping[str, Any] | None = None,
    sort: Literal["missing", "alphabet"] | None = None,
    ascending: bool | None = None,
    at_least: int | str | None = None,
    levels: Mapping[str, Any] | None = None,
    pool: Mapping[str, Sequence[str]] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
    confidence: float = 0.95,
) -> Result:
    """Give an overview of all columns of a data frame, or show one column in detail.

    Use it to get to know new data. For a table with a column for each group, use
    `ts.summary`.

    Args:
        data: Data frame to describe. Every row counts, even if a subject has several.
        columns: Columns to describe. Default: all columns, with one row each.
            - One column in detail, for example ``"RACE"``. For a category, the table
              shows each value with its count, its percent and the cumulative numbers.
              For a numeric column, it shows the percentiles.
            - A list of columns, for example ``["AGE", "SEX"]``, with one row for each.
              The row label is the label of the column, or its name.
            - A dictionary with your own labels, for example ``{"AGE": "Age (years)"}``.
        by: Column that defines the groups, for example the treatment. The table then
            has one row for each group below each column of the data. For a single
            column in detail, the groups are side by side. Two columns also work, for
            example ``by=["TRT01A", "SEX"]``.
        where: Selects rows of the data, for example ``where={"SEX": "F"}``, ``{"AGE":
            ">=65"}``, or ``{"WEIGHTBL": None}`` for empty cells. Default: all rows.
        sort: Order of the columns. One of ``"missing"`` or ``"alphabet"``.
        ascending: Direction of ``sort``, as in `ts.counts`: ``True`` for the smallest
            number first or A to Z, ``False`` for the opposite. Default: the direction
            that ``sort`` describes.
        at_least: Shows only columns with this many missing values in at least one
            group, for example ``at_least=1`` for one value, ``at_least="5%"`` for 5% of
            the rows. A note states the limit.
        levels: Order, names and combined values, as in ``ts.summary``:
            ``{"SEX": {"Women": "F", "Men": "M"}}``. A numeric column that you name here
            is treated as a category. It also sets the order of the groups.
        pool: Adds a row that combines groups, for example ``pool={"Any dose": ["Low
            Dose", "High Dose"]}``. Requires ``by``.
        total: Adds a row with all subjects below the groups. ``True`` labels it
            "Total"; a string is your own label.
        labels: Labels for your columns, for example ``labels={"AGE": "Age (years)"}``.
            Not needed if the data frame has labels already.
        confidence: Confidence level of the intervals, between 0 and 1. For example,
            ``confidence=0.90`` gives 90% intervals. It has an effect only if you ask
            for an interval, for example with ``.stats("mean (ci)")``.

    Returns:
        A `Result`. ``.stats()`` selects its columns. ``.tables`` contains the numbers
        as data frames: ``"value counts"``, ``"numbers"``, ``"percentiles"``,
        ``"extremes"``, ``"categories"``, ``"dates"`` and ``"missing"``.

    Raises:
        InputError: A column does not exist, or a parameter has a value that is not
            allowed.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"age": [61, 70, None], "sex": ["F", "M", "F"]})
        >>> look = ts.describe(people)
        >>> look.cell("sex", "Most frequent")
        'F (2), M (1)'
        >>> look.cell("age", "Missing (missing %)")
        '1 (33.3)'
        >>> ts.describe(people, "sex").cell("sex > F", "All | Cumulative %")
        '66.7'
    """
    table, people = one_table(
        data, id=None, by=by, out_of=None, where=where, levels=levels, pool=pool,
        total=total, labels=labels,
    )  # fmt: skip
    question = ask(
        "describe", table, people, levels=levels, confidence=confidence,
        columns=columns, sort=sort, ascending=ascending, at_least=at_least,
    )  # fmt: skip
    return Result(make, question, look_of(Look()))


def look_of(look: Look) -> Look:
    """The columns of this question.

    The cells that somebody chose before are for other tables.
    """
    stats = ("numbers", "categories", "stats by column")
    kept = tuple(step for step in look.steps if step.kind not in stats)
    return Look(kept, {"numbers": CELLS})


# ---- one column


@dataclass(frozen=True)
class Item:
    """One column of the data."""

    ask: Ask
    name: str
    label: str
    kind: str

    @cached_property
    def known(self) -> Mask:
        if self.kind == LISTS:
            return np.array([v is not None for v in self.ask.data.values(self.name)])
        out: Mask = self.ask.data.codes(self.name)[0] >= 0
        return out

    @cached_property
    def floats(self) -> Any:
        return self.ask.data.floats(self.name)

    @cached_property
    def places(self) -> _print.Places:
        if self.kind != NUMBERS:
            return _print.Places(0, 1)
        return _print.places(self.floats[np.any(self.ask.rows.groups, axis=0)])

    @cached_property
    def lines(self) -> list[tuple[str, Any]]:
        """The values in their order, each with the numbers of its codes."""
        data, name = self.ask.data, self.name
        values = data.codes(name)[1]
        if name not in self.ask.levels and not data.is_yes_no(name):
            spot = {v: i for i, v in enumerate(values)}
            order = [v for v in _order(data, name, values) if v in spot]
            return [(text_of(v), [spot[v]]) for v in order]
        found = [
            (one.label, np.flatnonzero(one.hits[:-1]))
            for one in levels_of(data, name, self.ask.levels)
        ]
        named = {int(i) for _, own in found for i in own}
        rest = [i for i in range(len(values)) if i not in named]
        return [x for x in found if len(x[1])] + [
            (text_of(values[i]), [i]) for i in rest
        ]

    def missing(self, rows: Mask) -> tuple[int, int]:
        return int((rows & ~self.known).sum()), int(rows.sum())

    def counts(self, rows: Mask) -> Any:
        """How often each different value stands in these rows."""
        codes, values = self.ask.data.codes(self.name)
        return np.bincount(codes[rows & self.known], minlength=len(values))

    def frequent(self, rows: Mask) -> list[tuple[str, int]]:
        """The values that these rows have, the most frequent first."""
        counts = self.counts(rows)
        found = [(text, int(counts[own].sum())) for text, own in self.lines]
        return sorted((x for x in found if x[1]), key=lambda x: -x[1])

    def values(self, rows: Mask, names: Sequence[str]) -> dict[str, Any]:
        """Every number of a cell, by its word."""
        gone, whole = self.missing(rows)
        out: dict[str, Any] = {
            "n": whole - gone, "N": whole, "missing": gone,
            "missing percent": 100 * gone / whole if whole else None,
        }  # fmt: skip
        if self.kind != LISTS:
            out["distinct"] = int((self.counts(rows) > 0).sum())
        if whole == gone:
            return out
        here = rows & self.known
        if self.kind == NUMBERS:
            own = [name for name in names if name not in out]
            out |= numbers_of(self.floats[here], own, self.ask.confidence)
        elif self.kind == DATES:
            both = np.flatnonzero(self.counts(rows))
            days = [self.ask.data.codes(self.name)[1][i] for i in both]
            out |= {"min": min(days), "max": max(days)}
        elif self.kind != LISTS:
            out["most frequent"] = _most_frequent(self.frequent(rows))
        return out


def _most_frequent(found: Sequence[tuple[str, int]]) -> str:
    """``"White (230), Black (23), Asian (1)"``."""
    if len(found) > 1 and found[0][1] == 1:
        return "all different"
    shown = [
        f"{text if len(text) <= LONG else text[: LONG - 1].rstrip() + '…'} ({count})"
        for text, count in found[:SHOWN]
    ]
    return ", ".join([*shown, *["..."] * (len(found) > SHOWN)])


def _kind(data: Data, name: str, named: Mapping[str, Any]) -> str:
    try:
        data.codes(name)
    except InputError:
        return LISTS
    if data.is_yes_no(name):
        return YES_NO
    if name in named:
        return CATEGORIES
    if data.is_date(name):
        return DATES
    if data.is_number(name) and not _numbers_the_rows(data, name):
        return NUMBERS
    return CATEGORIES


def _items(ask: Ask) -> tuple[list[Item], int]:
    """The columns, and how many the data have."""
    data, said = ask.data, ask.options["columns"]
    names = columns_of(ask, said)
    if not names:
        names = {n: data.label(n) for n in data.names if n not in ask.people.by}
    items = [Item(ask, n, t, _kind(data, n, ask.levels)) for n, t in names.items()]
    return items, len(data.names)


def _chosen(ask: Ask, items: list[Item]) -> list[Item]:
    """What ``at_least=`` leaves over, in the order of ``sort=``."""
    sort, least = ask.options["sort"], least_of(ask.options["at_least"])
    groups = {g.key: rows for g, rows in zip(ask.groups, ask.rows.groups, strict=True)}
    if least is not None:
        kept = []
        for item in items:
            gone = {key: item.missing(rows) for key, rows in groups.items()}
            n = {key: x[0] for key, x in gone.items()}
            if frequent(ask, n, lambda key, gone=gone: gone[key][1], least):  # type: ignore[misc]
                kept.append(item)
        items = kept
    up = directions(ask.options["ascending"], 1)[0]
    if sort is None:
        if up is not None:
            raise InputError(
                'ascending= needs sort=, for example sort="missing", ascending=True: '
                "fewest missing values first."
            )
        return sorted(items, key=lambda item: KINDS.index(item.kind))
    if sort == "alphabet":
        return sorted(
            items, key=lambda item: turned(natural(item.label), up is not False)
        )
    if sort == "missing":
        inside = np.any([*groups.values()], axis=0)
        return sorted(
            items, key=lambda item: turned(item.missing(inside)[0], up is True)
        )
    raise InputError(
        f"sort=: {sort!r} is not known. "
        + nearest(sort, ["missing", "alphabet"], "Known are")
    )


# ---- the cells


def _fits(pattern: Pattern, kind: str) -> bool:
    """Has a column of this kind all numbers of the cell?"""
    from .stat.numbers import WORDS

    if pattern.call is not None:
        return kind == NUMBERS
    words = {*COUNTS} | ({"distinct"} if kind != LISTS else set())
    if kind == NUMBERS:
        words |= {*WORDS}
    elif kind == DATES:
        words |= {"min", "max"}
    elif kind != LISTS:
        words |= {"most frequent"}
    return all(
        s.base in words or (kind == NUMBERS and PERCENTILE.fullmatch(s.base))
        for s in pattern.slots
    )


def _patterns(ask: Ask, look: Look, item: Item) -> list[Pattern]:
    """The cells that this column can have."""
    behind = ask.behind(ask.blocks()[0])
    found = look.patterns("numbers", item.name, behind) or ()
    fit = [p for p in found if _fits(p, item.kind)]
    if look.names_column(item.name) and len(fit) < len(found):
        wrong = next(p for p in found if p not in fit)
        raise InputError(
            f".stats(): {wrong.text!r} does not fit {item.name}. {_help(item.kind)}"
        )
    return fit


def _help(kind: str) -> str:
    more = {
        NUMBERS: "mean, sd, median, min, max and the other words of numbers",
        CATEGORIES: "distinct, most frequent",
        YES_NO: "distinct, most frequent",
        DATES: "min, max, distinct",
        LISTS: "nothing more",
    }
    return f"It has n, N, missing, missing %, {more[kind]}."


def _check_cells(ask: Ask, look: Look, items: Sequence[Item]) -> None:
    """A word that somebody wrote and that no column has."""
    if any(step.kind == "categories" for step in look.steps):
        raise InputError(
            ".stats(categories=): in ts.describe() each column has one line. Write "
            '.stats(["n", "missing %", "most frequent"]). For a line for each '
            "category use ts.summary()."
        )
    if not any(step.kind == "numbers" for step in look.steps):
        return
    behind = ask.behind(ask.blocks()[0])
    for p in look.patterns("numbers", None, behind) or ():
        if any(_fits(p, item.kind) for item in items):
            continue
        if any(_fits(p, kind) for kind in KINDS):
            raise InputError(
                f".stats(): {p.text!r} does not fit any of the columns that are shown."
            )
        raise InputError(
            f".stats(): {p.text!r} is not for ts.describe(). Use n, missing, missing "
            "%, distinct, most frequent, and for numbers mean, sd, median, "
            "min, max. How often each value occurs: ts.describe(data, "
            f'"{items[0].name if items else "sex"}").'
        )


# ---- the table


def make(ask: Ask, look: Look) -> Board:
    """Fill the board."""
    if ask.within:
        raise InputError(
            "within= does not work in ts.describe(). For a line for each group below "
            f"each column write by={ask.within[0]!r}."
        )
    items, count = ask.once("items", lambda: _items(ask))
    alone = isinstance(ask.options["columns"], str)
    if alone and _fits_in_full(items[0]):
        return _in_full(ask, look, items[0])
    board = ask.board(look)
    shown: list[Item] = ask.once("chosen", lambda: _chosen(ask, items))
    _check_cells(ask, look, items)
    cells = {item.name: _patterns(ask, look, item) for item in shown}
    labels = dict.fromkeys(
        p.label(ask.confidence) for own in cells.values() for p in own
    )
    said = look.patterns("numbers", None, ask.behind(ask.blocks()[0])) or ()
    first = [p.label(ask.confidence) for p in said]  # in the order that was written
    for text in [x for x in dict.fromkeys(first) if x in labels] + [
        x for x in labels if x not in first
    ]:
        board.columns.append(Column(text, text, align=_align(text, cells, ask)))
    if any(c.align == "left" for c in board.columns):
        board.page = {"font_size": 8, "margins": 0.5}  # text beside many numbers
    _size(ask, board, len(items), count)
    kinds = {item.kind for item in shown}
    parts = ask.options["sort"] is None and len({i.kind for i in items}) > 1
    board.heads = [*["Kind"] * parts, "Column", ", ".join(ask.people.by)]
    last = None
    for item in shown:
        if parts and item.kind != last:
            board.rows.append(Row(item.kind, indent=0, kind="outer"))
            last = item.kind
        _line(ask, board, item, cells[item.name], int(parts))
    if not shown:
        text = "No column has so many missing values" if items else "No columns"
        board.rows.append(Row(text, {}, 0, "empty"))
    _notes(ask, board, shown, cells, kinds)
    board.tables |= ask.once("tables", lambda: _tables(ask, items, alone))
    return board


def _fits_in_full(item: Item) -> bool:
    """Has it few enough values to print them all? Days and lists keep one line."""
    if item.kind in (DATES, LISTS):
        return False
    return item.kind == NUMBERS or 0 < len(item.lines) <= MANY


def _in_full(ask: Ask, look: Look, item: Item) -> Board:
    """One column alone, printed as `ts.summary` does, for a quick check."""
    for word in ("sort", "ascending", "at_least"):
        if ask.options.get(word) is not None:
            raise InputError(
                f"{word}= is for the overview of several columns. For one column, set "
                "the order and the choice of its values with levels=, or use "
                f"ts.summary(..., {word}=...)."
            )
    categories = item.kind != NUMBERS
    options = {
        "columns": {item.name: item.label}, "flags": None, "percent_of": "known",
        "missing": False, "across": "stats" if categories else None, "sort": None,
        "ascending": None,
        "at_least": None, "others": None, "sum_of": None, "id": None,
    }  # fmt: skip

    def plain() -> Ask:
        """Every row counts, also if a subject has several."""
        people, each = copy(ask.people), np.arange(ask.data.count)
        people.id, people.table = None, ask.data
        people.subject, people.count = each, len(each)
        people.groups = [
            replace(g, members=rows)
            for g, rows in zip(ask.groups, ask.rows.groups, strict=True)
        ]
        rows = Rows(people, ask.data, each, ask.rows.groups)
        levels = dict(ask.levels)
        if categories and item.name not in levels:
            if ask.data.is_yes_no(item.name):
                levels[item.name] = {"Yes": True, "No": False}
            elif ask.data.is_number(item.name):  # the number of a patient is a name
                levels[item.name] = ask.data.codes(item.name)[1]
        return replace(
            ask, people=people, rows=rows, levels=levels, options=options, memo={}
        )

    board = _summary.make(ask.once("in full", plain), replace(look, defaults=IN_FULL))
    inside = np.any([*ask.rows.groups], axis=0)
    if categories and not item.missing(inside)[0]:
        board.note(f"{item.label}: no missing values.")
    if not categories and (values := np.sort(item.floats[inside & item.known])).size:
        low, high = (
            ", ".join(_print.rounded(float(v), item.places.data) for v in some)
            for some in (values[:ENDS], values[::-1][:ENDS])
        )
        board.note(f"{many(len(np.unique(values)), 'distinct value')}.")
        board.note(f"Lowest: {low}.")
        board.note(f"Highest: {high}.")
    board.tables |= ask.once("tables", lambda: _tables(ask, [item], True))
    return board


def _size(ask: Ask, board: Board, shown: int, count: int) -> None:
    """The first lines: how many rows and columns."""
    inside = np.any([*ask.rows.groups], axis=0)
    board.rows.append(Row(f"Rows: {int(inside.sum())}", kind="size"))
    if ask.people.by:
        for g, rows in zip(ask.groups, ask.rows.groups, strict=True):
            text = f"{', '.join(g.names)}: {int(rows.sum())}"
            board.rows.append(Row(text, indent=1, kind="size"))
    all_of = shown + sum(name in ask.data.names for name in ask.people.by) == count
    picked = ask.options["columns"] is not None and not all_of
    said = f"{shown} of {count}" if picked else str(count)
    board.rows.append(Row(f"Columns: {said}", kind="size"))


def _line(
    ask: Ask, board: Board, item: Item, patterns: Sequence[Pattern], deep: int
) -> None:
    """One column: a line, or with ``by=`` a line for each group."""
    names = tuple(sorted({s.name for p in patterns for s in p.slots}))
    grouped = bool(ask.people.by)
    if grouped:
        board.rows.append(Row(item.label, {}, deep, "heading", item.name))
    for g, rows in zip(ask.groups, ask.rows.groups, strict=True):
        key = ("describe", item.name, g.key, names)
        values = ask.once(key, partial(item.values, rows, names))
        have = Have(
            values, places=item.places, methods=METHODS, confidence=ask.confidence,
            parts={"missing percent": (values["missing"], values["N"])},
        )  # fmt: skip
        cells = {}
        for p in patterns:
            if not values["n"] and not _fits(p, LISTS) and p.names != ("distinct",):
                continue  # nobody has a value, so there is nothing to say
            cells[p.label(ask.confidence)] = board.write(
                p, have, ask.behind(ask.blocks()[0]), table="describe",
                column=item.name, group=g.key,
                rows=lambda rows=rows: item.floats[rows & item.known],  # type: ignore[misc]
            )  # fmt: skip
        label = ", ".join(g.names) if grouped else item.label
        behind = {c.key: _lazy(rows) for c in board.columns}
        board.rows.append(
            Row(
                label,
                cells,
                deep + grouped,
                "column",
                item.name,
                None,
                behind,
                line="dates" if item.kind == DATES else "",
            )
        )


def _align(label: str, cells: Mapping[str, Sequence[Pattern]], ask: Ask) -> str:
    """Text stands at the left. Days do not line up with numbers. Counts always do."""
    own = [p for x in cells.values() for p in x if p.label(ask.confidence) == label]
    if any("most frequent" in p.names for p in own):
        return "left"
    return "" if any({"min", "max"} & {*p.names} for p in own) else "all rows"


def _lazy(rows: Mask) -> Callable[[], Mask]:
    return lambda: rows


def _notes(
    ask: Ask, board: Board, shown: Sequence[Item],
    cells: Mapping[str, Sequence[Pattern]], kinds: set[str],
) -> None:  # fmt: skip
    if by := [n for n in ask.people.by if ask.options["columns"] is None]:
        text = " and ".join(ask.data.label(n) for n in by if n in ask.data.names)
        if text:
            board.note(f"Not described: {text} (defines the groups).")
    if (least := ask.options["at_least"]) is not None:
        what = (
            f"{least_text(least)} missing values"
            if isinstance(least, str)
            else many(least, "missing value")
        )
        where = " in any group" if ask.people.by else ""
        board.note(f"Columns with at least {what}{where} are shown.")
    inside = np.any([*ask.rows.groups], axis=0)
    for item in shown:
        names = {s.name for p in cells[item.name] for s in p.slots}
        if item.kind == DATES and names & {"min", "max"}:
            board.note("Dates: min = first date, max = last date.")
        if item.kind == NUMBERS:
            _note_numbers(
                board, sorted(names), item.floats, inside & item.known, item.label,
                ask.confidence,
            )  # fmt: skip


# ---- .tables


def _tables(
    ask: Ask, items: Sequence[Item], alone: bool = False
) -> dict[str, dict[str, Any]]:
    """Collect the numbers behind the table, not rounded, by kind of column.

    ``alone``: a single column in detail, so its values are counted in any case.
    """
    groups = [*zip(ask.groups, ask.rows.groups, strict=True)]
    made: dict[str, list[dict[str, Any]]] = {name: [] for name in _WHAT}
    words = (*MOMENTS, *(f"p{p}" for p in PERCENTS))
    for item in items:
        for g, rows in groups:
            v = item.values(rows, words)
            who = {"column": item.name, "label": item.label, "group": g.key}
            gone = {"n": v["n"], "missing": v["missing"]}
            gone["missing_percent"] = v["missing percent"]
            made["missing"].append(who | {"kind": item.kind, "rows": v["N"]} | gone)
            different = {"distinct": v.get("distinct")}
            if item.kind == NUMBERS:
                moments = {k: v.get(k) for k in MOMENTS}
                made["numbers"].append(who | gone | moments | different)
                made["percentiles"] += [
                    who | {"percent": p, "value": v.get(f"p{p}")} for p in PERCENTS
                ]
                ends = np.sort(item.floats[rows & item.known])
                for end, some in (("lowest", ends), ("highest", ends[::-1])):
                    made["extremes"] += [
                        who | {"end": end, "value": float(x)} for x in some[:ENDS]
                    ]
            elif item.kind == DATES:
                ends = {
                    k: _day(v.get(w)) for k, w in (("first", "min"), ("last", "max"))
                }
                made["dates"].append(who | gone | ends | different)
            elif item.kind != LISTS:
                text, often = (*item.frequent(rows), (None, None))[0]
                own = {"most_frequent": text, "most_frequent_n": often}
                made["categories"].append(who | gone | different | own)
            if item.kind != LISTS and (alone or item.kind in (CATEGORIES, YES_NO)):
                made["value counts"] += [who | x for x in _counts(item, rows, alone)]
    return {
        name: {"what": _WHAT[name][0], "rows": rows, "schema": _SCHEMA[name]}
        | {"sas": _WHAT[name][1], "r": _WHAT[name][2]}
        for name, rows in made.items()
        if rows
    }


def _day(value: Any) -> str | None:
    return None if value is None else text_of(value)


def _counts(item: Item, rows: Mask, alone: bool) -> Iterator[dict[str, Any]]:
    """Every value with its count, and the counts added up. The empty cells last."""
    from .stat.shares import frequencies

    counts = item.counts(rows)
    if not alone and len(counts) > 1 and counts.max(initial=0) <= 1:
        return  # an id: every row has another value
    found = [(text, int(counts[own].sum())) for text, own in item.lines]
    out = frequencies([n for _, n in found], int(counts.sum())).more
    columns = (out["n"], out["percent"], out["cumulative n"], out["cumulative percent"])
    for (text, _), n, percent, so_far, share in zip(found, *columns, strict=True):
        yield {
            "level": text, "n": n, "percent": percent, "cumulative_n": so_far,
            "cumulative_percent": share,
        }  # fmt: skip
    if gone := item.missing(rows)[0]:
        yield {"level": None, "n": gone}


_WHAT = {
    "numbers": ("Columns of numbers, not rounded", "Summary", ""),
    "percentiles": ("Percentiles of the numbers", "Quantiles", ""),
    "extremes": (f"The {ENDS} lowest and highest values", "ExtremeObs", ""),
    "categories": ("Columns of categories, and of true and false", "NLevels", ""),
    "dates": ("Columns of dates, as year-month-day", "", ""),
    "missing": ("How many values are missing, every column", "", ""),
    "value counts": (
        "Every value with its count, and last the empty cells",
        "OneWayFreqs", "",
    ),
}  # fmt: skip
_WHO = {"column": nw.String(), "label": nw.String(), "group": nw.String()}
_GONE = {"n": nw.Int64(), "missing": nw.Int64(), "missing_percent": nw.Float64()}
_SCHEMA: dict[str, dict[str, Any]] = {
    "numbers": _WHO
    | _GONE
    | dict.fromkeys(MOMENTS, nw.Float64())
    | {"distinct": nw.Int64()},
    "percentiles": _WHO | {"percent": nw.Int64(), "value": nw.Float64()},
    "extremes": _WHO | {"end": nw.String(), "value": nw.Float64()},
    "categories": _WHO
    | _GONE
    | {"distinct": nw.Int64()}
    | {"most_frequent": nw.String(), "most_frequent_n": nw.Int64()},
    "dates": _WHO
    | _GONE
    | {"first": nw.String(), "last": nw.String(), "distinct": nw.Int64()},
    "missing": _WHO | {"kind": nw.String(), "rows": nw.Int64()} | _GONE,
    "value counts": _WHO
    | {"level": nw.String(), "n": nw.Int64(), "percent": nw.Float64()}
    | {"cumulative_n": nw.Int64(), "cumulative_percent": nw.Float64()},
}
