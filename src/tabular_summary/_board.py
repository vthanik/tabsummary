"""The table while it is made: columns, rows, cells, and every raw number."""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from . import _print
from ._data import Data, Mask, same_value, text_of
from ._errors import InputError
from ._groups import Group
from ._steps import Look, check_percent, default_places
from ._words import BOTH_WAYS, CUMULATIVE, SHARE, WHOLE, Pattern, Slot, ci, kind_of

NUMBER_COLUMNS = (
    "table", "column", "level", "within", "group", "versus", "statistic", "value",
    "text", "count", "out_of", "method", "confidence",
)  # fmt: skip


COUNT = "N = {n}"
"""The number of subjects in a heading. In ``.texts()`` the user writes it like this."""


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
    """``"group"``, ``"effect"`` or ``"p"``."""
    ref: Group | None = None
    """What an effect is compared with."""
    align: str = ""
    """``"left"`` for text. Numbers line up below each other in the rows with the same
    ``Row.line``, or with ``"all rows"`` in the whole table."""
    finished: bool = False
    """A group of finished numbers: only its name is known, not who is in it."""


@dataclass
class Row:
    label: str
    cells: dict[str, str] = field(default_factory=dict)
    indent: int = 0
    kind: str = "value"
    """``"heading"``, ``"value"``, ``"level"``, ``"outer"``, ``"any"``, ``"missing"``,
    ``"effect"``, ``"p"``."""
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


class Board:
    """All questions fill one of these. All outputs read it."""

    def __init__(self, look: Look, confidence: float = 0.95) -> None:
        self.look, self.confidence = look, confidence
        self.columns: list[Column] = []
        self.rows: list[Row] = []
        self.numbers: list[dict[str, Any]] = []
        self.notes: list[str] = []
        self.unknown: set[str] = set()
        """Cells that hold a number which cannot be calculated."""
        self.stub = ""
        self.count_text = COUNT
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
        """What `tabular_report` sets for the page, if the table is a wide one."""
        self.heading: tuple[str, ...] = ()
        """The names of the block that is written now."""

    def count_of(self, column: Column) -> str:
        """The N below a heading, or an empty text."""
        said = column.count is not None
        return self.count_text.replace("{n}", str(column.count)) if said else ""

    def note(self, text: str) -> None:
        if text not in self.notes:
            self.notes.append(text)

    def unfold(self) -> None:
        """Give each visit a heading of its own, and its row the name of the statistic.

        Needed as soon as a second row stands below a visit.
        """
        rows: list[Row] = []
        for row in self.rows:
            if row.kind == "outer" and row.said:
                row.label, row.said = row.said, ""
            if row.statistic:
                rows.append(Row(row.label, {}, row.indent, "heading", row.block))
                row.label, row.statistic = row.statistic, ""
                row.indent += 1
            rows.append(row)
        self.rows = rows
        if self.plain_stub is not None:
            self.stub, self.plain_stub = self.plain_stub, None
            visit = self.heads[-1].rpartition("\n")[2]
            self.heads = [*self.heads[:-1], visit, self.stub.partition("\n")[0]]

    def block_heading(self, labels: tuple[str, ...], block: str) -> None:
        """The names of a block, without those that stand above it already."""
        for i, label in enumerate(labels):
            if self.heading[: i + 1] != labels[: i + 1]:
                self.rows.append(Row(label, indent=i, kind="outer", block=block))
        self.heading = labels

    def note_no_value(self, cells: Iterable[str]) -> None:
        """What ``NE`` means, if one of these cells is it, or holds it as a word."""
        sign = self.look.no_value
        if not sign:
            return
        word = re.compile(rf"(?<![^\s(,\[]){re.escape(sign)}(?![^\s),;\]])")
        if any(word.search(text) for text in cells):
            self.note(f"{sign}: cannot be estimated.")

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
        if any(slot.base == "percent" != slot.name for slot in pattern.slots):
            self._choose_interval(have)
        texts: dict[Slot, str] = {}
        for slot in pattern.slots:
            text = self._text(slot, have, column, context)
            texts[slot] = text
            self._keep(slot, have, text, base)
        return self._fill(pattern, texts, have)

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
        self.note(f"{ci(confidence)} of a percent: {name}.")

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
            return ", ".join(both) + have.marks.get(slot.name, "")
        text = self._one(slot, value, have, column, context)
        return text + have.marks.get(slot.name, "")

    def _one(
        self, slot: Slot, value: Any, have: Have, column: str | None, context: Any
    ) -> str:
        if value is None or (isinstance(value, float) and math.isnan(value)):
            return self.look.no_value
        if isinstance(value, str):
            return value
        kind = kind_of(slot.name)
        if not isinstance(value, int | float | np.number):
            return text_of(value)  # a date
        if kind == WHOLE:
            return _print.rounded(float(value), 0)
        if math.isinf(value):
            return "∞" if value > 0 else "-∞"
        own = self._places(have, column, context)
        said = self.look.precision(slot, column, context, have.effect, have.measure)
        if SHARE not in (kind, have.effect) and kind != "cv":
            check_percent(slot.name, said)
        if kind == "p":
            return _print.p_value(float(value), said)
        part, whole = have.parts.get(slot.name, (None, None))
        if slot.name == "percent":
            part, whole = have.count, have.out_of
        if part is not None and whole and 0 <= part <= whole:
            return _print.percent(part, whole, said, own)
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
        if (
            have.count == 0
            and {"percent", "percent of sum", *BOTH_WAYS} & {*pattern.names}
            and not any(s.name.startswith("percent ci") for s in pattern.slots)
            and not pattern.has(CUMULATIVE)
        ):
            if self.look.zero is not None:
                return self.look.zero
            if "N" not in pattern.names:
                return "0"
            if before := _before_percent(pattern, texts):
                return before
        if texts and all(t == nothing for t in texts.values()):
            self.unknown.add(nothing)
            return nothing
        if pattern.lone_interval:
            cell = f"({next(iter(texts.values()))})"
        else:
            parts = pattern.parts
            cell = "".join(p if isinstance(p, str) else texts[p] for p in parts)
        if any(nothing in t.split(", ") for t in texts.values()):
            self.unknown.add(cell)
        return cell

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
                f".stats(): your function {pattern.text!r} needs a column of numbers, "
                f"and {base['column']} is none."
            )
        value = pattern.call(x) if len(x) else None
        if value is None or isinstance(value, str):
            text = value or self.look.no_value
        elif not isinstance(value, int | float | np.number):
            raise InputError(
                f".stats(): your function {pattern.text!r} must give one number or a "
                f"text, not {value!r}."
            )
        else:
            slot = Slot("mean")
            text = self._one(slot, float(value), have, base["column"], context)
        self._add(pattern.label(), value, text, "own function", base, have)
        return text


def _before_percent(pattern: Pattern, texts: dict[Slot, str]) -> str:
    """``n/N (%)`` with nobody is ``0/34``."""
    out = ""
    for part in pattern.parts:
        if isinstance(part, Slot):
            if part.name == "percent":
                break
            out += texts[part]
        else:
            out += part
    return out.rstrip(" ([{,;-")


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
