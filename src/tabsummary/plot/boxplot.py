"""Boxes: the middle half of the values of each group, at each place of an axis."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._data import Floats
from .._errors import InputError, one_of
from .._old_plot import _read
from .._old_plot._colors import INK, styles
from .._old_plot._visits import Cell, Visits, group_name
from .._print import p_value
from .._summary import METHODS, describe
from ._bracket import pairs_of
from ._cells import Cells, read_cells
from ._parts import Say, parts_of
from ._spec import Axis, Entry, Mark, Panel, PartNote, Spec
from .figure import Figure, of_study

WHISKERS = {
    "1.5 iqr": (
        "most extreme values within 1.5 times the interquartile range of the box"
    ),
    "min, max": "minimum and maximum",
    "p5, p95": "5th and 95th percentiles",
}
FEW = 5
"""With fewer values a box would show more than there is."""
SHARE = 0.82
"""Of the distance between two places, so much is for the boxes."""


@of_study
def boxplot(
    data: IntoDataFrame | None = None,
    y: str | None = None,
    *,
    x: str | None = None,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    panels: str | None = None,
    compare: str | bool | None = None,
    test: Literal["wilcoxon", "t test"] = "wilcoxon",
    whiskers: Literal["1.5 iqr", "min, max", "p5, p95"] = "1.5 iqr",
    notches: bool = False,
    out_of: Any = None,
    levels: Mapping[str, Any] | None = None,
    pool: Mapping[str, Sequence[str]] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a box plot of a column for each group, visit or other category.

    A box shows the quartiles and the median, and the number of values stands below it.
    To change a part, call the method with its name: ``.means()`` adds the means and
    ``.points()`` every value, ``.group("Placebo", color="gray")`` colors a group,
    ``.axis_table("n", "mean (sd)")`` chooses the rows below.

    Args:
        data: Data frame with one row for each value, for example the laboratory data.
        y: Column with the values, for example ``"AVAL"``. A group with fewer than 5
            values gets a symbol for each value instead of a box.
        x: Column with the places on the x axis: visits, categories, numbers or dates,
            for example ``"AVISIT"``. Numbers and dates are drawn to scale. Default: one
            box for each group.
        by: Column with the groups, for example ``"TRT01A"``. Each gets a box, side by
            side at each place of ``x``.
        id: Column that identifies the subject, for example ``"USUBJID"``. It is then
            checked that a subject has one value at each place. Without it, each row
            counts as one.
        where: Selects rows, for example ``where={"PARAMCD": "ALT"}``.
        panels: Column that splits the figure, one plot for each value, for example
            ``"SEX"``.
        compare: Reference group for p-values, for example ``"Placebo"``. ``True`` uses
            the first group, ``"all pairs"`` compares every two. The p-values are in
            ``plot.results``, and ``.add_bracket("Placebo", "High Dose")`` prints one.
        test: Test for ``compare``: ``"wilcoxon"`` compares the ranks, ``"t test"`` the
            means without equal variances.
        whiskers: End of the whiskers: ``"1.5 iqr"``, ``"min, max"`` or ``"p5, p95"``.
        notches: If ``True``, the box gets a notch around the median. If the notches of
            two boxes do not overlap, the medians probably differ. This is no test.
        out_of: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups, places and panels, for example
            ``{"AVISIT": ["Baseline", "Week 8"]}``. A column of numbers that stands here
            becomes names at equal distances.
        pool: Adds a box that combines groups, for example
            ``{"Any dose": ["Low Dose", "High Dose"]}``.
        total: Adds a box for all subjects, for example ``"All patients"``.
        labels: Labels for your columns, for example ``{"AVAL": "ALT (U/L)"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A column, a group or a value does not exist, or a subject has two
            values at one place.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> lab = pd.DataFrame({"arm": ["A"] * 5 + ["B"] * 5, "alt": range(10)})
        >>> plot = ts.plot.boxplot(lab, "alt", by="arm", compare="A")
        >>> [float(v) for v in plot.add_bracket("A", "B").numbers["median"]]
        [2.0, 7.0]
    """
    one_of(whiskers, tuple(WHISKERS), "whiskers")
    one_of(test, ("wilcoxon", "t test"), "test")
    words = {
        "by": by, "id": id, "where": where, "out_of": out_of, "levels": levels,
        "pool": pool, "total": total, "labels": labels,
    }  # fmt: skip
    seen, notes = read_cells("boxplot", data, y, x, panels, words, steps=True)
    return _Boxes(seen, notes, x, whiskers, notches).figure(compare, test)


