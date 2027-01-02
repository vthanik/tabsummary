"""The table while it is made: columns, rows, cells, and every raw number."""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import product
from typing import Any

import numpy as np

from . import _abbreviations, _print
from ._adjust import first_ten
from ._data import Mask, text_of
from ._errors import InputError
from ._groups import Group
from ._precision import PERCENT, Look, check_percent, default_places
from ._words import (
    CUMULATIVE,
    SHARE,
    WHOLE,
    Pattern,
    Slot,
    kind_of,
)

NOTHING = "nothing"
"""The kind of a row that only holds the place of a page or group without records."""
NAMES = "\0"
"""The place of the names in a note on several models."""
NUMBER_COLUMNS = (
    "kind", "row", "column", "level", "within", "group", "versus", "statistic", "value",
    "text", "count", "denominator", "method", "confidence",
)  # fmt: skip


BROUGHT_IN = "brought in"
"""The method of a number that was not calculated here."""
COUNT = "N = {n}"
"""The number of subjects in a heading."""
NO_VALUE = "NE"
"""Stands for a number that cannot be calculated."""
BETWEEN = ", "
"""Stands between two numbers."""
_NUMERIC = (int, float, tuple, np.number)
"""What is a number, or the two numbers of an interval."""


P_NAME = re.compile(r"p|p[ ._-]?val(ue)?", re.IGNORECASE)
"""How a column with p-values is called in somebody else's numbers."""


@dataclass
class Have:
    """What is known for one cell, before it is text."""

    values: dict[str, Any]
    """By name. An interval is a pair: ``"mean ci": (72.1, 78.3)``."""
    count: int | None = None
    denominator: int | None = None
    places: _print.Places = field(default_factory=lambda: _print.Places(0, 1, 0))
    methods: Mapping[str, str] = field(default_factory=dict)
    effect: str | None = None
    """What an effect is like: ``"share"``, ``"centre"`` or ``"ratio"``."""
    measure: str | None = None
    """The name of the effect: ``"risk ratio"``."""
    confidence: float | None = None
    parts: Mapping[str, tuple[float, float]] = field(default_factory=dict)
    """What another percent than ``"percent"`` is made of, and its count:
    ``"cumulative percent": (3266, 5057)``."""
    made: Mapping[str, tuple[float, float]] = field(default_factory=dict)
    """What a number that is no percent is made of: ``"rate": (12, 34.8)``."""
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
    """``"group"``, ``"effect"``, ``"p"``, or ``"whole"``, the number that is 100 %."""
    ref: Group | None = None
    """What an effect is compared with."""
    about: str = ""
    """Whose p-value it is: the key of a group that is compared with another one."""
    said: tuple[str, ...] = ()
    """The words of the step that made it, ``"difference (ci)"``."""
    whom: str = ""
    """The lines of its heading that name the two treatments."""
    path: tuple[str, ...] = ()
    """All headings from the top down, without N."""
    size: tuple[int, int] | None = None
    """N, and at which of these headings it stands."""


class Size(str):
    """N in a cell, "(N=53)". The report prints the number in the text of the user."""

    n: int


def size(n: int) -> Size:
    out = Size(f"(N={n})")
    out.n = n
    return out


@dataclass
class Row:
    label: str
    cells: dict[str, str] = field(default_factory=dict)
    indent: int = 0
    kind: str = "value"
    """``"heading"``, ``"value"``, ``"level"``, ``"outer"``, ``"any"``, ``"missing"``,
    ``"known"``, ``"effect"``, ``"p"``, ``"block"``, ``"nothing"``."""
    source: Any = None
    """What a comparison needs: see ``_compare.py``."""
    line: str = ""
    """Rows with the same text here have their numbers below each other. Counts leave it
    empty: they line up in the whole table. A mean and a range have their own."""
    said: str = ""
    """The name that the user wrote, if ``label`` adds the statistic to it."""
    old: str = ""
    """The name before ``.stat_labels()``."""
    variable: str = ""
    """The variable that it is about, for ``.row_labels("SEX")``."""
    why: dict[str, Callable[[], Any]] = field(default_factory=dict)
    """What stands behind a cell, for ``.explain()``."""
    numbers: dict[str, tuple[int, int]] = field(default_factory=dict)
    """Where the numbers of a cell stand in ``Board.numbers``."""
    at: dict[str, str] = field(default_factory=dict)
    """The variables of the data that the row stands for: ``{"VISIT": "Week 8"}``."""
    section: str = ""
    """The variable whose value this heading is."""
    who: Mask | None = None
    """With ``subgroups=``: the subjects of this subgroup, or all of this section."""
    gap: bool | None = None
    """Does an empty line stand above it? None: the report decides."""

    @property
    def names(self) -> set[str]:
        """All names by which ``rows=`` and ``.explain()`` find it."""
        return {self.label, self.said or self.label, self.old or self.label}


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
        both = (r.names for r in above)
        if f" > {path}".endswith(f" > {label}"):
            found.append((path, above[-1]))
        elif any(f" > {' > '.join(p)}".endswith(f" > {label}") for p in product(*both)):
            short.append((path, above[-1]))
    return found or short


