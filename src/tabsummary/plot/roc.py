"""How well does a score tell subjects with an event from those without?"""

from __future__ import annotations

import warnings
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Codes, Data, Floats, Mask
from .._errors import InputError, one_of, warn
from . import _points, _read
from ._base import Draft, Entry, Figure, figure, point_look
from ._colors import SOFT
from ._legend_numbers import Column, beside_names, counts, estimates, prints

if TYPE_CHECKING:
    from ..stat._answer import Answer


@dataclass(frozen=True)
class Curve:
    """What becomes one line: a group, or one of several scores."""

    name: str
    score: Floats
    rows: Mask


@figure(
    "marks", "numbers_below", "per_page", "x_lines", "y_lines", also=("line_types",)
)
def roc(
    data: IntoDataFrame | None = None,
    score: str | Sequence[str] | None = None,
    *,
    event: Mapping[str, Any] | None = None,
    event_when: Literal["high", "low"] = "high",
    best_cut: bool = False,
    confidence: float = 0.95,
    legend_numbers: bool | str | Sequence[str] | Mapping[str, str] = True,
    **words: Any,
) -> Figure:
    """Draw receiver operating characteristic (ROC) curves.

    The legend shows the area under the curve with its confidence interval (DeLong). An
    area of 1 is a perfect classifier, 0.5 is no better than chance.

    Args:
        data: Data frame with one row for each subject.
        score: Column with the score that predicts the event, such as a laboratory
            value.
            - One column, for example ``"bilirubin"``. With ``by``, there is a curve for
              each group.
            - A list of columns, for example ``["bilirubin", "copper"]``, with a curve
              for each. All curves use the subjects with all scores. For two scores, a
              note gives the DeLong test of the difference between the areas. For
              groups, use ``panels`` instead of ``by``.
        event: Condition that defines who has the event, for example ``event={"outcome":
            "died"}``. Required, written as in ``where``. All other subjects have no
            event. Subjects with an empty cell are excluded. A value that does not occur
            in the data raises an error.
        event_when: Direction of the score. With the wrong direction, the area is below
            0.5 and a warning is raised. One of ``"high"`` or ``"low"``.
        best_cut: If ``True``, marks the cutoff with the largest sum of sensitivity and
            specificity (Youden index) and shows it in the legend, for example ``≥ 2``.
            The cutoff is chosen from these data, so it will perform worse in new data.
            It treats false positives and false negatives as equally serious.
        confidence: Confidence level of the interval of the area, between 0 and 1. The
            method is DeLong.
        legend_numbers: Results in the legend, beside the name of each curve.
            - ``True``: all available results.
            - ``["n", "area"]``: a list, or a single name: ``"n"``, ``"events"`` and
              ``"area"``, and with ``best_cut=True`` also ``"best cut"``,
              ``"sensitivity"`` and ``"specificity"``.
            - ``"{area:.3f} ({low:.3f} to {high:.3f})"``: a Python format.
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
        >>> test = pd.DataFrame({"CRP": [3, 1, 2, 2, 5, 0], "ILL": list("YNYNYN")})
        >>> plot = ts.plot.roc(test, "CRP", event={"ILL": "Y"})
        >>> round(float(plot.numbers["area"][0]), 3)
        0.944
    """
    if isinstance(data, list | tuple) and score is None:
        data, score = None, data
    data, score = _read.split_first(data, score)
    asked = _read.question("roc", data, words)
    scores = [score] if not isinstance(score, list | tuple) else list(score)
    scores = [_read.column(asked, s, 'score, such as "marker".') for s in scores]
    if len(set(scores)) < len(scores) or not scores:
        raise InputError("roc(): write one or more different columns with scores.")
    if not isinstance(event, Mapping) or not event:
        raise InputError('roc(): event= says who has the event: {"ill": "yes"}.')
    one_of(event_when, ("high", "low"), "event_when")
    if len(scores) > 1 and words.get("by") is not None:
        raise InputError(
            "roc(): by= needs one score. With several scores, give each group its own "
            f"panel: panels={words['by']!r}."
        )
    draft = Draft("roc", words, asked.data, notes=asked.people.notes)
    panels, panel = _points.row_panels(asked, words.get("panels"), draft)
    subject = asked.rows.subject
    use = (subject >= 0) & (panel >= 0) & _read.in_groups(asked)[subject]
    yes = _with_event(asked.data, event)
    unknown = np.zeros(len(yes), bool)
    for name in event:
        unknown |= np.array([v is None for v in asked.data.values(name)], bool)
    values = [asked.data.floats(s, "score") for s in scores]
    labels = [asked.data.label(s) for s in scores]
    gone = {
        f"with missing {_read.in_text(n)}": np.isnan(v)
        for n, v in zip(labels, values, strict=True)
    }
    gone["with missing event status"] = unknown
    _points.say_missing(asked, draft, use, gone)
    shown = use & ~unknown & ~np.isnan(np.array(values)).any(axis=0)
    _points.one_row_each(asked, np.flatnonzero(shown), panel)
    if len(scores) > 1:
        curves = [Curve(n, v, shown) for n, v in zip(labels, values, strict=True)]
    else:
        groups = _points.all_groups(asked)
        curves = [Curve(name, values[0], rows & shown) for name, _, rows in groups]
    chart = _Chart(asked, draft, yes, curves, panels, panel, words)
    chart.low, chart.best, chart.confidence = event_when == "low", best_cut, confidence
    chart.head, chart.beside = "Score", legend_numbers
    if len(scores) == 1:
        chart.score = labels[0]
        if by := _points.by_label(asked):
            chart.head = f"{labels[0]} by {_read.in_text(by)}"
    chart.calculate()
    chart.legend()
    if words.get("size") is None:
        width, height = _points.square_size(draft, len(panels))
        draft.size = max(width, chart.need), height
        draft.grows = True
    chart.draw()
    what = " and ".join(labels)
    return draft.finish(chart.rows, f"ROC curve of {what}, {int(shown.sum())} subjects")


