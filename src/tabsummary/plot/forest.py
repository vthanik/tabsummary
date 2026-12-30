"""Estimates with their intervals, one in each row, beside a table of the same rows."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._board import Board, Column, Row
from .._data import Data, Floats, is_frame, text_of
from .._errors import InputError, SummaryError, nearest
from .._result import Result
from ._base import (
    SIZE,
    WIDE,
    Draft,
    Figure,
    TextColumn,
    columns_beside,
    figure,
    put,
    wrapped,
)
from ._colors import INK, LINES, STRIPE, check_colors

ROW = 0.235
"""Height of a row in inches."""
PLOT = 150.0
"""Least width of the plot, in points."""
LABEL = 200.0
"""A longer name of a row takes a second line. In points."""
FOUND = {
    "label": ("label", "level", "group"),
    "estimate": ("estimate",),
    "low": ("conf_low",),
    "high": ("conf_high",),
}
"""Names of columns in our own ``.tables``. They need not be said."""


@dataclass
class Item:
    """One row of the figure."""

    label: str
    indent: int = 0
    heading: bool = False
    overall: bool = False
    left: list[str] = field(default_factory=list)
    group: str = ""
    points: dict[str, tuple[float, float, float]] = field(default_factory=dict)
    """For each panel: estimate, low, high."""
    right: dict[str, list[str]] = field(default_factory=dict)
    weight: dict[str, float] = field(default_factory=dict)


@dataclass
class Sheet:
    """All rows, and the headings of the columns."""

    items: list[Item]
    heads_left: list[str]
    heads_right: dict[str, list[str]]
    """For each panel."""
    measure: str
    stub: str = ""
    notes: Sequence[str] = ()
    amount: str = "the number of subjects"
    """What the size of a square shows."""


@figure(
    "id", "by", "out_of", "levels", "pool", "total", "marks", "numbers_below",
    "per_page", "legend", "y_axis", "y_lines", "panel_columns",
)  # fmt: skip
def forest(
    data: IntoDataFrame | Result | None = None,
    *,
    label: str | None = None,
    estimate: str | None = None,
    low: str | None = None,
    high: str | None = None,
    heading: str | None = None,
    overall: str | Sequence[str] | None = None,
    left_columns: str | Sequence[str] | Mapping[str, str] | None = None,
    right_columns: str | Sequence[str] | Mapping[str, str] | None = None,
    weight: str | None = None,
    measure: str | None = None,
    line: float | None = None,
    favors: Sequence[str] | None = None,
    decimals: int | None = None,
    confidence: float | None = None,
    **words: Any,
) -> Figure:
    """Draw a forest plot of estimates and their confidence intervals.

    Each row shows an estimate, its interval and the printed numbers. An arrow marks an
    interval that extends beyond the axis. To shorten very long intervals, set
    ``x_axis={"min": 0.1, "max": 10}``.

    Args:
        data: The estimates, in one of two forms:
            - A table of this package with estimates: after ``.compare()`` or
              ``.subgroups()``, or from ``ts.model``. ``table.plot()`` does the same.
              Rows, numbers and headings come from the table. You can still use
              ``measure``, ``line``, ``favors`` and the parameters shared by all
              figures. The other parameters of this page raise an error.
            - A data frame with one row for each estimate. Name its columns in
              ``label``, ``estimate``, ``low`` and ``high``.
        label: Column with the row labels, such as "Women". Default: the column
            ``label``, ``level`` or ``group``. If a label occurs twice, ``heading`` or
            ``panels`` must tell the rows apart.
        estimate: Column with the estimate, such as the hazard ratio, as a number and
            not as text. An empty cell is shown as "NE" (not estimable). Default: the
            column ``estimate``.
        low: Column with the lower confidence limit. Default: the column ``conf_low``.
        high: Column with the upper confidence limit. Default: the column ``conf_high``.
            An estimate outside its limits raises an error that names the row.
        heading: Column that groups the rows, such as "Sex" for "Women" and "Men", for
            example ``heading="part"``. Each new value is shown as a bold heading with
            its rows indented below it. Rows with the same heading must follow each
            other: sort the data by this column first. A row with an empty cell has no
            heading, for example the row with all subjects.
        overall: Label of the row with the overall estimate, or a list of labels, for
            example ``overall="All patients"``. It is drawn as a diamond with a bold
            label, other rows as squares. A table with ``.subgroups()`` has its diamond
            already.
        left_columns: Further columns of your data between the labels and the plot,
            printed as they are. For example ``{"patients": "Patients"}``.
        right_columns: Further columns at the right of the printed estimates, written in
            the same way: ``{"p": "p-value"}``. Format the values in your data first.
        weight: Column that sets the size of the squares, such as the number of subjects
            or events, for example ``weight="patients"``. Default: squares of equal
            size. A table with ``.subgroups()`` uses the number of subjects.
        measure: Name of the estimate, for example ``measure="Hazard ratio"``. It labels
            the axis and the printed numbers. Default: the measure of the table, or
            "Estimate". A name with "difference" places the reference line at 0. Any
            other name gives a log axis with the line at 1, so a change or a slope also
            needs ``line=0``.
        line: Position of the reference line for no effect: 1 for a ratio, 0 for a
            difference. Default: 0 if ``measure`` contains "difference", otherwise 1.
            With 1, the axis is logarithmic.
        favors: Two labels with arrows below the axis, for the left and the right of the
            line. For example, ``favors=["New drug", "Chemotherapy"]`` prints "Favors
            New drug" at the left. Check the direction: a hazard ratio of death below 1
            favors the new drug, a response ratio below 1 does not.
        decimals: Number of decimals of the printed estimates and limits. Default: 2. A
            table of this package keeps its own format, set with ``.precision()``.
        confidence: Confidence level of your limits, for the heading only. For example,
            ``confidence=0.90`` prints "90% CI". Nothing is calculated. For a table of
            this package, set it when you make the table.
        **words: Parameters that all figures share, such as ``id``, ``by``, ``where``
            and ``colors``. ``help()`` lists those that this figure accepts.

    Returns:
        A `Figure`. Use ``.save()`` to write a file and ``.numbers`` to get the values
        drawn.

    Raises:
        InputError: ``data`` lacks a column, an estimate lies outside its limits, or a
            parameter does not apply to a finished table.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> table = pd.DataFrame(
        ...     {
        ...         "sex": ["Women", "Men"], "hr": [0.62, 0.81],
        ...         "from": [0.41, 0.55], "to": [0.94, 1.19],
        ...     }
        ... )
        >>> plot = ts.plot.forest(
        ...     table, label="sex", estimate="hr", low="from", high="to",
        ...     measure="Hazard ratio", favors=["Drug", "Placebo"],
        ... )
        >>> list(plot.numbers["estimate"])
        [0.62, 0.81]
    """
    names = {
        "label": label, "estimate": estimate, "low": low, "high": high,
        "heading": heading, "weight": weight,
    }  # fmt: skip
    if isinstance(data, Result):
        more = {
            "overall": overall, "left_columns": left_columns,
            "right_columns": right_columns,
        }  # fmt: skip
        said = [k for k, v in (names | more).items() if v is not None]
        said += [k for k in ("where", "panels", "labels") if words.get(k) is not None]
        if said:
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
        sheet = _from_result(data, decimals, measure)
        source = data._ask.data
    else:
        if not is_frame(data):
            raise InputError(
                "forest(): give a table with one row for each estimate, or a table "
                "with .compare()."
            )
        source = Data(data, words.get("labels"))
        source = source.keep(source.where(words.get("where")))
        sheet = _from_frame(
            source, names, words.get("panels"), left_columns, right_columns,
            measure or "Estimate", 2 if decimals is None else decimals, overall,
            words.get("decimal_mark") or ".",
            f"{100 * (0.95 if confidence is None else confidence):g}% CI",
        )  # fmt: skip
    if measure is not None:
        sheet.measure = measure
    return _draw(sheet, source, line, favors, words)


# ---- reading


def _from_frame(
    data: Data, names: Mapping[str, str | None], panels: str | None, left: Any,
    right: Any, measure: str, decimals: int, overall: Any, mark: str,
    interval: str,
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
    label = [text_of(v) if v is not None else "" for v in data.values(found["label"])]
    group = [""] * data.count
    if "heading" in found:
        group = [
            text_of(v) if v is not None else "" for v in data.values(found["heading"])
        ]
    panel = [""] * data.count
    if panels is not None:
        panel = [text_of(v) for v in data.values(data.need(panels, "panels="))]
    size = data.floats(found["weight"], "weight=") if "weight" in found else None
    if size is not None and (size < 0).any():
        raise InputError("weight=: an amount is negative.")
    whole = {overall} if isinstance(overall, str) else set(overall or ())
    if lost := whole - set(label):
        one = sorted(lost)[0]
        raise InputError(
            f"overall=: no row has the name {one!r}. {nearest(one, label, 'There are')}"
        )
    heads_left, texts_left = _texts(data, left, "left_columns=")
    heads_right, texts_right = _texts(data, right, "right_columns=")
    draft = Draft("forest", {"decimal_mark": mark})
    items: dict[tuple[str, str], Item] = {}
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
            items[key] = Item(
                label[i], int(bool(group[i])), overall=label[i] in whole,
                left=[t[i] for t in texts_left], group=group[i],
            )  # fmt: skip
            out.append(items[key])
        item = items[key]
        if panel[i] in item.points:
            raise InputError(
                f"forest(): there are two rows {label[i]!r}. Name the column that "
                "tells them apart with heading= or panels=."
            )
        item.points[panel[i]] = (float(y[i]), float(a[i]), float(b[i]))
        text = _estimate(draft, item.points[panel[i]], decimals)
        item.right[panel[i]] = [text, *(t[i] for t in texts_right)]
        if size is not None:
            item.weight[panel[i]] = float(size[i])
    heads = [f"{measure}\n({interval})", *heads_right]
    sheet = Sheet(out, heads_left, {p: heads for p in dict.fromkeys(panel)}, measure)
    if "weight" in found:
        sheet.amount = f"the value of {data.label(found['weight'])}"
    return sheet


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


def _texts(data: Data, said: Any, word: str) -> tuple[list[str], list[list[str]]]:
    if said is None or said is False:
        return [], []
    if isinstance(said, str):
        said = [said]
    if not isinstance(said, Mapping):
        said = {name: data.label(name) for name in said}
    texts = [
        ["" if v is None else text_of(v) for v in data.values(data.need(name, word))]
        for name in said
    ]
    return [str(v) for v in said.values()], texts


def _estimate(draft: Draft, point: tuple[float, float, float], decimals: int) -> str:
    if point[0] != point[0]:
        return "NE"
    texts = [
        "NE" if v != v else "\N{INFINITY}" if np.isinf(v) else draft.number(v, decimals)
        for v in point
    ]
    between = "; " if draft.mark == "," else ", "
    return f"{texts[0]} ({texts[1]}{between}{texts[2]})"


def _from_result(result: Result, decimals: int | None, measure: str | None) -> Sheet:
    """The rows as the table prints them, with the raw numbers behind each."""
    board = result._board
    effects = [c for c in board.columns if c.role == "effect"]
    compared = False
    if "subgroups" in board.tables:
        lookup = _of_subgroups(board)
    elif any(r.get("table") == "effects" for r in board.numbers):
        lookup, compared = _of_model(board), True
    elif rows := board.tables.get("comparisons", {}).get("rows"):
        if any(r["level"] is None for r in rows):
            return _of_comparisons(result, 2 if decimals is None else decimals, measure)
        lookup, compared = _of_levels(rows), True
    else:
        raise InputError(
            "forest(): this table has no estimate with an interval. Add "
            ".compare(...) first."
        )
    measures = dict.fromkeys(m for m, _ in lookup.values())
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
    several = len(effects) > 1
    names = {c.key: _panel_name(c) if several else "" for c in effects}
    left = [c for c in board.columns if c.role in ("group", "count")]
    right = {
        c.key: [c, *(p for p in board.columns if p.role == "p" and _belongs(p, c))]
        for c in effects
    }
    amount = _amounts(board)
    items, above = [], ""
    for row in board.rows:
        heading = row.kind in ("heading", "outer", "block")
        above = row.label if heading else above if row.indent else ""
        key = _key(row, compared)
        item = Item(
            row.label, row.indent, heading,
            left=[row.cells.get(c.key, "") for c in left], group=above,
        )  # fmt: skip
        for c in effects:
            item.right[names[c.key]] = [row.cells.get(k.key, "") for k in right[c.key]]
            point = lookup.get((key, names[c.key] if several else ""))
            point = point or lookup.get((key, _panel_name(c)))
            if point is not None:
                item.points[names[c.key]] = point[1]
            size = amount.get((key, _panel_name(c)))
            if size is not None:
                item.weight[names[c.key]] = size
        item.overall = "subgroups" in board.tables and row.block == row.label
        items.append(item)
    drawn = sum(len(i.points) for i in items)
    if drawn != len(lookup):
        raise SummaryError(
            f"forest(): the table has {len(lookup)} estimates, but {drawn} were found "
            "in its rows. This is a mistake in tabsummary. Please report it."
        )
    # The means of a table say nothing here, if only percentages are compared.
    empty = {i.group for i in items if i.indent} - {i.group for i in items if i.points}
    items = [i for i in items if (i.label if i.heading else i.group) not in empty]
    heads = {
        names[k]: [_head(c, k == c.key and several) for c in v]
        for k, v in right.items()
    }
    return Sheet(
        items, [c.label for c in left], heads, name[:1].upper() + name[1:],
        stub="Subgroup" if "subgroups" in board.tables else board.stub,
        notes=board.notes,
    )  # fmt: skip


Key = tuple[str, str | None, str]
Lookup = dict[tuple[Key, str], tuple[str, tuple[float, float, float]]]


def _key(row: Row, compared: bool) -> Key:
    """What the numbers behind a row are called."""
    if compared and row.source is not None:
        return row.source.column, row.source.level, row.source.within
    return row.block, row.label, ""


def _panel_name(column: Column) -> str:
    if column.spanners:
        return column.spanners[-1]
    return ", ".join(column.group.names) if column.group else ""


def _belongs(p: Column, effect: Column) -> bool:
    if p.spanners or effect.spanners:
        return p.spanners == effect.spanners
    if p.group is None or effect.group is None:
        return p.group is effect.group
    return p.group.names == effect.group.names


def _head(column: Column, short: bool) -> str:
    """With panels, the group stands above its panel and not in each heading."""
    if not short or column.group is None:
        return column.label
    lines = column.label.split("\n")
    return "\n".join([lines[0], lines[-1]])


def _of_subgroups(board: Board) -> Lookup:
    out: Lookup = {}
    for r in board.tables["subgroups"]["rows"]:
        block = r["column"] or r["label"]
        point = tuple(_float(r[k]) for k in ("estimate", "conf_low", "conf_high"))
        out[(block, r["label"], ""), r["group"]] = (r["measure"], point)  # type: ignore[assignment]
    if len({g for _, g in out}) == 1:
        out = {(key, ""): v for (key, _), v in out.items()}
    return out


def _of_levels(rows: Sequence[Mapping[str, Any]]) -> Lookup:
    """Comparisons of categories: each row of the table has its own."""
    several = len({r["group"] for r in rows}) > 1
    out: Lookup = {}
    for r in rows:
        point = tuple(_float(r[k]) for k in ("estimate", "conf_low", "conf_high"))
        key = r["column"], r["level"], r["within"]
        out[key, r["group"] if several else ""] = (r["measure"], point)  # type: ignore[assignment]
    return out


def _of_model(board: Board) -> Lookup:
    """The rows of numbers come in threes: the estimate and its limits.

    The group is the part of the table: ``"Alone"``, ``"Together"``.
    """
    parts: dict[tuple[Key, str], dict[str, float]] = {}
    for r in board.numbers:
        if r.get("table") == "effects":
            key = (r["column"], r["level"], r["within"]), r["group"]
            parts.setdefault(key, {})[r["statistic"]] = _float(r["value"])
    out: Lookup = {}
    for key, values in parts.items():
        for name in values:
            if f"{name} ci low" in values:
                low, high = (values[k] for k in _limits(name))
                out[key] = name, (values[name], low, high)
    return out


def _limits(name: str) -> tuple[str, str]:
    return f"{name} ci low", f"{name} ci high"


def _float(value: Any) -> float:
    return float("nan") if value is None else float(value)


def _amounts(board: Board) -> dict[tuple[Key, str], float]:
    """How many subjects are behind each row."""
    if "subgroups" in board.tables:
        return {
            ((r["column"] or r["label"], r["label"], ""), r["group"]): _float(
                r["n_group"]
            )
            + _float(r["n_reference"])
            for r in board.tables["subgroups"]["rows"]
        }
    return {}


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
    draft = Draft("forest", {})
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
    heads: dict[str, list[str]] = {}
    seen = set()
    measure = next(iter(measures))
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
        point = tuple(_float(r[k]) for k in ("estimate", "conf_low", "conf_high"))
        items[key].points[panel] = point  # type: ignore[assignment]
        items[key].right[panel] = [_estimate(draft, point, decimals)]  # type: ignore[arg-type]
        level = f"{100 * r['confidence']:g}% CI"
        heads[panel] = [f"{measure[:1].upper()}{measure[1:]}\n({level})"]
    notes = list(result.notes)
    title = measure[:1].upper() + measure[1:]
    if len(topics) == 1 or several:
        stub = ""  # the rows, or the headings above them, are no blocks or visits
    return Sheet(out, [], heads, title, notes=notes, stub=stub)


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


# ---- drawing


def _draw(
    sheet: Sheet, data: Data, line: float | None, favors: Any,
    words: Mapping[str, Any],
) -> Figure:  # fmt: skip
    ratio = "ratio" in sheet.measure.casefold()
    ratio = ratio and not sheet.measure.casefold().startswith("log ")
    difference = "difference" in sheet.measure.casefold()
    if line is None:
        line = 0.0 if difference or sheet.measure.casefold().startswith("log ") else 1.0
    draft = Draft("forest", words, data, notes=sheet.notes)
    draft.legend_place = None
    said = draft.x.said
    if line > 0 and "scale" not in said and (ratio or line == 1):
        draft.x = replace(draft.x, scale="log")
    points = [p for item in sheet.items for p in item.points.values()]
    if draft.x.log and any(p[0] < 0 for p in points):
        raise InputError(
            "forest(): an estimate is below 0, so it cannot be a ratio. For "
            "differences write line=0."
        )
    chart = _Chart(sheet, draft, line, check_colors(
        words.get("colors"), list(dict.fromkeys(i.label for i in sheet.items))
    ))  # fmt: skip
    panels = list(sheet.heads_right) or [""]
    left = chart.left_columns()
    if words.get("size") is None:
        draft.size = chart.size(panels, left, favors)
    axes = draft.page(panels, columns=len(panels))
    limits = chart.limits(points)
    for i, (panel, ax) in enumerate(zip(panels, axes, strict=True)):
        chart.axis(ax, limits, favors)
        if i == 0:
            columns_beside(ax, "left", left, chart.y)
        chart.draw(ax, panel)
    chart.stripes(axes)
    if chart.cut:
        draft.note("Arrow = interval extends beyond the axis range.")
    if chart.lost:
        what = f"{chart.lost} estimate{'s' * (chart.lost != 1)}"
        draft.note(f"Not shown: {what} outside the axis range.")
    if any(i.weight for i in sheet.items):
        draft.note(f"The size of the squares increases with {sheet.amount}.")
    rows = len(points)
    alt = f"Forest plot of {sheet.measure}, {rows} estimate{'s' * (rows != 1)}"
    return draft.finish(chart.rows, alt)


class _Chart:
    def __init__(
        self, sheet: Sheet, draft: Draft, line: float, colors: Mapping[str, str]
    ) -> None:
        self.sheet, self.draft, self.line, self.colors = sheet, draft, line, colors
        self.labels = [
            "\n".join(wrapped(i.label, LABEL - 9 * i.indent, SIZE)) for i in sheet.items
        ]
        self.high = [1 + 0.62 * text.count("\n") for text in self.labels]
        self.whole = max(sum(self.high), 1.0)
        """Of all rows together. A row with one line has the height 1."""
        top = self.whole - np.cumsum([0.0, *self.high[:-1]])
        self.y = [float(v - h / 2) for v, h in zip(top, self.high, strict=False)]
        self.cut, self.lost = False, 0
        self.rows: list[dict[str, Any]] = []
        weights = [w for i in sheet.items for w in i.weight.values() if w == w]
        self.largest = max(weights, default=0.0)

    def left_columns(self) -> list[TextColumn]:
        items = self.sheet.items
        first = TextColumn(
            self.sheet.stub, self.labels, "left",
            [i.heading or i.overall for i in items], [i.indent for i in items],
        )  # fmt: skip
        more = [
            TextColumn(
                head, [self.draft.local(i.left[k]) if i.left else "" for i in items]
            )
            for k, head in enumerate(self.sheet.heads_left)
        ]
        return [first, *more]

    def right_columns(self, panel: str) -> list[TextColumn]:
        items = self.sheet.items
        return [
            TextColumn(
                head,
                [
                    self.draft.local(i.right[panel][k]) if panel in i.right else ""
                    for i in items
                ],
                "center",
            )
            for k, head in enumerate(self.sheet.heads_right.get(panel, []))
        ]

    def size(
        self, panels: Sequence[str], left: Sequence[TextColumn], favors: Any
    ) -> tuple[float, float]:
        """Wide enough for all texts and a plot that can be read."""
        gap = 13.0
        need = sum(c.width + gap for c in left) + 20
        for panel in panels:
            need += PLOT + sum(c.width + gap for c in self.right_columns(panel)) + 14
        heads = [*self.sheet.heads_left, *(h for v in self.sheet.heads_right.values()
                                           for h in v)]  # fmt: skip
        lines = max([1, *(h.count("\n") + 1 for h in heads)])
        high = self.whole * ROW + lines * SIZE * 1.25 / 72
        high += 0.62 + 0.18 * bool(favors) + 0.2 * (len(panels) > 1)
        return max(WIDE, need / 72), max(1.6, high)

    def limits(
        self, points: Sequence[tuple[float, float, float]]
    ) -> tuple[float, float]:
        """From the data, with the line of no effect inside and a little room."""
        log = self.draft.x.log
        values = [v for p in points for v in p if np.isfinite(v) and (v > 0 or not log)]
        low, high = min([self.line, *values]), max([self.line, *values])
        if log:
            low, high = np.log(low), np.log(high)
        room = 0.04 * (high - low) or 0.5
        low, high = low - room, high + room
        if log:
            low, high = np.exp(low), np.exp(high)
        return float(low), float(high)

    def axis(self, ax: Any, limits: tuple[float, float], favors: Any) -> None:
        low, high = limits
        self.draft.axis(ax, "x", low, high, self.sheet.measure, ends="data", most=6)
        ax.set(ylim=(0, self.whole), yticks=[])
        ax.spines["left"].set_visible(False)
        ax.patch.set_visible(False)
        ax.axvline(self.line, color=INK, lw=0.8, zorder=1.6)
        if favors is None:
            return
        if isinstance(favors, str) or len(favors) != 2:
            raise InputError('favors=: write two names, ["Drug", "Placebo"].')
        from matplotlib import rcParams

        down = rcParams["xtick.major.size"] + rcParams["xtick.major.pad"]
        down += SIZE * 1.2 + 9
        sides = (f"\N{LEFTWARDS ARROW} Favors {favors[0]}", "right", -6), (
            f"Favors {favors[1]} \N{RIGHTWARDS ARROW}", "left", 6,
        )  # fmt: skip
        for text, side, move in sides:
            put(ax, text, self.line, 0, move, -down, up="axes", ha=side)
        ax.xaxis.labelpad = rcParams["axes.labelpad"] + SIZE * 1.2 + 4

    def draw(self, ax: Any, panel: str) -> None:
        low, high = sorted(ax.get_xlim())
        for item, y in zip(self.sheet.items, self.y, strict=True):
            if panel not in item.points:
                continue
            point = item.points[panel]
            ends = self._row(ax, item, panel, y, low, high)
            self.rows.append(
                {
                    "panel": panel, "heading": item.group if item.indent else "",
                    "label": item.label, "estimate": point[0], "low": point[1],
                    "high": point[2], "drawn_low": ends[0], "drawn_high": ends[1],
                    "weight": item.weight.get(panel),
                }
            )  # fmt: skip
        columns_beside(ax, "right", self.right_columns(panel), self.y)

    def _row(
        self, ax: Any, item: Item, panel: str, y: float,
        low: float, high: float,
    ) -> tuple[float, float]:  # fmt: skip
        point = item.points[panel]
        middle, a, b = point
        color = self.colors.get(item.label, LINES[0])
        if middle != middle:
            return float("nan"), float("nan")
        name = f"{item.group}, {item.label}" if item.indent else item.label
        tip = f"{name}: {_estimate(self.draft, point, 2)}"
        start = low if not a > low else a
        end = high if not b < high else b
        inside = low <= middle <= high
        if a == a and b == b and start <= high and end >= low:
            look: Any = {"color": INK, "lw": 1.1, "zorder": 2, "clip_on": False}
            (bar,) = ax.plot([start, end], [y, y], **look, solid_capstyle="butt")
            self.draft.tag(bar, "intervals")
            self.draft.count("intervals", 2)
        for at, missed, marker in ((low, a < low, "<"), (high, b > high, ">")):
            if missed:
                self.cut = True
                ax.plot(
                    [at], [y], marker=marker, ms=5, color=INK, mew=0, clip_on=False,
                    ls="none", zorder=2,
                )  # fmt: skip
        if inside:
            size = self._size(item.weight.get(panel, float("nan")))
            size *= 0.85 if item.overall else 1  # A diamond is a square on its corner.
            look = {
                "marker": "D" if item.overall else "s", "color": color,
                "linestyle": "none", "markersize": size,
                "markeredgewidth": 0,
            }  # fmt: skip
            self.draft.points(ax, "estimates", [middle], [y], look, tip)
            self.draft.count("estimates", 1)
        else:
            self.lost += 1
        return start, end

    def _size(self, weight: float) -> float:
        if weight != weight or not self.largest:
            return 5.5
        return float(3.5 + 4.5 * np.sqrt(weight / self.largest))

    def stripes(self, axes: Sequence[Any]) -> None:
        """Every second row lies on a light grey, from edge to edge of the page."""
        from matplotlib.patches import Rectangle
        from matplotlib.transforms import blended_transform_factory

        ax = axes[0]
        page = ax.figure
        place = blended_transform_factory(page.transFigure, ax.transData)
        edge = 3 / 72 / page.get_size_inches()[0]
        for y, high in list(zip(self.y, self.high, strict=True))[::2]:
            stripe = Rectangle(
                (edge, y - high / 2), 1 - 2 * edge, high, transform=place,
                facecolor=STRIPE, edgecolor="none", zorder=-5,
            )  # fmt: skip
            stripe.set_in_layout(False)
            page.add_artist(stripe)
