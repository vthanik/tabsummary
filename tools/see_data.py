"""The data of an example, before and after the data steps of its program.

Nothing is typed by hand. ``watch`` looks on while the program runs and keeps the files
that it reads, and the data frames that it gives to ``tabsummary`` or ``tabreport``.
Each row of a file has a label, so that it is known where every later row comes from.
What the page could not show right stops with a ``ValueError``.
"""

from __future__ import annotations

import ast
import contextlib
import re
import sys
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field, replace
from html import escape
from itertools import chain, zip_longest
from numbers import Real
from pathlib import Path
from types import FrameType
from typing import Any
from unittest import mock

import numpy as np
import pandas as pd
from pandas.core.groupby import GroupBy

from tabsummary._data import Data

OURS = ("tabsummary", "tabreport")
SAID = ("title", "add_footnote", "page_header", "page_footer")
"""What stands in these is for the reader, and names no variable."""
SHOWN = 6
"""So many rows of a file are on the page."""
MOST = 12
"""So many rows at most, if they are all rows of some subjects."""
MISSING = "<i>missing</i>"
LABEL = 10**9
"""While the program runs, the index of its data holds labels from here on. pandas
keeps the label of a row when it filters, sorts or adds variables. A program that asks
for a label of its own, ``data.loc[7]``, has another result. The build compares them."""
Place = tuple[str, int]
"""A file, and the number of a row in it."""
Rows = set[tuple[Any, int]]
"""Some rows of the files, and the new rows that belong to them. A new row has the
number of its data frame instead of a file."""


@dataclass(frozen=True)
class Source:
    """Where one row comes from. Nothing in it: that is not known."""

    own: Place | None = None
    """It is this row of a file, maybe with other values or more variables."""
    others: tuple[Place, ...] = ()
    """The rows that were merged with it, or that it was calculated from."""
    key: tuple[str, ...] = ()
    """The variables that it was grouped by."""

    def places(self) -> list[Place]:
        return [*dict.fromkeys([self.own, *self.others] if self.own else self.others)]


@dataclass
class Seen:
    read: dict[str, pd.DataFrame] = field(default_factory=dict)
    """Each file as it was read."""
    given: list[tuple[str, int, pd.DataFrame]] = field(default_factory=list)
    """What went into a table, a figure or a report, with its name in the program and
    the line."""
    sources: list[Source] = field(default_factory=list)
    """What the labels stand for, from ``LABEL`` on."""
    groups: list[dict[Any, Source]] = field(default_factory=list)
    """What the program grouped. The attribute "group" of the result has its number."""
    sorts: dict[str, str] = field(default_factory=dict)
    """A variable, and the one with the numbers that sort it. The package finds it."""
    lost: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    """For a file and a variable the texts that pandas reads as missing, as "None"."""
    who: str = ""
    """The variable with the subjects."""
    used: set[str] = field(default_factory=set)
    """The variables that a step has rows for, also if a star found them."""

    def label(self, sources: Iterable[Source]) -> pd.Index:
        first = LABEL + len(self.sources)
        self.sources += sources
        return pd.RangeIndex(first, LABEL + len(self.sources))

    def source(self, label: Any) -> Source:
        known = isinstance(label, Real) and label >= LABEL
        return self.sources[int(label) - LABEL] if known else Source()


@dataclass(frozen=True)
class Change:
    """A file after the data steps. Its rows have the numbers that the file has, or
    they are new, and ``made`` says where they come from."""

    name: str
    data: pd.DataFrame
    new: list[str]
    other: list[str]
    """The variables in which some values are not the old ones."""
    rows: list[int]
    old: pd.DataFrame | None
    """Each row as it is in its file, if it is still that row."""
    made: list[list[Place]] | None
    """The rows that each new row comes from. Empty: that is not known. None: no row
    is new."""
    key: list[str]
    """There is one new row for each of these. Empty: there can be several."""
    shown: list[str]
    """The variables that the program uses."""
    unused: int
    """So many more new variables that the program does not use."""


@dataclass(frozen=True)
class File:
    name: str
    """Empty: it stands for new rows that come from no file."""
    data: pd.DataFrame
    columns: list[str]
    """The variables that the program uses."""
    changes: list[Change]
    rows: list[int]
    sorts: dict[str, str]
    lost: dict[str, list[str]]
    which: str = ""
    """What the rows are, in words. Empty: they are chosen one by one."""
    same: str = ""
    """If they are the rows of some subjects: how the next tab calls these."""
    several: bool = False
    """Later the program has other data with the same name, or in the same step."""


