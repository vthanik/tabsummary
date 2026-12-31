"""The table while it is made: columns, rows, cells, and every raw number."""

from __future__ import annotations

import datetime as dt
import math
import re
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import product
from typing import TYPE_CHECKING, Any

import numpy as np

from . import _abbreviations, _print
from ._data import Data, Mask, same_value, text_of
from ._errors import InputError
from ._groups import Group
from ._stars import LIMITS, note, stars
from ._steps import PERCENT, Look, check_percent, default_places
from ._words import (
    BOTH_WAYS,
    CUMULATIVE,
    PERCENTILE,
    SHARE,
    WHOLE,
    Pattern,
    Slot,
    ci,
    kind_of,
    read,
    shown,
)

if TYPE_CHECKING:
    from ._ask import Block

NUMBER_COLUMNS = (
    "table", "column", "level", "within", "group", "versus", "statistic", "value",
    "text", "count", "out_of", "method", "confidence",
)  # fmt: skip


COUNT = "N = {n}"
"""The number of subjects in a heading. In ``.texts()`` the user writes it like this."""


_MISSING = re.compile(
    r"(?P<label>.+): missing in (?P<rows>\d+ [^()]+?)(?P<where>| \(.*)\."
)
_NOT_SHOWN = re.compile(
    r"Not shown(?P<where>.*?): (?P<count>\d+ [^:()]+?) with another value of "
    r"(?P<label>[^()]+)\."
)

_ALL_OR_NONE = re.compile(
    r"(?P<label>.+): (?P<rest>in both groups, none or all of the subjects .+)"
)

MARKS = "ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖ"
HIGH = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
"""The marks of notes in plain text."""
RAISED = "\u202f"
"""Stands between a mean and its letters. On a page the letters are raised."""


class RowsBehind:
    """The rows of the data behind one printed row; see ``_steps.Context``."""

    def __init__(self, data: Data, mask: Mask, also: Mapping[str, str] | None = None):
        self.data, self.mask = data, mask
        self.also = dict(also or {})
        """Printed names, so that ``{"PARAM": {"Potassium": ...}}`` works too."""

    def holds(self, column: str, value: Any) -> bool:
        if column in self.also and same_value(self.also[column], value):
            return True
        if column not in self.data.names:
            return False
        codes, values = self.data.codes(column)
        found = np.unique(codes[self.mask])
        if len(found) != 1 or found[0] < 0:
            return False
        return same_value(values[found[0]], value)


@dataclass
class Have:
    """What is known for one cell, before it is text."""

    values: dict[str, Any]
    """By name. An interval is a pair: ``"mean ci": (72.1, 78.3)``."""
    count: int | None = None
    out_of: int | None = None
    places: _print.Places = field(default_factory=lambda: _print.Places(0, 1))
    methods: Mapping[str, str] = field(default_factory=dict)
    effect: str | None = None
    """What an effect is like: ``"share"``, ``"centre"`` or ``"ratio"``."""
    measure: str | None = None
    """The name of the effect: ``"risk ratio"``."""
    confidence: float | None = None
    parts: Mapping[str, tuple[float, float]] = field(default_factory=dict)
    """What another percent than ``"percent"`` is made of, and its count:
    ``"cumulative percent": (3266, 5057)``."""
    amount: str | None = None
    """The column of ``sum_of=``. Its decimals are those of the sum."""
    marks: Mapping[str, str] = field(default_factory=dict)
    """A sign behind a number: ``{"max": "+"}`` for a time that is still running."""


@dataclass
class Column:
    key: str
    label: str
    spanners: tuple[str, ...] = ()
    """From the top down."""
    count: int | None = None
    """The N of the heading."""
    group: Group | None = None
    role: str = "group"
    """``"group"``, ``"effect"``, ``"p"``, ``"statistic"`` or ``"missing"``."""
    ref: Group | None = None
    """What an effect is compared with."""
    align: str = ""
    """``"left"`` for text. Numbers line up below each other in the rows with the same
    ``Row.line``, or with ``"all rows"`` in the whole table."""
    about: str = ""
    """Whose p-value it is: the key of a group that is compared with another one."""
    finished: bool = False
    """A group of finished numbers: only its name is known, not who is in it."""


