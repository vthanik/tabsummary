"""``ts.from_numbers``: a table from numbers that somebody else has calculated."""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from itertools import count, product
from typing import Any, NoReturn, Self

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from . import _print
from ._ask import Ask, ask
from ._board import Board, Column, Have, Row, RowsBehind
from ._data import Data, Mask, plain, same_value
from ._errors import InputError, nearest, warn
from ._groups import Level, People, levels_of, many
from ._result import Result
from ._steps import _REPLACED, Look, Step, _check_precision, _ends


def from_numbers(
    data: IntoDataFrame,
    *,
    rows: str | Sequence[str],
    columns: str | Sequence[str] | None = None,
    within: str | Sequence[str] | None = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
    group_n: Mapping[str, int] | None = None,
) -> NumbersResult:
    """Create a table from existing results, for example from SAS or R.

    Nothing is calculated. Define the cells with ``.stats()``, using the names of your
    columns: ``.stats("{estimate:.2f} ({low:.2f}, {high:.2f})")``. A list creates
    several rows, ``["Mean (SE): {mean:.1f} ({se:.2f})", "{p}"]``. A column with the
    name ``p``, ``p_value`` or ``pvalue`` prints small values as ``<0.001``.

    A cell is empty if ``data`` has no row for it. If the row exists but the number is
    missing, the cell shows ``NE`` (not estimable), which you can change with
    ``.stats(no_value="")``. A count of 0 is shown as ``0``, without its percent. To
    change this, use ``.stats(zero="0 (0.0)")``.

    Args:
        data: Data frame with your results: one row for each cell of the table, and one
            column for each number, such as ``mean`` and ``sd``. Two rows for the same
            cell raise an error that names the column which tells them apart.
        rows: Column with the row labels. For example ``rows="PARAM"``.
        columns: Column with the groups. Each of its values becomes a column of the
            table. For example ``columns="TRT01A"``.
        within: Column that splits the table into blocks, one below the other, for
            example ``within="PARAM"``. A list, ``["SEX", "PARAM"]``, nests the blocks.
        levels: Order and names of the values in ``rows``, ``columns`` and ``within``.
            Default: the order of the data.
        labels: Labels for the columns with numbers, for example ``labels={"sd":
            "SD"}``. They are used where a cell of ``.stats()`` has no label of its own.
        group_n: Number of subjects in each group, shown as ``N = 86`` in the heading,
            for example ``group_n={"Placebo": 86, "High Dose": 72}``. The key is the
            value in the data or the new name from ``levels``. Requires ``columns``;
            with two columns, it refers to the first. The number is only printed, not
            used in a calculation.

    Returns:
        A `Result`, with the same steps as a calculated table, except for ``.compare()``
        and ``.p_values()``.

    Raises:
        InputError: A column does not exist, or two rows belong to the same cell.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> numbers = pd.DataFrame({
        ...     "quartile": ["Q1", "Median"] * 2, "arm": ["Drug"] * 2 + ["Placebo"] * 2,
        ...     "estimate": [4.1, 9.8, 2.9, 6.4], "low": [3.2, 8.1, 2.2, 5.1],
        ...     "high": [5.3, 11.6, 3.6, 7.9],
        ... })
        >>> table = ts.from_numbers(numbers, rows="quartile", columns="arm")
        >>> table.stats("{estimate:.1f} ({low:.1f}, {high:.1f})").cell("Median", "Drug")
        '9.8 (8.1, 11.6)'
    """
    own: dict[str, str] = {}
    for one in (within, rows):
        own |= one if isinstance(one, Mapping) else {}
    labels = {**own, **(labels or {})}
    table = Data(data, labels)
    said = {
        word: _names(table, what, word)
        for word, what in (("rows", rows), ("columns", columns), ("within", within))
    }
    if not said["rows"]:
        raise InputError('rows=: name the column with the rows, rows=["quartile"].')
    used = [name for names in said.values() for name in names]
    for name in used:
        if used.count(name) > 1:
            raise InputError(
                f"{name} can be listed only once in rows=, columns=, within=."
            )
    if group_n is not None and not said["columns"]:
        raise InputError("from_numbers(): group_n= needs columns=, the groups.")
    question = ask(
        "from_numbers", table, People(table), levels=levels, where=said, group_n=group_n
    )
    return NumbersResult(make, question, Look())


