"""The columns at the left: the names of the rows, in one column or in several."""

from __future__ import annotations

from dataclasses import dataclass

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


def gaps(board: Board, lead: Leading | None) -> list[bool]:
    """Does an empty line stand above this row? Only for ``.blank_lines()``."""
    rows, levels = board.rows, board.look.blank_lines
    out = [False] * len(rows)
    last: dict[int, bool] = {}  # at each indent: does the row above it hold others?
    for i, row in enumerate(rows):
        deeper = i + 1 < len(rows) and rows[i + 1].indent > row.indent
        # An interval below a mean does not make a group.
        group = deeper and not (row.cells and row.kind == "value")
        if i and row.indent < levels and rows[i - 1].indent >= row.indent:
            out[i] = group or last.get(row.indent, False)
        last = {k: v for k, v in last.items() if k < row.indent} | {row.indent: group}
    if lead is None:
        return out
    # The heading of the group may have no row of its own.
    starts = [0, *(i + 1 for i in lead.kept)]
    return [
        any(out[start : i + 1]) for start, i in zip(starts, lead.kept, strict=False)
    ]


def leading(board: Board) -> Leading | None:
    """The columns of ``.headings("column")``, or ``None`` for headings in rows."""
    display, names = board.look.headings
    if display == "row":
        return None
    paths: list[list[str]] = []
    rows: list[Row] = []
    kept: list[int] = []
    path: list[tuple[int, Row, str]] = []  # the indent, the row, and what it prints
    for i, row in enumerate(board.rows):
        path = [one for one in path if one[0] < row.indent]
        below = path[-1] if path else None
        if below is not None and below[1].cells and below[1].kind == "value":
            # The interval below a mean stays in the column of the mean.
            text = NBSP * 2 * (row.indent - below[0]) + row.label
            paths.append([*(p[2] for p in path[:-1]), text])
        else:
            path.append((row.indent, row, row.label))
            following = board.rows[i + 1] if i + 1 < len(board.rows) else None
            if not row.cells and following and following.indent > row.indent:
                continue
            paths.append([p[2] for p in path])
        rows.append(row)
        kept.append(i)
    deep = max(map(len, paths), default=1)
    columns = [[p[k] if k < len(p) else "" for p in paths] for k in range(deep)]
    heads = [*names, *board.heads[len(names) :], *[""] * deep][:deep]
    return Leading(heads, columns, rows, kept, display == "column")
