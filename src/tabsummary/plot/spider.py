"""The change from baseline of each subject over time, one line for each."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._errors import InputError
from .._groups import SINGLE
from . import _events, _read
from ._cells import read_cells
from ._colors import EDGE, INK, Style, styles
from ._spec import Axis, Below, Entry, Mark, Ref
from ._visits import Visits
from .figure import Figure, of_study
from .lines import Thread, _Lines

LOST = "Not recorded"


@of_study
def spider(
    data: IntoDataFrame | None = None,
    y: str | None = None,
    *,
    x: str | None = None,
    color: str | Mapping[str, Any] | None = None,
    highlight: str | float | Sequence[str | float] | None = None,
    marks: Mapping[str, str | Mapping[str, Any]] | None = None,
    from_zero: bool = True,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    display_unit: Literal["days", "weeks", "months", "years"] | None = None,
    id: str | None = None,
    by: str | Sequence[str] | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a spider plot: the change from baseline of each subject over time.

    It usually shows the percent change in tumor size. To change a part, call the method
    with its name: ``.add_refline(y=-30, label="-30%")`` adds a line, ``.points()``
    marks each value, and ``.group("PR", color="green")`` changes a group.

    Args:
        data: Data frame with one row for each subject and time, for example each scan.
        y: Variable with the change from baseline, for example ``"PCHG"``.
        x: Variable with the time as a number, for example ``x="ADY"``.
        color: What the color of the lines shows, for example ``color="BOR"``, the best
            response. For a variable of another data frame, write
            ``color={"data": adrs, "value": "AVALC", "where": {"PARAMCD": "BOR"}}``.
            Default: the groups in ``by``.
        highlight: Subjects to emphasize, for example ``highlight=["C-028", "C-114"]``.
            Their lines are thicker and have a name, all others are gray.
        marks: Events as symbols on the lines: for each its name and the variable with
            its time, for example
            ``marks={"New lesion": {"data": lesions, "day": "ADY"}}``. Without
            ``"day"``, the symbol stands at the end of the line, for example
            ``marks={"Ongoing": {"where": {"EOTSTT": "ONGOING"}}}``.
        from_zero: ``True``: each line starts at time 0 with a change of 0, which is
            added if the data start later. ``False`` is for values that are no change.
        time_unit: Unit of the time in the data, for example ``time_unit="days"``. It
            stands in the label of the axis.
        display_unit: Unit to convert the times to, for example
            ``display_unit="months"``. A month has 30.4375 days.
        id: Variable that identifies the subject, for example ``"USUBJID"``.
        by: Variable with the groups, for example ``"TRT01A"``. Each has its own color.
        where: Selects rows, for example ``where={"PARAMCD": "SUMDIAM"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups, colors and panels, for example
            ``{"BOR": ["CR", "PR", "SD", "PD"]}``.
        labels: Labels for your variables, for example ``{"BOR": "Best response"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a subject does not exist, or a subject has
            two values at one time.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> scans = pd.DataFrame(
        ...     {"id": ["a", "a", "b"], "week": [6, 12, 6], "change": [-20, -45, 15]}
        ... )
        >>> plot = ts.plot.spider(scans, "change", x="week", id="id")
        >>> len(plot.numbers)
        5
    """
    if x is None:
        raise InputError('spider(): name the variable with the time, such as x="week".')
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels, "marks": marks,
    }  # fmt: skip
    if isinstance(color, Mapping):
        words["color"] = color
    time = _read.time_of(time_unit, display_unit)
    data, y = _read.split_first(data, y)
    try:
        seen, notes = read_cells("spider", data, y, x, panels, words, most=None)
    except InputError:  # a date or a name says more about the problem
        known = _read.question("spider", data, words).data
        known.finite(known.need(x, "x="), "x=")
        raise
    if seen.asked.people.id is None:
        raise InputError(
            'spider(): name the variable with the subject, such as id="id".'
        )
    seen.asked.data.finite(x, "x=")
    return _Spider(seen, notes, x, color, highlight, marks, from_zero, time).figure()


