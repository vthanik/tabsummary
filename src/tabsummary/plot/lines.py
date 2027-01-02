"""One line for each subject over time, and the mean of each group over them."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._errors import InputError
from .._groups import SINGLE
from .._print import rounded
from . import _read
from ._axes import signed
from ._cells import Visited, read_cells
from ._colors import Style, styles
from ._limits import limits_of
from ._parts import Say, parts_of
from ._spec import Axis, Entry, Mark, Panel, PartNote, Spec, no_values
from ._visits import Show, Visits, check_logarithms, read_show
from .figure import Figure, of_study

FEW = 12
"""Up to so many lines in a plot, each value has its symbol."""
QUIET = {"color": "#C3C8CF", "linestyle": "solid", "linewidth": 0.8}
"""The lines beside the highlighted ones."""


@of_study
def lines(
    data: IntoDataFrame | None = None,
    y: str | None = None,
    *,
    x: str | None = None,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    lln: str | float | None = None,
    uln: str | float | None = None,
    highlight: str | float | Sequence[str | float] | None = None,
    stats: str | None = None,
    apart: str | Sequence[str] | Mapping[str, str] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a line for each subject, over time or from one condition to the next.

    Also called spaghetti plot. To change a part, call the method with its name:
    ``.points()`` marks each value, ``.y_axis(scale="log")`` makes the axis logarithmic,
    and ``.group("Placebo", color="gray")`` changes a group.

    Args:
        data: Data frame with one row for each value, for example the laboratory data.
        y: Variable with the values, for example ``"AVAL"``.
        x: Variable with the times, for example ``"AVISIT"``, or with the conditions,
            for example ``"before"`` and ``"after"``. Numbers, dates and names with a
            time, such as ``"Week 8"``, are drawn to scale. The actual day is possible
            too.
        by: Variable with the groups, for example ``"TRT01A"``. Each has its own color.
        id: Variable that identifies the subject, for example ``"USUBJID"``.
        where: Selects rows, for example ``where={"PARAMCD": "ALT"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value. With the
            variable of ``id``, each subject gets its own plot.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        lln: Lower limit of normal, a number or a variable, for example ``lln="lower"``.
            Each panel gets a dashed line at its own limit. A panel whose values have
            different limits is an error, because one line would be wrong.
        uln: Upper limit of normal, for example ``uln=40``.
        highlight: Subjects whose lines stand out, for example ``highlight=[24, 35]``.
            They are thicker and have their name, all others are gray.
        stats: Adds a thick line for each group: ``"mean"``, ``"median"`` or
            ``"geometric mean"`` at each time.
        apart: Visits that are no point in time, such as the highest value of each
            subject. They stand at the right, behind a dotted line, for example
            ``apart="Highest"``. ``{"Highest": "99"}`` gives a new name.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups, places and panels, for example
            ``{"AVISIT": ["Baseline", "Week 8"]}``.
        labels: Labels for your variables, for example ``{"AVAL": "ALT (U/L)"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a subject does not exist, or a subject has
            two values at one time.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> lab = pd.DataFrame(
        ...     {"id": ["a", "a", "b"], "week": [0, 4, 0], "result": [5, 7, 6]}
        ... )
        >>> plot = ts.plot.lines(lab, "result", x="week", id="id")
        >>> plot.numbers["subject"].tolist()
        ['a', 'a', 'b']
    """
    show = None if stats is None else read_show(stats)
    if show is not None and show.spread:
        raise InputError(
            f"stats=: here only a line is drawn, so write {show.centre!r}. For error "
            "bars use ts.plot.means()."
        )
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels,
    }  # fmt: skip
    if x is None:
        raise InputError('lines(): name the variable with the times, such as x="week".')
    seen, notes = read_cells(
        "lines", data, y, x, panels, words, apart=apart,
        most=60 if show else None,
    )  # fmt: skip
    if seen.asked.people.id is None:
        raise InputError(
            'lines(): name the variable with the subject, such as id="id".'
        )
    chart = _Lines(seen, notes, x, show, highlight)
    chart.normal = limits_of(seen, chart.note, lln=lln, uln=uln)
    return chart.figure()


@dataclass(frozen=True)
class Thread:
    """The values of one subject in one panel, in the order of the axis."""

    subject: int
    name: str
    group: str
    at: np.ndarray[Any, np.dtype[np.float64]]
    value: np.ndarray[Any, np.dtype[np.float64]]
    visits: list[str]


