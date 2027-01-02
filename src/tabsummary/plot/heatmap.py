"""A table whose cells have a color: means, percents or correlations."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame
from numpy.typing import NDArray

from .._ask import Ask
from .._correlations import METHODS, pairs
from .._data import Data, Floats, Mask
from .._errors import InputError, one_of
from .._package_words import SortNames, SortRules
from .._print import rounded
from . import _axes, _labels, _points, _read
from ._base import Draft, even_pages
from ._measure import Font, lines, width
from ._parts import Looks, parts_of
from ._spec import Axis, Labels, Mark, Panel, Shades, Spec, no_values
from ._terms import Count, read_panels
from .figure import Figure, of_study

STATS: dict[str, Callable[[Floats], Any]] = {"mean": np.mean, "median": np.median}
FITS = {
    "rows": "means", "columns": "means", "stat": "means", "correlation": "correlations",
    "sort": "percents", "sort_by": "percents", "ascending": "percents",
    "at_least": "percents", "top": "percents",
}  # fmt: skip
"""The kind of figure that each word is for."""
NAME, CELL, ROW = 21.0, (3.75, 9.25), 17.0
"""A longer name of a row takes a second line. The smallest and the largest width of a
cell. Both are for letters of 1 point. Then the height of a row for those of 8."""
EMPTY = {"color": "white", "edgecolor": "#B9BDC4", "linewidth": 0.5}


@of_study
def heatmap(
    data: IntoDataFrame | None = None,
    value: str | Sequence[str] | None = None,
    *,
    rows: str | None = None,
    columns: str | None = None,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    one_row_per_subject: bool = False,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    stat: Literal["mean", "median"] | None = None,
    correlation: Literal["pearson", "spearman", "kendall"] | None = None,
    at_least: int | str | None = None,
    top: int | None = None,
    sort: SortRules | Mapping[str, SortRules] | None = None,
    sort_by: SortNames | Mapping[str, SortNames] | None = None,
    ascending: bool
    | Sequence[bool]
    | Mapping[str, bool | Sequence[bool]]
    | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
    per_page: int | None = None,
) -> Figure:
    """Draw a heat map of means, percentages or correlations.

    What you give decides which:

    - ``heatmap(events, "AEBODSYS", by="TRT01A")``: the percent of subjects of each
      group.
    - ``heatmap(labs, "CHG", rows="PARAM", columns="AVISIT")``: the mean in each cell.
    - ``heatmap(labs, ["ALT", "AST", "BILI"])``: the correlation of each two variables.

    To change a part, call the method with its name: ``.colorbar(limits=(-20, 20))``,
    ``.data_labels(visible=False)``, ``.x_axis(rotation=45)``.

    Args:
        data: Data frame. For percentages one row for each event or subject, for means
            one row for each measured value, for correlations one row for each subject
            and one variable for each measurement.
        value: What the cells show. A variable without ``rows``: the percent of subjects
            with each of its values. A numeric variable with ``rows``: its mean. A list
            of variables: their correlations.
        rows: Variable that makes the rows of a heat map of means, for example
            ``"PARAM"``.
        columns: Variable that makes its columns, for example ``"AVISIT"``. Default: the
            groups in ``by``.
        by: Variable with the groups, for example ``"TRT01A"``.
        id: Variable that identifies the subject, for example ``"USUBJID"``.
        one_row_per_subject: ``True`` in place of ``id``, if each row of the data is one
            subject and no variable identifies the subject.
        where: Selects rows, for example ``where={"TRTEMFL": "Y"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one heat map for each value.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        stat: ``"mean"`` (default) or ``"median"``. Needs ``rows``.
        correlation: ``"pearson"`` (default), ``"spearman"`` or ``"kendall"``.
        at_least: Shows only rows that reach this frequency in at least one group:
            ``at_least="5%"``, or a number of subjects, ``at_least=10``.
        top: Shows only the most frequent rows over all groups, ``top=8`` for eight
            of them. Those as frequent as the last one are shown too.
        sort: Order of the rows of percentages:
            ``"frequency"``, most subjects first, ``"events"``, most events first, or
            ``"alphabetical"``. ``levels`` comes first.
        sort_by: In place of ``sort``: the name of a group, whose largest number stands
            first, a variable with numbers, or a list of these.
        ascending: Direction of ``sort``. ``True``: smallest number first, or A to Z.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the rows, columns, groups and panels.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a group with all subjects.
        labels: Labels for your variables.
        per_page: Number of rows in one picture. Default: up to 20, divided evenly.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or a word belongs to
            another kind of heat map.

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
    said = {"rows": rows, "columns": columns, "stat": stat, "correlation": correlation,
            "sort": sort, "sort_by": sort_by, "ascending": ascending,
            "at_least": at_least, "top": top}  # fmt: skip
    listed = isinstance(value, list | tuple)
    kind = "correlations" if listed else "percents" if rows is None else "means"
    for word, what in said.items():
        if what is not None and FITS[word] != kind:
            raise InputError(_no_place(word, kind))
    stat, method = stat or "mean", correlation or "pearson"
    one_of(stat, STATS, "stat")
    one_of(method, METHODS, "correlation")
    if per_page is not None and (not isinstance(per_page, int) or per_page < 1):
        raise InputError(f"per_page=: write a number of rows, 15, not {per_page!r}.")
    words = {
        "by": by, "id": id, "where": where, "panels": panels,
        "subject_data": subject_data, "levels": levels, "total": total,
        "labels": labels,
        "one_row_per_subject": one_row_per_subject,
    }  # fmt: skip
    if isinstance(value, list | tuple):
        grid = _correlations(data, value, method, words)
    elif rows is None:
        order = {"sort": sort, "sort_by": sort_by, "ascending": ascending}
        grid = _percents(data, value, order, at_least, top, words)
    else:
        grid = _means(data, value, rows, columns, stat, words)
    return Figure._of(grid.pages(per_page))


def _no_place(word: str, kind: str) -> str:
    """What to write if this kind of figure cannot use the word."""
    if kind == "correlations":
        return (
            f"heatmap(): {word}= is for {FITS[word]}, and a list of variables gives "
            f"correlations. Leave {word}= out."
        )
    if word == "correlation":
        return "heatmap(): correlation= needs a list of variables, for correlations."
    if kind == "percents":
        return f"heatmap(): {word}= needs rows=, the variable that makes the rows."
    more = " Write the order of the rows in levels=." * word.startswith("sort")
    return f"heatmap(): {word}= is for percents, so not with rows=.{more}"


# ---- the numbers


@dataclass
class _Grid:
    """The cells: for each panel, row and column one number, ``nan`` for none."""

    data: Data
    panels: list[str]
    rows: list[str]
    columns: list[str]
    value: Floats
    n: NDArray[np.int64]
    decimals: int
    statistic: str
    label: str
    """What the colors show, for the color bar."""
    says: str = ""
    """The same as a note, for a figure without the color bar."""
    notes: list[str] = field(default_factory=list)
    top: str = ""
    """What the columns are, and what the rows are."""
    side: str = ""
    show: Mask | None = None
    """Which cells there are, if not all."""
    more: dict[str, Floats] = field(default_factory=dict)
    """Other statistics of the cells: the p-value."""
    method: str | None = None
    sizes: list[list[int | None]] | None = None
    """For each panel: the subjects of each column."""
    ends: tuple[float, float] | None = None
    """The ends of the colors, if they are always the same."""
    of: NDArray[np.int64] | None = None
    """For percents: the subjects of whom ``n`` have it."""

    def pages(self, per_page: int | None) -> Spec:
        """One picture, or several with the same columns and colors."""
        most = per_page or even_pages(len(self.rows))
        starts = range(0, max(len(self.rows), 1), most)
        specs = [self._spec(range(i, min(i + most, len(self.rows)))) for i in starts]
        if len(specs) < 2:
            return specs[0]
        out = [
            replace(s, file={"page": str(i + 1)},
                    alt=f"{s.alt}, picture {i + 1} of {len(specs)}")
            for i, s in enumerate(specs)
        ]  # fmt: skip
        return replace(out[0], others=tuple(out[1:]))

    def _spec(self, rows: Sequence[int]) -> Spec:
        shades, parts = self._shades(), parts_of("heatmap")
        if shades is None:
            parts["colorbar"] = False
        tall = max(ROW * len(rows), 60.0 if not rows else 0.0)
        y = Axis(self.side, "names", -0.5, len(rows) - 0.5, reverse=True,
                 names=tuple(self.rows[i] for i in rows))  # fmt: skip
        panels = []
        for p, name in enumerate(self.panels):
            x = Axis(self.top, "names", -0.5, len(self.columns) - 0.5, top=True,
                     names=tuple(self.columns), texts=self._heads(p))  # fmt: skip
            marks = self._marks(p, rows)
            seen = any(len(m.x) for m in marks)
            panels.append(
                Panel(name, marks if seen else (no_values(x, y),), x, y, height=tall)
            )
        what = f"{len(self.rows)} rows and {len(self.columns)} columns"
        return Spec(
            "heatmap", parts, tuple(panels), notes=tuple(self.notes),
            alt=f"Heat map, {self.label}, {what}", data=self.data,
            numbers=self._numbers(rows), statistics=self._statistics(rows),
            shades=shades, wide_with=self._wide, across=len(self.panels),
            labels=self.labels, panel_wide=CELL[0] * 8 * max(len(self.columns), 1),
        )  # fmt: skip

    def _heads(self, p: int) -> tuple[str, ...]:
        if self.sizes is None:
            return tuple(self.columns)
        return tuple(
            f"{name}\n(n = {n})"
            for name, n in zip(self.columns, self.sizes[p], strict=True)
        )

    def _shown(self, rows: Sequence[int]) -> list[tuple[int, int, int]]:
        """Place in the picture, row and column of each cell."""
        return [
            (at, i, j) for at, i in enumerate(rows) for j in range(len(self.columns))
            if self.show is None or self.show[i, j]
        ]  # fmt: skip

    def text(self, value: float) -> str:
        return "" if np.isnan(value) else rounded(value, self.decimals)

    def raw(self, p: int, i: int, j: int) -> tuple[int, int] | float:
        if self.of is None:
            return float(self.value[p, i, j])
        return int(self.n[p, i, j]), int(self.of[p, i, j])

    @property
    def labels(self) -> Labels:
        return Labels("" if self.of is None else "percent")

    def _marks(self, p: int, rows: Sequence[int]) -> tuple[Mark, ...]:
        names, heads = self.rows, self.columns
        cells = [(j, at, float(self.value[p, i, j]), f"{names[i]}, {heads[j]}")
                 for at, i, j in self._shown(rows)]  # fmt: skip
        full = [c for c in cells if not np.isnan(c[2])]
        empty = [c for c in cells if np.isnan(c[2])]
        x, y, value = (np.array([c[k] for c in full], np.float64) for k in range(3))
        u, v = (np.array([c[k] for c in empty], np.float64) for k in range(2))
        texts = [self.text(one) for one in value]
        raw = [self.raw(p, i, j) for _, i, j in self._shown(rows)
               if not np.isnan(self.value[p, i, j])]  # fmt: skip
        tips = [f"{c[3]}: {t}" for c, t in zip(full, texts, strict=True)]
        none = [f"{c[3]}: no value" for c in empty]
        out = (
            Mark("cells", "bars", x - 0.5, y - 0.5, x + 0.5, y + 0.5,
                 own={"edgecolor": "white"}, texts=tips, values=value),
            Mark("cells", "bars", u - 0.44, v - 0.38, u + 0.44, v + 0.38, own=EMPTY,
                 texts=none),
            Mark("data_labels", "text", x, y, texts=texts, values=value, raw=raw,
                 at_bar="cell", own={"fontsize": 1.0}),
        )  # fmt: skip
        return tuple(m for m in out if len(m.x))

    # ---- the colors

    def _shades(self) -> Shades | None:
        known = self.value[~np.isnan(self.value)]
        if not known.size:
            return None
        low, high = self.ends or _ends(float(known.min()), float(known.max()))
        return Shades(self.label, low, high, self.says)

    # ---- the size

    def _wide(self, looks: Looks) -> float:
        """As wide as the names and the numbers need, in inches."""
        side, top = (looks.font("tick_labels", axis=a) for a in "yx")
        inside = looks.font("data_labels", own={"fontsize": 1.0})

        def widest(texts: Sequence[str], font: Font) -> float:
            return max((width(t, font) for t in texts), default=0.0)

        heads = [t for p in range(len(self.panels)) for t in self._heads(p)]
        words = [w for t in heads for w in t.split("\n")[0].split()]
        words += [line for t in heads for line in t.split("\n")[1:]]
        names = [w for t in self.columns if (w := width(t, top)) < 7 * top.size]
        said = looks.words("data_labels")
        new = "stats" in said or "format" in said
        texts = [
            _labels.label(self.raw(*at), said, self.labels) if new else self.text(v)
            for at, v in np.ndenumerate(self.value) if not np.isnan(v)
        ]  # fmt: skip
        need = max(widest(texts, inside) + 7, widest(words, top) + 6,
                   *(w + 6 for w in names), 0.0)  # fmt: skip
        cell = float(np.clip(need, CELL[0] * top.size, CELL[1] * top.size))
        rows = [r for t in self.rows for r in lines(t, side, NAME * side.size)]
        left = max((width(r, side) for r in rows), default=0.0) + 6
        label = looks.words("y_axis").get("label", self.side)
        left += 17 if label else 0
        many = len(self.panels)
        out = left + many * max(len(self.columns), 1) * cell + 18 * (many - 1) + 14
        if looks.words("colorbar").get("loc") in ("left", "right"):
            out += 60
        # The names get this share of the figure, see `Layout`.
        return max(out, (left - 6) / 0.35, 180.0) / 72

    # ---- to read

    def _numbers(self, rows: Sequence[int]) -> list[dict[str, Any]]:
        return [
            {
                "panel": panel, "row": self.rows[i], "column": self.columns[j],
                "value": float(self.value[p, i, j]), "n": int(self.n[p, i, j]),
            } | {k: float(v[p, i, j]) for k, v in self.more.items()}
            for p, panel in enumerate(self.panels) for _, i, j in self._shown(rows)
        ]  # fmt: skip

    def _statistics(self, rows: Sequence[int]) -> list[dict[str, Any]]:
        out = []
        for one in self._numbers(rows):
            where = {k: one[k] for k in ("panel", "row", "column")}
            found = {self.statistic: one["value"]} | {k: one[k] for k in self.more}
            out += [
                {**where, "statistic": k, "value": v,
                 "text": self.text(v) if k == self.statistic else None,
                 "method": self.method}
                for k, v in found.items() if v == v
            ]  # fmt: skip
        return out


def _ends(low: float, high: float) -> tuple[float, float]:
    """Round ends of the colors. With negative numbers, 0 lies in the middle."""
    if low < 0:
        most = max(-low, high)
        end = _up(most, _axes.good_ticks(0, most, 4))
        return -end, end
    if low < 0.5 * high:
        low = 0.0
    ticks = _axes.good_ticks(low, high, 5)
    high = _up(high, ticks)
    low = min(low, ticks[0]) if low else low
    return (low, high) if low < high else (low - 0.5, high + 0.5)


def _up(high: float, ticks: Sequence[float]) -> float:
    """The next mark above."""
    if len(ticks) < 2:
        return high or 1.0
    step = ticks[1] - ticks[0]
    return float(np.ceil(round(high / step, 9)) * step)


def _name(data: Data, column: str) -> str:
    """The label of a variable. Its bare name tells a reader nothing."""
    label = data.label(column)
    return "" if label == column else label


def _correlations(
    data: Any, value: Sequence[str], method: str, words: Mapping[str, Any]
) -> _Grid:
    asked = _read.question("heatmap", data, words)
    names = [_read.column(asked, v, "the variables.") for v in value]
    if len(set(names)) < max(len(names), 2):
        raise InputError("heatmap(): write two or more different variables.")
    draft = Draft(asked.people.notes)
    panels, panel = _points.row_panels(asked, words.get("panels"), draft)
    use = _read.in_groups(asked)[asked.rows.subject] & (asked.rows.subject >= 0)
    x = [asked.data.finite(v, "the variables") for v in names]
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
    return _Grid(
        asked.data, panels, labels, labels, out, n, 2, "correlation",
        f"{METHODS[method]} correlation", notes=draft.notes, show=show, more=more,
        method=method, ends=(-1.0, 1.0),
    )  # fmt: skip


def _percents(
    data: Any,
    value: Any,
    order: Mapping[str, Any],
    at_least: Any,
    top: Any,
    words: Mapping[str, Any],
) -> _Grid:
    """Percent of subjects, counted by the code of the tables."""
    said: dict[str, Any] = {"line": "row", **order}
    terms, draft, names = read_panels(
        "heatmap", data, value, words, at_least=at_least, top=top, **said
    )
    panels, groups = terms.panels, terms.groups
    found = {(t.panel, t.name): t for t in terms.lines}
    shape = (len(panels), len(names), len(groups))
    out, n = np.full(shape, np.nan), np.zeros(shape, np.int64)
    of = np.zeros(shape, np.int64)
    for p, i, j in np.ndindex(shape):
        term, group = found.get((panels[p], names[i])), groups[j]
        count = (
            Count(0, terms.denominator(panels[p], group, names[i]))
            if term is None
            else term.counts[group.key]
        )
        out[p, i, j], n[p, i, j] = count.percent, count.n
        of[p, i, j] = count.denominator
    heads = [_points.name_of(g) or "All" for g in groups]
    return _Grid(
        terms.asked.data, panels, names, heads, out, n, 1, "percent", "Subjects (%)",
        "Cells = percentage of subjects.", draft.notes, side=terms.title,
        sizes=[[terms.whole(p, g) for g in groups] for p in panels], of=of,
    )  # fmt: skip


def _means(
    data: Any, value: Any, rows: str, columns: str | None, stat: str,
    words: Mapping[str, Any],
) -> _Grid:  # fmt: skip
    asked = _read.question("heatmap", data, words)
    value = _read.column(asked, value, 'the values, such as "weight".')
    draft = Draft(asked.people.notes)
    panels, panel = _points.row_panels(asked, words.get("panels"), draft)
    y = asked.data.finite(value, "value")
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
    inside = _read.in_text(label)
    several = bool(n.max(initial=0) > 1)
    if (gone := use & np.isnan(y)).any():
        draft.note(f"Excluded: {asked.who(gone, records=True)} with missing {inside}.")
    if twice:
        draft.note(
            "Some subjects have more than one value in a cell. All values are included."
        )
    if (n == 0).any():
        draft.note("Empty cell = no value.")
    names = [d[0] for d in down], [a[0] for a in across]
    known = np.abs(out[~np.isnan(out)])
    decimals = min(_points.digits(*known), 3) if known.size else 1
    return _Grid(
        asked.data, panels, *names, out, n, decimals, stat,
        f"{stat.capitalize()} {inside}" if several else label,
        f"Cells = {stat} of {inside}." if several else f"Cells = {inside}.",
        draft.notes, "" if columns is None else _name(asked.data, columns),
        _name(asked.data, rows),
    )  # fmt: skip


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