def _names(data: Data, what: Any, word: str) -> list[str]:
    names = [] if what is None else [what] if isinstance(what, str) else [*what]
    return [data.need(name, f"{word}=") for name in names]


# ---- what stands in a cell

_BRACES = re.compile(r"\{([^{}]*)\}")
_OWN_NAME = re.compile(r"([^{}]*[^{}\s]): (?=.*\{)")
_P = re.compile(r"p|p[ ._-]?val(ue)?", re.IGNORECASE)
_PERCENT = re.compile(r"pct|perc|%", re.IGNORECASE)


@dataclass(frozen=True)
class Cell:
    """``"Mean (SE): {mean:.1f} ({se:.2f})"``, taken apart."""

    text: str
    label: str
    parts: tuple[str | tuple[str, str | None], ...]
    """Text as it is, or a column and how exact it prints."""
    named: bool = False
    """Did the user write a name in front?"""

    @property
    def columns(self) -> list[tuple[str, str | None]]:
        return [p for p in self.parts if not isinstance(p, str)]

    @property
    def before_percent(self) -> str | None:
        """How the part before the percent looks, if the percent comes last.

        ``"{n}/{N} ({percent})"`` gives ``"{}/{}"``.
        """
        at = max(i for i, p in enumerate(self.parts) if not isinstance(p, str))
        name, digits = self.columns[-1]
        behind = "".join(p for p in self.parts[at + 1 :] if isinstance(p, str))
        signs = (digits or "").endswith("%") or behind.lstrip().startswith("%")
        if len(self.columns) < 2 or not (signs or _PERCENT.search(name)):
            return None
        front = "".join(p if isinstance(p, str) else "{}" for p in self.parts[:at])
        return front.rstrip(" ([,;-")


def _cells(what: Any, data: Data) -> tuple[Cell, ...]:
    texts = [what] if isinstance(what, str) else what
    good = isinstance(texts, list | tuple) and texts
    if not good or not all(isinstance(t, str) and t.strip() for t in texts):
        raise InputError(
            ".stats(): write one text or a list of texts, with your columns in "
            'braces: .stats("{estimate:.2f} ({low:.2f}, {high:.2f})").'
        )
    return tuple(_cell(text, data) for text in texts)


def _cell(text: str, data: Data) -> Cell:
    if text in data.names:
        return Cell(text, data.label(text), ((text, None),))
    own = _OWN_NAME.match(text)
    body = text[own.end() :] if own else text
    pieces = _BRACES.split(body)
    if any("{" in piece or "}" in piece for piece in pieces[::2]):
        raise InputError(f".stats(): a brace has no partner in {text!r}.")
    if len(pieces) == 1:
        example = next((n for n in data.names if data.is_number(n)), data.names[-1])
        raise InputError(
            f".stats(): {text!r} names no column. Write the names of your columns in "
            f"braces, {{{example}}}. {nearest(text, data.names, 'They are')}"
        )
    parts: list[str | tuple[str, str | None]] = []
    for i, piece in enumerate(pieces):
        if i % 2 == 0:
            parts += [piece] if piece else []
            continue
        name, _, digits = piece.partition(":")
        name, digits = data.need(name.strip(), ".stats()"), digits.strip()
        if digits:
            _check_precision(digits)
        parts.append((name, digits or None))
    label = own[1].strip() if own else _shown(parts, data)
    return Cell(text, label, tuple(parts), bool(own))


def _shown(parts: Sequence[Any], data: Data) -> str:
    """The name of a cell without an own one: ``"estimate (low, high)"``."""
    return "".join(p if isinstance(p, str) else data.label(p[0]) for p in parts)


# ---- the table


def make(ask: Ask, look: Look) -> Board:
    board = ask.board(look)
    data, said = ask.data, ask.options["where"]
    within, rows, columns = said["within"], said["rows"], said["columns"]
    names = [*within, *rows]
    known = {n: _levels(ask, n) for n in (*names, *columns)}
    for name, levels in known.items():
        shown = np.any([one.mask for one in levels], axis=0)
        if name in rows[1:]:
            shown |= _empty(data, rows[rows.index(name) :])
        note_lost(data, board, name, shown)
    lines = [
        Line(names, path, mask, _cells_of(ask, look, names, path, mask))
        for path, mask in _walk(data, names, len(within), known)
    ]
    if columns:
        places = _groups(ask, board, columns[0], [known[n] for n in columns])
    else:
        places = _texts(board, lines)
    _rows(ask, board, len(within), lines, places)
    if any(n in data.labels for n in names):  # only with a name of the user
        heads = [data.label(n) for n in names]
        board.heads, board.stub = heads, heads[-1]
    return board


