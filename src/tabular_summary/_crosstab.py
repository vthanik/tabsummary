"""``ts.crosstab``: one category against another, such as a laboratory shift."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from typing import Any

import narwhals.stable.v2 as nw
import numpy as np

from ._ask import Ask, Block, ask, missing_line, named, one_table
from ._board import Board, Column, Have, Row
from ._compare import Source
from ._counts import Extreme, _chosen, _extreme
from ._data import Mask, text_of
from ._errors import InputError, one_of, warn
from ._groups import SINGLE, Group, Level, levels_of, many, not_shown
from ._over_time import tell_apart
from ._result import Result
from ._steps import Look
from ._summary import add_up, no_same_whole, only_counts, share_of
from ._words import BOTH_WAYS, CUMULATIVE, Pattern, shown

BASES = ("group", "known", "row")


def crosstab(
    data: Any,
    rows: str | Mapping[str, str],
    columns: str | Mapping[str, str],
    *,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    out_of: Any = None,
    within: str | Sequence[str] | None = None,
    where: Mapping[str, Any] | None = None,
    levels: Mapping[str, Any] | None = None,
    highest: str | None = None,
    lowest: str | None = None,
    total: bool | str = False,
    percent_of: str = "group",
    missing: bool | str = "Missing",
    place: str = "beside",
    pool: Mapping[str, Sequence[str]] | None = None,
    labels: Mapping[str, str] | None = None,
    confidence: float = 0.95,
) -> Result:
    """Count two categories against each other, such as a laboratory shift.

    Args:
        data: The table. Several rows for a subject are fine with ``highest=``.
        rows: The column whose values stand below each other: ``"BNRIND"``, or with
            your own text ``{"BNRIND": "At the start"}``.
        columns: The column whose values stand beside each other.
        by: The column with the groups.
        id: The column that names the subject.
        out_of: The table with all subjects. The N in the headings comes from it.
        within: A block for each value, for example each laboratory test.
        where: Which rows: ``{"AVISIT": "Week 8"}``.
        levels: Order, names and joined values. What you write always prints.
        highest: Count each subject once in a block, at the highest value of this
            column: ``highest="ANRIND"`` for the worst value after the start.
        lowest: The same with the lowest value.
        total: ``True`` adds a line and a column with the sum. A text is its name.
        percent_of: What 100% is. ``"group"``: everybody in the group. ``"known"``:
            everybody in the table. ``"row"``: those in the same line. Or a column:
            ``"ANRIND"``, those in the same column of the table, or a ``within=``
            column, those with a row in the block.
        missing: The name of the line and the column for empty values. ``False``: none.
        place: ``"beside"`` or ``"below"``: where the groups stand.
        pool: More groups that join others: ``{"All": ["A", "B"]}``.
        labels: Names of the columns, if your table has none.
        confidence: For all intervals.

    A subject stands in one cell of a block. If a subject has several rows and neither
    ``highest=`` nor ``lowest=`` says which one counts, the call stops.

    Examples:
        >>> import pandas as pd, tabular_summary as ts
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
    text, empty = missing_line(ask), None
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

    def places(self, side: Side, total: str | None) -> list[Place]:
        """What prints of one side. The sum is of what prints, not of all."""
        found = [Place(one.label, one, one.mask) for one in side.levels]
        if total is None:
            return found
        return [*found, Place(total, None, np.any([p.mask for p in found], axis=0))]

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
        key[mask & inside] = i if ask.people.moves else 0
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
    found = tell_apart(ask, where, subject[where], {rows.name, columns.name})
    if found is not None:
        help += f", or choose one with where={{{found[0]!r}: {found[1][0]!r}}}"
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
    for word in ("highest", "lowest"):
        ask.data.need(options[word], f"{word}=") if options[word] is not None else None
    if options["highest"] == rows.name or options["lowest"] == rows.name:
        raise InputError(
            f"highest=: {rows.name} stands in the rows. Name the column of the values "
            f"after the start, here {columns.name!r}."
        )
    total = options["totals"]
    if not isinstance(total, bool | str):
        raise InputError("total=: write True, or the name of the sum as text.")
    text = total if isinstance(total, str) else "Total" if total else None
    grids = ask.once("grids", lambda: [*_grids(ask, rows, columns)])
    beside = options["place"] == "beside"
    shown = _shown_columns(grids, columns, text)
    board.columns = _columns(ask, columns, shown, beside)
    board.stub = rows.label if ask.within else ""
    board.heads = [rows.label]
    board.tables["cells"] = {
        "what": "Every cell with its count and its percents, not rounded",
        "rows": [], "schema": _schema(ask, rows, columns), "sas": "CrossTabFreqs",
    }  # fmt: skip
    for grid in grids:
        _write_grid(board, look, grid, shown, text, beside)
    if not any(r.cells for r in board.rows):
        board.rows = [Row("No values", {}, 0, "empty")]
    _notes(ask, board, look, grids, rows, columns)
    return board


def _check_base(ask: Ask, rows: Side, columns: Side) -> None:
    base = ask.options["percent_of"]
    known = [*BASES, rows.name, columns.name, *ask.within]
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


