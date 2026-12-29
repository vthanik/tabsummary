"""What happened to one subject, and when: adverse events, medicines, doses."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._errors import InputError
from . import _one_subject as one
from . import _read
from ._base import WHOLE_DAYS, WIDE, Draft, Entry, Figure, figure
from ._colors import HAIR
from ._marks import Drawn, Mark, read_marks, stack, write


@figure(
    "panels", "numbers_below", "y_axis", "y_lines", "total", "pool", "per_page",
)  # fmt: skip
def timeline(
    data: IntoDataFrame | None = None,
    subject: str | int | Sequence[str | int] | None = None,
    *,
    bars: Mapping[str, Any] | None = None,
    time_unit: Literal["days", "weeks", "months", "years"] | None = "days",
    show_in: Literal["days", "weeks", "months", "years"] | None = None,
    **words: Any,
) -> Figure:
    """Draw the adverse events, medications and other periods of one subject over time.

    Each period is a bar. An arrow marks a period without a recorded end, or one that
    started before day 1. Use ``marks`` for events of a single day, and
    ``x_axis={"min": -30}`` to include the time before day 1. If the columns hold dates,
    the axis is a calendar that begins at the first date.

    Args:
        data: Data frame with the subjects, or with the bars. After ``ts.subject_data``,
            you can leave it out and name the data frames in ``bars``.
        subject: Id of the subject, as in the data: ``subject="01-701-1211"``. A list,
            ``["01-718-1170", "01-717-1174"]``, draws a page for each, with the same
            colors. The group of the subject is shown in the heading. You can leave it
            out only if the data contain a single subject.
        bars: What to draw. Each row of the data frame is a bar. Keys of a dictionary:
            ``"start"``, ``"end"``, ``"text"``, ``"color"``, ``"data"``, ``"where"`` and
            ``"id"``.
        time_unit: Unit of the time in the data: ``"days"``, ``"weeks"``, ``"months"``
            or ``"years"``. With days, a bar includes its last day, and there is no day
            0. ``None`` leaves the times as they are and labels the axis "Time". Dates
            have no unit.
        show_in: Unit to convert the times to, for example
            ``time_unit="days", show_in="months"``. Requires ``time_unit``. A month has
            30.4375 days, a year 365.25 days. It also converts ``marks``. Numbers in
            ``x_axis`` and ``x_lines`` are in the converted unit.
        **words: Parameters that all figures share, such as ``id``, ``by``, ``where``
            and ``colors``. ``help()`` lists those that this figure accepts.

    Returns:
        A `Figure`. Use ``.save()`` to write a file and ``.numbers`` to get the values
        drawn.

    Raises:
        InputError: A column, a group or a value does not exist, a parameter does not
            apply to this figure, or the data do not have the required rows.

    Examples:
        >>> import pandas as pd, tabular_summary as ts
        >>> effects = pd.DataFrame({
        ...     "id": [7, 7], "what": ["Rash", "Cough"], "from": [3, 9], "to": [5, None]
        ... })
        >>> plot = ts.plot.timeline(
        ...     effects, 7, id="id", bars={"start": "from", "end": "to", "text": "what"}
        ... )
        >>> plot.notes[-1]
        'Right arrow = no end recorded.'
    """
    data, subject = _read.split_first(data, subject)
    if not isinstance(bars, Mapping) or not bars:
        raise InputError(
            'timeline(): say what to draw: bars={"Adverse events": {"data": effects, '
            '"start": "first_day", "end": "last_day", "text": "term"}}.'
        )
    if not all(isinstance(v, Mapping) for v in bars.values()):
        bars = {"": bars}
    asked = _read.question("timeline", data, words, *bars.values())
    who = one.subjects_of(asked, subject)
    time = _read.time_of(time_unit, show_in)
    draft = Draft("timeline", words, asked.data)
    draft.grows = words.get("size") is None
    sections = [
        one.read_section(
            asked, str(name), said, who, time, draft,
            f"bars=, {name!r}" if name else "bars=", calendar=True,
        )
        for name, said in bars.items()
    ]  # fmt: skip
    if draft.dated["x"]:
        _read.no_unit(time_unit, show_in, "days")
        time = _read.Time()
    elif time.days:
        draft.note(WHOLE_DAYS)
    look = one.looks(sections, words.get("colors"))
    chart = _Chart(draft, sections, time, one.Bars(draft, look, time))
    shown = np.zeros(asked.people.count, bool)
    shown[who] = True
    ends = np.full(asked.people.count, np.nan)
    if draft.dated["x"]:
        known = [one.times_known(sections, s) for s in who]
        ends[who] = [draft.last(max(v)) if v else np.nan for v in known]
    else:
        ends[who] = [one.last_known(sections, s) / time.factor for s in who]
    chart.marks = [
        replace(m, day=m.day * time.factor)
        for m in read_marks(asked, words.get("marks"), draft, shown, ends)
    ]
    for s in who:
        chart.page(s, one.title_of(asked, s), words.get("size"))
    chart.bars.explain(chart.low)
    one.legend(draft, sections, chart.bars)
    draft.legend([Entry(m.name, "point", m.look) for m in chart.marks], "Events")
    titles = "; ".join(one.title_of(asked, s) for s in who)
    many = sum(r["part"] == "bar" for r in chart.bars.rows)
    alt = f"Timeline of {titles}: {many} bars"
    return draft.finish(chart.bars.rows, alt, x=("start", "end"))


@dataclass
class _Chart:
    draft: Draft
    sections: Sequence[one.Section]
    time: _read.Time
    bars: one.Bars
    marks: Sequence[Mark] = ()
    low: float = 0.0

    def page(self, subject: int, title: str, size: Any) -> None:
        draft = self.draft
        days = [d for m in self.marks for d in m.day[m.subject == subject]]
        known, first = one.times_known(self.sections, subject), 0.0
        if draft.dated["x"]:
            first = min([*known, *days], default=draft.x.max or 0.0)
        self.low = min([first, *days]) if draft.x.min is None else draft.x.min
        lanes, sizes = self._lanes(subject)
        self._not_shown(subject)
        if size is None:
            draft.size = (WIDE, max(1.3, len(lanes) * one.LANE + 0.75))
        (ax,) = draft.page([title])
        high = max([*known, *days, self.low + 1, first])
        high += one.room_for_open(self.sections, subject, high - self.low)
        draft.axis(
            ax, "x", self.low, high,
            "Date" if draft.dated["x"] else one.time_label(self.time),
            unit=self.time.unit, ends="data",
        )  # fmt: skip
        height = [float(len(lanes) - 1 - i) for i in range(len(lanes))]
        ax.set(ylim=(-0.6, len(lanes) - 0.4), yticks=[])
        ax.spines["left"].set_visible(False)
        ax.axvline(self.low, color=HAIR, lw=0.7, zorder=0.5)
        one.names_beside(ax, lanes, height)
        at = 0
        for name, count in sizes:
            part = slice(at, at + count)
            self.bars.draw(ax, title, name, lanes[part], height[part])
            at += count
        if self.marks:
            self._events(ax, title, subject, height[0])

    def _lanes(self, subject: int) -> tuple[list[one.Lane], list[tuple[str, int]]]:
        """All lanes from the top, and how many belong to each part."""
        lanes: list[one.Lane] = []
        sizes: list[tuple[str, int]] = []
        if self.marks:
            lanes.append(one.Lane("Events", marks=True, head=True))
            sizes.append(("", 1))
        for section in self.sections:
            own = one.lanes_of(section, subject, self.low)
            if section.name:
                own = [one.Lane(section.name, head=True), *own]
                own += [one.Lane("None")] if len(own) == 1 else []
            lanes += own
            sizes.append((section.name, len(own)))
        return lanes or [one.Lane("None")], sizes

    def _not_shown(self, subject: int) -> None:
        for section in self.sections:
            gone = [s for s in section.spans[subject] if one.gone(s, self.low)]
            if gone:
                first = one.before(self.low, self.time, self.draft)
                what = f"{len(gone)} ended before {first}, not shown."
                self.draft.note(f"{section.name}: {what}" if section.name else what)

    def _events(self, ax: Any, title: str, subject: int, y: float) -> None:
        placed = []
        for mark in self.marks:
            for who, day, said in zip(mark.subject, mark.day, mark.texts, strict=True):
                if who != subject:
                    continue
                text = f"{mark.name}, {self.draft.place_text('x', day, 1)}"
                line = self.draft.points(ax, mark.name, [day], [y], mark.look, text)
                self.draft.count(mark.name, 1)
                beside = write(ax, said, float(day), y, mark.marker)
                placed.append(Drawn(line, y, float(day), mark.marker, beside))
                full = f"{mark.name}: {said}" if said else mark.name
                self.bars.rows.append(
                    {
                        "part": "mark", "subject": title, "section": "Events",
                        "text": full, "color": None, "start": float(day),
                        "end": float(day), "value": None,
                    }
                )  # fmt: skip
        stack(self.draft, ax, placed)
