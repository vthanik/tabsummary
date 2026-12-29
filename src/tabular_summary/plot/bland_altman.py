"""Do two methods of measurement agree? Their difference against their mean."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Codes, Floats
from .._errors import InputError
from . import _points, _read
from ._base import Draft, Figure, figure
from ._colors import INK, SOFT

if TYPE_CHECKING:
    from ..stat._answer import Answer

NAMES = {"upper": "Upper limit", "bias": "Mean difference", "lower": "Lower limit"}
FEWEST = 3


@figure("total", "pool", "numbers_below", "per_page", also=("symbols",))
def bland_altman(
    data: IntoDataFrame | None = None,
    first: str | None = None,
    second: str | None = None,
    *,
    percent: bool = False,
    confidence: float = 0.95,
    **words: Any,
) -> Figure:
    """Draw a Bland-Altman plot of the agreement between two methods.

    Each point is a pair of measurements, with the difference against the mean of the
    two. The lines show the mean difference and the limits of agreement, which contain
    about 95% of the differences, with their confidence bands. With ``by``, the lines
    still refer to all subjects. Use ``panels`` for separate lines.

    Args:
        data: Data frame with one row for each subject and one column for each method.
            If your data have one row for each method, reshape them first, for example
            with ``data.pivot(...)`` in pandas. If a subject has several rows, a note
            says that the intervals are too narrow.
        first: Column of the first method, usually the new one. The figure shows
            ``first`` minus ``second``, so a point above 0 means that the first method
            measured more.
        second: Column of the second method, usually the reference, in the same unit.
        percent: If ``True``, shows each difference as a percent of the mean of the
            pair. Use it if the differences grow with the size of the values. Values
            must be positive: a mean of 0 excludes the pair, with a note, and a negative
            mean raises an error.
        confidence: Confidence level of the bands around the lines, between 0 and 1. It
            does not affect the limits of agreement, which are always the mean
            difference plus and minus 1.96 SD.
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
        >>> two = pd.DataFrame({"new": [10, 12, 15, 21], "old": [9, 13, 13, 20]})
        >>> plot = ts.plot.bland_altman(two, "new", "old")
        >>> plot.numbers["difference"].to_list()[:4]
        [1.0, -1.0, 2.0, 1.0]
    """
    data, first, second = _points.split_two(data, first, second)
    asked = _read.question("bland_altman", data, words)
    first = _read.column(asked, first, "first, one of the two methods.")
    second = _read.column(asked, second, "second, the other method.")
    draft = Draft("bland_altman", words, asked.data, notes=asked.people.notes)
    names, group = _points.single_groups(asked)
    panels, panel = _points.row_panels(asked, words.get("panels"), draft)
    a, b = asked.data.floats(first, "first"), asked.data.floats(second, "second")
    labels = asked.data.label(first), asked.data.label(second)
    middle, apart = (a + b) / 2, a - b
    if percent:
        with np.errstate(divide="ignore", invalid="ignore"):
            apart = np.where(middle == 0, np.nan, 100 * apart / middle)
    use = (asked.rows.subject >= 0) & (group >= 0) & (panel >= 0)
    gone = {
        f"with missing {n}": np.isnan(v) for n, v in zip(labels, (a, b), strict=True)
    }
    gone["with a mean of 0"] = np.isnan(apart)
    _points.say_missing(asked, draft, use, gone)
    shown = np.flatnonzero(use & ~np.isnan(apart))
    if percent and (below := int((middle[shown] < 0).sum())):
        raise InputError(
            "bland_altman(): percent=True needs values above 0. The mean of both is "
            f"below 0 in {_points.rows_text(below)}. Leave percent= out."
        )
    _points.check_log(draft, "x", middle[shown])
    chart = _Chart(
        asked, draft, shown, (a, b), middle, apart, names, group, panels, panel, words,
        confidence, percent,
    )  # fmt: skip
    if words.get("size") is None:
        one = len(panels) == 1
        down = draft.grid(len(panels), 2)[1]
        draft.size = (6.4, 3.9) if one else (7.2, 0.4 + down * 2.6)
        draft.grows = True
    chart.draw(labels)
    alt = f"Difference of {labels[0]} and {labels[1]} against their mean, "
    return draft.finish(chart.rows, alt + f"{len(shown)} points")


@dataclass
class _Chart:
    asked: Ask
    draft: Draft
    shown: Codes
    """The rows of the points."""
    pair: tuple[Floats, Floats]
    middle: Floats
    apart: Floats
    names: list[str]
    group: Codes
    panels: list[str]
    panel: Codes
    words: Mapping[str, Any]
    confidence: float
    percent: bool

    def __post_init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        styles = _points.group_looks(self.asked, self.names, self.words)
        many, alone = len(self.shown), len(self.names) == 1
        self.looks = [_points.cloud_look(styles[n], many, alone) for n in self.names]

    def _agree(self, rows: Codes) -> Answer | None:
        from ..stat.agreement import bland_altman

        if len(rows) < FEWEST:
            return None
        # A percent is compared with 0, so that both kinds use the same code.
        return bland_altman(self.apart[rows], np.zeros(len(rows)), self.confidence)

    def draw(self, labels: tuple[str, str]) -> None:
        draft = self.draft
        across, down = draft.grid(len(self.panels), 2)
        room = 72 * draft.size[0] / across - 120
        height = 0.74 * 72 * draft.size[1] / down
        own = [self.shown[self.panel[self.shown] == i] for i in range(len(self.panels))]
        heads = [_points.broken(p, room) for p in self.panels]
        if len(heads) > 1:
            heads = [f"{h} (n = {len(o)})" for h, o in zip(heads, own, strict=True)]
        axes = draft.page(heads, 2)
        found = [self._agree(rows) for rows in own]
        ends = [0.0, *self.apart[self.shown]]
        for answer in found:
            ends += [v for _, *three in _lines(answer) for v in three if np.isfinite(v)]
        middle = self.middle[self.shown] if len(self.shown) else np.array([1.0, 2.0])
        first, second = labels
        text_x = _points.broken(f"Mean of {first} and {second}", room)
        text_y = f"{first} minus {second}" + (
            " (% of the mean)" if self.percent else ""
        )
        beyond = covered = 0
        for i, ax in enumerate(axes):
            most = 7 if across == 1 else 5
            low, high = float(middle.min()), float(middle.max())
            draft.axis(ax, "x", low, high, text_x, most=most)
            low, high = min(ends), max(ends)
            draft.axis(ax, "y", low, high, _points.broken(text_y, height), most=most)
            ax.axhline(0, color=SOFT, lw=0.5, zorder=1.2)
            self._lines(ax, i, found[i])
            beyond += self._cloud(ax, i, own[i])
            pairs = np.column_stack([v[own[i]] for v in self.pair])
            covered += len(pairs) - len(np.unique(pairs, axis=0))
        draft.note(_points.beyond_text(beyond))
        draft.note(_points.covered_text(covered))
        self._say(found)
        marks = self._marks(axes)
        if draft.tells(self.names) and self.names != self.panels:
            counts = _points.how_many(
                self.asked, self.group, self.shown, len(self.names), len(self.panels)
            )
            entries = _points.group_entries(self.names, self.looks, counts)
            draft.legend(entries, _points.by_label(self.asked))
        draft.legend([m.entry for m in marks], "Marks")

    def _lines(self, ax: Any, panel: int, answer: Answer | None) -> None:
        """The mean difference and both limits, with their numbers at the right."""
        lines = _lines(answer)
        low, high = sorted(ax.get_ylim())
        numbers = [v for _, *three in lines for v in three]
        digits = _points.digits(*numbers)
        for name, value, under, above in lines:
            bias = name == "bias"
            dash: Any = "-" if bias else (0, (5, 3))
            known = np.isfinite(under)
            if known:
                ax.axhspan(under, above, color=SOFT, alpha=0.13, lw=0, zorder=0.8)
            ax.axhline(value, color=INK, lw=1.0, ls=dash, zorder=2)
            sign = "%" if self.percent else ""
            text = f"{NAMES[name]} {self.draft.number(value, digits)}{sign}"
            if not low <= value <= high:
                self.draft.note(f"{text} is outside the axis range.")
                continue
            text += (
                f"\n({self.draft.interval(under, above, digits) if known else 'NE'})"
            )
            self.draft.at_line(ax, "y", value, text)
            self.rows.append(
                {
                    "panel": self.panels[panel], "what": NAMES[name].lower(),
                    "difference": value, "low": under, "high": above,
                }
            )  # fmt: skip

    def _cloud(self, ax: Any, panel: int, rows: Codes) -> int:
        who = [*_read.subject_names(self.asked), ""]
        subject = self.asked.rows.subject
        a, b = self.pair
        self.rows[:0] = [
            {
                "panel": self.panels[panel], "what": "point",
                "group": self.names[self.group[r]], "subject": who[subject[r]],
                "first": a[r], "second": b[r], "mean": self.middle[r],
                "difference": self.apart[r],
            }
            for r in rows
        ]  # fmt: skip
        tips = [f"{who[subject[r]]}: {a[r]:g} and {b[r]:g}" for r in rows]
        return _points.draw_cloud(
            self.draft, ax, "points", self.middle[rows], self.apart[rows],
            self.group[rows], self.looks, tips, len(self.shown),
        )  # fmt: skip

    def _say(self, found: Sequence[Answer | None]) -> None:
        draft, level = self.draft, f"{100 * self.confidence:g}% CI"
        if any(found):
            if len(self.panels) == 1:
                draft.note(f"n = {len(self.shown)}.")
            draft.note(
                "Lines = mean difference and limits of agreement (mean "
                f"\N{PLUS-MINUS SIGN} {draft.number(1.96, 2)} SD), with {level}. "
                "Gray line = no difference."
            )
        if None in found:
            draft.note("Limits of agreement not calculated because of too few points.")
        subject = self.asked.rows.subject[self.shown]
        if len(np.unique(subject)) < len(subject):
            draft.note(
                "Some subjects have more than one point. All points are treated as "
                "independent, so the intervals are too narrow."
            )

    def _marks(self, axes: list[Any]) -> list[Any]:
        said = self.words.get("marks")
        if said is None:
            return []
        subject = self.asked.rows.subject[self.shown]
        _points.one_point_each(subject, "marks=")
        points = {
            int(s): (axes[self.panel[r]], float(self.middle[r]), float(self.apart[r]))
            for s, r in zip(subject, self.shown, strict=True)
        }
        return _points.draw_marks(self.asked, self.draft, said, points)


def _lines(answer: Answer | None) -> list[tuple[str, float, float, float]]:
    """Name, value and interval of each line, from low to high."""
    if answer is None:
        return []
    bias = (answer.estimate, answer.conf_low, answer.conf_high)
    three = {"lower": answer.more["lower"], "bias": bias, "upper": answer.more["upper"]}
    return [(k, float(v), float(a), float(b)) for k, (v, a, b) in three.items()]