# ---- look on while the program runs -----------------------------------------


@contextlib.contextmanager
def watch(program: str) -> Iterator[Seen]:
    """Keep what the program reads and gives. ``program`` is its name as a file."""
    seen, read, partner = Seen(), pd.read_csv, Data.partner

    def keep(file: Any, *args: Any, **words: Any) -> Any:
        frame, name = read(file, *args, **words), Path(file).name
        text = read(file, dtype=str, na_filter=False)
        if text.shape != frame.shape:
            raise ValueError(
                f"The program reads not all of {name}. Write pd.read_csv with the file "
                "alone, and choose the rows and the variables in the next step"
            )
        seen.read[name], seen.lost[name] = frame.copy(), _lost(frame, text)
        rows = range(1, len(frame) + 1)
        frame.index = seen.label(Source((name, row)) for row in rows)
        frame.attrs["file"] = True
        return frame

    def keep_order(self: Data, name: str, strict: bool = False) -> Any:
        found = partner(self, name, strict)
        if found:
            seen.sorts[name] = str(self.number_column(name))
        return found

    def look(frame: FrameType, event: str, out: object) -> None:
        by = frame.f_back
        if by is None or by.f_code.co_filename != program:
            return
        package = str(frame.f_globals.get("__name__")).split(".")[0]
        ours = package in OURS
        if event == "call" and ours:
            if frame.f_code.co_name == "subject_data":
                seen.who = str(frame.f_locals.get("id"))
            names = {id(value): name for name, value in by.f_locals.items()}
            for one in _frames(frame.f_locals.values()):
                seen.given.append((names.get(id(one), ""), by.f_lineno, one.copy()))
        if event == "return" and ours:
            for part in getattr(out, "_parts", ()):
                seen.used |= {name for one in part.steps for name in one.variables}
        if event == "return" and isinstance(out, pd.DataFrame | pd.Series):
            if package == "pandas":
                _follow(seen, frame.f_code.co_name, frame.f_locals, out)

    with (
        mock.patch.object(pd, "read_csv", keep),
        mock.patch.object(Data, "partner", keep_order),
    ):
        before = sys.getprofile()
        sys.setprofile(look)
        try:
            yield seen
        finally:
            sys.setprofile(before)


def _lost(frame: pd.DataFrame, text: pd.DataFrame) -> dict[str, list[str]]:
    """The texts that are missing in the data frame."""
    empty = {c: {*text.loc[frame[c].isna(), c]} - {""} for c in frame if c in text}
    return {column: sorted(texts) for column, texts in empty.items() if texts}


def _frames(values: Any) -> Iterator[pd.DataFrame]:
    """The data frames, also those in a list, and among the words of a step."""
    for value in values:
        if isinstance(value, pd.DataFrame):
            yield value
        elif isinstance(value, list | tuple | dict):
            yield from _frames(value.values() if isinstance(value, dict) else value)


# ---- where the rows come from ------------------------------------------------


def _labelled(index: pd.Index) -> bool:
    return index.dtype.kind in "if" and bool((index >= LABEL).all())


