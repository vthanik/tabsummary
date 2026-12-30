"""The columns at the left: the names of the rows, in one column or in several."""

from __future__ import annotations

from dataclasses import dataclass

from ._ask import Ask, named
from ._board import Board, Row

NBSP = "\u00a0"


@dataclass
class Leading:
    """What stands to the left of the numbers."""

    heads: list[str]
    columns: list[list[str]]
    """The texts of each column, with every name in every row."""
    rows: list[Row]
    """The rows that print. A heading with a column of its own needs no row."""
    kept: list[int]
    """The numbers of these rows in the board."""
    once: bool
    """Print each name once?"""

    def printed(self) -> list[list[str]]:
        """The texts, without those that stand already above."""
        if not self.once:
            return self.columns
        out = [[*column] for column in self.columns]
        paths = [*zip(*self.columns, strict=True)]
        for i in range(1, len(paths)):
            for k in range(len(out) - 1):
                if paths[i][: k + 1] != paths[i - 1][: k + 1]:
                    break
                out[k][i] = ""
        return out


def block_columns(ask: Ask) -> dict[str, int]:
    """The columns that make blocks, and how many levels of headings each closes."""
    names: list[str | None] = [*ask.within]
    if ask.name == "over_time":
        time = ask.options["time"]
        names += [time] if isinstance(time, str) else time
    elif ask.name == "counts":
        # A row of flags= stands above the first column.
        names += [None] if ask.options["flags"] else []
        names += named(ask.options["columns"], ask.data)
    elif ask.name in ("listing", "from_numbers"):
        names += [*ask.options["where"]["within"], *ask.options["where"]["rows"]]
    return {name: i for i, name in enumerate(names, 1) if name is not None}


def _every(rows: list[Row], most: int) -> list[bool]:
    """``.blank_lines(every=5)``: the rows with an empty line above them."""
    out, count = [False] * len(rows), 0
    counted: Row | None = None  # the row before, without the intervals below it
    for i, row in enumerate(rows):
        if counted and row.indent > counted.indent and counted.cells:
            continue  # an interval below a mean
        deeper = i + 1 < len(rows) and rows[i + 1].indent > row.indent
        if deeper and not (row.cells and row.kind == "value"):  # a heading
            out[i] = i > 0 and rows[i - 1].indent >= row.indent
            count, counted = 0, None
            continue
        if counted:
            ended = counted.indent > row.indent or counted.part[:1] != row.part[:1]
            if ended or count == most:
                out[i], count = True, 0
        count, counted = count + 1, row
    return out


def gaps(board: Board, lead: Leading | None) -> list[bool]:
    """Does an empty line stand above this row? ``.blank_lines()``, ``Row.apart``."""
    rows, after = board.rows, board.look.blank_lines
    out = [False] * len(rows)
    name, most = (after, 0) if isinstance(after, str) else (None, int(after is True))
    if not isinstance(after, str | bool):
        out = _every(rows, after)
    last: dict[int, bool] = {}  # at each indent: does the row above it hold others?
    for i, row in enumerate(rows):
        deeper = i + 1 < len(rows) and rows[i + 1].indent > row.indent
        # An interval below a mean does not make a group.
        group = deeper and not (row.cells and row.kind == "value")
        other = i > 0 and rows[i - 1].part[:1] != row.part[:1]  # another table begins
        if name:
            most = board.blocks.get(row.part, {}).get(name, 0)
        if i and (row.indent < most or (name and other)) and (
            rows[i - 1].indent >= row.indent
        ):
            out[i] = group or other or last.get(row.indent, False)
        last = {k: v for k, v in last.items() if k < row.indent} | {row.indent: group}
    out = [gap or row.apart for gap, row in zip(out, rows, strict=True)]
    if lead is None:
        return out
    # The heading of the group may have no row of its own.
    starts = [0, *(i + 1 for i in lead.kept)]
    return [
        any(out[start : i + 1]) for start, i in zip(starts, lead.kept, strict=False)
    ]


def _name(row: Row, display: str) -> str:
    """The name of a row. A single N of a block stands behind it: "Placebo (N = 86)".

    With several groups there is one N for each, and no place for them.
    """
    if display == "column" and row.kind == "block" and row.line == "N":
        sizes = [text for text in row.cells.values() if text]
        if len(sizes) == 1:
            size = sizes[0].replace(" ", NBSP)
            return f"{row.label} {size if size.startswith('(') else f'({size})'}"
    return row.label


def name_first(board: Board) -> None:
    """``.headings("row", names=["Characteristic"])`` names the only column."""
    display, names = board.look.headings
    if display == "row" and names:
        board.stub, board.plain_stub = names[0] or "", None


def leading(board: Board) -> Leading | None:
    """The columns of ``.headings("column")``, or ``None`` for headings in rows."""
    display, names = board.look.headings
    if display == "row":
        return None
    most = board.look.heading_levels
    paths: list[list[str]] = []
    rows: list[Row] = []
    kept: list[int] = []
    path: list[tuple[int, Row, str]] = []  # the indent, the row, and what it prints

    def texts(of: list[tuple[int, Row, str]], block: str) -> list[str]:
        out = []
        for _, one, name in of:
            out += [
                name,
                *[""] * (one.skip if one.block == block or one.kind == "block" else 0),
            ]
        return out

    for i, row in enumerate(board.rows):
        path = [one for one in path if one[0] < row.indent]
        below = path[-1] if path else None
        if (
            below is not None
            and below[1].cells
            and below[1].kind == "value"
            and below[1].block == row.block
            and (most is None or below[0] < most)
        ):
            # The interval below a mean stays in the column of the mean.
            text = NBSP * 2 * (row.indent - below[0]) + row.label
            paths.append([*texts(path[:-1], row.block), text])
        elif most is not None and row.indent >= most:
            # One column holds these levels, each heading in its own row.
            text = NBSP * 2 * (row.indent - most) + _name(row, display)
            outer = texts(path, row.block)[:most]
            paths.append([*outer, *[""] * (most - len(outer)), text])
        else:
            path.append((row.indent, row, _name(row, display)))
            following = board.rows[i + 1] if i + 1 < len(board.rows) else None
            heading = not row.cells or row.kind == "block"
            if heading and following and following.indent > row.indent:
                continue
            paths.append(texts(path, row.block))
        rows.append(row)
        kept.append(i)
    deep = max(map(len, paths), default=1)
    columns = [[p[k] if k < len(p) else "" for p in paths] for k in range(deep)]
    heads = board.heads
    if most is not None and len(heads) > most:  # "Class", and "Term" below it
        inner = [h for h in heads[most:] if h]
        last = "\n".join(NBSP * 2 * k + h for k, h in enumerate(inner))
        heads = [*heads[:most], last]
    said = [*names, *heads[len(names) :], *[""] * deep][:deep]
    # names=["Test", None, "Visit"]: this column does not print.
    shown = [k for k, name in enumerate(said) if name is not None]
    heads, columns = [said[k] or "" for k in shown], [columns[k] for k in shown]
    return Leading(heads, columns, rows, kept, display == "column")