@dataclass(frozen=True)
class Box:
    """The numbers of one box."""

    q1: float
    median: float
    q3: float
    mean: float
    low: float
    high: float
    beyond: Floats
    notch: tuple[float, float]


def box_of(values: Floats, rule: str) -> Box:
    """The quartiles are those of the tables. ``rule``: where the whiskers end."""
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
    return Box(q1, median, q3, found["mean"], low, high, beyond,
               (median - half, median + half))  # fmt: skip


class _Boxes(Cells):
    """All boxes, where they stand, and what is known about them."""

    def __init__(
        self, seen: Visits, notes: list[str], x: str | None, rule: str, notches: bool
    ) -> None:
        super().__init__(seen, notes, x)
        self.rule, self.notches = rule, notches
        self.look = styles(self.names, places=seen.asked.people.places)
        self.grouped = x is not None and len(self.names) > 1
        crowd = len(self.names) if self.grouped else 1
        at = [v.x for v in seen.visits]
        slot = float(min(np.diff(at), default=1.0))
        self.scaled = x is not None and seen.true_scale
        if self.scaled:  # too close to each other for boxes, whatever the width
            share = slot / ((max(at) - min(at)) or 1.0)
            if 400 * SHARE * share / crowd < 5:
                self.scaled = False
                what = _read.in_text(seen.time_label)
                self.note(f"The axis of {what} is not drawn to scale.")
        if not self.scaled:
            at, slot = [float(i) for i in range(len(seen.visits))], 1.0
        self.slot = slot
        self.place = {v.label: p for v, p in zip(seen.visits, at, strict=True)}
        size = SHARE * slot / crowd
        self.wide, self.most = (0.9 * size, 34.0) if x is not None else (0.6, 46.0)
        self.beside = {
            g: (i - (crowd - 1) / 2) * size if self.grouped else 0.0
            for i, g in enumerate(self.names)
        }
        self.boxes: dict[tuple[str, str, str], Box] = {
            (c.panel, group_name(c.group), c.visit.label): box_of(c.values, rule)
            for c in seen.cells.values() if len(c.values)
        }  # fmt: skip

    # ---- the figure

    def figure(self, compare: Any, test: str) -> Figure:
        seen, known = self.seen, self.seen.asked.data
        tests = self._tests(compare, test) if compare not in (None, False) else []
        out = [
            Panel(name, tuple(self._marks(name)), self._x_axis(), self._y_axis([name]),
                  widest=(self.wide, self.most))
            for name in seen.panels
        ]  # fmt: skip
        says = []
        if self._own_scales():
            says = [Say("y_axis", {"shared": False})]
        few = sum(len(c.values) < FEW for p in seen.panels for c, _, _ in self.cells(p))
        if few:
            who = "1 box" if few == 1 else f"{few} boxes"
            self.note(
                f"{who} would have fewer than {FEW} values. The values are shown "
                "instead."
            )
        what = self.x is not None and seen.time_label
        alt = f"{seen.label}, box plot" + (f" by {what}" if what else "")
        alt += f", {_read.people_text(seen.shown())}"
        if len(self.names) > 1:
            alt += ", by group: " + ", ".join(self.names)
        named = self.x is not None and self.names != ["All"]
        entries = [Entry(g, "boxes", g, self._fill(g)) for g in self.names if named]
        spec = Spec(
            "boxplot", parts_of("boxplot"), tuple(out), groups=tuple(self.names),
            entries=tuple(entries), below=self._below(), notes=tuple(self.notes),
            part_notes=tuple(self._part_notes(few)), alt=alt,
            numbers=tuple(self._numbers()),
            statistics=(*self._statistics(), *tests), data=known,
            dates=frozenset(["x"] if self._kind() == "date" else []),
            beside=self.beside if self.grouped else {}, refs=self._zero(),
        )  # fmt: skip
        return Figure._of(spec, says)._with(_own=self._source(known))

    def _x_axis(self) -> Axis:
        label = self.seen.time_label
        if self.x is None:
            names = ("",) if self.names == ["All"] else tuple(self.names)
            return Axis(kind="names", names=names)
        kind, at = self._kind(), [*self.place.values()]
        if kind == "names":
            # "Week 8" needs no "AVISIT" below it, but 8 needs a name.
            label = "" if label == self.x and not self.seen.true_scale else label
            return Axis(label, "names", names=tuple(self.place))
        return Axis(label, kind, min(at) - self.slot / 2, max(at) + self.slot / 2,
                    exact=True, ticks=at, around=self.slot / 2)  # fmt: skip

    def _y_axis(self, panels: Sequence[str]) -> Axis:
        values = [c.values for p in panels for c, _, _ in self.cells(p)]
        both = np.concatenate(values) if values else np.array([0.0, 1.0])
        return Axis(self.seen.label, low=float(both.min()), high=float(both.max()),
                    grid=True)  # fmt: skip

    def _fill(self, group: str) -> dict[str, Any]:
        return {"color": self.look[group].fill, "hatch": self.look[group].hatch}

    def _marks(self, panel: str) -> list[Mark]:
        cells = self.cells(panel)
        if not cells:
            axis = self._x_axis()
            names = len(axis.names) - 1
            low, high = (0, names) if axis.names else (axis.low, axis.high)
            y = self._y_axis(self.seen.panels)
            at = np.array([(low + high) / 2]), np.array([(y.low + y.high) / 2])
            return [Mark("data_labels", "text", *at, texts=("No values",))]
        out: list[Mark] = []
        for g in self.names:
            own = [(c, x) for c, name, x in cells if name == g]
            if few := [v for v in own if len(v[0].values) < FEW]:
                out.append(self._each("boxes", g, few, "points"))
            if own:
                out.append(self._each("points", g, own))
            if full := [v for v in own if len(v[0].values) >= FEW]:
                out += self._full(panel, g, full)
        return out

    def _full(self, panel: str, g: str, cells: list[tuple[Cell, float]]) -> list[Mark]:
        about = np.array([x for _, x in cells])
        x, half = about + self.beside[g], self.wide / 2
        boxes = [self.boxes[panel, g, c.visit.label] for c, _ in cells]
        q1, median, q3, mean, low, high = np.array(
            [(b.q1, b.median, b.q3, b.mean, b.low, b.high) for b in boxes]
        ).T
        tips = [self._tip(c) for c, _ in cells]
        fill = self._fill(g)
        out, waist = [], half
        if self.notches:
            waist = half / 2
            for i, b in enumerate(boxes):
                out.append(
                    Mark("boxes", "polygon", x[i] + half * SHAPE[0], _heights(b),
                         group=g, own=fill, tip=tips[i], about=np.full(10, about[i]))
                )  # fmt: skip
        else:
            out.append(Mark("boxes", "bars", x - half, q1, x + half, q3, g, fill,
                            texts=tips, about=about))  # fmt: skip
        cap = half / 2
        ends = [(x, q1, x, low), (x, q3, x, high), (x - cap, low, x + cap, low),
                (x - cap, high, x + cap, high)]  # fmt: skip
        a, b_, c, d = (np.concatenate(v) for v in zip(*ends, strict=True))
        out += [
            Mark("whiskers", "segments", a, b_, c, d, g, about=np.tile(about, 4)),
            Mark("medians", "segments", x - waist, median, x + waist, median, g,
                 about=about, over=("boxes", fill)),
            Mark("means", "points", x, mean, group=g, about=about),
        ]  # fmt: skip
        there = np.repeat(about, [len(b.beyond) for b in boxes])
        if len(there):
            sign = {"color": self.look[g].line, "marker": "open o"}
            out.append(
                Mark("outliers", "points", there + self.beside[g],
                     np.concatenate([b.beyond for b in boxes]), group=g, own=sign,
                     about=there, unless="points")
            )  # fmt: skip
        return out

    def _each(
        self, part: str, g: str, cells: list[tuple[Cell, float]], unless: str = ""
    ) -> Mark:
        """Each value beside the others, so that equal ones can be seen.

        The golden ratio puts the next far away from the ones before. It is the same
        picture each time.
        """
        there = np.repeat([x for _, x in cells], [len(c.values) for c, _ in cells])
        side = [(np.arange(1, len(c.values) + 1) * 0.618034) % 1 - 0.5
                for c, _ in cells]  # fmt: skip
        x = there + self.beside[g] + 0.7 * self.wide * np.concatenate(side)
        y = np.concatenate([np.sort(c.values) for c, _ in cells])
        sign = {"color": self.look[g].line, "edge": INK, "marker": "o",
                "markersize": 4.0 if part == "boxes" else 2.8}  # fmt: skip
        return Mark(part, "points", x, y, group=g, own=sign, about=there, unless=unless)

    # ---- texts and numbers

    def _tip(self, cell: Cell) -> str:
        name = ", ".join(t for t in (group_name(cell.group), cell.visit.label) if t)
        middle = self._text(cell, "median (q1, q3)")
        return f"{name}: median (quartiles) {middle}, n = {len(cell.values)}"

    def _part_notes(self, few: int) -> list[PartNote]:
        if len(self.boxes) == few:
            return []
        out = [
            PartNote("boxes", "Box = first quartile, median and third quartile "
                     f"({METHODS['median']})."),
            PartNote("whiskers", f"Whiskers = {WHISKERS[self.rule]}."),
            PartNote("outliers", "{Symbols} = values beyond the whiskers."),
            PartNote("means", "{Symbols} = means."),
            PartNote("points", "Points = individual values."),
        ]  # fmt: skip
        if self.notches:
            text = (
                "Notch = median \N{PLUS-MINUS SIGN} 1.58 times the interquartile range "
                "divided by the square root of n, at most to the end of the box."
            )
            out.insert(1, PartNote("boxes", text))
        return out

    def _numbers(self) -> list[dict[str, Any]]:
        out = []
        for panel in self.seen.panels:
            for c, name, _ in self.cells(panel):
                b = self.boxes[panel, name, c.visit.label]
                out.append(
                    {
                        **self._where(c), "n": len(c.values), "mean": b.mean,
                        "q1": b.q1, "median": b.median, "q3": b.q3, "low": b.low,
                        "high": b.high, "beyond": len(b.beyond),
                    }
                )  # fmt: skip
        return out

    # ---- comparisons

    def _tests(self, compare: Any, test: str) -> list[dict[str, Any]]:
        """A p-value for two groups at each place, or for two places."""
        across = len(self.names) < 2
        names = [*self.place] if across else self.names
        if len(names) < 2 or (across and (self.x is None or self.scaled)):
            raise InputError("compare=: name the column with the groups, by=.")
        pairs = pairs_of(compare, names)
        out = []
        for panel in self.seen.panels:
            for place in ("",) if across else self.place:
                here = {
                    c.visit.label if across else group_name(c.group): c
                    for c in self.seen.of(panel) if across or c.visit.label == place
                }  # fmt: skip
                for first, second in pairs:
                    if found := self._one_test(here, first, second, test):
                        where = self._where(here[second]) | {"group": second}
                        out.append({**where, **found})
        return out

    def _one_test(
        self, here: Mapping[str, Cell], first: str, second: str, test: str
    ) -> dict[str, Any]:
        a, b = here[first], here[second]
        same = np.intersect1d(a.subject, b.subject).size
        if same and self.seen.asked.people.id is not None:
            if not self.grouped and self.x is not None:
                raise InputError(
                    f"compare=: the same subjects are at {first} and at {second}. This "
                    "test is for different subjects. Name the groups with by=."
                )
        if same:
            self.note(
                f"Not compared, because of common subjects: {first} and {second}."
            )
        if same or min(len(a.values), len(b.values)) < 2:
            return {}
        from ..stat import t_test, wilcoxon  # loads scipy, which is slow

        answer = (wilcoxon if test == "wilcoxon" else t_test)(b.values, a.values)
        if answer.p_value is None or answer.p_value != answer.p_value:
            return {}
        return {
            "statistic": "p", "value": float(answer.p_value),
            "text": p_value(answer.p_value, ".3f"), "versus": first,
            "method": answer.method,
        }  # fmt: skip


SHAPE = np.array(
    [(-1, -1, -0.5, -1, -1, 1, 1, 0.5, 1, 1), (0, 1, 2, 3, 4, 4, 3, 2, 1, 0)], float
)
"""A box with a notch: how far to the side, and which of its five heights."""


def _heights(b: Box) -> Floats:
    low, high = (min(max(v, b.q1), b.q3) for v in b.notch)
    levels = np.array([b.q1, low, b.median, high, b.q3])
    out: Floats = levels[SHAPE[1].astype(int)]
    return out