def _follow(seen: Seen, what: str, words: Any, out: Any) -> None:
    """Label the rows that pandas made new. ``what`` is the method, ``words`` are its
    arguments. Every other method keeps the labels, or nothing is known of its rows.
    Then the attribute "file" still says that they come from a file."""
    me = next((words[w] for w in ("self", "left", "data", "frame") if w in words), None)
    if any("file" in one.attrs for one in _frames(words.values())):
        out.attrs["file"] = True
    if isinstance(me, GroupBy):
        _grouped(seen, me, out)
    elif what in ("pivot", "pivot_table"):
        _grouped(seen, me.groupby(words["index"]), out)
    elif what == "merge":
        _merged(seen, me, words, out)
    elif what == "melt" and _labelled(me.index):
        out.index = np.tile(me.index, len(out) // max(1, len(me)))
    elif what == "reset_index" and _labelled(me.index):
        out.index = me.index
    elif what == "reset_index" and "group" in me.attrs:
        _by_key(seen, me.attrs["group"], me.index.to_frame(), out)


def _grouped(seen: Seen, groups: Any, out: Any) -> None:
    """A row for each group comes from all rows of the group."""
    if _labelled(out.index):  # Such as head(): these are still the same rows.
        return
    key = tuple(groups._grouper.names)
    rows = {}
    for values, labels in groups.groups.items():
        places = [seen.source(label).places() for label in labels]
        if all(places):
            values = values if isinstance(values, tuple) else (values,)
            rows[values] = Source(None, (*dict.fromkeys(chain(*places)),), key)
    seen.groups.append(rows)
    out.attrs |= {**groups.obj.attrs, "group": len(seen.groups) - 1}
    if isinstance(out, pd.DataFrame) and {*key} <= {*out.columns}:
        _by_key(seen, out.attrs["group"], out[[*key]], out)


def _by_key(seen: Seen, group: int, keys: pd.DataFrame, out: Any) -> None:
    rows = seen.groups[group]
    found = [rows.get(key, Source()) for key in keys.itertuples(index=False, name=None)]
    if all(one.key == (*keys.columns,) for one in found):
        out.index = seen.label(found)


def _merged(seen: Seen, left: Any, words: Any, out: Any) -> None:
    """Merge once more, with the labels of both as variables."""
    right, names = words["right"], ("left label", "right label")
    if not isinstance(right, pd.DataFrame):
        return
    same = ("how", "on", "left_on", "right_on", "left_index", "right_index", "sort")
    again = left.assign(**{names[0]: left.index}).merge(
        right.assign(**{names[1]: right.index}),
        **{word: words[word] for word in (*same, "suffixes")},
    )
    sources = []
    for one, two in zip(
        *(map(seen.source, again[name]) for name in names), strict=True
    ):
        sources.append(Source(one.own, (*one.others, *two.places()), one.key))
    out.index = seen.label(sources)


# ---- what has changed -------------------------------------------------------


def files(seen: Seen, code: str) -> list[File]:
    """Each file with its changes, and the rows that show them."""
    if other := {*re.findall(r"\.(read_\w+)", code)} - {"read_csv"}:
        raise ValueError(
            f"The rows that {', '.join(sorted(other))} gives are not followed. "
            "Write pd.read_csv"
        )
    words = _words(code) | seen.used
    found: dict[str, list[Change]] = {name: [] for name in [*seen.read, ""]}
    different: dict[Any, list[pd.DataFrame]] = {}
    for name, line, frame in seen.given:
        # Data without a name are told apart by their line and their variables.
        others = different.setdefault(name or (line, *frame.columns), [])
        if not any(one.equals(frame) for one in others):
            others.append(frame)
    several = set()
    for which, frames in different.items():
        name = which if isinstance(which, str) else ""
        changes = [_change(name, frame, seen, words) for frame in frames]
        if len({(file, *one.new, *one.other) for file, one in changes}) > 1:
            raise ValueError(
                f"{name or 'One step'!r} has other data later: of another file, or "
                "with other variables. Give each data frame its own name"
            )
        file, change = changes[0]
        found[file].append(change)
        several |= {file} if len(frames) > 1 else set()
    out = [_file(name, found[name], seen, words) for name in seen.read]
    if none := found[""]:
        out.append(File("", pd.DataFrame(), [], none, [], {}, {}))
    out = [replace(file, several=file.name in several) for file in out]
    return _examples(out, seen.who)


def _file(name: str, changes: list[Change], seen: Seen, words: set[str]) -> File:
    data = seen.read[name]
    changes = [
        one for one in changes
        if one.made is not None or one.new or one.other or _gone(one, data)
    ]  # fmt: skip
    changes.sort(key=lambda one: one.made is not None)
    sorts = {
        text: number
        for text, number in seen.sorts.items()
        if text in words and {text, number} <= {*data.columns}
    }
    used = [c for c in data if c in words or c in sorts.values()]
    lost = {c: texts for c, texts in seen.lost[name].items() if c in used}
    rows = {row for one in changes for row in [*one.rows, *_gone(one, data)]}
    return File(name, data, used, changes, sorted(rows) or _first(data), sorts, lost)


def _gone(change: Change, data: pd.DataFrame) -> list[int]:
    """The first row that the program leaves out."""
    gone = data.index.difference(change.data.index)[:1]
    return [row + 1 for row in gone if change.made is None]


def _first(data: pd.DataFrame) -> list[int]:
    return [row + 1 for row in data.index[:SHOWN]]


def _change(
    name: str, frame: pd.DataFrame, seen: Seen, words: set[str]
) -> tuple[str, Change]:
    """The file of the rows, and what is not as it was there."""
    file, frame, old, made, key = _from_where(name, frame, seen)
    there = {column for data in seen.read.values() for column in data}
    if old is not None:
        new = [c for c in frame if c not in old]
        other = [c for c in frame if c in old and _differ(frame[c], old[c]).any()]
    else:
        known = there & {*key} if key or not made else there
        new, other = [c for c in frame if c not in known], []
    if other and _twice(made):
        raise ValueError(f"A row of {name!r} is put together from rows of one file")
    # Some only came with others from a second file.
    came = [c for c in new if c in there and c not in words]
    new = [c for c in new if c not in came]
    shown = [c for c in frame if c in words]
    if other and not new and not {*other} & {*shown}:
        raise ValueError(
            f"{other[0]} of {name!r} has other values than its file, and the page does "
            "not show it. Write the name of the variable in the program"
        )
    other = [c for c in other if c in shown]
    change = Change(name, frame, new, other, [], old, made, key, shown, len(came))
    return file, replace(change, rows=[] if made else _telling(change))


def _from_where(name: str, frame: pd.DataFrame, seen: Seen) -> tuple[Any, ...]:
    """Are they rows of one file, or new ones? Gives the file, the data with the
    numbers of their rows, and ``old``, ``made`` and ``key`` of a ``Change``."""
    sources = [seen.source(label) for label in frame.index]
    own = [one.own for one in sources if one.own]
    made = [one.places() for one in sources]
    new = frame.reset_index(drop=True)
    if not made or not all(made):
        if "file" in frame.attrs:
            raise ValueError(
                f"It is not known which rows of its file {name or 'one step'!r} has. "
                "Write merge for join, and reset_index(drop=True) for ignore_index=True"
            )
        return "", new, None, [], []
    file = made[0][0][0]
    if len(own) < len(frame):
        return file, new, None, made, _key(frame, sources)
    if len(dict(own)) > 1 or len({*own}) < len(own) or _twice(made):
        return file, new, _own(own, seen.read), made, []
    return file, frame.set_axis([row - 1 for _, row in own]), seen.read[file], None, []


def _twice(made: list[list[Place]] | None) -> bool:
    """Was a row merged with another row of its own file?"""
    return any(places[0][0] in dict(places[1:]) for places in made or [])


def _telling(change: Change) -> list[int]:
    """One row for each new value or change in turn, and then the first rows."""
    data, old = change.data, change.old
    first = [data.index[~data[column].duplicated()] for column in change.new]
    if old is not None:
        first += [data.index[_differ(data[c], old[c])] for c in change.other]
    turns = [row for row in chain(*zip_longest(*first)) if row is not None]
    return sorted(
        int(row) + 1 for row in [*dict.fromkeys([*turns, *data.index])][:SHOWN]
    )


def _key(frame: pd.DataFrame, sources: list[Source]) -> list[str]:
    """The variables of the groups, if there is one row for each."""
    key, *more = {one.key for one in sources}
    if more or not key or not {*key} <= {*frame.columns}:
        return []
    return [] if frame.duplicated([*key]).any() else [*key]


def _own(own: list[Place], read: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """The row of the file for each row of a data frame."""
    places = pd.DataFrame(own, columns=["file", "row"])
    return pd.concat(
        read[str(file)].iloc[some["row"] - 1].set_axis(some.index)
        for file, some in places.groupby("file", sort=False)
    ).reindex(places.index)


def _differ(now: pd.Series, before: pd.Series) -> pd.Series:
    """Where a value is not the old one. Missing and missing are the same."""
    now, before = now.astype(object), before.loc[now.index].astype(object)
    return (now != before) & ~(now.isna() & before.isna())


def _words(code: str) -> set[str]:
    """Each word in a text of the program, but not in a title, and each ``.name``."""
    nodes = [*ast.walk(ast.parse(code))]
    said = {
        id(one)
        for node in nodes
        if isinstance(node, ast.Call) and getattr(node.func, "attr", "") in SAID
        for argument in node.args
        for one in ast.walk(argument)
    }
    texts = [
        node.value if isinstance(node, ast.Constant) else node.attr
        for node in nodes
        if isinstance(node, ast.Constant | ast.Attribute) and id(node) not in said
    ]
    return {word for one in texts for word in re.findall(r"\w+", str(one))}


# ---- which rows show it ------------------------------------------------------


def _examples(files: list[File], who: str) -> list[File]:
    """The same subjects in the files and in the new rows, or else some new rows."""
    made = [one for file in files for one in file.changes if one.made]
    if not made:
        return files
    stay = [(f.name, c) for f in files for c in f.changes if c.made is None]
    used = {place for one in made for place in chain(*(one.made or []))}
    used |= {(name, int(row) + 1) for name, one in stay for row in one.data.index}
    data = {f.name: f.data for f in files if f.name in dict(used)}

    def shows(rows: Rows) -> tuple[int, int]:
        """How many tables are not empty, and how many different values are new."""
        there = [(made[n], row - 1) for n, row in rows if isinstance(n, int)]
        for name, one in stay:
            places = {row - 1 for n, row in rows if n == name}
            there += [(one, place) for place in places & {*one.data.index}]
        tables = {n for n, _ in rows if isinstance(n, str)}
        values = {
            (id(change), column, str(change.data.at[place, column]))
            for change, place in there
            for column in [*change.new, *change.other]
        }
        return len(tables | {id(change) for change, _ in there}), len(values)

    def whole(units: dict[Any, Rows]) -> dict[Any, Rows]:
        """Those of which the page has all rows that the new ones come from."""
        return {one: rows for one, rows in units.items() if _cited(rows, made) <= rows}

    of_each = _subjects(data, made, used, who)
    alone: dict[Any, Rows] = {
        (number, row): _some({*places}, used) | {(number, row)}
        for number, one in enumerate(made)
        for row, places in enumerate(one.made or [], 1)
    }
    # The first of these in which the fewest tables are empty.
    ways = filter(None, [whole(of_each), whole(alone), of_each, alone])
    units = max(ways, key=lambda some: max(shows(rows)[0] for rows in some.values()))
    first = max(units, key=lambda one: shows(units[one]))
    rows = units[first]
    for one in [*units][[*units].index(first) + 1 :]:
        if _longest(rows) < SHOWN and _longest(rows | units[one]) <= MOST:
            rows = rows | units[one]
    who = who if first in of_each else ""
    return [_shown(file, rows, made, used, who) for file in files]


def _longest(rows: Rows) -> int:
    """The number of rows in the longest table."""
    return max(Counter(table for table, _ in rows).values())


def _cited(rows: Rows, made: list[Change]) -> Rows:
    """The rows that the new rows among these come from."""
    new = [(made[n].made or [], row) for n, row in rows if isinstance(n, int)]
    return {place for places, row in new for place in places[row - 1]}


def _subjects(
    data: dict[str, pd.DataFrame], made: list[Change], used: set[Place], who: str
) -> dict[Any, Rows]:
    """The rows of each subject, if there are not too many new ones for the page."""
    tables = {**data, **{number: one.data for number, one in enumerate(made)}}
    if not all(who in one for one in tables.values()):
        return {}
    units: dict[Any, Rows] = {}
    for table, frame in tables.items():
        for row, one in enumerate(frame[who], 1):
            units.setdefault(one, set()).add((table, row))
    few = {
        one: _some(rows, used)
        for one, rows in units.items()
        if set() < _cited(rows, made) <= rows
    }
    return {one: rows for one, rows in few.items() if _longest(rows) <= MOST}


def _some(rows: Rows, used: set[Place]) -> Rows:
    """In each file all of them, or those that the program uses, or the first ones."""
    out: Rows = set()
    for table in {table for table, _ in rows}:
        here = {place for place in rows if place[0] == table}
        if isinstance(table, str) and len(here) > MOST:
            here &= used
            here = here if len(here) <= MOST else {*sorted(here)[:SHOWN]}
        out |= here
    return out


def _shown(
    file: File, rows: Rows, made: list[Change], used: set[Place], who: str
) -> File:
    """The file with the chosen rows. ``who`` is the variable with their subjects."""
    here = sorted(row for table, row in rows if table == file.name)
    changes = []
    for change in file.changes:
        if change.made is None and here:
            places = [row for row in here if row - 1 in change.data.index]
            change = replace(change, rows=places)
        elif change.made:
            [number] = [n for n, one in enumerate(made) if one is change]
            places = sorted(row for table, row in rows if table == number)
            change = replace(change, rows=places)
        changes.append(change)
    file = replace(file, changes=changes)
    if not here:
        return file
    if not who:
        which = "rows that the new rows in the next tab come from"
        return replace(file, rows=here, which=which, same="the same rows")
    subjects = file.data[who]
    some = subjects.iloc[[row - 1 for row in here]].unique()
    every = [int(row) + 1 for row in file.data.index[subjects.isin(some)]]
    of = "one subject" if len(some) == 1 else f"{len(some)} subjects"
    same = "the rows of the same subject" + "s" * (len(some) > 1)
    if here == every:
        which = f"all rows of {of}"
    elif {row for row in every if (file.name, row) in used} <= {*here}:
        which = f"the rows of {of} that the program uses"
    else:
        which = f"{len(here)} of the {len(every)} rows of {of}"
        same = "the same rows"
    return replace(file, rows=here, which=which, same=same)


# ---- HTML -------------------------------------------------------------------


def printed(value: Any, digits: int = 6) -> str:
    """A value as it is printed."""
    if value is None or value is pd.NA or value != value:
        return ""
    return f"{value:.{digits}g}" if isinstance(value, float) else str(value)


def _cell(value: Any) -> str:
    """A value in the table. A text "missing" has quotes, a missing value has none.
    With nine digits each number of a file is whole, and 89.4 - 80.1 is 9.3."""
    text = printed(value, 9)
    if text.casefold() == "missing" or (isinstance(value, str) and not value):
        return f'"{text}"'
    return escape(text) or MISSING


def before(files: list[File]) -> str:
    """The first rows of each file, with the variables that the program uses."""
    out = []
    for file in filter(lambda one: one.name, files):
        rows, columns = file.data.shape
        first = "the first {} rows" if file.rows == _first(file.data) else ""
        which = file.which or (first or "{} rows that show what changes").format(
            len(file.rows)
        )
        more = "".join(
            f" <code>{escape(number)}</code> sorts <code>{escape(text)}</code>."
            for text, number in file.sorts.items()
        )
        more += "".join(
            f" pandas reads the text {_names(texts)} in {_names([column])} as missing."
            for column, texts in file.lost.items()
        )
        out.append(
            f"<p><code>{escape(file.name)}</code>: {rows:,} rows, {columns} variables. "
            f"You see {which}, and only the variables that the program uses.{more}</p>"
            + _table(file.data, file.columns, file.rows, f"Rows of {file.name}")
        )
    return "".join(out)


def several(files: list[File]) -> str:
    """One sentence, if the program has other data later in the same place."""
    says = "<p>The program uses different data in turn. You see the first.</p>"
    return says * any(file.several for file in files)


def after(files: list[File]) -> str:
    """The same rows after the data steps, or nothing if the program has none."""
    read = sum(bool(file.name) for file in files)
    out = [_after(file, change, read) for file in files for change in file.changes]
    used = {name for f in files for c in f.changes for name in _from(c)}
    same = [f.name for f in files if f.name and not f.changes and f.name not in used]
    if out and same:
        out.append(f"<p>Nothing changes in {_list(same)}.</p>")
    return "".join(out)


def _after(file: File, change: Change, read: int) -> str:
    """What is new or not as it was, in words and in a table."""
    made, sources = change.made, _from(change)
    count, all_, last = len(change.data), len(file.data), ""
    name = f"<code>{escape(change.name)}</code>" if change.name else "The data"
    if made is None:
        of = f" of <code>{escape(file.name)}</code>" * (read > 1)
        rows = f"{count:,} of {all_:,} rows{of} stay"
        if count == all_:
            rows = f"{count:,} rows, as in <code>{escape(file.name)}</code>"
        see = "rows that show what changes"
        see = file.same or see * (change.rows != sorted(_first(change.data)))
        if change.unused:
            s, them = ("s", "them") if change.unused > 1 else ("", "it")
            last = f"{change.unused} more new variable{s} came too, and the program "
            last += f"does not use {them}."
    else:
        rows = f"{count:,} new row" + "s" * (count != 1)
        rows += f", one for each {_list(change.key)}" * bool(change.key)
        see = f"{len(change.rows)} of them" * (len(change.rows) < count)
        see = file.same if "subject" in file.same else see
        last = f"The first column says which rows of {_list(sources)} a new row comes "
        last = f"{last}from." if made else ""
    says = [f"{name}: {rows}."]
    for columns, word in ((change.new, "New"), (change.other, "Changed")):
        if columns and made is None:
            s = "s" * (len(columns) > 1)
            says.append(f"{word} variable{s}: {_names(columns)}.")
    says += ["The numbers in them are calculated."] * (made == [])
    says += [f"You see {see}."] * bool(see)
    words = {*file.columns, *change.key, *change.shown, *(change.new * (made != []))}
    columns = [c for c in change.data if c in words]
    label = f"Rows of {change.name or file.name} after the changes"
    first = {row: _cites(made[row - 1], sources) for row in change.rows if made}
    table = _table(change.data, columns, change.rows, label, change, first)
    return f"<p>{' '.join([*says, last]).strip()}</p>{table}"


def _cites(places: list[Place], files: list[str]) -> str:
    """The rows that a new row comes from, such as "adsl 3, adlb 5 to 8"."""
    return ", ".join(
        f"{one.removesuffix('.csv')} " * (len(files) > 1) + _numbers(some)
        for one in files
        if (some := sorted(row for file, row in places if file == one))
    )


def _are_days(values: pd.Series) -> bool:
    """Dates without a time of the day."""
    if not pd.api.types.is_datetime64_any_dtype(values):
        return False
    return bool((values.dropna() == values.dropna().dt.normalize()).all())


def _names(columns: list[str]) -> str:
    return ", ".join(f"<code>{escape(one)}</code>" for one in columns)


def _from(change: Change) -> list[str]:
    """The files that new rows come from."""
    return [*dict.fromkeys(name for name, _ in chain(*(change.made or [])))]


def _list(names: list[str]) -> str:
    return " and ".join(filter(None, [_names(names[:-1]), _names(names[-1:])]))


def _numbers(rows: list[int]) -> str:
    """The numbers 1, 2, 3, and "1 to 9" for more than three."""
    runs: list[list[int]] = []
    for row in rows:
        if runs and runs[-1][-1] == row - 1:
            runs[-1].append(row)
        else:
            runs.append([row])
    return ", ".join(
        f"{one[0]} to {one[-1]}" if len(one) > 3 else ", ".join(map(str, one))
        for one in runs
    )


def _table(
    data: pd.DataFrame,
    columns: list[str],
    rows: list[int],
    label: str,
    change: Change | None = None,
    first: dict[int, str] | None = None,
) -> str:
    """Rows in a box that scrolls. What is new has a color and a word.

    ``first`` is what stands before each row instead of its number.
    """
    new = change.new if change else []
    other = change.other if change else []
    numbers = {
        c for c in columns
        if pd.api.types.is_numeric_dtype(data[c]) and data[c].dtype != bool
    }  # fmt: skip

    data = data.assign(**{c: data[c].dt.date for c in columns if _are_days(data[c])})

    def look(*classes: str) -> str:
        said = " ".join(filter(None, classes))
        return f' class="{said}"' if said else ""

    def cell(row: int, column: str) -> str:
        mark, text = "new" * (column in new), _cell(data.at[row - 1, column])
        if change and change.old is not None and column in other:
            was = _cell(change.old.at[row - 1, column])
            if text != was:
                was = was.replace(MISSING, "missing")
                mark, text = "new", f"{text} <small>was {was}</small>"
        return f"<td{look('num' * (column in numbers), mark)}>{text}</td>"

    head = ""
    for column in columns:
        word = "new" * (column in new) or "changed" * (column in other)
        classes = look("num" * (column in numbers), "new" * bool(word))
        head += f'<th scope="col"{classes}>{escape(column)}'
        head += f" <b>{word}</b></th>" if word else "</th>"
    body = "".join(
        f'<tr><th scope="row">{first[row] if first else row}</th>'
        + "".join(cell(row, column) for column in columns)
        + "</tr>"
        for row in rows
    )
    start = "From rows" if first else "Row"
    return (
        f'<div class="seen" role="region" tabindex="0" aria-label="{escape(label)}">'
        f'<table class="rows"><thead><tr><th scope="col">{start}</th>{head}'
        f"</tr></thead><tbody>{body}</tbody></table></div>"
    )
