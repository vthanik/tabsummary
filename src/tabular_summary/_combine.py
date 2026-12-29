"""``ts.combine``: several tables in one, below each other or beside each other."""

from __future__ import annotations

import re
import warnings
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal, NoReturn

from . import _texts
from ._board import Board, Column, Row
from ._data import Data
from ._errors import InputError, SummaryWarning, nearest, warn
from ._result import Result, _column


def combine(tables: Mapping[str, Result], *, beside: bool = False) -> Combined:
    """Combine several tables into one, one below the other or side by side.

    A step after ``ts.combine``, such as ``.precision(mean=".1f")`` or
    ``.compare("Placebo")``, applies to all tables. For a step that applies to one table
    only, call it before you combine.

    Args:
        tables: Dictionary with a heading for each table, in the order in which they
            appear: ``{"At baseline": baseline, "During the study": events}``. An
            empty heading, ``""``, is not shown, and its table is not indented.
        beside: Position of the tables.
            - ``False``: one below the other, with the headings as rows. All tables need
              the same groups, so pass the same ``by``, ``levels`` and ``total``. N is
              in the heading if it is the same in all tables, otherwise in a row of each
              part. A table of ``ts.from_numbers`` may lack a group.
            - ``True``: side by side, with the headings above the columns. The groups
              may differ, but the tables need at least one row label in common. Cells
              without a counterpart stay empty.

    Returns:
        A `Result` with the combined table.

    Raises:
        InputError: The tables do not have the same groups (``beside=False``) or have no
            row in common (``beside=True``), or a value is not a table of this package.

    Examples:
        >>> import pandas as pd, tabular_summary as ts
        >>> people = pd.DataFrame({
        ...     "arm": ["A", "A", "B", "B"], "age": [61, 70, 58, 66],
        ...     "sex": ["F", "M", "F", "F"],
        ... })
        >>> age = ts.summary(people, "age", by="arm").stats("mean")
        >>> sex = ts.summary(people, "sex", by="arm")
        >>> both = ts.combine({"Age": age, "Sex": sex})
        >>> both.cell("F", "B")
        '2 (100)'
    """
    if not isinstance(tables, Mapping) or not tables:
        raise InputError(
            "ts.combine(): write your heading first, then the table: "
            'ts.combine({"At the start": baseline, "Response": response}).'
        )
    for heading, table in tables.items():
        if not isinstance(heading, str) or (heading and not heading.strip()):
            raise InputError(
                f'ts.combine(): the heading {heading!r} must be a text, or "" for none.'
            )
        if beside and not heading:
            raise InputError(
                "ts.combine(): with beside=True each table needs a heading above its "
                'columns. Write one in the place of "".'
            )
        if not isinstance(table, Result):
            raise InputError(
                f"ts.combine(): {heading!r} is no table of tabular_summary but "
                f"{type(table).__name__!r}. Combine first, and style or save after it."
            )
    return Combined(dict(tables), beside)