class _Lines(Visited):
    figure_name = "lines"

    def __init__(
        self, seen: Visits, notes: list[str], x: str, show: Show | None, strong: Any
    ) -> None:
        super().__init__(seen, notes, x)
        self.show = show
        alone = {g for p in seen.panels for c, g, _ in self.cells(p)
                 if c.group.kind == SINGLE}  # fmt: skip
        self.whole = {*self.names} - alone if alone else set()
        """Such as a total: its subjects have a line in their own group."""
        if show is None:
            self.names = [g for g in self.names if g not in self.whole]
        self.look = self._looks()
        self.subjects = _read.subject_names(seen.asked)
        shown = np.zeros(seen.asked.people.count, bool)
        for cell in seen.cells.values():
            shown[cell.subject] = True
        self.strong = _read.highlighted(seen.asked, strong, shown)
        self.others = self.strong is not None and int(shown.sum()) > len(self.strong)
        self.alone = self.names == ["All"]
        self.grouped = len(self.names) > 1
        self.threads = {p: self._threads(p) for p in seen.panels}
        self.few = show is None and max(map(len, self.threads.values())) <= FEW
        self.middles = {p: self._middles(p) for p in seen.panels if show}
        if self.strong and self.alone:  # each highlighted line has its own color
            self.look = styles([self.subjects[s] for s in self.strong])
        if show is not None:
            some = any(self.middles.values())
            check_logarithms(seen, show, self, some)  # type: ignore[arg-type]

    def _looks(self) -> dict[str, Style]:
        return styles(self.names, places=self.seen.asked.people.places)

    # ---- the numbers

    def _threads(self, panel: str) -> list[Thread]:
        found: dict[tuple[str, int], list[tuple[float, float, str]]] = {}
        for cell, group, at in self.cells(panel):
            if group in self.whole:
                continue
            for s, v in zip(cell.subject, cell.values, strict=True):
                own = found.setdefault((group, int(s)), [])
                own.append((at, float(v), cell.visit.label))
        out = []
        for (group, s), rows in found.items():
            rows.sort()
            at, value = np.array([(a, v) for a, v, _ in rows]).T
            visits = [k for _, _, k in rows]
            out.append(Thread(s, self.subjects[s], group, at, value, visits))
        return out

    def _middles(self, panel: str) -> dict[str, list[tuple[float, float, str]]]:
        """The mean of each group at each visit that has one."""
        assert self.show is not None
        word = self.show.centre
        out: dict[str, list[tuple[float, float, str]]] = {}
        for cell, group, at in self.cells(panel):
            v = cell.find([word], 0.95)[word]
            if v is not None and v == v:
                out.setdefault(group, []).append((at, float(v), cell.visit.label))
        return {g: sorted(rows) for g, rows in out.items()}

    # ---- the figure

    def figure(self) -> Figure:
        seen = self.seen
        parts = parts_of(self.figure_name)
        parts["points"] = self.few or bool(self.strong)
        for word in ("means", "medians"):
            if word != self._thick:
                parts.pop(word, None)
        crowd = len(seen.visits) > 60
        if crowd:
            del parts["axis_table"]
        out = [
            Panel(name, tuple(self._marks(name)), self._x_axis(), self._y_axis([name]))
            for name in seen.panels
        ]
        if single := sum(len(t.at) == 1 for p in self.threads.values() for t in p):
            what = "1 line has" if single == 1 else f"{single} lines have"
            self.note(f"{what} only one value, shown as a symbol.")
        alt = f"{seen.label} by {seen.time_label}, a line for each of "
        alt += _read.people_text(seen.shown())
        if not self.alone:
            alt += ", by group: " + ", ".join(self.names)
        says = [Say("y_axis", {"shared": False})] if self._own_scales() else []
        spec = Spec(
            self.figure_name, parts | self.normal.parts, tuple(out),
            groups=tuple(self._groups()),
            entries=tuple(self._entries()), below=None if crowd else self._below(),
            notes=tuple(self.notes),
            part_notes=(*self._part_notes(), *self.normal.notes), alt=alt,
            of_panels=self.normal.of_panels,
            numbers=tuple(self._numbers()),
            statistics=() if crowd else tuple(self._statistics()),
            needs={} if self.strong else {
                "data_labels": "the names stand at the lines that you highlight. "
                               f"Write highlight= in {self.figure_name}()."},
            data=seen.asked.data,
            dates=frozenset(["x"] if self.bare and self._kind() == "date" else []),
            refs=self.normal.refs + self._before_apart(), named=self._thick or "lines",
        )  # fmt: skip
        return Figure._of(spec, says)._with(_own=self._source(seen.asked.data))

    @property
    def _thick(self) -> str:
        """The part that the thick lines are."""
        if self.show is None:
            return ""
        return "medians" if self.show.centre == "median" else "means"

    def _y_axis(self, panels: Sequence[str]) -> Axis:
        found = [v for p in panels for t in self.threads[p] for v in t.value]
        low, high = (min(found), max(found)) if found else (0.0, 1.0)
        return Axis(self.seen.label, low=low, high=high, grid=True)

    def _groups(self) -> list[str]:
        return [*self.look] if self.strong and self.alone else self.names

    def _entries(self) -> list[Entry]:
        out = []
        if not self.alone or self.strong:
            part = self._thick or "lines"
            sign = self._thick or "points"
            wide = 2.4 if self._thick else 1.6
            shown = self._groups()
            if self.strong and not self.alone:  # the others are gray
                every = [t for p in self.threads.values() for t in p]
                own = {t.group for t in every if t.subject in self.strong}
                shown = [g for g in shown if g in own or self.show]
            out = [Entry(g, part, g, self._own(g, wide), sign) for g in shown]
        if self.others:
            out.append(Entry("Others", "lines", own=QUIET))
        return out

    def _own(self, group: str, linewidth: float) -> dict[str, Any]:
        look = self.look[group]
        return {"color": look.line, "linestyle": look.linestyle, "marker": look.marker,
                "linewidth": linewidth, "markersize": 5.2}  # fmt: skip

    def _marks(self, panel: str) -> list[Mark]:
        threads = self.threads[panel]
        if not threads:
            return [no_values(self._x_axis(), self._y_axis(self.seen.panels))]
        strong = self.strong or []
        lost = self._lost(panel)
        out = [
            m for t in sorted(threads, key=lambda t: t.subject in strong)
            for m in self._thread(t, lost.get(t.subject, []))
        ]  # fmt: skip
        for group, rows in self.middles.get(panel, {}).items():
            own = {**self._own(group, 2.4), "halo": 1.2, "edge": "white"}
            at, value = np.array([(a, v) for a, v, _ in rows]).T
            line = np.array([k not in self.apart for _, _, k in rows])
            out += [
                Mark(self._thick, "line", at[line], value[line], group=group, own=own),
                Mark(self._thick, "points", at, value, group=group, own=own),
            ]
        return out

    def _thread(self, t: Thread, lost: Sequence[float]) -> list[Mark]:
        strong = self.strong is not None and t.subject in self.strong
        quiet = self.strong is not None and not strong
        group = "" if quiet or self.alone else t.group
        group = t.name if strong and self.alone else group
        tip = t.name if self.alone else f"{t.name}, {t.group}"
        own: dict[str, Any] = dict(QUIET)
        if not quiet:
            own = self._own(group or t.group, 1.9 if strong else 1.0)
            if not strong and not self.few:
                own |= {"linewidth": 0.7, "markersize": 2.6,
                        "alpha": 0.35 if self.show else 0.6}  # fmt: skip
            own["markersize"] = min(own["markersize"], 4.6)
        near = np.array([v not in self.apart for v in t.visits])
        at, value = t.at[near], t.value[near]
        gaps = [v for v in lost if len(at) and at[0] < v < at[-1]]
        order = np.argsort(np.r_[at, gaps], kind="stable")
        broken = np.r_[value, np.full(len(gaps), np.nan)][order]
        texts = [f"{tip}, {k}: {self._text_of(v)}"
                 for k, v in zip(t.visits, t.value, strict=True)]  # fmt: skip
        out = []
        if len(at) > 1:
            out.append(Mark("lines", "line", np.r_[at, gaps][order], broken,
                            group=group, own=own, tip=tip))  # fmt: skip
        signs = Mark("points", "points", t.at, t.value, group=group, own=own,
                     texts=texts)  # fmt: skip
        # A value without a neighbor would not be seen without its symbol.
        real = np.r_[np.nan, broken, np.nan]
        single = np.isnan(real[:-2]) & np.isnan(real[2:]) & ~np.isnan(real[1:-1])
        alone = ~near
        alone[near] = single[np.isfinite(broken)]
        if alone.any():
            some = [k for k, one in zip(texts, alone, strict=True) if one]
            out.append(Mark("lines", "points", t.at[alone], t.value[alone],
                            group=group, own=own, texts=some))  # fmt: skip
        if not quiet:
            out.append(signs)
        if strong and not self.alone:
            name = Mark("data_labels", "text", t.at[-1:], t.value[-1:], group=group,
                        own={"color": own["color"], "bold": True},
                        texts=(t.name,), free=True)  # fmt: skip
            out.append(name)
        return out

    def _lost(self, panel: str) -> dict[int, list[float]]:
        """By subject: the visits without a value.

        Nobody must have been there on day 56. But an empty value in a row of the data
        was a visit.
        """
        near = {k: v for k, v in self.place.items() if k not in self.apart}
        if not self.bare:
            return {
                t.subject: [v for k, v in near.items() if k not in t.visits]
                for t in self.threads[panel]
            }
        out: dict[int, list[float]] = {}
        for subject, visit in self._empty(panel):
            if visit in near:
                out.setdefault(subject, []).append(near[visit])
        return out

    def _text_of(self, value: float) -> str:
        most = max(p.data for p in self.seen.places.values())
        return signed(rounded(value, most))

    def _part_notes(self) -> list[PartNote]:
        if self.show is None:
            return []
        return [PartNote(self._thick, f"Thick line = {self.show.centre}.")]

    def _numbers(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for panel, threads in self.threads.items():
            for t in threads:
                here = {"panel": panel, "group": t.group, "subject": t.name}
                out += [
                    {**here, "x": self._x_of(a, k), "statistic": "value", "value": v}
                    for a, v, k in zip(t.at, t.value, t.visits, strict=True)
                ]
            for group, rows in self.middles.get(panel, {}).items():
                assert self.show is not None
                mean = {"panel": panel, "group": group, "subject": None}
                out += [
                    {**mean, "x": self._x_of(a, k), "statistic": self.show.centre,
                     "value": v}
                    for a, v, k in rows
                ]  # fmt: skip
        return out
