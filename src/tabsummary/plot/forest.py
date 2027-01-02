"""Estimates with their intervals, one in each row, beside a table of the same rows."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .. import _abbreviations
from .._arrange import EVERYBODY
from .._ask import listed
from .._board import Board, Column, Row
from .._data import Data, Floats, is_frame, text_of
from .._errors import InputError, nearest
from .._groups import levels_of, unnamed
from .._missing import note_on_codes
from .._print import rounded
from .._table import Table
from .._words import ci, is_statistic
from ._base import as_pages, rows_of_a_page
from ._colors import INK, LINES, styles
from ._layout import MORE
from ._p_value import p_printed
from ._parts import Say, parts_of
from ._read import level_of
from ._spec import Axis, Entry, Mark, Panel, PartNote, Ref, Spec, TextColumn
from .figure import Figure, of_study

FOUND = {
    "label": ("label", "level", "group"),
    "estimate": ("estimate",),
    "low": ("conf_low",),
    "high": ("conf_high",),
}
"""Usual names of the variables of a data frame. They need not be said."""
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
    data: IntoDataFrame | Table | None = None,
    *,
    label: str | None = None,
    estimate: str | None = None,
    low: str | None = None,
    high: str | None = None,
    sections: str | None = None,
    by: str | None = None,
    overall: str | Sequence[str] | None = None,
    columns: str | Sequence[str] | Mapping[str, str] | None = None,
    p: str | None = None,
    weight: str | None = None,
    measure: str | None = None,
    line: float | None = None,
    favors: Sequence[str] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    where: Mapping[str, Any] | None = None,
    missing: Mapping[str, Any] | None = None,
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
            each estimate. A table has estimates after
            ``.add_comparison("hazard ratio (ci)", to="Placebo")`` or ``.add_model()``,
            and ``subgroups=`` in ``table()`` gives a row for each subgroup. It knows
            its rows and columns, so only ``measure``, ``line`` and ``favors`` go with
            it.
        label: Variable with the names of the rows, for example ``"subgroup"``. Default:
            the variable ``label``, ``level`` or ``group``.
        estimate: Variable with the estimate as a number, for example ``"hr"``. An empty
            cell is printed as "NE", not estimable. Default: the variable ``estimate``.
        low: Variable with the lower confidence limit. Default: the variable
            ``conf_low``.
        high: Variable with the upper confidence limit. Default: the variable
            ``conf_high``.
        sections: Variable that groups the rows, for example ``"part"`` with "Sex" for
            the rows "Women" and "Men". Each value is a bold label with its rows below.
            Sort the data by it first. A row with an empty cell stands in no section.
        by: Variable that says which result a row of the data is, if a row of the figure
            has several, for example ``"model"`` with "Crude" and "Adjusted". They stand
            below each other, each with its color, its symbol and its numbers.
        overall: Name of the row with the overall estimate, or a list of names, for
            example ``"All patients"``. It gets a diamond and a bold name. With ``by``
            only the name is bold, because the symbols show the results.
        columns: Further variables of your data between the names and the plot, for
            example ``{"n": "Patients"}``. ``.text_columns()`` moves them.
        p: Variable with the p-values, as numbers or as text, for example ``"p"``.
        weight: Variable that sets the size of the squares, for example the number of
            patients, ``"n"``. Default: squares of one size.
        measure: Name of the estimate, for example ``"Hazard ratio"``, also with the
            level of your limits: ``"Hazard ratio (90% ci)"``. Default: that of the
            table, or "Estimate". If a table has several estimates, this chooses one:
            ``"risk ratio"``.
        line: Value for no effect, 1 for a ratio and 0 for a difference. Default: 0 if
            ``measure`` contains "difference", otherwise 1. With 1 the axis is
            logarithmic.
        favors: Texts below the axis, at the left and at the right of the line, for
            example ``("New drug better", "Chemotherapy better")``. Check the direction:
            a hazard ratio of death below 1 speaks for the new drug, a ratio of
            responses below 1 against it.
        panels: Variable that splits the figure, one plot for each value, for example
            ``"endpoint"``.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: Number of rows in one picture, labels included. The others are in
            the next pictures, with the same axis.
        where: Selects rows, for example ``where={"PARAMCD": "OS"}``.
        missing: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        levels: Order and names of the results of ``by``, for example
            ``{"model": ["Crude", "Adjusted"]}``. Default: natural order.
        decimals: Number of decimals of the printed estimates, for example ``1``.
            Default: 2. A table keeps its own, set with ``.precision()``.
        confidence: Confidence level of your limits, for example ``0.9``, if
            ``measure`` does not name it. It is only printed, nothing is calculated.
            Default: 0.95.
        labels: Labels for your variables, for example ``{"n": "Patients"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable does not exist, or an estimate lies outside its limits.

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
        "sections": sections, "by": by, "weight": weight, "p": p,
    }  # fmt: skip
    own, named = None, False
    if measure is not None and (found := _LEVEL.fullmatch(str(measure).strip())):
        measure, named = found[1], True
        own = float(found[2]) / 100 if found[2] else None
    if isinstance(data, Table):
        if by is not None or levels is not None:
            raise InputError(
                f"forest(): {'by' if by is not None else 'levels'}= is for a data "
                "frame. This table has one result in each row. To put the results of "
                "two tables into one row, join the numbers of both, ts.plot.forest("
                "table).numbers, into one data frame with a variable that says which "
                "is which."
            )
        more = {
            "overall": overall, "columns": columns, "panels": panels, "where": where,
            "missing": missing, "labels": labels,
        }  # fmt: skip
        if said := [k for k, v in (names | more).items() if v is not None]:
            raise InputError(
                f"forest(): {said[0]}= is for a table of numbers. This table knows "
                "its rows and columns already."
            )
        _check_words(data, confidence, decimals)
        # The figure prints the comma, so it gets the table with a point.
        sheet = _from_table(data._with(_other_mark="."), measure)
        source = data._people.table
        heads = [text for own_ in sheet.right.values() for text in own_.values()]
        if own is not None and not any(f"({ci(own)})" in text for text in heads):
            raise InputError(
                f"forest(): the intervals of this table are no {ci(own)}. Leave the "
                "level out of measure=. The table prints its own."
            )
    else:
        if not is_frame(data):
            raise InputError(
                "forest(): give a data frame with one row for each estimate, or a "
                "table with .add_comparison() or .add_model()."
            )
        source = Data(data, labels).chosen(where)
        sheet = _from_frame(
            source, names, panels, columns, measure or "Estimate",
            2 if decimals is None else decimals, overall,
            ci(level_of("forest", f'measure="{measure} ({{}}% ci)"', own, confidence,
                        named)), levels,
        )  # fmt: skip
        sheet.notes = [*note_on_codes(source), *sheet.notes]
    # measure= also chooses: then the axis keeps its "(High / Placebo)".
    if measure is not None and measure.casefold() != sheet.measure.casefold():
        sheet.measure, sheet.label = measure, ""
    rows_of_a_page(per_page, "rows, 30")
    spec = _spec(sheet, source, line, favors)
    plot = Figure._of(_pages(spec, sheet, source, line, favors, per_page))
    if isinstance(data, Table):  # as those of a study: a text that is not here is fine
        plot = plot._with(_study=_texts_of(data))
    return plot


# ---- from a data frame


_LEVEL = re.compile(r"(.+?) ?\((?:(\d+(?:\.\d+)?) ?% ?)?ci\)", re.IGNORECASE)
"""``"Hazard ratio (90% ci)"``."""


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
            raise InputError(f"forest(): name the variable with {word}=.")
    y, a, b = (data.floats(found[k], f"{k}=") for k in ("estimate", "low", "high"))
    _check(data, found, y, a, b)

    def texts(column: str) -> list[str]:
        return ["" if v is None else text_of(v) for v in data.values(column)]

    empty = [""] * data.count
    label = texts(found["label"])
    group = texts(found["sections"]) if "sections" in found else empty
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
                    f"sections=: the rows of {group[i]!r} are not next to each other. "
                    f"Sort the data by {found['sections']} first."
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
            words = "sections= or panels=" if kinds else "sections=, by= or panels="
            raise InputError(
                f"forest(): there are two rows {twice}. Name the variable that tells "
                f"them apart with {words}."
            )
        point = float(y[i]), float(a[i]), float(b[i])
        item.found[here] = Found(point, p=p_numbers[i] if p_numbers else None)
        item.cells |= {(here, k): v[i] for k, v in beside.items()}
        item.cells[here, "estimate"] = _estimate(point, decimals)
        if p_texts:
            item.cells[here, "p-value"] = p_texts[i]
        if size is not None:
            item.weight[here] = float(size[i])

    def said(column: str, other: str) -> str:
        return other if data.label(column) == column else data.label(column)

    heads = {"estimate": f"{measure}\n({interval})"}
    if "p" in found:
        heads["p-value"] = said(found["p"], "p-value")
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
                "results in a row, and by= names their variable."
            )
        return [], [""] * data.count, []
    if not isinstance(levels, Mapping | None) or any(k != own for k in levels or ()):
        known = [text_of(v) for v in data.codes(own)[1]]
        raise InputError(
            "levels=: the rows stand as in the data, only the results of by= have "
            f"another order. Write levels={{{own!r}: {known[:3]}}}, not {levels!r}."
        )
    if same := next((k for k, v in found.items() if v == own and k != "by"), None):
        raise InputError(f"forest(): by= and {same}= name the same variable, {own!r}.")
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
            p_printed(float(v)) if number else "" if v is None or v != v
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


def _check_words(table: Table, confidence: Any, decimals: Any) -> None:
    """The table has printed its estimates already: these two words come too late."""
    if confidence is None and decimals is None:
        return
    _, _, name = _estimates(table, None)
    if confidence is not None:
        level = f"({100 * confidence:g}% ci)"
        raise InputError(
            "forest(): this table has its intervals already. Write the level into the "
            f'word, .add_comparison("{name} {level}"), or in a model '
            f'stats=["estimate {level}"].'
        )
    # "difference at 6" has no name of its own in .precision().
    word = name.replace(" ", "_") if is_statistic(name) else "estimate"
    raise InputError(
        "forest(): this table has its texts already. Instead of decimals= write "
        f'.precision({word}=".{decimals}f") after the table.'
    )


def _texts_of(table: Table) -> tuple[Say, ...]:
    """What ``.texts({"Women": "Female"})`` of the table changes."""
    said = [dict(words.get("changes") or {}) for step, _, words in table._shown
            if step == "texts"]  # fmt: skip
    out = [Say("texts", {"texts": one}) for one in said if one]
    if table._mark == ",":
        out.append(Say("texts", {"texts": {}, "decimal_mark": ","}))
    return tuple(out)


Behind = dict[str, Mapping[str, Any]]
"""The numbers of one cell, by the name of the statistic."""


_EFFECT = re.compile(r"(ratio|difference)( (at|to) \S+)?")
_TIMED = re.compile(r"(difference|ratio) (at|to)(?= ci |$)")


_NOTES = {
    "Kaplan-Meier estimates": ("median", "q1", "q3", "event-free"),
    "Mean time =": ("mean time",),
    "Follow-up:": ("follow-up",),
    "Cumulative events =": ("cumulative events",),
}
"""Notes of a table on statistics that its forest plot often leaves out."""


def _notes_on(shown: set[str], notes: Sequence[str]) -> list[str]:
    """The notes of the table without those on rows that the figure does not have."""
    out = []
    for note in notes:
        about = next((n for start, n in _NOTES.items() if note.startswith(start)), None)
        if about is None or any(s.startswith(about) for s in shown):
            out.append(note)
    return out


def _behind(board: Board, row: Row, column: Column) -> Behind:
    at = row.numbers.get(column.key)
    return {_named(r): r for r in board.numbers[slice(*at)]} if at else {}


def _named(number: Mapping[str, Any]) -> str:
    """``"difference at 6"``: the time of a comparison stands apart, in ``level``."""
    return _TIMED.sub(rf"\1 \2 {number['level']}", number["statistic"])


def _estimates(table: Table, only: str | None) -> tuple[Board, list[Column], str]:
    """The table, its columns with an estimate and an interval, and what they show."""
    pages = table._result
    if len(pages) > 1:
        raise InputError(
            f"forest(): this table has {len(pages)} pages. Make a table for each "
            "figure: leave pages= out, and choose the page with where=."
        )
    board = pages[0].board
    found: dict[str, dict[str, Column]] = {}
    beside = [c for c in board.columns if c.role == "effect"]
    for column in beside or board.columns:
        for row in board.rows:
            for name in (behind := _behind(board, row, column)):
                # The adjusted mean of a group has an interval too, and is no effect.
                effect = re.search(rf"{_EFFECT.pattern}$", name) or not (
                    column.role == "group" or name.endswith("mean")
                )
                if effect and f"{name} ci low" in behind:
                    found.setdefault(name, {})[column.key] = column
    if not found:
        raise InputError(
            "forest(): this table has no estimate with its interval in one cell. "
            'Add one: .add_comparison("difference (ci)", to="Placebo"), or in a model '
            'stats=["estimate (ci)"].'
        )
    name = next(iter(found))
    if len(found) > 1:
        if (only or "").casefold() not in found:
            raise InputError(
                f"forest(): this table has {listed(found)}. A figure shows one of "
                f'them: write measure="{name}".'
            )
        name = str(only).casefold()
    return board, [*found[name].values()], name


def _from_table(table: Table, only: str | None) -> Sheet:
    """The rows as the table prints them, with the raw numbers behind each."""
    board, effects, name = _estimates(table, only)
    if effects[0].role != "effect":
        return _below_the_groups(board, effects, name)
    panels = _panels(effects)
    model = effects[0].ref is None
    left = [
        c for c in board.columns
        if (c.label in ("n", "Events") if model else c.role == "group")
    ]  # fmt: skip
    right = {
        c.key: {"estimate": c} | {
            "p for interaction" if "interaction" in p.key else "p-value": p
            for p in board.columns if _tests(p, c)
        }
        for c in effects
    }  # fmt: skip
    drawn = [r for r in board.rows if any(r.cells.get(c.key) for c in effects)]
    shares = {any("percent" in _behind(board, r, c) for c in left) for r in drawn}
    if name == "difference" and len(shares) > 1:
        raise InputError(
            "forest(): this table compares means and percentages, and they cannot "
            "share an axis. Make a table for each of them."
        )
    statistic = not model and (shares == {False} or name == "hazard ratio")
    items: list[Item] = []
    shown: set[str] = set()
    seen: set[int] = set()
    paths, what = _paths(board.rows, drawn, statistic)
    for row, path in paths:
        for depth, at in enumerate(path):
            last = depth == len(path) - 1
            if not last and id(at) in seen:
                continue
            seen.add(id(at))
            item = Item(at.label, depth, not last, group=_group(path[:depth]))
            own = row if last else at
            for c in left:
                shown.update(_behind(board, own, c))
                for panel in c.spanners if model and c.spanners else panels.values():
                    item.cells[panel, _column_key(c)] = own.cells.get(c.key, "")
            for c in effects:
                panel = panels[c.key]
                for word, column in right[c.key].items():
                    item.cells[panel, word] = own.cells.get(column.key, "")
                    if test := _behind(board, own, column).get("p"):
                        item.tests[panel, word] = test
                behind = _behind(board, own, c)
                if last and f"{name} ci low" in behind:
                    item.found[panel] = _found_in(behind, name, item, panel)
                    if (size := _size_of(c, path)) is not None:
                        item.weight[panel] = size
            item.overall = last and at.who is not None and at.said == EVERYBODY
            items.append(item)
    title = name[:1].upper() + name[1:]
    heads = {
        panels[key]: {
            w: _head(c, title) if w == "estimate" else _test_head(c)
            for w, c in words.items()
        }
        for key, words in right.items()
    }
    short = [_abbreviations.line(board.short)] if board.short else []
    # What the cells of a group show: "Events, n (%)".
    what = ", ".join(filter(None, [what, "" if model else board.cell_text]))
    return Sheet(
        items, {_column_key(c): f"{c.label}\n{what}".rstrip() for c in left}, heads,
        title, stub="Subgroup" if table._asked.subgroups else "",
        notes=[*_notes_on(shown, board.notes), *short],
        label=_axis_label(effects, title),
    )  # fmt: skip


def _below_the_groups(board: Board, groups: Sequence[Column], name: str) -> Sheet:
    """A row for each group, if the table prints the estimate in a row of its own.

    The sections and parts of the table are headings. If each has the same two groups,
    it is one row with the name of the section.
    """
    title = name[:1].upper() + name[1:]
    above = _headings(board.rows)
    found = [
        (row, c, behind[name]["versus"])
        for row in board.rows for c in groups
        if f"{name} ci low" in (behind := _behind(board, row, c))
    ]  # fmt: skip
    pairs = {(_column_key(c), versus) for _, c, versus in found}
    # The last heading is "Compared with Placebo".
    paths = {id(row): above[id(row)][:-1] for row, *_ in found}
    alone = len(pairs) == 1 and all(paths.values())
    items: list[Item] = []
    seen: set[int] = set()
    for row, c, versus in found:
        path = paths[id(row)]
        label = f"{_column_key(c)} against {versus}"
        if alone:
            path, label = path[:-1], path[-1].label
        for depth, at in enumerate(path):
            if id(at) not in seen:
                seen.add(id(at))
                items.append(Item(at.label, depth, True, group=_group(path[:depth])))
        item = Item(label, len(path), group=_group(path))
        item.cells["", "estimate"] = row.cells[c.key]
        if (p := _test_below(board, row, c)) is not None:
            item.cells["", "p-value"] = p.cells[c.key]
            item.tests["", "p-value"] = _behind(board, p, c)["p"]
        item.found[""] = _found_in(_behind(board, row, c), name, item, "")
        items.append(item)
    heads = {"estimate": found[0][0].label.replace(" (", "\n(", 1)}
    if any(i.tests for i in items):
        heads["p-value"] = "p-value"
    label = title
    if alone:
        ((group, versus),) = pairs
        sign = "/" if name.endswith("ratio") or " ratio to " in name else "minus"
        label = f"{title} ({group} {sign} {versus})"
    short = [_abbreviations.line(board.short)] if board.short else []
    return Sheet(items, {}, {"": heads}, title,
                 notes=[*_notes_on(set(), board.notes), *short],
                 label=label)  # fmt: skip


def _test_below(board: Board, row: Row, column: Column) -> Row | None:
    """The p-value of this group below the estimate, in the same section."""
    at = next(i for i, r in enumerate(board.rows) if r is row)
    for other in board.rows[at:]:
        if other.indent < row.indent:
            break
        if "p" in _behind(board, other, column):
            return other
    return None


def _group(path: Sequence[Row]) -> str:
    """All headings above a row: ``"Adjusted, Stage"``."""
    return ", ".join(row.label for row in path)


def _panels(effects: Sequence[Column]) -> dict[str, str]:
    """A plot for each comparison, named by what differs."""
    if len(effects) == 1:
        return {effects[0].key: ""}
    names = [_panel_name(c) for c in effects]
    if len({*names}) < len(names):
        names = [", ".join(c.group.names) if c.group else c.label for c in effects]
    if len({*names}) < len(names):  # the same group with two references
        names = [" ".join(c.label.split("\n")) for c in effects]
    return dict(zip((c.key for c in effects), names, strict=True))


def _tests(p: Column, effect: Column) -> bool:
    """Is this the p-value of these two groups, or of the whole row?"""
    if effect.ref is None or effect.group is None:
        return p.label == "p-value" and p.spanners == effect.spanners
    return p.role == "p" and (
        p.key in ("p-value", "interaction p-value")
        or p.key.startswith(f"{effect.group.key} against {effect.ref.key} | ")
    )


def _headings(rows: Sequence[Row]) -> dict[int, list[Row]]:
    """The headings above each row, from the outside."""
    above: list[Row] = []
    out = {}
    for row in rows:
        above = [r for r in above if r.indent < row.indent]
        out[id(row)] = [*above]
        if row.kind in ("heading", "outer", "block"):
            above.append(row)
    return out


def _paths(
    rows: Sequence[Row], drawn: Sequence[Row], statistic: bool
) -> tuple[list[tuple[Row, list[Row]]], str]:
    """Each row with an estimate, and the headings above it.

    The name of a variable takes the place of the only row below it if that row has the
    name of a statistic. So does a subgroup if every one has the same single row. Then
    the name of that row is given back too.
    """
    above = _headings(rows)
    paths = {id(r): [*above[id(r)], r] for r in drawn}

    def below(heading: Row) -> int:
        return sum(any(r is heading for r in path) for path in paths.values())

    gone = []
    for key, path in paths.items():
        # The heading of a part says nothing (``said``): below it stands the variable.
        named = (
            len(path) > 1 and path[-1].kind == "value"
            and path[-2].kind != "block" and bool(path[-2].said)
        )  # fmt: skip
        if statistic and named and below(path[-2]) == 1:
            paths[key] = path[:-1]
            gone.append(path[-1].label)
    what = gone[0] if len(gone) == len(paths) and len({*gone}) == 1 else ""
    blocks = [p for p in paths.values() if any(r.kind == "block" for r in p[:-1])]
    if len({p[-1].label for p in blocks}) == 1 and all(
        p[-2].kind == "block" and below(p[-2]) == 1 for p in blocks
    ):
        what = blocks[0][-1].label
        paths = {k: p[:-1] if p in blocks else p for k, p in paths.items()}
    return [(row, paths[id(row)]) for row in drawn], what


def _found_in(behind: Behind, name: str, item: Item, panel: str) -> Found:
    one, low = behind[name], behind[f"{name} ci low"]
    high = _float(behind[f"{name} ci high"]["value"])
    p = item.tests.get((panel, "p-value"), {}).get("value")
    return Found(
        (_float(one["value"]), _float(low["value"]), high), name, one["group"],
        one["versus"], low["method"], None if p is None else float(p),
    )  # fmt: skip


def _size_of(effect: Column, path: Sequence[Row]) -> float | None:
    """The subjects of both groups in the subgroup of this row."""
    who = next((row.who for row in reversed(path) if row.who is not None), None)
    sides = [one.members for one in (effect.group, effect.ref) if one is not None]
    if who is None or not sides:
        return None
    return float(np.count_nonzero(who & np.logical_or.reduce(sides)))


def _axis_label(effects: Sequence[Column], title: str) -> str:
    """The measure, with the groups that all plots share."""
    refs = {", ".join(c.ref.names) for c in effects if c.ref is not None}
    if len(effects) == 1:
        said = effects[0].label.split("\n")
        said = [v for v in said if not v.startswith((title, "("))]
        return f"{title} ({' '.join(said)})" if said else title
    return f"{title} against {refs.pop()}" if len(refs) == 1 else title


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


def _test_head(column: Column) -> str:
    """The heading of the plot names the two groups, so the column does not."""
    lines = column.label.split("\n")
    at = lines.index("Interaction") if "Interaction" in lines else 0
    return "\n".join(lines[at:])


def _panel_name(column: Column) -> str:
    if column.spanners:
        return column.spanners[-1]
    return ", ".join(column.group.names) if column.group else ""


def _float(value: Any) -> float:
    return float("nan") if value is None else float(value)


# ---- what the figure shows


def _spec(
    sheet: Sheet, data: Data, line: float | None, favors: Any, largest: float = 0.0
) -> Spec:
    """``largest``: the weight of the largest square, if it is on another page."""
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
    largest = max([largest, *weights])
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


def _pages(
    whole: Spec, sheet: Sheet, data: Data, line: float | None, favors: Any,
    most: int | None,
) -> Spec:  # fmt: skip
    """One picture, or several with so many rows, and the axis and sizes of all."""
    rows = _rows(sheet.items)
    if most is None or len(pages := _split(rows, most)) < 2:
        return whole
    weights = [w for i in sheet.items for w in i.weight.values() if w == w]
    out = []
    for page in pages:
        part = replace(sheet, items=[i for own in page for i in own])
        one = _spec(part, data, line, favors, max(weights, default=0.0))
        panels = [
            replace(p, x=q.x) for p, q in zip(one.panels, whole.panels, strict=True)
        ]
        out.append(replace(whole, panels=tuple(panels), numbers=one.numbers,
                           statistics=one.statistics))  # fmt: skip
    return as_pages(whole, out)


def _split(rows: Sequence[list[Item]], most: int) -> list[list[list[Item]]]:
    """A heading stands with its rows. It comes again where they go on."""
    pages: list[list[list[Item]]] = [[]]
    path, new = list[Item](), list[Item]()
    for row in rows:
        first = row[0]
        path = [h for h in path if h.indent < first.indent]
        if first.heading:
            if new and new[-1].indent >= first.indent:  # one without rows
                pages[-1] += [[h] for h in new]
                new = []
            path.append(first)
            new.append(first)
            continue
        if pages[-1] and len(pages[-1]) + len(new) + 1 > most:
            old = [replace(h, cells={}, tests={}) for h in path[: len(path) - len(new)]]
            new = [*old, *new]
            pages.append([])
        pages[-1] += [*([h] for h in new), row]
        new = []
    pages[-1] += [[h] for h in new]
    return pages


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
            "panel": panel, "section": i.group if i.indent else "", "label": i.label,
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
                if f.p is not None and (panel, "p-value") not in i.tests:
                    known = "" if f.p != f.p else p_printed(f.p)
                    shown = i.cells.get((panel, "p-value"), known)
                    values.append(("p-value", f.p, shown, f.group, f.versus, None))
            values += [  # a test may stand in the heading, without an estimate
                (k, r["value"], r["text"], r["group"], r["versus"], r["method"])
                for (where, k), r in i.tests.items()
                if where == panel
            ]
            out += [
                {
                    "panel": panel, "section": i.group if i.indent else "",
                    "label": i.label, "group": i.by or group, "statistic": statistic,
                    "value": value, "text": shown, "versus": versus, "method": method,
                }
                for statistic, value, shown, group, versus, method in values
            ]  # fmt: skip
    return out
