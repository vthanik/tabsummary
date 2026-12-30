"""Do the values have a normal shape? Each value against what a normal shape gives."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Codes, Floats
from .._errors import InputError
from . import _points, _read
from ._base import WIDE, Draft, Entry, Figure, figure, wide


@figure(
    "total", "pool", "marks", "numbers_below", "per_page",
    also=("line_types", "symbols"),
)  # fmt: skip
def qq(
    data: IntoDataFrame | None = None,
    value: str | None = None,
    *,
    band: bool = False,
    confidence: float = 0.95,
    **words: Any,
) -> Figure:
    """Draw a normal quantile-quantile plot of a numeric column.

    If the values follow a normal distribution, the points lie close to the line. A bend
    at one end indicates a long tail. Each group has its own line, based on its mean and
    SD.

    Args:
        data: Data frame with one row for each value.
        value: Numeric column, often a change or the residuals of a model. The
            horizontal axis shows the expected value of a normal distribution, in SDs
            from the mean.
        band: If ``True``, draws a pointwise confidence band around the line. If the
            data are normal, a few of many points still lie outside. Look for a
            systematic bend, not for single points.
        confidence: Confidence level of the band, between 0 and 1. Requires
            ``band=True``.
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
        >>> plot = ts.plot.qq(pd.DataFrame({"CHG": [3, 1, 2]}), "CHG")
        >>> [round(v, 2) for v in plot.numbers["expected"]]
        [-0.87, 0.0, 0.87]
    """
    data, value = _read.split_first(data, value)
    if confidence != 0.95 and not band:
        raise InputError("confidence= needs band=True.")
    asked = _read.question("qq", data, words)
    value = _read.column(asked, value, 'value, such as "weight".')
    draft = Draft("qq", words, asked.data, notes=asked.people.notes)
    names, group = _points.single_groups(asked)
    panels, panel = _points.row_panels(asked, words.get("panels"), draft)
    y = asked.data.floats(value, "value")
    use = (asked.rows.subject >= 0) & (group >= 0) & (panel >= 0)
    label = asked.data.label(value)
    _points.say_missing(
        asked, draft, use, {f"with missing {_read.in_text(label)}": np.isnan(y)}
    )
    shown = np.flatnonzero(use & ~np.isnan(y))
    _points.check_log(draft, "y", y[shown])
    chart = _Chart(asked, draft, shown, y, names, group, panels, panel, words)
    chart.confidence = confidence if band else None
    if words.get("size") is None:
        down = draft.grid(len(panels))[1]
        need = max(wide(f"{name} (n = {len(shown)})") for name in names) / 72 + 0.7
        one = max(4.9, need), 4.0
        draft.size = one if len(panels) == 1 else (WIDE, 0.4 + 2.5 * down)
        draft.grows = True
    chart.draw(label)
    alt = f"Normal QQ plot of {label}, {len(shown)} values"
    return draft.finish(chart.rows, alt)


@dataclass
class _Chart:
    asked: Ask
    draft: Draft
    shown: Codes
    """The rows of the points."""
    y: Floats
    names: list[str]
    group: Codes
    panels: list[str]
    panel: Codes
    words: Mapping[str, Any]
    confidence: float | None = None
    """``None`` for no band."""

    def __post_init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        many, alone = len(self.shown), len(self.names) == 1
        self.styles = _points.group_looks(self.asked, self.names, self.words)
        self.looks = [
            _points.cloud_look(self.styles[n], many, alone) for n in self.names
        ]

    def _plots(self) -> dict[tuple[int, int], tuple[Codes, Any]]:
        """For each panel and group its rows, sorted by value, and the numbers."""
        from ..stat.relation import normal_plot

        out = {}
        for p in range(len(self.panels)):
            for g in range(len(self.names)):
                own = self.shown[
                    (self.panel[self.shown] == p) & (self.group[self.shown] == g)
                ]
                own = own[np.argsort(self.y[own], kind="stable")]
                values = np.log10(self.y[own]) if self.draft.y.log else self.y[own]
                out[p, g] = own, normal_plot(values, self.confidence or 0.95)
        return out

    def draw(self, label: str) -> None:
        draft = self.draft
        across, down = draft.grid(len(self.panels))
        room = 0.75 * 72 * draft.size[0] / across
        high = 0.72 * 72 * draft.size[1] / down
        plots = self._plots()
        heads = [_points.broken(p, room) for p in self.panels]
        if len(heads) > 1:
            many = np.bincount(self.panel[self.shown], minlength=len(heads))
            heads = [f"{h} (n = {n})" for h, n in zip(heads, many, strict=True)]
        axes = draft.page(heads)
        quantiles = np.concatenate([plot.expected for _, plot in plots.values()])
        most = 8 if across == 1 else 5
        beyond = 0
        for p, ax in enumerate(axes):
            _points.set_axis(draft, ax, "x", quantiles, "Normal quantile", most)
            side = _points.broken(label, high)
            _points.set_axis(draft, ax, "y", self.y[self.shown], side, most)
            for g in range(len(self.names)):
                beyond += self._group(ax, p, g, *plots[p, g])
        draft.note(_points.beyond_text(beyond))
        self._say()
        if draft.tells(self.names) and self.names != self.panels:
            counts = _points.how_many(
                self.asked, self.group, self.shown, len(self.names), len(self.panels)
            )
            entries = _points.group_entries(self.names, self.looks, counts)
            entries = [
                Entry(e.label, "line", {**e.look, "linestyle": self.styles[n].dash})
                for e, n in zip(entries, self.names, strict=True)
            ]
            draft.legend(entries, _points.by_label(self.asked))

    def _group(self, ax: Any, p: int, g: int, rows: Codes, plot: Any) -> int:
        if not len(rows):
            return 0
        log = self.draft.y.log

        def back(v: Any) -> Any:
            return 10**v if log else v

        style = self.styles[self.names[g]]
        line = back(plot.line(plot.expected))
        if len(rows) > 1:
            ends = plot.expected[[0, -1]]
            look: Any = {"color": style.line, "ls": style.dash, "lw": 1.1}
            ax.plot(ends, back(plot.line(ends)), **look)
            if self.confidence:
                ax.fill_between(
                    plot.expected, back(plot.low), back(plot.high), color=style.line,
                    alpha=0.14, lw=0,
                )  # fmt: skip
        who = [*_read.subject_names(self.asked), ""]
        subject = [who[s] for s in self.asked.rows.subject[rows]]
        self.rows += [
            {
                "panel": self.panels[p], "group": self.names[g], "subject": subject[i],
                "expected": plot.expected[i], "value": self.y[r], "line": line[i],
                **({"low": back(plot.low[i]), "high": back(plot.high[i])}
                   if self.confidence else {}),
            }
            for i, r in enumerate(rows)
        ]  # fmt: skip
        tips = [f"{s}: {self.y[r]:g}" for s, r in zip(subject, rows, strict=True)]
        return _points.draw_cloud(
            self.draft, ax, "points", plot.expected, self.y[rows],
            np.full(len(rows), g), self.looks, tips, len(self.shown),
        )  # fmt: skip

    def _say(self) -> None:
        draft = self.draft
        if len(self.names) == 1 and len(self.panels) == 1:
            draft.note(f"n = {len(self.shown)}.")
        of = "the log-transformed values" if draft.y.log else "the values"
        draft.note(f"Line = normal distribution with the mean and SD of {of}.")
        if self.confidence:
            level = f"{100 * self.confidence:g}%"
            draft.note(f"Band = {level} pointwise limits under normality.")
        subject = self.asked.rows.subject[self.shown]
        if len(np.unique(subject)) < len(subject) and len(self.panels) == 1:
            draft.note("Some subjects have more than one value.")
