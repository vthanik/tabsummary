"""Estimates with their intervals, one in each row, beside a table of the same rows."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .. import _abbreviations
from .._board import Board, Column, Row
from .._compare import _interval
from .._data import Data, Floats, is_frame, text_of
from .._errors import InputError, SummaryError, nearest
from .._groups import levels_of, unnamed
from .._print import p_value, rounded
from .._result import Result
from .._words import ci
from ._colors import INK, LINES, styles
from ._layout import MORE
from ._parts import parts_of
from ._spec import Axis, Entry, Mark, Panel, PartNote, Ref, Spec, TextColumn
from .figure import Figure, of_study

FOUND = {
    "label": ("label", "level", "group"),
    "estimate": ("estimate",),
    "low": ("conf_low",),
    "high": ("conf_high",),
}
"""Names of columns in our own ``.tables``. They need not be said."""
Point = tuple[float, float, float]
"""Estimate, low, high."""


@dataclass(frozen=True)
class Found:
    """One estimate, and where it comes from."""

    point: Point
    measure: str = ""
    group: str | None = None
    versus: str | None = None
    method: str | None = None
    p: float | None = None


@dataclass
class Item:
    """One row of the figure, or with ``by=`` one of the lines of a row."""

    label: str
    indent: int = 0
    heading: bool = False
    overall: bool = False
    group: str = ""
    """The heading above it."""
    by: str = ""
    """Which result of the row this is."""
    place: float = 0.0
    """On the y axis: 2 is the middle of the third row."""
    found: dict[str, Found] = field(default_factory=dict)
    """By panel."""
    cells: dict[tuple[str, str], str] = field(default_factory=dict)
    """By panel and column of text."""
    tests: dict[tuple[str, str], Mapping[str, Any]] = field(default_factory=dict)
    """The number behind each p-value that is printed."""
    weight: dict[str, float] = field(default_factory=dict)


@dataclass
class Sheet:
    """All rows, and the headings of the columns."""

    items: list[Item]
    left: dict[str, str]
    """The heading of each column at the left."""
    right: dict[str, dict[str, str]]
    """The same at the right, for each panel."""
    measure: str
    stub: str = ""
    notes: Sequence[str] = ()
    amount: str = "the number of subjects"
    """What the size of a square shows."""
    label: str = ""
    """Of the axis, if it says more than the measure."""
    by: Sequence[str] = ()
    """The results that each row can have, in their order."""
    title: str = ""
    """Of the legend."""


@of_study
def forest(
    data: IntoDataFrame | Result | None = None,
    *,
    label: str | None = None,
    estimate: str | None = None,
    low: str | None = None,
    high: str | None = None,
    heading: str | None = None,
    by: str | None = None,
    overall: str | Sequence[str] | None = None,
    columns: str | Sequence[str] | Mapping[str, str] | None = None,
    p: str | None = None,
    weight: str | None = None,
    measure: str | None = None,
    line: float | None = None,
    favors: Sequence[str] | None = None,
    panels: str | None = None,
    where: Mapping[str, Any] | None = None,
    levels: Mapping[str, Any] | None = None,
    decimals: int | None = None,
    confidence: float | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a forest plot of estimates and their confidence intervals.

    Each row shows an estimate, its interval and the printed numbers. To change a part,
    call the method with its name: ``.points(marker="circle")``,
    ``.text_columns("estimate")``, ``.x_axis(limits=(0.1, 10))``. An arrow marks an
    interval that goes on beyond the axis.

    Args:
        data: A table of this package with estimates, or a data frame with one row for
            each estimate. A table has estimates after ``.compare()`` or
            ``.subgroups()``, or comes from ``ts.model``. It knows its rows and columns,
            so only ``measure``, ``line`` and ``favors`` go with it.
        label: Column with the names of the rows, for example ``"subgroup"``. Default:
            the column ``label``, ``level`` or ``group``.
        estimate: Column with the estimate as a number, for example ``"hr"``. An empty
            cell is printed as "NE", not estimable. Default: the column ``estimate``.
        low: Column with the lower confidence limit. Default: the column ``conf_low``.
        high: Column with the upper confidence limit. Default: the column ``conf_high``.
        heading: Column that groups the rows, for example ``"part"`` with "Sex" for the
            rows "Women" and "Men". Each value is a bold heading with its rows below.
            Sort the data by it first. A row with an empty cell has no heading.
        by: Column that says which result a row of the data is, if a row of the figure
            has several, for example ``"model"`` with "Crude" and "Adjusted". They stand
            below each other, each with its color, its symbol and its numbers.
        overall: Name of the row with the overall estimate, or a list of names, for
            example ``"All patients"``. It gets a diamond and a bold name. With ``by``
            only the name is bold, because the symbols show the results.
        columns: Further columns of your data between the names and the plot, for
            example ``{"n": "Patients"}``. ``.text_columns()`` moves them.
        p: Column with the p-values, as numbers or as text, for example ``"p"``.
        weight: Column that sets the size of the squares, for example the number of
            patients, ``"n"``. Default: squares of one size.
        measure: Name of the estimate, for example ``"Hazard ratio"``. Default: that of
            the table, or "Estimate".
        line: Value for no effect, 1 for a ratio and 0 for a difference. Default: 0 if
            ``measure`` contains "difference", otherwise 1. With 1 the axis is
            logarithmic.
        favors: Texts below the axis, at the left and at the right of the line, for
            example ``("New drug better", "Chemotherapy better")``. Check the direction:
            a hazard ratio of death below 1 speaks for the new drug, a ratio of
            responses below 1 against it.
        panels: Column that splits the figure, one plot for each value, for example
            ``"endpoint"``.
        where: Selects rows, for example ``where={"PARAMCD": "OS"}``.
        levels: Order and names of the results of ``by``, for example
            ``{"model": ["Crude", "Adjusted"]}``. Default: natural order.
        decimals: Number of decimals of the printed estimates, for example ``1``.
            Default: 2. A table keeps its own, set with ``.precision()``.
        confidence: Confidence level of your limits, for example ``0.9``. It is only
            printed, nothing is calculated. Default: 0.95.
        labels: Labels for your columns, for example ``{"n": "Patients"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A column does not exist, or an estimate lies outside its limits.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> table = pd.DataFrame({
        ...     "sex": ["Women", "Men"], "hr": [0.62, 0.81],
        ...     "from": [0.41, 0.55], "to": [0.94, 1.19],
        ... })
        >>> plot = ts.plot.forest(
        ...     table, label="sex", estimate="hr", low="from", high="to",
        ...     measure="Hazard ratio", favors=("Drug better", "Placebo better"),
        ... )
        >>> list(plot.numbers["estimate"])
        [0.62, 0.81]
    """
    names = {
        "label": label, "estimate": estimate, "low": low, "high": high,
        "heading": heading, "by": by, "weight": weight, "p": p,
    }  # fmt: skip
    if isinstance(data, Result):
        if by is not None or levels is not None:
            raise InputError(
                f"forest(): {'by' if by is not None else 'levels'}= is for a data "
                "frame. This table has one result in each row. To put the results of "
                "two tables into one row, join the numbers of both, table.plot()"
                ".numbers, into one data frame with a column that says which is which."
            )
        more = {
            "overall": overall, "columns": columns, "panels": panels, "where": where,
            "labels": labels,
        }  # fmt: skip
        if said := [k for k, v in (names | more).items() if v is not None]:
            raise InputError(
                f"forest(): {said[0]}= is for a table of numbers. This table knows "
                "its rows and columns already."
            )
        if confidence is not None:
            raise InputError(
                "forest(): this table has its intervals already. For another "
                f"confidence= write .compare(..., confidence={confidence:g}), or in "
                f"a model ts.model(..., confidence={confidence:g})."
            )
        sheet = _from_result(data._marked("."), decimals, measure)
        sheet.notes = [*_interval_note(data._board, sheet.notes), *sheet.notes]
        source = data._ask.data
    else:
        if not is_frame(data):
            raise InputError(
                "forest(): give a table with one row for each estimate, or a table "
                "with .compare()."
            )
        source = Data(data, labels)
        source = source.keep(source.where(where))
        sheet = _from_frame(
            source, names, panels, columns, measure or "Estimate",
            2 if decimals is None else decimals, overall,
            f"{100 * (0.95 if confidence is None else confidence):g}% CI", levels,
        )  # fmt: skip
    if measure is not None:
        sheet.measure, sheet.label = measure, ""
    return Figure._of(_spec(sheet, source, line, favors))


