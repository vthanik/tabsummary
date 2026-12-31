"""Each pair of several columns as a scatter plot, in a triangle."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._errors import InputError, one_of
from . import _points, _read
from ._base import Draft, Figure, figure

METHODS = {"pearson": "Pearson", "spearman": "Spearman", "kendall": "Kendall"}
FEWEST = 3
"""A correlation needs so many points."""
MOST = 8
"""More columns than this have no room on a page."""


@figure(
    "total", "pool", "panels", "marks", "numbers_below", "per_page", "x_axis",
    "y_axis", "x_lines", "y_lines", also=("symbols",),
)  # fmt: skip
def pairs(
    data: IntoDataFrame | None = None,
    columns: Sequence[str] | Mapping[str, str] | None = None,
    *,
    correlation: Literal["pearson", "spearman", "kendall"] | bool = "pearson",
    scale: Literal["linear", "log"] = "linear",
    **words: Any,
) -> Figure:
    """Draw a scatter plot for each pair of several columns, as a triangle.

    Each column of the triangle shares its horizontal axis and each row its vertical
    axis. For two columns, use `scatter`.

    Args:
        data: Data frame with one row for each subject and one column for each
            measurement.
        columns: Three to eight numeric columns: ``["ALT", "AST", "BILI"]``. A
            dictionary sets the labels: ``{"ALT": "ALT (U/L)"}``.
        correlation: Correlation coefficient above each plot. One of ``"pearson"``,
            ``True``, ``"spearman"``, ``"kendall"`` or ``False``. It uses all subjects
            with both values.
        scale: Scale of all axes. One of ``"linear"`` or ``"log"``. On a log axis, the
            Pearson correlation uses the logarithms.
        **words: Parameters that all figures share, such as ``id``, ``by``, ``where``
            and ``colors``. ``help()`` lists those that this figure accepts.

    Returns:
        A `Figure`. Use ``.save()`` to write a file and ``.numbers`` to get the values
        drawn.

    Raises:
        InputError: A column, a group or a value does not exist, a parameter does not
            apply to this figure, or the data do not have the required rows.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> body = pd.DataFrame(
        ...     {"height": [160, 170, 180], "weight": [55, 72, 70], "age": [30, 50, 41]}
        ... )
        >>> plot = ts.plot.pairs(body, ["height", "weight", "age"])
        >>> plot.numbers[["x_column", "y_column"]].drop_duplicates().to_numpy().tolist()
        [['height', 'weight'], ['height', 'age'], ['weight', 'age']]
    """
    if isinstance(data, list | tuple | dict) and columns is None:
        data, columns = None, data
    asked = _read.question("pairs", data, words)
    names = [columns] if isinstance(columns, str) else [*(columns or [])]
    if not 3 <= len(names) <= MOST:
        raise InputError(
            f"pairs(): name 3 to {MOST} columns with numbers, such as "
            '["ALT", "AST", "BILI"]. For two columns, use ts.plot.scatter.'
        )
    names = [_read.column(asked, n, f"columns=: {n!r}") for n in names]
    if len({*names}) < len(names):
        raise InputError("columns=: a column is listed twice.")
    said = columns if isinstance(columns, Mapping) else {}
    labels = [str(said.get(n, asked.data.label(n))) for n in names]
    method = "pearson" if correlation is True else correlation
    if method is not False:
        one_of(method, METHODS, "correlation")
    draft = Draft("pairs", words, asked.data, notes=asked.people.notes)
    if one_of(scale, ("linear", "log"), "scale") == "log":
        draft.x, draft.y = (replace(a, scale="log") for a in (draft.x, draft.y))
    groups, group = _points.single_groups(asked)
    use = (asked.rows.subject >= 0) & (group >= 0)
    values = [asked.data.floats(n, "columns=") for n in names]
    alone = np.sum([~np.isnan(v) for v in values], axis=0) < 2
    _points.say_missing(asked, draft, use, {"with fewer than two values": alone})
    use &= ~alone
    if scale == "log" and any((v[use] <= 0).any() for v in values):
        raise InputError(
            'scale="log": a log axis has no place for a value of 0 or less. Leave '
            "these rows out with where=."
        )
    looks = [
        _points.cloud_look(look, int(use.sum()), len(groups) == 1)
        for look in _points.group_looks(asked, groups, words).values()
    ]
    people = [
        len(np.unique(asked.rows.subject[use & (group == i)]))
        for i in range(len(groups))
    ]
    if draft.tells(groups):
        draft.legend(
            _points.group_entries(groups, looks, people), _points.by_label(asked)
        )
    side = len(names) - 1
    if words.get("size") is None:
        draft.size, draft.grows = (7.2, 0.6 + side * min(6.4 / side, 2.6)), True
    room = 72 * min(draft.size) / side - 24
    texts = [_points.broken(text, room) for text in labels]
    who = _read.subject_names(asked)
    both: dict[tuple[int, int], Any] = {
        (i, j): np.flatnonzero(use & ~np.isnan(values[j]) & ~np.isnan(values[i + 1]))
        for i in range(side) for j in range(i + 1)
    }  # fmt: skip
    heads = [
        _related(values[j][rows], values[i + 1][rows], method, scale == "log", draft)
        if (rows := both.get((i, j))) is not None and method else ""
        for i in range(side) for j in range(side)
    ]  # fmt: skip
    out: list[dict[str, Any]] = []
    for place, ax in enumerate(draft.page(heads, columns=side)):
        i, j = divmod(place, side)
        if j > i:
            ax.remove()
            continue
        rows, x, y = both[i, j], values[j], values[i + 1]
        _points.set_axis(draft, ax, "x", x[use & ~np.isnan(x)], texts[j], 4)
        _points.set_axis(draft, ax, "y", y[use & ~np.isnan(y)], texts[i + 1], 4)
        tips = [
            f"{who[asked.rows.subject[r]]}: {draft.plain_place('x', x[r])}, "
            f"{draft.plain_place('y', y[r])}"
            for r in rows
        ]
        _points.draw_cloud(
            draft, ax, f"points {i} {j}", x[rows], y[rows], group[rows], looks, tips,
            len(rows) * len(both),
        )  # fmt: skip
        out += [
            {
                "x_column": names[j], "y_column": names[i + 1],
                "group": groups[group[r]], "subject": who[asked.rows.subject[r]],
                "x": x[r], "y": y[r],
            }
            for r in rows
        ]  # fmt: skip
    if method:
        logs = ", of the logarithms" if scale == "log" and method == "pearson" else ""
        kind = "tau-b" if method == "kendall" else "correlation"
        draft.note(
            f"r = {METHODS[method]} {kind}{logs}. n = subjects with both values."
        )
    return draft.finish(out, f"Scatter plots of each pair of {', '.join(labels)}")


def _related(x: Any, y: Any, method: str, log: bool, draft: Draft) -> str:
    """``r = 0.92, n = 40``."""
    from ..stat.numbers import correlation

    if len(x) < FEWEST or np.ptp(x) == 0 or np.ptp(y) == 0:
        return f"r = NE, n = {len(x)}"
    if log:
        x, y = np.log10(x), np.log10(y)
    found = correlation(x, y, method).estimate
    assert found is not None
    return f"r = {draft.number(found, 2)}, n = {len(x)}"
