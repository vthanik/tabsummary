"""Laboratory values: the start against the highest, lowest or last value after it."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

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
    least: float
    """The lowest and the highest value after the start, whichever is drawn."""
    most: float


@figure("total", "pool", "numbers_below", "per_page", also=("symbols",))
def shift(
    data: IntoDataFrame | None = None,
    value: str | None = None,
    *,
    start: str | Mapping[str, Any] | None = None,
    take: Literal["highest", "lowest", "last"] = "highest",
    time: str | None = None,
    low: str | float | Mapping[str | float, str] | None = None,
    high: str | float | Mapping[str | float, str] | None = None,
    diagonal: bool | float | Sequence[float] | Mapping[float, str] = True,
    multiples: bool = False,
    legend_numbers: bool | str | Sequence[str] | Mapping[str, str] = True,
    **words: Any,
) -> Figure:
    """Draw the value at baseline against a later value of each subject.

    Points above the diagonal are increases. With ``low`` and ``high``, the legend
    counts the subjects who became low or high. Both axes have the same range.
    ``y_axis="log"`` makes both logarithmic.

    Args:
        data: Data frame with one row for each subject, test and visit. Select a test
            with ``where={"PARAMCD": "ALT"}``, or use ``panels`` for one panel each.
        value: Numeric column with the measured values, for example ``value="AVAL"``.
            Its label is used for both axes, so include the unit in ``labels``, for
            example ``labels={"AVAL": "ALT (U/L)"}``.
        start: Baseline value of each subject. Required. For example
            ``start={"AVISIT": "Baseline"}``.
        take: Later value to show. One of ``"highest"``, ``"lowest"`` or ``"last"``.
        time: Numeric column with the day or the number of the visit, for example
            ``time="ADY"``. Required for ``take="last"``. For the other choices it is
            optional: if ``start`` is a condition, only values after baseline are then
            used.
        low: Lower limit of normal, drawn as a dashed line. The legend then shows how
            many of the subjects who were not low at baseline became low. For example
            ``low=2.1``. A dictionary writes a text at the line, for example ``low={2.1:
            "LLN"}``.
        high: Upper limit of normal, written as in ``low``, for example ``high=21`` or
            ``high="ANRHI"``. The legend then shows how many became high. If the limit
            differs between subjects, a band covers the range of the limits.
        diagonal: Lines at the same change for all subjects. ``True``: one line at no
            change. ``False``: no line. ``[0, 20]``: a line at no change, and one at an
            increase by 20. A dictionary writes a text at the line, for example
            ``diagonal={0: "", 20: "+20"}``.
        multiples: If ``True``, divides the values of each subject by their upper limit
            of normal, so that 2 means twice the limit. Requires ``high``. Use it if the
            limits differ a lot, or for tests with different units in ``panels``.
        legend_numbers: Results in the legend, beside the name of each group.
            - ``True``: all available results.
            - ``["n", "high"]``: a list, or a single name. ``"n"`` is the number of
              subjects, ``"high"`` and ``"low"`` the number who became high or low. They
              require ``high`` and ``low``.
            - ``"{high} of {high_of}"``: a Python format.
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
    low, low_text = _named(low, "low=")
    high, high_text = _named(high, "high=")
    changes = {0.0: ""} if diagonal is True else {}
    if not isinstance(diagonal, bool):
        changes = _axes.read_lines(diagonal, "diagonal")
    draft = Draft("shift", words, asked.data, notes=asked.people.notes)
    draft.texts_above = int(any((low_text, high_text, *changes.values())))
    names, code = _points.single_groups(asked)
    panels, panel = _points.row_panels(asked, words.get("panels"), draft)
    pairs = _pairs(asked, value, start, take, time, (low, high), code, panel, draft)
    if multiples:
        pairs = _divided(pairs, draft)
    _points.same_axes(draft)
    chart = _Chart(asked, draft, pairs, names, panels, words, low, high, take)
    chart.multiples, chart.beside = multiples, legend_numbers
    chart.changes, chart.texts = changes, {"low": low_text, "high": high_text}
    chart.legend()
    if words.get("size") is None:
        width, height = _points.square_size(draft, len(panels))
        draft.size = max(width, min(chart.need, 7.2)), height
        draft.grows = True
    label = asked.data.label(value) + (" (times the upper limit)" if multiples else "")
    if value in draft.nameless:
        unit = label.removeprefix(value)
        chart.draw(f"At the start{unit}", f"{TAKE[take]} after the start{unit}")
    else:
        chart.draw(f"{label} at the start", f"{TAKE[take]} {label} after the start")
    shown = _read.people_text(len({p.subject for p in pairs}))
    alt = f"{TAKE[take]} {label} against the value at the start, {shown}"
    return draft.finish(chart.rows, alt)


# ---- the numbers


def _named(said: Any, word: str) -> tuple[Any, str]:
    """A limit, and the text at its line: ``{"ANRHI": "ULN"}``."""
    if not isinstance(said, Mapping):
        return said, ""
    if len(said) != 1:
        raise InputError(f'{word}: write one limit and its text: {{40: "ULN"}}.')
    ((limit, text),) = said.items()
    return limit, str(text or "")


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
    reasons = {"with no baseline value": 0, "with no later value": 0}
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
                float(y[after].min()), float(y[after].max()),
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
    none = {"with no row in the data": int((inside & ~here).sum())}
    if pairs == int(here.sum()):
        draft.note(_read.not_shown(int(inside.sum()), none | reasons))
        return
    draft.note(_read.not_shown(int(inside.sum()), none))
    if gone := {k: n for k, n in reasons.items() if n}:
        why = ", ".join(f"{n} {reason}" for reason, n in gone.items())
        draft.note(
            f"In all panels combined, {sum(gone.values())} points are missing: {why}."
        )


