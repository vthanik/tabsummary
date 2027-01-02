"""``.stat_labels()``: the names of the statistics in another way.

The table is arranged with its usual names. Each name that holds a statistic is a
`StatName` and knows its two parts, so it can print without one, or with another text.
The column for the names is made in ``_to_report.py``.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from copy import copy
from dataclasses import replace
from typing import Any

from ._arrange import Page, Stub, level_of
from ._board import Column, Row, paths
from ._errors import InputError, nearest
from ._words import StatName, read

Said = Mapping[str, Any]
"""``{"names": {...}, "visible": True, "must": [...]}``."""
WHERE = "{} where no other statistic is named."
"""The note, if the rows that could lose their name have different statistics."""

CONFUSED = (
    {"mean", "median", "geometric mean", "trimmed mean"},
    {"sd", "se", "geometric sd", "geometric se"},
    {"min", "max", "q1", "q3"},
)
"""Statistics that a reader cannot tell apart by their numbers."""


def with_names(pages: Sequence[Page], said: Said) -> list[Page]:
    """The pages as the steps want the names. ``said``: see ``tabreport``."""
    if not said["names"] and said["visible"]:
        return [*pages]
    new = _names_by_label(said["names"])
    own = {name: text for name, text in said["names"].items() if name in said["must"]}
    _check([*_labels(own)], pages)
    often = [] if said["visible"] else _can_go(pages, new)
    goes = often[0] if often else None
    _check_apart(pages, new)
    out = [_page(one, new, said, goes) for one in pages]
    for one in out if len(often) > 1 else []:
        one.board.notes = [*one.board.notes, WHERE.format(goes)]
    if not said["visible"]:
        _check_printed(own.values(), out)
    return out


def _check_printed(new: Iterable[str], pages: Sequence[Page]) -> None:
    """A theme can hide the name that a step of the table writes in another way."""
    printed = "\n".join(str(x) for page in pages for x in _texts(page))
    for text in new:
        if text not in printed:
            raise InputError(
                f"stat_labels(): {text!r} prints nowhere, because visible=False hides "
                "this name. Write .stat_labels({...}, visible=True) to show it."
            )


def _can_go(pages: Sequence[Page], new: Mapping[str, str]) -> list[str]:
    """The statistics that could print without their name, the most frequent first.

    Only the first one does. Else a mean (SD) and a mean (SE) would look the same.
    """
    found: Counter[str] = Counter()
    for page in pages:
        board = page.board
        alike = _alike(board.rows, _Names(new, False))
        stay = {id(row.label) for i, row in enumerate(board.rows) if i in alike}
        around = [board.cell_text, *(text for _, text in page.stub.names)]
        for above, _ in paths(board.rows):
            if not any(above[-1].cells.values()):
                continue
            labels = [row.label for row in above[::-1]]
            near = [*labels, *above[-1].at.values(), *around]
            one = next((x for x in near if isinstance(x, StatName) and x.stat), None)
            if one is None or one.own or id(one) in stay:
                continue
            if one.name or one is board.cell_text:
                found[_renamed(one.stat, new)] += 1
    return [stat for stat, _ in found.most_common()]


def _labels(names: Iterable[str]) -> list[tuple[str, str]]:
    """What the user writes, and what it prints as: "mean (sd)", "Mean (SD)"."""
    out = []
    for name in names:
        try:
            cell = read(name)
            out.append((name, str(cell.label(level_of(cell)))))
        except InputError:  # the printed text, such as "Min, Max" or "P2.5"
            out.append((name, name))
    return out


def _names_by_label(names: Mapping[str, str]) -> dict[str, str]:
    found = {name.strip().lower(): new for name, new in names.items()}
    return {**{label.lower(): names[name] for name, label in _labels(names)}, **found}


def _check(names: Sequence[tuple[str, str]], pages: Sequence[Page]) -> None:
    """Stop at a name that stands nowhere in the table."""
    known = dict.fromkeys(one for page in pages for one in _stats_of(page))
    for name, label in names:
        if any(_renamed(one, {label.lower(): ""}) != one for one in known):
            continue
        shown = [one.lower() for one in known] if name.islower() else known
        compared = any(c.role == "effect" for page in pages for c in page.board.columns)
        raise InputError(
            f"stat_labels(): the rows of this table have no statistic {name!r}. "
            + nearest(name, shown, "The names are")
            + " For the columns of a comparison write .column_headers()." * compared
        )


def _check_apart(pages: Sequence[Page], new: Mapping[str, str]) -> None:
    """Stop if a mean is called "Median", or if two statistics get one name."""
    known = dict.fromkeys(one for page in pages for one in _stats_of(page))
    lower = {one.lower() for one in known}
    for one in known:
        text = _renamed(one, new)
        if text.lower() != one.lower() and text.lower() in lower:
            raise InputError(
                f"stat_labels(): {one!r} would print as {text!r}, and {text!r} is the "
                "name of another statistic in this table. Write another text."
            )
        if _confused(one, text):
            raise InputError(
                f"stat_labels(): {one!r} would print as {text!r}, but {text!r} is the "
                "name of another statistic. Write another text."
            )
    names = _Names(new, True)
    for board in [page.board for page in pages]:
        rows = [board.rows[i].label for i in _alike(board.rows, names)]
        _check_pairs({str(one): names(one) for one in rows})
        columns: dict[tuple[str, ...], dict[str, str]] = {}
        for path in map(_path, board.columns):
            if isinstance(path[-1], StatName):
                columns.setdefault(path[:-1], {})[path[-1]] = names(path[-1])
        for beside in columns.values():
            _check_pairs(beside)


def _check_pairs(new: Mapping[str, str]) -> None:
    """Stop if two names that stand side by side would be one."""
    first: dict[str, str] = {}
    for old, text in new.items():
        other = first.setdefault(text.strip().lower(), old)
        if other != old:
            raise InputError(
                f"stat_labels(): {other!r} and {old!r} would both print as {text!r}. "
                "Give each statistic a text of its own."
            )


def _confused(old: str, new: str) -> bool:
    """A mean called "Median". "Range" for "Min, Max" is another name of the same."""
    try:
        pairs = zip(read(old).slots, read(new).slots, strict=False)
    except InputError:  # an own text, such as "Average"
        return False
    return any(
        a.base != b.base and {a.base, b.base} <= alike
        for a, b in pairs for alike in CONFUSED
    )  # fmt: skip


def _stats_of(page: Page) -> Iterable[str]:
    """The names of the statistics of a page, as they print."""
    yield from (one.stat for one in _texts(page) if isinstance(one, StatName))


def _texts(page: Page) -> list[str]:
    """Each text of a page that can be the name of a statistic."""
    board = page.board
    texts = [row.label for row in board.rows] + [board.cell_text]
    texts += [x for row in board.rows for x in row.at.values()]
    texts += [x for column in board.columns for x in _path(column)]
    return texts + [text for _, text in page.stub.names]


def _path(column: Column) -> tuple[str, ...]:
    return column.path or (*column.spanners, column.label)


def _renamed(stat: str, new: Mapping[str, str]) -> str:
    """The new text of a statistic, also inside "Events, n (%)"."""
    if (whole := new.get(stat.lower())) is not None:
        return whole
    for old, text in new.items():
        if "(" in old:  # "min" is not the first half of "Min, max"
            found = rf"(?<![^\s]){re.escape(old)}(?![^,])"
            stat = re.sub(found, text.replace("\\", r"\\"), stat, flags=re.IGNORECASE)
    return stat


def _page(page: Page, new: Mapping[str, str], said: Said, goes: str | None) -> Page:
    """``goes``: the one statistic whose name does not print."""
    names = _Names(new, said["visible"], goes)
    # The line above a block gives its name to the column, if there is one.
    above = _Names(new, said["visible"], goes)
    board = copy(page.board)
    alike = _alike(board.rows, _Names(new, said["visible"]))
    board.rows = [
        replace(
            row, old=row.label, at={k: above(v) for k, v in row.at.items()},
            label=above(row.label) if row.section else names(row.label, i in alike),
        )
        for i, row in enumerate(board.rows)
    ]  # fmt: skip
    board.columns = [_column(one, new) for one in board.columns]
    board.cell_text = names(board.cell_text, True) if (
        said["visible"] or getattr(board.cell_text, "own", False)
    ) else ""  # fmt: skip
    stub = Stub(tuple((k, above(v)) for k, v in page.stub.names), page.stub.folds)
    board.stub = stub.text()
    return replace(page, board=board, stub=stub)


class _Names:
    def __init__(
        self, new: Mapping[str, str], visible: bool, goes: str | None = None
    ) -> None:
        """``goes``: with ``visible=False`` only this name goes. None: every one."""
        self.new, self.visible, self.goes = new, visible, goes

    def __call__(self, text: str, keep: bool = False) -> str:
        """``keep``: also where the name could go, because it tells two rows apart."""
        if not isinstance(text, StatName):
            return text
        name, stat = text.name, _renamed(text.stat, self.new)
        if not name:
            return StatName(stat, "", stat, text.own)
        keep = keep or self.visible or text.own or self.goes not in (None, stat)
        if text == name or not keep:  # without the statistic
            return StatName(name, name, stat, text.own)
        same = stat == text.stat
        return StatName(text if same else f"{name}, {stat}", name, stat, text.own)


def _alike(rows: Sequence[Row], names: _Names) -> set[int]:
    """The rows that would have one name without their statistics."""
    where = [(tuple(map(id, above[:-1])), names(above[-1].label).strip().lower())
             for above, _ in paths(rows)]  # fmt: skip
    twice = Counter(where)
    return {i for i, one in enumerate(where) if twice[one] > 1}


def _column(old: Column, new: Mapping[str, str]) -> Column:
    """Names of statistics. A comparison is for ``.column_headers()``."""

    def text(one: str) -> str:
        return _renamed(one, new) if isinstance(one, StatName) else one

    return replace(
        old, label=text(old.label), spanners=tuple(map(text, old.spanners)),
        path=tuple(map(text, old.path)),
    )  # fmt: skip
