"""From the board to ``great_tables`` and to ``tabular_report``."""

from __future__ import annotations

import re
from collections.abc import Callable
from html import escape
from itertools import accumulate
from typing import Any

from ._board import Board, Row
from ._leading import gaps, leading

NBSP = "\u00a0"
FONTS = ["Arial", "Helvetica", "sans-serif"]


def _section(row: Row) -> str:
    """Rows with the same text line up. An interval alone, "(1.1, 9.3)", has no number
    in front of its bracket, so it stands apart from "3 (3.3)"."""
    cells = [c for c in row.cells.values() if c]
    alone = bool(cells) and all(c.startswith(("(", "[")) for c in cells)
    return row.line or ("(" if alone else "")


def aligned(board: Board, measure: Callable[[str], int]) -> list[list[str]]:
    """The cells of each column, with the numbers below each other."""
    from tabular_report._align import align

    lines = [_section(r) for r in board.rows]
    sections = [lines.index(line) for line in lines]
    out = []
    for column in board.columns:
        texts = [r.cells.get(column.key, "") for r in board.rows]
        plain = column.align == "left" or not texts
        own = [0] * len(texts) if column.align == "all rows" else sections
        out.append(texts if plain else align(texts, own, measure))
    return out


def free(board: Board, name: str) -> str:
    """This name, or ``row_name`` if a group of the user is called so."""
    while any(c.key == name for c in board.columns):
        name = f"row_{name}"
    return name


def _width(text: str) -> int:
    """In spaces of Arial: a digit is two wide, a point one."""
    return sum(2 if c.isdigit() or c in "<>=+" else 1 for c in text)


def _heading(text: str) -> Any:
    from great_tables import html

    return html("<br>".join(escape(line) for line in text.split("\n")))


def to_gt(board: Board, native: Callable[[dict[str, list[Any]], Any], Any]) -> Any:
    """A finished table. The row names are in ``label``."""
    from great_tables import GT, loc, style

    keys = [c.key for c in board.columns]
    name = free(board, "label")
    lead = leading(board)
    if lead:
        names = [free(board, f"label_{k + 1}") for k in range(len(lead.heads))]
        columns: dict[str, list[Any]] = dict(zip(names, lead.printed(), strict=True))
        labels: dict[str, Any] = {
            n: _heading(head) for n, head in zip(names, lead.heads, strict=True)
        }
    else:
        names = [name]
        columns = {name: [r.label for r in board.rows]}
        labels = {name: _heading(board.stub)}
    for key, texts in zip(keys, aligned(board, _width), strict=True):
        columns[key] = [texts[i] for i in lead.kept] if lead else texts
    indents = [0 if lead else r.indent for r in board.rows]
    empty = gaps(board, lead)
    for i in reversed([i for i, gap in enumerate(empty) if gap]):
        indents.insert(i, 0)
        for texts in columns.values():
            texts.insert(i, NBSP if texts is columns[names[0]] else "")
    table = GT(native(columns, None))
    for c in board.columns:
        text = "\n".join(filter(None, (c.label, board.count_of(c))))
        labels[c.key] = _heading(text)
    table = table.cols_label(labels).cols_align("left", names)
    if keys:
        table = table.cols_align("center", keys)
    if left := [c.key for c in board.columns if c.align == "left"]:
        table = table.cols_align("left", left)
    deep = max((len(c.spanners) for c in board.columns), default=0)
    for level in reversed(range(deep)):
        for i, (above, own) in enumerate(_runs(board, level)):
            table = table.tab_spanner(
                _heading(above[-1]), own, id=f"spanner-{level}-{i}"
            )
    for depth in sorted({*indents} - {0}):
        rows = [i for i, one in enumerate(indents) if one == depth]
        table = table.tab_style(
            style.css(f"padding-left: {0.4 + 1.2 * depth:.1f}em;"),
            loc.body(columns=name, rows=rows),
        )
    for note in board.notes:
        table = table.tab_source_note(note)
    return table.opt_table_font(font=FONTS).tab_options(
        table_font_size="14px",
        data_row_padding="3px",
        table_body_hlines_style="none",
        column_labels_border_top_color="black",
        column_labels_border_bottom_color="black",
        table_body_border_top_color="black",
        table_body_border_bottom_color="black",
        table_border_top_style="none",
        table_border_bottom_style="none",
        source_notes_font_size="12px",
    )


def _runs(board: Board, level: int) -> list[tuple[tuple[str, ...], list[str]]]:
    """Neighbours below the same heading."""
    out: list[tuple[tuple[str, ...], list[str]]] = []
    for c in board.columns:
        if len(c.spanners) <= level or not c.spanners[level]:
            out.append(((), []))
            continue
        above = c.spanners[: level + 1]
        if out and out[-1][0] == above:
            out[-1][1].append(c.key)
        else:
            out.append((above, [c.key]))
    return [(above, keys) for above, keys in out if keys]