# ---- from a data frame


def _from_frame(
    data: Data, names: Mapping[str, str | None], panels: str | None, columns: Any,
    measure: str, decimals: int, overall: Any, interval: str, levels: Any = None,
) -> Sheet:  # fmt: skip
    found = {}
    for word, column in names.items():
        if column is None:
            column = next((c for c in FOUND.get(word, ()) if c in data.names), None)
        if column is not None:
            found[word] = data.need(column, f"{word}=")
        elif word in FOUND:
            raise InputError(f"forest(): name the column with {word}=.")
    y, a, b = (data.floats(found[k], f"{k}=") for k in ("estimate", "low", "high"))
    _check(data, found, y, a, b)

    def texts(column: str) -> list[str]:
        return ["" if v is None else text_of(v) for v in data.values(column)]

    empty = [""] * data.count
    label = texts(found["label"])
    group = texts(found["heading"]) if "heading" in found else empty
    panel = empty if panels is None else texts(data.need(panels, "panels="))
    kinds, kind, gone = _results_of(data, found, levels, label)
    size = data.floats(found["weight"], "weight=") if "weight" in found else None
    if size is not None and (size < 0).any():
        raise InputError("weight=: an amount is negative.")
    whole = {overall} if isinstance(overall, str) else set(overall or ())
    if lost := whole - set(label):
        one = sorted(lost)[0]
        raise InputError(
            f"overall=: no row has the name {one!r}. {nearest(one, label, 'There are')}"
        )
    if isinstance(columns, str):
        columns = [columns]
    if not isinstance(columns, Mapping):
        columns = {name: data.label(name) for name in columns or ()}
    left = {data.need(k, "columns="): str(v) for k, v in columns.items()}
    beside = {k: texts(k) for k in left}
    p_texts, p_numbers = _p_values(data, found["p"]) if "p" in found else ([], [])
    items: dict[tuple[str, str], dict[str, Item]] = {}
    seen: set[str] = set()
    out: list[Item] = []
    for i in range(data.count):
        if group[i] and group[i] not in seen:
            seen.add(group[i])
            out.append(Item(group[i], heading=True))
        key = (group[i], label[i])
        if key not in items:
            if group[i] and not out[-1].heading and out[-1].group != group[i]:
                raise InputError(
                    f"heading=: the rows of {group[i]!r} are not next to each other. "
                    f"Sort the data by {found['heading']} first."
                )
            items[key] = {
                k: Item(label[i], int(bool(group[i])), overall=label[i] in whole,
                        group=group[i], by=k)
                for k in kinds or [""]
            }  # fmt: skip
            out += items[key].values()
        item, here = items[key][kind[i]], panel[i]
        if here in item.found:
            twice = f"{label[i]!r}" + (f" for {kind[i]!r}" if kinds else "")
            words = "heading= or panels=" if kinds else "heading=, by= or panels="
            raise InputError(
                f"forest(): there are two rows {twice}. Name the column that tells "
                f"them apart with {words}."
            )
        point = float(y[i]), float(a[i]), float(b[i])
        item.found[here] = Found(point, p=p_numbers[i] if p_numbers else None)
        item.cells |= {(here, k): v[i] for k, v in beside.items()}
        item.cells[here, "estimate"] = _estimate(point, decimals)
        if p_texts:
            item.cells[here, "p"] = p_texts[i]
        if size is not None:
            item.weight[here] = float(size[i])

    def said(column: str, other: str) -> str:
        return other if data.label(column) == column else data.label(column)

    heads = {"estimate": f"{measure}\n({interval})"}
    if "p" in found:
        heads["p"] = said(found["p"], "p-value")
    right = {k: heads for k in dict.fromkeys(panel)} or {"": heads}
    notes = [_no_result(out, [*right], gone)] if kinds else []
    if (y != y).any():
        notes.append(_abbreviations.line({"NE": "not estimable"}))
    sheet = Sheet(
        out, left, right, measure, stub=said(found["label"], ""),
        notes=[*filter(None, notes)], by=kinds,
        title=said(found["by"], "") if kinds else "",
    )  # fmt: skip
    if "weight" in found:
        sheet.amount = f"the value of {data.label(found['weight'])}"
    return sheet