@dataclass
class Row:
    label: str
    cells: dict[str, str] = field(default_factory=dict)
    indent: int = 0
    kind: str = "value"
    """``"heading"``, ``"value"``, ``"level"``, ``"outer"``, ``"any"``, ``"missing"``,
    ``"known"``, ``"effect"``, ``"p"``, ``"block"``."""
    block: str = ""
    """Rows of one block stay together and line up."""
    source: Any = None
    """What a comparison needs: see ``_compare.py``."""
    behind: dict[str, Callable[[], Mask]] = field(default_factory=dict)
    """The rows of the data that a cell counts."""
    line: str = ""
    """Rows with the same text here have their numbers below each other. Counts leave it
    empty: they line up in the whole table. A mean and a range have their own."""
    said: str = ""
    """The name that the user wrote, if ``label`` adds the statistic to it."""
    statistic: str = ""
    """What the row shows, if ``label`` is only the visit and the heading of the table
    says the statistic. See ``Board.unfold``."""
    by_effect: bool = False
    """Does the size of its effect decide where it stands? See ``sort="effect"``."""
    lines: dict[str, str] = field(default_factory=dict)
    """Another ``line`` for these columns: they come from a table of their own, which
    stands beside the others."""
    part: tuple[int, ...] = ()
    """Which of the tables of ``ts.combine`` it comes from."""
    others: dict[str, Any] = field(default_factory=dict)
    """Several columns of the data beside each other, such as the value and its change:
    the ``source`` of each, by its name."""
    shows: tuple[str, ...] = ()
    """In a survival table: the statistics of the row, so that a difference of two
    medians can stand beside the medians."""
    moment: float | None = None
    """The time that the numbers of the row belong to: the 6 of "At 6 months"."""
    apart: bool = False
    """Always an empty line above it: the statistics below single values, and the next
    block."""
    marks: dict[str, str] = field(default_factory=dict)
    """A note for one cell, such as the test of its p-value. See ``Board.marks``."""
    skip: int = 0
    """How many columns of ``.headings("column")`` stay empty behind this name."""


def section(row: Row, key: str) -> str:
    """In this column, rows with the same text line up.

    An interval alone, "(1.1, 9.3)", has no number in front of its bracket, so it stands
    apart from "3 (3.3)".
    """
    if key in row.lines:
        return row.lines[key]
    cells = [c for c in row.cells.values() if c]
    alone = bool(cells) and all(c.startswith(("(", "[")) for c in cells)
    return row.line or ("(" if alone else "")


def paths(rows: Iterable[Row]) -> Iterator[tuple[list[Row], str]]:
    """Each row with those above it, and their labels: ``"Sex, n (%) > F"``."""
    above: list[Row] = []
    for row in rows:
        above = [*(r for r in above if r.indent < row.indent), row]
        yield above, " > ".join(r.label for r in above)


def rows_named(
    rows: Sequence[Row], label: str, among: Sequence[Row]
) -> list[tuple[str, Row]]:
    """The rows with this label, or with this one and what stands above: ``Sex > F``."""
    found: list[tuple[str, Row]] = []
    short: list[tuple[str, Row]] = []
    for above, path in paths(rows):
        if not any(above[-1] is r for r in among):
            continue
        both = ({r.label, r.said or r.label} for r in above)
        if f" > {path}".endswith(f" > {label}"):
            found.append((path, above[-1]))
        elif any(f" > {' > '.join(p)}".endswith(f" > {label}") for p in product(*both)):
            short.append((path, above[-1]))
    return found or short


