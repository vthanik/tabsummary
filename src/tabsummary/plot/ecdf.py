"""The cumulative distribution: how many subjects reach each value."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .. import _print
from .._ask import Ask
from .._data import Codes, Floats, Mask
from .._errors import one_of
from . import _axes, _points, _read
from ._base import HIGH, WIDE, Draft, Entry, Figure, figure
from ._legend_numbers import Column, beside_names, counts


@figure("marks", "numbers_below", "per_page", also=("line_types",))
def ecdf(
    data: IntoDataFrame | None = None,
    value: str | None = None,
    *,
    count: Literal["at or below", "at or above"] = "at or below",
    legend_numbers: bool | str | Sequence[str] | Mapping[str, str] = True,
    **words: Any,
) -> Figure:
    """Draw the empirical cumulative distribution of a column of numbers or dates.

    The curve shows the percent of subjects at or below each value, so it does not
    depend on a single cutoff. ``x_lines={-4: "Responder"}`` adds a reference line, and
    the legend then shows how many subjects of each group reach it.

    Args:
        data: Data frame with one row for each subject. If a subject has several rows,
            select one with ``where={"AVISIT": "Week 24"}``, or draw a panel for each
            visit with ``panels="AVISIT"``.
        value: Column of numbers or dates, for example ``"CHG"``. Dates give a calendar
            axis. The percentages are based on the subjects with a value. A note counts
            the others.
        count: Direction of the cumulative percent. The numbers that ``x_lines`` adds to
            the legend use the same direction. One of ``"at or below"`` or
            ``"at or above"``.
        legend_numbers: Results in the legend, beside the name of each group.
            - ``True``: all available results.
            - ``["n", "x_lines"]``: a list, or a single name. ``"n"`` is the number of
              subjects, ``"x_lines"`` the number that reach each line of ``x_lines``.
            - ``"{count}/{n} ({percent:.0f}%)"``: a Python format.
            - A dictionary with your own headings. Each value is a name or a format.
            - ``False``: names only.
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
        >>> change = pd.DataFrame({"CHG": [-6, -4, -1, 2]})
        >>> plot = ts.plot.ecdf(change, "CHG", x_lines={-4: "Responder"})
        >>> plot.numbers["percent"].to_list()
        [25.0, 50.0, 75.0, 100.0]
    """
    data, value = _read.split_first(data, value)
    asked = _read.question("ecdf", data, words)
    value = _read.column(asked, value, 'value, such as "weight".')
    one_of(count, _points.SIGNS, "count")
    draft = Draft("ecdf", words, asked.data, notes=asked.people.notes)
    panels, panel = _points.row_panels(asked, words.get("panels"), draft)
    y = draft.column("x", asked.data, value, "value")
    use = (asked.rows.subject >= 0) & (panel >= 0)
    use &= _read.in_groups(asked)[asked.rows.subject]
    label = asked.data.label(value)
    _points.say_missing(
        asked, draft, use, {f"with missing {_read.in_text(label)}": np.isnan(y)}
    )
    shown = use & ~np.isnan(y)
    _points.one_row_each(asked, np.flatnonzero(shown), panel)
    _points.check_log(draft, "x", y[shown])
    chart = _Chart(asked, draft, shown, y, panels, panel, count, words)
    chart.beside = legend_numbers
    chart.legend()
    if words.get("size") is None:
        rows = draft.grid(len(panels))[1]
        wide = max(5.6, min(chart.need, WIDE)) if len(panels) == 1 else WIDE
        draft.size = wide, HIGH if len(panels) == 1 else 0.4 + 2.5 * rows
        draft.grows = True
    chart.draw(label)
    alt = f"Cumulative distribution of {label}, "
    alt += _read.people_text(chart.people)
    return draft.finish(chart.rows, alt, x=("value",))


@dataclass
class _Chart:
    asked: Ask
    draft: Draft
    shown: Mask
    y: Floats
    panels: list[str]
    panel: Codes
    count: str
    words: Mapping[str, Any]
    beside: Any = True
    """``legend_numbers=``."""
    need: float = 0.0

    def __post_init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.groups = [
            (name, rows & self.shown)
            for name, _, rows in _points.all_groups(self.asked)
        ]
        self.names = [name for name, _ in self.groups]
        self.styles = _points.group_looks(self.asked, self.names, self.words)
        self.people = len(np.unique(self.asked.rows.subject[self.shown]))

    def _reach(self, found: Any, at: float) -> int:
        """How many subjects reach this value."""
        below = self.count == "at or below"
        return int(found.up_to(at) if below else found.from_(at))

    def _look(self, name: str) -> dict[str, Any]:
        style = self.styles[name]
        return {"color": style.line, "linestyle": style.dash}

    def legend(self) -> None:
        """The groups, with the number who reach each line of ``x_lines=``."""
        from ..stat.relation import cumulative

        lines, one = self.draft.lines["x"], len(self.panels) == 1
        cuts = sorted(lines) if one else []
        sign = _points.SIGNS[self.count]
        people = self.asked.rows.subject
        many = (len(np.unique(people[rows])) for _, rows in self.groups)
        known = {"n": [counts("n", many)]}
        reached = [cumulative(self.y[rows]) for _, rows in self.groups]
        at_lines = []
        for v in cuts:
            texts, numbers = [], []
            for found in reached:
                n = self._reach(found, v)
                share = _print.percent(n, found.n, ".1f") if found.n else "NA"
                texts.append(self.draft.local(f"{n} ({share}%)"))
                percent = 100 * n / found.n if found.n else None
                numbers.append({"count": n, "percent": percent})
            head = _axes.plain_text(v, self.draft.mark)
            if self.draft.dated["x"]:
                head = self.draft.plain_place("x", v)
            head = f"{sign} {head}"
            at_lines.append(Column(head, texts, numbers, 0))
        needs = {}
        if at_lines:
            known["x_lines"] = at_lines
        else:
            needs["x_lines"] = "x_lines=, such as x_lines={5: ''}, and one plot"
        if self.names == self.panels or not (cuts or self.draft.tells(self.names)):
            _points.no_table(self.beside)
            self.draft.note(f"n = {self.people}." if one else "")
            return
        heads, cells = beside_names(self.draft, self.beside, known, needs)
        entries = [
            Entry(name, "line", self._look(name), beside)
            for name, beside in zip(self.names, cells, strict=True)
        ]
        label = _points.by_label(self.asked)
        self.need = _points.small_table(self.draft, entries, heads, label)

    def draw(self, label: str) -> None:
        draft = self.draft
        across, down = draft.grid(len(self.panels))
        room = 0.75 * 72 * draft.size[0] / across
        heads = [_points.broken(p, room) for p in self.panels]
        if len(heads) > 1:
            many = np.bincount(self.panel[self.shown], minlength=len(heads))
            heads = [f"{h} (n = {n})" for h, n in zip(heads, many, strict=True)]
        axes = draft.page(heads)
        high = 0.72 * 72 * draft.size[1] / down
        side = _points.broken(f"Subjects {self.count} the value (%)", high)
        for i, ax in enumerate(axes):
            text = _points.broken(label, room)
            _points.set_axis(draft, ax, "x", self.y[self.shown], text, 8 // across + 2)
            draft.axis(ax, "y", 0, 100, side, most=6, percent=True)
            for name, rows in self.groups:
                self._steps(ax, i, name, self.y[rows & (self.panel == i)])

    def _steps(self, ax: Any, panel: int, name: str, values: Floats) -> None:
        from ..stat.relation import cumulative

        found = cumulative(values)
        if not found.n:
            return
        many = np.array([self._reach(found, v) for v in found.value])
        share = 100 * many / found.n
        self.rows += [
            {
                "panel": self.panels[panel], "group": name, "value": v, "count": int(n),
                "n": found.n, "percent": 100 * n / found.n,
            }
            for v, n in zip(found.value, many, strict=True)
        ]  # fmt: skip
        # The line starts and ends at the edges, where nobody and everybody is counted.
        low, high = sorted(ax.get_xlim())
        x = np.concatenate([[min(low, found.value[0])], found.value])
        x = np.append(x, max(high, found.value[-1]))
        if self.count == "at or below":
            up, how = [0.0, *share, 100.0], "steps-post"
        else:
            up, how = [100.0, *share, 0.0], "steps-pre"
        (line,) = ax.plot(x, up, drawstyle=how, zorder=3, **self._look(name))
        self.draft.tag(line, "steps")
        self.draft.count("steps", len(found.value) + 2)