def _results_of(
    data: Data, found: Mapping[str, str], levels: Any, label: Sequence[str]
) -> tuple[list[str], list[str], list[str]]:
    """The results that a row can have, in their order, and the one of each row.

    Last the names of ``levels=`` that are nowhere in the data.
    """
    own = found.get("by")
    if own is None:
        if levels is not None:
            raise InputError(
                "levels=: the rows stand as in the data. levels= sets the order of the "
                "results in a row, and by= names their column."
            )
        return [], [""] * data.count, []
    if not isinstance(levels, Mapping | None) or any(k != own for k in levels or ()):
        known = [text_of(v) for v in data.codes(own)[1]]
        raise InputError(
            "levels=: the rows stand as in the data, only the results of by= have "
            f"another order. Write levels={{{own!r}: {known[:3]}}}, not {levels!r}."
        )
    if same := next((k for k, v in found.items() if v == own and k != "by"), None):
        raise InputError(f"forest(): by= and {same}= name the same column, {own!r}.")
    order, out = levels_of(data, own, levels), [""] * data.count
    if (lost := unnamed(data, own, order)).any():
        more = ", ".join(repr(text_of(v)) for v in data.keep(lost).codes(own)[1][:5])
        raise InputError(
            f"levels=: {own} also holds {more}. Name all values, or choose rows with "
            "where=."
        )
    for level in order:
        for i in np.flatnonzero(level.mask):
            if out[i]:
                raise InputError(
                    f"levels=: a value of {own} is in {out[i]!r} and in "
                    f"{level.label!r}. A result has only one name."
                )
            out[i] = level.label
    if "" in out:
        raise InputError(
            f"by=: the row {label[out.index('')]!r} has no value in {own}. Fill it in, "
            "or choose rows with where=."
        )
    names = [v.label for v in order]
    gone = [v for v in names if levels and v not in out]
    return [v for v in names if v in out], out, gone


