"""Laboratory values: the start against the highest, lowest or last value after it."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np

from .._ask import Ask
from .._data import Codes, Floats, Mask
from .._errors import InputError, one_of
from . import _axes, _points, _read
from ._base import Draft, Entry, Figure, figure
from ._colors import SOFT, STRIPE
from ._legend_numbers import Column, beside_names, counts, prints

TAKE = {"highest": "Highest", "lowest": "Lowest", "last": "Last"}


@dataclass(frozen=True)
class Pair:
    """One point: a subject, or a subject in one panel."""

    subject: int
    panel: int
    group: int
    start: float
    later: float
    low: float
    """The limits of normal of this subject, ``nan`` if there is none."""
    high: float


@figure("total", "pool", "numbers_below", "per_page", also=("symbols",))
def shift(
    data: Any = None,
    value: str | None = None,
    *,
    start: Any = None,
    take: str = "highest",
    time: str | None = None,
    low: str | float | None = None,
    high: str | float | None = None,
    multiples: bool = False,
    legend_numbers: Any = True,
    **words: Any,
) -> Figure:
    """One point for each subject: the value at the start against a later one.

    Points above the diagonal line went up. The legend counts who became high or low.

    Args:
        data: A table with one or more rows for each subject. ``where=`` chooses the
            test: ``{"PARAMCD": "ALT"}``.
        value: The column with the values.
        start: The column with the value at the start, or which rows hold it:
            ``{"ABLFL": "Y"}``. Those rows are then no later values.
        take: ``"highest"``, ``"lowest"`` or ``"last"`` of the later values.
        time: The column with the day or visit number, needed for ``"last"``.
        low: The lower limit of normal: a column or a number.
        high: The upper limit of normal, the same way. If the limits differ between
            subjects, each one is judged by its own, and a band shows them all.
        multiples: ``True`` divides both values by the upper limit.
        legend_numbers: What stands beside the names of the groups: words such as
            ``["n", "high", "low"]``, a text with braces such as
            ``"{high}/{high_of}"`` or ``"{low}/{low_of}"``, or a dictionary with your
            headings. ``False``: only the names.

    Both axes always have the same range. ``y_axis="log"`` makes both logarithmic.

    Examples:
        >>> import pandas as pd, tabular_summary as ts
        >>> labs = pd.DataFrame(
        ...     {"id": [1, 1, 2, 2], "alt": [20, 55, 30, 28], "base": [18, 18, 31, 31]}
        ... )
        >>> plot = ts.plot.shift(labs, "alt", id="id", start="base", high=40)
        >>> plot.numbers["later"].to_list()
        [55.0, 30.0]
    """
    data, value = _read.split_first(data, value)
    asked = _read.question("shift", data, words)
    value = _read.column(asked, value, 'value, such as "result".')
    one_of(take, TAKE, "take")
    if take == "last" and time is None:
        raise InputError('shift(): take="last" needs time=, the day of each value.')
    if multiples and high is None:
        raise InputError("shift(): multiples=True needs high=, the upper limit.")
    draft = Draft("shift", words, asked.data, notes=asked.people.notes)
    names, code = _points.single_groups(asked)
    panels, panel = _points.row_panels(asked, words.get("panels"), draft)
    pairs = _pairs(asked, value, start, take, time, (low, high), code, panel, draft)
    if multiples:
        pairs = _divided(pairs, draft)
    _points.same_axes(draft)
    chart = _Chart(asked, draft, pairs, names, panels, words, low, high)
    chart.multiples, chart.beside = multiples, legend_numbers
    chart.legend()
    if words.get("size") is None:
        width, height = _points.square_size(len(panels))
        draft.size = max(width, min(chart.need, 7.2)), height
        draft.grows = True
    label = asked.data.label(value) + (" (times the upper limit)" if multiples else "")
    chart.draw(f"{label} at the start", f"{TAKE[take]} {label} after the start")
    shown = _read.people_text(len({p.subject for p in pairs}))
    alt = f"{TAKE[take]} {label} against the value at the start, {shown}"
    return draft.finish(chart.rows, alt)


# ---- the numbers


def _limit(asked: Ask, said: Any, word: str) -> Floats:
    """The limit for each row."""
    if said is None:
        return np.full(asked.data.count, np.nan)
    if isinstance(said, str):
        return asked.data.floats(asked.data.need(said, word), word)
    if isinstance(said, bool) or not isinstance(said, int | float):
        raise InputError(f"{word}: write a column or a number, not {said!r}.")
    return np.full(asked.data.count, float(said))


def _one(asked: Ask, values: Floats, subject: int, what: str, help_: str) -> float:
    """The one value that all these rows have."""
    different = np.unique(values[~np.isnan(values)])
    if len(different) > 1:
        raise InputError(
            f"Subject {_read.subject_names(asked)[subject]} has more than one {what}: "
            f"{different[0]:g} and {different[1]:g}. {help_}"
        )
    return float(different[0]) if len(different) else np.nan


def _pairs(
    asked: Ask, value: str, start: Any, take: str, time: str | None,
    limits: tuple[Any, Any], group: Codes, panel: Codes, draft: Draft,
) -> list[Pair]:  # fmt: skip
    data, subject = asked.data, asked.rows.subject
    y = data.floats(value, "value")
    day = np.zeros(len(y)) if time is None else data.floats(data.need(time, "time="))
    low, high = (
        _limit(asked, v, w) for v, w in zip(limits, ("low=", "high="), strict=True)
    )
    first, later = _start(asked, start, y)
    use = (subject >= 0) & (group >= 0) & (panel >= 0)
    out: list[Pair] = []
    reasons = {"without a value at the start": 0, "without a later value": 0}
    seen = np.unique(np.column_stack([panel[use], subject[use]]), axis=0)
    for p, s in seen.tolist():
        rows = use & (panel == p) & (subject == s)
        help_ = "Choose one test with where=, or one figure for each with panels=."
        begin = _one(asked, first[rows], s, "value at the start", help_)
        after = rows & later & ~np.isnan(y)
        if time is not None and isinstance(start, Mapping):
            began = day[rows & ~later]
            after &= day > (began.max() if len(began) else -np.inf)
        if np.isnan(begin) or not after.any():
            reasons[[*reasons][int(not np.isnan(begin))]] += 1
            continue
        place = _place(y, day, after, take)
        out.append(
            Pair(
                s, p, int(group[place]), begin, float(y[place]),
                _one(asked, low[rows], s, "lower limit", help_),
                _one(asked, high[rows], s, "upper limit", help_),
            )
        )  # fmt: skip
    _count_lost(asked, use, reasons, len(seen), draft)
    return out


def _start(asked: Ask, start: Any, y: Floats) -> tuple[Floats, Mask]:
    """The value at the start in its rows, and which rows are later values."""
    data = asked.data
    if isinstance(start, Mapping):
        rows = data.where(start, "start=")
        return np.where(rows, y, np.nan), ~rows
    if start is None:
        raise InputError(
            'shift(): start= is the column with the value at the start, "baseline", or '
            'says which rows hold it: {"visit": "Start"}.'
        )
    column = data.need(start, "start=")
    return data.floats(column, "start="), np.ones(data.count, bool)


def _place(y: Floats, day: Floats, rows: Mask, take: str) -> int:
    """The row with the value to show."""
    key = {"highest": y, "lowest": -y, "last": day}[take]
    found = np.flatnonzero(rows)
    key = np.where(np.isnan(key[found]), -np.inf, key[found])
    best = found[key == key.max()]
    if take == "last" and len(np.unique(y[best])) > 1:
        raise InputError(
            'take="last": a subject has two values at its last time. Choose one of '
            "them with where=."
        )
    return int(best[0])


def _count_lost(
    asked: Ask, use: Mask, reasons: dict[str, int], pairs: int, draft: Draft
) -> None:
    """Without panels, count subjects. With them, a subject counts in each panel."""
    inside = _read.in_groups(asked)
    here = np.zeros(asked.people.count, bool)
    here[asked.rows.subject[use]] = True
    none = {"without a row in the data": int((inside & ~here).sum())}
    if pairs == int(here.sum()):
        draft.note(_read.not_shown(int(inside.sum()), none | reasons))
        return
    draft.note(_read.not_shown(int(inside.sum()), none))
    if gone := {k: n for k, n in reasons.items() if n}:
        why = ", ".join(f"{n} {reason}" for reason, n in gone.items())
        draft.note(
            f"In all panels together, {sum(gone.values())} points are missing: {why}."
        )


def _divided(pairs: list[Pair], draft: Draft) -> list[Pair]:
    out = [
        Pair(p.subject, p.panel, p.group, p.start / p.high, p.later / p.high,
             p.low / p.high, 1.0)
        for p in pairs
        if p.high > 0
    ]  # fmt: skip
    if lost := len(pairs) - len(out):
        draft.note(f"{lost} without an upper limit not shown.")
    return out


# ---- the drawing


@dataclass
class _Chart:
    asked: Ask
    draft: Draft
    pairs: list[Pair]
    names: list[str]
    panels: list[str]
    words: Mapping[str, Any]
    low: Any
    high: Any
    multiples: bool = False
    beside: Any = True
    """``legend_numbers=``."""
    need: float = 0.0
    """Width of the legend in inches."""

    def __post_init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        styles = _points.group_looks(self.asked, self.names, self.words)
        many, alone = len(self.pairs), len(self.names) == 1
        self.looks = [_points.cloud_look(styles[n], many, alone) for n in self.names]

    def draw(self, x_label: str, y_label: str) -> None:
        across = min(len(self.panels), 3)
        room = 0.7 * min(72 * self.draft.size[0] / across, 300)
        heads = [self._heading(i, 1.15 * room) for i in range(len(self.panels))]
        axes = self.draft.page(heads)
        seen = [v for p in self.pairs for v in (p.start, p.later)] or [0.0, 1.0]
        limits = [v for p in self.pairs for v in (p.low, p.high) if v == v]
        low, high = min([*seen, *limits]), max([*seen, *limits])
        if self.draft.y.log and low <= 0:
            raise InputError(
                "y_axis=: a log axis has no place for a value of 0 or less. Leave "
                "these values out with where=."
            )
        beyond = covered = 0
        near = self.draft.y.log and self.draft.y.base == 10
        if near:
            low, high = _axes.near_ends(low, high)
        ends = "data" if near else "ticks"
        for i, ax in enumerate(axes):
            for which, text in (("x", x_label), ("y", y_label)):
                label = _points.broken(text, room)
                self.draft.axis(ax, which, low, high, label, ends=ends, most=5)
            ax.set_box_aspect(1)
            _points.diagonal(ax)
            self._limits(ax)
            beyond += self._cloud(ax, i)
            here = [(p.start, p.later) for p in self.pairs if p.panel == i]
            covered += len(here) - len(set(here))
        self.draft.note(_points.beyond_text(beyond))
        self.draft.note(_points.covered_text(covered))
        self._say_limits()
        found = self._marks(axes)
        self.draft.legend([m.entry for m in found], "Marks")

    def _heading(self, i: int, room: float) -> str:
        if self.panels == [""] or self.high is None:
            return _points.broken(self.panels[i], room)
        high, of = _became([p for p in self.pairs if p.panel == i], "high")
        name = _points.broken(self.panels[i], room)
        return f"{name}\nBecame high: {high} of {of}"

    def _cloud(self, ax: Any, panel: int) -> int:
        pairs = [p for p in self.pairs if p.panel == panel]
        who = _read.subject_names(self.asked)
        x, y = (np.array([getattr(p, k) for p in pairs]) for k in ("start", "later"))
        tips = [f"{who[p.subject]}: {p.start:g} to {p.later:g}" for p in pairs]
        self.rows += [
            {
                "panel": self.panels[panel], "group": self.names[p.group],
                "subject": who[p.subject], "start": p.start, "later": p.later,
                "low": p.low, "high": p.high,
            }
            for p in pairs
        ]  # fmt: skip
        group = np.array([p.group for p in pairs], np.int64)
        return _points.draw_cloud(
            self.draft, ax, "points", x, y, group, self.looks, tips, len(self.pairs)
        )

    def _ends(self, which: str) -> list[float]:
        """The different limits: none, one, or the smallest and the largest."""
        found = sorted({v for p in self.pairs if (v := getattr(p, which)) == v})
        return found if len(found) < 2 else [found[0], found[-1]]

    def _limits(self, ax: Any) -> None:
        dashed: Any = (0, (4, 3))
        for which in ("low", "high"):
            ends = self._ends(which)
            for line, span in ((ax.axvline, ax.axvspan), (ax.axhline, ax.axhspan)):
                if len(ends) == 1:
                    line(ends[0], color=SOFT, lw=0.8, ls=dashed, zorder=1.4)
                elif ends:
                    span(*ends, color=STRIPE, lw=0, zorder=0.5)
                    for v in ends:
                        line(v, color=SOFT, lw=0.5, ls=dashed, zorder=1.4)

    def _say_limits(self) -> None:
        """What the lines are, with their numbers."""
        texts, lines = [], []
        for which, name in (("low", "lower"), ("high", "upper")):
            ends = [_points.short(self.draft, v) for v in self._ends(which)]
            if ends:
                texts.append(f"{name} limit of normal ({' to '.join(ends)})")
                lines.append(len(ends))
        note = "Solid line: no change."
        if texts:
            note += f" Dashed lines: {' and '.join(texts)}."
        if 2 in lines and not self.multiples:
            note += (
                " The limits differ between subjects; each one is judged by its own."
            )
        self.draft.note(note)
        one = len(self.panels) == 1  # else those of high stand above each plot
        high = self.high is not None and (not one or self._prints("high"))
        low = self.low is not None and one and self._prints("low")
        if high or low:
            also = "" if not low else ", and the same for low"
            if high:
                self.draft.note(
                    "Became high: above the upper limit later, of all who were not "
                    f"above it at the start{also}."
                )
            else:
                self.draft.note(
                    "Became low: below the lower limit later, of all who were not "
                    "below it at the start."
                )

    def _prints(self, word: str) -> bool:
        return prints(self.beside, word) or prints(self.beside, f"{word}_of")

    def _marks(self, axes: list[Any]) -> list[Any]:
        said = self.words.get("marks")
        if said is None:
            return []
        subjects = np.array([p.subject for p in self.pairs], np.int64)
        _points.one_point_each(subjects, "marks=")
        points = {p.subject: (axes[p.panel], p.start, p.later) for p in self.pairs}
        return _points.draw_marks(self.asked, self.draft, said, points)

    def legend(self) -> None:
        """The groups, with the numbers who became high or low."""
        one, many = len(self.panels) == 1, len(self.names)
        by = [w for w in ("high", "low") if one and getattr(self, w) is not None]
        if not by and (many == 1 or self.names == self.panels):
            _points.no_table(self.beside)
            return
        label = _points.by_label(self.asked)
        own = [[p for p in self.pairs if p.group == i] for i in range(many)]
        people = [len({p.subject for p in pairs}) for pairs in own]
        if not by and self.beside is True:
            entries = _points.group_entries(self.names, self.looks, people)
            self.draft.legend(entries, label)
            return
        known = {"n": [counts("n", people)]}
        needs: dict[str, str] = {}
        for w in ("high", "low"):
            if w not in by:
                missing = f"{w}=, the limit" if one else "one plot, not panels="
                needs |= {w: missing, f"{w}_of": missing}
                continue
            found = [_became(pairs, w) for pairs in own]
            texts = [f"{went} of {could}" for went, could in found]
            fields = [{w: went, f"{w}_of": could} for went, could in found]
            known[w] = [Column(f"Became {w}", texts, fields)]
        heads, cells = beside_names(self.draft, self.beside, known, needs)
        if many == 1 and not heads:
            return
        entries = [
            Entry(name, "point", look, beside)
            for name, look, beside in zip(self.names, self.looks, cells, strict=True)
        ]
        self.need = _points.small_table(self.draft, entries, heads, label) - 0.4


def _became(pairs: list[Pair], which: str) -> tuple[int, int]:
    """How many went over their own limit, and how many could."""
    sign = 1 if which == "high" else -1
    known = [p for p in pairs if getattr(p, which) == getattr(p, which)]
    could = [p for p in known if sign * (p.start - getattr(p, which)) <= 0]
    went = [p for p in could if sign * (p.later - getattr(p, which)) > 0]
    return len(went), len(could)
