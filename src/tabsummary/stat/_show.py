"""How the results of ``ts.stat`` print: one line for each value, or a small table.

The names are those of the attributes, so a reader sees what to write after the dot.
"""

from __future__ import annotations

import re
import textwrap
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import fields, is_dataclass
from typing import Any, SupportsIndex, overload

import numpy as np
from numpy.typing import NDArray

MOST = 10
"""Rows of a table that print. The attribute holds all of them."""
WIDE = 76
"""A longer note continues on the next line."""
LINE = 54
"""So many letters of an array print beside its name."""
PAIR = ("group", "reference")
"""Which two groups an answer compares, if ``more`` says it."""
SAME = ("measure", "confidence", "conf_method", "method", "n", "note")
"""Columns that print once if all rows say the same."""
TEST = ("statistic", "df", "df2", "p_value", "n")
TITLES = {"Curve": "Kaplan-Meier curve", "Cumulative": "Cumulative distribution"}
RULE = "\u2500"


class Shown:
    """A result that prints one line for each value."""

    __slots__ = ()

    def __repr__(self) -> str:
        return show(self)


class Several(list[Any]):
    """A list of results that prints as a table, one row for each."""

    @overload
    def __getitem__(self, i: SupportsIndex, /) -> Any: ...
    @overload
    def __getitem__(self, i: slice, /) -> Several: ...
    def __getitem__(self, i: Any, /) -> Any:
        out = super().__getitem__(i)
        return Several(out) if isinstance(i, slice) else out

    def __repr__(self) -> str:
        return _together(self) if self else "[]"


class Rows(tuple[Any, ...]):
    """The rows of a model. They print as a table too."""

    __slots__ = ()

    @overload
    def __getitem__(self, i: SupportsIndex, /) -> Any: ...
    @overload
    def __getitem__(self, i: slice, /) -> Rows: ...
    def __getitem__(self, i: Any, /) -> Any:
        out = super().__getitem__(i)
        return Rows(out) if isinstance(i, slice) else out

    def __repr__(self) -> str:
        return _together(self) if self else "()"


def _together(rows: Sequence[Any]) -> str:
    """One table. What is the same in all rows prints once, so it stays narrow."""
    columns = _columns(rows)
    same = {}
    for name in SAME:
        texts = {_text(v) for v in columns.get(name, ())}
        if name in ("confidence", "conf_method"):
            texts -= {""}  # a row without an interval
        if len(texts) == 1:
            same[name] = texts.pop()
            del columns[name]
    title = same.pop("method", None) or same.pop("measure", "Results")
    said = _notes([same.pop("note", None)])
    return _framed(title, [_table(columns, len(rows)), _lines(same), said])


class Named(dict[str, Any]):
    """Numbers by name that print one line for each."""

    def __repr__(self) -> str:
        return _framed("Statistics", [_lines(self)]) if self else "{}"


def show(one: Any) -> str:
    """The title of a result, its values in parts, and then its tables."""
    plain = {f.name: getattr(one, f.name) for f in fields(one) if f.repr}
    plain = {
        k: v
        for k, v in plain.items()
        if not (v is None or (isinstance(v, tuple) and all(x is None for x in v)))
    }
    title = plain.pop("method", None) or plain.get("measure") or _title(type(one))
    note, notes = plain.pop("note", None), plain.pop("notes", ())
    arrays: dict[str, Any] = {}
    tables: list[list[str]] = []
    for name, value in list(plain.items()):
        if isinstance(value, np.ndarray):
            if value.ndim == 1:
                arrays[name] = value
        elif is_dataclass(value):
            tables.append([name, *_table(_columns([value]), 1)])
        elif isinstance(value, tuple | list) and value and is_dataclass(value[0]):
            tables.append([name, *_table(_columns(value), len(value))])
        else:
            continue
        del plain[name]
    more = {k: _short(v) for k, v in (getattr(one, "more", None) or {}).items()}
    tested = plain.keys() & {"statistic", "p_value"}
    test = {k: v for k, v in plain.items() if tested and k in TEST}
    if "estimate" not in plain and "measure" in plain:
        measure = plain.pop("measure")
        test = {"measure": measure} | test if test else {}
    rest = {k: v for k, v in plain.items() if k not in test}
    parts = {"Estimate" if "estimate" in rest else "": rest, "Test": test, "More": more}
    wide = max((len(k) for part in parts.values() for k in part), default=0)
    lines = []
    for name, part in parts.items():
        if part:
            lines += [name] * bool(name)
            lines += [
                "  " * bool(name) + x for x in _lines(part, wide + 2 * (not name))
            ]
    for size in dict.fromkeys(map(len, arrays.values())):
        same = {k: v for k, v in arrays.items() if len(v) == size}
        tables.insert(0, _table(same, size))
    return _framed(title, [lines, *tables, _notes([note, *notes])])