def _divided(pairs: list[Pair], draft: Draft) -> list[Pair]:
    out = [
        Pair(p.subject, p.panel, p.group, p.start / p.high, p.later / p.high,
             p.low / p.high, 1.0, p.least / p.high, p.most / p.high)
        for p in pairs
        if p.high > 0
    ]  # fmt: skip
    if lost := len(pairs) - len(out):
        draft.note(f"Not shown: {lost} with no upper limit.")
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
    take: str
    multiples: bool = False
    beside: Any = True
    """``legend_numbers=``."""
    changes: Mapping[float, str] = field(default_factory=dict)
    """``diagonal=``: by change, the text at the line."""
    texts: Mapping[str, str] = field(default_factory=dict)
    """At the lines of ``low=`` and ``high=``."""
    need: float = 0.0
    """Width of the legend in inches."""

    def __post_init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        styles = _points.group_looks(self.asked, self.names, self.words)
        many, alone = len(self.pairs), len(self.names) == 1
        self.looks = [_points.cloud_look(styles[n], many, alone) for n in self.names]

    def draw(self, x_label: str, y_label: str) -> None:
        across = self.draft.grid(len(self.panels))[0]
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
            self._diagonals(ax)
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
        lines = [_points.broken(self.panels[i], room)]
        here = [p for p in self.pairs if p.panel == i]
        for which in ("low", "high") if len(self.panels) > 1 else ():
            if getattr(self, which) is not None:
                went, could = _became(here, which, self.take)
                lines.append(f"Became {which}: {went} of {could}")
        return "\n".join(lines)

    def _cloud(self, ax: Any, panel: int) -> int:
        pairs = [p for p in self.pairs if p.panel == panel]
        who = _read.subject_names(self.asked)
        x, y = (np.array([getattr(p, k) for p in pairs]) for k in ("start", "later"))
        tips = [f"{who[p.subject]}: {p.start:g} to {p.later:g}" for p in pairs]
        self.rows += [
            {
                "panel": self.panels[panel], "group": self.names[p.group],
                "subject": who[p.subject], "start": p.start, "later": p.later,
                "low": p.low, "high": p.high, "lowest": p.least, "highest": p.most,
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

    def _diagonals(self, ax: Any) -> None:
        """Lines at the same change. The text stands where the line leaves the plot."""
        low, high = sorted(ax.get_xlim())
        for change, text in self.changes.items():
            first, last = max(low, low - change), min(high, high - change)
            if first >= last:
                raise InputError(
                    f"diagonal=: a change of {change:g} lies beyond the axes."
                )
            curved = bool(change) and self.draft.x.log
            x = np.linspace(first, last, 101 if curved else 2)
            style = ":" if change else "-"
            ax.plot(x, x + change, color=SOFT, lw=0.8, ls=style, zorder=1.5)
            if change < 0:
                self.draft.line_text(ax, "y", high + change, text)
            else:
                self.draft.line_text(ax, "x", high - change, text)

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
            for axis in ("x", "y") if ends else ():
                at = sum(ends) / len(ends)
                self.draft.line_text(ax, axis, at, self.texts.get(which, ""))

    def _say_limits(self) -> None:
        """What the lines are, with their numbers."""
        texts, lines = [], []
        for which, name in (("low", "lower"), ("high", "upper")):
            ends = [_points.short(self.draft, v) for v in self._ends(which)]
            if ends:
                texts.append(f"{name} limit of normal ({' to '.join(ends)})")
                lines.append(len(ends))
        said = ["Solid line = no change."] * (0.0 in self.changes)
        if others := [v for v in sorted(self.changes) if v]:
            many = [_points.short(self.draft, v) for v in others]
            line = "Dotted line" if len(many) == 1 else "Dotted lines"
            said.append(f"{line} = change by {' and '.join(many)}.")
        if texts:
            said.append(f"Dashed lines = {' and '.join(texts)}.")
        note = " ".join(said)
        if 2 in lines and not self.multiples:
            note += (
                " The limits differ between subjects; each subject is compared with "
                "its own limits."
            )
        self.draft.note(note)
        one = len(self.panels) == 1  # else the numbers stand above each plot
        last = self.take == "last"
        high = self.high is not None and (not one or self._prints("high"))
        low = self.low is not None and (not one or self._prints("low"))
        most, least = ("Last",) * 2 if last else ("Highest", "Lowest")
        if high:
            also = " is defined likewise" + " with the lowest value" * (not last)
            self.draft.note(
                f"Became high = {most.lower()} value after baseline above the upper "
                "limit, among subjects not above it at baseline"
                + f"; became low{also}" * low + "."
            )
        elif low:
            self.draft.note(
                f"Became low = {least.lower()} value after baseline below the lower "
                "limit, among subjects not below it at baseline."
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
            found = [_became(pairs, w, self.take) for pairs in own]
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


def _became(pairs: list[Pair], which: str, take: str) -> tuple[int, int]:
    """How many went over their own limit, and how many could.

    Each side is counted at its own end of the values, also if the other end is drawn.
    With the last value, only that one counts.
    """
    sign, end = (1, "most") if which == "high" else (-1, "least")
    end = "later" if take == "last" else end
    known = [p for p in pairs if getattr(p, which) == getattr(p, which)]
    could = [p for p in known if sign * (p.start - getattr(p, which)) <= 0]
    went = [p for p in could if sign * (getattr(p, end) - getattr(p, which)) > 0]
    return len(went), len(could)
