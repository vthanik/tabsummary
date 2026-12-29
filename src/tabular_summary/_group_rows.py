"""``.headings(groups="rows")``: one row for each group, with all its results."""

from __future__ import annotations

import re
from typing import Any

from ._board import Board, Column, Row
from ._errors import InputError
from ._leading import NBSP

_SIGNS = {"minus ": "from ", "/ ": "to ", "against ": "against "}
"""Below the name of the measure: "Difference / from Placebo"."""


def groups_in_rows(ask: Any, board: Board, must: bool) -> None:
    """Turn the finished table. ``must``: the step belongs to this table alone."""
    across = ask.options.get("across")
    by = ask.people.by
    if across not in ("stats", ["stats"], ("stats",)) or not by:
        if not must:  # a step of subject_data, for the tables that it fits
            return
        what = "by= and" if not by else ""
        raise InputError(
            f'.headings(): groups="rows" needs {what} across="stats" in the call: the '
            "statistics are then the columns, and each group is a row.".replace(
                "  ", " "
            )
        )
    # What each column shows, and whose result it is.
    home: dict[str, tuple[str, str | None]] = {}
    columns: dict[str, Column] = {}
    names: dict[str, str] = {}
    totals: dict[str, str] = {}
    for c in board.columns:
        group = c.group.key if c.group else c.about or None
        label, spanners = c.label, c.spanners
        if c.role == "group" and c.group is not None:
            *_, size = c.spanners[-1].split("\n")
            names[c.group.key] = ", ".join(c.group.names)
            totals[c.group.key] = size if re.search(r"\d", size) else ""
            spanners = ()
        elif c.role == "effect" and c.group is not None:
            label = _without_group(c)
            spanners = tuple(s for s in spanners if s not in c.group.names)
        elif c.about:
            spanners = tuple(s for s in spanners if s not in c.about.split(" | "))
        key = " | ".join([*spanners, label.replace("\n", " ")])
        home[c.key] = key, group
        columns.setdefault(
            key, Column(key, label, spanners, None, None, "statistic", None, c.align)
        )
    with_size = not any(c.label == "N" for c in columns.values())
    deep = 1 + max((r.indent for r in board.rows if r.cells), default=0)
    rows: list[Row] = []
    sizes = totals
    for i, row in enumerate(board.rows):
        if row.kind == "block" and row.line == "N":
            own = {home[k][1] or "": text for k, text in row.cells.items() if text}
            sizes = {**totals, **own}
            row.cells = {}
        if not row.cells:
            rows.append(row)
            continue
        if all(home[k][1] is None for k in row.cells):  # one p-value for all rows below
            row.cells = {home[k][0]: text for k, text in row.cells.items()}
            rows.append(row)
            continue
        if row.kind in ("effect", "p"):
            raise InputError(
                '.headings(): groups="rows" gives a comparison its own column, so '
                'leave place="below" out.'
            )
        block = f"{row.block}|{i}"
        head = Row(row.label, {}, row.indent, "heading", block, said=row.said)
        head.skip = deep - row.indent - 1
        rows.append(head)
        for place, (group, name) in enumerate(names.items()):
            cells = {
                home[old][0]: text
                for old, text in row.cells.items()
                if home[old][1] == group or (home[old][1] is None and not place)
            }
            behind = (
                dict.fromkeys(cells, row.behind[group]) if group in row.behind else {}
            )
            size = f"{NBSP}({sizes[group]})" if with_size and sizes[group] else ""
            rows.append(
                Row(
                    name + size, cells, row.indent + 1, "level", block, None, behind,
                    row.line, name,
                )
            )  # fmt: skip
    table = ask.people.table
    board.rows, board.columns = rows, [*columns.values()]
    board.heads = [*board.heads, *[""] * (deep - len(board.heads))][:deep]
    board.heads.append(", ".join(table.label(name) for name in by))


def _without_group(column: Column) -> str:
    """Turn "Low Dose, minus Placebo, (95% CI)" into "Difference, from Placebo, ..."."""
    assert column.group is not None
    lines = [x for x in column.label.split("\n") if x not in column.group.names]
    for i, text in enumerate(lines):
        for sign, word in _SIGNS.items():
            if text.startswith(sign):
                lines[i] = word + text.removeprefix(sign)
                if i == 0:
                    lines.insert(0, "Ratio" if sign == "/ " else "Difference")
                return "\n".join(lines)
    return "\n".join(lines)