def _shown_columns(grids: list[Grid], side: Side, total: str | None) -> list[str]:
    """All blocks have the same columns. An empty value needs one if there is any."""
    empty = side.empty
    lost = empty is not None and not any((g.chosen & empty.mask).any() for g in grids)
    found = [one.label for one in side.levels if not (lost and one is empty)]
    return [*found, *([] if total is None else [total])]


def _columns(ask: Ask, side: Side, shown: list[str], beside: bool) -> list[Column]:
    if len(set(shown)) < len(shown):
        raise InputError(
            f"{shown[-1]!r} is a value of {side.name} too. Give the sum another name: "
            'total="All".'
        )
    if not beside:
        return [Column(x, x, (side.label,)) for x in shown]
    out = []
    for g in ask.groups:
        above = (*g.names[:-1], f"{g.names[-1]}\nN = {g.count}")
        spanners = (*(above if ask.people.by else ()), side.label)
        out += [Column(f"{g.key} | {x}", x, spanners, None, g) for x in shown]
    return out


def _write_grid(
    board: Board, look: Look, grid: Grid, shown: list[str], total: str | None,
    beside: bool,
) -> None:  # fmt: skip
    ask, block = grid.ask, grid.block
    lines = grid.places(grid.rows, total)
    across = [p for p in grid.places(grid.columns, total) if p.label in shown]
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
    masks = [p.mask for p in lines]
    so_far = [
        Place("", None, np.any(masks[: i + 1], axis=0)) for i in range(len(lines))
    ]
    deep = len(block.labels)
    source = _source(grid, across)
    if block.labels:
        board.block_heading(block.labels, block.text)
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
        "n": nw.Int64(), "percent": nw.Float64(), "row_percent": nw.Float64(),
        "column_percent": nw.Float64(),
    }  # fmt: skip


def _free(name: str) -> str:
    """A column of the data that is called ``n`` must not hide the count."""
    own = ("group", "n", "percent", "row_percent", "column_percent")
    return f"{name}_" if name in own else name


def _cells(
    grid: Grid, lines: list[Place], across: list[Place], all_of: Mask
) -> Iterator[dict[str, Any]]:
    """Every cell without the sums: the count and its three percents."""
    ask, block = grid.ask, grid.block
    names = (_free(grid.rows.name), _free(grid.columns.name))
    for g in ask.groups:
        start = {_free(k): v for k, v in block.also.items()}
        start |= {"group": g.key} if ask.people.by else {}
        for line in (p for p in lines if p.level is not None):
            for column in (p for p in across if p.level is not None):
                n = grid.count(g, line, column)
                have = share_of(n, grid.out_of(g, line, column, all_of), ask.confidence)
                grid.add_both_ways(have, g, line, column, all_of)
                own = dict(zip(names, (line.label, column.label), strict=True))
                yield start | own | {
                    "n": n, "percent": have.values.get("percent"),
                    "row_percent": have.values["row percent"],
                    "column_percent": have.values["column percent"],
                }  # fmt: skip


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
    for i, p in enumerate(patterns):
        cells = {key(g, c): cell(p, g, c) for g in groups for c in across}
        kind = "level" if line.level is not None else "total"
        if i:
            label = p.label(ask.confidence)
            board.rows.append(Row(label, cells, deep + 1, "value", block.text))
            continue
        board.rows.append(
            Row(line.label, cells, deep, kind, block.text, None, rows_behind)
        )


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


# ---- notes


def _notes(
    ask: Ask, board: Board, look: Look, grids: list[Grid], rows: Side, columns: Side
) -> None:
    options, data = ask.options, ask.data
    word = "highest" if options["highest"] else "lowest"
    worst = options["highest"] or options["lowest"]
    where = " in a block" if ask.within else ""
    if worst is not None:
        of = "" if worst == columns.name else f" of {data.label(worst)}"
        board.note(f"Each subject counts once{where}, at the {word} value{of}.")
    names = {
        s.name
        for p in look.patterns(
            "categories", columns.name, ask.behind(ask.blocks()[0]), True
        ) or ()
        for s in p.slots
    } if ask.blocks() else set()  # fmt: skip
    base = options["percent_of"]
    if any(n == "N" or ("percent" in n and n not in BOTH_WAYS) for n in names):
        labels = {"row": rows.label, rows.name: rows.label, columns.name: columns.label}
        label = labels.get(base)
        if base == "group":
            of_group = " of the group" if ask.people.by else ""
            board.note(f"100% is all subjects{of_group}.")
        elif base == "known":
            board.note("100% is all subjects in the table.")
        elif label is not None:
            board.note(f"100% is everybody with the same {label}.")
        else:
            board.note(f"100% is everybody with a row for the same {data.label(base)}.")
    for word, place in zip(BOTH_WAYS, ("line", "column"), strict=True):
        if word in names:
            text = shown(word).capitalize()
            board.note(f"{text} is of everybody in the same {place}.")
    counted = np.any([g.chosen for g in grids], axis=0) if grids else np.array([])
    for side in (rows, columns):
        if not grids:
            break
        if said := not_shown(data, side.name, side.levels, counted, side.label):
            board.note(said)
        gone = int((counted & (data.codes(side.name)[0] < 0)).sum())
        if gone and missing_line(ask) is None:
            board.note(f"{side.label}: {many(gone, 'row')} without a value.")
    if any(n.startswith("percent ci") for n in names):
        board.note_percent_ci(ask.confidence)
