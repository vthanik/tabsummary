"""``ts.crosstab``: one category against another, such as a laboratory shift."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import partial
from typing import TYPE_CHECKING, Any, Literal

import narwhals.stable.v2 as nw
import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from ._ask import (
    Ask,
    Block,
    ask,
    block_levels,
    check_rows_above,
    listed,
    missing_line,
    named,
    one_table,
)
from ._board import Board, Column, Have, Row
from ._compare import Source
from ._counts import Extreme, _chosen, _cut_whole, _extreme
from ._data import Mask, text_of
from ._errors import InputError, one_of, warn
from ._groups import SINGLE, Group, Level, levels_of, many, not_shown
from ._over_time import tell_apart
from ._result import Result
from ._steps import Look
from ._summary import add_up, no_same_whole, only_counts, share_of
from ._words import BOTH_WAYS, CUMULATIVE, Pattern, read, shown

if TYPE_CHECKING:
    from ._subject_data import SubjectData

BASES = ("group", "known", "row")
SUMS = ("first row", "last row", "first column", "last column")


def crosstab(
    data: IntoDataFrame,
    rows: str | Mapping[str, str],
    columns: str | Mapping[str, str],
    *,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    out_of: IntoDataFrame | SubjectData | None = None,
    within: str | Sequence[str] | Mapping[str, str] | None = None,
    where: Mapping[str, Any] | None = None,
    levels: Mapping[str, Any] | None = None,
    highest: str | None = None,
    lowest: str | None = None,
    total: bool | str | Mapping[str, str] = False,
    percent_of: str | Sequence[str] = "group",
    missing: bool | str | Sequence[str] = "Missing",
    place: Literal["beside", "below"] = "beside",
    pool: Mapping[str, Sequence[str]] | None = None,
    labels: Mapping[str, str] | None = None,
    confidence: float = 0.95,
) -> Result:
    """Cross-tabulate two categories, such as the laboratory range at two visits.

    Each cell shows the number and percent of subjects. Each subject is counted in one
    cell. If a subject has several rows, select one with ``where``, ``highest`` or
    ``lowest``, otherwise an error is raised.

    Args:
        data: Data frame with both categories, usually with one row for each subject. If
            a subject has several rows, also pass ``id``.
        rows: Column whose values are the rows, for example ``rows="BNRIND"``. A
            dictionary sets your own heading, for example ``rows={"BNRIND":
            "Baseline"}``. A column that only ``out_of`` has, such as the treatment,
            prints N behind its values.
        columns: Column whose values are the columns. Written as in ``rows``, for
            example ``columns={"ANRIND": "Week 8"}``.
        by: Column that defines the groups, for example the treatment. Each group gets
            its own table, with N in the heading. A list of two columns gives two levels
            of headings. Default: one table with all subjects.
        id: Column that identifies the subject. Required if a subject has several rows,
            or if you use ``out_of``. The table then counts subjects, not rows.
        out_of: Data frame with all subjects, one row each. Use it if ``data`` does not
            contain every subject, or does not contain the groups. N and the groups are
            then taken from this data frame.
        within: Column that splits the table into blocks, one below the other, for
            example one for each laboratory test, with ``within="PARAM"``. A list nests
            the blocks. A dictionary, ``{"PARAM": "Test"}``, also names the column above
            the rows.
        where: Selects rows of ``data``, for example ``where={"AVISIT": "Week 8"}``. If
            you name several columns, all conditions must be true. Default: all rows.
        levels: Order and names of the values of a column, for ``rows``, ``columns``,
            ``by`` and ``within``. A value that you list is always shown, with 0 if
            nobody has it. A value that you do not list is excluded, and a note counts
            it.
            - A list sets the order, for example ``{"ANRIND": ["LOW", "NORMAL",
              "HIGH"]}``.
            - A dictionary also renames, for example ``{"ANRIND": {"Low": "LOW", "High":
              "HIGH"}}``. The new name comes first, then the value in the data.
            - A list on the right combines values, for example ``{"ANRIND": {"Not high":
              ["LOW", "NORMAL"], "High": "HIGH"}}``.
        highest: For subjects with several rows: uses the row with the highest value of
            this column, for example the worst value after baseline, with
            ``highest="ANRIND"``. For text, set the order in ``levels``, from the lowest
            to the highest.
        lowest: Same as ``highest``, but with the lowest value. You can use only one of
            the two.
        total: Adds sums.
            - ``True``: a last row and a last column, both labeled "Total". A string is
              your own label.
            - A dictionary with single sums and your labels, for example ``{"first
              column": "N"}``. You can name "first row", "last row", "first column" and
              "last column".
        percent_of: Denominator of the percentages.
            - ``"group"``: all subjects of the group, also those without a value.
            - ``"known"``: all subjects shown in the table, so that the cells of a group
              add up to 100%.
            - ``"row"``, or the name of the column in ``rows``: the subjects of the same
              row.
            - The name of the column in ``columns``: the subjects of the same column.
            - The name of the column in ``within``: the subjects with a row in the same
              block. With two columns in ``within``, name both.
        missing: Label of the row and the column for missing values. They appear only if
            values are missing. ``False``: neither row nor column; a note then counts
            the rows without a value. A list names the columns that get it, for example
            ``missing=["BNRIND"]``.
        place: Position of the groups in ``by``: ``"beside"`` or ``"below"`` each other.
        pool: Adds a group that combines others, for example ``pool={"Any dose": ["Low
            Dose", "High Dose"]}``. The original groups stay in the table. To replace
            them, use ``levels``.
        labels: Labels for your columns, for example ``labels={"race": "Race of the
            mother"}``. Names that the table does not use are ignored. Not needed if the
            data frame has its labels in ``data.attrs["labels"]``.
        confidence: Confidence level of the intervals, between 0 and 1. For example,
            ``confidence=0.90`` gives 90% intervals. It has an effect only if the cells
            show an interval, for example with ``.stats(categories="% (ci)")``.

    Returns:
        A `Result`, the table. ``.stats()`` and ``.precision()`` change its cells, and
        ``.p_values()`` adds p-values.

    Raises:
        InputError: A column, a group or a value does not exist, a subject has several
            rows and none is selected, or two parameters do not fit together.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> lab = pd.DataFrame(
        ...     {"start": ["Low", "High", "High"], "end": ["High", "High", "Low"]}
        ... )
        >>> table = ts.crosstab(lab, rows="start", columns="end")
        >>> table.stats("n").cell("High", "All | Low")
        '1'
    """
    table, people = one_table(
        data, id=id, by=by, out_of=out_of, where=where, levels=levels, pool=pool,
        total=False, labels=labels,
    )  # fmt: skip
    question = ask(
        "crosstab", table, people, id=id, within=within, levels=levels,
        confidence=confidence, rows=rows, columns=columns, highest=highest,
        lowest=lowest, totals=total, percent_of=percent_of, missing=missing,
        place=place,
    )  # fmt: skip
    return Result(make, question, Look())


_COUNT = read("n")


# ---- what is counted


@dataclass(frozen=True)
class Side:
    """The rows of the table, or its columns."""

    name: str
    label: str
    levels: list[Level]
    """The values that print, then the empty ones."""
    empty: Level | None
    """The line of the empty values, if nobody asked for it."""


@dataclass(frozen=True)
class Place:
    """A line or a column of the table: one value, or the sum of all."""

    label: str
    level: Level | None
    mask: Mask


def _side(ask: Ask, word: str) -> Side:
    given = ask.options[word]
    found = named(given, ask.data, f"{word}=") if given is not None else {}
    if len(found) != 1:
        name = "before" if word == "rows" else "after"
        raise InputError(f'{word}=: name one column, for example {word}="{name}".')
    ((name, label),) = found.items()
    if name in ask.within:
        raise InputError(f"{name} is in {word}= and in within=. Name it once.")
    levels = levels_of(ask.data, name, ask.levels)
    codes, values = ask.data.codes(name)
    if name in ask.levels and len(values) and not any(o.mask.any() for o in levels):
        warn(
            f"levels=: {name} holds none of the values that you name, so every count "
            f"is 0. It holds {', '.join(repr(text_of(v)) for v in values[:8])}."
        )
    text, empty = missing_line(ask, name), None
    if (codes < 0).any() and text is not None and not any(o.hits[-1] for o in levels):
        hits = np.zeros(len(values) + 1, bool)
        hits[-1] = True
        empty = Level(text, hits, codes)
        levels = [*levels, empty]
    return Side(name, label, levels, empty)


@dataclass(frozen=True)
class Grid:
    """The counts of one block."""

    ask: Ask
    block: Block
    rows: Side
    columns: Side
    chosen: Mask
    """The rows of the data that count."""

    def count(self, g: Group, row: Place | None, column: Place | None) -> int:
        return self.ask.rows.subjects(self.behind(g, row, column))

    def behind(self, g: Group, row: Place | None, column: Place | None) -> Mask:
        which = [o.key for o in self.ask.groups].index(g.key)
        out = self.ask.rows.groups[which] & self.chosen
        for one in (row, column):
            out = out if one is None else out & one.mask
        return out

    def places(self, side: Side, first: str | None, last: str | None) -> list[Place]:
        """What prints of one side. The sum is of what prints, not of all."""
        found = [Place(one.label, one, one.mask) for one in side.levels]
        sums = [
            [] if x is None else [Place(x, None, np.any([p.mask for p in found], 0))]
            for x in (first, last)
        ]
        return [*sums[0], *found, *sums[1]]

    def is_whole(self, row: Place, column: Place) -> bool:
        """Is this sum the 100% of its own line, or of its own column?"""
        base = self.ask.options["percent_of"]
        return (column.level is None and base in ("row", self.rows.name)) or (
            row.level is None and base == self.columns.name
        )

    def add_both_ways(
        self, have: Have, g: Group, row: Place, column: Place, all_of: Mask
    ) -> None:
        """The same count as a percent of its line, and of its column."""
        whole = Place("", None, all_of)
        for word, out_of in zip(
            BOTH_WAYS,
            (self.count(g, row, whole), self.count(g, whole, column)),
            strict=True,
        ):
            n = have.count or 0
            have.values[word] = 100 * n / out_of if out_of else None
            have.parts = {**have.parts, word: (n, out_of)}

    def out_of(self, g: Group, row: Place, column: Place, all_of: Mask) -> int:
        """What 100% is in this cell. ``all_of``: everybody in the table."""
        base = self.ask.options["percent_of"]
        if base == "group":
            people = self.block.people.groups
            return next(o.count for o in people if o.key == g.key)
        whole = Place("", None, all_of)
        if base in ("row", self.rows.name):
            return self.count(g, row, whole)
        if base == self.columns.name:
            return self.count(g, whole, column)
        if base == "known":
            return self.count(g, whole, None)
        return self.count(g, None, None)


def _chosen_rows(ask: Ask, block: Block, rows: Side, columns: Side) -> Mask:
    """One row for each subject, or as many as are alike."""
    inside = block.mask & np.any(ask.rows.groups, axis=0)
    subject = ask.rows.subject
    single = [
        mask
        for g, mask in zip(ask.groups, ask.rows.groups, strict=True)
        if g.kind == SINGLE or not ask.people.by
    ]
    key = np.full(ask.data.count, -1)
    for i, mask in enumerate(single):  # in a crossover each period has its own worst
        key[mask & inside] = i if ask.people.moving else 0
    extreme = _extreme(ask, {rows.name: "", columns.name: ""})
    where = np.flatnonzero(inside)
    if extreme is not None:
        inside = inside & _chosen(extreme, key, subject, ask.people.count)
        where = np.flatnonzero(inside)
        pair = np.stack([_codes_of(rows), _codes_of(columns)])[:, where]
        own = np.stack([key[where], subject[where], *pair])
        where = where[np.unique(own, axis=1, return_index=True)[1]]
    who = np.stack([key[where], subject[where]])
    kinds, counts = np.unique(who, axis=1, return_counts=True)
    if len(counts) and counts.max() > 1:
        _stop(ask, block, rows, columns, where, kinds[1][counts.argmax()], extreme)
    return inside


def _codes_of(side: Side) -> Any:
    """For each row of the data its place among the levels, -1 without one."""
    out = np.full(len(side.levels[0].codes), -1) if side.levels else np.array([])
    for i, one in enumerate(side.levels):
        out[one.mask] = i
    return out


def _stop(
    ask: Ask,
    block: Block,
    rows: Side,
    columns: Side,
    where: Any,
    who: int,
    extreme: Extreme | None,
) -> None:
    subject = ask.rows.subject
    name = text_of(ask.people.table.codes(str(ask.people.id))[1][int(who)])
    place = f" at {', '.join(block.labels)}" if block.labels else ""
    own = where[subject[where] == who]
    start = f"Subject {name!r} has {many(len(own), 'row')}{place}"
    if extreme is not None:
        side = columns if extreme.column == rows.name else rows
        codes, values = ask.data.codes(side.name)
        kinds = {text_of(values[c]) if c >= 0 else "empty" for c in codes[own]}
        raise InputError(
            f"{start} with the same {extreme.column} but several {side.name} "
            f"({', '.join(sorted(kinds))}). Keep one with where=."
        )
    help = f"count the worst one, highest={columns.name!r}"
    found = tell_apart(ask, where, subject[where], rows.name, columns.name)
    if found is not None and not found.each:
        help += f", or keep one with {found.where}"
    elif found is not None:
        blocks = [*ask.within, found.name]
        help += (
            f", choose one with {found.where}, or show each "
            f"in a block of its own, within={blocks if ask.within else found.name!r}"
        )
    raise InputError(
        f"{start}, so it would stand in several cells. Say which one counts: {help}."
    )


# ---- the table


def make(ask: Ask, look: Look) -> Board:
    """Fill the board."""
    options, board = ask.options, ask.board(look)
    one_of(options["place"], ("beside", "below"), "place")
    rows, columns = _side(ask, "rows"), _side(ask, "columns")
    if rows.name == columns.name:
        raise InputError("rows= and columns= name the same column. Name two.")
    _check_base(ask, rows, columns)
    check_rows_above(ask)
    for word in ("highest", "lowest"):
        ask.data.need(options[word], f"{word}=") if options[word] is not None else None
    if options["highest"] == rows.name or options["lowest"] == rows.name:
        raise InputError(
            f"highest=: {rows.name} stands in the rows. Name the column of the values "
            f"after the start, here {columns.name!r}."
        )
    sums = _sums(options["totals"])
    grids = ask.once("grids", lambda: [*_grids(ask, rows, columns)])
    beside = options["place"] == "beside"
    shown = _shown_columns(grids, columns, sums)
    board.columns = _columns(ask, _says_cells(ask, look, columns), shown, beside)
    board.stub = rows.label if ask.within else ""
    board.heads = [rows.label]
    board.tables["cells"] = {
        "what": "All cells and totals with counts and percentages, not rounded",
        "rows": [], "schema": _schema(ask, rows, columns), "sas": "CrossTabFreqs",
    }  # fmt: skip
    for grid in grids:
        _write_grid(board, look, grid, shown, sums, beside)
    if not any(r.cells for r in board.rows):
        board.rows = [Row("No values", {}, 0, "empty")]
    _notes(ask, board, look, grids, rows, columns)
    return board


def _sums(total: Any) -> dict[str, str]:
    """Where a sum stands, and its name."""
    if isinstance(total, bool | str):
        text = "Total" if total is True else total
        return {"last row": text, "last column": text} if text else {}
    if not isinstance(total, Mapping) or not all(
        isinstance(x, str) for x in total.values()
    ):
        raise InputError(
            "total=: write True, or the name of the sum as text. For one sum alone: "
            'total={"first column": "N"}.'
        )
    for place in total:
        if place not in SUMS:
            raise InputError(
                f"total=: {place!r} is not a place. Write {', '.join(map(repr, SUMS))}."
            )
    return dict(total)


def _check_base(ask: Ask, rows: Side, columns: Side) -> None:
    base = ask.options["percent_of"]
    several = isinstance(base, list | tuple)
    if ask.within and {*(base if several else [base])} == {*ask.within}:
        ask.options["percent_of"] = (*ask.within,)  # every later step reads it again
        return
    if base in ask.within:
        raise InputError(
            f"percent_of=: a block has one {' and one '.join(ask.within)}. Name them "
            f"all: percent_of={[*ask.within]}."
        )
    known = [*BASES, rows.name, columns.name]
    if base not in known:
        raise InputError(
            f"percent_of=: {base!r} does not fit. Write 'group' (everybody in the "
            "group), 'known' (everybody in the table), 'row' (the same line) or "
            f"{columns.name!r} (the same column)."
        )


def _grids(ask: Ask, rows: Side, columns: Side) -> Iterator[Grid]:
    for block in ask.blocks():
        chosen = _chosen_rows(ask, block, rows, columns)
        yield Grid(ask, block, rows, columns, chosen)


def _shown_columns(grids: list[Grid], side: Side, sums: Mapping[str, str]) -> list[str]:
    """All blocks have the same columns. An empty value needs one if there is any."""
    empty = side.empty
    lost = empty is not None and not any((g.chosen & empty.mask).any() for g in grids)
    found = [one.label for one in side.levels if not (lost and one is empty)]
    names = [sums[x] for x in ("first column", "last column") if x in sums]
    if both := {x for x in names if x in found or names.count(x) > 1}:
        raise InputError(
            f"{min(both)!r} is a value of {side.name} too, or the name of two sums. "
            'Give the sum another name: total="All".'
        )
    return [*names[: "first column" in sums], *found, *names["first column" in sums :]]


def _says_cells(ask: Ask, look: Look, side: Side) -> Side:
    """The columns with what the cells show: "Last value, n (%)"."""
    every = next((ask.behind(block) for block in ask.blocks()), None)
    found = (every and look.patterns("categories", side.name, every, True)) or ()
    text = found[0].label(ask.confidence) if len(found) == 1 else ""
    if not text or text in side.label:
        return side
    return replace(side, label=f"{side.label}, {text}")


def _columns(ask: Ask, side: Side, shown: list[str], beside: bool) -> list[Column]:
    if not beside:
        return [Column(x, x, (side.label,)) for x in shown]
    out = []
    for g in ask.groups:
        above = (*g.names[:-1], f"{g.names[-1]}\nN = {g.count}")
        spanners = (*(above if ask.people.by else ()), side.label)
        out += [Column(f"{g.key} | {x}", x, spanners, None, g) for x in shown]
    return out


def _write_grid(
    board: Board, look: Look, grid: Grid, shown: list[str],
    sums: Mapping[str, str], beside: bool,
) -> None:  # fmt: skip
    ask, block = grid.ask, grid.block
    side = grid.rows
    if side.name in ask.levels:
        own = block_levels(ask, block, side.levels, side.name)
        side = replace(side, levels=[x for x in own if x is not side.empty])
        side.levels.extend([] if side.empty is None else [side.empty])
    lines = grid.places(side, sums.get("first row"), sums.get("last row"))
    ends = sums.get("first column"), sums.get("last column")
    across = [p for p in grid.places(grid.columns, *ends) if p.label in shown]
    printed = [np.any([p.mask for p in side], axis=0) for side in (lines, across)]
    all_of = np.logical_and.reduce(printed) if lines and across else grid.chosen & False
    if not (grid.chosen & all_of).any() and not ask.levels:
        return
    # A sum is of what prints in both directions
    lines = [Place(p.label, p.level, p.mask & all_of) for p in lines]
    across = [Place(p.label, p.level, p.mask & all_of) for p in across]
    empty = grid.rows.empty
    if empty is not None and not (grid.chosen & empty.mask & all_of).any():
        lines = [p for p in lines if p.level is not empty]
    board.tables["cells"]["rows"] += _cells(grid, lines, across, all_of)
    so_far = [
        p if p.level is None
        else Place("", None, np.any([o.mask for o in lines[: i + 1] if o.level], 0))
        for i, p in enumerate(lines)
    ]  # fmt: skip
    deep = len(block.labels)
    source = replace(_source(grid, across), cross=partial(_counts, grid, lines, across))
    if block.labels:
        board.block_heading(block)
        board.rows[-1].source = source
    else:
        board.rows.append(Row(grid.rows.label, {}, 0, "heading", "", source))
        deep = 1
    if beside:
        for above, line in zip(so_far, lines, strict=True):
            _write_line(
                board, look, grid, line, above, across, ask.groups, all_of, deep, True
            )
        return
    for g in ask.groups:
        people = next(o.count for o in block.people.groups if o.key == g.key)
        heading = f"{g.key} (N = {people})"
        board.rows.append(Row(heading, {}, deep, "heading", block.text))
        for above, line in zip(so_far, lines, strict=True):
            _write_line(
                board, look, grid, line, above, across, [g], all_of, deep + 1, False
            )


def _schema(ask: Ask, rows: Side, columns: Side) -> dict[str, Any]:
    """The columns of ``.tables["cells"]``: your names, then the numbers."""
    group = ["group"] if ask.people.by else []
    names = [_free(x) for x in ask.within] + group
    names += [_free(rows.name), _free(columns.name)]
    return dict.fromkeys(names, nw.String()) | {
        "n": nw.Int64(), "expected": nw.Float64(), "percent": nw.Float64(),
        "row_percent": nw.Float64(), "column_percent": nw.Float64(),
    }  # fmt: skip


def _free(name: str) -> str:
    """A column of the data that is called ``n`` must not hide the count."""
    own = ("group", "n", "expected", "percent", "row_percent", "column_percent")
    return f"{name}_" if name in own else name


def _cells(
    grid: Grid, lines: list[Place], across: list[Place], all_of: Mask
) -> Iterator[dict[str, Any]]:
    """Every cell and sum: the count, what independence expects, and the percents.

    A sum has ``None`` in the place of the category, and only ``percent``: as in the
    data set CrossTabFreqs of SAS.
    """
    ask, block = grid.ask, grid.block
    names = (_free(grid.rows.name), _free(grid.columns.name))
    for g in ask.groups:
        start = {_free(k): v for k, v in block.also.items()}
        start |= {"group": g.key} if ask.people.by else {}
        everybody = grid.count(g, Place("", None, all_of), None)
        for line in lines:
            for column in across:
                n = grid.count(g, line, column)
                have = share_of(n, grid.out_of(g, line, column, all_of), ask.confidence)
                own = {
                    name: None if place.level is None else place.label
                    for name, place in zip(names, (line, column), strict=True)
                }
                out = start | own | {"n": n, "percent": have.values.get("percent")}
                if line.level is not None and column.level is not None:
                    grid.add_both_ways(have, g, line, column, all_of)
                    in_row, in_column = (have.parts[w][1] for w in BOTH_WAYS)
                    out |= {
                        "expected": in_row * in_column / everybody if everybody
                        else None,
                        "row_percent": have.values["row percent"],
                        "column_percent": have.values["column percent"],
                    }  # fmt: skip
                yield out


def _write_line(
    board: Board, look: Look, grid: Grid, line: Place, above: Place,
    across: list[Place], groups: Sequence[Group], all_of: Mask, deep: int,
    beside: bool,
) -> None:  # fmt: skip
    """``above``: this line together with all that print above it."""
    ask, block = grid.ask, grid.block
    behind = ask.behind(block, grid.chosen & line.mask)
    found = look.patterns("categories", grid.columns.name, behind, True) or ()
    patterns = only_counts(found, grid.columns.name, also=BOTH_WAYS)
    base = ask.options["percent_of"]
    if base in ("row", grid.rows.name) and any(
        p.has(["cumulative percent"]) for p in patterns
    ):
        raise InputError(no_same_whole(base))
    inside = f"{grid.rows.name} = {line.label}"
    within = ", ".join(x for x in (block.text, inside) if x)

    def key(g: Group, column: Place) -> str:
        return f"{g.key} | {column.label}" if beside else column.label

    def cell(p: Pattern, g: Group, column: Place) -> str:
        n = grid.count(g, line, column)
        have = share_of(n, grid.out_of(g, line, column, all_of), ask.confidence)
        have.values["events"] = int(grid.behind(g, line, column).sum())
        if p.has(BOTH_WAYS):
            grid.add_both_ways(have, g, line, column, all_of)
        if p.has(CUMULATIVE):
            add_up(have, grid.count(g, above, column), have.out_of or 0)
        return board.write(
            p, have, behind, table="crosstab", column=grid.columns.name,
            level=column.label, within=within, group=g.key,
        )  # fmt: skip

    rows_behind: dict[str, Callable[[], Mask]] = {
        key(g, c): partial(grid.behind, g, line, c) for g in groups for c in across
    }

    written = any(s.kind in ("categories", "stats by column") for s in look.steps)

    def own(p: Pattern, column: Place) -> Pattern:
        """``84``, not ``84 (100)``, in a sum that is the 100% itself.

        What the user writes in ``.stats()`` stands there as written.
        """
        if written:
            return p
        alone = p.has(["n"]) and p.has(["percent"]) and grid.is_whole(line, column)
        return _COUNT if alone else p

    for i, p in enumerate(patterns):
        cells = {key(g, c): cell(own(p, c), g, c) for g in groups for c in across}
        kind = "level" if line.level is not None else "total"
        if i:
            label = p.label(ask.confidence)
            board.rows.append(Row(label, cells, deep + 1, "value", block.text))
            continue
        label = line.label
        if line.level is not None and len(groups) == 1:
            # The rows are parts of the subjects, so each has its N
            if grid.rows.name in ask.options["of_subjects"]:
                label = f"{label} (N = {_size_of(grid, groups[0], line)})"
        board.rows.append(Row(label, cells, deep, kind, block.text, None, rows_behind))


def _size_of(grid: Grid, g: Group, line: Place) -> int:
    """The subjects of a line, also those without a row in the data."""
    people, name = grid.ask.people, grid.rows.name
    found = levels_of(people.table, name, grid.ask.levels)
    own = next(o.members for o in grid.block.people.groups if o.key == g.key)
    empty = people.table.codes(name)[0] < 0  # the row "Missing" is no level
    rows = next((one.mask for one in found if one.label == line.label), empty)
    return len(np.unique(people.subject[rows & own[people.subject]]))


def _source(grid: Grid, across: list[Place]) -> Source:
    """For ``.p_values()``: are the values after the start spread alike in all groups?

    With ``strata=`` and the column of the rows, the test compares only subjects with
    the same start.
    """
    empty = grid.columns.empty
    levels = [p for p in across if p.level is not None and p.level is not empty]
    known = np.any([p.mask for p in levels], axis=0) if levels else grid.chosen & False
    return Source(
        "table",
        lambda g: [grid.count(g, None, p) for p in levels],
        column=grid.columns.name,
        within=grid.block.text,
        behind=grid.ask.behind(grid.block, grid.chosen),
        rows=lambda g: grid.behind(g, None, None) & known,
        levels=tuple(p.mask for p in levels),
        label=grid.columns.label,
    )


def _counts(grid: Grid, lines: list[Place], across: list[Place]) -> list[list[int]]:
    """What a test of the rows against the columns needs."""
    down = [p for p in lines if p.level is not None and p.level is not grid.rows.empty]
    side = [
        p for p in across if p.level is not None and p.level is not grid.columns.empty
    ]
    return [[grid.count(grid.ask.groups[0], a, b) for b in side] for a in down]


def p_of_table(ask: Ask, board: Board, options: Mapping[str, Any]) -> None:
    """``.p_values()`` without ``by=``: do the rows and the columns belong together?"""
    from . import _compare
    from .stat import shares

    said, word = dict(options), ".p_values()"
    tests = said.pop("tests")
    look = [*_compare.OWN_WORDS, "correct_for", "family"]
    for name in look:
        if said.pop(name, None):
            raise InputError(
                f"{word}: {name}= does not work here. Without by= the p-value is a "
                "line below the table. The statistic is in .tables[\"tests\"]."
            )
    for name in ("strata", "adjust", "model"):
        if said.get(name) is not None:
            raise InputError(
                f"{word}: {name}= does not work in a cross table without by=."
            )
    (a, b), rows = (_side(ask, w) for w in ("rows", "columns")), board.rows
    known: dict[str, Any] = {"chi-square": shares.chi_square, "fisher": shares.fisher}
    if tests is not None and tests not in known:
        raise InputError(
            f"{word}: a cross table can have the test 'chi-square' or 'fisher', not "
            f"{tests!r}. For other tests: ts.summary(data, {a.name!r}, by={b.name!r})"
            ".p_values(...)."
        )
    sources = [r.source for r in rows if r.source is not None]
    if len(sources) != 1:
        raise InputError(
            f"{word}: this table has several blocks. Choose one with where=, for "
            f'example where={{"{ask.within[0]}": ...}}, and leave within= out.'
            if ask.within
            else f"{word}: this table has nothing that can be tested."
        )
    kinds = [{x.label for x in side.levels if x is not side.empty} for side in (a, b)]
    few, more = sorted(kinds, key=len)
    answers = {text.lower() for text in more} <= {"yes", "no", "y", "n", "0", "1"}
    if few <= more and not answers and tests is None:
        two = len(more) == 2
        raise InputError(
            f"{word}: {a.label} and {b.label} have the same categories. For the change "
            f"within subjects use ts.stat.{'mcnemar' if two else 'bowker'}(counts), "
            "for the agreement ts.stat.kappa(counts). If you want to know whether the "
            f'two are independent, name the test: {word[:-1]}"chi-square").'
        )
    name = tests or "chi-square"
    way, method = _compare._way(ask, said, word)
    plan = _compare.Plan([], way, "beside", [], None, method, said)
    answer = _compare._call(known[name], plan, name, sources[0].cross())
    _compare.check_used(plan, word)
    done = _compare.Tested(rows[0], sources[0], None, None, answer)
    _compare._record_test(board, done, None)
    p = board.write(
        read("p"), Have({"p": answer.p_value}, methods={"p": answer.method or ""}),
        sources[0].behind, table="p_values", column=b.name,
    )  # fmt: skip
    p = f"p {p[0]} {p[1:].strip()}" if p[:1] in "<>" else f"p = {p}"
    what = board.ours(_compare.name_in_note(answer.method or ""))
    board.note(f"{a.label} and {b.label}: {what}, {p}.")
    if answer.note:
        board.note(answer.note)


# ---- notes


def _sums_show_base(base: Any, rows: str, sums: Mapping[str, str]) -> bool:
    """Does a sum in the table show how many subjects are 100%?"""
    in_line = not {"first column", "last column"}.isdisjoint(sums)
    below = not {"first row", "last row"}.isdisjoint(sums)
    return in_line and (base in ("row", rows) or (base == "known" and below))


def _notes(
    ask: Ask, board: Board, look: Look, grids: list[Grid], rows: Side, columns: Side
) -> None:
    options, data = ask.options, ask.data
    word = "highest" if options["highest"] else "lowest"
    worst = options["highest"] or options["lowest"]
    where = " in each block" if ask.within else ""
    if worst is not None:
        of = "" if worst == columns.name else f" of {data.label(worst)}"
        board.note(f"Each subject is counted once{where}, at the {word} value{of}.")
    names = {
        s.name
        for p in look.patterns(
            "categories", columns.name, ask.behind(ask.blocks()[0]), True
        ) or ()
        for s in p.slots
    } if ask.blocks() else set()  # fmt: skip

    def named(name: str) -> str:
        return ask.block_labels.get(name) or data.label(name)

    base, known = options["percent_of"], True
    if any(n == "N" or ("percent" in n and n not in BOTH_WAYS) for n in names):
        # Does 100% leave out the subjects without a value?
        known = base in ("known", "row", rows.name, columns.name)
        labels = {"row": rows.label, rows.name: rows.label, columns.name: columns.label}
        label = labels.get(base)
        if _sums_show_base(base, rows.name, _sums(options["totals"])):
            pass
        elif base == "group":
            of_group = " in the group" if ask.people.by else ""
            parts = [named(name) for name in ask.within if ask.of_subject(name)]
            same = f" with the same {listed(parts)}" if parts else ""
            board.note(f"Percentages are based on all subjects{of_group}{same}.")
        elif base == "known":
            same = (
                f" with the same {listed(map(named, ask.within))}" if ask.within else ""
            )
            board.note(f"Percentages are based on all subjects in the table{same}.")
        elif label is not None:
            inside = [named(n) for n in ask.within if n not in (rows.name, base)]
            same = listed([*inside, label])
            board.note(f"Percentages are based on subjects with the same {same}.")
        else:
            same = listed([*map(named, ask.within), *_cut_whole(ask, ask.within)])
            board.note(
                f"Percentages are based on subjects with a row for the same {same}."
            )
    for word, place in zip(BOTH_WAYS, ("row", "column"), strict=True):
        if word in names:
            text = shown(word).capitalize()
            board.note(f"{text} = percentage of the subjects in the same {place}.")
    counted = np.any([g.chosen for g in grids], axis=0) if grids else np.array([])
    for side in (rows, columns):
        if not grids:
            break
        if said := not_shown(ask, side.name, side.levels, counted, side.label):
            board.note(said)
    if grids and missing_line(ask) is None:
        empty = [
            (data.codes(s.name)[0] < 0) & ~np.any([o.mask for o in s.levels], axis=0)
            for s in (rows, columns)
        ]
        if (gone := counted & (empty[0] | empty[1])).any():
            text = f"{ask.who(gone, records=True)} with missing values"
            if known:
                board.note(f"Excluded: {text}.")
            else:
                board.note(f"Not shown: {text}, included in the denominator.")
    if any(n.startswith("percent ci") for n in names):
        board.note_percent_ci(ask.confidence)
