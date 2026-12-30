"""One line for each subject: how a value changes over time."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Floats, Mask, text_of
from .._errors import InputError, nearest
from . import _read
from ._base import (
    HIGH,
    STROKES,
    WIDE,
    Draft,
    Entry,
    Figure,
    figure,
    point_look,
    put,
    rows_below,
    spread,
)
from ._colors import EDGE, INK, LINES, Style, styled
from ._marks import read_marks, write

QUIET = "#C3C8CF"
"""Lines of the subjects that are not named in ``highlight=``."""


@figure("per_page", "total", "pool", also=("line_types", "symbols"))
def spider(
    data: IntoDataFrame | None = None,
    value: str | None = None,
    time: str | None = None,
    *,
    color: str | Mapping[str, Any] | None = None,
    highlight: str | int | Sequence[str | int] | None = None,
    from_zero: bool = True,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    show_in: Literal["days", "weeks", "months", "years"] | None = None,
    **words: Any,
) -> Figure:
    """Draw a spider plot: the change from baseline of each subject over time.

    It usually shows the percent change in tumor size. If there are too many lines, use
    ``panels`` for one panel for each group. A mark without ``"day"`` is placed at the
    end of the line.

    Args:
        data: Data frame with one row for each subject and time. Two values of a subject
            at the same time raise an error. Select one with ``where``.
        value: Numeric column with the change from baseline, for example the percent
            change in tumor size. For values that are not a change, set
            ``from_zero=False``.
        time: Numeric column with the time, such as days or months, drawn to scale. For
            visits with names, such as "Week 8", use ``ts.plot.lines``.
        color: What the color of the lines shows. Default: the groups in ``by``.
        highlight: Subjects to emphasize, with their ids as in the data, for example
            ``highlight=["C-028", "C-114"]``, or a single id. Their lines are bold and
            labeled, all others are gray. Without groups, each of them has its own color
            and symbol.
        from_zero: If ``True``, each line starts at time 0 with a change of 0, which is
            added if the data start after baseline. A note says so. A line with a value
            at time 0 or before is not changed. Use ``False`` for values that are not a
            change, such as a weight, and with a log axis, which has no 0.
        time_unit: Unit of the time in the data: ``"days"``, ``"weeks"``, ``"months"``
            or ``"years"``. It labels the axis and sets suitable ticks, such as every 6
            months. Default: the axis shows the label of the column.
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
        >>> import pandas as pd, tabsummary as ts
        >>> scans = pd.DataFrame(
        ...     {"id": ["a", "a", "b"], "week": [6, 12, 6], "change": [-20, -45, 15]}
        ... )
        >>> plot = ts.plot.spider(scans, "change", "week", id="id")
        >>> len(plot.numbers)
        5
    """
    data, value = _read.split_first(data, value)
    asked = _read.question("spider", data, words, color)
    value = _read.column(asked, value, 'value, such as "change".')
    time = _read.column(asked, time, 'time=, such as time="day".')
    if asked.people.id is None:
        raise InputError("spider(): name the column with the subject, id=.")
    scale = _read.time_of(time_unit, show_in)
    draft = Draft("spider", words, asked.data, notes=asked.people.notes)
    lines = _lines(asked, value, time, scale.factor, from_zero, draft)
    draft.holds("x", False)
    split = _read.group_split(asked)
    split = split if color is None else _read.split_by(asked, color, "color=")
    names, panel = _read.panels_of(asked, words.get("panels"), [split])
    shown = np.zeros(asked.people.count, bool)
    shown[list(lines)] = True
    if panel is not None and (lost := int((shown & (panel.code < 0)).sum())):
        what = f"{_read.people_text(lost)} with missing {panel.label}"
        draft.note(f"Not shown: {what}.")
        shown &= panel.code >= 0
    look = (
        styled(split.levels, words, number=split.number, places=split.places)
        if split
        else {}
    )
    if color is not None and words.get("line_types") is None:
        look = {k: replace(v, dash="-") for k, v in look.items()}  # the symbols differ
    end = np.full(asked.people.count, np.nan)
    for s, (x, _) in lines.items():
        end[s] = x[-1] / scale.factor
    marks = read_marks(asked, words.get("marks"), draft, shown, end)
    strong = _strong(asked, highlight, shown)
    down = draft.grid(len(names))[1]
    if words.get("size") is None and down > 1:
        draft.size = (WIDE, HIGH + (down - 1) * 2.5)
    web = _Web(asked, draft, lines, split, look, marks, scale.factor, strong)
    if strong and split is None:
        said = {w: words.get(w) for w in ("line_types", "symbols")}
        whole = {w: v for w, v in said.items() if isinstance(v, str)}
        web.own = styled([web.names[s] for s in strong], whole)
    label = _read.time_label(asked.data.label(time), time, scale.unit)
    for i, (name, ax) in enumerate(zip(names, draft.page(names), strict=True)):
        who = shown if panel is None else shown & (panel.code == i)
        ticks = web.axes(ax, asked.data.label(value), label, scale.unit)
        web.draw(ax, name, np.flatnonzero(who))
        _below(ax, words.get("numbers_below"), lines, np.flatnonzero(who), ticks)
    _legend(draft, split, look, marks, shown, strong)
    alt = f"Spider plot of {asked.data.label(value)}, "
    return draft.finish(web.rows, alt + _read.people_text(int(shown.sum())))


def _lines(
    asked: Ask, value: str, time: str, factor: float, from_zero: bool, draft: Draft
) -> dict[int, tuple[Floats, Floats]]:
    """Times and values of each subject, in order."""
    data, subject = asked.data, asked.rows.subject
    x, y = data.floats(time, "time=") * factor, data.floats(value, "value")
    inside = _read.in_groups(asked)
    use = (subject >= 0) & inside[subject]
    good = use & ~np.isnan(x) & ~np.isnan(y)
    no_time = int((use & np.isnan(x) & ~np.isnan(y)).sum())
    if no_time:
        what = "1 value" if no_time == 1 else f"{no_time} values"
        draft.note(f"Not shown: {what} with missing time.")
    out, added = {}, False
    for s in np.unique(subject[good]):
        own = good & (subject == s)
        order = np.argsort(x[own], kind="stable")
        xs, ys = x[own][order], y[own][order]
        if (np.diff(xs) == 0).any():
            at = float(xs[np.flatnonzero(np.diff(xs) == 0)[0]]) / factor
            raise InputError(
                f"Subject {_read.subject_names(asked)[s]} has two values of {value} "
                f"at {time} {at:g}. Choose one row with where=."
            )
        if from_zero and xs[0] > 0:
            xs, ys, added = np.r_[0.0, xs], np.r_[0.0, ys], True
        out[int(s)] = (xs, ys)
    if added:
        draft.note("All lines start at time 0 with a change of 0.")
    has_row = np.zeros(asked.people.count, bool)
    has_row[subject[use]] = True
    has_line = np.zeros(asked.people.count, bool)
    has_line[list(out)] = True
    reasons = {
        "with no row in the data": int((inside & ~has_row).sum()),
        "with no value": int((has_row & ~has_line).sum()),
    }
    draft.note(_read.not_shown(int(inside.sum()), reasons))
    return out


def _strong(asked: Ask, said: Any, shown: Any) -> list[int] | None:
    if said is None:
        return None
    names = _read.subject_names(asked)
    many = said if isinstance(said, list | tuple | set) else [said]
    out = []
    for one in many:
        found = [i for i in np.flatnonzero(shown) if names[i] == text_of(one)]
        if not found:
            here = [names[i] for i in np.flatnonzero(shown)]
            raise InputError(
                f"highlight=: subject {one!r} is not in this figure. "
                + nearest(one, here, "There are")
            )
        out += [int(i) for i in found]
    return out


End = tuple[float, float, str, Any]
"""The end of a strong line, its name and its color."""


class _Web:
    def __init__(
        self, asked: Ask, draft: Draft, lines: Mapping[int, tuple[Floats, Floats]],
        split: _read.Split | None, look: Mapping[str, Style], marks: Any, factor: float,
        strong: list[int] | None,
    ) -> None:  # fmt: skip
        self.draft, self.lines, self.split, self.look = draft, lines, split, look
        self.marks, self.factor, self.strong = marks, factor, strong
        self.names = _read.subject_names(asked)
        self.own: Mapping[str, Style] = {}
        """Without groups each strong line has its own color and symbol."""
        self.rows: list[dict[str, Any]] = []

    def axes(self, ax: Any, up: str, across: str, unit: str) -> list[float]:
        xs = [v for x, _ in self.lines.values() for v in x]
        xs += [d * self.factor for m in self.marks for d in m.day]
        ys = [v for _, y in self.lines.values() for v in y]
        # A log axis has no 0.
        ys = ys if self.draft.y.log and ys else [0, *ys]
        xs = xs if self.draft.x.log and xs else [0, *xs]
        self.draft.axis(ax, "y", min(ys), max(ys), up, most=6)
        ticks = self.draft.axis(
            ax, "x", min(xs), max(xs), across, unit=unit, ends="data",
            grid=False,
        )  # fmt: skip
        if not self.draft.y.log:
            ax.axhline(0, color=INK, lw=0.7, zorder=1.4)
        return ticks

    def draw(self, ax: Any, panel: str, subjects: Any) -> None:
        # The strong lines last, so that they lie on top.
        strong = self.strong or []
        ends: list[End] = []
        for s in sorted(subjects, key=lambda s: s in strong):
            x, y = self.lines[int(s)]
            level = self.split.of(int(s)) if self.split else None
            quiet = self.strong is not None and s not in strong
            style = self.look[level] if level else self.own.get(self.names[s])
            look = self._line(style, quiet, s in strong)
            tip = self.names[s] + (f", {level}" if level else "")
            line = self.draft.points(ax, "lines", x, y, look, tip)
            line.set_markevery(slice(int(x[0] == 0 and y[0] == 0), None))
            # A symbol at the edge stays whole. A line beyond the axis is cut there.
            line.set_clip_on(self._beyond(ax, x, y).any())
            self.draft.count("lines", len(x))
            if s in strong:
                ends.append((float(x[-1]), float(y[-1]), self.names[s], look["color"]))
            for a, b in zip(x, y, strict=True):
                self.rows.append(
                    {
                        "part": "line", "panel": panel, "subject": self.names[s],
                        "color": level, "mark": None, "time": float(a),
                        "value": float(b),
                    }
                )  # fmt: skip
        self._marks(ax, panel, subjects)
        self._names(ax, ends)
        self._outside(ax, subjects)

    def _line(self, style: Style | None, quiet: bool, strong: bool) -> dict[str, Any]:
        color, marker, dash = LINES[0], "o", "-"
        if style:
            color, marker, dash = style.line, style.marker, style.dash
        elif self.split is not None:
            color, marker = EDGE, "x"
        if quiet:
            return {"color": QUIET, "lw": 0.8, "zorder": 2}
        size = 4.4 if strong else 3.6
        edge, width = (color, 0.9) if marker in STROKES else ("white", 0.4)
        return {
            "color": color, "ls": dash, "lw": 1.9 if strong else 1.0, "marker": marker,
            "markersize": size, "markeredgecolor": edge, "markeredgewidth": width,
            "zorder": 3,
        }  # fmt: skip

    def _marks(self, ax: Any, panel: str, subjects: Any) -> None:
        for mark in self.marks:
            for s, day, said in zip(mark.subject, mark.day, mark.texts, strict=True):
                if s not in subjects:
                    continue
                x, y = self.lines[int(s)]
                at = day * self.factor
                height = float(np.interp(at, x, y))
                tip = f"{self.names[s]}: {mark.name}"
                look = {**mark.look, "zorder": 4}
                self.draft.points(ax, mark.name, [at], [height], look, tip)
                self.draft.count(mark.name, 1)
                write(ax, said, at, height, mark.marker)
                self.rows.append(
                    {
                        "part": "mark", "panel": panel, "subject": self.names[s],
                        "color": None, "mark": mark.name, "time": float(at),
                        "value": height,
                    }
                )  # fmt: skip

    def _names(self, ax: Any, ends: Sequence[End]) -> None:
        """The ids of the strong lines, at their ends and never on each other.

        A name that had to move away gets a thin line to the end of its own line.
        """
        if not ends:
            return
        far = 7 if len(ends) == 1 else 18
        texts = [
            put(
                ax, name, x, y, far, 0, ha="left", weight="bold", size=7.5, color=color,
                arrowprops={
                    "arrowstyle": "-", "color": color, "lw": 0.6, "relpos": (0, 0.5),
                    "shrinkA": 1, "shrinkB": 3,
                },
            )
            for x, y, name, color in ends
        ]  # fmt: skip

        def apart() -> None:
            dots = 72 / ax.figure.dpi
            places = [
                float(ax.transData.transform((x, y))[1]) * dots for x, y, _, _ in ends
            ]
            for text, old, new in zip(
                texts, places, spread(places, [9.5] * len(ends)), strict=True
            ):
                moved = abs(new - old) > 2
                text.xyann = (far if moved else 7, new - old)
                text.arrow_patch.set_visible(moved)

        self.draft.hook(apart)

    @staticmethod
    def _beyond(ax: Any, x: Floats, y: Floats) -> Mask:
        low, high = sorted(ax.get_ylim())
        left, right = sorted(ax.get_xlim())
        out: Mask = (y < low) | (y > high) | (x < left) | (x > right)
        return out

    def _outside(self, ax: Any, subjects: Any) -> None:
        many = sum(int(self._beyond(ax, *self.lines[int(s)]).sum()) for s in subjects)
        if many:
            what = "1 value" if many == 1 else f"{many} values"
            self.draft.note(f"Not shown: {what} outside the axis range.")


def _below(
    ax: Any, said: Any, lines: Mapping[int, tuple[Floats, Floats]], subjects: Any,
    ticks: Sequence[float],
) -> None:  # fmt: skip
    """Under each mark of the axis: subjects whose line reaches it."""
    if said is None or said is False:
        return
    if said is not True and said not in ("n", ["n"], ("n",)):
        raise InputError('numbers_below=: here it can only be "n".')
    last = np.array([lines[int(s)][0][-1] for s in subjects])
    texts = [str(int((last >= t - 1e-9).sum())) for t in ticks]
    rows_below(ax, {"Followed until here": {"Subjects": texts}}, ticks)


def _legend(
    draft: Draft, split: _read.Split | None, look: Mapping[str, Style], marks: Any,
    shown: Any, strong: list[int] | None,
) -> None:  # fmt: skip
    if split is not None:
        entries = []
        counts = dict(zip(split.levels, split.counts(shown), strict=True))
        for name in split.in_legend({k for k, n in counts.items() if n}):
            style = look[name]
            key = point_look(style.marker, style.line)
            key |= {"linestyle": style.dash, "linewidth": 1.4, "markersize": 5}
            entries.append(Entry(f"{name} ({counts[name]})", "line", key))
        if lost := int(shown.sum()) - sum(counts.values()):
            key = {"color": EDGE, "marker": "x", "markersize": 4, "linewidth": 1.4}
            entries.append(Entry(f"Not recorded ({lost})", "line", key))
        if strong is not None and int(shown.sum()) > len(strong):
            entries.append(Entry("Others", "line", {"color": QUIET, "linewidth": 1}))
        draft.legend(entries, split.label)
    draft.legend([m.entry for m in marks], "Events")