def _no_result(
    items: Sequence[Item], panels: Sequence[str], gone: Sequence[str]
) -> str:
    """Names the lines that stay empty in a row with other results."""
    names = iter(_places(items))
    lost = [*gone]
    for own in _rows(items):
        name = next(names)
        for panel in panels:
            if any(panel in i.found for i in own):
                where = f" ({panel})" if panel else ""
                lost += [f"{name}, {i.by}{where}" for i in own if panel not in i.found]
    if len(lost) > 5:
        lost = [*lost[:4], f"and {len(lost) - 4} more"]
    return f"No result: {'; '.join(lost)}." if lost else ""


def _p_values(data: Data, column: str) -> tuple[list[str], list[float | None]]:
    """As the user wrote them. Numbers are printed as in the tables."""
    texts, numbers = [], []
    for v in data.values(column):
        number = isinstance(v, int | float) and not isinstance(v, bool) and v == v
        texts.append(
            p_value(float(v), ".3f") if number else "" if v is None or v != v
            else text_of(v)
        )  # fmt: skip
        numbers.append(float(v) if number else None)
    return texts, numbers


def _check(
    data: Data, found: Mapping[str, str], y: Floats, a: Floats, b: Floats
) -> None:
    wrong = (a > b) | (y < a) | (y > b)
    if wrong.any():
        i = int(np.flatnonzero(wrong)[0])
        name = text_of(data.values(found["label"])[i])
        raise InputError(
            f"forest(): the estimate of {name!r}, {y[i]:g}, does not lie between "
            f"its limits, {a[i]:g} and {b[i]:g}."
        )


def _estimate(point: Point, decimals: int) -> str:
    if point[0] != point[0]:
        return "NE"
    a, b, c = (
        "NE" if v != v else "\N{INFINITY}" if np.isinf(v) else rounded(v, decimals)
        for v in point
    )
    return f"{a} ({b}, {c})"


# ---- from a table of this package

Key = tuple[str, str | None, str]
Lookup = dict[tuple[Key, str], Found]


def _from_result(result: Result, decimals: int | None, measure: str | None) -> Sheet:
    """The rows as the table prints them, with the raw numbers behind each."""
    board = result._board
    effects = [c for c in board.columns if c.role == "effect"]
    compared = "subgroups" not in board.tables
    if not compared:
        lookup = _of_subgroups(board)
    elif any(r.get("table") == "effects" for r in board.numbers):
        lookup = _of_model(board)
    elif rows := board.tables.get("comparisons", {}).get("rows"):
        if any(r["level"] is None for r in rows):
            return _of_comparisons(result, 2 if decimals is None else decimals, measure)
        lookup = _of_levels(rows)
    else:
        raise InputError(
            "forest(): this table has no estimate with an interval. Add "
            ".compare(...) first."
        )
    measures = dict.fromkeys(f.measure for f in lookup.values())
    if len(measures) > 1:
        raise InputError(
            f"forest(): this table has {' and '.join(measures)}. A figure shows one "
            "of them: write one measure= in .compare()."
        )
    name = next(iter(measures), "Estimate")
    if decimals is not None:
        word = "ratio" if name.endswith("ratio") else "difference"
        raise InputError(
            "forest(): this table has its texts already. Instead of decimals= write "
            f'.precision({word}=".{decimals}f") before .plot().'
        )
    name = name[:1].upper() + name[1:]
    several = len(effects) > 1
    names = {c.key: _panel_name(c) if several else "" for c in effects}
    left = {_column_key(c): c for c in board.columns if c.role in ("group", "count")}
    right = {
        c.key: {"estimate": c} | {
            "p for interaction" if p.key.startswith("p for interaction") else "p": p
            for p in board.columns if p.role == "p" and _belongs(p, c)
        }
        for c in effects
    }  # fmt: skip
    amount = _amounts(board)
    items, above = [], ""
    for row in board.rows:
        heading = row.kind in ("heading", "outer", "block")
        above = row.label if heading else above if row.indent else ""
        key = _key(row, compared)
        item = Item(
            row.label, row.indent, heading, group=above,
            cells={
                (panel, k): row.cells.get(c.key, "")
                for panel in names.values() for k, c in left.items()
            },
        )  # fmt: skip
        for c in effects:
            panel = names[c.key]
            for k, column in right[c.key].items():
                item.cells[panel, k] = row.cells.get(column.key, "")
                if test := _test_behind(board, row, column):
                    item.tests[panel, k] = test
            found = lookup.get((key, panel)) or lookup.get((key, _panel_name(c)))
            if found is not None:
                item.found[panel] = found
            size = amount.get((key, _panel_name(c)))
            if size is not None:
                item.weight[panel] = size
        item.overall = "subgroups" in board.tables and row.block == row.label
        items.append(item)
    drawn = sum(len(i.found) for i in items)
    if drawn != len(lookup):
        raise SummaryError(
            f"forest(): the table has {len(lookup)} estimates, but {drawn} were found "
            "in its rows. This is a mistake in tabsummary. Please report it."
        )
    # The means of a table say nothing here, if only percentages are compared.
    empty = {i.group for i in items if i.indent} - {i.group for i in items if i.found}
    items = [i for i in items if (i.label if i.heading else i.group) not in empty]
    versus = {f.versus for f in lookup.values()}
    heads = {
        names[k]: {
            word: _head(c, name) if word == "estimate" else c.label
            for word, c in v.items()
        }
        for k, v in right.items()
    }
    label = name
    if several and len(versus) == 1 and None not in versus:
        label = f"{name} against {versus.pop()}"
    elif len(effects) == 1:
        said = effects[0].label.split("\n")
        said = [v for v in said if not v.startswith((name, "("))]
        label = f"{name} ({' '.join(said)})" if said else name
    return Sheet(
        items, {k: c.label for k, c in left.items()}, heads, name,
        stub="Subgroup" if "subgroups" in board.tables else board.stub,
        notes=result.notes, label=label,
    )  # fmt: skip


