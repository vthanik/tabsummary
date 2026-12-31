"""``ts.listing``: every single value in a grid, with statistics below or beside."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import partial
from itertools import groupby
from typing import Any, Literal, NoReturn, Self

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from . import _print
from ._ask import Ask, ask
from ._board import RAISED, Board, Column, Have, Row, RowsBehind
from ._data import Data, Mask, text_of
from ._errors import InputError, one_of, warn
from ._from_numbers import Place, _groups, _names, _two_rows, _walk, note_lost
from ._groups import People, levels_of
from ._result import Result, _with_blocks
from ._steps import Look, Step
from ._summary import METHODS, _note_numbers, describe
from ._words import BOTH_WAYS, CUMULATIVE, Pattern, Slot, read_all

Names = str | Mapping[str, str]
Conditions = Mapping[str, Mapping[str, Any]]


def listing(
    data: IntoDataFrame,
    value: str,
    *,
    rows: Names,
    columns: Names | Sequence[str],
    within: Names | Sequence[str] | None = None,
    text: str | None = None,
    marks: Conditions | None = None,
    exclude: Conditions | None = None,
    where: Mapping[str, Any] | None = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
    confidence: float = 0.95,
) -> ListingResult:
    """Show each single value in a grid, for example one row for each subject.

    ``.stats()`` adds statistics below the values, or beside them with
    ``place="beside"``. A cell is empty if there is no value.

    Args:
        data: Data frame with one row for each value: the subject, the time and the
            value. Two rows for the same cell raise an error that names the column which
            tells them apart.
        value: Column with the values. For example ``"AVAL"``.
        rows: Column with the row labels, usually the subject, for example
            ``rows="USUBJID"``.
        columns: Column whose values become the columns, usually the time, for example
            ``columns="HOUR"``.
        within: Column that splits the table into blocks, one below the other, for
            example ``within="TRT01A"``. Each block has its own statistics.
        text: Column with the text of a value, such as ``BLQ``, for example
            ``text="AVALC"``. It is shown in place of the number. The statistics use the
            number.
        marks: Values to mark with a raised letter. The reason comes first, then the
            condition: ``{"Sample taken late": {"LATE": "Y"}}``.
        exclude: Values to mark and to leave out of the statistics. They stay visible.
            Written as ``marks``: ``{"Vomited after the dose": {"USUBJID": "1015"}}``.
        where: Condition for the rows of ``data``, for example ``where={"PARAMCD":
            "DRUGX"}``.
        levels: Order and names of the values in ``rows``, ``columns`` and ``within``.
            Default: in ascending order.
        labels: Labels of columns, for example ``labels={"HOUR": "Hours after the
            dose"}``. An empty label removes the heading above ``columns``.
        confidence: Confidence level of the intervals in ``.stats()``.

    Returns:
        A `Result`, without ``.compare()``, ``.p_values()``, ``.subgroups()`` and
        ``.plot()``.

    Raises:
        InputError: A column does not exist, or two rows belong to the same cell.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> levels = pd.DataFrame({
        ...     "id": ["A", "A", "B", "B"], "hour": [1, 2, 1, 2],
        ...     "value": [4.0, 2.5, 6.0, 3.1],
        ... })
        >>> table = ts.listing(levels, "value", rows="id", columns="hour")
        >>> table.stats(["n", "mean"]).cell("Mean", "1")
        '5.00'
    """
    said = {"rows": rows, "columns": columns, "within": within}
    named = {
        str(k): str(v)
        for one in said.values()
        if isinstance(one, Mapping)
        for k, v in one.items()
    }
    table = Data(data, {**named, **(labels or {})})
    table.need(value, "listing()")
    names: dict[str, list[str]] = {
        word: _names(table, [*one] if isinstance(one, Mapping) else one, f"{word}")
        for word, one in said.items()
    }
    if len(names["rows"]) != 1:
        raise InputError(
            'listing(): rows= takes one column, rows="id". For blocks of rows, '
            'such as treatments, write within="group".'
        )
    if len(names["columns"]) not in (1, 2):
        raise InputError(
            'listing(): columns=: name one column, columns="hour", or two, the outer '
            "heading first."
        )
    used = [name for own in names.values() for name in own]
    for name in used:
        if used.count(name) > 1:
            raise InputError(
                f"listing(): {name} can be listed only once in rows=, columns=, "
                f"within=."
            )
    if text is not None:
        table.need(text, "text=")
    for word, rules in (("marks", marks), ("exclude", exclude)):
        _check_rules(table, rules, word)
    people = People(table, where=where)
    question = ask(
        "listing", people.table, people, levels=levels, confidence=confidence,
        where=names, value=value, text=text, marks=marks or {}, exclude=exclude or {},
        group_n=None, stub=named,
    )  # fmt: skip
    return ListingResult(make, question, Look())


def _check_rules(data: Data, rules: Any, word: str) -> None:
    if rules is None:
        return
    good = isinstance(rules, Mapping)
    if not good or not all(isinstance(one, Mapping) and one for one in rules.values()):
        raise InputError(
            f"listing(): {word}= is a dictionary with the reason first, and then a "
            f'dictionary with the condition: {word}={{"Sample taken late": '
            f'{{"{data.names[-1]}": "Y"}}}}.'
        )
    for one in rules.values():
        for name in one:
            data.need(name, f"{word}=")


# ---- the marks


class Marks:
    """The letters behind the values, and what the statistics leave out."""

    def __init__(self, ask: Ask, shown: Mask) -> None:
        data = ask.data
        self.letters = [""] * data.count
        self.out: Mask = np.zeros(data.count, bool)
        self.reasons: list[tuple[str, str, bool]] = []
        """The letter, the reason, and does it leave the values out?"""
        both = [
            (word, one) for word in ("marks", "exclude") for one in ask.options[word]
        ]
        for word, reason in both:
            hit = data.where(ask.options[word][reason], f"{word}=") & shown
            if word == "exclude":
                self.out |= hit
            if not hit.any():
                warn(f"{word}=: {reason!r} fits no value of the table.")
                continue
            if len(self.reasons) == 26:
                raise InputError("listing(): there are letters for 26 reasons only.")
            letter = "abcdefghijklmnopqrstuvwxyz"[len(self.reasons)]
            self.reasons.append((letter, str(reason), word == "exclude"))
            for i in np.flatnonzero(hit):
                self.letters[i] += letter

    def note(self, board: Board, stats: bool) -> None:
        for letter, reason, out in self.reasons:
            text = reason.strip().removesuffix(".")
            text += ", not in the statistics" if out and stats else ""
            board.note(f"{letter} = {text}.")


# ---- the table


def make(ask: Ask, look: Look) -> Board:
    board = ask.board(look)
    data, said, value = ask.data, ask.options["where"], ask.options["value"]
    board.quotes = not data.is_number(value)
    (row,), columns, within = said["rows"], said["columns"], said["within"]
    names = [*within, row]
    known = {n: levels_of(data, n, ask.levels) for n in (*names, *columns)}
    shown = np.ones(data.count, bool)
    for name, levels in known.items():
        if not levels:
            raise InputError(f"listing(): {name} has no values.")
        own: Mask = np.any([one.mask for one in levels], axis=0)
        note_lost(data, board, name, own)
        shown &= own
    marks = ask.once("marks", lambda: Marks(ask, shown))
    below = look.patterns("numbers", value, RowsBehind(data, shown))
    if not any(step.kind == "numbers" for step in look.steps):
        below = None
    side = read_all(look._last("beside"))
    marks.note(board, bool(below or side))

    places = _groups(ask, board, columns[0], [known[n] for n in columns])
    if above := data.labels.get(columns[-1], columns[-1]):
        for c in board.columns:
            c.spanners = (*c.spanners, above)
    beside = _beside(board, side or (), ask.confidence)
    heads = [data.label(n) for n in names]
    board.heads, board.stub = heads, heads[-1]
    if any(n in ask.options["stub"] for n in within):
        board.stub = _with_blocks(heads[-1], heads[:-1], 1)

    grid = Grid(ask, board, marks.out)
    before: tuple[str, ...] = ()
    lines = _walk(data, names, len(within), known)
    for block, some in groupby(lines, lambda line: line[0][:-1]):
        rows = [*some]
        inside: Mask = np.any([mask for _, mask in rows], axis=0)
        for depth, name in enumerate(block):
            if block[: depth + 1] != before[: depth + 1]:
                key = " | ".join(block[: depth + 1])
                new = Row(name, {}, depth, "outer", key)
                new.apart = bool(below and board.rows and depth == 0)
                board.rows.append(new)
        before = block
        grid.start(names[:-1], block)
        for path, mask in rows:
            new = grid.row(path[-1], line="value")
            grid.values(new, mask, places, marks.letters)
            for key, p in beside.items():
                new.cells[key] = grid.statistic(p, new, key, mask, path[-1])
        for i, p in enumerate(below or ()):
            new = grid.row(p.label(ask.confidence), line=p.text)
            new.apart = i == 0
            for place in places:
                assert place.mask is not None
                if (mask := inside & place.mask).any():
                    new.cells[place.key] = grid.statistic(p, new, place.key, mask)
    if below or side:
        grid.note([*(below or ()), *(side or ())], shown)
    return board


def _beside(
    board: Board, cells: Sequence[Pattern], confidence: float
) -> dict[str, Pattern]:
    """A column for each statistic at the right. Two visits may have its name."""
    out: dict[str, Pattern] = {}
    taken = {c.key for c in board.columns}
    for p in cells:
        label = key = p.label(confidence)
        while key in taken:
            key += " "
        taken.add(key)
        board.columns.append(Column(key, label, role="statistic"))
        out[key] = p
    return out


class Grid:
    """Fills the cells of one block after the other."""

    def __init__(self, ask: Ask, board: Board, out: Mask) -> None:
        self.ask, self.board, self.data = ask, board, ask.data
        self.name: str = ask.options["value"]
        self.items = self.data.values(self.name)
        self.is_number = self.data.is_number(self.name)
        self.x = (
            self.data.floats(self.name) if self.is_number else np.zeros(self.data.count)
        )
        self.known: Mask = self.data.codes(self.name)[0] >= 0
        self.counts: Mask = self.known & ~out
        self.out = out
        self.texts = _texts(ask)
        (row,), within = ask.options["where"]["rows"], ask.options["where"]["within"]
        self.measured = {n for n in within if _differs(self.data, n, row)}
        """The columns of ``within=`` with several values for a subject."""

    def start(self, names: Sequence[str], block: tuple[str, ...]) -> None:
        self.block, self.deep = " | ".join(block), len(block)
        self.within = ", ".join(f"{n} = {v}" for n, v in zip(names, block, strict=True))
        self.also = dict(zip(names, block, strict=True))
        kinds = [v for n, v in self.also.items() if n in self.measured]
        self.places = self.ask.once(("places", *kinds), lambda: self._places(names))

    def _places(self, names: Sequence[str]) -> _print.Places:
        """The decimals. Only blocks of measurements have their own.

        Blocks of subjects share them: 6.0 with the low dose, and 8.0 with the high one.
        """
        same = self.known.copy()
        for name in names:
            if name in self.measured:
                levels = levels_of(self.data, name, self.ask.levels)
                same &= next(o.mask for o in levels if o.label == self.also[name])
        return _print.places(self.x[same] if self.is_number else ())

    def row(self, label: str, line: str) -> Row:
        kind = "level" if self.deep else "value"
        new = Row(label, {}, self.deep, kind, self.block, line=line)
        self.board.rows.append(new)
        return new

    def values(
        self, row: Row, mask: Mask, places: Sequence[Place], letters: Sequence[str]
    ) -> None:
        for place in places:
            assert place.mask is not None
            own = mask & place.mask
            found = np.flatnonzero(own)
            if len(found) > 1:
                where = [*self.also.values(), row.label, place.key]
                _two_rows(self.ask, found, where)
            if not len(found):
                continue
            i = int(found[0])
            text, value = self.texts[i], self.items[i]
            have = Have({}, places=self.places)
            if not text and value is not None:
                context = RowsBehind(self.data, own, self.also)
                text = self.board._one(Slot("min"), value, have, self.name, context)
            base = self._base(row.label, place.key)
            self.board._add("value", value, text, None, base, have)
            if letters[i]:
                text += RAISED + letters[i]
            row.cells[place.key] = text
            row.behind[place.key] = partial(np.copy, own)

    def _base(self, level: str | None, group: str) -> dict[str, Any]:
        return {
            "table": "listing", "column": self.name, "level": level,
            "within": self.within, "group": group, "versus": None, "count": None,
            "out_of": None,
        }  # fmt: skip

    def statistic(
        self, p: Pattern, row: Row, key: str, mask: Mask, level: str | None = None
    ) -> str:
        """One number of these rows, without the excluded ones."""
        confidence, rows = self.ask.confidence, mask & self.counts
        whole = int((mask & ~self.out).sum())
        count = int(rows.sum())
        names = sorted({s.name for s in p.slots})
        values = describe(self.x[rows], names, confidence) | {
            "n": count, "N": whole, "missing": whole - count,
            "missing percent": 100 * (whole - count) / whole if whole else None,
        }  # fmt: skip
        have = Have(
            values, places=self.places, methods=METHODS, confidence=confidence,
            parts={"missing percent": (whole - count, whole)},
        )  # fmt: skip
        row.behind[key] = partial(np.copy, rows)
        return self.board.write(
            p, have, RowsBehind(self.data, rows, self.also), table="listing",
            column=self.name, level=level, within=self.within,
            group="" if level else key, rows=lambda: self.x[rows],
        )  # fmt: skip

    def note(self, patterns: Sequence[Pattern], shown: Mask) -> None:
        names = sorted({s.name for p in patterns for s in p.slots})
        label = self.data.label(self.name)
        rows, level = self.counts & shown, self.ask.confidence
        _note_numbers(self.board, names, self.x, rows, label, level)
        for text in _how_texts_count(self, shown & ~self.out):
            self.board.note(text)


def _differs(data: Data, name: str, row: str) -> bool:
    """Has one of the rows, such as a subject, several values of this column?"""
    both = (data.codes(one)[0].tolist() for one in (row, name))
    pairs = {pair for pair in zip(*both, strict=True) if min(pair) >= 0}
    subjects = [subject for subject, _ in pairs]
    return len({*subjects}) < len(subjects)


def _texts(ask: Ask) -> list[str]:
    """What ``text=`` prints for each row of the data."""
    if ask.options["text"] is None:
        return [""] * ask.data.count
    values = ask.data.values(ask.options["text"])
    return ["" if v is None else text_of(v) for v in values]


COUNTS = {"percent", "events", "percent of sum", *CUMULATIVE, *BOTH_WAYS}
"""Statistics of categories."""
MANY = 5
"""More different texts are not explained one by one."""


def _how_texts_count(grid: Grid, shown: Mask) -> list[str]:
    """Notes such as "BLQ counts as 0 in the statistics"."""
    means: dict[str, set[str]] = {}
    for i in np.flatnonzero(shown):
        text = grid.texts[i]
        if text and not _is_number(text):
            number = f"{grid.x[i]:.12g}" if grid.known[i] else ""
            means.setdefault(text, set()).add(number)
    if len(means) > MANY:
        return ["The statistics use the number behind each text."]
    out = []
    for text, found in means.items():
        numbers = sorted(found - {""}, key=float)
        if len(numbers) > MANY:
            out.append(f"{text} counts with the number in the data.")
        elif numbers:
            value = grid.board.ours(" or ".join(numbers))
            out.append(f"{text} counts as {value} in the statistics.")
        if "" in found:
            which = f"{text} without a number" if numbers else text
            out.append(f"{which} is not in the statistics.")
    return out


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


class ListingResult(Result):
    """A grid of single values, created by `ts.listing`."""

    def _build(self) -> Board:
        board = self._make(self._ask, self._look)
        cells = (text for row in board.rows for text in row.cells.values())
        board.note_no_value(text for text in cells if text in board.unknown)
        return board

    def stats(
        self, rows: Any = None, *, place: Literal["below", "beside"] = "below",
        no_value: str | None = None, **other: Any,
    ) -> Self:  # fmt: skip
        """Add statistics of the values, below each block or beside each row.

        Args:
            rows: Statistics, written as they should read: ``["n", "mean (sd)"]``.
            place: ``"below"``: rows below the values, one number for each column.
                ``"beside"``: columns at the right, one number for each row. Two steps
                give both.
            no_value: Text for a statistic that cannot be calculated, such as the SD of
                one value. Default: ``"NE"``.
            **other: Not available for single values.

        Raises:
            InputError: A statistic does not exist, or the values are not numbers.
        """
        if other:
            raise InputError(
                f".stats(): {next(iter(other))}= does not fit a listing, because it "
                "counts no categories."
            )
        one_of(place, ("below", "beside"), ".stats(): place")
        steps = []
        if rows is not None:
            data, name = self._ask.data, self._ask.options["value"]
            if isinstance(rows, Mapping):
                raise InputError(
                    ".stats(): a listing shows one column, so write a list and no "
                    'dictionary: .stats(["n", "mean (sd)"]).'
                )
            if not data.is_number(name):
                raise InputError(
                    f".stats(): {name} holds text, and statistics need numbers. Name "
                    "the column with the numbers first, and the texts in text=."
                )
            for p in read_all(rows):
                if wrong := [s.base for s in p.slots if s.base in COUNTS]:
                    raise InputError(
                        f".stats(): {wrong[0]} belongs to categories, and a listing "
                        'shows single values. Write for example "n" or "mean (sd)".'
                    )
            if place == "below":
                steps.append(self._rows_step(rows))
            else:
                self._rows_step(rows)
                steps.append(Step("beside", rows))
        if no_value is not None:
            if not isinstance(no_value, str):
                raise InputError(f".stats(): {no_value!r} must be a text.")
            steps.append(Step("no value", no_value))
        if not steps:
            raise InputError(
                '.stats(): name the statistics, for example .stats(["n", "mean (sd)"]).'
            )
        return self._add(*steps)

    def compare(self, *_: Any, **__: Any) -> NoReturn:
        """Not available for single values."""
        _single_values(".compare()")

    def p_values(self, *_: Any, **__: Any) -> NoReturn:
        """Not available for single values."""
        _single_values(".p_values()")

    def subgroups(self, *_: Any, **__: Any) -> NoReturn:
        """Not available for single values."""
        _single_values(".subgroups()")

    def plot(self, **_: Any) -> NoReturn:
        """Not available for single values."""
        raise InputError(
            ".plot(): a listing shows single values and has no figure. Draw them with "
            "ts.plot.lines(...) or ts.plot.concentration(...)."
        )


def _single_values(word: str) -> NoReturn:
    raise InputError(
        f"{word}: a listing shows single values. To compare groups at each time, use "
        "ts.over_time(...)."
    )
