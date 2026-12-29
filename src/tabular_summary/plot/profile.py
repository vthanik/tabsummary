"""One subject in several panels above each other, all with the same time axis."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import pairwise
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import text_of
from .._errors import InputError, nearest
from .._groups import many
from . import _axes, _read
from . import _one_subject as one
from ._base import (
    SIZE,
    STEP,
    WIDE,
    Draft,
    Entry,
    Figure,
    bar_look,
    figure,
    point_look,
    wide,
)
from ._base import put as put_text
from ._canvas import shorter
from ._colors import EDGE, HAIR, INK, LINES, Style
from ._labels import Label, place_labels
from ._marks import Drawn, stack, write

COMMON = ("data", "where", "id", "color")
AXIS = ("y_axis", "y_lines")
WORDS = {
    "value": (*COMMON, "value", "day", "low", "high", "text", *AXIS),
    "amount": (*COMMON, "value", "start", "end", *AXIS),
    "bar": (*COMMON, "start", "end", "text"),
    "symbol": (*COMMON, "day", "text"),
}
"""The kinds of panels, and the words that each of them knows."""
RANGE = "#E6EFE9"
LANE = 0.26
"""Height of a line with its name, in inches."""
UP, DOWN = 0.21, 0.27
"""Where the name and the bar stand in it."""
INCHES = {"value": 0.72, "amount": 0.45}
WITH_TEXT = 1.5
"""A curve with its values beside the points."""
MOST = 6
"""More levels than this get a line for each, not a symbol for each."""
SIGNS = {"above": "^", "below": "v", "": "o"}


@figure(
    "panels", "numbers_below", "y_axis", "y_lines", "total", "pool", "per_page",
    "marks",
)  # fmt: skip
def profile(
    data: IntoDataFrame | None = None,
    subject: str | int | Sequence[str | int] | None = None,
    *,
    panels: Mapping[str, Mapping[str, Any]] | None = None,
    time_unit: Literal["days", "weeks", "months", "years"] | None = "days",
    show_in: Literal["days", "weeks", "months", "years"] | None = None,
    **words: Any,
) -> Figure:
    """Draw a patient profile: all data of one subject over time.

    It can combine doses, laboratory values, events and responses. Each panel shows one
    type of data below a common time axis. The keys in ``panels`` determine what is
    drawn.

    Args:
        data: Data frame with the subjects, or the one that the panels use. After
            ``ts.subject_data``, you can leave it out and name the data frames in
            ``panels``.
        subject: Id of the subject, as in the data: ``subject="01-701-1239"``. A list,
            ``["01-701-1239", "01-709-1102"]``, draws a page for each. The group of the
            subject is shown in the heading. You can leave it out only if the data
            contain a single subject.
        panels: Panels of the figure, from top to bottom. The key is the heading, the
            value a dictionary with the columns:
            ``panels={"ALT (U/L)": {"data": adlb, "value": "AVAL", "day": "ADY"}}``. In
            other figures, ``panels`` is a single column.
        time_unit: Unit of the time in the data: ``"days"``, ``"weeks"``, ``"months"``
            or ``"years"``. With days, a bar includes its last day, and there is no day
            0. ``None`` leaves the times as they are and labels the axis "Time".
        show_in: Unit to convert the times to, for example
            ``time_unit="days", show_in="months"``. Requires ``time_unit``. A month has
            30.4375 days, a year 365.25 days. All panels share this axis. Numbers in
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
        >>> labs = pd.DataFrame({"id": 7, "day": [1, 8, 15], "alt": [22, 90, 41]})
        >>> plot = ts.plot.profile(labs, 7, id="id", panels={
        ...     "ALT (U/L)": {"value": "alt", "day": "day", "low": 0, "high": 45},
        ... })
        >>> list(plot.frame["range"])
        ['', 'above', '']
    """
    data, subject = _read.split_first(data, subject)
    if not isinstance(panels, Mapping) or not panels:
        raise InputError(
            'profile(): say what to draw: panels={"Weight (kg)": {"data": visits, '
            '"value": "weight", "day": "day"}}.'
        )
    asked = _read.question("profile", data, words, *panels.values())
    who = one.subjects_of(asked, subject)
    time = _read.time_of(time_unit, show_in)
    draft = Draft("profile", words, asked.data)
    draft.grows = words.get("size") is None
    found = [
        _read_panel(asked, str(name), said, who, time, draft)
        for name, said in panels.items()
    ]
    if time.days and any(p.kind in ("amount", "bar") for p in found):
        draft.note(
            "Bars extend from the start of the first day to the end of the last day."
        )
    look = one.looks([p.section for p in found], words.get("colors"))
    for p in found:
        if p.section.split is None and p.kind in ("value", "symbol"):
            line = LINES[0] if p.kind == "value" else INK
            if p.name in (words.get("colors") or {}):
                line = look[p.name].fill
            look[p.name] = replace(look[p.name], line=line)
    chart = _Chart(draft, found, time, look, one.Bars(draft, look, time))
    draft.closer = 0.9  # names stand between the bars
    for s in who:
        chart.page(s, one.title_of(asked, s), words.get("size"))
    chart.bars.explain(chart.low)
    chart.legend()
    titles = "; ".join(one.title_of(asked, s) for s in who)
    names = ", ".join(p.name for p in found)
    return draft.finish(chart.bars.rows, f"Profile of {titles}. Panels: {names}")


# ---- reading


@dataclass(frozen=True)
class _Point:
    day: float
    value: float = 0.0
    level: str | None = None
    low: float = -np.inf
    high: float = np.inf
    text: str = ""

    @property
    def side(self) -> str:
        """Above or below the normal range, or empty."""
        if self.value > self.high:
            return "above"
        return "below" if self.value < self.low else ""


@dataclass(frozen=True)
class _Panel:
    name: str
    kind: str
    section: one.Section
    """The name, the levels, and the bars if there are any."""
    points: Mapping[int, list[_Point]] = field(default_factory=dict)
    said: Mapping[str, Any] = field(default_factory=dict)

    @property
    def lanes(self) -> bool:
        """Does each level of the symbols have its own line?"""
        split = self.section.split
        return self.kind == "symbol" and split is not None and len(split.levels) > MOST

    def times(self, subject: int) -> list[float]:
        return [p.day for p in self.points.get(subject, ())]


def _read_panel(
    asked: Ask, name: str, said: Any, who: Sequence[int], time: _read.Time, draft: Draft
) -> _Panel:
    word = f"panels=, {name!r}"
    every = list(dict.fromkeys(k for v in WORDS.values() for k in v))
    one.check_keys(said, every, word)
    kind = _kind(said, word)
    for key in said:
        if key not in WORDS[kind]:
            raise InputError(
                f"{word}: {key!r} has no meaning in this panel. "
                + nearest(key, WORDS[kind], "Its words are")
            )
    if kind in ("amount", "bar"):
        section = one.read_section(
            asked, name, said, who, time, draft, word, WORDS[kind]
        )
        return _Panel(name, kind, section, said=said)
    split, points = _read_points(asked, name, kind, said, who, time, draft, word)
    return _Panel(
        name, kind, one.Section(name, {s: [] for s in who}, split), points, said
    )


def _kind(said: Mapping[str, Any], word: str) -> str:
    """What the columns mean together."""
    has = {k for k in ("value", "day", "start", "end") if said.get(k) is not None}
    if "day" in has and has & {"start", "end"}:
        raise InputError(f'{word}: write "day", or "start" and "end", not both.')
    if "day" in has:
        return "value" if "value" in has else "symbol"
    if has & {"start", "end"}:
        return "amount" if "value" in has else "bar"
    raise InputError(
        f'{word}: say when: "day" for a value or an event of one day, "start" and '
        '"end" for something that lasts.'
    )


def _read_points(
    asked: Ask, name: str, kind: str, said: Mapping[str, Any], who: Sequence[int],
    time: _read.Time, draft: Draft, word: str,
) -> tuple[_read.Split | None, dict[int, list[_Point]]]:  # fmt: skip
    table, subject = one.rows_of(asked, said, word)
    keep = np.isin(subject, who)
    table, subject = table.keep(keep), subject[keep]
    day = table.floats(said["day"], f"{word}: day") * time.factor
    value = np.zeros(table.count)
    if kind == "value":
        value = table.floats(said["value"], f"{word}: value")
    lost = np.isnan(day) | np.isnan(value)
    if lost.any():
        what = "a missing day or value" if kind == "value" else "a missing day"
        draft.note(f"{name}: {many(int(lost.sum()), 'row')} with {what} not shown.")
    level: list[str | None] = [None] * table.count
    split = None
    if said.get("color") is not None:
        level, split = one.levels_in(asked, table, said["color"], f"{word}: color")
    text = [""] * table.count
    if said.get("text") is not None:
        own = table.values(table.need(said["text"], f"{word}: text"))
        text = ["" if v is None else text_of(v) for v in own]
    ends = []
    for key, none in (("low", -np.inf), ("high", np.inf)):
        at = said.get(key)
        limit = np.full(table.count, none)
        if isinstance(at, int | float) and not isinstance(at, bool):
            limit = np.full(table.count, float(at))
        elif at is not None:
            limit = table.floats(str(at), f"{word}: {key}")
        ends.append(np.where(np.isnan(limit), none, limit))
    points: dict[int, list[_Point]] = {int(s): [] for s in who}
    for i in np.flatnonzero(~lost):
        numbers = (float(v[i]) for v in (day, value, *ends))
        when, height, low, high = numbers
        points[int(subject[i])].append(
            _Point(when, height, level[i], low, high, text[i])
        )
    return split, {
        s: sorted(dict.fromkeys(p), key=lambda p: p.day) for s, p in points.items()
    }


# ---- drawing


def _along(ax: Any, corners: Any) -> list[tuple[float, float]]:
    """Places on a line, so close that no text can lie on it."""
    at = ax.transData.transform(corners) * 72 / ax.figure.dpi
    out = []
    for a, b in pairwise(at):
        steps = int(np.hypot(*(b - a)) // 4) + 1
        out.append(a + np.linspace(0, 1, steps, endpoint=False)[:, None] * (b - a))
    back = np.concatenate(out) * ax.figure.dpi / 72
    return [(float(x), float(y)) for x, y in ax.transData.inverted().transform(back)]


@dataclass
class _Chart:
    draft: Draft
    panels: Sequence[_Panel]
    time: _read.Time
    look: Mapping[str, Style]
    bars: one.Bars
    low: float = 0.0
    sides: set[str] = field(default_factory=set)
    """Which symbols and bands the legend must explain."""

    def page(self, subject: int, title: str, size: Any) -> None:
        draft = self.draft
        days = [d for p in self.panels for d in p.times(subject)]
        self.low = min([0.0, *days]) if draft.x.min is None else draft.x.min
        sections = [p.section for p in self.panels]
        high = max([one.last_known(sections, subject), *days, self.low + 1])
        high += one.room_for_open(sections, subject, high - self.low)
        lanes = {p.name: self._lanes(p, subject) for p in self.panels}
        inches = [
            WITH_TEXT
            if p.kind == "value" and p.said.get("text") is not None
            else INCHES.get(p.kind, self._lane(p) * len(lanes[p.name]))
            for p in self.panels
        ]
        if size is None:
            draft.size = (WIDE, max(1.6, sum(inches) + 0.27 * len(inches) + 0.75))
        axes = draft.page([""] * len(self.panels), columns=1)
        axes[0].get_gridspec().set_height_ratios(inches)
        above = 5 + (STEP if any(draft.lines["x"].values()) else 0)
        axes[0].set_title(title, pad=above + 1.5 * SIZE + 2, parse_math=False)
        for i, (ax, panel) in enumerate(zip(axes, self.panels, strict=True)):
            draft.axis(
                ax, "x", self.low, high, one.time_label(self.time),
                unit=self.time.unit, ends="data",
            )  # fmt: skip
            up = 5 if i else above
            put_text(
                ax, panel.name, 0, 1, 0, up, across="axes", up="axes", ha="left",
                va="bottom", weight="bold",
            )  # fmt: skip
            self._not_shown(panel, subject)
            if panel.kind in ("value", "amount"):
                self._numbers(ax, title, panel, subject)
            else:
                self._in_lanes(ax, title, panel, subject, lanes[panel.name])

    def _lanes(self, panel: _Panel, subject: int) -> list[one.Lane]:
        """The lines of a panel without numbers."""
        if panel.kind == "bar":
            found = one.lanes_of(panel.section, subject, self.low)
            return found or [one.Lane("None")]
        points = panel.points.get(subject)
        if panel.kind == "symbol" and not points:
            return [one.Lane("None")]
        if panel.lanes and points:
            names = dict.fromkeys(p.level or "Not recorded" for p in points)
            return [one.Lane(n) for n in names]
        return [one.Lane("")]

    def _lane(self, panel: _Panel) -> float:
        """The height of one line. One without names is lower."""
        return LANE if panel.kind == "bar" or panel.lanes else one.LANE

    def _not_shown(self, panel: _Panel, subject: int) -> None:
        gone = sum(one.gone(s, self.low) for s in panel.section.spans[subject])
        if gone:
            first = one.before(self.low, self.time, self.draft)
            self.draft.note(f"{panel.name}: {gone} ended before {first}, not shown.")

    # ---- panels with numbers

    def _numbers(self, ax: Any, title: str, panel: _Panel, subject: int) -> None:
        word = f"panels=, {panel.name!r}: "
        self.draft.y = _axes.read_axis(panel.said.get("y_axis"), word + "y_axis")
        self.draft.lines["y"] = _axes.read_lines(
            panel.said.get("y_lines"), word + "y_lines"
        )
        if panel.kind == "amount":
            shown = [
                s.value or 0.0
                for s in panel.section.spans[subject]
                if not one.gone(s, self.low)
            ]
            if shown:
                self.draft.axis(ax, "y", 0, max(shown), most=3)
                self.bars.amounts(ax, title, panel.section, subject)
        else:
            points = panel.points[subject]
            shown = [
                v for p in points for v in (p.value, p.low, p.high) if np.isfinite(v)
            ]
            if shown:
                self.draft.axis(ax, "y", min(shown), max(shown), most=5)
                self._curves(ax, title, panel, points)
        if not shown:
            ax.set(ylim=(0, 1), yticks=[])
            put_text(ax, "No data", 0, 0.5, 4, 0, across="axes", ha="left")

    def _curves(
        self, ax: Any, title: str, panel: _Panel, points: Sequence[_Point]
    ) -> None:
        self._band(ax, panel, points)
        levels: dict[str | None, list[_Point]] = {}
        for p in points:
            levels.setdefault(p.level, []).append(p)
        for level, own in levels.items():
            style = self.look[level or panel.name]
            x, y = [p.day for p in own], [p.value for p in own]
            ax.plot(x, y, color=style.line, ls=style.dash, lw=1.3, zorder=2)
            for side, sign in SIGNS.items():
                here = [p for p in own if p.side == side]
                if not here:
                    continue
                look = point_look(sign, style.line)
                look["markersize"] = 6.6 if side else 5.0
                name = f"{panel.name}: {level}" if level else panel.name
                self.draft.points(
                    ax, "values", [p.day for p in here], [p.value for p in here], look,
                    name,
                )  # fmt: skip
                self.sides |= {side} - {""}
        self.draft.count("values", len(points))
        self._texts(ax, panel, points)
        self._rows(title, panel, points)

    def _texts(self, ax: Any, panel: _Panel, points: Sequence[_Point]) -> None:
        """The texts of ``"text"``, beside their points."""
        (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
        inside = [p for p in points if x0 <= p.day <= x1 and y0 <= p.value <= y1]
        labels = [Label(p.text, p.day, p.value) for p in inside if p.text]
        if not labels:
            return

        def place() -> None:
            taken = [(p.day, p.value) for p in inside]
            for line in ax.lines:
                if line.get_gid() is None and len(line.get_xdata()) > 1:
                    taken += _along(ax, line.get_xydata())
            lost = place_labels(self.draft, ax, labels, taken)
            if lost:
                self.draft.note(
                    f"{panel.name}: {lost} points not labeled because of limited space."
                )

        self.draft.later.append(place)

    def _band(self, ax: Any, panel: _Panel, points: Sequence[_Point]) -> None:
        """The normal range. It can change from day to day, but not between tests."""
        limits = {(p.low, p.high) for p in points} - {(-np.inf, np.inf)}
        if not limits:
            return
        tests = {p.level for p in points}
        if len(limits) > 1 and len(tests) > 1:
            self.draft.note(
                f"{panel.name}: normal ranges not shown because they differ."
            )
            return
        self.sides.add("range")
        bottom, top = ax.get_ylim()
        days = np.array([p.day for p in points])
        middle = (days[1:] + days[:-1]) / 2
        left = np.r_[ax.get_xlim()[0], middle]
        right = np.r_[middle, ax.get_xlim()[1]]
        for p, a, b in zip(points, left, right, strict=True):
            low, high = max(p.low, bottom), min(p.high, top)
            if high > low and b > a:
                ax.fill_between([a, b], low, high, color=RANGE, lw=0, zorder=0.4)

    # ---- panels with lines of text

    def _in_lanes(
        self, ax: Any, title: str, panel: _Panel, subject: int, lanes: list[one.Lane]
    ) -> None:
        height = [float(len(lanes) - 1 - i) for i in range(len(lanes))]
        ax.set(ylim=(-0.5, len(lanes) - 0.5), yticks=[])
        ax.spines["left"].set_visible(False)
        ax.axvline(self.low, color=HAIR, lw=0.7, zorder=0.5)
        self._names(ax, panel, subject, lanes, height)
        if panel.kind == "bar":
            low = [y - DOWN for y in height]
            self.bars.draw(ax, title, panel.name, lanes, low, 0.36)
            return
        points = panel.points[subject]
        place = {lane.text: y for lane, y in zip(lanes, height, strict=True)}
        drawn = []
        for p in points:
            y = place[p.level or "Not recorded"] - DOWN if panel.lanes else 0.0
            look = self._symbol(panel, p.level)
            tip = f"{p.level or panel.name}, {self.draft.number(p.day, 1)}"
            line = self.draft.points(ax, "symbols", [p.day], [y], look, tip)
            text = write(ax, p.text, p.day, y)
            drawn.append(Drawn(line, y, p.day, look["marker"], text))
        self.draft.count("symbols", len(points))
        stack(self.draft, ax, drawn)
        self._rows(title, panel, points)

    def _names(
        self, ax: Any, panel: _Panel, subject: int, lanes: Sequence[one.Lane],
        height: Sequence[float],
    ) -> None:  # fmt: skip
        """Each name stands above its bar, so the time axis has the whole width."""
        low, high = ax.get_xlim()
        room = 72 * self.draft.size[0] - 60  # the axis is at least so wide
        points = panel.points.get(subject, ())
        for lane, y in zip(lanes, height, strict=True):
            if not lane.spans and lane.text == "None":
                put_text(ax, "None", low, y, 4, 0, ha="left")
            if lane.spans:
                first = lane.spans[0].start
                first = low if first != first else max(first, low)
                last = min(one.last_of(lane.spans), high)
            else:
                days = [
                    p.day for p in points if (p.level or "Not recorded") == lane.text
                ]
                if not days:
                    continue
                first, last = min(days), max(days)
            text = lane.spans[0].text if lane.spans else lane.text
            text = shorter(text, room / 2 - 10)
            left = (first - low) / (high - low) * room + wide(text) < room
            place, side = (first, "left") if left else (last, "right")
            put_text(ax, text, place, y + UP, 0, 0, ha=side)

    def _symbol(self, panel: _Panel, level: str | None) -> dict[str, Any]:
        if panel.lanes:
            return point_look("o", INK)
        style = self.look[level or panel.name]
        look = point_look(style.marker, style.line)
        return look | {"markeredgecolor": EDGE, "markersize": 7.0}

    def _rows(self, title: str, panel: _Panel, points: Sequence[_Point]) -> None:
        for p in points:
            number = panel.kind == "value"
            self.bars.rows.append(
                {
                    "part": "value" if number else "symbol", "subject": title,
                    "section": panel.name, "text": p.text or panel.name,
                    "color": p.level,
                    "start": p.day, "end": p.day, "value": p.value if number else None,
                    "low": p.low if np.isfinite(p.low) else None,
                    "high": p.high if np.isfinite(p.high) else None,
                    "range": p.side if number else None,
                }
            )  # fmt: skip

    # ---- the legend

    def legend(self) -> None:
        for panel in self.panels:
            split = panel.section.split
            if split is None or panel.lanes:
                continue
            if panel.kind in ("amount", "bar"):
                one.legend(self.draft, [panel.section], self.bars)
                continue
            seen = self.bars.seen(panel.name)
            names = split.in_legend(seen)
            if None in seen:
                names.append(panel.name)
            entries = []
            for name in names:
                style = self.look[name]
                text = "Not recorded" if name == panel.name else name
                look = {"color": style.line, "ls": style.dash, "lw": 1.3}
                kind = "line" if panel.kind == "value" else "point"
                if kind == "point":
                    look = self._symbol(panel, None if name == panel.name else name)
                entries.append(Entry(text, kind, look))
            self.draft.legend(entries, split.label)
        beyond = {"above": "Above the range", "below": "Below the range"}
        entries = [
            Entry(text, "point", point_look(SIGNS[side], INK))
            for side, text in beyond.items()
            if side in self.sides
        ]
        if "range" in self.sides:
            plain = Style(EDGE, RANGE, "-", "circle")
            entries.insert(0, Entry("Normal range", "bar", bar_look(plain)))
        self.draft.legend(entries, "Values")
