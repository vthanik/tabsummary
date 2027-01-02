"""``table.explain("Rash", "Drug")``: what stands behind one cell."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from copy import copy
from dataclasses import dataclass, replace
from html import escape
from typing import Any

import numpy as np

from ._board import Board, Column, Row, paths, rows_called
from ._cells import MISSING, Records
from ._column_words import name_of, with_names
from ._comma import Say, as_it_is
from ._data import Data, same_value
from ._errors import InputError, nearest
from ._groups import many

Pages = Sequence[tuple[Sequence[str], Board]]
"""The names of each page, the whole one first, and its table."""


@dataclass(frozen=True)
class Behind:
    """What a step knows about its cell."""

    lines: tuple[str, ...]
    records: Records | None
    rows: Any
    """The places of the records that the cell uses."""
    given: Data | None = None
    """The data frame of finished numbers, if ``rows`` are places in it."""

    @property
    def is_used(self) -> bool:
        """Does the cell use any record?"""
        data = self.given if self.records is None else self.records.data
        return data is None or bool(_mask(data.count, self.rows).any())


class Explanation:
    """The answer of ``.explain()``. It prints as text.

    ``.text`` is this text, and ``.records`` holds the rows of your data that the cell
    uses, as a data frame.
    """

    def __init__(self, text: str, records: Any) -> None:
        self.text, self.records = text, records

    def __repr__(self) -> str:
        return self.text

    def _repr_html_(self) -> str:
        return f"<pre>{escape(self.text)}</pre>"


def in_words(rules: Mapping[str, Any] | None, records: Records) -> list[str]:
    """``{"AESER": "Y"}`` as ``Serious: Yes``, as ``levels=`` names it."""
    out = []
    for name, want in (rules or {}).items():
        levels = records.levels.get(name)
        named = [*levels.items()] if isinstance(levels, Mapping) else []
        wants = want if isinstance(want, list | tuple | set) else [want]
        said = " or ".join(_value_in_words(x, named) for x in wants)
        out.append(f"{records.label(name)}: {said}")
    return out


class Changed:
    """The words that print after ``.column_labels()`` and ``.texts()``."""

    def __init__(self, steps: Iterable[Any], say: Say = as_it_is) -> None:
        """``say``: gives our own words as they are printed, with a decimal comma."""
        self.say = say
        self.headings: dict[str, tuple[tuple[str, ...], str | None]] = {}
        self.texts: list[Mapping[str, str]] = []
        for name, args, words in steps:
            if name == "texts":
                new = args[0] if args else words.get("changes") or {}
                self.texts.append({say(k): v for k, v in new.items()})
            elif name == "column_labels":
                self._read(args[0] if args else words.get("labels"), ())

    def _read(self, headings: Any, above: tuple[str, ...]) -> None:
        """A label keeps what stands above it, and what stands above keeps the label."""
        for name, new in headings.items() if isinstance(headings, Mapping) else ():
            if isinstance(new, Mapping):
                self._read(new, (*above, name))
                continue
            many = isinstance(new, list | tuple)
            for one in new if many else (name,):
                over, old = self.headings.get(_one_line(one), ((), None))
                self.headings[_one_line(one)] = (
                    ((*above, name), old) if many else (above or over, str(new))
                )

    def text(self, old: str) -> str:
        """The whole text, or some of its lines."""
        old = self.say(old)
        for one in self.texts:
            lines = [one.get(line, line) for line in old.split("\n")]
            old = one.get(old, "\n".join(lines))
        return old

    def column(self, old: Column) -> Column:
        spanners, label = old.spanners, old.label
        if new := self.headings.get(_one_line(name_of(old))):
            spanners = new[0] or spanners
            label = label if new[1] is None else new[1]
        above = tuple(self.text(one) for one in spanners)
        return replace(old, label=self.text(label), spanners=above)

    def pages(self, pages: Pages) -> Pages:
        out = []
        for names, board in pages:
            new = copy(board)
            new.rows = [
                replace(one, label=self.text(one.label), said=self.text(one.said))
                for one in board.rows
            ]
            out.append(([self.text(one) for one in names], new))
        return out


def with_rows(
    pages: Pages, steps: Iterable[Any], say: Say = as_it_is
) -> list[list[dict[str, Any]]]:
    """The numbers of each page, with the whole name of the printed row.

    A row can have one statistic in several columns, such as a plain and an adjusted
    difference. Then ``statistic`` has the words that only the heading of its column
    has.
    """
    changed = Changed(with_names(steps, pages[0][1].columns), say)
    out = []
    for _, board in changed.pages(pages):
        numbers = [{**one, "row": ""} for one in board.numbers]
        heads = {c.key: _lines_of(changed.column(c)) for c in board.columns}
        for above, _ in paths(board.rows):
            name = " > ".join(_one_line(r.label) for r in above if r.label)
            alike: dict[Any, list[tuple[dict[str, Any], list[str]]]] = {}
            for key, (start, end) in above[-1].numbers.items():
                for one in numbers[start:end]:
                    one["row"] = name
                    what = tuple(one[x] for x in _WHAT)
                    alike.setdefault(what, []).append((one, heads[key]))
            for own in alike.values():
                if len({(str(one["value"]), one["text"]) for one, _ in own}) > 1:
                    for one, head in own:
                        new = [x for x in head if any(x not in h for _, h in own)]
                        one["statistic"] = ", ".join([one["statistic"], *new])
        out.append(numbers)
    return out


_WHAT = (
    "kind", "column", "level", "within", "group", "versus", "statistic", "confidence",
)  # fmt: skip
"""What a number is, in its printed row."""


def _lines_of(column: Column) -> list[str]:
    lines = "\n".join((*column.spanners, column.label)).split("\n")
    return [re.sub(r"^\((.*)\)$", r"\1", one) for one in lines if one]


def _value_in_words(want: Any, named: Iterable[tuple[Any, Any]]) -> str:
    """The name of this one value. A class of several values is not what was asked."""
    for label, meant in named:
        own = meant if isinstance(meant, list | tuple | set) else [meant]
        if len(own) == 1 and same_value(next(iter(own)), want):
            return str(label)
    return "missing" if want is None else str(want)


def of_records(text: str, own: Iterable[str] = ()) -> str:
    """Our words for a table that counts records, such as doses, and no subjects.

    ``own``: the words of the user, which stay as they are.
    """
    text = text.replace("subjects with a record", "records")
    keep = [re.escape(x) for x in {*own} if "ubject" in x]
    keep.sort(key=len, reverse=True)
    ours = r"\b(?P<first>[Ss])ubject(?P<more>s?)\b(?!-| data)"  # "subject-years" stays

    def said(found: re.Match[str]) -> str:
        if not found["first"]:
            return found[0]
        return f"{'r' if found['first'] == 's' else 'R'}ecord{found['more']}"

    return re.sub("|".join([*keep, ours]), said, text)


def explain(
    pages: Pages, row: str, column: str | None, steps: Iterable[Any] = (),
    say: Say = as_it_is,
) -> Explanation:  # fmt: skip
    """``steps``: what the user changes in the printed table, by name."""
    changed = Changed(with_names(steps, pages[0][1].columns), say)
    board, own, path = _find_row(pages, row, changed)
    at = _find_column(board, own, column, changed)
    heading = _one_line(" > ".join((*at.spanners, at.label)))
    behind = own.why[at.key]()
    lines = behind.lines
    if behind.records is not None and behind.records.counts_records:
        lines = tuple(map(of_records, lines))
    out = [f"{path} | {heading}: {own.cells.get(at.key, '')}", *lines]
    data = behind.given
    if behind.records is not None:
        data = behind.records.data
        out += _of_subjects(behind.records)
    assert data is not None
    out += _numbers(board, own.numbers.get(at.key, (0, 0)))
    mask = _mask(data.count, behind.rows)
    return Explanation("\n".join(out), data.keep(mask).native)


def _one_line(text: str) -> str:
    return text.replace("\n", " ")


def _mask(count: int, rows: Any) -> Any:
    out = np.zeros(count, bool)
    out[rows] = True
    return out


def _find_row(original: Pages, row: str, changed: Changed) -> tuple[Board, Row, str]:
    pages = changed.pages(original)
    found = rows_called(pages, row, lambda one: one.why)
    found = found or rows_called(original, row, lambda one: one.why)
    if len(found) == 1:
        path, board, own = found[0]
        return board, own, changed.say(path)
    if found:
        different = dict.fromkeys(path for path, _, _ in found)
        if len(different) < 2:
            raise InputError(
                f"explain(): there are {len(found)} rows {row!r} with the same text. "
                'Give the rows of one step another text above them, label="...".'
            )
        some = " or ".join(map(repr, [*different][:3]))
        raise InputError(
            f"explain(): there are {len(found)} rows {row!r}. Say which one: {some}."
        )
    near = nearest(row, dict.fromkeys(r.label for _, one in pages for r in one.rows))
    if not near.startswith("Did"):
        full = dict.fromkeys(
            " > ".join((*names[:1], path))
            for names, board in pages
            for above, path in paths(board.rows)
            if above[-1].why
        )
        near = nearest(row, full, "The rows are")
    raise InputError(f"explain(): there is no row {row!r}. {near}")


def _find_column(
    board: Board, row: Row, column: str | None, changed: Changed
) -> Column:
    if column is not None and not isinstance(column, str):
        raise InputError(
            'explain(): write the column label as text, "Drug" or "Drug > Grade 1", '
            f"not {column!r}."
        )
    here = [c for c in board.columns if c.key in row.why]
    printed = _Headings([(c, changed.column(c)) for c in here])
    known = printed.known
    if column is None:
        if len(known) == 1:
            return next(iter(known.values()))
        raise InputError(
            "explain(): the table has several columns. Write the column label too: "
            f'.explain("{row.label}", "{next(iter(known))}").'
        )
    ends = printed.called(column) or _Headings([(c, c) for c in here]).called(column)
    if len(ends) == 1:
        return changed.column(ends[0]) if ends[0] in here else ends[0]
    elsewhere = [
        repr(path) for on, path in paths(board.rows)
        for c in board.columns if c.key in on[-1].why
        and column in (
            c.key.rpartition(" | ")[2], *_printed(c), *_headings(changed.column(c))
        )
    ]  # fmt: skip
    if not ends and elsewhere:
        raise InputError(
            f"explain(): {row.label!r} has no value in the column {column!r}. The rows "
            f"with one are: {', '.join([*dict.fromkeys(elsewhere)][:5])}."
        )
    raise InputError(
        f"explain(): there {'is no column' if not ends else 'are several columns'} "
        f"{column!r}. " + nearest(column, known, "The columns are")
    )


class _Headings:
    """Columns by their headings. The user may have changed some of them."""

    def __init__(self, columns: Sequence[tuple[Column, Column]]) -> None:
        self.known: dict[str, Column] = {}
        self.printed: list[tuple[Column, list[str]]] = []
        for old, new in columns:
            name, words = old.key.replace(" | ", " > "), [*_printed(old)]
            if new != old:
                words = [*_headings(new)]
                name = words[-1] if words[-1] not in self.known else name
            self.known[name] = new
            self.printed.append((new, words))

    def called(self, column: str) -> list[Column]:
        """The one with this heading, or those whose heading ends so."""
        if column in self.known:
            return [self.known[column]]
        end = f" > {column}"
        found = [c for name, c in self.known.items() if f" > {name}".endswith(end)]
        return found or [
            new for new, words in self.printed
            if any(f" > {one}".endswith(end) for one in words)
        ]  # fmt: skip


def _printed(column: Column) -> Iterable[str]:
    """The words of the heading.

    A comparison also has its treatments alone, without the interval.
    """
    who, _, what = column.key.partition(" | ")
    if what:
        yield " > ".join((*column.spanners, who))
    yield from _headings(column)


def _headings(column: Column) -> Iterable[str]:
    """What prints, with and without its lines in brackets."""
    lines = column.label.split("\n")
    for own in (lines, [one for one in lines if not one.startswith("(")]):
        yield _one_line(" > ".join((*column.spanners, " ".join(own))))


def _of_subjects(records: Records) -> Iterable[str]:
    people = records.people
    if people.table.before is not None:
        table, where = people.table.before
        said = "; ".join(in_words(where, records))
        yield f"Subject data: {table.count} rows, {people.table.count} with {said}."
    if records.outside:
        yield (
            f"Left out: {many(records.outside, 'record')} of subjects that where= of "
            "the subject data leaves out."
        )


def _numbers(board: Board, at: tuple[int, int]) -> Iterable[str]:
    for one in board.numbers[at[0] : at[1]]:
        value = one.get("value")
        shown = MISSING.lower() if value is None else f"{value:.10g}"
        how = f" ({one['method']})" if one.get("method") else ""
        yield f"{one['statistic']} = {shown}{how}"