def _interval_note(board: Board, notes: Sequence[str]) -> list[str]:
    """The figure draws the interval also if the table does not print it."""
    rows = board.tables.get("comparisons", {}).get("rows", ())
    how = {(r["confidence"], r["conf_method"]) for r in rows if r["conf_method"]}
    if len(how) != 1 or any(" interval" in n for n in notes):
        return []
    ((level, method),) = how
    return [f"{ci(level)}: {_interval(method)}."]


def _column_key(column: Column) -> str:
    """How `.text_columns` calls a column at the left."""
    if column.group is not None:
        return ", ".join(column.group.names)
    return " ".join(column.label.split())


def _head(column: Column, measure: str) -> str:
    """Two groups that are compared stand at the axis, and not in the heading."""
    if column.ref is None:
        return column.label
    last = column.label.split("\n")[-1]
    return f"{measure}\n{last}" if last.startswith("(") else measure


def _key(row: Row, compared: bool) -> Key:
    """What the numbers behind a row are called."""
    if compared and row.source is not None:
        return row.source.column, row.source.level, row.source.within
    return row.block, row.label, ""


def _test_behind(board: Board, row: Row, column: Column) -> Mapping[str, Any] | None:
    """The number that is printed in this cell, if it is a p-value of a test."""
    if column.role != "p" or not row.cells.get(column.key):
        return None
    inner = column.key.startswith("p for interaction")
    source = row.source
    name = row.block if inner else source.column if source else ""
    within = source.within or "" if source and not inner else ""
    for r in board.numbers:
        pair = f"{r['group']} and {r['versus']}"
        if (
            r.get("table") == ("interaction" if inner else "p_values")
            and (r["column"], r["within"] or "") == (name, within)
            and (within or r["level"] in (None, source and source.level, row.label))
            and (r["versus"] is None or column.key.partition(", ")[2] in ("", pair))
        ):
            return r
    return None


def _panel_name(column: Column) -> str:
    if column.spanners:
        return column.spanners[-1]
    return ", ".join(column.group.names) if column.group else ""


def _belongs(p: Column, effect: Column) -> bool:
    if p.spanners or effect.spanners:
        return p.spanners == effect.spanners
    if p.group is None and effect.group is not None and effect.ref is not None:
        # The p-value of these two groups. One of all groups has the key "p".
        return p.key.startswith(f"p, {effect.group.key} and {effect.ref.key}")
    if p.group is None or effect.group is None:
        return p.group is effect.group
    return p.group.names == effect.group.names


def _found(row: Mapping[str, Any]) -> Found:
    """One row of ``.tables`` with a comparison."""
    low, y, high = (_float(row[k]) for k in ("conf_low", "estimate", "conf_high"))
    p = row.get("p_value")
    return Found(
        (y, low, high), row["measure"], row["group"], row["reference"],
        row.get("conf_method"), None if p is None else float(p),
    )  # fmt: skip


def _of_subgroups(board: Board) -> Lookup:
    out = {
        ((r["column"] or r["label"], r["label"], ""), r["group"]): _found(r)
        for r in board.tables["subgroups"]["rows"]
    }
    if len({g for _, g in out}) == 1:
        out = {(key, ""): v for (key, _), v in out.items()}
    return out