def note_lost(data: Data, board: Board, name: str, shown: Mask) -> None:
    """The rows of the data that stand nowhere, because of this column."""
    empty, label = data.codes(name)[0] < 0, data.label(name)
    if lost := int((~shown & empty).sum()):
        board.note(f"Excluded: {many(lost, 'row')} with missing {label}.")
    if lost := int((~shown & ~empty).sum()):
        board.note(f"Excluded: {many(lost, 'row')} with another value of {label}.")


@dataclass(frozen=True)
class Line:
    """What the table says in one place of ``rows=``: ``("Safety set", "Treated")``."""

    names: Sequence[str]
    path: tuple[str, ...]
    mask: Mask
    cells: tuple[Cell, ...]


def _empty(data: Data, names: Sequence[str]) -> Mask:
    """The rows of the data in which all these columns are empty."""
    out: Mask = np.all([data.codes(n)[0] < 0 for n in names], axis=0)
    return out


def _walk(
    data: Data, names: Sequence[str], outer: int, known: Mapping[str, list[Level]],
    mask: Mask | None = None, path: tuple[str, ...] = (),
) -> Iterator[tuple[tuple[str, ...], Mask]]:  # fmt: skip
    """Every row of the table.

    One without a name in the last column of ``rows=`` is the row above.
    """
    here, below = names[len(path)], names[len(path) + 1 :]
    for one in known[here]:
        own = one.mask if mask is None else mask & one.mask
        if not own.any() and len(names) > 1:
            continue
        deeper = (*path, one.label)
        if not below:
            yield deeper, own
            continue
        if len(path) >= outer and (above := own & _empty(data, below)).any():
            yield deeper, above
        yield from _walk(data, names, outer, known, own, deeper)


def _all_numbers(ask: Ask) -> list[str]:
    """What the cells show if nothing is written."""
    said = {n for names in ask.options["where"].values() for n in names}
    return [n for n in ask.data.names if n not in said]


def _cells_of(
    ask: Ask, look: Look, names: Sequence[str], path: tuple[str, ...], mask: Mask
) -> tuple[Cell, ...]:
    """The cells of one row. The last step that says something about it wins."""
    texts: Any = _all_numbers(ask)
    context = RowsBehind(ask.data, mask, dict(zip(names, path, strict=False)))
    for i, step in enumerate(look.steps):
        if step.kind == "cells":
            texts = step.what
        elif step.kind == "cells by row":
            found = look._look_up(i, None, context)
            texts = found.value if found else texts
    if not texts:
        raise InputError("from_numbers(): the data have no column with numbers.")
    return _cells(texts, ask.data)


def _levels(ask: Ask, name: str) -> list[Level]:
    """The values of a column, in the order of the data if nothing else is known."""
    data, said = ask.data, dict(ask.levels)
    if name not in said and data.declared(name) is None and data.partner(name) is None:
        said[name] = data.codes(name)[1]
    levels = levels_of(data, name, said)
    if not levels:
        raise InputError(f"{name} has no values.")
    return levels


@dataclass(frozen=True)
class Place:
    """A column of the table: a group, or a text."""

    key: str
    mask: Mask | None
    """The rows of the data of this group. ``None``: the column is a text."""


def _texts(board: Board, lines: Sequence[Line]) -> list[Place]:
    """Without groups every text is a column. Rows with the same text share it."""
    found: dict[str, Cell] = {}
    for line in lines:
        for key, cell in _by_name(line.cells).items():
            found.setdefault(key, cell)
    for key, cell in found.items():
        role = "p" if _only_p(cell) else "group"
        board.columns.append(Column(key, cell.label, role=role))
    return [Place(key, None) for key in found]


