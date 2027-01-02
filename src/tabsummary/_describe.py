"""``ts.describe``: get to know a data frame, one variable, or a variable by group."""

from __future__ import annotations

import datetime as dt
import math
import os
import re
import sys
import textwrap
import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from html import escape
from itertools import zip_longest
from typing import Any, Self

import narwhals.stable.v2 as nw
import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from . import _print
from ._ask import names_people
from ._data import Data, native_frame, text_of
from ._date_texts import COMPLETE, FORMS, INCOMPLETE, TIME, WRONG, Form, forms_of
from ._errors import InputError, need_dictionary
from ._groups import _order, natural

FEW = 10
"""Up to so many different values are all shown."""
TOP, MOST = 5, 50
"""Of more values: the most frequent, in the overview and for a variable by name."""
WIDE, NARROW = 100, 22
"""Letters in a line of the console, and in the names at the left."""
BLOCKS = "▁▂▃▄▅▆▇█"
NO_VALUE = {"na", "n/a", "#n/a", "null", "nan", "."}
CODES = (99, 999, 9999, 99999, -9, -99, -999, -9999)
"""Numbers that often stand for "no value"."""
GONE = "(missing)"
PERCENT = "Percent: of non-missing values. Missing: of all rows."


def describe(
    data: IntoDataFrame, *variables: str | Sequence[str],
    by: str | Sequence[str] = (), labels: Mapping[str, str] | None = None,
) -> Description:  # fmt: skip
    """Get to know a data frame: every variable, one variable in full, or by group.

    Every row counts, even if a subject has several. For a table for a report, use
    `ts.table`.

    Args:
        data: Data frame to describe, of pandas or Polars.
        *variables: Names of variables to show in full, for example ``"race"`` or
            ``"race", "age"``. Text shows its values, at most 50, with count, percent
            and cumulative percent; a number shows all its statistics; a date shows its
            months or years. Default: all variables, a few lines each.
        by: Variable that defines groups, for example ``by="sex"``, or a list of
            variables. Rows without a group are the group "(missing)".
        labels: Texts for your variables, ``{"age": "Age (years)"}``. Each stands below
            the name of its variable.

    Returns:
        A `Description`, which prints itself. ``.frame`` has the statistics as a data
        frame, ``.counts`` has the count of every value, and ``.save("overview.xlsx")``
        writes a table for Excel, Word, PDF or RTF.

    Raises:
        InputError: A variable does not exist, or a variable of ``by`` holds lists.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"age": [61, 70, None], "sex": ["F", "M", "F"]})
        >>> ts.describe(people).frame[["column", "n", "missing"]]
          column  n  missing
        0    age  2        1
        1    sex  3        0
        >>> ts.describe(people, "sex").counts[["value", "n", "cumulative_percent"]]
          value  n  cumulative_percent
        0     F  2           66.666667
        1     M  1          100.000000
    """
    if nw.dependencies.is_pandas_dataframe(data):
        data = data.copy(deep=False)  # a column that is replaced later does not count
    need_dictionary(labels, "labels=", '{"age": "Age (years)"}')
    table = data if isinstance(data, Data) else Data(data, labels)
    said: list[Any] = []
    for one in variables:
        said += one if isinstance(one, list | tuple) else [one]
    names = [table.need(n, "ts.describe()") for n in said]
    own: Any = by if isinstance(by, list | tuple) else [] if by is None else [by]
    groups = [table.need(n, "by=") for n in own]
    return Description(table, [*dict.fromkeys(names)], [*dict.fromkeys(groups)])


# ---- one column