class Board:
    """All questions fill one of these. All outputs read it."""

    def __init__(self, look: Look, confidence: float = 0.95) -> None:
        self.look, self.confidence = look, confidence
        self.mark = look.decimal_mark
        """Between a number and its decimals, if the user says it. Every number gets it
        where it is written, so that texts of the data stay as they are."""
        self.words: set[str] = set()
        """Our own words with a decimal in labels: ``"P2.5"``, ``"97.5% CI"``. A label
        is also a name in the program, so it gets its mark at the very end."""
        self.columns: list[Column] = []
        self.rows: list[Row] = []
        self.numbers: list[dict[str, Any]] = []
        self.notes: list[str] = []
        self.short: dict[str, str] = {}
        """The abbreviations of this table, and what they mean."""
        self.explains = True
        """Does the last note explain them?"""
        self.quotes = False
        """Are the cells texts of the data, and not our numbers?"""
        self.unknown: set[str] = set()
        """Cells that hold a number which cannot be calculated."""
        self.stub = ""
        self.count_text = COUNT
        self.cell_text = ""
        """What stands in the cells, below the N: ``"n (%) [events]"``."""
        self.plain_stub: str | None = None
        """The same without the statistic of all rows, if ``stub`` names one."""
        self.heads: list[str] = []
        """The titles if every kind of heading has its own column, see ``_leading.py``.
        """
        self.tables: dict[str, Any] = {}
        """Other tables of raw numbers, for ``.tables``."""
        # name: (SAS name, what to add, R name if there is one)
        self.not_made: dict[str, tuple[str, ...]] = {}
        self.page: dict[str, Any] = {}
        """What `tabreport` sets for the page, if the table is a wide one."""
        self.limits: tuple[float, ...] = LIMITS
        """A p-value below each of them gets a star."""
        self.p_cell = read("p")
        """How a p-value prints, with or without stars."""
        self.starred = False
        """Does a cell ask for stars? Then a note explains them."""
        self.heading: tuple[str, ...] = ()
        """The names of the block that is written now."""
        self.blocks: dict[tuple[int, ...], Mapping[str, int]] = {}
        """How many levels of headings each column of the data closes, for each table of
        ``ts.combine``: see ``Row.part``."""
        self.sizes: list[tuple[Row, dict[str, int]]] = []
        """The N of blocks that are not printed yet."""

    def count_of(self, column: Column) -> str:
        """The N below a heading and what stands in the cells, or an empty text."""
        said = self.count_text if column.count is not None else ""
        cells = self.cell_text if column.role == "group" else ""
        size = said.replace("{n}", str(column.count))
        return "\n".join(filter(None, (size, cells)))

    def ours(self, text: str) -> str:
        """A text with numbers of ours, and nothing from the data, as it prints."""
        return _print.with_comma(text) if self.mark == "," else text

    def say(self, word: str) -> None:
        """Our own word in a label, such as "At 2.5". See ``words``."""
        if "." in word:
            self.words.add(word)

    def words_with_comma(self) -> None:
        """Give our own words in labels and notes their decimal comma."""
        if self.mark != "," or not self.words:
            return
        one = "|".join(map(re.escape, sorted(self.words, key=len, reverse=True)))
        ours = re.compile(rf"(?<!\w)(?:{one})(?:, (?:{one}))*(?![\w.])")

        def change(text: str) -> str:
            return ours.sub(lambda x: self.ours(x[0].replace(", ", "; ")), text)

        self.stub, self.cell_text = change(self.stub), change(self.cell_text)
        self.heads = [*map(change, self.heads)]
        self.notes = [*map(change, self.notes)]
        for column in self.columns:
            column.label = change(column.label)
            column.spanners = tuple(map(change, column.spanners))
        for row in self.rows:
            row.label, row.said = change(row.label), change(row.said)

    def note(self, text: str) -> None:
        if text not in self.notes:
            self.notes.append(text)

    def join_notes(self) -> None:
        """One line for what is the same in several columns.

        "ALT: missing in 7 rows." and "AST: missing in 7 rows." are one note.
        """
        from ._adjust import listed

        alike: dict[tuple[str, str], list[tuple[str, str]]] = {}
        out: dict[Any, str] = {}
        for text in self.notes:
            key: Any = text
            if found := _MISSING.fullmatch(text):
                key = ("missing", found["rows"] + found["where"])
                alike.setdefault(key, []).append((found["label"], found["rows"]))
            elif found := _NOT_SHOWN.fullmatch(text):
                key = ("not shown", found["where"])
                alike.setdefault(key, []).append((found["label"], found["count"]))
            elif found := _ALL_OR_NONE.fullmatch(text):
                key = ("all or none", found["rest"])
                alike.setdefault(key, []).append((found["label"], ""))
            out.setdefault(key, text)
        for key, own in alike.items():
            if len(own) == 1:
                continue
            if key[0] == "all or none":
                names = f"{len(own)} rows"
                if len(own) <= 5:
                    names = "; ".join(label for label, _ in own)
                out[key] = f"{names}: {key[1]}"
                continue
            if key[0] == "missing":
                out[key] = f"{listed(x for x, _ in own)}: missing in {key[1]}."
            else:
                names = listed(f"{label} ({count})" for label, count in own)
                out[key] = f"Not shown{key[1]}: another value of {names}."
        self.notes = [*out.values()]

    @property
    def marks(self) -> dict[str, str]:
        """The notes of single cells, each with its mark, in the order of the cells."""
        texts = [r.marks.get(c.key) for r in self.rows for c in self.columns]
        own = [*dict.fromkeys(text for text in texts if text)]
        return {text: self._mark(i) for i, text in enumerate(own)}

    @property
    def numbered(self) -> bool:
        """Letters and stars in the cells mean something else, so marks are numbers."""
        cells = (text for row in self.rows for text in row.cells.values())
        return any(RAISED in text or text.endswith("*") for text in cells)

    def _mark(self, i: int) -> str:
        if self.numbered or i >= len(MARKS):
            return str(i + 1).translate(HIGH)
        return MARKS[i]

    @property
    def all_notes(self) -> list[str]:
        """The notes, those with a mark, and last the abbreviations."""
        marked = [f"{mark} {text}" for text, mark in self.marks.items()]
        return [*self.notes, *marked, *filter(None, [_abbreviations.line(self.short)])]

    def note_stars(self) -> None:
        if self.starred:
            self.note(self.ours(note(self.limits)))

    def unfold(self) -> None:
        """Give each visit a heading of its own, and its row the name of the statistic.

        Needed as soon as a second row stands below a visit.
        """
        rows: list[Row] = []
        for row in self.rows:
            if row.kind in ("outer", "block") and row.said:
                row.label, row.said = row.said, ""
            if row.statistic:
                heading = Row(row.label, {}, row.indent, "heading", row.block)
                heading.skip, row.skip = row.skip, 0
                rows.append(heading)
                row.label, row.statistic = row.statistic, ""
                row.indent += 1
            rows.append(row)
        self.rows = rows
        if self.plain_stub is not None:
            self.stub, self.plain_stub = self.plain_stub, None
            visit = self.heads[-1].rpartition("\n")[2]
            self.heads = [*self.heads[:-1], visit, self.stub.partition("\n")[0]]

    def block_heading(self, block: Block) -> None:
        """The names of a block, without those that stand above it already.

        A part of the subjects, such as the women, has its own N in every group.
        """
        labels = block.labels
        for i, (label, sizes) in enumerate(zip(labels, block.sizes, strict=True)):
            if self.heading[: i + 1] != labels[: i + 1]:
                row = Row(label, {}, i, "block", block.text, line="N")
                row.skip = block.skips[i]
                self.rows.append(row)
                self.sizes.append((row, sizes))
        self.heading = labels
        self.write_sizes()

    def write_sizes(self) -> None:
        """Print the N of the blocks, as soon as the columns are known."""
        first: dict[str, str] = {}
        for c in self.columns:
            if c.group is not None:
                first.setdefault(c.group.key, c.key)
        if first:
            for row, sizes in self.sizes:
                row.cells = {
                    first[key]: self.count_text.replace("{n}", str(n))
                    for key, n in sizes.items()
                    if key in first
                }
            self.sizes = []

    def sizes_behind(self) -> None:
        """Put the N of a section behind its name, if it would stand below a level.

        "N = 4" below "High" reads as if four women were high. Headings in a column of
        their own do this themselves.
        """
        if self.look.headings[0] != "row":
            return
        for row in self.rows:
            if row.kind == "block" and row.line == "N" and len(row.cells) == 1:
                ((key, size),) = row.cells.items()
                own = next((c.group for c in self.columns if c.key == key), None)
                same = [c for c in self.columns if own is not None and c.group is own]
                alone = {c.group.key for c in self.columns if c.group is not None}
                if len(same or self.columns) > 1 and len(alone) < 2:
                    row.said = row.label  # ``.cell("Women > High", ...)`` finds it
                    row.label, row.cells = f"{row.label} ({size})", {}

    def note_no_value(self, cells: Iterable[str]) -> None:
        """What ``NE`` means, if one of these cells is it, or holds it as a word."""
        sign = self.look.no_value
        if not sign:
            return
        word = re.compile(rf"(?<![^\s(,\[]){re.escape(sign)}(?![^\s),;\]])")
        if any(word.search(text) for text in cells):
            if sign.isalpha():
                self.short[sign] = "not estimable"
            else:
                self.note(f"{sign} = not estimable.")

    def write(
        self,
        pattern: Pattern,
        have: Have,
        context: Any,
        *,
        table: str,
        column: str | None = None,
        level: str | None = None,
        within: str = "",
        group: str = "",
        versus: str | None = None,
        rows: Callable[[], Any] | None = None,
    ) -> str:
        """Make the text of a cell, and keep its numbers."""
        base = {
            "table": table, "column": column, "level": level, "within": within,
            "group": group, "versus": versus, "count": have.count,
            "out_of": have.out_of,
        }  # fmt: skip
        if pattern.call is not None:
            return self._own(pattern, have, context, base, rows)
        for slot in pattern.slots:
            self.say(_word(slot.name, have.confidence or self.confidence))
        if any(slot.base == "percent" != slot.name for slot in pattern.slots):
            self._choose_interval(have)
        texts: dict[Slot, str] = {}
        for slot in pattern.slots:
            if slot.name == "stars":
                texts[slot] = self._stars(have, base, keep="p" not in pattern.names)
                continue
            text = self._text(slot, have, column, context)
            texts[slot] = text
            self._keep(slot, have, text, base)
        return self._fill(pattern, texts, have)

    def _stars(self, have: Have, base: dict[str, Any], keep: bool) -> str:
        """``keep``: the p-value does not print. Its number is recorded here."""
        self.starred = True
        p = have.values.get("p")
        text = "" if p is None else stars(p, self.limits)
        if keep:
            self._add("p", p, text, have.methods.get("p"), base, have)
        return text

    def _choose_interval(self, have: Have) -> None:
        """The interval of a percent that ``.stats(percent_ci=)`` asks for."""
        method = self.look.percent_ci
        if method == "wilson" or have.count is None:
            return
        from .stat.shares import SHARE_INTERVALS, proportion

        if have.methods.get("percent ci") != "Wilson":
            raise InputError(
                ".stats(): percent_ci= does not work in a weighted table. Its interval "
                "comes from the survey design. Leave percent_ci= out."
            )
        have.methods = {**have.methods, "percent ci": SHARE_INTERVALS[method][0]}
        if have.out_of:
            level = have.confidence or self.confidence
            found = proportion(have.count, have.out_of, method, level)
            assert found.conf_low is not None and found.conf_high is not None
            limits = 100 * found.conf_low, 100 * found.conf_high
            have.values = {**have.values, "percent ci": limits}

    def note_percent_ci(self, confidence: float) -> None:
        from .stat.shares import SHARE_INTERVALS

        name = SHARE_INTERVALS[self.look.percent_ci][0]
        self.note(f"{ci(confidence)} for percentages: {name}.")

    # ---- text

    def _text(self, slot: Slot, have: Have, column: str | None, context: Any) -> str:
        value = have.values.get(slot.name)
        if slot.name == "sum" and have.amount is not None:
            column = have.amount
        if slot.name.endswith((" ci low", " ci high")):
            pair = have.values.get(f"{slot.base} ci")
            value = None if pair is None else pair[slot.name.endswith("high")]
        if isinstance(value, tuple):
            both = [self._one(slot, v, have, column, context) for v in value]
            if all(b == self.look.no_value for b in both):
                return self.look.no_value
            return self.between.join(both) + have.marks.get(slot.name, "")
        text = self._one(slot, value, have, column, context)
        return text + have.marks.get(slot.name, "")

    @property
    def between(self) -> str:
        """What stands between two numbers."""
        return "; " if self.mark == "," else ", "

    def _one(
        self, slot: Slot, value: Any, have: Have, column: str | None, context: Any
    ) -> str:
        if value is None or (isinstance(value, float) and math.isnan(value)):
            return self.look.no_value
        if isinstance(value, str):
            return value
        if not isinstance(value, int | float | np.number):
            style = self.look.date_style  # a date
            day = isinstance(value, dt.date)  # and not a time of day
            return value.strftime(style) if style and day else text_of(value)
        return self.ours(self._number(slot, value, have, column, context))

    def _number(
        self, slot: Slot, value: Any, have: Have, column: str | None, context: Any
    ) -> str:
        """A number with a decimal point."""
        kind = kind_of(slot.name)
        if kind == WHOLE:
            return _print.rounded(float(value), 0)
        if math.isinf(value):
            return "∞" if value > 0 else "-∞"
        own = self._places(have, column, context)
        said = self.look.precision(slot, column, context, have.effect, have.measure)
        if short := said == SHARE:
            said = PERCENT
        if SHARE not in (kind, have.effect) and kind != "cv":
            check_percent(slot.name, said)
        if kind == "p":
            return _print.p_value(float(value), said)
        part, whole = have.parts.get(slot.name, (None, None))
        if slot.name == "percent":
            part, whole = have.count, have.out_of
        if part is not None and whole and 0 <= part <= whole:
            return _print.percent(part, whole, said, own, short=short)
        decimals = default_places(said, own)

        def text(number: float) -> str:
            if decimals is not None:
                return _print.rounded(number, decimals)
            return _print.number(number, said, own)

        ratio = have.effect == "ratio" and slot.base in (have.measure, "estimate")
        if ratio and value >= 1000:  # as PROC LOGISTIC: >999.999
            most = text(1000.0).partition(".")[2]
            return f">999.{most.replace('0', '9')}" if most else ">999"
        return text(float(value))

    def _places(self, have: Have, column: str | None, context: Any) -> _print.Places:
        said = self.look.said_places(column, context)
        if said is None:
            return have.places
        if isinstance(said, str):
            said = _decimals_column(said, context)
        return have.places if said is None else _print.places((), int(said))

    def _fill(self, pattern: Pattern, texts: dict[Slot, str], have: Have) -> str:
        nothing = self.look.no_value
        if have.out_of == 0 and "percent" in pattern.names and self.look.said_no_value:
            return nothing  # nobody is in this group
        if (
            have.count == 0
            and {"percent", "percent of sum", *BOTH_WAYS} & {*pattern.names}
            and not any(s.name.startswith("percent ci") for s in pattern.slots)
            and not pattern.has(CUMULATIVE)
        ):
            if self.look.zero is not None and have.out_of != 0:
                return self.ours(self.look.zero)
            if "N" not in pattern.names:
                return "0"
            before = self.joined(_before_percent(pattern, texts))
            if before := before.rstrip(" ([{,;-"):
                return before
        own = [text for slot, text in texts.items() if slot.name != "stars"]
        if own and all(text == nothing for text in own):
            self.unknown.add(nothing)
            return nothing
        if pattern.lone_interval:
            cell = f"({next(iter(texts.values()))})"
        else:
            parts = pattern.parts
            cell = self.joined(texts[p] if isinstance(p, Slot) else p for p in parts)
        if any(nothing in t.split(self.between) for t in texts.values()):
            self.unknown.add(cell)
        return cell

    def joined(self, parts: Iterable[str]) -> str:
        """The numbers of a cell, and what the user wrote around them."""
        return "".join(self.between if p == ", " else p for p in parts)

    # ---- numbers

    def _keep(self, slot: Slot, have: Have, text: str, base: dict[str, Any]) -> None:
        method = have.methods.get(slot.name) or have.methods.get(slot.base)
        shown = have.measure if have.measure and slot.base == "estimate" else slot.base
        if slot.base != slot.name:
            pair = have.values.get(f"{slot.base} ci") or (None, None)
            for name, one in zip(("low", "high"), pair, strict=True):
                if slot.name.endswith((" ci", name)):
                    self._add(f"{shown} ci {name}", one, text, method, base, have)
            return
        self._add(shown, have.values.get(slot.name), text, method, base, have)

    def _add(
        self, name: str, value: Any, text: str, method: str | None,
        base: dict[str, Any], have: Have,
    ) -> None:  # fmt: skip
        number = isinstance(value, int | float | np.number)
        if name in have.parts:
            base = base | dict(zip(("count", "out_of"), have.parts[name], strict=True))
        self.numbers.append(
            base
            | {
                "statistic": name,
                "value": float(value) if number else None,
                "text": text,
                "method": method,
                "confidence": have.confidence if " ci " in name else None,
            }
        )

    def _own(
        self, pattern: Pattern, have: Have, context: Any, base: dict[str, Any],
        rows: Callable[[], Any] | None,
    ) -> str:  # fmt: skip
        assert pattern.call is not None
        x = rows() if rows else None
        if x is None:
            raise InputError(
                f".stats(): your function {pattern.text!r} needs a numeric column, "
                f"and {base['column']} is none."
            )
        value = pattern.call(x) if len(x) else None
        if value is None or isinstance(value, str):
            text = self.ours(value) if value else self.look.no_value
        elif not isinstance(value, int | float | np.number):
            raise InputError(
                f".stats(): your function {pattern.text!r} must give one number or a "
                f"text, not {value!r}."
            )
        else:
            slot = Slot("mean", ".0f" if isinstance(value, int | np.integer) else None)
            text = self._one(slot, float(value), have, base["column"], context)
        self._add(pattern.label(), value, text, "user-defined function", base, have)
        return text


