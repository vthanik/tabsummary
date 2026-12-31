"""A table whose cells have a color: means, percents or correlations."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame
from numpy.typing import NDArray

from .._ask import Ask
from .._correlations import METHODS, pairs
from .._data import Floats, Mask
from .._errors import InputError, one_of
from . import _axes, _colors, _points, _read
from ._base import (
    SIZE,
    SMALL,
    STEP,
    Draft,
    Entry,
    Figure,
    check_whole,
    even_pages,
    figure,
    wide,
    wrapped,
)

STATS: dict[str, Callable[[Floats], Any]] = {"mean": np.mean, "median": np.median}
FITS = {
    "rows": "means", "columns": "means", "stat": "means", "method": "correlations",
    "sort": "percents", "ascending": "percents", "at_least": "percents",
}  # fmt: skip
"""The kind of figure that each word is for."""
PALE, BLUE, MIDDLE, RED = "#EEF3FA", "#1B3F7A", "#F6F6F6", "#A84300"
LABEL = 170.0
"""A longer name of a row takes a second line."""
CELL = (30.0, 74.0)
"""The smallest and the largest width of a cell, in points."""
ROW = 17.0


@dataclass
class Grid:
    """The cells: for each panel, row and column one number, ``nan`` for none."""

    panels: list[str]
    rows: list[str]
    columns: list[str]
    value: Floats
    n: NDArray[np.int64]
    decimals: int
    top: str = ""
    """What the columns are."""
    show: Mask | None = None
    """Which cells there are, if not all."""
    more: dict[str, Floats] = field(default_factory=dict)
    """Other numbers of the cells, only for ``.numbers``."""
    below: list[list[str]] | None = None
    """For each panel: what stands below the name of each column."""


@figure("marks", "numbers_below", "x_lines", "y_lines", "colors", "panel_columns")
def heatmap(
    data: IntoDataFrame | None = None,
    value: str | Sequence[str] | None = None,
    *,
    rows: str | None = None,
    columns: str | None = None,
    stat: Literal["mean", "median"] | None = None,
    method: Literal["pearson", "spearman", "kendall"] | None = None,
    sort: str | Sequence[str] | Mapping[str, str | Sequence[str]] | None = None,
    ascending: bool
    | Sequence[bool]
    | Mapping[str, bool | Sequence[bool]]
    | None = None,
    at_least: int | str | None = None,
    limits: tuple[float, float] | None = None,
    per_page: int | None = None,
    **words: Any,
) -> Figure:
    """Draw a heat map of means, percentages or correlations.

    The arguments set the type:

    - ``heatmap(labs, "CHG", rows="PARAM", columns="AVISIT")``: the mean in each cell.
    - ``heatmap(events, "AEBODSYS", by="TRT01A")``: the percent of subjects of each
      group.
    - ``heatmap(labs, ["ALT", "AST", "BILI"])``: the correlation of each pair of
      columns.

    Args:
        data: Data frame. Its rows depend on the type of heat map:
            - Means: one row for each measured value,
              ``heatmap(adlb, "CHG", rows="PARAM")``.
            - Percentages: one row for each event or subject,
              ``heatmap(adae, "AEBODSYS")``. For events, all subjects are also needed,
              from ``ts.subject_data`` or ``out_of``.
            - Correlations: one row for each subject, one column for each measurement.
        value: What the cells show. It sets the type of heat map.
            - A numeric column, together with ``rows``: its mean in each cell.
            - A column without ``rows``: the percent of subjects with each of its
              values.
            - A list of columns, for example ``["AGE", "WEIGHT", "BMI"]``: their
              pairwise correlations. ``.numbers`` also has the p-value and the 95%
              confidence interval of each pair.
        rows: Column that defines the rows of a heat map of means, for example
            ``rows="PARAM"``. The order comes from the data or from ``levels``.
        columns: Column that defines the columns of a heat map of means, for example
            ``columns="AVISIT"``. Default: the groups in ``by``.
        stat: Statistic of a heat map of means, ``"mean"`` (default) or ``"median"``.
            Requires ``rows``.
        method: Correlation coefficient. One of ``"pearson"``, ``"spearman"`` or
            ``"kendall"``.
        sort: Order of the rows of a heat map of percentages. For means, use ``levels``,
            which always takes precedence. One of ``"subjects"``, ``"events"`` or
            ``"alphabet"``.
        ascending: Direction of ``sort``, as in `ts.counts`: ``True`` for the smallest
            number first or A to Z, ``False`` for the opposite. Default: the direction
            that ``sort`` describes.
        at_least: Shows only rows that reach this frequency in at least one group: a
            percent, ``at_least="5%"``, or a number of subjects, ``at_least=10``. For
            percentages only.
        limits: Values at the two ends of the color scale, the lower one first, for
            example ``limits=(-20, 20)``. Values beyond them have the color of the end;
            the printed number does not change. Use the same limits in figures that are
            compared. Default: from the data, or -1 and 1 for correlations. If there are
            negative values, the scale has two hues and 0 is white.
        per_page: Maximum number of rows on a page, for example ``per_page=15``. The
            others continue on the next page. Default: 20.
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
        >>> labs = pd.DataFrame(
        ...     {"test": ["ALT", "ALT", "AST", "AST"], "week": [2, 4, 2, 4],
        ...      "change": [1.0, -2.0, 3.0, 0.5]}
        ... )
        >>> plot = ts.plot.heatmap(labs, "change", rows="test", columns="week")
        >>> plot.numbers["value"].to_list()
        [1.0, -2.0, 3.0, 0.5]
    """
    if isinstance(data, list | tuple) and value is None:
        data, value = None, data
    data, value = _read.split_first(data, value)
    said = {"rows": rows, "columns": columns, "stat": stat, "method": method,
            "sort": sort, "ascending": ascending, "at_least": at_least}  # fmt: skip
    listed = isinstance(value, list | tuple)
    kind = "correlations" if listed else "percents" if rows is None else "means"
    for word, what in said.items():
        if what is not None and FITS[word] != kind:
            raise InputError(_no_place(word, kind))
    stat, method = stat or "mean", method or "pearson"
    one_of(stat, STATS, "stat")
    one_of(method, METHODS, "method")
    check_whole(per_page, "per_page")
    if isinstance(value, list | tuple):
        grid, draft = _correlations(data, value, method, words)
        limits = limits or (-1, 1)
    elif rows is None:
        grid, draft = _percents(data, value, sort, ascending, at_least, words)
    else:
        grid, draft = _values(data, value, rows, columns, stat, words)
    chart = _Chart(draft, grid, _scale(grid, limits), words.get("size") is None)
    chart.draw(per_page)
    what = f"{len(grid.rows)} rows and {len(grid.columns)} columns"
    return draft.finish(chart.numbers, f"Heat map with {what}")


def _no_place(word: str, kind: str) -> str:
    """What to write if this kind of figure cannot use the word."""
    if kind == "correlations":
        return (
            f"heatmap(): {word}= is for {FITS[word]}, and a list of columns gives "
            f"correlations. Leave {word}= out."
        )
    if word == "method":
        return "heatmap(): method= needs a list of columns, for correlations."
    if kind == "percents":
        return f"heatmap(): {word}= needs rows=, the column that makes the rows."
    more = " Write the order of the rows in levels=." if word == "sort" else ""
    return f"heatmap(): {word}= is for percents, so not with rows=.{more}"


# ---- the numbers


def _correlations(
    data: Any, value: Sequence[str], method: str, words: Mapping[str, Any]
) -> tuple[Grid, Draft]:
    asked = _read.question("heatmap", data, words)
    names = [_read.column(asked, v, "columns.") for v in value]
    if len(set(names)) < max(len(names), 2):
        raise InputError("heatmap(): write two or more different columns.")
    draft = Draft("heatmap", words, asked.data, notes=asked.people.notes)
    panels, panel = _points.row_panels(asked, words.get("panels"), draft)
    use = _read.in_groups(asked)[asked.rows.subject] & (asked.rows.subject >= 0)
    x = [asked.data.floats(v, "columns") for v in names]
    shape = (len(panels), len(names), len(names))
    out, n = np.full(shape, np.nan), np.zeros(shape, np.int64)
    more = {k: np.full(shape, np.nan) for k in ("p_value", "conf_low", "conf_high")}
    for p in range(len(panels)):
        own = [np.where(use & (panel == p), one, np.nan) for one in x]
        for (i, j), found in pairs(own, method).items():
            n[p, i, j], out[p, i, j] = found.n or 0, found.estimate
            for k, numbers in more.items():
                numbers[p, i, j] = getattr(found, k)
    show = np.tril(np.ones(shape[1:], bool))
    used = n[:, show]
    few, most = (int(used.min()), int(used.max())) if used.size else (0, 0)
    many = f"{few}" if few == most else f"{few} to {most}"
    draft.note(f"{METHODS[method]} correlation, {many} pairs of values per cell.")
    labels = [asked.data.label(v) for v in names]
    return Grid(panels, labels, labels, out, n, 2, show=show, more=more), draft


def _percents(
    data: Any,
    value: Any,
    sort: Any,
    ascending: Any,
    at_least: Any,
    words: Mapping[str, Any],
) -> tuple[Grid, Draft]:
    """Percent of subjects, counted by the code of the tables."""
    from ._terms import Count, read_terms

    said: dict[str, Any] = {"line": "row", "sort": sort, "ascending": ascending}
    terms, draft = read_terms("heatmap", data, value, words, at_least=at_least, **said)
    names = list(dict.fromkeys(t.name for t in terms.lines))
    if at_least is not None and len(terms.panels) > 1:
        # What is frequent in one panel has its percent in all of them.
        terms, _ = read_terms("heatmap", data, value, words, **said)
    panels, groups = terms.panels, terms.groups
    found = {(t.panel, t.name): t for t in terms.lines}
    shape = (len(panels), len(names), len(groups))
    out, n = np.full(shape, np.nan), np.zeros(shape, np.int64)
    for p, i, j in np.ndindex(shape):
        term, group = found.get((panels[p], names[i])), groups[j]
        count = (
            Count(0, terms.out_of(panels[p], group, names[i]))
            if term is None
            else term.counts[group.key]
        )
        out[p, i, j], n[p, i, j] = count.percent, count.n
    heads = [_points.name_of(g) or "All" for g in groups]
    below = [[f"(n = {terms.whole(p, g)})" for g in groups] for p in panels]
    draft.note("Cells = percentage of subjects.")
    return Grid(panels, names, heads, out, n, 1, below=below), draft


def _values(
    data: Any, value: Any, rows: str, columns: str | None, stat: str,
    words: Mapping[str, Any],
) -> tuple[Grid, Draft]:  # fmt: skip
    asked = _read.question("heatmap", data, words)
    value = _read.column(asked, value, 'the values, such as "weight".')
    draft = Draft("heatmap", words, asked.data, notes=asked.people.notes)
    panels, panel = _points.row_panels(asked, words.get("panels"), draft)
    y = asked.data.floats(value, "value")
    use = _read.in_groups(asked)[asked.rows.subject] & (asked.rows.subject >= 0)
    use &= panel >= 0
    across = _classes(asked, columns, use, draft)
    down = _classes(asked, rows, use, draft)
    shape = (len(panels), len(down), len(across))
    out, n = np.full(shape, np.nan), np.zeros(shape, np.int64)
    twice = False
    for p, i, j in np.ndindex(shape):
        here = use & (panel == p) & down[i][1] & across[j][1] & ~np.isnan(y)
        n[p, i, j] = here.sum()
        if n[p, i, j]:
            out[p, i, j] = STATS[stat](y[here])
            once = len(np.unique(asked.rows.subject[here])) == n[p, i, j]
            twice = twice or not once
    label = asked.data.label(value)
    draft.note(
        f"Cells = {stat} of {_read.in_text(label)}."
        if n.max(initial=0) > 1
        else f"Cells = {_read.in_text(label)}."
    )
    if (gone := use & np.isnan(y)).any():
        draft.note(
            f"Excluded: {asked.who(gone, records=True)} with missing "
            f"{_read.in_text(label)}."
        )
    if twice:
        draft.note(
            "Some subjects have more than one value in a cell. All values are included."
        )
    if (n == 0).any():
        draft.note("Empty cell = no value.")
    top = "" if columns is None else asked.data.label(columns)
    names = [d[0] for d in down], [a[0] for a in across]
    known = np.abs(out[~np.isnan(out)])
    decimals = _points.digits(*known) if known.size else 1
    return Grid(panels, *names, out, n, min(decimals, 3), top), draft


def _classes(
    asked: Ask, name: str | None, use: Mask, draft: Draft
) -> list[tuple[str, Mask]]:
    """The rows or columns of the figure, each with its rows of the data."""
    if name is None:
        return [(label or "All", m) for label, _, m in _points.all_groups(asked)]
    codes = _points.row_panels(asked, name, draft)
    return [
        (label, codes[1] == i)
        for i, label in enumerate(codes[0])
        if (use & (codes[1] == i)).any()
    ]


# ---- the colors


@dataclass(frozen=True)
class Scale:
    """From a value to its color."""

    low: float
    high: float
    steps: list[float]
    two: bool
    """Two hues that meet at 0?"""

    def color(self, value: float) -> str:
        """Return the color of a value."""
        value = min(max(value, self.low), self.high)
        if self.two:
            end, dark = (self.low, BLUE) if value < 0 else (self.high, RED)
            return _colors._between(MIDDLE, dark, abs(value / end) if end else 0)
        span = self.high - self.low
        return _colors._between(PALE, BLUE, (value - self.low) / span if span else 0)


def _scale(grid: Grid, limits: Any) -> Scale:
    known = grid.value[~np.isnan(grid.value)]
    if limits is not None:
        ok = isinstance(limits, tuple | list) and len(limits) == 2
        if not ok or not limits[0] < limits[1]:
            raise InputError(f"limits=: write two numbers, (0, 50), not {limits!r}.")
        low, high = map(float, limits)
        if low >= 0:
            return Scale(low, high, _axes.good_ticks(low, high, 5, ""), False)
        end = max(-low, high)
        return Scale(low, high, [v for v in _halves(end) if low <= v <= high], True)
    if not known.size:
        return Scale(0, 1, [], False)
    if known.min() < 0:
        ticks = _axes.good_ticks(0, float(np.abs(known).max()), 4, "")
        end = _up(float(np.abs(known).max()), ticks)
        return Scale(-end, end, _halves(end), True)
    low = 0.0 if known.min() < 0.5 * known.max() else float(known.min())
    ticks = _axes.good_ticks(low, float(known.max()), 5, "")
    high = _up(float(known.max()), ticks)
    if low:
        low = min(low, ticks[0])
    return Scale(low, high, _axes.good_ticks(low, high, 5, ""), False)


def _halves(end: float) -> list[float]:
    return [-end, -end / 2, 0.0, end / 2, end]


def _up(high: float, ticks: Sequence[float]) -> float:
    """The next mark above."""
    if len(ticks) < 2:
        return high or 1.0
    step = ticks[1] - ticks[0]
    return float(np.ceil(round(high / step, 9)) * step)


def text_on(color: str) -> str:
    """White as soon as its contrast is 3.5 to 1, else black, then at least 6 to 1.

    The usual formula finds black on a middle blue as good as white, but the eye does
    not: there black is hard to read long before both have the same contrast.
    """
    white = 1.05 / (_colors.brightness(color) + 0.05)
    return "#FFFFFF" if white >= 3.5 else "#000000"


# ---- the drawing


@dataclass
class _Chart:
    draft: Draft
    grid: Grid
    scale: Scale
    free: bool
    """May the figure choose its size?"""

    def __post_init__(self) -> None:
        self.numbers: list[dict[str, Any]] = []
        grid = self.grid
        shown = np.ones(grid.value.shape[1:], bool) if grid.show is None else grid.show
        self.shown = shown
        self.side = [_points.broken(r, LABEL) for r in grid.rows]
        self.left = max((wide(r) for r in self.side), default=0) + 10

    def _text(self, value: float) -> str:
        return "" if np.isnan(value) else self.draft.number(value, self.grid.decimals)

    def draw(self, per_page: int | None) -> None:
        draft, grid = self.draft, self.grid
        texts = [self._text(v) for v in grid.value.ravel()]
        need = max(map(wide, texts), default=0) + 7
        # A name can be broken between words, "(n = 84)" below it cannot.
        below = grid.below or [[""] * len(grid.columns)] * len(grid.panels)
        parts = [w for name in grid.columns for w in name.split()]
        parts += [text for own in below for text in own]
        most = max((wide(w) for w in parts), default=0) + 6
        many, panels = max(len(grid.columns), 1), len(grid.panels)
        whole = [w for name in grid.columns if (w := wide(name) + 6) < 60]
        cell = float(np.clip(max(need, most, *whole, 0), *CELL))
        if not self.free:
            cell = (72 * draft.size[0] - self.left - 12) / panels / many - 1
        elif panels * (many * cell + 12) + self.left > 7.2 * 72:
            cell = ((7.2 * 72 - self.left) / panels - 12) / many
        size = SIZE if need <= cell + 3 else SMALL
        numbers = need * size / SIZE <= cell + 3
        if not numbers:
            draft.note("The cells are too narrow to show the numbers.")
        turned = most > cell + 4
        room = 110 if turned else cell - 2
        tops = [
            [
                "\n".join([*wrapped(name, room, SIZE), *more.splitlines()])
                for name, more in zip(grid.columns, own, strict=True)
            ]
            for own in below
        ]
        per_page = per_page or even_pages(len(grid.rows))
        chunks = [
            range(i, min(i + per_page, len(grid.rows)))
            for i in range(0, len(grid.rows), per_page)
        ] or [range(0)]
        width = (self.left + panels * (many * cell + 12)) / 72
        for rows in chunks:
            if self.free:
                names = [name for own in tops for name in own]
                draft.size = max(width, 2.5), self._height(rows, names, turned)
            axes = draft.page([_points.broken(p, 150) for p in grid.panels], panels)
            for p, ax in enumerate(axes):
                self._panel(ax, p, rows, tops[p], turned, size if numbers else None)
        draft.grows = self.free
        draft.closer = 1.0  # the columns are just as wide as their texts
        self._legend()

    def _height(self, rows: Sequence[int], tops: Sequence[str], turned: bool) -> float:
        lines = sum(max(ROW, 6 + SIZE * 1.2 * (self.side[r].count("\n") + 1))
                    for r in rows)  # fmt: skip
        head = max((t.count("\n") + 1 for t in tops), default=1) * SIZE * 1.25
        if turned:
            head = max((wide(t) for t in tops), default=0) + 4
        more = 2 * STEP * (len(self.grid.panels) > 1) + STEP * bool(self.grid.top)
        return max(1.1, (lines + head + more + 16) / 72)

    def _panel(
        self, ax: Any, p: int, rows: Sequence[int], tops: Sequence[str], turned: bool,
        size: float | None,
    ) -> None:  # fmt: skip
        from matplotlib.patches import Rectangle

        grid, draft = self.grid, self.draft
        for y, i in enumerate(rows):
            for j in range(len(grid.columns)):
                if not self.shown[i, j]:
                    continue
                value = float(grid.value[p, i, j])
                known = not np.isnan(value)
                color = self.scale.color(value) if known else "#FFFFFF"
                box = Rectangle((j, y), 1, 1, fc=color, ec="white", lw=1.2)
                if not known:
                    place = (j + 0.06, y + 0.12)
                    box = Rectangle(place, 0.88, 0.76, fc=color, ec="#B9BDC4", lw=0.5)
                ax.add_patch(box)
                text = self._text(value)
                column = grid.columns[j]
                tip = f"{grid.rows[i]}, {column}: {text or 'no value'}"
                draft.tag(box, "cells", tip)
                draft.count("cells", 1)
                if size is not None and text:
                    ax.text(
                        j + 0.5, y + 0.5, text, ha="center", va="center_baseline",
                        size=size, color=text_on(color), parse_math=False,
                    )  # fmt: skip
                self.numbers.append(
                    {
                        "panel": grid.panels[p], "row": grid.rows[i],
                        "column": column, "value": value,
                        "n": int(grid.n[p, i, j]),
                    } | {k: float(v[p, i, j]) for k, v in grid.more.items()}
                )  # fmt: skip
        ax.set_xlim(0, max(len(grid.columns), 1))
        ax.set_ylim(max(len(rows), 1), 0)
        ax.xaxis.tick_top()
        ax.xaxis.set_label_position("top")
        look = {"rotation": 90 if turned else 0, "ha": "center", "va": "bottom"}
        places = np.arange(len(grid.columns)) + 0.5
        ax.set_xticks(places, tops, parse_math=False, **look)
        side = [self.side[i] for i in rows] if p == 0 else [""] * len(rows)
        ax.set_yticks(np.arange(len(rows)) + 0.5, side, parse_math=False)
        ax.tick_params(length=0, pad=4)
        for spine in ax.spines.values():
            spine.set_visible(False)
        said = draft.only_label("x")
        said = draft.heading(grid.top) if said is None else said
        ax.set_xlabel(said, parse_math=False, labelpad=5)
        if p == 0:
            ax.set_ylabel(draft.only_label("y") or "", parse_math=False)

    def _legend(self) -> None:
        """The colors have their own line. A few steps are enough beside numbers."""
        need = _axes.tick_texts(self.scale.steps, "number", self.draft.mark)
        entries = [
            Entry(text, "bar", {"facecolor": self.scale.color(v),
                                "edgecolor": _colors.EDGE, "linewidth": 0.4})
            for v, text in zip(self.scale.steps, need, strict=True)
        ]  # fmt: skip
        self.draft.legend(entries)