def _of_levels(rows: Sequence[Mapping[str, Any]]) -> Lookup:
    """Comparisons of categories: each row of the table has its own."""
    several = len({r["group"] for r in rows}) > 1
    return {
        ((r["column"], r["level"], r["within"]), r["group"] if several else ""):
        _found(r) for r in rows
    }  # fmt: skip


def _of_model(board: Board) -> Lookup:
    """The rows of numbers come in threes: the estimate and its limits.

    The group is the part of the table: ``"Alone"``, ``"Together"``.
    """
    parts: dict[tuple[Key, str], dict[str, Mapping[str, Any]]] = {}
    for r in board.numbers:
        if r.get("table") == "effects":
            key = (r["column"], r["level"], r["within"]), r["group"]
            parts.setdefault(key, {})[r["statistic"]] = r
    out: Lookup = {}
    for key, rows in parts.items():
        for name in rows:
            if f"{name} ci low" in rows:
                y, low, high = (
                    _float(rows[f"{name}{k}"]["value"])
                    for k in ("", " ci low", " ci high")
                )
                p = rows.get("p", {}).get("value")
                out[key] = Found((y, low, high), name, method=rows[name].get("method"),
                                 p=None if p is None else float(p))  # fmt: skip
    return out


def _float(value: Any) -> float:
    return float("nan") if value is None else float(value)


def _amounts(board: Board) -> dict[tuple[Key, str], float]:
    """How many subjects are behind each row."""
    if "subgroups" not in board.tables:
        return {}
    return {
        ((r["column"] or r["label"], r["label"], ""), r["group"]):
        _float(r["n_group"]) + _float(r["n_reference"])
        for r in board.tables["subgroups"]["rows"]
    }  # fmt: skip


def _of_comparisons(result: Result, decimals: int, only: str | None) -> Sheet:
    """One row for each comparison, if the table has no rows of its own for them."""
    rows = result._board.tables["comparisons"]["rows"]
    if any(r["level"] for r in rows):
        raise InputError(
            "forest(): this table compares means and percentages, and they cannot "
            'share an axis. Write .compare(of="...") with the columns of one kind.'
        )
    if only is not None and only.casefold() in {r["measure"] for r in rows}:
        rows = [r for r in rows if r["measure"] == only.casefold()]
    measures = dict.fromkeys(r["measure"] for r in rows)
    if len(measures) > 1:
        raise InputError(
            f"forest(): this table has {' and '.join(measures)}. A figure shows one "
            f'of them: write measure="{next(iter(measures))}".'
        )
    sources = [row.source for row in result._board.rows if row.source is not None]
    texts = {s.column: s.label for s in sources if s.label}

    def label(column: str) -> str:
        return texts.get(column) or result._ask.data.label(column)

    parts, stub = _names_of_parts(result, dict.fromkeys(r["within"] for r in rows))
    pairs = dict.fromkeys((r["group"], r["reference"]) for r in rows)
    topics = dict.fromkeys((r["within"] or "", r["column"]) for r in rows)
    columns = [*dict.fromkeys(r["column"] for r in rows)]
    several = len(columns) > 1 and any(part for part, _ in topics)
    if several:  # a heading for each column, and its parts below
        rows = sorted(rows, key=lambda r: columns.index(r["column"]))
    items: dict[Any, Item] = {}
    out: list[Item] = []
    heads: dict[str, dict[str, str]] = {}
    seen = set()
    measure = next(iter(measures))
    title = measure[:1].upper() + measure[1:]
    for r in rows:
        pair = f"{r['group']} against {r['reference']}"
        topic = r["within"] or "", r["column"]
        name = parts.get(topic[0], topic[0]) or label(r["column"])
        above = label(r["column"]) if several else ""
        panel = pair if len(pairs) > 1 else ""
        if len(topics) == 1:
            name, above, panel = pair, "", ""
        if above and above not in seen:
            seen.add(above)
            out.append(Item(above, heading=True))
        key = (topic, name)
        if key not in items:
            items[key] = Item(name, int(bool(above)), group=above)
            out.append(items[key])
        found = _found(r)
        items[key].found[panel] = found
        items[key].cells[panel, "estimate"] = _estimate(found.point, decimals)
        heads[panel] = {"estimate": f"{title}\n({100 * r['confidence']:g}% CI)"}
    if len(topics) == 1 or several:
        stub = ""  # the rows, or the headings above them, are no blocks or visits
    alone = len(pairs) == 1 and len(topics) > 1
    group, reference = next(iter(pairs))
    return Sheet(
        out, {}, heads, title, notes=[*result.notes], stub=stub,
        label=f"{title}, {group} against {reference}" if alone else title,
    )  # fmt: skip