class Combined(Result):
    """Several tables in one: see `ts.combine`. Each method changes all of them."""

    def __init__(
        self,
        parts: dict[str, Result],
        beside: bool,
        said: tuple[Mapping[str, str], ...] = (),
    ) -> None:
        self._parts, self._beside, self._said = parts, beside, said
        first = next(iter(parts.values()))
        self._ask, self._look, self._after = first._ask, first._look, ()
        self._sources: dict[tuple[int, str], Data] = {}
        """Which data a cell counts, by its row and column."""
        self._board = self._build()

    def _build(self) -> Board:
        first = next(iter(self._parts.values()))._board
        board = Board(self._look, first.confidence)
        stubs = {part._board.stub for part in self._parts.values()}
        board.stub = first.stub if len(stubs) == 1 else ""
        (_beside if self._beside else _below)(self, board)
        for heading, part in self._parts.items():
            own = part._board
            for text in own.notes:
                shared = all(text in p._board.notes for p in self._parts.values())
                board.note(text if shared else _under(heading, text))
            board.numbers += [
                n | {"table": _under(heading, n["table"])} for n in own.numbers
            ]
            board.tables |= {_under(heading, k): v for k, v in own.tables.items()}
            board.not_made |= {_under(heading, k): v for k, v in own.not_made.items()}
        for said in self._said:
            _texts.change(board, said, ".texts()")
        return board

    def _take(
        self, part: Result, row: Row, new: Row, keys: Mapping[str, str], left: str = ""
    ) -> None:
        """Copy the cells of a row and the numbers behind them.

        A group with statistics or levels side by side has no column of its own. In
        this case, ``left`` is the start of its name.
        """
        for key, text in row.cells.items():
            new.cells[keys[key]] = text
        for key, rows in row.behind.items():
            place = keys.get(key, f"{left}{key}")
            new.behind[place] = rows
            data = (
                part._sources[id(row), key]
                if isinstance(part, Combined)
                else part._ask.data
            )
            self._sources[id(new), place] = data

    # ---- steps

    def _each(self, step: str, what: Any, options: dict[str, Any]) -> Combined:
        """Do a step in every table. A dictionary goes to those that have the column."""
        parts, said = {}, []
        needed = [*what] if isinstance(what, Mapping) and step != "compare" else []
        names = _shown if step == "p_values" else _names
        for name in needed:
            if not any(str(name) in names(part) for part in self._parts.values()):
                known = {n for part in self._parts.values() for n in names(part)}
                raise InputError(
                    f".{step}(): no table has a column {name!r}. "
                    + nearest(name, sorted(known), "They have")
                )
        for heading, part in self._parts.items():
            own = what
            if needed:
                own = {k: v for k, v in what.items() if str(k) in names(part)}
                if not own and not options:
                    parts[heading] = part
                    continue
            with warnings.catch_warnings(record=True) as found:
                warnings.simplefilter("always")
                try:
                    parts[heading] = getattr(part, step)(own or None, **options)
                except InputError as error:
                    raise InputError(
                        _under(heading, str(error))
                        + " If the step is for another table only, write it there, "
                        "before ts.combine()."
                    ) from None
            said.append([_under(heading, str(w.message)) for w in _ours(found)])
        idle = [[t for t in own if "changes nothing" in t] for own in said]
        for own, nothing in zip(said, idle, strict=True):
            for text in own:
                if text not in nothing or all(idle):
                    warn(text)
        return Combined(parts, self._beside, self._said)

    def stats(self, rows: Any = None, **options: Any) -> Combined:
        """Choose the statistics in all tables: ``.stats("mean (sd)")``.

        A dictionary applies to the tables that have the column. See `Result.stats`.
        """
        return self._each("stats", rows, options)

    def precision(self, what: Any = None, **options: Any) -> Combined:
        """Set the number of decimals in all tables. See `Result.precision`."""
        return self._each("precision", what, options)

    def headings(
        self,
        display: Literal["row", "column", "repeat"] = "column",
        *,
        names: Sequence[str] | None = None,
    ) -> Combined:
        """Set where the labels of all tables are placed. See `Result.headings`."""
        parts = {k: v.headings(display, names=names) for k, v in self._parts.items()}
        return Combined(parts, self._beside, self._said)

    def blank_lines(self, levels: int = 1) -> Combined:
        """Add empty rows between the blocks of all tables. See `Result.blank_lines`."""
        parts = {k: v.blank_lines(levels) for k, v in self._parts.items()}
        return Combined(parts, self._beside, self._said)

    def texts(self, texts: Mapping[str, str | None]) -> Combined:
        """Replace texts of the combined table. See `Result.texts`."""
        said = (*self._said, _texts.check(texts, ".texts()"))
        return Combined(self._parts, self._beside, said)

    def compare(self, to: Any = None, measure: Any = None, **options: Any) -> Combined:
        """Compare the groups in all tables. See `Result.compare`."""
        if measure is not None:
            options["measure"] = measure
        return self._each("compare", to, options)

    def p_values(self, tests: Any = None, **options: Any) -> Combined:
        """Add p-values to all tables. See `Result.p_values`."""
        return self._each("p_values", tests, options)

    def subgroups(self, *_: Any, **__: Any) -> NoReturn:
        """Not available here: call it on one table before `ts.combine`."""
        raise InputError(
            ".subgroups(): write it behind one table, before ts.combine()."
        )

    def plot(self, **_: Any) -> NoReturn:
        """Not available here: draw one table before `ts.combine`."""
        raise InputError(".plot(): draw one table, before ts.combine().")

    def rows_behind(self, label: str, group: str | None = None) -> Any:
        """Return the rows of your data that a cell counts. See `Result.rows_behind`."""
        word = "rows_behind()"
        row = self._row(label, word, [r for r in self._board.rows if r.behind])
        key = _column(group, [*row.behind], word)
        return self._sources[id(row), key].keep(row.behind[key]()).native


def _under(heading: str, text: str) -> str:
    """What only this table says."""
    return f"{heading}: {text}" if heading else text


def _ours(found: Sequence[Any]) -> list[Any]:
    out = []
    for one in found:
        if issubclass(one.category, SummaryWarning):
            out.append(one)
        else:
            warnings.warn_explicit(one.message, one.category, one.filename, one.lineno)
    return out


def _names(part: Result) -> list[str]:
    if isinstance(part, Combined):
        return [n for one in part._parts.values() for n in _names(one)]
    return [*part._ask.data.names, *part._ask.people.table.names]


def _shown(part: Result) -> list[str]:
    """The columns that the table shows: only they can have a test."""
    return [*dict.fromkeys(n["column"] for n in part._board.numbers if n["column"])]


# ---- below each other

_N = re.compile(r"\nN = (\d+)$")