def leads_to(name: str, chain: Sequence[Collection[str]], ends: int = 1) -> bool:
    """Is ``"Safety > Rash"`` the last of these names, with some of the others?

    ``chain``: the names of each heading from the page down to the row. ``ends``: this
    many of the last ones are names of the row itself.
    """
    for i, names in enumerate(chain):
        if name in names and i >= len(chain) - ends:
            return True
        rest = [name[len(x) + 3 :] for x in names if name.startswith(f"{x} > ")]
        if any(leads_to(one, chain[i + 1 :], ends) for one in rest):
            return True
    return False


def rows_called(
    pages: Sequence[tuple[Sequence[str], Board]], name: str, among: Callable[[Row], Any]
) -> list[tuple[str, Board, Row]]:
    """The rows of all pages that the user calls so, each with its whole name.

    ``pages``: the names of each page, the whole one first, and its table. A heading
    between two others can be left out, if no row has the name without a gap.
    """
    here = [
        (names, board, name[len(one) + 3 :])
        for names, board in pages
        for one in names
        if name == one or name.startswith(f"{one} > ")
    ]
    found = [
        (" > ".join((*names[:1], path)), board, row)
        for names, board, rest in here or [(*one, name) for one in pages]
        for path, row in _rows_of(board.rows, rest, among)
    ]
    return found or [
        (" > ".join((*names[:1], path)), board, above[-1])
        for names, board in pages
        for above, path in paths(board.rows)
        if among(above[-1])
        and leads_to(name, [names, *(r.names for r in above)])
    ]


def _rows_of(
    rows: Sequence[Row], name: str, among: Callable[[Row], Any]
) -> list[tuple[str, Row]]:
    own = rows_named(rows, name, among=[one for one in rows if among(one)])
    own = [one for one in own if one[0] == name] or own
    if own:
        return own
    # A heading that is no such row itself: the rows below it.
    heads = [one for _, one in rows_named(rows, name, among=rows)]
    return [
        (path, above[-1]) for above, path in paths(rows)
        if among(above[-1]) and any(one is head for one in above for head in heads)
    ]  # fmt: skip