def _names_of_parts(
    result: Result, texts: Iterable[str | None]
) -> tuple[dict[str, str], str]:
    """``{"HOUR = 1": "1"}`` and the heading above the names, as in the table."""
    ask = result._ask
    time = ask.options["time"] if ask.name == "over_time" else []
    names = [*ask.within, *([time] if isinstance(time, str) else time)]
    form = re.compile(", ".join(f"{re.escape(n)} = (.*)" for n in names), re.S)
    found = {t: form.fullmatch(t) for t in texts if t}
    labels = [ask.block_labels.get(n) or ask.data.label(n) for n in names]
    parts = {t: ", ".join(m.groups()) for t, m in found.items() if m}
    return parts, ", ".join(labels) if parts else ""


# ---- what the figure shows


def _spec(sheet: Sheet, data: Data, line: float | None, favors: Any) -> Spec:
    name = sheet.measure.casefold()
    zero = "difference" in name or name.startswith("log ")
    if line is None:
        line = 0.0 if zero else 1.0
    log = line > 0 and (line == 1 or ("ratio" in name and not zero))
    points = [f.point for i in sheet.items for f in i.found.values()]
    if log and any(v < 0 for p in points for v in p):
        raise InputError(
            "forest(): an estimate or a limit is below 0, so these are no ratios. For "
            "differences write line=0."
        )
    if favors is not None and (isinstance(favors, str) or len(favors) != 2):
        raise InputError('favors=: write two texts, ("Drug better", "Placebo better").')
    inside = [v for p in points for v in p if np.isfinite(v) and (v > 0 or not log)]
    count = len(sheet.by)
    for at, own in enumerate(_rows(sheet.items)):
        for i in own:
            k = sheet.by.index(i.by) - (count - 1) / 2 if i.by else 0.0
            i.place = at + k * _step(count)
    rows = max(len(_rows(sheet.items)), 1)
    x = Axis(
        sheet.label or sheet.measure, low=min([line, *inside]),
        high=max([line, *inside]), log=log, doubling=log, most=6,
        zero=log and any(v == 0 for p in points for v in p),
    )  # fmt: skip
    y = Axis(kind="none", low=-0.5, high=rows - 0.5, exact=True, reverse=True,
             names=_places(sheet.items))  # fmt: skip
    weights = [w for i in sheet.items for w in i.weight.values() if w == w]
    largest = max(weights, default=0.0)
    corners = tuple(zip(("left", "right"), map(str, favors or ()), strict=False))
    out = [
        Panel(panel, _marks(sheet, panel, largest, line), x, y, _columns(sheet, panel),
              rows, corners=corners, middle=line)
        for panel in sheet.right
    ]  # fmt: skip
    notes = [PartNote("points", "The size of the {symbols} increases with "
                      f"{sheet.amount}.", "markersize")] if largest else []  # fmt: skip
    many = len(points)
    names = sheet.by or dict.fromkeys(i.label for i in sheet.items if i.found)
    alone = "this figure has one result in each row, so there is nothing to explain. "
    return Spec(
        "forest", parts_of("forest"), tuple(out),
        groups=tuple(names), legend_title=sheet.title,
        entries=tuple(Entry(g, "points", g, {"color": s.line, "marker": s.marker})
                      for g, s in styles(sheet.by).items()),
        needs={} if sheet.by else {"legend": f"{alone}by= puts several into a row."},
        notes=tuple(sheet.notes), part_notes=tuple(notes),
        alt=f"Forest plot of {sheet.measure}, {many} estimate{'s' * (many != 1)}",
        numbers=tuple(_numbers(sheet)), statistics=tuple(_statistics(sheet)),
        data=data, refs=(Ref("x", (line,), key="reflines-0",
                             own={"color": INK, "linestyle": "solid"}),),
    )  # fmt: skip


def _places(items: Sequence[Item]) -> tuple[str, ...]:
    """What ``add_text(y=)`` takes: "Women", or "Smoker, Yes" if "Yes" occurs twice."""
    rows = [own[0] for own in _rows(items)]
    many = Counter(i.label for i in rows)
    return tuple(
        f"{i.group}, {i.label}" if many[i.label] > 1 and i.indent else i.label
        for i in rows
    )


def _rows(items: Sequence[Item]) -> list[list[Item]]:
    """The results that stand in one row. Without ``by=`` each has its own."""
    out: list[list[Item]] = []
    for i in items:
        if i.by and out and out[-1][0].by and i.by not in [v.by for v in out[-1]]:
            out[-1].append(i)
        else:
            out.append([i])
    return out


def _step(count: int) -> float:
    """Between two of so many things in a row, where the height of the row is 1."""
    return MORE / (1 + MORE * (count - 1))


