"""Boxes: the middle half of the values of each group, at each visit."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._data import Floats
from .._errors import InputError, one_of
from .._groups import Group, many
from .._summary import METHODS, describe
from ._base import (
    SIZE,
    SMALL,
    STEP,
    Draft,
    Entry,
    Figure,
    bar_look,
    figure,
    put,
    rows_below,
    wide,
    wrapped,
)  # fmt: skip
from ._colors import INK, SOFT, Style, styled
from ._marks import Mark, marks_of_rows
from ._read import in_text, people_text
from ._visits import (
    Below,
    Cell,
    TimeAxis,
    ValueAxis,
    Visit,
    Visits,
    check_visits,
    group_name,
    headings,
    legend_text,
    legend_texts,
    lines_below,
    read_visits,
    set_size,
    width_of,
)  # fmt: skip

WHISKERS = {
    "1.5 iqr": (
        "most extreme values within 1.5 times the interquartile range of the box"
    ),
    "min, max": "minimum and maximum",
    "p5, p95": "5th and 95th percentiles",
}
FEW = 5
"""With fewer values a box would show more than there is."""
THIN = 3.0
"""A box must be this wide, in points."""


@figure("per_page", also=("symbols",))
def boxplot(
    data: IntoDataFrame | None = None,
    value: str | None = None,
    *,
    time: str | None = None,
    whiskers: str = "1.5 iqr",
    points: Literal["outliers", "all"] | bool = "outliers",
    mean: bool = True,
    notches: bool = False,
    beside: bool = False,
    apart: str | Sequence[str] | Mapping[str, str] | None = None,
    **words: Any,
) -> Figure:
    """Draw a box plot for each group, optionally at each visit.

    The box shows the quartiles and the median. The number of subjects is printed below
    the axis.

    Args:
        data: Data frame with one row for each subject or, with ``time``, one row for
            each subject and visit.
        value: Numeric column, for example ``"AVAL"`` or ``"AGE"``. The box shows the
            quartiles and the median. A group with fewer than 5 values is drawn as
            points instead of a box.
        time: Column with the visits, for example ``time="AVISIT"``. Each visit then has
            a box for each group. Numbers and dates are drawn to scale. Default: one box
            for each group.
        whiskers: End of the whiskers. One of ``"1.5 iqr"``, ``"min, max"`` or
            ``"p5, p95"``.
        points: Individual values to draw. One of ``"outliers"``, ``"all"`` or
            ``False``.
        mean: If ``True``, marks the mean with a diamond.
        notches: If ``True``, draws a notch around the median. If the notches of two
            boxes do not overlap, the medians probably differ. This is a visual guide,
            not a test. In small groups the notch can be longer than the box.
        beside: If ``True``, the groups have columns beside each other in
            ``numbers_below``, each below its box, with one row for each statistic.
            Default: one row for each group. Requires ``time``.
        apart: Visits that are not a point in time, such as the last value of each
            subject. They are placed at the right, separated by a line, and not
            connected to the other visits. At least one visit must remain on the axis.
            Requires ``time``.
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
        >>> lab = pd.DataFrame({"arm": ["A"] * 5 + ["B"] * 5, "alt": range(10)})
        >>> plot = ts.plot.boxplot(lab, "alt", by="arm")
        >>> plot.numbers["median"].tolist()
        [2.0, 7.0]
    """
    one_of(whiskers, tuple(WHISKERS), "whiskers")
    if not isinstance(points, bool) or points:
        one_of(points, ("outliers", "all"), "points")
    if apart is not None and time is None:
        raise InputError("apart= needs time=, the column with the visit.")
    if beside and time is None:
        raise InputError(
            "beside= needs time=, the column with the visit. Without visits, the "
            "numbers stand below each box already."
        )
    seen, draft = read_visits("boxplot", data, value, time, words, apart=apart)
    check_visits(seen, "a box at each")
    below = lines_below(
        words.get("numbers_below"), seen.names if time and not beside else ["All"]
    )
    set_size(draft, words, len(seen.panels), below)
    under = Below(words.get("numbers_below"), seen, draft, beside)
    texts = legend_texts(seen, draft) if time else []
    width = width_of(draft, len(seen.panels), under, texts)
    chart = _Chart(seen, draft, whiskers, points, mean, notches, words)
    places = (_Visits if time else _Groups)(seen, draft, under, width)
    chart.calculate([v for v in seen.visits if v.label in places.shown])
    chart.count_above(places)
    up = ValueAxis(draft, seen, chart.ends())
    plots = draft.page(headings(seen.panels, width))
    for name, ax in zip(seen.panels, plots, strict=True):
        up.draw(ax, name, seen.label)
        places.axis(ax)
        chart.draw(ax, name, places)
        places.below(ax, name)
    chart.finish(bool(time))
    alt = f"{seen.label}, box plot"
    alt += f" over {seen.time_label}" if time else ""
    alt += f", {people_text(seen.shown())}"
    if len(seen.groups) > 1:
        alt += ", by group: " + ", ".join(seen.names)
    return draft.finish(chart.rows, alt)


@dataclass(frozen=True)
class _Box:
    q1: float
    median: float
    q3: float
    mean: float
    low: float
    """Where the lines end."""
    high: float
    beyond: Floats
    notch: tuple[float, float]


def _box(values: Floats, rule: str) -> _Box:
    names = ("q1", "median", "q3", "mean", "min", "max", "p5", "p95")
    found: Any = describe(values, names, 0.95)
    q1, median, q3 = found["q1"], found["median"], found["q3"]
    if rule == "1.5 iqr":
        fence = 1.5 * (q3 - q1)
        inside = values[(values >= q1 - fence) & (values <= q3 + fence)]
        low, high = float(inside.min()), float(inside.max())
    else:
        low, high = (found[name] for name in rule.split(", "))
    beyond = np.sort(values[(values < low) | (values > high)])
    half = 1.58 * (q3 - q1) / np.sqrt(len(values))
    notch = (median - half, median + half)
    return _Box(q1, median, q3, found["mean"], low, high, beyond, notch)


# ---- where the boxes stand


class _Visits:
    """Boxes of all groups side by side at each visit."""

    visits = True

    def __init__(self, seen: Visits, draft: Draft, under: Below, width: float) -> None:
        if draft.x.log:
            raise InputError("x_axis=: the boxes need an axis without a log scale.")
        self.seen, self.draft, self.under = seen, draft, under
        crowd = max(len(seen.groups), 1)
        size = self._size(width, crowd)
        # What the user said about dates has no meaning at equal distances.
        said = draft.dated["x"] and (draft.x.said - {"label"} or draft.lines["x"])
        if size < THIN and seen.true_scale and not said:
            _even(seen)
            draft.dated["x"] = False
            draft.note(f"The axis of {in_text(seen.time_label)} is not drawn to scale.")
            size = self._size(width, crowd)
        if size < THIN:
            raise InputError(
                f"boxplot(): {len(seen.visits)} visits with {many(crowd, 'group')} "
                "have no room side by side. Choose some visits with where=, or write "
                "panels= or a larger size=."
            )
        half = size * crowd / 2
        self.time = under.axis = TimeAxis(draft, seen, width, pad=4, beside=half)
        unit = (self.time.high - self.time.low) / width
        self.wide, self.size = 0.9 * size * unit, size
        self.offset = {
            g.key: (i - (crowd - 1) / 2) * size * unit
            for i, g in enumerate(seen.groups)
        }
        self.shown = {v.label for v in self.time.seen}

    def _size(self, width: float, crowd: int) -> float:
        """Of one box, in points."""
        xs = sorted(v.x for v in self.seen.visits)
        share = min(np.diff(xs), default=1.0) / ((max(xs) - min(xs)) or 1.0)
        if len(xs) == 1:
            return min(0.6 * width / crowd, 34.0)
        return float(min(0.82 * share * width / (1 + 0.82 * share) / crowd, 34.0))

    def of(self, group: Group, visit: Visit) -> float:
        return visit.x + self.offset[group.key]

    def axis(self, ax: Any) -> None:
        self.time.draw(ax, self.seen.time_label)

    def below(self, ax: Any, panel: str) -> None:
        under = self.under
        if not under.beside or not under.patterns or not self.time.seen:
            under.draw(ax, panel)
            return
        places = [(g, v) for v in self.time.seen for g in self.seen.groups]
        rows = {
            under._head(p): [under._one(p, panel, g, v) for g, v in places]
            for p in under.patterns
        }
        widest = max(wide(t) for texts in rows.values() for t in texts)
        if widest > self.size - 1:
            need = self.draft.size[0] * (widest + 1) / self.size
            raise InputError(
                "beside=True: the numbers have no room side by side. Write "
                f"size=({need + 0.3:.1f}, {self.draft.size[1]:.1f}), choose fewer "
                "visits with where=, or leave out beside=."
            )
        _one_block(self.draft, ax, rows, [self.of(g, v) for g, v in places])


def _even(seen: Visits) -> None:
    """All visits at the same distance."""
    main = [v for v in seen.visits if not v.apart]
    far = [v for v in seen.visits if v.apart]
    seen.visits[:] = [replace(v, x=float(i)) for i, v in enumerate(main)]
    seen.visits += [replace(v, x=len(main) + 0.35 + i) for i, v in enumerate(far)]
    place = {v.label: v for v in seen.visits}
    for cell in seen.cells.values():
        cell.visit = place[cell.visit.label]
    seen.true_scale = seen.calendar = False


class _Groups:
    """One box for each group, with its name below."""

    visits = False

    def __init__(self, seen: Visits, draft: Draft, under: Below, width: float) -> None:
        self.seen, self.draft, self.under = seen, draft, under
        self.slot = width / max(len(seen.groups), 1)
        self.wide = min(0.6, 46 / self.slot)
        self.size = self.wide * self.slot
        self.shown = {v.label for v in seen.visits}
        self.names = ["\n".join(wrapped(n, self.slot - 4, SIZE)) for n in seen.names]
        if more := sorted(draft.x.said - {"label"}):
            raise InputError(
                f"x_axis=: {more[0]!r} has no meaning here, because this axis shows "
                "the groups."
            )
        if draft.lines["x"]:
            raise InputError("x_lines=: this axis shows the groups. Write y_lines=.")

    def of(self, group: Group, visit: Visit) -> float:
        return float([g.key for g in self.seen.groups].index(group.key))

    def axis(self, ax: Any) -> None:
        ax.set_xlim(-0.5, len(self.names) - 0.5)
        alone = self.names == ["All"]
        ax.set_xticks(range(len(self.names)), [""] if alone else self.names)
        ax.tick_params(axis="x", length=0)
        for text in ax.get_xticklabels():
            text.set_parse_math(False)
        if self.draft.x.label:
            ax.set_xlabel(self.draft.x.label, parse_math=False)

    def below(self, ax: Any, panel: str) -> None:
        under, visit = self.under, self.seen.visits[0]
        if not under.patterns:
            return
        rows = {
            under._head(p): [under._one(p, panel, g, visit) for g in self.seen.groups]
            for p in under.patterns
        }
        _one_block(self.draft, ax, rows, range(len(self.seen.groups)))


def _one_block(
    draft: Draft, ax: Any, rows: Mapping[str, Sequence[str]], at: Sequence[float]
) -> None:
    """One row for each statistic, with a number below each box."""
    if draft._place[ax][1] > 0:  # the names stand only at the left
        rows = {" " * (i + 1): texts for i, texts in enumerate(rows.values())}
    rows_below(ax, {"": rows}, at)


# ---- the drawing


class _Chart:
    def __init__(
        self, seen: Visits, draft: Draft, rule: str, points: str | bool, mean: bool,
        notches: bool, words: Mapping[str, Any],
    ) -> None:  # fmt: skip
        self.seen, self.draft, self.rule = seen, draft, rule
        self.points, self.mean, self.notches = points, mean, notches
        self.look = styled(seen.names, words, places=seen.asked.people.places)
        self.said, self.marks = words.get("marks"), list[Mark]()
        self.at: dict[int, tuple[Any, float, float]] = {}
        """By row of the data: where its value stands."""
        self.above: dict[tuple[str, str, str], int] = {}
        """So many values are above the end of the axis that the user set."""
        self.boxes: dict[tuple[str, str, str], _Box] = {}
        self.cells: list[Cell] = []
        self.rows: list[dict[str, Any]] = []
        self.few = self.hidden = self.drawn = self.cut = 0

    def calculate(self, visits: list[Visit]) -> None:
        for panel in self.seen.panels:
            for g in self.seen.groups:
                for visit in visits:
                    cell = self.seen.cell(panel, g, visit)
                    if not len(cell.values):
                        continue
                    self.cells.append(cell)
                    box = _box(cell.values, self.rule)
                    self.boxes[panel, g.key, visit.label] = box
                    self.rows.append(
                        {
                            "panel": panel, "group": group_name(g), "time": visit.label,
                            "n": len(cell.values), "mean": box.mean, "q1": box.q1,
                            "median": box.median, "q3": box.q3, "low": box.low,
                            "high": box.high, "beyond": len(box.beyond),
                        }
                    )  # fmt: skip

        shown = np.zeros(self.seen.asked.data.count, bool)
        for cell in self.cells:
            shown[cell.rows] = True
        self.marks = marks_of_rows(self.seen.asked, self.said, shown)

    def count_above(self, places: _Visits | _Groups) -> None:
        """If the user cut the axis, the number of values beyond it is printed."""
        top = self.draft.y.max
        many_ = [
            0 if top is None else int((c.values > top).sum()) for c in self.cells
        ]
        if not any(many_):
            return
        for cell, row, number in zip(self.cells, self.rows, many_, strict=True):
            row["above"] = number
            self.above[cell.panel, cell.group.key, cell.visit.label] = number
        crowd = self.seen.crowd
        texts = [wide(str(n), size=SMALL) + 1 for n in many_]
        self.each = crowd > 1 and max(texts) > places.size and places.visits
        self.draft.texts_above = len(self.seen.groups) if self.each else 1

    def _write_above(self, ax: Any, panel: str, places: _Visits | _Groups) -> None:
        if not self.above:
            return
        top = self.draft.y.max
        assert top is not None
        first = self.draft._place[ax][1] == 0
        start = 7 + STEP * any(self.draft.lines["x"].values())
        head = f"n > {self.draft.plain_place('y', top)}"
        groups = [*reversed(self.seen.groups)]
        for i, g in enumerate(groups if self.each else groups[-1:]):
            up = start + 1.3 * SMALL * i
            name = f"{head}, {group_name(g)}" if self.each else head
            if first:
                put(ax, name, 0, 1, -4, up, across="axes", up="axes", ha="right",
                    size=SMALL)  # fmt: skip
        for cell in (c for c in self.cells if c.panel == panel):
            number = self.above[panel, cell.group.key, cell.visit.label]
            i = groups.index(cell.group) if self.each else 0
            x = cell.visit.x if self.each else places.of(cell.group, cell.visit)
            put(ax, str(number), x, 1, 0, start + 1.3 * SMALL * i, up="axes",
                size=SMALL)  # fmt: skip

    def _marks(self) -> None:
        """Values that the user marked, on their own symbols."""
        for mark in self.marks:
            for row, text in zip(mark.day, mark.texts, strict=True):
                ax, x, y = self.at[int(row)]
                look = {**mark.look, "markersize": 4.2, "zorder": 4}
                self.draft.points(ax, mark.name, [x], [y], look)
                if text and min(ax.get_ylim()) <= y <= max(ax.get_ylim()):
                    put(ax, text, x, y, 4, 0, ha="left", size=SMALL, zorder=4.5)
            self.draft.count(mark.name, len(mark.day))
        self.draft.legend([m.entry for m in self.marks], "Marks")

    def ends(self) -> dict[str, list[float]]:
        out: dict[str, list[float]] = {p: [] for p in self.seen.panels}
        for cell in self.cells:
            box = self.boxes[cell.panel, cell.group.key, cell.visit.label]
            few = len(cell.values) < FEW
            all_ = [*cell.values] if few or self.points else [box.low, box.high]
            out[cell.panel] += map(float, all_)
            marked = np.isin(cell.rows, [r for m in self.marks for r in m.day])
            out[cell.panel] += map(float, cell.values[marked])
        return out

    def draw(self, ax: Any, panel: str, places: _Visits | _Groups) -> None:
        cells = [c for c in self.cells if c.panel == panel]
        if not cells:
            put(ax, "No values", 0.5, 0.5, across="axes", up="axes", color=SOFT)
        self._write_above(ax, panel, places)
        limits = sorted(ax.get_ylim())
        for cell in cells:
            box = self.boxes[panel, cell.group.key, cell.visit.label]
            x = places.of(cell.group, cell.visit)
            look = self.look[group_name(cell.group)]
            for row, y in zip(cell.rows, cell.values, strict=True):
                self.at[int(row)] = ax, x, float(y)
            if len(cell.values) < FEW:
                self.few += 1
                self._values(ax, x, cell, None, look, places.wide)
                continue
            self._one(ax, x, box, look, places.wide, self._tip(cell, box))
            self.cut += box.low < limits[0] or box.high > limits[1]
            if self.points == "all":
                self._values(ax, x, cell, None, look, places.wide)
            elif self.points:
                self._values(ax, x, cell, box, look, 0.0)
            else:
                self.hidden += len(box.beyond)
            if self.mean:
                mark = {
                    "marker": "D", "ls": "none", "markerfacecolor": "white",
                    "markersize": min(4.2, 0.55 * places.size),
                    "markeredgecolor": INK, "color": INK,
                    "markeredgewidth": 0.8, "zorder": 3.4,
                }  # fmt: skip
                self.draft.points(ax, "means", [x], [box.mean], mark)
                self.draft.count("means", 1)

    def _one(
        self, ax: Any, x: float, box: _Box, look: Style, wide: float, tip: str
    ) -> None:
        a, b = (min(max(v, box.q1), box.q3) for v in box.notch)
        numbers = {
            "q1": box.q1, "med": box.median, "q3": box.q3, "whislo": box.low,
            "whishi": box.high, "fliers": [], "cilo": a, "cihi": b,
        }  # fmt: skip
        line = {"color": INK, "lw": 0.8}
        drawn = ax.bxp(
            [numbers], [x], widths=wide, shownotches=self.notches, showfliers=False,
            patch_artist=True, manage_ticks=False, zorder=2, whiskerprops=line,
            capprops=line, capwidths=0.5 * wide,
            boxprops={**bar_look(look), "edgecolor": INK, "linewidth": 0.8},
            medianprops={"color": INK, "lw": 1.6, "solid_capstyle": "butt"},
        )  # fmt: skip
        for name in ("whiskers", "medians"):
            for one in drawn[name]:
                one.set_gid(name)
        self.draft.tag(drawn["boxes"][0], "boxes", tip)
        self.draft.count("boxes", 1)

    def _values(
        self, ax: Any, x: float, cell: Cell, box: _Box | None, look: Style, wide: float
    ) -> None:
        """Points, spread sideways so that equal values can be seen.

        ``box``: only the values beyond its whiskers.
        """
        order = np.argsort(cell.values, kind="stable")
        ys, rows = cell.values[order], cell.rows[order]
        if box is not None:
            out = (ys < box.low) | (ys > box.high)
            ys, rows = ys[out], rows[out]
        if not len(ys):
            return
        self.drawn += len(ys)
        # The golden ratio puts the next point far away from the ones before.
        side = (np.arange(1, len(ys) + 1) * 0.618034) % 1 - 0.5
        for row, at, y in zip(rows, x + 0.7 * wide * side, ys, strict=True):
            self.at[int(row)] = ax, float(at), float(y)
        filled = self.points == "all" or bool(wide)
        filled = filled or look.own  # an open symbol says so itself
        mark = {
            "marker": look.marker if look.own else "o", "ls": "none",
            "markersize": 2.8 if wide else 3.2,
            "color": look.line, "markeredgecolor": INK if filled else look.line,
            "markerfacecolor": look.line if filled else "none",
            "markeredgewidth": 0.3 if filled else 0.8, "zorder": 2.8,
        }  # fmt: skip
        self.draft.points(ax, "values", x + 0.7 * wide * side, ys, mark)
        self.draft.count("values", len(ys))

    def _tip(self, cell: Cell, box: _Box) -> str:
        places = self.seen.places[cell.panel].centre
        number = self.draft.number
        name = ", ".join(t for t in (group_name(cell.group), cell.visit.label) if t)
        text = f"median {number(box.median, places)}, quartiles "
        text += self.draft.interval(box.q1, box.q3, places)
        return f"{name}: {text}, n = {len(cell.values)}"

    def finish(self, over_time: bool) -> None:
        note, seen = self.draft.note, self.seen
        boxes = len(self.cells) - self.few
        if boxes:
            note(
                "Box = first quartile, median and third quartile "
                f"({METHODS['median']})."
            )
            note(f"Whiskers = {WHISKERS[self.rule]}.")
            if self.points == "outliers" and any(len(b.beyond) for b in self._full()):
                own = any(look.own for look in self.look.values())
                sign = "Symbols" if own else "Circles"
                note(f"{sign} = values beyond the whiskers.")
            if self.points == "all":
                note("Points = individual values.")
            if self.mean:
                note("Diamond = mean.")
            if self.notches:
                note(
                    "Notch = median \N{PLUS-MINUS SIGN} 1.58 times the interquartile "
                    "range divided by the square root of n."
                )
                over = sum(b.notch[0] < b.q1 or b.notch[1] > b.q3 for b in self._full())
                if over:
                    what = "1 notch is" if over == 1 else f"{over} notches are"
                    note(f"{what} truncated at the end of the box.")
        if self.hidden:
            note(f"Not shown: {many(self.hidden, 'value')} beyond the whiskers.")
        if self.few:
            what = "1 group has" if self.few == 1 else f"{self.few} groups have"
            when = " at a visit" if over_time else ""
            note(
                f"{what} fewer than {FEW} values{when}; individual values are shown "
                "instead of a box."
            )
        if self.above:
            top = self.draft.plain_place("y", self.draft.y.max or 0.0)
            note(f"Numbers above the plot = values above {top}, the end of the axis.")
        if self.cut:
            what = "1 box extends" if self.cut == 1 else f"{self.cut} boxes extend"
            note(f"{what} beyond the axis range.")
        if over_time and self.draft.tells(seen.names):
            self.draft.legend(
                [Entry(legend_text(g), "bar", bar_look(self.look[group_name(g)]))
                 for g in seen.groups]
            )  # fmt: skip
        self._marks()

    def _full(self) -> list[_Box]:
        return [
            self.boxes[c.panel, c.group.key, c.visit.label]
            for c in self.cells if len(c.values) >= FEW
        ]  # fmt: skip
