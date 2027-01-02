"""ROC curve: how well a score tells subjects with an event from those without."""

from __future__ import annotations

import warnings
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._add_survival import every_condition
from .._ask import Ask, listed
from .._data import Data, Floats, Mask
from .._errors import InputError, one_of, warn
from .._names import in_text
from ..stat._input import confidence_level
from . import _points, _read
from ._base import Draft
from ._colors import styles
from ._layout import EVERYBODY
from ._p_value import p_printed
from ._parts import parts_of
from ._spec import Axis, Entry, Mark, Panel, PartNote, Results, Spec, no_values
from .figure import Figure, of_study

if TYPE_CHECKING:
    from ..stat._answer import Answer

CUT = ("best cut", "sensitivity", "specificity")
"""What only ``best_cut=True`` gives."""


@of_study
def roc(
    data: IntoDataFrame | None = None,
    score: str | Sequence[str] | None = None,
    *,
    event: Mapping[str, Any] | None = None,
    event_when: Literal["high", "low"] | Mapping[str, str] = "high",
    best_cut: bool = False,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    missing: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    confidence: float = 0.95,
    out_of: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw receiver operating characteristic (ROC) curves.

    The area under each curve stands below the plot, with its confidence interval. An
    area of 1 is a perfect classifier, 0.5 is no better than chance. For two scores,
    the figure also compares the areas. To change a part, call the method with its
    name: ``.add_stats("area")``, ``.legend("lower right")``, ``.lines(linewidth=2)``.

    Args:
        data: Data frame with one row for each subject.
        score: Variable with the score that predicts the event, for example
            ``"bilirubin"``. A list of variables gives one curve for each. They all use
            the subjects who have every score.
        event: Condition that defines the event, for example ``event={"outcome":
            "died"}``. All other subjects have no event. Those with an empty cell are
            excluded, and a note counts them.
        event_when: ``"high"``: high scores indicate the event. ``"low"``: low scores
            do. For several scores, name those with low values:
            ``{"albumin": "low"}``.
        best_cut: If ``True``, marks the cutoff with the largest sum of sensitivity and
            specificity (Youden index), and prints it.
        by: Variable with the groups, for example ``"SEX"``. Each gets a curve. For
            several scores, use ``panels``.
        id: Variable that identifies the subject. It is then checked that each has one
            row. Without it, each row counts as one.
        where: Selects rows, for example ``where={"AVISIT": "Baseline"}``.
        missing: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        confidence: Confidence level of the intervals, between 0 and 1.
        out_of: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a curve for all subjects, for example ``"All patients"``.
        labels: Labels for your variables, for example ``{"crp": "CRP (mg/L)"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or a subject has
            several rows.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> test = pd.DataFrame({"crp": [3, 1, 2, 2, 5, 0], "ill": list("yynnyn")})
        >>> plot = ts.plot.roc(test, "crp", event={"ill": "y"})
        >>> area = plot.results.query("statistic == 'area'")["value"].iloc[0]
        >>> round(float(area), 3)
        0.778
    """
    if isinstance(data, list | tuple) and score is None:
        data, score = None, data
    data, score = _read.split_first(data, score)
    if not isinstance(event, Mapping) or not event:
        raise InputError('roc(): event= says who has the event: {"ill": "yes"}.')
    level = confidence_level(confidence)
    words = {
        "by": by, "id": id, "where": where, "out_of": out_of, "levels": levels,
        "total": total, "labels": labels,
    }  # fmt: skip
    asked = _read.question("roc", data, words)
    scores = [*score] if isinstance(score, list | tuple) else [score]
    scores = [_read.column(asked, s, 'score, such as "marker".') for s in scores]
    if len(set(scores)) < len(scores) or not scores:
        raise InputError("roc(): write one or more different variables with scores.")
    low = {s for s, w in _directions(event_when, scores).items() if w == "low"}
    if len(scores) > 1 and asked.people.by:
        of = by if by is not None else asked.people.by[0]
        raise InputError(
            "roc(): by= needs one score. With several scores, give each group its own "
            f"panel: panels={of!r}."
        )
    return Figure._of(_Curves(asked, scores, event, low, best_cut, level,
                              panels).spec())  # fmt: skip


def _directions(said: Any, scores: Sequence[str]) -> dict[str, str]:
    """For each score: do high or low values indicate the event?"""
    if not isinstance(said, Mapping):
        said = dict.fromkeys(scores, said)
    for name, way in said.items():
        one_of(name, scores, "event_when")
        one_of(way, ("high", "low"), "event_when")
    return dict.fromkeys(scores, "high") | dict(said)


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


@dataclass(frozen=True)
class _Curve:
    """One line: a group, or one of several scores, in one panel."""

    panel: str
    name: str
    n: int
    events: int
    answer: Answer
    low: bool = False
    """Do low scores indicate the event?"""

    @property
    def sign(self) -> int:
        return -1 if self.low else 1

    @property
    def known(self) -> bool:
        return "cuts" in self.answer.more


class _Curves:
    """All curves, and what is calculated from them."""

    def __init__(
        self, asked: Ask, scores: Sequence[str], event: Mapping[str, Any],
        low: set[str], best: bool, level: float, panels: Any,
    ) -> None:  # fmt: skip
        self.asked, self.best, self.level = asked, best, level
        self.low = [s in low for s in scores]
        self.draft = Draft(asked.people.notes)
        self.columns = scores
        self.labels = [asked.data.label(s) for s in scores]
        self.scores = [asked.data.finite(s, "score") for s in scores]
        self.yes = _with_event(asked.data, event)
        for text in every_condition(asked.data, event):
            self.draft.note(text)
        self.panels, self.panel = _points.row_panels(asked, panels, self.draft)
        shown = self._shown(event)
        if len(scores) > 1:
            self.names = _different(self.labels, scores)
            rows = [(n, v, shown) for n, v in zip(self.names, self.scores, strict=True)]
            low_ones = self.low
        else:
            groups = _points.all_groups(asked)
            rows = [(name, self.scores[0], r & shown) for name, _, r in groups]
            low_ones = self.low * len(rows)
            self.names = (
                [name for name, _, _ in rows] if asked.people.by else [EVERYBODY]
            )
            self.draft.note(f"Score: {self.labels[0]}.")
        self.look = styles(self.names, places=asked.people.places)
        self.shown = shown
        self.curves = [
            self._curve(p, name, values, use, low)
            for p in range(len(self.panels))
            for name, (_, values, use), low in zip(
                self.names, rows, low_ones, strict=True
            )
        ]

    def _shown(self, event: Mapping[str, Any]) -> Mask:
        """The subjects with every score and a known event. A note counts the others."""
        asked = self.asked
        subject = asked.rows.subject
        use = (subject >= 0) & (self.panel >= 0) & _read.in_groups(asked)[subject]
        unknown = np.zeros(len(use), bool)
        for name in event:
            unknown |= np.array([v is None for v in asked.data.values(name)], bool)
        gone = {
            f"with missing {in_text(n)}": np.isnan(v)
            for n, v in zip(self.labels, self.scores, strict=True)
        }
        gone["with missing event status"] = unknown
        _points.say_missing(asked, self.draft, use, gone)
        shown: Mask = use & ~unknown & ~np.isnan(np.array(self.scores)).any(axis=0)
        _points.one_row_each(asked, np.flatnonzero(shown), self.panel)
        return shown

    def _curve(
        self, panel: int, name: str, score: Floats, rows: Mask, low: bool
    ) -> _Curve:  # fmt: skip
        from ..stat.agreement import roc

        rows = rows & (self.panel == panel)
        yes = self.yes[rows]
        answer = roc(yes.astype(float), (-1 if low else 1) * score[rows], self.level)
        if answer.estimate is not None and answer.estimate < 0.5:
            other = "high" if low else "low"
            who = self.labels[0] if name == EVERYBODY else name
            says = f'"{other}"'
            if len(self.labels) > 1:
                says = f'{{"{self.columns[self.names.index(name)]}": {says}}}'
            warn(
                f"roc(): the area of {who} is {answer.estimate:.2f}, below 0.5. If a "
                f"{other} score indicates the event, write event_when={says}."
            )
        return _Curve(self.panels[panel], name, len(yes), int(yes.sum()), answer,
                      low)  # fmt: skip

    # ---- the figure

    def spec(self) -> Spec:
        x = Axis("1 \N{MINUS SIGN} specificity", exact=True, most=6, grid=True)
        y = Axis("Sensitivity", exact=True, most=6, grid=True)
        out = []
        for panel in self.panels:
            marks = [m for c in self.curves if c.panel == panel and c.known
                     for m in self._marks(c)]  # fmt: skip
            line = Mark("reflines", "line", np.array([0.0, 1]), np.array([0.0, 1]))
            out.append(Panel(panel, (line, *marks) if marks else (no_values(x, y),),
                             x, y, square=True))  # fmt: skip
        statistics, results = self._results()
        title = "Score" if len(self.labels) > 1 else _points.by_label(self.asked)
        what = " and ".join(self.labels)
        n = int(self.shown.sum())
        return Spec(
            "roc", parts_of("roc"), tuple(out), groups=tuple(self.names),
            entries=tuple(self._entry(g) for g in self.names), results=results,
            notes=tuple(self.draft.notes),
            alt=f"ROC curve of {what}, {_read.people_text(n)}",
            numbers=self._numbers(), statistics=statistics, data=self.asked.data,
            needs={} if self.best else {
                "points": "no cutoff was selected. Write best_cut=True in roc()."},
            part_notes=(
                PartNote("reflines", "Dashed line = chance."),
                PartNote("points", "Symbol on a curve = cutoff with the largest sum of "
                         "sensitivity and specificity (Youden index), selected from "
                         "these data."),
            ),
            legend_title="" if title == " and ".join(self.asked.people.by) else title,
            wide=4.8 if len(self.panels) == 1 else 0.0,
        )  # fmt: skip

    def _own(self, group: str) -> dict[str, Any]:
        look = self.look[group]
        return {"color": look.line, "linestyle": look.linestyle}

    def _entry(self, group: str) -> Entry:
        return Entry(group, "lines", group, self._own(group))

    def _marks(self, c: _Curve) -> list[Mark]:
        more = c.answer.more
        out = [Mark("lines", "line", 1 - more["specificity"], more["sensitivity"],
                    group=c.name, own=self._own(c.name), tip=c.name)]  # fmt: skip
        if self.best:
            cut, sensitivity, specificity = self._cut(c)
            look = self.look[c.name]
            out.append(
                Mark("points", "points", np.array([1 - specificity]),
                     np.array([sensitivity]), group=c.name,
                     own={"color": look.line, "marker": look.marker,
                          "markersize": 6.0},
                     texts=(f"Best cutoff {self._cut_text(cut, c.low)}",))
            )  # fmt: skip
        return out

    # ---- texts and numbers

    def _cut(self, c: _Curve) -> tuple[float, float, float]:
        cut, sensitivity, specificity, _ = c.answer.more["best"]
        return c.sign * cut, sensitivity, specificity

    def _cut_text(self, cut: float, low: bool) -> str:
        sign = _points.SIGNS["at or below" if low else "at or above"]
        return f"{sign} {_points.short(cut)}"

    def _results(self) -> tuple[list[dict[str, Any]], Results]:
        """Every statistic once: as it is printed, and not rounded."""
        level = f"{100 * self.level:.10g}% CI"
        heads = {"n": "n", "events": "Events", "area": f"Area ({level})"}
        heads |= {k: k.capitalize() for k in CUT} if self.best else {}
        texts: dict[tuple[str, str], dict[str, str]] = {}
        rows: list[dict[str, Any]] = []
        unknown = False

        def add(
            c: _Curve, name: str, value: float | None, text: str,
            method: str | None = None, versus: str | None = None,
        ) -> None:  # fmt: skip
            known = value is not None and np.isfinite(value)
            rows.append(
                {"panel": c.panel, "group": c.name, "statistic": name,
                 "value": value if known else None, "text": text, "versus": versus,
                 "method": method}
            )  # fmt: skip

        for c in self.curves:
            a = c.answer
            own = {"n": str(c.n), "events": str(c.events), "area": self._estimate(a)}
            add(c, "n", c.n, own["n"])
            add(c, "events", c.events, own["events"])
            self._three(add, c, "area", a, "DeLong")
            if self.best:
                found = self._cut(c) if c.known else (None, None, None)
                own |= {
                    k: "NE" if v is None else
                    self._cut_text(v, c.low) if k == "best cut" else
                    self.draft.number(v, 2)
                    for k, v in zip(CUT, found, strict=True)
                }  # fmt: skip
                for k, v in zip(CUT, found, strict=True):
                    add(c, k, v, own[k], "Youden index")
            if c.n or len(self.panels) == 1:  # else it is not in this panel
                texts[c.panel, c.name] = own
                unknown |= not c.known
        about: dict[str, tuple[str, ...]] = {"CI for the area: DeLong.": ("area",)}
        if unknown:
            about["NE = not estimable (subjects with and without the event are "
                  "needed)."] = ("area", *CUT)  # fmt: skip
        whole: dict[str, dict[str, str]] = {}
        if len(self.labels) == 2:
            heads["difference"] = f"Difference ({level})"
            whole["difference"] = self._differences(add)
            one, two = self.names
            about[f"Difference = area of {one} minus area of {two}. p-value: DeLong "
                  "test."] = ("difference",)  # fmt: skip
        for note in about:
            self.draft.note(note)
        if all(self.low):
            self.draft.note("Low scores indicate the event.")
        elif any(self.low):
            names = [n for n, low in zip(self.names, self.low, strict=True) if low]
            self.draft.note(f"Low scores of {listed(names)} indicate the event.")
        missing = (
            dict.fromkeys(CUT, "best_cut=True in the call") if not self.best else {}
        )
        missing |= {} if whole else {"difference": "two scores"}
        shown = tuple(heads) if self.shown.any() else ()
        return rows, Results(heads, texts, shown, missing, about, whole)

    def _estimate(self, a: Answer) -> str:
        return _points.with_interval(self.draft, a.estimate, a.conf_low, a.conf_high, 2)

    def _three(self, add: Any, c: _Curve, name: str, a: Answer, how: str,
               versus: str | None = None) -> None:  # fmt: skip
        """An estimate and its limits, a row for each."""
        for word, value in (
            (name, a.estimate), (f"{name} ci low", a.conf_low),
            (f"{name} ci high", a.conf_high),
        ):  # fmt: skip
            some = value if value is not None else np.nan
            text = self.draft.number(some, 2) if np.isfinite(some) else "NE"
            text = self._estimate(a) if word == name else text
            add(c, word, value, text, how, versus)

    def _differences(self, add: Any) -> dict[str, str]:
        """The first score against the second, in each panel."""
        from ..stat.agreement import compare_roc

        out, (one, two) = {}, self.scores
        for i, panel in enumerate(self.panels):
            rows = self.shown & (self.panel == i)
            a = compare_roc(
                self.yes[rows].astype(float), (-1 if self.low[0] else 1) * one[rows],
                (-1 if self.low[1] else 1) * two[rows], self.level,
            )  # fmt: skip
            first = next(c for c in self.curves if c.panel == panel)
            self._three(add, first, "difference", a, "DeLong", self.names[1])
            p = a.p_value if a.p_value is not None else np.nan
            text = p_printed(p) if np.isfinite(p) else "NE"
            add(first, "p-value", p, text, "DeLong test", self.names[1])
            sign = "p " if text[0] in "<>" else "p = "
            out[panel] = self._estimate(a) + (f", {sign}{text}" if p == p else "")
        return out

    def _numbers(self) -> list[dict[str, Any]]:
        """A row for each cutoff. The first has none: there nobody is positive."""
        return [
            {"panel": c.panel, "group": c.name,
             "cut": float(c.sign * cut) if np.isfinite(cut) else None,
             "sensitivity": float(a), "specificity": float(b)}
            for c in self.curves if c.known
            for cut, a, b in zip(
                *(c.answer.more[k] for k in ("cuts", "sensitivity", "specificity")),
                strict=True,
            )
        ]  # fmt: skip


def _different(labels: Sequence[str], columns: Sequence[str]) -> list[str]:
    """The labels, or the variables if two of them have the same label."""
    return [*labels] if len(set(labels)) == len(labels) else [*columns]