def _marks(sheet: Sheet, panel: str, largest: float, line: float) -> tuple[Mark, ...]:
    lines, signs, look = [], [], styles(sheet.by)
    if not any(i.found for i in sheet.items):
        at = np.array([line]), np.array([0.0])
        return (Mark("data_labels", "text", *at, texts=("No values",)),)
    for item in sheet.items:
        found = item.found.get(panel)
        if found is None or found.point[0] != found.point[0]:
            continue
        y, group = np.array([item.place]), item.by or item.label
        middle, low, high = (np.array([v]) for v in found.point)
        name = f"{item.group}, {item.label}" if item.indent else item.label
        name = f"{name}, {item.by}" if item.by else name
        tip = f"{name}: {item.cells.get((panel, 'estimate'), '')}"
        style = look.get(item.by)
        own = {"color": style.line if style else INK, "linewidth": 1.1}
        if low[0] == low[0] and high[0] == high[0]:
            lines.append(Mark("intervals", "segments", low, y, high, y, group, own,
                              tip=tip))  # fmt: skip
        size = _size(item.weight.get(panel, float("nan")), largest)
        sign = {"marker": "D" if item.overall else "s", "color": LINES[0],
                "markersize": size}  # fmt: skip
        if style:
            sign |= {"marker": style.marker, "color": style.line}
        signs.append(Mark("points", "points", middle, y, group=group, own=sign,
                          tip=tip))  # fmt: skip
    return (*lines, *signs)


def _size(weight: float, largest: float) -> float:
    if weight != weight or not largest:
        return 5.5
    return float(3.5 + 4.5 * np.sqrt(weight / largest))


def _columns(sheet: Sheet, panel: str) -> tuple[TextColumn, ...]:
    items, rows = sheet.items, _rows(sheet.items)
    names = [own[0] for own in rows]
    bold = [i.heading or i.overall for i in names]
    out = [
        TextColumn(sheet.stub, [i.label for i in names], range(len(rows)), "left",
                   "left", bold, [i.indent for i in names], "label", first=True,
                   once=True)
    ]  # fmt: skip
    for k, head in sheet.left.items():
        by_row = [
            [i.cells[q, k] for q in sheet.right if (q, k) in i.cells] for i in items
        ]
        once = all(len(set(v)) < 2 for v in by_row)
        found = {
            id(i): v[0] if once else i.cells[panel, k]
            for i, v in zip(items, by_row, strict=True)
            if (v and once) or (panel, k) in i.cells
        }
        texts: list[tuple[str, float, str]] = []
        for at, own in enumerate(rows):
            some = [(found[id(i)], i.place, i.by) for i in own if id(i) in found]
            if len({text for text, _, _ in some}) == 1:  # the same for all results
                some = [(some[0][0], at, "")]
            texts += some
        out.append(_column(head, texts, k, once=once))
    out += [
        _column(head, [(i.cells.get((panel, k), ""), i.place, i.by) for i in items], k,
                side="right")
        for k, head in sheet.right[panel].items()
    ]  # fmt: skip
    return tuple(out)


def _column(
    head: str, cells: Sequence[tuple[str, float, str]], key: str, **more: Any
) -> TextColumn:
    """``cells``: each text with its place and its result."""
    texts, at, by = zip(*cells, strict=True) if cells else ((), (), ())
    return TextColumn(head, texts, at, key=key, groups=by, **more)


def _numbers(sheet: Sheet) -> list[dict[str, Any]]:
    return [
        {
            "panel": panel, "heading": i.group if i.indent else "", "label": i.label,
            **({"group": i.by} if sheet.by else {}),
            "estimate": i.found[panel].point[0], "low": i.found[panel].point[1],
            "high": i.found[panel].point[2], "weight": i.weight.get(panel),
        }
        for panel in sheet.right for i in sheet.items if panel in i.found
    ]  # fmt: skip


def _statistics(sheet: Sheet) -> list[dict[str, Any]]:
    out = []
    for panel in sheet.right:
        for i in sheet.items:
            values: list[tuple[str, Any, str, Any, Any, Any]] = []
            if f := i.found.get(panel):
                name, text = sheet.measure.lower(), i.cells.get((panel, "estimate"), "")
                values += [
                    (name + end, v, text, f.group, f.versus, f.method)
                    for end, v in zip(("", " ci low", " ci high"), f.point, strict=True)
                ]
                if f.p is not None and (panel, "p") not in i.tests:
                    known = "" if f.p != f.p else p_value(f.p, ".3f")
                    shown = i.cells.get((panel, "p"), known)
                    values.append(("p", f.p, shown, f.group, f.versus, None))
            values += [  # a test may stand in the heading, without an estimate
                (k, r["value"], r["text"], r["group"], r["versus"], r["method"])
                for (where, k), r in i.tests.items()
                if where == panel
            ]
            out += [
                {
                    "panel": panel, "heading": i.group if i.indent else "",
                    "label": i.label, "group": i.by or group, "statistic": statistic,
                    "value": value, "text": shown, "versus": versus, "method": method,
                }
                for statistic, value, shown, group, versus, method in values
            ]  # fmt: skip
    return out