class _Spider(_Lines):
    figure_name = "spider"

    def __init__(
        self, seen: Visits, notes: list[str], x: str, color: Any, strong: Any,
        marks: Any, from_zero: bool, time: _read.Time,
    ) -> None:  # fmt: skip
        asked = seen.asked
        split = _read.group_split(asked)
        self.split = split if color is None else _read.split_by(asked, color, "color=")
        self.from_zero, self.time, self.added = from_zero, time, False
        super().__init__(seen, notes, x, None, strong)
        if self.added:
            self.note("All lines start at time 0 with a change of 0.")
        end = np.full(asked.people.count, np.nan)
        for t in self._every():
            end[t.subject] = max(t.at[-1] / time.factor, np.nan_to_num(end[t.subject]))
        clock, shown = _events.Clock(), ~np.isnan(end)
        clock.holds("x", False, f"x=: {x}")
        self.events = _events.read(asked, marks, clock, shown, end, time)
        self.notes += [n for n in clock.notes if n not in self.notes]
        _events.unlike(self.events, self.names, self.split.name if self.split else "")
        self.counts = dict.fromkeys(self.names, 0)
        for group in {t.subject: t.group for t in self._every()}.values():
            self.counts[group] += 1

    def _every(self) -> list[Thread]:
        return [t for threads in self.threads.values() for t in threads]

    # ---- the data

    def _group(self, subject: int) -> str:
        return "All" if self.split is None else self.split.of(subject) or LOST

    def _looks(self) -> dict[str, Style]:
        """The colors that occur, or those that the user listed."""
        split = self.split
        if split is None:
            self.names = ["All"]
            return styles(self.names)
        subjects = {int(s) for c in self.seen.cells.values() for s in c.subject}
        groups = {self._group(s) for s in subjects}
        self.names = [*split.in_legend(groups), *([LOST] if LOST in groups else [])]
        look = styles(split.levels, number=split.number, places=split.places)
        look[LOST] = Style(EDGE, "#FFFFFF", "x")
        return {name: look[name] for name in self.names}

    def _threads(self, panel: str) -> list[Thread]:
        """Each subject once, also if the study has a variable for the total."""
        found: dict[int, list[tuple[float, float, str]]] = {}
        for cell, _, at in self.cells(panel):
            if cell.group.kind == SINGLE or not self.seen.asked.people.by:
                for s, v in zip(cell.subject, cell.values, strict=True):
                    row = at * self.time.factor, float(v), cell.visit.label
                    found.setdefault(int(s), []).append(row)
        out = []
        for s, rows in found.items():
            rows.sort()
            if self.from_zero and rows[0][0] > 0:
                rows.insert(0, (0.0, 0.0, ""))
                self.added = True
            at, value = np.array([(a, v) for a, v, _ in rows]).T
            visits = [k for _, _, k in rows]
            name = self.subjects[s]
            out.append(Thread(s, name, self._group(s), at, value, visits))
        return out

    def _lost(self, panel: str) -> dict[int, list[float]]:
        """A line joins its scans, however far they are apart."""
        return {}

    # ---- the figure

    def figure(self) -> Figure:
        made = super().figure()
        spec = made._spec
        what = f"Spider plot of {self.seen.label}, "
        title = self.split.label if self.split else ""
        by = " and ".join(self.seen.asked.people.by)
        own = {"color": INK, "linestyle": "solid"}
        zero = tuple(
            Ref("y", (0.0,), panel=p, key="reflines-zero", own=own, quiet=True)
            for p, threads in self.threads.items() if threads
        )  # fmt: skip
        spec = replace(
            spec, groups=(*spec.groups, *(e.name for e in self.events)), refs=zero,
            legend_title="" if title == by else title, below=self._below(),
            alt=what + _read.people_text(len({t.subject for t in self._every()})),
        )  # fmt: skip
        return made._with(_spec=spec)

    def _own_scales(self) -> bool:
        return False

    def _statistics(self) -> list[dict[str, Any]]:
        return []

    def _x_axis(self) -> Axis:
        at = [float(v) for t in self._every() for v in t.at]
        for event in getattr(self, "events", ()):
            at += [float(d) for d in event.day]
        label = self.seen.asked.data.label(str(self.x))
        label = _read.time_label(label, str(self.x), self.time.unit)
        high = max(at, default=1.0)
        return Axis(label, low=min(at, default=0.0), high=high or 1.0,
                    unit=self.time.unit, zero=True)  # fmt: skip

    def _y_axis(self, panels: Sequence[str]) -> Axis:
        axis = super()._y_axis(self.seen.panels)
        found = [v for t in self._every() for v in t.value if v > 0]
        if axis.low == 0 and found and not self.added:
            axis = replace(axis, low=min(found))
        return replace(axis, zero=True, most=6)

    def _entries(self) -> list[Entry]:
        out = [
            replace(e, label=f"{e.group} ({self.counts[e.group]})")
            if e.group in self.counts else e for e in super()._entries()
        ]  # fmt: skip
        title = "Events" if out else ""
        return out + [
            replace(_events.entry(e), title=title, said=True) for e in self.events
        ]

    def _marks(self, panel: str) -> list[Mark]:
        out = super()._marks(panel)
        lines = {t.subject: t for t in self.threads[panel]}
        for e in self.events:
            here = [i for i, s in enumerate(e.subject) if int(s) in lines]
            if not here:
                continue
            on = [lines[int(e.subject[i])] for i in here]
            days = e.day[here]
            heights = np.array(
                [np.interp(d, t.at, t.value) for d, t in zip(days, on, strict=True)]
            )
            tips = [f"{t.name}: {e.name}" for t in on]
            look = _events.look(e)
            out.append(Mark("marks", "points", days, heights, group=e.name, own=look,
                            texts=tips))  # fmt: skip
            if any(texts := [e.texts[i] for i in here]):
                out.append(Mark("data_labels", "text", days, heights, group=e.name,
                                texts=texts, free=True))  # fmt: skip
        return out

    def _thread(self, t: Thread, lost: Sequence[float]) -> list[Mark]:
        """Without a symbol at the start that is not in the data."""
        first = int(t.visits[0] == "")
        out = []
        for m in super()._thread(t, lost):
            if "alpha" in m.own:  # the color is the message here
                m = replace(m, own={**m.own, "linewidth": 1.0, "alpha": 0.9})
            if m.shape == "points":
                m = replace(m, x=m.x[first:], y=m.y[first:], texts=m.texts[first:])
            out.append(m)
        return out

    def _below(self) -> Below:
        """Under each mark of the axis: the subjects whose line reaches it."""

        def count(word: str, panel: str, group: str, at: Sequence[float]) -> list[str]:
            if word != "n":
                raise InputError('axis_table(): here it can only be "n".')
            last = [t.at[-1] for t in self.threads[panel] if group in ("", t.group)]
            return [str(sum(v >= a - 1e-9 for v in last)) for a in at]

        groups = ("",) if self.alone else tuple(self.names)
        heads = {"n": "Number still followed"}
        return Below(heads, count, groups, ("n",), "subjects")

    def _x_of(self, at: float, label: str) -> float | str:
        return float(at)

    def _numbers(self) -> list[dict[str, Any]]:
        """The values of each line, then a row for each symbol."""
        out = super()._numbers()
        if self.events:
            out = [{**row, "mark": None} for row in out]
        for panel, threads in self.threads.items():
            lines = {t.subject: t for t in threads}
            for e in self.events:
                for s, d in zip(e.subject, e.day, strict=True):
                    if (t := lines.get(int(s))) is not None:
                        out.append(
                            {"panel": panel, "group": t.group, "subject": t.name,
                             "x": float(d), "statistic": "mark",
                             "value": float(np.interp(d, t.at, t.value)),
                             "mark": e.name}
                        )  # fmt: skip
        return out