def _numbers_the_rows(data: Data, name: str) -> bool:
    """Is it the number of a patient, and not a measurement?

    Every row has another whole number, and the name says it, or they are 1, 2, 3 or
    101, 102, 103 and so on. From 2 to 100 they can be ages.
    """
    values = data.codes(name)[1]
    if not data.is_number(name) or not len(values) == data.count > 2:
        return False
    if any(v != v // 1 for v in values):
        return False
    if names_people(name):
        return True
    low = min(values)
    return (
        len(values) >= 10
        and max(values) - low == len(values) - 1
        and not 1 < low <= 100
    )


class Column:
    """One variable of the data: its kind, its different values and what is odd."""

    def __init__(self, data: Data, name: str) -> None:
        self.data, self.name = data, name
        try:
            self.raw, self.own = data.codes(name)
        except InputError:  # lists: only filled or empty
            here = [v is not None for v in data.values(name)]
            self.raw, self.own = np.where(here, 0, -1), []
            self.kind = "list" if any(here) else "empty"
        else:
            self.kind = self._kind()
        self.codes, self.values = self.raw, self.own
        if self.kind != "number":
            texts = [_text(v) for v in self.own]
            spots = {t: i for i, t in enumerate(dict.fromkeys(texts))}
            if len(spots) < len(texts):  # "F " is F
                turn = np.array([*(spots[t] for t in texts), -1])
                self.codes = turn[self.raw]
                first = dict(zip(texts[::-1], self.own[::-1], strict=True))
                self.values = [first[t] for t in spots]
        self.ident = self.kind == "number" and _numbers_the_rows(data, name)

    @cached_property
    def texts(self) -> list[str]:
        return [_text(v) for v in self.values]

    def _kind(self) -> str:
        if self.own and self.data.frame[self.name].dtype.is_numeric():
            return "number"
        words = {_word(v) for v in self.own}
        if len(words) != 1:
            return "mixed" if words else "empty"
        (word,) = words
        if word == "text":
            if self.forms is not None:
                return "date"
            if all(TIME.fullmatch(v.strip()) for v in self.own):
                return "time"
        category = self.data.is_category(self.name)
        return "category" if category and word in ("text", "other") else (
            "text" if word == "other" else word
        )  # fmt: skip

    @cached_property
    def forms(self) -> list[Form] | None:
        """What each text says, if the variable holds dates as text."""
        if not self.own or not all(isinstance(v, str) for v in self.own):
            return None
        return forms_of(self.own, self.often(self.raw, len(self.own)).tolist())

    @cached_property
    def form(self) -> dict[str, Form]:
        """The form of each text, without spaces around it."""
        return dict(zip(map(_text, self.own), self.forms or [], strict=True))

    @staticmethod
    def often(codes: Any, count: int) -> Any:
        return np.bincount(codes[codes >= 0], minlength=count)

    @cached_property
    def total(self) -> Any:
        """How often each value occurs in all rows."""
        return self.often(self.codes, len(self.values))

    @cached_property
    def type(self) -> str:
        """The kind as it is printed."""
        held = self.data.frame[self.name]
        if held.dtype == nw.Duration or (
            held.dtype == nw.Object
            and any(isinstance(v, dt.timedelta) for v in held.drop_nulls().head(1))
        ):
            return "number, in days"
        texts = self.own and all(isinstance(v, str) for v in self.own)
        if self.kind in ("date", "time") and texts:
            return f"{self.kind}, as text"
        if self.kind == "text" and texts and all(map(_NUMBER.fullmatch, self.texts)):
            return "text, all numbers"
        return self.kind

    @property
    def measured(self) -> bool:
        return self.kind == "number" and not self.ident

    @cached_property
    def few(self) -> bool:
        """Whole numbers that repeat, such as a rating, are also counted."""
        return self.measured and len(self.values) <= FEW and (
            len(self.values) < int((self.codes >= 0).sum())
            and all(math.isfinite(v) and v == v // 1 for v in self.values)
        )  # fmt: skip

    @cached_property
    def unlike(self) -> bool:
        """Has every row another value? Then a count says nothing."""
        here = int((self.codes >= 0).sum())
        many = self.kind in ("text", "category") and here > FEW
        return self.ident or (many and len(self.values) == here)

    @cached_property
    def floats(self) -> Any:
        return np.array([_float(v) for v in self.values], np.float64)

    @cached_property
    def rank(self) -> Any:
        """The place of each value in the order of the variable."""
        count = len(self.values)
        if self.kind == "number":
            if np.nanmax(np.abs(self.floats), initial=0) < 2**53:
                order = np.argsort(self.floats, kind="stable")
            else:  # a float does not hold these
                order = np.array(sorted(range(count), key=self.values.__getitem__))
        elif self.ordered:
            spots = {t: i for i, t in enumerate(self.texts)}
            known = [_text(v) for v in _order(self.data, self.name, self.own)]
            order = np.array([spots[t] for t in dict.fromkeys(known) if t in spots])
        elif count <= 10_000:
            order = np.array(sorted(range(count), key=lambda i: natural(self.texts[i])))
        else:
            order = np.argsort(np.array(self.texts, object), kind="stable")
        out = np.empty(count, np.int64)
        out[order.astype(np.int64)] = np.arange(count)
        return out

    @cached_property
    def ordered(self) -> bool:
        """Has the variable an order of its own? Else the most frequent comes first."""
        if self.kind in ("number", "date", "time"):
            return True
        return self.kind == "category" and self.data.declared(self.name) is not None

    @cached_property
    def moments(self) -> list[tuple[Any, Any] | None]:
        """The first and the last moment that each date can mean."""
        if self.kind == "time":
            clocks = [t.removeprefix("T") for t in self.texts]
            return [(c, c) for c in clocks]
        if isinstance(self.own[0], str):
            forms = [self.form[t] for t in self.texts]
            return [(f.first, f.last) if f.first else None for f in forms]
        return [(_moment(v), _moment(v)) for v in self.values]

    @cached_property
    def long(self) -> bool:
        """Are the numbers too long to be shown as they are?"""
        x = self.floats[np.isfinite(self.floats)][:10_000]
        return _print.places(x).data > 3

    @cached_property
    def blank(self) -> int:
        """Cells with an empty text."""
        if self.kind not in ("text", "category", "date", "time", "mixed", "empty"):
            return 0
        held = self.data.frame[self.name]
        if held.dtype.is_numeric():
            return 0
        return int((self.raw < 0).sum()) - int(held.is_null().sum())

    # ---- what is odd

    def findings(self, by_group: bool) -> list[str]:
        """Facts that need a look. None of them says that something is wrong."""
        often = self.often(self.raw, len(self.own))
        if self.kind == "number":
            if self.ident:
                return []
            # Groups can differ: all rows together say nothing about the mean of each.
            return self._code(often) + ([] if by_group else self._summary(often))
        if self.forms is not None and self.kind == "date":
            bad = [i for i, f in enumerate(self.forms) if f.state == WRONG]
            return _rows_that(bad, self.own, often, "not a valid date")
        texts = [i for i, v in enumerate(self.own) if isinstance(v, str)]
        if self.kind not in ("text", "category", "mixed") or not texts:
            return []
        out: list[str] = []
        ways: dict[str, list[int]] = {}
        for i in texts:
            ways.setdefault(" ".join(self.own[i].split()).casefold(), []).append(i)
        twice = [own for own in ways.values() if len(own) > 1]
        twice.sort(key=lambda own: -sum(often[i] for i in own))
        if twice:
            said = "; ".join(_listed(own, self.own, often) for own in twice[:3])
            more = f"; and {len(twice) - 3} more" if len(twice) > 3 else ""
            out.append(f"one word in several ways: {said}{more}")
        no = [i for i in texts if self.own[i].strip().casefold() in NO_VALUE]
        others = [
            i
            for i in texts
            if i not in no and not _ANY_NUMBER.fullmatch(self.own[i].strip())
        ]
        rows = int(often.sum()) - int(often[no].sum())
        if others and 10 * int(often[others].sum()) <= rows:
            out += _rows_that(others, self.own, often, "not a number")
        if no:
            count = int(often[no].sum())
            own = _listed(no, self.own, often)
            say = "says" if count == 1 else "say"
            out.append(f'{_many(count, "row")} {say} "no value" as text: {own}')
        return out

    def _code(self, often: Any) -> list[str]:
        """A repeated 99, 999 or -9 far outside of all other values."""
        found = self._codes
        if not found:
            return []
        x = self.floats
        said = ", ".join(f"{_many(often[i], 'row')} have {c}" for c, i in found.items())
        others = x[~np.isin(x, [*found]) & np.isfinite(x)]
        ends = f"{self.write(others.min())} to {self.write(others.max())}"
        return [f"{said}, all others are {ends}"]

    @cached_property
    def _codes(self) -> dict[int, int]:
        """Each such number, and its place among the values."""
        x = self.floats
        rest = x[~np.isin(x, CODES) & np.isfinite(x)]
        if len(rest) < 2:
            return {}
        low, high = float(rest.min()), float(rest.max())
        found = {}
        for code in CODES:
            hit = np.flatnonzero(x == code)
            far = max(low - code, code - high) > high - low
            apart = code < 0 <= low or abs(code) > 2 * max(abs(low), abs(high))
            if len(hit) and self.total[hit[0]] > 1 and far and apart:
                found[code] = int(hit[0])
        return found

    def _summary(self, often: Any) -> list[str]:
        """Why mean (SD) may not describe the numbers, in one sentence."""
        from ._fair_mean import LEAST, Numbers

        use = np.isfinite(self.floats)
        use[[*self._codes.values()]] = False
        known = np.argsort(self.rank)
        known = known[use[known]]
        if often[known].sum() < LEAST:
            return []
        with np.errstate(all="ignore"):  # a sum above 1.8e308
            found = Numbers(self.floats[known], often[known])
            own = known[found.far]
            many = len(known) > FEW  # else each value is shown with its count
            peaks = many and found.peaks
            tail = many and not peaks and found.skewed
        count = int(often[own].sum())
        said = _many(count, "far outlier")
        if peaks:
            also = f", and {said}" if count else ""
            return [f"more than one peak{also}: one mean or median hides this. "
                    "Look at the histogram and at groups (by=)"]  # fmt: skip
        if tail:
            also = f", with {said} ({self._reach(own, found.median)})" if count else ""
            return [f"skewed{also}: median (Q1, Q3) describes it better than mean (SD)"]
        if not count:
            return []
        own = own[np.argsort(-np.abs(self.floats[own] - found.median), kind="stable")]
        texts = [_as_it_is(self.values[i]) for i in own]
        shown = _listed([*range(len(own))], texts, often[own])
        right = "it is" if count == 1 else "they are"
        return [f"{said}: {shown}. Check if {right} right"]

    def _reach(self, own: Any, middle: float) -> str:
        """``up to 154``: how far the outliers go."""
        low, high = (self.write(self.values[i]) for i in (own[0], own[-1]))
        if low == high:
            return low
        if self.floats[own[0]] > middle:
            return f"up to {high}"
        return f"down to {low}" if self.floats[own[-1]] < middle else f"{low} to {high}"

    # ---- numbers as text

    def write(self, value: Any, digits: int = 3) -> str:
        """As in the data if it is short, else with three digits.

        Only numbers from 1e21 and below 1e-9 have an exponent.
        """
        if value is None or value != value:
            return "-"
        if isinstance(value, int):
            return _commas(str(value))
        size = abs(value)
        if 1e15 <= size < 1e21 and value == value // 1:
            return f"{int(value):,}"
        if size >= 1e15 or 0 < size < 1e-9:
            return f"{value:.{digits - 1}e}"
        own = _print._decimals(value)
        if self.long or own > 4:
            own = max(0, digits - 1 - math.floor(math.log10(size))) if value else 0
        text = _print.rounded(value, own)
        while own < 9 and value % 1 and not float(text) % 1:  # 0.99996 is not 1
            own += 1
            text = _print.rounded(value, own)
        return _commas(text)

    def writes(self, values: Sequence[Any]) -> list[str]:
        """With more digits until different values look different."""
        out: list[str] = []
        for digits in range(3, 16):
            out = [self.write(v, digits) for v in values]
            if len({*out}) >= len({*values}):
                break
        return out


_NUMBER = re.compile(r"-?(0|[1-9]\d*)(\.\d+)?")
"""Text that is only a number. 02139 is not: it lost its zero as a number."""
_ANY_NUMBER = re.compile(r"[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?")


def _float(value: Any) -> float:
    try:
        return float(value)
    except OverflowError:  # a whole number with more than 308 digits
        return math.inf if value > 0 else -math.inf


def _word(value: Any) -> str:
    """The kind of one value."""
    if isinstance(value, bool):
        return "true/false"
    if isinstance(value, int | float):
        return "number"
    if isinstance(value, str):
        return "text"
    if isinstance(value, dt.date):
        return "date"
    return "time" if isinstance(value, dt.time) else "other"


def _text(value: Any) -> str:
    return str(value) if isinstance(value, bool) else text_of(value)


def _moment(value: Any) -> dt.datetime:
    if isinstance(value, dt.datetime):
        return value.replace(tzinfo=None)
    return dt.datetime.combine(value, dt.time())


def _as_it_is(value: Any) -> str:
    """A number of the data, not rounded: 0.3, not 0.30000000000000004."""
    return _commas(str(value) if isinstance(value, int) else f"{value:.15g}")


def _commas(text: str) -> str:
    """``4,393,476``, but 2019 and 1e+17 stay as they are."""
    whole, dot, rest = text.partition(".")
    if len(whole.lstrip("-")) <= 4 or "e" in text:
        return text
    return f"{int(whole):,}{dot}{rest}"


def _many(count: Any, word: str) -> str:
    return f"{count:,} {word}{'' if count == 1 else 's'}"


def _rows_that(own: list[int], values: Any, often: Any, what: str) -> list[str]:
    count = int(often[own].sum())
    verb = "is" if count == 1 else "are"
    said = _listed(own, values, often)
    return [f"{_many(count, 'row')} {verb} {what}: {said}"] if own else []


def _listed(own: list[int], values: Any, often: Any) -> str:
    """``Male (8), "MALE " (1)``, the most frequent first."""
    own = sorted(own, key=lambda i: -often[i])
    said = [
        f"{_short(v) if v == ' '.join(v.split()) else chr(34) + _one_line(v) + chr(34)}"
        f" ({often[i]:,})"
        for i, v in ((i, values[i]) for i in own[:TOP])
    ]
    return ", ".join([*said, *[f"and {len(own) - TOP:,} more"] * (len(own) > TOP)])


def _one_line(text: str) -> str:
    return text.replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")


def _short(text: str, most: int = 30) -> str:
    text = _one_line(text)
    return text if len(text) <= most else text[: most - 1].rstrip() + "…"


# ---- one column in one group


class Part:
    """The values of a variable in one group of rows."""

    def __init__(self, column: Column, rows: Any) -> None:
        self.column = column
        self.own = slice(None) if rows is None else rows
        self.codes = column.codes[self.own]
        self.rows = len(self.codes)
        known = self.codes[self.codes >= 0]
        self.n = len(known)
        if len(column.values) <= self.n or rows is None:
            often = column.often(known, len(column.values))
            self.here = np.flatnonzero(often)
            self.often = often[self.here]
        else:
            self.here, self.often = np.unique(known, return_counts=True)

    @property
    def missing(self) -> int:
        return self.rows - self.n

    @cached_property
    def sorted(self) -> tuple[Any, Any]:
        """The values with their counts, in the order of the lines.

        The order comes from all rows, so it is the same in every group.
        """
        rank = self.column.rank[self.here]
        by = (rank,) if self.column.ordered else (rank, -self.column.total[self.here])
        order = np.lexsort(by)
        return self.here[order], self.often[order]

    @cached_property
    def x(self) -> Any:
        """The numbers that can be calculated with, from low to high."""
        x = np.repeat(self.column.floats[self.here], self.often)
        return np.sort(x[np.isfinite(x)])

    def ends(self, count: int) -> tuple[list[Any], list[Any]]:
        """The lowest and the highest values, each once."""
        own = [i for i in self.sorted[0] if math.isfinite(self.column.floats[i])]
        values = [self.column.values[i] for i in own[:count] + own[-count:][::-1]]
        return values[: len(own[:count])], values[len(own[:count]) :]

    @cached_property
    def numbers(self) -> dict[str, Any]:
        """Every statistic, not rounded: the row of ``.frame``."""
        from .stat.numbers import calculate

        out: dict[str, Any] = dict.fromkeys(SCHEMA)
        kind = self.column.kind
        out |= {"type": kind, "rows": self.rows, "n": self.n, "missing": self.missing}
        if self.rows:
            out["missing_percent"] = 100 * self.missing / self.rows
        if kind != "list":
            out["distinct"] = len(self.here)
        if self.column.measured:
            out["infinite"] = self.n - len(self.x)
            if len(self.x):
                with np.errstate(all="ignore"):  # a sum above 1.8e308
                    found = calculate(self.x, STATISTICS)
                out |= {k: None if v != v else v for k, v in found.items()}
                (low,), (high,) = self.ends(1)
                out |= {"min": low, "max": high}
        elif kind in ("date", "time") and self.n:
            out |= self._days()
        return out

    def _days(self) -> dict[str, Any]:
        """The first and the last date. An incomplete one only if that is certain."""
        column = self.column
        out: dict[str, Any] = {}
        own = [(column.moments[i], column.texts[i]) for i in self.here]
        known = [(m, t) for m, t in own if m is not None]
        if known:
            out["first"] = min(known, key=lambda one: one[0][1])[1]
            out["last"] = max(known, key=lambda one: one[0][0])[1]
        if column.kind == "date":
            state = self.states
            whole = [m[0].date() for m, _ in known if m[0].date() == m[1].date()]
            if whole:
                out["days"] = (max(whole) - min(whole)).days
            out["incomplete"] = sum(state[INCOMPLETE].values())
            out["not_valid"] = sum(state[WRONG].values())
        return out

    @cached_property
    def states(self) -> dict[str, dict[str, int]]:
        """How many dates are complete, and what the others lack."""
        out: dict[str, dict[str, int]] = {COMPLETE: {}, INCOMPLETE: {}, WRONG: {}}
        if self.column.forms is None:
            return out
        for i, n in zip(self.here, self.often.tolist(), strict=True):
            text = self.column.texts[i]
            form = self.column.form[text]
            name = text if form.state == WRONG else form.name
            out[form.state][name] = out[form.state].get(name, 0) + n
        return out

    def histogram(self, low: float, high: float) -> str:
        """Twelve bars from ``low`` to ``high``."""
        if not len(self.x) or not low < high or not math.isfinite(high - low):
            return ""
        edges = np.linspace(low, high, 13)
        if not (np.diff(edges) > 0).all():  # too close for twelve bars
            return ""
        bars = np.histogram(self.x, edges)[0]
        height = np.ceil(8 * bars / bars.max()).astype(int)
        return "".join(BLOCKS[h - 1] if h else " " for h in height)

    def counted(self, most: int) -> list[Counted]:
        """The values to show, and what the others add up to."""
        own, often = self.sorted
        if len(own) > most:
            order = np.sort(np.lexsort((np.arange(len(own)), -often))[:most])
            if self.column.ordered and most > TOP:  # the percents add up line by line
                order = np.arange(most)
        else:
            order = np.arange(len(own))
        out = [Counted(self.column.texts[own[i]], int(often[i])) for i in order]
        if rest := len(own) - len(order):
            left = self.n - sum(one.n for one in out)
            out.append(Counted(f"[{rest:,} more]", left, True))
        return out


@dataclass
class Counted:
    text: str
    n: int
    rest: bool = False
    """Several values together. They have no bar: it would be the longest one."""


STATISTICS = (
    "mean", "sd", "min", "p5", "q1", "median", "q3", "p95", "max", "iqr", "sum", "cv",
    "skewness", "kurtosis",
)  # fmt: skip
WHOLE, REAL, TEXT = nw.Int64(), nw.Float64(), nw.String()
SCHEMA: dict[str, Any] = (
    {"column": TEXT, "group": TEXT, "type": TEXT, "rows": WHOLE, "n": WHOLE}
    | {"missing": WHOLE, "missing_percent": REAL, "distinct": WHOLE, "infinite": WHOLE}
    | dict.fromkeys(STATISTICS, REAL)
    | {"first": TEXT, "last": TEXT, "days": WHOLE}
    | {"incomplete": WHOLE, "not_valid": WHOLE}
)
OF_COUNTS: dict[str, Any] = (
    {"column": TEXT, "group": TEXT, "order": WHOLE, "value": TEXT, "n": WHOLE}
    | {"percent": REAL, "cumulative_n": WHOLE, "cumulative_percent": REAL}
)


# ---- what is printed


@dataclass
class Table:
    """Lines of cells. ``align``: a letter for each column, l or r."""

    heads: list[str]
    rows: list[list[str]]
    align: str
    bold: set[int] = field(default_factory=set)
    """Lines with the name of a variable."""
    apart: bool = False
    """Needs an empty line above it. Others stand directly below their title."""


@dataclass
class Heading:
    """The name of a variable, with its type beside it."""

    name: str
    kind: str = ""


Content = list["str | Heading | Table"]


class Description:
    """What `ts.describe` found. It prints itself, in a console and in a notebook."""

    def __init__(self, data: Data, names: list[str], by: list[str]) -> None:
        for name in by:
            data.codes(name, "by=")
        self._data, self._by, self._named = data, by, bool(names)
        self._names = names or [n for n in data.names if n not in by]
        self._own = {name: Column(data, name) for name in by}
        self._rows: list[dict[str, Any]] = []
        self._content = self._all()  # now: the data can change before it is printed

    # ---- the parts

    def _column(self, name: str) -> Column:
        """Not kept, because the values of a variable need much memory."""
        if name in self._own:
            return self._own[name]
        column = Column(self._data, name)
        self._data.forget(name)
        return column

    @cached_property
    def _groups(self) -> list[tuple[str | None, Any]]:
        """The name and the rows of each group. Rows without a value come last."""
        if not self._by:
            return [(None, None)]
        key = np.zeros(self._data.count, np.int64)
        names: list[list[str]] = []
        places: list[Any] = []
        for name in self._by:
            column = self._column(name)
            order = [_text(v) for v in _order(self._data, name, column.own)]
            spots = {t: i for i, t in enumerate(dict.fromkeys(order))}
            rank = np.array([*(spots[t] for t in column.texts), len(spots)])
            places.append(rank[column.codes])
            key = np.unique(key * len(rank) + places[-1], return_inverse=True)[1]
            names.append([*spots, GONE])
        rows = np.argsort(key, kind="stable")
        cuts = np.flatnonzero(np.diff(key[rows])) + 1
        parts = np.split(rows, cuts) if len(rows) else []
        pairs = [*zip(names, places, strict=True)]
        said = [[(t, p[own[0]]) for t, p in pairs] for own in parts]
        out = [", ".join(t[k] for t, k in one) for one in said]
        if len({*out}) < len(out):  # the text "(missing)" is not a missing value
            out = [
                ", ".join(GONE if k == len(t) - 1 else f'"{t[k]}"' for t, k in one)
                for one in said
            ]
        return [*zip(out, parts, strict=True)]

    def _parts(self, column: Column) -> list[Part]:
        return [Part(column, rows) for _, rows in self._groups]

    # ---- data frames

    @cached_property
    def frame(self) -> Any:
        """The statistics, not rounded: one row for each variable and group."""
        return self._made(self._rows, SCHEMA)

    @cached_property
    def counts(self) -> Any:
        """Every value with its count, for each group; the missing ones come last."""
        rows: list[dict[str, Any]] = []
        for name in self._names:
            parts = self._parts(self._column(name))
            for (group, _), part in zip(self._groups, parts, strict=True):
                so_far = 0
                own, often = part.sorted if part.column.values else ([], [])
                who = {"column": name, "group": group}
                for k, (at, n) in enumerate(zip(own, often, strict=True), 1):
                    so_far += int(n)
                    rows.append(who | {
                        "order": k, "value": part.column.texts[at], "n": int(n),
                        "percent": 100 * int(n) / part.n, "cumulative_n": so_far,
                        "cumulative_percent": 100 * so_far / part.n,
                    })  # fmt: skip
                if part.missing:
                    rows.append(who | {"order": len(own) + 1, "n": part.missing})
        return self._made(rows, OF_COUNTS)

    def _made(self, rows: Sequence[dict[str, Any]], schema: dict[str, Any]) -> Any:
        """A column for the groups only if there are any."""
        kept = {k: v for k, v in schema.items() if self._by or k != "group"}
        return native_frame(self._data, rows, kept)

    # ---- print

    def _all(self) -> Content:
        """Everything that is printed. One variable after the other is read and left."""
        same = Same(self._data.count)
        heads = ["Variable", "Type, missing", "Summary", "", ""]
        table = Table(heads, [], "lllll", apart=True)
        body: Content = [] if self._named or self._by else [table]
        odd: list[list[str]] = []
        shown = {*self._names}
        for name in self._names if self._named else self._data.names:
            column = self._column(name)
            if not self._named:
                same.add(column)
            if name not in shown:
                continue
            said = _one_line(name)
            facts = column.findings(bool(self._by))
            odd += [[said if i == 0 else "", x] for i, x in enumerate(facts)]
            parts = self._parts(column)
            self._rows += [
                part.numbers | {"column": name, "group": group}
                for (group, _), part in zip(self._groups, parts, strict=True)
            ]
            if not self._data.count:
                body += [f"{said}: no rows"] * self._named
            elif self._by:
                groups = [group or "" for group, _ in self._groups]
                most = MOST if self._named else TOP
                body += _by_group(column, parts, groups, ", ".join(self._by), most)
            elif self._named:
                body += _in_full(parts[0])
            else:
                _overview(table, parts[0])
        out: Content = [] if self._named else self._first(same)
        out += [Heading("Look at"), Table([], odd, "ll")] if odd else []
        return out + [x for x in body if not isinstance(x, Table) or x.rows]

    def _first(self, same: Same) -> Content:
        """How many rows, duplicate rows and complete rows."""
        count, variables = self._data.count, len(self._data.names)
        said = [_many(count, "row"), _many(variables, "variable")]
        if not count or not variables:
            return [", ".join([*said, *["no rows"] * (not count)])]
        said.append(_many(same.repeated, "duplicate row"))
        if same.full.all():
            said.append("no missing values")
        else:
            full = int(same.full.sum())
            said.append(_many(full, "complete row"))
        if unlike := same.unlike:
            more = [f"and {len(unlike) - TOP} more"] * (len(unlike) > TOP)
            said.append(f"unique: {', '.join([*unlike[:TOP], *more])}")
        return [f"{', '.join(said)}\n{PERCENT}"]

    def __repr__(self) -> str:
        return _as_text(self._content)

    def _repr_html_(self) -> str:
        return _as_html(self._content)

    # ---- a file

    def __tabreport__(self) -> dict[str, Any]:
        """The overview for `tabreport`: ``tr.Report(ts.describe(data))``."""
        from ._describe_file import told

        return told(self)

    def save(self, *files: str | os.PathLike[str]) -> Self:
        """Save the overview as a table, for example for Excel.

        The file has counts of 1 and the smallest and the largest value, so it is not
        anonymous. Check it before you give it to others.

        It shows what the screen shows, without the bars. Only an id and free text print
        nothing but how many different values there are:

        - Free text is text with more than 10 different values. With fewer, a text of
          four words or more that stands once does not print either.
        - An id is text that is different in every row, a variable with a name such as
          ``id``, ``USUBJID``, ``patient_no`` or ``surname``, or numbers that only count
          the rows.
        - Whole numbers follow these rules for text if their name ends in ``id``, or if
          all have the same number of digits, five or more, and not all end in 0. An
          income can look like this too. The file says so, and the variable prints if
          you name it: ``ts.describe(data, "income")``.

        Args:
            files: Names that end in ``.xlsx``, ``.docx``, ``.pdf``, ``.rtf``,
                ``.html``, ``.md``, ``.tex`` or ``.png``. An old file is replaced.

        Returns:
            The same overview. For a title, save it as a report:
            ``tr.Report(ts.describe(data)).title("Overview").save("overview.docx")``.

        Raises:
            InputError: A variable of ``by`` is an id, free text or a date.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> people = pd.DataFrame({"id": [1, 2, 3], "age": [61, 70, 58]})
            >>> found = ts.describe(people).save("overview.xlsx")  # doctest: +SKIP
        """
        import tabreport as tr

        tr.Report(self).save(*files)
        return self


class Same:
    """Which rows are the same, looked at one variable after the other."""

    def __init__(self, count: int) -> None:
        self.key, self.different = np.zeros(count, np.int64), 1
        self.full = np.ones(count, bool)
        """The rows with a value in every variable."""
        self.unlike: list[str] = []
        """The variables that are different in every row."""

    def add(self, column: Column) -> None:
        here = column.raw >= 0
        self.full &= here
        if column.unlike and here.all():
            self.unlike.append(_one_line(column.name))
        if self.different == len(self.key):  # no two rows are the same
            return
        codes = column.raw
        if column.kind == "list":
            with np.printoptions(threshold=sys.maxsize, floatmode="unique"):
                texts = [str(v) for v in column.data.values(column.name)]
            codes = np.unique(np.array(texts, object), return_inverse=True)[1]
        size = int(codes.max(initial=-1)) + 2
        self.key = np.unique(self.key * size + codes + 1, return_inverse=True)[1]
        self.different = int(self.key.max(initial=-1)) + 1

    @property
    def repeated(self) -> int:
        return len(self.key) - self.different


def _share(count: int, out_of: int) -> str:
    return _print.percent(count, out_of, ".1f", short=False) if out_of else "-"


def _bar(count: int, most: int, length: int = 12) -> str:
    return "█" * max(1, round(length * count / most)) if count else ""


def _missing(part: Part, of: str = "") -> str:
    share = f" ({_share(part.missing, part.rows)}%{of})" if part.missing else ""
    return f"{part.missing:,} missing{share}"


def _also(part: Part) -> list[str]:
    """What else a variable lacks."""
    found = part.numbers
    out = [f"{part.column.blank:,} of them empty text"] * (part.column.blank > 0)
    for word in ("incomplete", "not_valid", "infinite"):
        if found[word]:
            out.append(f"{found[word]:,} {word.replace('_', ' ')}")
    return out


def _overview(table: Table, part: Part) -> None:
    """A variable with a few lines of its own."""
    column = part.column
    names = textwrap.wrap(_one_line(column.name), NARROW) or [""]
    left = [*names]
    if (label := column.data.label(column.name)) != column.name:
        left += textwrap.wrap(_one_line(label), NARROW)
    kind = [column.type, *[_missing(part)] * (part.missing > 0), *_also(part)]
    if table.rows:
        table.rows.append([""] * 5)
    start = len(table.rows)
    table.bold |= {start + i for i in range(len(names))}
    for name, word, line in zip_longest(left, kind, _short_view(part)):
        table.rows.append([name or "", word or "", *(line or [""] * 3)])


def _short_view(part: Part) -> list[list[str]]:
    """The lines of one variable: label, value, and what stands at the right."""
    column, found = part.column, part.numbers
    if not part.n:
        return [["all missing", "", ""]]
    if column.kind == "list":
        return [["filled", f"{part.n:,}", ""]]
    different = f"{len(part.here):,} distinct"
    if column.kind == "mixed":
        held = column.data.values(column.name)
        here = (held[i] for i in np.arange(len(held))[part.own])
        kinds = Counter(_word(v) for v in here if v is not None)
        return _count_lines([Counted(k, n) for k, n in kinds.most_common()], part.n)
    if column.kind in ("date", "time"):
        first = ["first, last", f"{found['first']}, {found['last']}", ""]
        if found["days"] is None:
            return [[*first[:2], different]]
        return [first, ["range", _range(found), different]]
    if column.unlike:
        key = column.values.__getitem__ if column.kind == "number" else (
            lambda i: natural(column.texts[i])
        )  # fmt: skip
        own = min(part.here, key=key), max(part.here, key=key)
        ends = ", ".join(_short(column.texts[i]) for i in own)
        return [["first, last", ends, "all unique"]]
    if column.kind == "number":
        if not len(part.x):
            return [["all infinite", "", ""]]
        low, q1, middle, q3, high = column.writes(
            [found[k] for k in ("min", "q1", "median", "q3", "max")]
        )
        mean, sd = _mean_and_sd(found["mean"], found["sd"])
        lines = [
            ["mean (SD)", f"{mean} ({sd})", part.histogram(part.x[0], part.x[-1])],
            ["min, median, max", f"{low}, {middle}, {high}", ""],
        ]
        if not column.few:
            return [*lines, ["Q1, Q3", f"{q1}, {q3}", different]]
        lines[0][2] = ""
        return lines + _count_lines(part.counted(FEW), part.n)
    return _count_lines(part.counted(FEW if len(part.here) <= FEW else TOP), part.n)


def _range(found: Mapping[str, Any]) -> str:
    of = ", complete dates only" if found["incomplete"] else ""
    return _many(found["days"], "day") + of


def _count_lines(lines: Sequence[Counted], n: int) -> list[list[str]]:
    counts = [f"{one.n:,}" for one in lines]
    shares = [_share(one.n, n) for one in lines]
    a, b = max(map(len, counts)), max(map(len, shares))
    most = max(one.n for one in lines if not one.rest)
    return [
        [_short(one.text), f"{x:>{a}} ({y:>{b}}%)", _bar_of(one, most)]
        for one, x, y in zip(lines, counts, shares, strict=True)
    ]


def _mean_and_sd(mean: float | None, sd: float | None) -> tuple[str, str]:
    """Three digits, and the mean at least to a tenth of the SD."""

    def places(value: float | None) -> int:
        return max(0, 2 - math.floor(math.log10(abs(value)))) if value else 0

    if mean is None:  # the sum is too large for a number
        return "-", "-"
    if any(v and not 1e-9 <= abs(v) < 1e21 for v in (mean, sd)):
        return f"{mean:.3g}", "-" if sd is None else f"{sd:.3g}"
    first = max(places(mean), places(sd) - 1)
    second = "-" if sd is None else _commas(_print.rounded(sd, places(sd)))
    return _commas(_print.rounded(mean, first)), second


def _title(part: Part) -> Content:
    """``race (text)``, and below it ``189 values, 0 missing, 3 distinct``."""
    column = part.column
    label = column.data.label(column.name)
    names = [_one_line(column.name), *[_one_line(label)] * (label != column.name)]
    said = [_many(part.n, "value"), _missing(part, " of rows"), *_also(part)]
    if column.kind != "list":
        said.append(f"{len(part.here):,} distinct")
    return [Heading(": ".join(names), column.type), ", ".join(said)]


def _statistics(part: Part) -> list[tuple[str, str]]:
    """All statistics of a number: those of the mean, then from low to high."""
    column, found = part.column, part.numbers
    mean, sd = _mean_and_sd(found["mean"], found["sd"])
    words = ("min", "p5", "q1", "median", "q3", "p95", "max")
    names = ("min", "5%", "Q1", "median", "Q3", "95%", "max")

    def short(word: str, decimals: int = 2, end: str = "") -> str:
        value = found[word]
        return "-" if value is None else _print.rounded(value, decimals) + end

    return [
        ("mean", mean),
        ("SD", sd),
        ("CV", short("cv", 1, "%")),
        ("sum", column.write(found["sum"])),
        ("IQR", column.write(found["iqr"])),
        ("skewness", short("skewness")),
        ("excess kurtosis", short("kurtosis")),
        *zip(names, column.writes([found[w] for w in words]), strict=True),
    ]


def _in_full(part: Part) -> Content:
    """One variable by its name."""
    column = part.column
    out = _title(part)
    if not part.n or column.kind == "list":
        return out
    if column.measured and len(part.x):
        each = _statistics(part)
        rows = [[*a, *b] for a, b in zip(each[:7], each[7:], strict=True)]
        lowest, highest = part.ends(TOP)
        ends = [
            [f"{len(own)} {word}", ", ".join(map(_as_it_is, own))]
            for word, own in (("lowest", lowest), ("highest", highest))
        ]
        if picture := part.histogram(part.x[0], part.x[-1]):
            ends.append(["histogram", picture])
        out += [Table([], rows, "lrlr"), Table([], ends, "ll")]
    if column.kind == "date":
        return out + _dates_in_full(part)
    if column.few or not column.measured:
        if column.unlike:
            return [*out, Table([], _short_view(part), "lll")]
        out.append(_count_table(part.counted(MOST), part.n))
    return out


def _count_table(lines: Sequence[Counted], n: int) -> Table:
    """Every value with its count, percent and cumulative percent."""
    table = Table(["", "n", "%", "Cumulative %", ""], [], "lrrrl")
    so_far, most = 0, max(one.n for one in lines if not one.rest)
    for one in lines:
        so_far += one.n
        table.rows.append([
            _short(one.text, 40), f"{one.n:,}", _share(one.n, n), _share(so_far, n),
            _bar_of(one, most),
        ])  # fmt: skip
    return table


def _bar_of(one: Counted, most: int) -> str:
    return "" if one.rest else _bar(one.n, most)


def _dates_in_full(part: Part) -> Content:
    """The months or years of the dates, and what is not complete."""
    column, found = part.column, part.numbers
    rows = [["first", str(found["first"] or "-")], ["last", str(found["last"] or "-")]]
    if found["days"] is not None:
        rows.append(["range", _range(found)])
    out: Content = [Table([], rows, "ll")]
    whole: Counter[str] = Counter()
    days: Counter[dt.date] = Counter()
    for i, n in zip(part.here, part.often.tolist(), strict=True):
        moment = column.moments[i]
        if moment is not None and moment[0].date() == moment[1].date():
            days[moment[0].date()] += n
    if days:
        first, last = min(days), max(days)
        months = 12 * (last.year - first.year) + last.month - first.month
        cut = 10 if len(days) <= FEW else 7 if months < 36 else 4
        for day in sorted(days):
            whole[day.isoformat()[:cut]] += days[day]
        lines = [Counted(k, n) for k, n in whole.items()]
        if len(lines) > MOST:
            more = f"[{len(lines) - MOST} more]"
            lines[MOST:] = [Counted(more, sum(x.n for x in lines[MOST:]), True)]
        out.append(_count_table(lines, sum(days.values())))
    state = part.states
    if found["incomplete"] or found["not_valid"]:
        order = [name for name in FORMS[INCOMPLETE] if name in state[INCOMPLETE]]
        lines = [Counted(name, state[INCOMPLETE][name]) for name in order]
        wrong = sorted(state[WRONG].items(), key=lambda x: -x[1])
        lines += [Counted(f"Not a valid date: {t}", n) for t, n in wrong[:TOP]]
        if rest_of := wrong[TOP:]:
            lines.append(Counted(f"[{len(rest_of)} more]", sum(n for _, n in rest_of)))
        shown = [[_short(x.text, 50), f"{x.n:,}", _share(x.n, part.n)] for x in lines]
        out += [Table(["Not complete", "n", "%"], shown, "lrr", apart=True)]
        out.append("Nothing is filled in. The table above counts complete dates only.")
    return out


def _by_group(
    column: Column, parts: Sequence[Part], groups: Sequence[str], by: str, most: int
) -> Content:
    """One variable by group: numbers below each other, text side by side."""
    by = _one_line(by)
    out: Content = [Heading(f"{_one_line(column.name)} by {by}", column.type)]
    if not any(part.n for part in parts):
        return [*out, "all missing"]
    counted = column.kind in ("text", "category", "true/false", "mixed") or column.few
    counted = counted and not column.unlike
    if not counted or column.few:
        out.append(_group_lines(column, parts, groups, by))
    if counted:
        out.append("n (%), 100% is each group")
        out.append(_side_by_side(column, parts, groups, most))
    return out


def _group_lines(
    column: Column, parts: Sequence[Part], groups: Sequence[str], by: str
) -> Table:
    """A line of statistics for each group."""
    if column.measured:
        heads = ["mean", "SD", "min", "Q1", "median", "Q3", "max", "infinite", ""]
        x = [part.x for part in parts if len(part.x)]
        ends = (min(v[0] for v in x), max(v[-1] for v in x)) if x else (0.0, 0.0)

        def line(part: Part) -> list[str]:
            found = part.numbers
            apart = f"{found['infinite']:,}" if found["infinite"] else ""
            if not len(part.x):
                return ["-"] * 7 + [apart, ""]
            five = [found[k] for k in ("min", "q1", "median", "q3", "max")]
            own = _mean_and_sd(found["mean"], found["sd"])
            return [*own, *column.writes(five), apart, part.histogram(*ends)]
    elif column.kind in ("date", "time"):
        heads = ["first", "last", "days", "distinct", "incomplete", "not valid"]

        def line(part: Part) -> list[str]:
            found = [part.numbers[k.replace(" ", "_")] for k in heads]
            first, last, *counts = found
            days, different, *odd = ["-" if n is None else f"{n:,}" for n in counts]
            some = ["" if n == "0" else n for n in odd]
            return [first or "-", last or "-", days, different, *some]
    else:
        heads = ["distinct"]

        def line(part: Part) -> list[str]:
            return ["-" if column.kind == "list" else f"{len(part.here):,}"]

    rows = [
        [_short(group, 40), f"{part.n:,}", f"{part.missing:,}", *line(part)]
        for group, part in zip(groups[:MOST], parts, strict=False)
    ]
    if (rest := len(groups) - MOST) > 0:
        rows.append([f"[{rest:,} more groups]", *[""] * (len(heads) + 2)])
    said = [{r[k + 3] for r in rows} - {"", "-"} for k in range(len(heads))]
    keep = [k for k, some in enumerate(said) if some]
    rows = [r[:3] + [r[k + 3] for k in keep] for r in rows]
    heads = [heads[k] for k in keep]
    align = "l" + "r" * (len(heads) + 1) + ("l" if heads and not heads[-1] else "r")
    return Table([by, "n", "missing", *heads], rows, align)


def _side_by_side(
    column: Column, parts: Sequence[Part], groups: Sequence[str], most: int
) -> Table:
    """The counts of each group beside each other. The lines are those of all rows."""
    everyone = Part(column, None)
    own, often = everyone.sorted
    if len(own) > max(most, FEW):
        own = own[np.sort(np.lexsort((np.arange(len(own)), -often))[:most])]
    shown = parts[:MOST]
    pairs = zip(groups, shown, strict=False)
    heads = ["", *(f"{_short(g, 40)} (n={p.n:,})" for g, p in pairs)]
    rows = [[_short(column.texts[i], 40)] for i in own]
    rest = len(column.texts) - len(own)
    if rest:
        rows.append([f"[{rest:,} more]"])
    gone: list[str] = [GONE]
    for part in shown:
        counts = dict(zip(part.here.tolist(), part.often.tolist(), strict=True))
        n = [counts.get(int(i), 0) for i in own]
        n += [part.n - sum(n)] * (rest > 0)
        for r, count in zip(rows, n, strict=True):
            r.append(f"{count:,} ({_share(count, part.n)})" if part.n else "-")
        gone.append(f"{part.missing:,}")
    if any(part.missing for part in shown):
        rows.append(gone)
    if len(parts) > MOST:
        heads.append(f"[{len(parts) - MOST:,} more groups]")
        rows = [[*r, ""] for r in rows]
    return Table(heads, rows, "l" + "r" * (len(heads) - 1))


# ---- text and HTML


def _width(text: str) -> int:
    """Letters of Chinese or Japanese are two wide, accents have no width."""
    if text.isascii():
        return len(text)
    return sum(
        0 if unicodedata.combining(c) else 1 + (unicodedata.east_asian_width(c) in "WF")
        for c in text
    )


def _as_text(content: Content) -> str:
    blocks: list[str] = []
    headed = False
    for one in content:
        close = headed or (isinstance(one, Table) and not one.apart)
        headed = isinstance(one, Heading)
        if isinstance(one, Heading):
            text = f"{one.name} ({one.kind})" if one.kind else one.name
            text += "\n" + "=" * _width(text)
        elif isinstance(one, Table):
            text = _table_text(one)
        else:
            text = "\n".join(
                part for line in one.split("\n")
                for part in textwrap.wrap(line, WIDE, break_long_words=False) or [""]
            )  # fmt: skip
        blocks.append(text if not blocks else ("\n" if close else "\n\n") + text)
    out = "".join(blocks)
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        (BLOCKS + "…").encode(encoding)
        return out
    except LookupError:
        encoding = "ascii"
    except UnicodeEncodeError:
        pass
    out = out.translate(str.maketrans(BLOCKS + "…", ".:-=+*%#~"))
    return out.encode(encoding, "replace").decode(encoding)


def _table_text(table: Table) -> str:
    lines = [table.heads] * bool(table.heads) + table.rows
    wide = [max(_width(r[k]) for r in lines) for k in range(len(table.align))]
    splits = table.heads and not table.apart
    if splits and not table.heads[-1] and sum(wide) + 2 * len(wide) > WIDE + 2:
        wide = wide[:-1]  # the bars go first
    parts, now, size = [], [0], wide[0]
    for k in range(1, len(wide)):  # what does not fit stands below, never "..."
        if splits and size + 2 + wide[k] > WIDE and len(now) > 1:
            parts.append(now)
            now, size = [0], wide[0]
        now.append(k)
        size += 2 + wide[k]
    out = []
    for own in [*parts, now]:
        made = []
        for r in lines:
            cells = [
                r[k] + " " * (wide[k] - _width(r[k])) if table.align[k] == "l"
                else " " * (wide[k] - _width(r[k])) + r[k]
                for k in own
            ]  # fmt: skip
            made.append("  ".join(cells).rstrip())
        if table.heads:
            made.insert(1, "-" * (sum(wide[k] + 2 for k in own) - 2))
        out.append("\n".join(made))
    return "\n\n".join(out)


def _as_html(content: Content) -> str:
    out = ['<div style="font-variant-numeric:tabular-nums;font-size:10pt">']
    for one in content:
        if isinstance(one, Heading):
            look = "font-size:.8em;font-weight:400"
            kind = f' <span style="{look}">{escape(one.kind)}</span>'
            out.append(
                '<div role="heading" aria-level="4" style="margin:1.4em 0 .2em;'
                f'font-size:1.3em;font-weight:700">{escape(one.name)}'
                f"{kind * bool(one.kind)}</div>"
            )
            continue
        if isinstance(one, str):
            words = escape(one).replace("\n", "<br>")
            out.append(f'<p style="margin:.3em 0 .2em">{words}</p>')
            continue
        out.append('<table style="border-collapse:collapse;margin:0 0 .8em">')
        first = False
        for i, row in enumerate([one.heads] * bool(one.heads) + one.rows):
            head = bool(one.heads) and i == 0
            if one.bold and not any(row):  # a thin line instead of an empty one
                first = True
                continue
            line = ";border-top:1px solid rgba(128,128,128,.4)" * first
            first = False
            out.append(f'<tr style="background:none{line}">')
            for k, cell in enumerate(row):
                look = "padding:1px 12px 1px 0;border:0;white-space:pre;text-align:"
                look += "left" if one.align[k] == "l" else "right"
                look += ";border-bottom:1px solid" * head
                strong = head or (k == 0 and i - bool(one.heads) in one.bold)
                look += f";font-weight:{600 if strong else 400}"
                look += ";opacity:.6" * bool({*cell} & {*BLOCKS.strip()})
                tag = "th" if head else "td"
                out.append(f'<{tag} style="{look}">{escape(cell) or "&nbsp;"}</{tag}>')
            out.append("</tr>")
        out.append("</table>")
    return "".join([*out, "</div>"])
