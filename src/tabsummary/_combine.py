"""``ts.combine``: several tables in one, below each other or beside each other."""

from __future__ import annotations

import re
import warnings
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal, NoReturn

from . import _abbreviations, _texts
from ._board import COUNT, Board, Column, Row, section
from ._data import Data
from ._errors import InputError, SummaryWarning, nearest, warn
from ._result import Result, _column
from ._steps import Step

Parts = list[tuple[str, Result]]
"""Each table with its heading."""


def combine(
    tables: Mapping[str, Result] | Sequence[Result], *, beside: bool = False
) -> Combined:
    """Combine several tables into one, one below the other or side by side.

    A step after ``ts.combine``, such as ``.precision(mean=".1f")`` or
    ``.compare("Placebo")``, applies to all tables. For a step that applies to one table
    only, call it before you combine.

    Args:
        tables: Dictionary with a heading for each table, in the order in which they
            appear: ``{"At baseline": baseline, "During the study": events}``. An
            empty heading, ``""``, is not shown, and its table is not indented. A list
            of tables has no headings: ``[ages, reasons]``. If the heading is also the
            name of the only block of a table, it prints once.
        beside: Position of the tables.
            - ``False``: one below the other, with the headings as rows. All tables need
              the same groups, so pass the same ``by``, ``levels`` and ``total``. N is
              in the heading if it is the same in all tables, otherwise in a row of each
              part. ``.texts({"N": None})`` leaves these rows out. A table of
              ``ts.from_numbers`` may lack a group.
            - ``True``: side by side, with the headings above the columns. The groups
              may differ, but the tables need at least one row label in common. Cells
              without a counterpart stay empty.

    Returns:
        A `Result` with the combined table.

    Raises:
        InputError: The tables do not have the same groups (``beside=False``) or have no
            row in common (``beside=True``), or a value is not a table of this package.

    Examples:
        >>> import pandas as pd, tabsummary as ts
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
    if isinstance(tables, Result) or not isinstance(tables, Mapping | Sequence):
        tables = {}
    if not tables:
        raise InputError(
            "ts.combine(): write your heading first, then the table: "
            'ts.combine({"At the start": baseline, "Response": response}). Or a list '
            "of tables without headings: ts.combine([baseline, response])."
        )
    named = isinstance(tables, Mapping)
    parts: Parts = (
        [*tables.items()]
        if isinstance(tables, Mapping)
        else [("", table) for table in tables]
    )
    for heading, table in parts:
        if beside and (not isinstance(heading, str) or not heading.strip()):
            raise InputError(
                "ts.combine(): with beside=True each table needs a heading above its "
                'columns: ts.combine({"Week 8": first, "Week 16": second}, '
                "beside=True)."
            )
        if not isinstance(heading, str) or (heading and not heading.strip()):
            raise InputError(
                f'ts.combine(): the heading {heading!r} must be a text, or "" for none.'
            )
        if not isinstance(table, Result):
            where = f"{heading!r}" if named else "one of the list"
            raise InputError(
                f"ts.combine(): {where} is no table of tabsummary but "
                f"{type(table).__name__!r}. Combine first, and style or save after it."
            )
    return Combined(parts, beside)


def _only_flags(part: Result) -> bool:
    """Counts of conditions have no name of their own above the rows."""
    return part._ask.name == "counts" and not part._board.stub


class Combined(Result):
    """Several tables in one: see `ts.combine`. Each method changes all of them."""

    def __init__(
        self,
        parts: Parts,
        beside: bool,
        said: tuple[Mapping[str, str], ...] = (),
    ) -> None:
        self._parts, self._beside, self._said = parts, beside, said
        first = parts[0][1]
        self._ask, self._look, self._after = first._ask, first._look, ()
        self._sources: dict[tuple[int, str], Data] = {}
        """Which data a cell counts, by its row and column."""
        self._board = self._build()

    def _build(self) -> Board:
        boards = [part._board for _, part in self._parts]
        board = Board(self._look, boards[0].confidence)
        if any(own.mark != boards[0].mark for own in boards):
            board.mark = None  # each part keeps its own
        # The name of one kind of row must not stand above the rows of another kind
        stubs = {part._board.stub for _, part in self._parts if not _only_flags(part)}
        board.stub = stubs.pop() if len(stubs) == 1 else ""
        texts = [own.count_text for own in boards]
        board.count_text = next((text for text in texts if text != COUNT), COUNT)
        shown = {own.cell_text for own in boards}
        if len(shown) == 1:
            board.cell_text = shown.pop()
        (_beside if self._beside else _below)(self, board)
        if len(shown) > 1:  # one heading for cells of several kinds
            for (heading, _), own in zip(self._parts, boards, strict=True):
                if own.cell_text not in ("", "n (%)"):
                    board.note(_under(heading, f"cells show {own.cell_text}."))
        for text in dict.fromkeys(text for own in boards for text in own.notes):
            first = text in boards[0].notes or "are ordered by the" not in text
            if first or not self._beside:
                board.note(self._note(text))
        for own in boards:
            board.short = own.short | board.short
        for heading, part in self._parts:
            own = part._board
            names = {k: _under(heading, k) for k in (*own.tables, *own.not_made)}
            again = 2
            while {*names.values()} & {*board.tables, *board.not_made}:
                names = {k: f"{_under(heading, k)} ({again})" for k in names}
                again += 1
            board.numbers += [
                n | {"table": names.get(n["table"], _under(heading, n["table"]))}
                for n in own.numbers
            ]
            board.tables |= {names[k]: v for k, v in own.tables.items()}
            board.not_made |= {names[k]: v for k, v in own.not_made.items()}
        for said in self._said:
            if said.get("N") == "":  # the rows with the N of each part
                board.rows = [r for r in board.rows if not r.block.endswith(SIZES)]
                said = {old: new for old, new in said.items() if old != "N"}
            if said:
                _texts.change(board, said, ".texts()")
        return board

    def _note(self, text: str) -> str:
        """A note of some of the tables names them, if they have headings."""
        those = [h for h, part in self._parts if text in part._board.notes]
        if self._beside and "are ordered by the" in text:
            # The first table gives the order of the rows, whatever the others say
            return _under(self._parts[0][0], text)
        if len(those) == len(self._parts) or not all(those):
            return text
        return _under(", ".join(those), text)

    def _take(
        self, part: Result, row: Row, new: Row, keys: Mapping[str, str], left: str = ""
    ) -> None:
        """Copy the cells of a row and the numbers behind them.

        A group with statistics or levels side by side has no column of its own. In
        this case, ``left`` is the start of its name.
        """
        for key, text in row.cells.items():
            new.cells[keys[key]] = text
        for key, text in row.marks.items():
            new.marks[keys[key]] = text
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
        parts: Parts = []
        said = []
        needed = [*what] if isinstance(what, Mapping) and step != "compare" else []
        names = _shown if step == "p_values" else _names
        for name in needed:
            if not any(str(name) in names(part) for _, part in self._parts):
                known = {n for _, part in self._parts for n in names(part)}
                raise InputError(
                    f".{step}(): no table has a column {name!r}. "
                    + nearest(name, sorted(known), "They have")
                )
        for heading, part in self._parts:
            own = what
            if needed:
                own = {k: v for k, v in what.items() if str(k) in names(part)}
                off = all(one is False for one in what.values())  # test all others
                if not own and not options and not off:
                    parts.append((heading, part))
                    continue
            with warnings.catch_warnings(record=True) as found:
                warnings.simplefilter("always")
                try:
                    parts.append((heading, getattr(part, step)(own or None, **options)))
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
        names: Sequence[str | None] | None = None,
        groups: Literal["columns", "rows"] = "columns",
        levels: int | None = None,
    ) -> Combined:
        """Set where the labels of all tables are placed. See `Result.headings`."""
        parts = [
            (k, v.headings(display, names=names, groups=groups, levels=levels))
            for k, v in self._parts
        ]
        return Combined(parts, self._beside, self._said)

    def _marked(self, mark: str) -> Combined:
        parts: Parts = [(k, v._marked(mark)) for k, v in self._parts]
        return Combined(parts, self._beside, self._said)

    def _add(self, *steps: Step) -> Combined:
        """The step in every table, also in those that it does not change."""
        with warnings.catch_warnings():  # a part may be a list without blocks
            warnings.simplefilter("ignore", SummaryWarning)
            parts = [(k, v._add(*steps)) for k, v in self._parts]
        return Combined(parts, self._beside, self._said)

    def show_n(self, show: bool | str = True) -> Combined:
        """Show or hide the numbers of subjects of all parts. See `Result.show_n`."""
        new = self._counted(_texts.counted(show))
        if isinstance(show, str) and any(
            r.block.endswith(SIZES) for r in new._board.rows
        ):
            raise InputError(
                ".show_n(): the parts have different numbers of subjects, so N has "
                'rows of its own. Change their label with .texts({"N": "Subjects"}).'
            )
        return new

    def _counted(self, text: tuple[tuple[str, str], ...]) -> Combined:
        """Each part knows its own numbers, also if the study has another text."""
        step = Step("show n", text)
        parts = [
            (k, v._counted(text) if isinstance(v, Combined) else v._add(step))
            for k, v in self._parts
        ]
        said = tuple({k: v for k, v in s.items() if k != COUNT} for s in self._said)
        return Combined(parts, self._beside, tuple(filter(None, said)))

    def texts(
        self,
        texts: Mapping[str, str | None] | None = None,
        *,
        decimal_mark: Literal[".", ","] | None = None,
    ) -> Combined:
        """Replace texts of the combined table. See `Result.texts`."""
        if decimal_mark is not None:
            made = super().texts(decimal_mark=decimal_mark)
            return made.texts(texts) if texts else made
        if texts == {}:
            return self
        new = _texts.check(texts, ".texts()")
        if COUNT in new:
            rest = {old: text for old, text in new.items() if old != COUNT}
            return self._counted(((COUNT, new[COUNT]),)).texts(rest)
        return Combined(self._parts, self._beside, (*self._said, new))

    def abbreviations(self, meanings: Any = True) -> Combined:
        """Explain abbreviations in the last footnote. See `Result.abbreviations`."""
        said = _abbreviations.check(meanings)
        if isinstance(said, bool):
            parts = [(k, v.abbreviations(said)) for k, v in self._parts]
            return Combined(parts, self._beside, self._said)
        parts, left = [], {*said}
        for heading, part in self._parts:
            board = part._board
            own = {k: v for k, v in said.items() if _abbreviations.in_table(board, k)}
            left -= {*own}
            parts.append((heading, part.abbreviations(own) if own else part))
        if left:
            raise InputError(f".abbreviations(): {min(left)!r} is not in these tables.")
        return Combined(parts, self._beside, self._said)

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
        return [n for _, one in part._parts for n in _names(one)]
    return [*part._ask.data.names, *part._ask.people.table.names]


def _shown(part: Result) -> list[str]:
    """The columns that the table shows: only they can have a test."""
    return [*dict.fromkeys(n["column"] for n in part._board.numbers if n["column"])]


# ---- below each other

SIZES = " | N"
"""How the block of a row with the N of a part ends."""


def _below(whole: Combined, board: Board) -> None:
    parts = whole._parts
    _same_groups(parts)
    counted = _differ(parts)
    look = board.look
    # As a column, the headings of all parts must be equally deep
    named = [_named_as(heading, part._board.rows) for heading, part in parts if heading]
    merges = (look.headings[0] == "row" and look.groups_in_rows is None) or all(named)
    places: dict[tuple[Any, ...], str] = {}
    for i, (heading, part) in enumerate(parts):
        deep = 1 if heading else 0
        size = _size(part)
        if heading:
            board.rows.append(Row(heading, {}, 0, "outer", heading, part=(i,)))
        people = Row("N", {}, deep, "value", f"{heading}{SIZES}", part=(i,))
        if counted and board.count_text:  # not after .show_n(False)
            board.rows.append(people)
        keys = {}
        shown = set()  # an N stands once for each group, not below its interval too
        for c in part._board.columns:
            new = _without_n(c, size) if c.key in counted else c
            above = _without_n(c, size).spanners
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
            if (n := _n_of(c, size)) is None:
                continue
            if c.key in counted:
                if (group := c.group.key if c.group else c.key) not in shown:
                    people.cells[keys[c.key]] = str(n)
                shown.add(group)
                continue
            if _n_of(board.columns[at], size) is None:  # the first table had no N
                board.columns[at] = replace(
                    board.columns[at], count=c.count, spanners=c.spanners
                )
        rows = part._board.rows
        if heading and merges and _named_as(heading, rows):
            deep, rows = 0, rows[1:]
        for row in rows:
            new_row = replace(
                row, cells={}, behind={}, marks={}, indent=row.indent + deep,
                block=f"{heading} | {row.block}",
                line=f"{heading} | {row.line}" if row.line else "", part=(i, *row.part),
            )  # fmt: skip
            whole._take(part, row, new_row, keys)
            board.rows.append(new_row)
        for own, levels in part._board.blocks.items():
            board.blocks[i, *own] = {name: n + deep for name, n in levels.items()}


def _named_as(heading: str, rows: Sequence[Row]) -> bool:
    """Is the heading also the name of the only block of the table?"""
    outer = [row for row in rows if not row.indent]
    return len(outer) == 1 < len(rows) and (
        outer[0].label == heading and not outer[0].cells
    )


def _is_group(c: Column) -> bool:
    return c.group is not None or c.finished


def _same_groups(parts: Parts) -> None:
    """Numbers below each other must be about the same people.

    Finished numbers may lack a group, such as Placebo in a table of concentrations.
    """
    known: list[tuple[str, list[str]]] = []
    finished: list[tuple[str, list[str]]] = []
    for heading, part in parts:
        columns = part._board.columns
        own = heading, [c.key for c in columns if c.role == "group" and _is_group(c)]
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


def _size(part: Result) -> re.Pattern[str]:
    """How the N below a heading is written in this table."""
    before, _, after = part._board.count_text.partition("{n}")
    return re.compile(rf"\n{re.escape(before)}(\d+){re.escape(after)}$")


def _n_of(c: Column, size: re.Pattern[str]) -> int | None:
    if c.count is not None:
        return c.count
    found = [m for s in c.spanners if (m := size.search(s))]
    return int(found[-1][1]) if found else None


def _without_n(c: Column, size: re.Pattern[str]) -> Column:
    return replace(c, count=None, spanners=tuple(size.sub("", s) for s in c.spanners))


def _differ(parts: Parts) -> set[str]:
    """The groups that have another N in another table."""
    seen: dict[str, set[int]] = {}
    for _, part in parts:
        for c in part._board.columns:
            if (n := _n_of(c, _size(part))) is not None:
                seen.setdefault(c.key, set()).add(n)
    different = any(len(own) > 1 for own in seen.values())
    return {*seen} if different else set()  # then every table has a row with N


# ---- beside each other


def _beside(whole: Combined, board: Board) -> None:
    order: list[tuple[Any, ...]] = []
    rows: dict[tuple[Any, ...], Row] = {}
    for i, (heading, part) in enumerate(whole._parts):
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
                while at < len(order) and len(order[at]) > len(path):
                    at += 1  # not between a heading and its own rows
                rows[path] = replace(row, cells={}, behind={}, marks={}, lines={})
                order.insert(at, path)
                at += 1
            rows[path].lines |= {
                key: section(row, c.key)
                for c, key in zip(columns, keys.values(), strict=True)
            }
            whole._take(part, row, rows[path], keys, f"{heading} | ")
        if i and not common:
            raise InputError(
                f"ts.combine(): {heading!r} has no row in common with the tables "
                "before it. Without beside=True the tables stand below each other."
            )
    board.rows = [rows[path] for path in order]
    for _, part in reversed(whole._parts):
        board.blocks |= part._board.blocks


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