def _with_event(data: Data, event: Mapping[str, Any]) -> Mask:
    """Which rows have the event. A value that the data do not have gives no curve."""
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        yes = data.where(event, "event=")
    texts = [str(one.message) for one in said]
    if texts and not yes.any():
        raise InputError(f"roc(): {texts[0].replace(', so the count is 0', '')}")
    for text in texts:
        warn(text)
    return yes


@dataclass
class _Chart:
    asked: Ask
    draft: Draft
    yes: Mask
    curves: list[Curve]
    panels: list[str]
    panel: Codes
    words: Mapping[str, Any]
    low: bool = False
    best: bool = False
    confidence: float = 0.95
    head: str = ""
    score: str = ""
    """The label of the only score."""
    beside: Any = True
    """``legend_numbers=``."""
    need: float = 0.0

    def __post_init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.names = [c.name for c in self.curves]
        self.styles = _points.group_looks(self.asked, self.names, self.words)
        self.found: dict[tuple[int, str], Answer] = {}

    def calculate(self) -> None:
        from ..stat.agreement import roc

        sign = -1 if self.low else 1
        for p in range(len(self.panels)):
            for c in self.curves:
                rows = c.rows & (self.panel == p)
                answer = roc(
                    self.yes[rows].astype(float), sign * c.score[rows], self.confidence
                )
                self.found[p, c.name] = answer
                area = answer.estimate
                if area is not None and area < 0.5:
                    other = "high" if self.low else "low"
                    warn(
                        f"roc(): the area of {self._name(c.name)} is {area:.2f}, below "
                        f"0.5. If a {other} score speaks for the event, write "
                        f'event_when="{other}".'
                    )

    def _area(self, answer: Answer) -> str:
        return _points.with_interval(
            self.draft, answer.estimate, answer.conf_low, answer.conf_high, 2
        )

    def _cut(self, answer: Answer) -> tuple[float, float, float] | None:
        if "best" not in answer.more:
            return None
        cut, sensitivity, specificity, _ = answer.more["best"]
        return (-cut if self.low else cut), sensitivity, specificity

    def _cut_text(self, answer: Answer) -> str:
        cut = self._cut(answer)
        if cut is None:
            return "NE"
        sign = _points.SIGNS["at or below" if self.low else "at or above"]
        return f"{sign} {_points.short(self.draft, cut[0])}"

    def _look(self, name: str) -> dict[str, Any]:
        style = self.styles[name]
        return {"color": style.line, "linestyle": style.dash}

    def _name(self, name: str) -> str:
        return self.score if name == _points.EVERYBODY else name

    def legend(self) -> None:
        one = len(self.panels) == 1
        if not one and self.names == self.panels:
            _points.no_table(self.beside)
            self.draft.note(f"Score: {self.score}.")
            return
        known = self._numbers() if one else {}
        cuts = ("best cut", "sensitivity", "specificity")
        needs = dict.fromkeys(("n", "events", "area", *cuts), "one plot, not panels=")
        if one:
            needs = {} if self.best else dict.fromkeys(cuts, "best_cut=True")
        many = len(self.names)
        heads, cells = beside_names(self.draft, self.beside, known, needs, many)
        entries = [
            Entry(self._name(name), "line", self._look(name), beside)
            for name, beside in zip(self.names, cells, strict=True)
        ]
        if one and not heads:
            self.draft.note(f"Score: {self.score}." if self.score else "")
            if many == 1:
                return
        need = _points.small_table(self.draft, entries, heads, self.head)
        self.need = need if one else 0.0

    def _numbers(self) -> dict[str, list[Column]]:
        """What can stand beside each line, if there is one plot."""
        found = [self.found[0, name] for name in self.names]
        events = [
            int(a.more.get("with_event", self.yes[c.rows].sum()))
            for a, c in zip(found, self.curves, strict=True)
        ]
        area = [(a.estimate, a.conf_low, a.conf_high) for a in found]
        head = f"Area ({100 * self.confidence:g}% CI)"
        texts = [*map(self._area, found)]
        known = {
            "n": [counts("n", (int(c.rows.sum()) for c in self.curves))],
            "events": [counts("events", events, "Events")],
            "area": [estimates("area", head, texts, area, 2)],
        }
        if not self.best:
            return known
        cuts = [self._cut(a) or (None, None, None) for a in found]
        for i, word in enumerate(("best cut", "sensitivity", "specificity")):
            values = [cut[i] for cut in cuts]
            texts = ["NE" if v is None else self.draft.number(v, 2) for v in values]
            places = 2
            if word == "best cut":
                texts = [*map(self._cut_text, found)]
                places = max(len(t.partition(self.draft.mark)[2]) for t in texts)
            fields = [{word: v} for v in values]
            known[word] = [Column(word.capitalize(), texts, fields, places)]
        return known

    def _heading(self, p: int, room: float) -> str:
        name = _points.broken(self.panels[p], room)
        if len(self.panels) == 1:
            return name
        rows = np.any([c.rows for c in self.curves], axis=0) & (self.panel == p)
        many = f"n = {rows.sum()}, events = {self.yes[rows].sum()}"
        if len(self.names) == 1:
            many += f"\nArea {self._area(self.found[p, self.names[0]])}"
        return f"{name}\n{many}"

    def draw(self) -> None:
        draft = self.draft
        across = self.draft.grid(len(self.panels))[0]
        room = 0.8 * min(72 * draft.size[0] / across, 300)
        axes = draft.page([self._heading(p, room) for p in range(len(self.panels))])
        for p, ax in enumerate(axes):
            draft.axis(ax, "x", 0, 1, "1 \N{MINUS SIGN} specificity", most=5)
            draft.axis(ax, "y", 0, 1, "Sensitivity", most=5)
            ax.set_box_aspect(1)
            ax.plot([0, 1], [0, 1], color=SOFT, lw=0.8, ls=(0, (4, 3)), zorder=1.5)
            for name in self.names:
                self._curve(ax, p, name, self.found[p, name])
        self._say()

    def _curve(self, ax: Any, p: int, name: str, answer: Answer) -> None:
        if "cuts" not in answer.more:
            return
        more = answer.more
        x, y = 1 - more["specificity"], more["sensitivity"]
        look = self._look(name)
        (line,) = ax.plot(x, y, zorder=3, clip_on=False, **look)
        self.draft.tag(line, "cuts")
        self.draft.count("cuts", len(x))
        cut = self._cut(answer)
        if self.best and cut is not None:
            style = self.styles[name]
            sign = point_look(style.marker, style.line)
            place = [1 - cut[2]], [cut[1]]
            self.draft.points(ax, "best cut", *place, {**sign, "zorder": 4})
            self.draft.count("best cut", 1)
        self.rows += [
            {
                "panel": self.panels[p], "curve": name,
                "cut": -c if self.low else c, "sensitivity": a, "specificity": b,
                "area": answer.estimate, "area_low": answer.conf_low,
                "area_high": answer.conf_high, "n": answer.n,
            }
            for c, a, b in zip(more["cuts"], y, more["specificity"], strict=True)
        ]  # fmt: skip

    def _say(self) -> None:
        draft = self.draft
        one, said = len(self.panels) == 1, self.beside
        limits = not one or prints(said, "area", limits=True)
        about = " CI for the area: DeLong." if limits else ""
        draft.note(f"Dashed line = chance.{about}")
        seen = not one or prints(said, "area")
        if seen and any(not self.found[k].more for k in self.found):
            draft.note(
                "NE = not estimable (subjects with and without the event are needed)."
            )
        if self.low:
            draft.note("Lower scores indicate the event.")
        if self.best:
            draft.note(
                "Symbol = cutoff with the largest sum of sensitivity and specificity "
                "(Youden index), selected from these data."
            )
        if self.head == "Score" and len(self.names) == 2 and len(self.panels) == 1:
            self._compare()

    def _compare(self) -> None:
        from ..stat.agreement import compare_roc

        sign, (one, two) = -1 if self.low else 1, self.curves
        rows, draft = one.rows, self.draft
        answer = compare_roc(
            self.yes[rows].astype(float), sign * one.score[rows],
            sign * two.score[rows], self.confidence,
        )  # fmt: skip
        if answer.p_value is None or np.isnan(answer.p_value):
            return
        text = _points.with_interval(
            draft, answer.estimate, answer.conf_low, answer.conf_high, 2
        )
        text = text.replace("(", f"({100 * self.confidence:g}% CI ")
        draft.note(
            f"Difference in areas (first minus second): {text}, "
            f"{_points.p_text(draft, answer.p_value)} (DeLong test)."
        )
