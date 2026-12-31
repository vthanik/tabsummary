"""From the board to ``great_tables`` and to ``tabreport``."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from functools import partial
from html import escape
from itertools import accumulate
from typing import Any, Literal

from . import _abbreviations
from ._board import RAISED, Board, section
from ._leading import gaps, leading

NBSP = "\u00a0"


_TAIL = re.compile(rf"(?:{RAISED}[A-Za-z]+|\*+)$")
"""Letters or stars behind the numbers of a cell."""


def _without_tail(text: str) -> tuple[str, str]:
    found = _TAIL.search(text)
    return (text[: found.start()], found[0]) if found else (text, "")


def _mark(board: Board) -> Literal[","] | None:
    """The decimal mark for lining up. ``None``: the texts decide."""
    return "," if board.mark == "," and not board.quotes else None


def aligned(board: Board, measure: Callable[[str], int]) -> list[list[str]]:
    """The cells of each column, with the numbers below each other."""
    from tabreport._align import align

    out = []
    for column in board.columns:
        texts = [r.cells.get(column.key, "") for r in board.rows]
        if column.align == "left" or not texts:
            out.append(texts)
            continue
        lines = [section(r, column.key) for r in board.rows]
        sections = [lines.index(line) for line in lines]
        own = [0] * len(texts) if column.align == "all rows" else sections
        # The N of a section stands in the middle.
        sizes = {i: x for i, x in enumerate(texts) if board.rows[i].kind == "block"}
        both = [_without_tail("" if i in sizes else x) for i, x in enumerate(texts)]
        found = align([text for text, _ in both], own, measure, _mark(board))
        tails = [tail for _, tail in both]
        widest = max(map(measure, tails))
        for i, tail in enumerate(tails):
            number = found[i].rstrip(NBSP)
            room = found[i][len(number) :] + NBSP * (widest - measure(tail))
            found[i] = sizes.get(i, number + tail + room)
        out.append(found)
    return out


FIGURE, SIGN = "\u2007", "\u2004"
"""Spaces as wide as a digit, and as wide as a minus."""


def _level(texts: list[str], sections: list[str], mark: str | None) -> list[str]:
    """Put the second number of each cell below the others, and so on.

    `tabreport` does it for cells that end in the same way. Of the others, with
    ``*`` and with ``**``, it lines up only the first number.
    """
    from tabreport._align import _NUMBER, _SWAP, align

    if mark == ",":  # as with a point, and back
        swapped = [text.translate(_SWAP) for text in texts]
        return [x.translate(_SWAP) for x in _level(swapped, sections, ".")]
    both = [_without_tail(text) for text in texts]
    if not any(tail for _, tail in both) or any("\n" in text for text in texts):
        return texts
    found = [_NUMBER.search(text) for text, _ in both]
    ends = [
        one.end() if one else len(text)
        for one, (text, _) in zip(found, both, strict=True)
    ]
    rest = align(
        ["0" + text[end:] for end, (text, _) in zip(ends, both, strict=True)],
        [sections.index(one) for one in sections],
        _width,
        mark,
    )
    return [
        text[:end] + re.sub(f"{NBSP}+", _spaces, more[1:].rstrip(NBSP)) + tail
        for end, more, (text, tail) in zip(ends, rest, both, strict=True)
    ]


def _spaces(found: re.Match[str]) -> str:
    """The same room, in spaces that stay."""
    digits, sign = divmod(len(found[0]), 2)
    return FIGURE * digits + SIGN * sign


def _raised(text: str) -> Any:
    """A cell for `tabreport` with raised letters.

    Cells without letters, and empty ones, get the same signs. `tabreport` counts
    the signs, so that a column would otherwise be too wide.
    """
    import tabreport as tr

    number, letters = _without_tail(text)
    if not letters.startswith(RAISED):
        number, letters = text, ""
    number = re.sub(r"([\\*_`~^\[\]&]|<(?=[A-Za-z/!]))", r"\\\1", number)
    return tr.markdown(f"{number}<sup>{letters[1:]}</sup>")


def _html(text: str) -> str:
    number, letters = _without_tail(text.rstrip(NBSP + FIGURE))
    if not letters.startswith(RAISED):
        return escape(text)
    room = text[len(number) + len(letters) :]
    return f"{escape(number)}<sup>{letters[1:]}</sup>{room}"


def _with_tail(board: Board, sign: str) -> list[str]:
    """The columns with letters (``RAISED``) or with stars (``"*"``) in a cell."""
    return [
        c.key
        for c in board.columns
        if any(_without_tail(r.cells.get(c.key, ""))[1][:1] == sign for r in board.rows)
    ]


def free(board: Board, name: str) -> str:
    """This name, or ``row_name`` if a group of the user is called so."""
    while any(c.key == name for c in board.columns):
        name = f"row_{name}"
    return name


def _width(text: str) -> int:
    """In spaces: a digit is about two wide, a point one."""
    wide = sum(2 if c.isdigit() or c in "<>=+" else 1 for c in text)
    return wide + round(0.4 * text.count("*"))


def _on_screen(text: str) -> str:
    """The room in a cell, in spaces that are as wide as a digit in every font."""

    def room(found: re.Match[str]) -> str:
        digits, rest = divmod(len(found[0]), 2)
        return FIGURE * digits + NBSP * rest

    return re.sub(f"{NBSP}{{2,}}", room, text).replace(" ", NBSP)


def _marked(
    board: Board, lead: Any, empty: Sequence[bool]
) -> dict[str, list[tuple[int, str]]]:
    """The notes of single cells, and where they stand: the row and the column.

    ``empty``: the rows with an empty line above them, if the lines are rows too.
    """
    kept = lead.kept if lead else range(len(board.rows))
    out: dict[str, list[tuple[int, str]]] = {text: [] for text in board.marks}
    for place, i in enumerate(kept):
        for c in board.columns:
            if text := board.rows[i].marks.get(c.key):
                out[text].append((place + sum(empty[: place + 1]), c.key))
    return out


def _these(rows: list[bool], frame: Any) -> list[bool]:
    """What ``rows=`` of `tabreport` calls: these rows, whatever the data are."""
    return rows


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
    for c, texts in zip(board.columns, aligned(board, _width), strict=True):
        if c.align != "left":
            texts = [_on_screen(text) for text in texts]
        columns[c.key] = [texts[i] for i in lead.kept] if lead else texts
    indents = [0 if lead else r.indent for r in board.rows]
    empty = gaps(board, lead)
    for i in reversed([i for i, gap in enumerate(empty) if gap]):
        indents.insert(i, 0)
        for texts in columns.values():
            texts.insert(i, NBSP if texts is columns[names[0]] else "")
    table = GT(native(columns, None))
    marks = board.marks
    marked = {f"{mark} {text}" for text, mark in marks.items()}
    for c in board.columns:
        text = "\n".join(filter(None, (c.label, board.count_of(c))))
        labels[c.key] = _heading(text)
    table = table.cols_label(labels).cols_align("left", names)
    if keys:
        table = table.cols_align("center", keys)
    if raised := _with_tail(board, RAISED):
        table = table.fmt(_html, columns=raised)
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
    for note in [x for x in board.all_notes if x not in marked]:
        table = table.tab_source_note(note)
    for text, places in _marked(board, lead, empty).items():
        spots: Any = [loc.body(columns=key, rows=[i]) for i, key in places]
        table = table.tab_footnote(text, spots, placement="right")
    if marks:
        table = table.opt_footnote_marks("numbers" if board.numbered else "letters")
    return table.tab_options(
        table_font_size="10pt",
        data_row_padding="3px",
        table_body_hlines_style="none",
        column_labels_border_top_color="black",
        column_labels_border_bottom_color="black",
        table_body_border_top_color="black",
        table_body_border_bottom_color="black",
        table_border_top_style="none",
        table_border_bottom_style="none",
        source_notes_font_size="9pt",
        # All digits are equally wide, so numbers line up in every font.
        table_additional_css=[".gt_table {font-variant-numeric: tabular-nums;}"],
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
    """Keep "(95% CI)" on one line."""
    return _BRACKET.sub(lambda found: found[0].replace(" ", NBSP), label)


def _pieces(indents: list[int], apart: Sequence[bool] = ()) -> list[int]:
    """The rows that stay on one page have the same number.

    A heading stays with the row below it. Up to six rows below one heading stay
    together, and of more rows the first two and the last two. A row with ``apart``
    starts a new part.
    """
    count = len(indents)
    apart = apart or [False] * count
    heading = [i + 1 < count and indents[i + 1] > indents[i] for i in range(count)]
    stays = heading[:]
    start = 0
    while start < count:
        stop = start + 1
        if not heading[start]:
            while (
                stop < count
                and indents[stop] == indents[start]
                and not (heading[stop] or apart[stop])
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
    """What `tabreport` needs, as its own report."""
    import tabreport as tr

    lead = leading(board)
    name, indent = free(board, "label"), free(board, "indent_level")
    line, piece = free(board, "line"), free(board, "piece")
    columns: dict[str, list[Any]] = {
        name: [
            r.label.replace(" ", NBSP) if r.kind == "size" else r.label
            for r in board.rows
        ],
        indent: [r.indent for r in board.rows],
        piece: _pieces([r.indent for r in board.rows], [r.apart for r in board.rows]),
    }
    below: dict[str, list[str]] = {}
    """The columns whose numbers line up in the same rows, by the name of the rows."""
    for c in board.columns:
        lines = [section(r, c.key) for r in board.rows]
        same = next((k for k in below if columns[k] == lines), None)
        if same is None:
            same = f"{line}_{len(below)}" if below else line
            columns[same] = lines
        below.setdefault(same, []).append(c.key)
        texts = [r.cells.get(c.key, "") for r in board.rows]
        if c.align == "left":  # a count stays beside its name
            texts = [x.replace(" (", f"{NBSP}(") for x in texts]
        elif not c.align:
            texts = _level(texts, lines, _mark(board))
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
    counts = {c.key: c.count for c in board.columns if c.count is not None}
    if "{n}" not in board.count_text:  # another text, or none
        counts = {}
    for c in board.columns:
        if c.key not in counts and (below_it := board.count_of(c)):
            shown[c.key] = f"{shown[c.key]}\n{_unbroken(below_it)}"
    report = tr.Report(native(columns, None), columns=shown)
    if counts:
        size = "\n".join(filter(None, (board.count_text, board.cell_text)))
        report = report.show_n(counts, _unbroken(size))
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
    for rows, own in below.items():
        if keys := [c.key for c in board.columns if c.key in own and not c.align]:
            # A mean and a range do not line up with each other.
            report = report.style(columns=keys, align="auto", align_by=rows)
    if keys := [c.key for c in board.columns if c.align == "all rows"]:
        report = report.style(columns=keys, align="auto")
    for rows, own in below.items() if not lead else ():
        # The N of a section in the middle, as the N of the headings
        sizes = {
            section(r, own[0]) for r in board.rows if r.kind == "block" and r.cells
        }
        if keys := [c.key for c in board.columns if c.key in own and c.align != "left"]:
            if sizes:
                report = report.style(
                    rows={rows: sorted(sizes)}, columns=keys, align="center"
                )
    if keys := [c.key for c in board.columns if c.align == "left"]:
        report = report.style(columns=keys, align="left")
    if raised := _with_tail(board, RAISED):
        report = report.style(columns=raised, format=_raised)
        # The marks of notes must not look like letters, or like stars.
        marks: Any = "numbers" if _with_tail(board, "*") else "symbols"
        report = report.page(footnote_marks=marks)
    if board.page:
        report = report.page(**board.page)
    if mark := _mark(board):
        report = report.page(decimal_mark=mark)
    if board.notes:
        report = report.footnote(*board.notes)
    for text, places in _marked(board, lead, []).items():
        for key in dict.fromkeys(key for _, key in places):
            here = [(i, key) in places for i in range(len(columns[key]))]
            report = report.footnote(text, rows=partial(_these, here), columns=key)
    if last := _abbreviations.line(board.short):
        report = report.footnote(last, position="last")
    return report