def _word(name: str, confidence: float) -> str:
    """What our labels call this statistic, if a number belongs to its name."""
    if PERCENTILE.fullmatch(name):
        return shown(name)
    return ci(confidence) if " ci" in name else ""


def _before_percent(pattern: Pattern, texts: dict[Slot, str]) -> list[str]:
    """``n/N (%)`` with nobody is ``0/34``, with the end of the bracket cut off."""
    out = []
    for part in pattern.parts:
        if isinstance(part, Slot) and part.name == "percent":
            break
        out.append(texts[part] if isinstance(part, Slot) else part)
    return out


def _decimals_column(name: str, context: Any) -> int | None:
    """What the column says about these rows.

    A table without the column decides by its values.
    """
    data: Data = context.data
    if name not in data.names:
        return None
    found = data.floats(name, ".precision(data=)")[context.mask]
    found = found[~np.isnan(found)]
    wrong = found[(found < 0) | (found > 12) | (found % 1 != 0)]
    if len(wrong):
        raise InputError(
            f".precision(data={name!r}): the column holds {wrong[0]:g}. It must say "
            "how many decimals the values have, a whole number from 0 to 12."
        )
    return int(found.max()) if len(found) else None


def columns_for(
    groups: Iterable[Group],
    counts: Mapping[str, int],
    inner: Iterable[tuple[str, str]] | None = None,
) -> list[Column]:
    """The columns of the groups, or of several things in each group."""
    out = []
    for g in groups:
        if inner is None:
            out.append(Column(g.key, g.names[-1], g.names[:-1], counts[g.key], group=g))
            continue
        only = g.names == ("All",) and g.kind == "total"
        n = COUNT.replace("{n}", str(counts[g.key]))
        above = () if only else (*g.names[:-1], f"{g.names[-1]}\n{n}")
        out += [
            Column(f"{g.key} | {key}", label, above, None, group=g)
            for key, label in inner
        ]
    return out