def _below(whole: Combined, board: Board) -> None:
    parts = whole._parts
    _same_groups(parts)
    counted = _differ(parts)
    places: dict[tuple[Any, ...], str] = {}
    for heading, part in parts.items():
        deep = 1 if heading else 0
        if heading:
            board.rows.append(Row(heading, {}, 0, "outer", heading))
        people = Row("N", {}, deep, "value", f"{heading} | N")
        if counted:
            board.rows.append(people)
        keys = {}
        for c in part._board.columns:
            new = _without_n(c) if c.key in counted else c
            above = _without_n(c).spanners
            same = (c.key,) if _is_group(c) else (c.key, new.label, above)
            if same not in places:
                key = c.key
                while any(x.key == key for x in board.columns):
                    key += " "
                places[same] = key
                board.columns.append(replace(new, key=key))
            keys[c.key] = places[same]
            at = [x.key for x in board.columns].index(places[same])
            if board.columns[at].finished and c.group is not None:
                board.columns[at] = replace(
                    board.columns[at], group=c.group, finished=False
                )
            if (n := _n_of(c)) is None:
                continue
            if c.key in counted:
                people.cells[keys[c.key]] = str(n)
                continue
            if _n_of(board.columns[at]) is None:  # the first table had no N
                board.columns[at] = replace(
                    board.columns[at], count=c.count, spanners=c.spanners
                )
        for row in part._board.rows:
            new_row = replace(
                row, cells={}, behind={}, indent=row.indent + deep,
                block=f"{heading} | {row.block}",
                line=f"{heading} | {row.line}" if row.line else "",
            )  # fmt: skip
            whole._take(part, row, new_row, keys)
            board.rows.append(new_row)


def _is_group(c: Column) -> bool:
    return c.group is not None or c.finished


def _same_groups(parts: Mapping[str, Result]) -> None:
    """Numbers below each other must be about the same people.

    Finished numbers may lack a group, such as Placebo in a table of concentrations.
    """
    known: list[tuple[str, list[str]]] = []
    finished: list[tuple[str, list[str]]] = []
    for heading, part in parts.items():
        columns = part._board.columns
        own = heading, [c.key for c in columns if _is_group(c)]
        (finished if any(c.finished for c in columns) else known).append(own)
    if not known:
        return
    first, *others = known
    for heading, groups in [*others, *finished]:
        done = (heading, groups) in finished
        if not {*groups} & {*first[1]} if done else {*groups} != {*first[1]}:
            both = "; ".join(
                f"{h or 'the table without a heading'}: {', '.join(own) or 'none'}"
                for h, own in (first, (heading, groups))
            )
            raise InputError(
                f"ts.combine(): these tables have different groups. {both}. Give them "
                "the same by= and levels=, or put them beside each other with "
                "beside=True."
            )


def _n_of(c: Column) -> int | None:
    if c.count is not None:
        return c.count
    found = [m for s in c.spanners if (m := _N.search(s))]
    return int(found[-1][1]) if found else None


def _without_n(c: Column) -> Column:
    return replace(c, count=None, spanners=tuple(_N.sub("", s) for s in c.spanners))


def _differ(parts: Mapping[str, Result]) -> set[str]:
    """The groups that have another N in another table."""
    seen: dict[str, set[int]] = {}
    for part in parts.values():
        for c in part._board.columns:
            if (n := _n_of(c)) is not None:
                seen.setdefault(c.key, set()).add(n)
    different = any(len(own) > 1 for own in seen.values())
    return {*seen} if different else set()  # then every table has a row with N


# ---- beside each other


def _beside(whole: Combined, board: Board) -> None:
    order: list[tuple[Any, ...]] = []
    rows: dict[tuple[Any, ...], Row] = {}
    for i, (heading, part) in enumerate(whole._parts.items()):
        keys = {}
        columns = part._board.columns
        for c in columns:
            keys[c.key] = f"{heading} | {c.key}"
            new = replace(c, key=keys[c.key], spanners=(heading, *c.spanners))
            everybody = c.group is not None and c.group.kind == "total"
            if everybody and len(columns) == 1 and c.label == "All":
                # The heading is the name of the only column
                new = replace(new, label=heading, spanners=c.spanners)
            board.columns.append(new)
        at, common = 0, 0
        for path, row in _paths(part._board.rows):
            if path in rows:
                common += 1
                at = order.index(path) + 1
            else:
                rows[path] = replace(row, cells={}, behind={})
                order.insert(at, path)
                at += 1
            whole._take(part, row, rows[path], keys, f"{heading} | ")
        if i and not common:
            raise InputError(
                f"ts.combine(): {heading!r} has no row in common with the tables "
                "before it. Without beside=True the tables stand below each other."
            )
    board.rows = [rows[path] for path in order]


def _paths(rows: Sequence[Row]) -> list[tuple[tuple[Any, ...], Row]]:
    """Each row with the names above it. A name that comes again gets a number."""
    above: list[str] = []
    seen: dict[tuple[Any, ...], int] = {}
    out = []
    for row in rows:
        above = [*above[: row.indent], row.label]
        path = tuple(above)
        seen[path] = seen.get(path, 0) + 1
        out.append(((*path, seen[path]), row))
    return out