def _by_name(cells: Sequence[Cell]) -> dict[str, Cell]:
    out: dict[str, Cell] = {}
    for cell in cells:
        key = next(k for i in count() if (k := cell.label + " " * i) not in out)
        out[key] = cell
    return out


def _groups(
    ask: Ask, board: Board, first: str, levels: list[list[Level]]
) -> list[Place]:
    out = []
    people = _people(ask, first, levels[0])
    for chosen in product(*levels):
        mask = np.all([one.mask for one in chosen], axis=0)
        if not mask.any() and len(chosen) > 1:
            continue
        *above, name = names = [one.label for one in chosen]
        key, n = " | ".join(names), people.get(names[0])
        if above and n is not None:
            above[0] += f"\nN = {n}"
        count_ = None if above else n
        board.columns.append(Column(key, name, tuple(above), count_, finished=True))
        out.append(Place(key, mask))
    return out


def _people(ask: Ask, name: str, levels: list[Level]) -> dict[str, int]:
    """The N of each group, by its printed name."""
    said, out = ask.options["group_n"], {}
    if said is None:
        return {}
    if not isinstance(said, Mapping):
        raise InputError(
            "from_numbers(): write the number of subjects of each group, "
            f'group_n={{"{levels[0].label}": 90}}.'
        )
    values = ask.data.codes(name)[1]
    for key, given in said.items():
        n = plain(given)
        if isinstance(n, bool) or not isinstance(n, int | float) or n < 0 or n % 1:
            raise InputError(
                f"from_numbers(): group_n= needs a whole number for {key!r}, "
                f"not {given!r}."
            )
        for one in levels:
            own = [values[i] for i in np.flatnonzero(one.hits[:-1])]
            if one.label == key or any(same_value(v, key) for v in own):
                out[one.label] = int(n)
                break
        else:
            raise InputError(
                f"from_numbers(): group_n= has {key!r}, and {name} has no such group. "
                + nearest(key, [one.label for one in levels], "The groups are")
            )
    return out


def _only_p(cell: Cell) -> bool:
    return len(cell.parts) == 1 and all(_P.fullmatch(name) for name, _ in cell.columns)


def _rows(
    ask: Ask, board: Board, outer: int, lines: Sequence[Line], places: list[Place]
) -> None:
    """One heading for each level but the last, and there the numbers."""
    before: tuple[str, ...] = ()
    differ = any(step.kind == "cells by row" for step in board.look.steps)
    groups = places[0].mask is not None if places else False
    for line in lines:
        path, cells = line.path, line.cells
        # a cell with a name keeps it if the rows have different cells
        several = groups and (len(cells) > 1 or (differ and cells[0].named))
        for depth in range(len(path) if several else len(path) - 1):
            if path[: depth + 1] != before[: depth + 1]:
                kind = "outer" if depth < outer else "heading"
                block = " | ".join(path[: depth + 1])
                board.rows.append(Row(path[depth], {}, depth, kind, block))
        before = path
        for cell in cells if groups else [None]:
            depth = len(path) - (not several)
            row = Row(
                cell.label if several and cell else path[-1], {}, depth,
                "value" if depth == 0 else "level",
                " | ".join(path if several else path[:-1] or path),
                line=cell.text if cell else "numbers",
            )  # fmt: skip
            _fill(ask, board, row, line, places, cell)
            board.rows.append(row)


def _fill(
    ask: Ask, board: Board, row: Row, line: Line, places: list[Place],
    same: Cell | None,
) -> None:  # fmt: skip
    """``same``: the cell of all groups."""
    pairs = [*zip(line.names, line.path, strict=False)]
    by_name = _by_name(line.cells)
    for place in places:
        cell = same or by_name.get(place.key)
        own = line.mask if place.mask is None else line.mask & place.mask
        found = np.flatnonzero(own)
        if len(found) > 1:
            _two_rows(ask, found, [*line.path, place.key])
        if not len(found) or cell is None:
            continue
        name, level = pairs[-1]
        base = {
            "table": "numbers", "column": name, "level": level,
            "within": ", ".join(f"{n} = {v}" for n, v in pairs[:-1]),
            "group": "" if place.mask is None else place.key, "versus": None,
            "count": None, "out_of": None,
        }  # fmt: skip
        row.cells[place.key] = _text(ask, board, cell, int(found[0]), own, base)
        row.behind[place.key] = partial(np.copy, own)


