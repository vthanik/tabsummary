"""The best change of each subject, sorted. The pattern for the other figures."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Mask
from .._errors import InputError
from . import _read
from ._base import (
    HIGH,
    SIZE,
    WIDE,
    Draft,
    Entry,
    Figure,
    bar_look,
    figure,
    put,
)
from ._colors import EDGE, HATCHES, INK, UNKNOWN, Style, styles
from ._marks import Mark, read_marks

FEWEST = 14
"""Places on the axis, also with fewer subjects, so that a bar is never a block."""
STEP_OF_MARKS = 7.5


@dataclass(frozen=True)
class Bar:
    """One bar of the figure."""

    subject: int
    value: float
    part: int = 0
    """Which one of ``pair=``."""


@figure("x_lines", "numbers_below")
def waterfall(
    data: IntoDataFrame | None = None,
    value: str | None = None,
    *,
    color: str | Mapping[str, Any] | None = None,
    pair: str | None = None,
    **words: Any,
) -> Figure:
    """Draw a waterfall plot: one bar for each subject, sorted by height.

    It usually shows the best percent change in tumor size. To cut long bars and print
    their value instead, set ``y_axis={"max": 100}``.

    Args:
        data: Data frame with one row for each subject, or several if you select one
            with ``where`` or tell them apart with ``pair``. After ``ts.subject_data``,
            you can leave it out if the column is in the data frame of the subjects:
            ``patients.plot.waterfall("BESTCHG")``.
        value: Numeric column with the height of the bars, for example the best percent
            change in tumor size. The bars are sorted from the highest to the lowest.
            Subjects without a value have no bar, and a note counts them.
        color: What the color of the bars shows, usually the recorded response. It is
            never derived from the height of the bar, because a new lesion or a
            confirmation scan can change the response. Default: the groups in ``by``.
        pair: Column that tells the bars of a subject apart, such as the visit or the
            period, for example ``pair="MONTH"``. They are drawn side by side; the first
            is plain, the others are hatched. Select the bars with ``where``, and set
            their order and names in ``levels``. The higher bar determines the position
            of the subject. Without ``pair``, a second value of a subject raises an
            error.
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
        >>> scans = pd.DataFrame({"id": ["a", "b", "c"], "change": [12, -40, None]})
        >>> plot = ts.plot.waterfall(scans, "change", id="id")
        >>> plot.notes[0]
        '1 of 3 subjects is not shown: 1 with no value.'
    """
    data, value = _read.split_first(data, value)
    asked = _read.question("waterfall", data, words, color)
    value = _read.column(asked, value, 'value, such as "change".')
    draft = Draft("waterfall", words, asked.data, notes=asked.people.notes)
    bars, parts = _bars(asked, value, pair, draft)
    split = _read.group_split(asked)
    split = split if color is None else _read.split_by(asked, color, "color=")
    if split is None and words.get("colors") is not None:
        raise InputError("colors=: the bars get colors only with by= or color=.")
    names, panel = _read.panels_of(asked, words.get("panels"), [split])
    order = _sorted(bars)
    shown = np.zeros(asked.people.count, bool)
    shown[order] = True
    if panel is not None:
        lost = order[panel.code[order] < 0]
        if len(lost):
            draft.note(
                f"Not shown: {_read.people_text(len(lost))} with missing {panel.label}."
            )
        shown &= panel.code >= 0
        order = order[panel.code[order] >= 0]
    marks = read_marks(asked, words.get("marks"), draft, shown, None)
    if any(any(m.texts) for m in marks):
        raise InputError('marks=: "text" has no room between the bars. Leave it out.')
    look = (
        styles(
            split.levels, words.get("colors"), number=split.number, places=split.places
        )
        if split
        else {}
    )
    lists = [order if panel is None else order[panel.code[order] == i]
             for i in range(len(names))]  # fmt: skip
    per_page = words.get("per_page") or max([1, *map(len, lists)])
    pages = max(1, *(-(-len(v) // per_page) for v in lists))
    slots = max(FEWEST, min(per_page, max([1, *map(len, lists)])))
    chart = _Chart(asked, draft, value, bars, parts, split, look, marks, slots)
    down = draft.grid(len(names))[1]
    if words.get("size") is None and down > 1:
        draft.size = (WIDE, HIGH + (down - 1) * 2.5)
    for page in range(pages):
        axes = draft.page(names)
        for name, ax, many in zip(names, axes, lists, strict=True):
            chart.draw(
                ax, name, many[page * per_page : (page + 1) * per_page], len(many)
            )
    _legend(draft, split, look, parts, marks, shown)
    alt = f"Waterfall plot of {asked.data.label(value)}, "
    return draft.finish(chart.rows, alt + _read.people_text(int(shown.sum())))


def _bars(
    asked: Ask, value: str, pair: str | None, draft: Draft
) -> tuple[dict[int, list[Bar]], list[str]]:
    """The bars of each subject, and the names of the parts of ``pair=``."""
    data, subject = asked.data, asked.rows.subject
    y = data.floats(value, "value")
    inside = _read.in_groups(asked)
    use = (subject >= 0) & inside[subject]
    parts, part = [""], np.zeros(data.count, np.int64)
    if pair is not None:
        levels = _read.values_in_order(asked, data, data.need(pair, "pair="))
        parts, part = [v.label for v in levels], np.full(data.count, -1, np.int64)
        for i, level in enumerate(levels):
            part[level.mask] = i
        if (use & (part < 0) & ~np.isnan(y)).any():
            raise InputError(f"pair=: {pair} is empty in some rows.")
    out: dict[int, list[Bar]] = {}
    for i in map(int, np.flatnonzero(use & ~np.isnan(y))):
        own = out.setdefault(int(subject[i]), [])
        if any(b.part == part[i] for b in own):
            who = _read.subject_names(asked)[int(subject[i])]
            raise InputError(
                f"Subject {who} has more than one {value}. Choose one row with "
                "where=, or name the column that tells them apart with pair=."
            )
        own.append(Bar(int(subject[i]), float(y[i]), int(part[i])))
    has_row = np.zeros(asked.people.count, bool)
    has_row[subject[use]] = True
    has_bar = np.zeros(asked.people.count, bool)
    has_bar[list(out)] = True
    reasons = {
        "with no row in the data": int((inside & ~has_row).sum()),
        "with no value": int((has_row & ~has_bar).sum()),
    }
    draft.note(_read.not_shown(int(inside.sum()), reasons))
    return out, parts


def _sorted(bars: dict[int, list[Bar]]) -> Any:
    """The highest first. Of a pair, the higher bar counts."""
    return np.array(
        sorted(sorted(bars), key=lambda s: -max(b.value for b in bars[s])), np.int64
    )


@dataclass
class _Chart:
    asked: Ask
    draft: Draft
    value: str
    bars: dict[int, list[Bar]]
    parts: list[str]
    split: _read.Split | None
    look: dict[str, Style]
    marks: list[Mark]
    slots: int

    def __post_init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.names = _read.subject_names(self.asked)
        self.many_marks = max(
            (sum(s in m.subject for m in self.marks) for s in self.bars), default=0
        )

    def draw(self, ax: Any, panel: str, subjects: Any, total: int) -> None:
        low, high = self._axes(ax, total)
        left = max(self.slots - len(subjects), 0) / 2 if total <= self.slots else 0
        for place, subject in enumerate(subjects, 1):
            x = place + left
            ends = [
                self._bar(ax, panel, x, bar, low, high) for bar in self.bars[subject]
            ]
            self._marks(ax, panel, x, int(subject), max(ends, key=lambda e: abs(e[0])))

    def _axes(self, ax: Any, total: int) -> tuple[float, float]:
        values = [b.value for v in self.bars.values() for b in v]
        label = self.asked.data.label(self.value)
        self.draft.axis(ax, "y", min([0, *values]), max([0, *values]), label, most=6)
        low, high = sorted(ax.get_ylim())
        # Symbols and printed values need room beyond the bars, not a longer axis.
        ax.spines["left"].set_bounds(low, high)
        extra = (self.many_marks * STEP_OF_MARKS + 10) / 190 * (high - low)
        beyond = sorted([low - extra, high + extra], reverse=ax.yaxis_inverted())
        ax.set_ylim(*beyond)
        ax.set_xlim(0.2, self.slots + 0.8)
        ax.set_xticks([])
        said = self.draft.only_label("x")
        ax.set_xlabel(f"Subjects (n = {total})" if said is None else said)
        ax.spines["bottom"].set_visible(False)
        ax.axhline(0, color=INK, lw=0.8, zorder=2.5)
        return low, high

    def _bar(
        self, ax: Any, panel: str, x: float, bar: Bar, low: float, high: float
    ) -> tuple[float, float]:
        """Draws it, and gives its end and the room that a printed value takes."""
        many = len(self.parts)
        width = 0.84 / many
        x += (bar.part - (many - 1) / 2) * width
        end = min(max(bar.value, low), high)
        level = self.split.of(bar.subject) if self.split else None
        style = self.look[level] if level else plain_style(self.split is not None)
        look = bar_look(style)
        if bar.part:
            look["hatch"] = HATCHES[bar.part % len(HATCHES)]
        text = self.draft.number(bar.value, 0 if abs(bar.value) >= 10 else 1)
        tip = f"{self.names[bar.subject]}: {text}" + (f", {level}" if level else "")
        (patch,) = ax.bar(x, end, width=width, zorder=2, **look)
        self.draft.tag(patch, "bars", tip)
        self.draft.count("bars", 1)
        self.rows.append(
            {
                "part": "bar", "panel": panel, "subject": self.names[bar.subject],
                "pair": self.parts[bar.part], "color": level, "x": x,
                "value": bar.value, "drawn": end, "mark": None,
            }
        )  # fmt: skip
        if end == bar.value:
            return end, 0.0
        sign = 1 if bar.value > 0 else -1
        gap = 0.035 * (high - low) * sign
        ax.plot(
            [x - width / 2, x + width / 2], [end - 2 * gap, end - gap],
            color="white", lw=2.4, zorder=2.2, solid_capstyle="butt",
        )  # fmt: skip
        put(ax, text, x, end, 0, sign * 2, va="bottom" if sign > 0 else "top")
        return end, SIZE + 1

    def _marks(
        self, ax: Any, panel: str, x: float, subject: int, at: tuple[float, float]
    ) -> None:
        from matplotlib.transforms import offset_copy

        end, room = at
        sign = -1 if end < 0 else 1
        away = room + 5.5
        for mark in self.marks:
            if subject not in mark.subject:
                continue
            place = offset_copy(ax.transData, ax.figure, y=sign * away, units="points")
            look = {**mark.look, "transform": place}
            tip = f"{self.names[subject]}: {mark.name}"
            self.draft.points(ax, mark.name, [x], [end], look, tip)
            self.draft.count(mark.name, 1)
            away += STEP_OF_MARKS
            self.rows.append(
                {
                    "part": "mark", "panel": panel, "subject": self.names[subject],
                    "pair": "", "color": None, "x": x, "value": None, "drawn": end,
                    "mark": mark.name,
                }
            )  # fmt: skip


def plain_style(unknown: bool) -> Style:
    """A bar without a class: white if one is missing, else the first color."""
    fill = UNKNOWN if unknown else "#8FB1DC"
    return Style(EDGE, fill, "-", "circle")


def _legend(
    draft: Draft, split: Any, look: dict[str, Style], parts: list[str],
    marks: list[Mark], shown: Mask,
) -> None:  # fmt: skip
    draft.legend(class_entries(split, look, shown), split.label if split else "")
    if len(parts) > 1:
        plain = plain_style(split is not None)
        entries = [
            Entry(p, "bar", bar_look(plain) | {"hatch": HATCHES[i % len(HATCHES)]})
            for i, p in enumerate(parts)
        ]
        draft.legend(entries, "Bars")
    draft.legend([m.entry for m in marks])


def class_entries(
    split: _read.Split | None, look: dict[str, Style], shown: Mask
) -> list[Entry]:
    """The levels with their number of subjects."""
    if split is None:
        return []
    counts = dict(zip(split.levels, split.counts(shown), strict=True))
    out = [
        Entry(f"{name} ({counts[name]})", "bar", bar_look(look[name]))
        for name in split.in_legend({k for k, n in counts.items() if n})
    ]
    if lost := int(shown.sum()) - sum(counts.values()):
        out.append(Entry(f"Not recorded ({lost})", "bar", bar_look(plain_style(True))))
    return out