def _notes(notes: Iterable[Any]) -> list[str]:
    return [line for x in notes if x for line in textwrap.wrap(str(x), WIDE)]


def _title(kind: type) -> str:
    """The name of a class in words: ``TimeAtRisk`` is "Time at risk"."""
    if kind.__name__ in TITLES:
        return TITLES[kind.__name__]
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", kind.__name__).capitalize()


def _framed(title: str, parts: Iterable[list[str]]) -> str:
    """Put lines between the parts, none at the sides: they break if a row wraps."""
    filled = [part for part in parts if part]
    wide = max(len(line) for part in [[title], *filled] for line in part)
    out = [title[:1].upper() + title[1:]]
    for part in filled:
        out += [RULE * wide, *(RULE * wide if x == RULE else x for x in part)]
    return "\n".join([*out, RULE * wide])


def _columns(rows: Sequence[Any]) -> dict[str, list[Any]]:
    """One column for each field, without those that are empty in all rows."""
    names = [f.name for f in fields(rows[0]) if f.repr]
    columns = {n: [getattr(r, "more", {}).get(n) for r in rows] for n in PAIR}
    columns |= {n: [getattr(row, n) for row in rows] for n in names}
    columns |= {"at_risk": [getattr(r, "more", {}).get("at_risk") for r in rows]}
    return {n: c for n, c in columns.items() if any(_text(v) for v in c)}


def _lines(values: Mapping[str, Any], wide: int = 0) -> list[str]:
    wide = max([wide, *map(len, map(str, values))])
    return [f"{name!s:<{wide}}  {_text(value)}" for name, value in values.items()]


def _table(columns: Mapping[str, Sequence[Any]], size: int) -> list[str]:
    parts = []
    for name, values in columns.items():
        shown = list(values[:MOST])
        texts = [name, *map(_text, shown)]
        wide = max(map(len, texts))
        number = all(v is None or _is_number(v) for v in shown)
        parts.append([t.rjust(wide) if number else t.ljust(wide) for t in texts])
    out = ["  ".join(cells).rstrip() for cells in zip(*parts, strict=True)]
    out.insert(1, RULE)
    if size > MOST:
        out.append(f"... {size - MOST} more rows")
    return out


def _short(value: Any) -> Any:
    """What is larger than one line prints as its kind and size, or its estimate."""
    if isinstance(value, Shown) and hasattr(value, "estimate"):
        text = _text(value.estimate) or "not estimable"
        low, high = getattr(value, "conf_low", None), getattr(value, "conf_high", None)
        if low is None and high is None:
            return text
        return f"{text} ({_text(low) or '...'} to {_text(high) or '...'})"
    if isinstance(value, Shown) and hasattr(value, "p_value"):
        found, df, p = (
            _text(getattr(value, k, None)) for k in ("statistic", "df", "p_value")
        )
        return f"{found} (df {df}, p-value {p})"
    if isinstance(value, np.ndarray):
        return _array(value)
    if isinstance(value, Rows) or (
        isinstance(value, Mapping | tuple | list) and len(value) > 4
    ):
        return f"{type(value).__name__} of {len(value)}"
    return value


def _array(value: NDArray[Any]) -> str:
    """Its numbers if they fit in the line, one bracket for each row. Or its size."""
    rows = value.tolist()
    text = _text(rows)
    if value.ndim == 2:
        text = ", ".join(f"({_text(row)})" for row in rows)
    if value.size and value.ndim < 3 and len(text) <= LINE:
        return text
    return f"{' x '.join(map(str, value.shape))} values"


def _is_number(value: Any) -> bool:
    return isinstance(value, int | float | np.number) and not isinstance(value, bool)


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float | np.floating):
        return f"{value:.6g}"
    if isinstance(value, str):
        return value
    if isinstance(value, Mapping):
        return ", ".join(f"{k}: {_text(v)}" for k, v in value.items())
    if isinstance(value, Iterable) and not isinstance(value, np.ndarray):
        texts = [_text(v) for v in value]
        return ", ".join(t for t in texts if t)
    return str(value)