def _two_rows(ask: Ask, found: Any, where: list[str]) -> NoReturn:
    said = {name for names in ask.options["where"].values() for name in names}
    data = ask.data
    apart = [
        n
        for n in data.names
        if n not in said
        and not data.is_number(n)
        and len({data.values(n)[i] for i in found}) > 1
    ]
    what = "Another column tells" if not apart else f"{' and '.join(apart)} tell"
    what += "s" if len(apart) == 1 else ""
    raise InputError(
        f"{ask.name}(): {len(found)} rows of your data belong to {', '.join(where)}, "
        f"and a cell takes one. {what} them apart: name it in rows=, columns= or "
        "within=."
    )


def _text(
    ask: Ask, board: Board, cell: Cell, at: int, mask: Mask, base: dict[str, Any]
) -> str:
    texts = []
    context = RowsBehind(ask.data, mask)
    for name, digits in cell.columns:
        value = ask.data.values(name)[at]
        text = _number(ask, board, name, value, digits, context)
        board._add(name, value, text, None, base, Have({}))
        texts.append(text)
    if nobody := _nobody(ask, board, cell, at, texts):
        return nobody
    if all(text == board.look.no_value for text in texts):
        return board.look.no_value
    rest = iter(texts)
    return board.joined(p if isinstance(p, str) else next(rest) for p in cell.parts)


def _nobody(
    ask: Ask, board: Board, cell: Cell, at: int, texts: Sequence[str]
) -> str | None:
    """``0``, and not ``0 (0.0)``: a count of nobody, and its percent behind it."""
    before = cell.before_percent
    if before is None:
        return None
    first, last = (ask.data.values(cell.columns[i][0]) for i in (0, -1))
    if first[at] != 0 or last[at] not in (0, None):
        return None
    if not all(isinstance(v, int | float) and v % 1 == 0 for v in first if v):
        return None  # a mean
    zero = board.look.zero
    return before.format(*texts) if zero is None else board.ours(zero)


def _number(
    ask: Ask, board: Board, name: str, value: Any, digits: str | None, context: Any
) -> str:
    look, said = board.look, digits
    for i, step in enumerate(look.steps):
        if step.kind == "precision of all" and not _P.fullmatch(name):
            look.used.add((i, ()))
            said = digits or step.what
        elif step.kind == "precision by column":
            found = look._look_up(i, name, context)
            said = digits or (found.value if found else said)
    if value is None:
        return look.no_value
    if isinstance(value, bool) or not isinstance(value, int | float):
        return str(value).strip()
    if np.isinf(value):
        return "∞" if value > 0 else "-∞"
    if _P.fullmatch(name):
        return board.ours(_print.p_value(float(value), said or ".3f"))
    own = ask.once(("places", name), lambda: _places(ask.data, name))
    if said is None:
        return board.ours(_print.rounded(float(value), own.same))
    return board.ours(_print.number(float(value), said, own))


MEASURED = 6
"""Nobody measures or types more decimals. Such a number was calculated."""


def _places(data: Data, name: str) -> _print.Places:
    values = [v for v in data.values(name) if isinstance(v, int | float)]
    own = _print.places(values)
    return own if own.data <= MEASURED else _print.Places(own.same, own.centre)