class Board:
    """All questions fill one of these. All outputs read it."""

    def __init__(self, look: Look) -> None:
        self.look = look
        self.mark = "."
        """The decimal mark of our numbers."""
        self.columns: list[Column] = []
        self.rows: list[Row] = []
        self.numbers: list[dict[str, Any]] = []
        self.notes: list[str] = []
        self.of_models: dict[str, tuple[list[str], str]] = {}
        """The notes on the subjects of models: whose note it is, and its text."""
        self.short: dict[str, str] = {}
        """The abbreviations of this table, and what they mean."""
        self.unknown: set[str] = set()
        """Cells that hold a number which cannot be calculated."""
        self.stub = ""
        self.count_text = COUNT
        self.cell_text = ""
        """What stands in the cells, below the N: ``"n (%) [events]"``."""
        self.percent_of_n = ""
        """What N counts, if it is 100 % in a row: "subjects" or "records"."""

    def note(self, text: str) -> None:
        if text not in self.notes:
            self.notes.append(text)

    def note_subjects(self, name: str, one: str, several: str) -> None:
        """One note for all models with the same numbers, beside those of the others.

        ``one`` and ``several``: the note for one name and for more, with ``NAMES``.
        """
        names, old = self.of_models.get(one, ([], ""))
        names = [*dict.fromkeys([*names, *filter(None, [name])])]
        new = (several if len(names) > 1 else one).replace(
            NAMES, f" ({first_ten(names)})" if names else ""
        )
        texts = [text for _, text in self.of_models.values()]
        self.of_models[one] = names, new
        if old:
            self.notes[self.notes.index(old)] = new
        elif texts:
            self.notes.insert(1 + max(map(self.notes.index, texts)), new)
        else:
            self.note(new)

    @property
    def all_notes(self) -> list[str]:
        """The notes, and last the abbreviations."""
        return [*self.notes, *filter(None, [_abbreviations.line(self.short)])]

    def note_no_value(self) -> None:
        """What ``NE`` means, if a printed cell is it, or holds it as a word."""
        printed = {text for row in self.rows for text in row.cells.values()}
        word = re.compile(rf"(?<![^\s(,\[]){NO_VALUE}(?![^\s),;\]])")
        if any(word.search(text) for text in printed & self.unknown):
            self.short[NO_VALUE] = "not estimable"

    def write(
        self,
        pattern: Pattern,
        have: Have,
        *,
        kind: str,
        column: str | None = None,
        level: str | None = None,
        within: str = "",
        group: str = "",
        versus: str | None = None,
        rows: Callable[[], Any] | None = None,
    ) -> str:
        """Make the text of a cell, and keep its numbers."""
        base = {
            "kind": kind, "column": column, "level": level, "within": within,
            "group": group, "versus": versus, "count": have.count,
            "denominator": have.denominator,
        }  # fmt: skip
        if pattern.call is not None:
            return self._own(pattern, have, base, rows)
        if pattern.given:
            return self._given(pattern, have, base)
        texts: dict[Slot, str] = {}
        for slot in pattern.slots:
            text = self._text(slot, have)
            texts[slot] = text
            self._keep(slot, have, text, base)
        return self._fill(pattern, texts, have)

    # ---- text

    def _with_mark(self, number: str) -> str:
        return number if self.mark == "." else _print.with_comma(number)

    def _between(self, values: Iterable[Any]) -> str:
        """What parts two numbers: 1,5; 2,5 and not 1,5, 2,5. Dates keep their comma."""
        numbers = all(v is None or isinstance(v, _NUMERIC) for v in values)
        return "; " if numbers and self.mark == "," else BETWEEN

    def _joined(self, pattern: Pattern, texts: Mapping[Slot, str], have: Have) -> str:
        """The cell: its numbers, and the words of the user between them."""
        between = self._between(have.values.get(one.name) for one in pattern.slots)
        return "".join(
            texts[one] if isinstance(one, Slot) else between if one == BETWEEN else one
            for one in pattern.parts
        )

    def _text(self, slot: Slot, have: Have) -> str:
        value = have.values.get(slot.name)
        if slot.name.endswith((" ci low", " ci high")):
            pair = have.values.get(f"{slot.base} ci")
            value = None if pair is None else pair[slot.name.endswith("high")]
        if isinstance(value, tuple):
            both = [
                self._one(slot, v, have) + have.marks.get(f"{slot.name} {end}", "")
                for v, end in zip(value, ("min", "max"), strict=True)
            ]
            if all(b == NO_VALUE for b in both):
                return NO_VALUE
            return self._between(value).join(both)
        text = self._one(slot, value, have)
        return text + have.marks.get(slot.name, "")

    def _one(self, slot: Slot, value: Any, have: Have) -> str:
        if value is None or (isinstance(value, float) and math.isnan(value)):
            return NO_VALUE
        if isinstance(value, str):
            return value
        if not isinstance(value, int | float | np.number):
            return text_of(value)  # a date
        return self._with_mark(self._number(slot, value, have))

    def _number(self, slot: Slot, value: Any, have: Have) -> str:
        """A number with a decimal point."""
        kind = kind_of(slot.name)
        if kind == WHOLE:
            return _print.rounded(float(value), 0)
        if math.isinf(value):
            return "∞" if value > 0 else "-∞"
        own = have.places
        said = self.look.precision(slot, have.effect, have.measure)
        if short := said == SHARE:
            said = PERCENT
        if SHARE not in (kind, have.effect) and kind != "cv":
            check_percent(slot.name, said)
        if kind == "p":
            return _print.p_value(float(value), said)
        part, whole = have.parts.get(slot.name, (None, None))
        if slot.name == "percent":
            part, whole = have.count, have.denominator
        if part is not None and whole and 0 <= part <= whole:
            return _print.percent(part, whole, said, own, short=short)
        decimals = default_places(said, own)

        def text(number: float) -> str:
            if decimals is not None:
                return _print.rounded(number, decimals)
            return _print.number(number, said, own)

        ratio = have.effect == "ratio" and slot.base in (have.measure, "estimate")
        ratio = ratio and "difference" not in (have.measure or "")
        if ratio and value >= 1000:  # as PROC LOGISTIC: >999.999
            most = text(1000.0).partition(".")[2]
            return f">999.{most.replace('0', '9')}" if most else ">999"
        return text(float(value))

    def _fill(self, pattern: Pattern, texts: dict[Slot, str], have: Have) -> str:
        if have.values.get("missing") == 0 and (
            {*pattern.names} == {"missing", "missing percent"}
        ):
            return "0"  # as a count with its percentage
        if (
            have.count == 0
            and have.values.get("percent") != "-"  # nobody at all: 0/0 (-)
            and "percent" in pattern.names
            and not any(s.name.startswith("percent ci") for s in pattern.slots)
            and not pattern.has((*CUMULATIVE, "rate"))
        ):
            if "N" not in pattern.names:
                return "0"
            before = "".join(_before_percent(pattern, texts))
            if before := before.rstrip(" ([{,;-"):
                return before
        if texts and all(text == NO_VALUE for text in texts.values()):
            self.unknown.add(NO_VALUE)
            return NO_VALUE
        if pattern.lone_interval:
            cell = f"({next(iter(texts.values()))})"
        else:
            cell = self._joined(pattern, texts, have)
        if any(NO_VALUE in re.split("[,;] ", t) for t in texts.values()):
            self.unknown.add(cell)
        return cell

    # ---- numbers

    def _keep(self, slot: Slot, have: Have, text: str, base: dict[str, Any]) -> None:
        if self.look.chosen(slot, have.effect, have.measure)[1]:
            base = base | {"own_decimals": True}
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
        made = have.parts.get(name) or have.made.get(name.partition(" ci")[0])
        if made is not None:
            base = base | dict(zip(("count", "denominator"), made, strict=True))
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

    def _given(self, pattern: Pattern, have: Have, base: dict[str, Any]) -> str:
        """Print numbers that somebody else calculated. Only their decimals change."""
        texts: dict[Slot, str] = {}
        for slot in pattern.slots:
            value = have.values[slot.name]
            if not isinstance(value, int | float) or isinstance(value, bool):
                text = NO_VALUE if value is None else text_of(value)
            elif math.isinf(value):
                text = "∞" if value > 0 else "-∞"
            elif P_NAME.fullmatch(slot.name):
                text = _print.p_value(float(value), slot.precision or ".3f")
                text = self._with_mark(text)
            else:
                exact = slot.precision or ".0f"
                text = _print.number(float(value), exact, have.places)
                text = self._with_mark(text)
            texts[slot] = text
            own = {"own_decimals": slot.precision is not None}
            self._add(slot.name, value, text, BROUGHT_IN, base | own, have)
        if all(text == NO_VALUE for text in texts.values()):
            self.unknown.add(NO_VALUE)
            return NO_VALUE
        cell = self._joined(pattern, texts, have)
        if NO_VALUE in texts.values():
            self.unknown.add(cell)
        return cell

    def _own(
        self, pattern: Pattern, have: Have, base: dict[str, Any],
        rows: Callable[[], Any] | None,
    ) -> str:  # fmt: skip
        assert pattern.call is not None
        x = rows() if rows else None
        if x is None:
            raise InputError(
                f"stats=: your function {pattern.text!r} needs a numeric variable, "
                f"and {base['column']} is none."
            )
        try:
            value = pattern.call(x) if len(x) else None
        except Exception as error:
            raise InputError(
                f"stats=: your function {pattern.text!r} stopped: {error}. It gets the "
                "values of one cell, without the missing ones."
            ) from error
        if value is None or isinstance(value, str):
            text = value or NO_VALUE
        elif not isinstance(value, int | float | np.number):
            raise InputError(
                f"stats=: your function {pattern.text!r} must give one number or a "
                f"text, not {value!r}."
            )
        else:
            slot = Slot("mean", ".0f" if isinstance(value, int | np.integer) else None)
            text = self._one(slot, float(value), have)
        self._add(pattern.label(), value, text, "user-defined function", base, have)
        return text


def _before_percent(pattern: Pattern, texts: dict[Slot, str]) -> list[str]:
    """``n/N (%)`` with nobody is ``0/34``, with the end of the bracket cut off."""
    out = []
    for part in pattern.parts:
        if isinstance(part, Slot) and part.name == "percent":
            break
        out.append(texts[part] if isinstance(part, Slot) else part)
    return out