def _tree(board: Board) -> dict[str, list[Any]]:
    """All headings at once: ``{"Low dose": ["a", {"Week 2": ["b", "c"]}]}``."""
    tree: dict[str, list[Any]] = {}
    for c in board.columns:
        inside: Any = tree
        for text in filter(None, c.spanners):
            if isinstance(inside, list):
                if not (inside and isinstance(inside[-1], dict) and text in inside[-1]):
                    inside.append({text: []})
                inside = inside[-1]
            inside = inside.setdefault(text, [])
        if inside is not tree:
            inside.append(c.key)
    return tree


FEW, SHORT = 8, 14
WHOLE = 6
"""So many rows below one heading never stand on two pages."""
_BRACKET = re.compile(r"\([^()\n]{1,14}\)")


def _unbroken(label: str, short: int = SHORT) -> str:
    """Short names such as "Drug 50" stay on one line above narrow numbers."""
    lines = label.split("\n")
    return "\n".join(x.replace(" ", NBSP) if len(x) <= short else x for x in lines)


def _whole(label: str) -> str:
    """ "(95% CI)" never breaks into two lines."""
    return _BRACKET.sub(lambda found: found[0].replace(" ", NBSP), label)


def _pieces(indents: list[int]) -> list[int]:
    """The rows that stay on one page have the same number.

    A heading stays with the row below it. Up to six rows below one heading stay
    together, and of more rows the first two and the last two.
    """
    count = len(indents)
    heading = [i + 1 < count and indents[i + 1] > indents[i] for i in range(count)]
    stays = heading[:]
    start = 0
    while start < count:
        stop = start + 1
        if not heading[start]:
            while (
                stop < count and indents[stop] == indents[start] and not heading[stop]
            ):
                stop += 1
            last = stop - 2  # the row that must not leave the last one alone
            for i in range(start, stop - 1):
                stays[i] = stop - start <= WHOLE or i in (start, last)
        start = stop
    out = [0] * count
    for i in range(1, count):
        out[i] = out[i - 1] + (not stays[i - 1])
    return out


def to_report(board: Board, native: Callable[[dict[str, list[Any]], Any], Any]) -> Any:
    """What `tabular_report` needs, as its own report."""
    import tabular_report as tr

    lead = leading(board)
    name, indent = free(board, "label"), free(board, "indent_level")
    line, piece = free(board, "line"), free(board, "piece")
    columns: dict[str, list[Any]] = {
        name: [
            r.label.replace(" ", NBSP) if r.kind == "size" else r.label
            for r in board.rows
        ],
        indent: [r.indent for r in board.rows],
        line: [_section(r) for r in board.rows],
        piece: _pieces([r.indent for r in board.rows]),
    }
    for c in board.columns:
        texts = [r.cells.get(c.key, "") for r in board.rows]
        if c.align == "left":  # a count stays beside its name
            texts = [x.replace(" (", f"{NBSP}(") for x in texts]
        columns[c.key] = texts
    names = [name]
    if lead:
        columns = {k: [v[i] for i in lead.kept] for k, v in columns.items()}
        del columns[name], columns[indent]
        names = [free(board, f"label_{k + 1}") for k in range(len(lead.heads))]
        columns = dict(zip(names, lead.columns, strict=True)) | columns
    empty = gaps(board, lead)
    group = free(board, "group")
    if any(empty):  # a new number starts a new group
        columns[group] = [*accumulate(map(int, empty))]
    few = len(board.columns) <= FEW
    titles = lead.heads if lead else [board.stub]
    short = 28 if len(board.columns) <= 4 and not lead else SHORT
    shown = {
        n: _unbroken(title, short) or " "
        for n, title in zip(names, titles, strict=True)
    } | {c.key: _whole(_unbroken(c.label) if few else c.label) for c in board.columns}
    report = tr.Report(native(columns, None), columns=shown)
    counts = {c.key: c.count for c in board.columns if c.count is not None}
    if counts and board.count_text:
        report = report.big_n(counts, _unbroken(board.count_text))
    if headings := _tree(board):
        report = report.spanners(headings)
    if lead:
        once = names[:-1] if lead.once else []
        if any(empty):
            report = report.groups(group, *once, display="column", blank_line=group)
        elif once:
            report = report.groups(*once, display="column")
        report = report.page(keep_together=piece)
    else:
        if any(empty):
            report = report.groups(group, display="column", blank_line=True)
        report = report.style(columns=name, indent_by=indent)
        # An indent always means a group here.
        report = report.page(repeat_groups=True, keep_together=piece)
    if keys := [c.key for c in board.columns if not c.align]:
        # A mean and a range do not line up with each other.
        report = report.style(columns=keys, align="decimal", align_by=line)
    if keys := [c.key for c in board.columns if c.align == "all rows"]:
        report = report.style(columns=keys, align="decimal")
    if keys := [c.key for c in board.columns if c.align == "left"]:
        report = report.style(columns=keys, align="left")
    if board.page:
        report = report.page(**board.page)
    return report.footnote(*board.notes) if board.notes else report