class NumbersResult(Result):
    """A table of finished numbers, created by `ts.from_numbers`."""

    def _build(self) -> Board:
        return self._make(self._ask, self._look)

    def stats(  # type: ignore[override]
        self, cells: Any = None, *, zero: str | None = None,
        no_value: str | None = None, **other: Any,
    ) -> Self:  # fmt: skip
        """Write the cells of the table, with your column names in braces.

        Args:
            cells: Format of a cell, ``"{estimate:.2f} ({low:.2f}, {high:.2f})"``, or a
                list with one format for each row. Text before a colon is the label of
                the row: ``"Mean (SE): {mean:.1f} ({se:.2f})"``. A dictionary gives
                single rows their own format:
                ``{"PARAM": {"tmax": ["n: {n}", "Median: {median:.1f}"]}}``.
            zero: Text of a cell with a count of 0. It applies to a format with a count
                and a percent at the end, such as ``"{n} ({pct:.1f})"``. Default:
                ``"0"``.
            no_value: Text for an empty number. Default: ``"NE"``. A cell without a row
                in your data stays empty.
            **other: Not available for finished numbers.

        Raises:
            InputError: A column does not exist, or the format is not valid.
        """
        if other:
            raise InputError(
                f".stats(): {next(iter(other))}= does not fit finished numbers. Write "
                "the text of the cell, with your columns in braces."
            )
        steps = []
        if isinstance(cells, Mapping):
            self._check_rows(cells)
            steps.append(Step("cells by row", dict(cells)))
        elif cells is not None:
            _cells(cells, self._ask.data)
            if any(s.kind == "cells by row" for s in self._look.steps):
                warn(_REPLACED.format(".stats()"))
            steps.append(Step("cells", cells if isinstance(cells, str) else [*cells]))
        for kind, text in (("zero", zero), ("no value", no_value)):
            if text is not None:
                if not isinstance(text, str):
                    raise InputError(f".stats(): {text!r} must be a text.")
                steps.append(Step(kind, text))
        if not steps:
            _cells(None, self._ask.data)
        return self._add(*steps)

    def _check_rows(self, cells: Mapping[Any, Any]) -> None:
        data, said = self._ask.data, self._ask.options["where"]
        known = [*said["within"], *said["rows"]]
        for path, what in _ends(cells, ".stats()"):
            for name in path[::2]:
                if data.need(name, ".stats()") not in known and len(path) > 1:
                    raise InputError(
                        f".stats(): {name} is not in rows= or within=. A dictionary "
                        "says what stands in single rows. "
                        + nearest(name, known, "Their columns are")
                    )
            if len(path) % 2:
                one = _levels(self._ask, known[-1])[0].label
                raise InputError(
                    f".stats(): {path[-1]!r} is a column. To change single rows, "
                    f'write a value behind it, .stats({{"{known[-1]}": '
                    f'{{"{one}": ...}}}}).'
                )
            _cells(what, data)

    def precision(self, what: Any = None, **columns: Any) -> Self:
        """Set the number of decimals of your columns: ``.precision(estimate=".2f")``.

        Args:
            what: One format for all columns, ``".2f"``, or a dictionary with a format
                for each column or each row: ``{"PARAM": {"Potassium": ".1f"}}``.
            **columns: Format of single columns, by name.

        Raises:
            InputError: The format or the column does not exist, or the column has its
                decimals in ``.stats()``.
        """
        if what is None and not columns:
            raise InputError('.precision(): say how exact, .precision(".2f").')
        steps = []
        if isinstance(what, Mapping):
            columns = {**what, **columns}
        elif what is not None:
            steps.append(Step("precision of all", what))
        if columns:
            steps.append(Step("precision by column", columns))
        written: dict[Any, Any] = {(): _all_numbers(self._ask)}
        for old in self._look.steps:
            if old.kind == "cells":
                written = {(): old.what}
            elif old.kind == "cells by row":
                written |= dict(_ends(old.what, ".stats()"))
        cells = [c for t in written.values() if t for c in _cells(t, self._ask.data)]
        fixed = {name: (digits, c.text) for c in cells for name, digits in c.columns}
        for name in {n for c in cells for n, digits in c.columns if not digits}:
            del fixed[name]
        for step in steps:
            for path, text in _ends(step.what, ".precision()"):
                _check_precision(text)
                if path and path[-1] in fixed:
                    digits, cell_ = fixed[path[-1]]
                    raise InputError(
                        f".precision(): {path[-1]} is fixed at {digits} in "
                        f".stats({cell_!r}). Change it there."
                    )
        return self._add(*steps)

    def compare(self, *_: Any, **__: Any) -> NoReturn:
        """Not available for finished numbers."""
        _finished(".compare()")

    def p_values(self, *_: Any, **__: Any) -> NoReturn:
        """Not available for finished numbers."""
        _finished(".p_values()")

    def subgroups(self, *_: Any, **__: Any) -> NoReturn:
        """Not available for finished numbers."""
        _finished(".subgroups()")


def _finished(word: str) -> NoReturn:
    raise InputError(
        f"{word}: these numbers are finished, and it needs the data of the subjects. "
        "If you have the result, put it into a column of your numbers."
    )
