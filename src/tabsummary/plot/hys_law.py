"""Liver safety: the highest ALT or AST against the highest bilirubin."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Floats, Mask, text_of
from .._errors import InputError, nearest
from .._print import percent
from . import _points, _read
from ._base import Draft
from ._colors import INK, styles
from ._layout import EVERYBODY
from ._parts import parts_of
from ._spec import (
    Axis,
    Entry,
    Labels,
    Mark,
    Panel,
    PartNote,
    Ref,
    Results,
    Spec,
    no_values,
)
from .figure import Figure, of_study
from .scatter import LOOKS

BILE = re.compile(r"\b(?:ALP|AP|ALKPH?|GGTP?|\w*alkaline\w*|\w*gamma\w*)\b", re.I)
"""Tests of the bile ducts. Hy's law is about ALT and AST only."""
HY, BOTH = "Possible Hy's law", "Both high"
WITHIN = 30.0
UPPER = "(times the upper limit of normal)"
NEEDED = {
    "y": 'y="result" for the variable with the values',
    "id": 'id="subject" for the variable with the subject',
    "parameter": 'parameter="test" for the variable with the names of the tests',
    "liver": 'liver=["ALT", "AST"] for the liver enzymes in it',
    "bilirubin": 'bilirubin="BILI" for the total bilirubin in it',
    "uln": 'uln="upper_limit" for the variable with the upper limit of normal, or '
    "uln=1 if the values are multiples of it already",
}
"""What to write for each argument that has no default."""


@of_study
def hys_law(
    data: IntoDataFrame | None = None,
    y: str | None = None,
    *,
    parameter: str | None = None,
    liver: str | Sequence[str] | None = None,
    bilirubin: str | None = None,
    uln: str | float | None = None,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    time: str | None = None,
    within_days: float | None = None,
    limits: tuple[float, float] = (3, 2),
    label_points: str | Sequence[str] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a Hy's law plot (eDISH) to screen for severe drug-induced liver injury.

    Each point is a subject: the highest ALT or AST against the highest total bilirubin,
    both as multiples of the upper limit of normal, on log axes. The corners count the
    subjects in each quadrant, and the subjects in the upper right one have their names.

    Subjects in the upper right quadrant need a medical review. The plot is not a
    diagnosis: rule out other causes, such as cholestasis or viral hepatitis.

    To change a part, call the method with its name: ``.data_labels(visible=False)``
    removes the texts in the plot, ``.data_labels("n (%)")`` adds the percent to the
    numbers in the corners, ``.add_stats(visible=False)`` the numbers in the legend.

    Args:
        data: Data frame with one row for each subject, test and visit. It may contain
            other tests. Exclude visits before treatment with ``where``.
        y: Variable with the measured values, for example ``"AVAL"``. The highest value
            of each subject is used.
        parameter: Variable with the name of the test, for example
            ``parameter="PARAMCD"``. ``liver`` and ``bilirubin`` refer to its values.
        liver: Liver enzyme, or a list such as ``["ALT", "AST"]``. For alkaline
            phosphatase, ``liver="ALP"``, the upper right quadrant is called "Both
            high", because Hy's law is about ALT and AST.
        bilirubin: Name of total bilirubin in the variable of ``parameter``, for example
            ``bilirubin="BILI"``. Do not use direct bilirubin.
        uln: Upper limit of normal, by which all values are divided: a variable such
            as ``uln="ANRHI"``, or 1 if the values are multiples already.
        by: Variable with the groups, for example ``"TRT01A"``.
        id: Variable that identifies the subject.
        where: Selects rows, for example ``where={"AVISITN": ">1"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        time: Variable with the day, for example ``time="ADY"``. The two elevations must
            then occur within ``within_days``. A subject with both, but further apart,
            is drawn as a cross and counted with a plus sign, such as "(+1)".
        within_days: Maximum number of days between the two elevations. Requires
            ``time``. Default: 30.
        limits: Thresholds as multiples of the upper limit of normal, for the liver
            enzyme (greater than or equal) and for bilirubin (greater than). The
            default, ``(3, 2)``, is the usual definition of Hy's law.
        label_points: Subjects with their id beside the point, for example
            ``label_points=["1015", "1022"]``. Default: those in the upper right
            quadrant. ``label_points=[]`` names nobody.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels, for example
            ``{"ARM": ["Placebo", "Low Dose"]}``.
        labels: Labels for your variables, for example ``{"ARM": "Treatment"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or the data never
            hold one of the tests.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> labs = pd.DataFrame(
        ...     {
        ...         "id": [1, 1, 2, 2], "test": ["ALT", "BILI"] * 2,
        ...         "day": [8, 20, 8, 8], "value": [200, 50, 30, 10],
        ...         "uln": [40, 20, 40, 20],
        ...     }
        ... )
        >>> plot = ts.plot.hys_law(
        ...     labs, "value", id="id", parameter="test", liver="ALT", bilirubin="BILI",
        ...     uln="uln", time="day",
        ... )
        >>> plot.numbers["possible"].to_list()
        [True, False]
    """
    data, y = _read.split_first(data, y)
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels,
    }  # fmt: skip
    asked = _read.question("hys_law", data, words)
    given = {
        "y": y, "id": asked.people.id, "parameter": parameter, "liver": liver,
        "bilirubin": bilirubin, "uln": uln,
    }  # fmt: skip
    _check_needed(given)
    assert parameter is not None and liver is not None  # for mypy
    y = _read.column(asked, y, 'y, such as "result".')
    if time is None and within_days is not None:
        raise InputError(
            'within_days= needs time=, the variable with the day, such as time="day".'
        )
    names = [liver] if isinstance(liver, str) else [text_of(v) for v in liver]
    parameter = asked.data.need(parameter, "parameter=")
    for word, said in (("liver=", names), ("bilirubin=", [text_of(bilirubin)])):
        _known(asked, parameter, said, word)
    tests = (
        asked.data.where({parameter: names}, "liver="),
        asked.data.where({parameter: bilirubin}, "bilirubin="),
    )
    if (tests[0] & tests[1]).any():
        raise InputError("hys_law(): bilirubin= names a test that is in liver= too.")
    chart = _HysLaw(asked, panels, " or ".join(names), _checked(limits))
    chart.possible = BOTH if any(map(BILE.search, names)) else HY
    day = None
    if time is not None:
        day = asked.data.floats(asked.data.need(time, "time="))
        chart.within = WITHIN if within_days is None else within_days
    chart.read(_multiples(asked, y, uln, tests[0] | tests[1]), day, tests)
    chart.name(label_points)
    return Figure._of(chart.spec())


def _check_needed(given: Mapping[str, Any]) -> None:
    """Names everything that is missing at once, and not one after the other."""
    missing = [NEEDED[word] for word, said in given.items() if said is None]
    if missing:
        raise InputError(f"hys_law(): write {'; '.join(missing)}.")


def _known(asked: Ask, test: str, names: Sequence[str], word: str) -> None:
    """Without a single row of the test there is no point to draw."""
    have = [text_of(v) for v in asked.data.codes(test)[1]]
    if have and not set(names) & set(have):
        raise InputError(
            f"{word}: {test} never holds {' or '.join(map(repr, names))}. "
            + nearest(names[0], have, "It holds")
        )


def _checked(limits: Any) -> tuple[float, float]:
    ok = isinstance(limits, tuple | list) and len(limits) == 2
    if not ok or not all(isinstance(v, int | float) and v > 0 for v in limits):
        raise InputError(
            "limits=: write two multiples, first for the liver test: (3, 2), "
            f"not {limits!r}."
        )
    return float(limits[0]), float(limits[1])


def _multiples(asked: Ask, y: str, upper: Any, rows: Mask) -> Floats:
    """The values as multiples of the upper limit, ``nan`` where one is missing.

    Only for the ``rows`` of the two tests; other tests may have odd limits.
    """
    value = asked.data.finite(y, "y")
    if isinstance(upper, str):
        top = asked.data.finite(asked.data.need(upper, "uln="), "uln=")
    elif isinstance(upper, int | float) and not isinstance(upper, bool) and upper > 0:
        top = np.full(len(value), float(upper))
    else:
        raise InputError(f"uln=: write a variable or a number above 0, not {upper!r}.")
    value, top = np.where(rows, value, np.nan), np.where(rows, top, np.nan)
    if (top <= 0).any():
        raise InputError("uln=: an upper limit is 0 or less.")
    if (value < 0).any():
        raise InputError("hys_law(): a value is below 0.")
    return np.asarray(value / top)


@dataclass(frozen=True)
class _Person:
    """The highest values of one subject, as multiples of the upper limit."""

    name: str
    panel: str
    group: str
    liver: float
    bilirubin: float
    high_liver: bool
    high_bilirubin: bool
    in_time: bool
    """Were both high within the time limit? ``True`` if there is none."""

    @property
    def place(self) -> str:
        """The quadrant, and ``"apart"`` for both high at different times."""
        if self.high_liver and self.high_bilirubin:
            return "possible" if self.in_time else "apart"
        if self.high_liver:
            return "liver only"
        return "bilirubin only" if self.high_bilirubin else "neither"


class _HysLaw:
    """The subjects with both tests, and what is known about them."""

    possible = HY
    within: float | None = None
    named: Sequence[str] | None = None
    """The subjects with their names. ``None``: the possible cases."""

    def __init__(
        self, asked: Ask, panels: Any, liver: str, limits: tuple[float, float]
    ) -> None:
        self.asked, self.liver, self.limits = asked, liver, limits
        self.draft = Draft(asked.people.notes)
        self.names, self.group = _points.single_groups(asked)
        if not asked.people.by:
            self.names = [EVERYBODY]
        self.panels, self.panel = _points.row_panels(asked, panels, self.draft)
        self.look = styles(self.names, places=asked.people.places)
        self.people: list[_Person] = []

    def read(self, share: Floats, day: Floats | None, tests: tuple[Mask, Mask]) -> None:
        asked, limits = self.asked, self.limits
        keep = (asked.rows.subject >= 0) & (self.group >= 0) & (self.panel >= 0)
        rows = np.flatnonzero((tests[0] | tests[1]) & keep)
        subject, panel, group = (
            v[rows] for v in (asked.rows.subject, self.panel, self.group)
        )
        # Rounded, so that 120 / 40 is 3 and 3 x the limit counts as 3.
        share, is_liver = np.round(share[rows], 9), tests[0][rows]
        who = _read.subject_names(asked)
        alone = dict.fromkeys(("with no liver value", "with no bilirubin value"), 0)
        no_day = 0
        for p, s in np.unique(np.column_stack([panel, subject]), axis=0).tolist():
            own = (panel == p) & (subject == s) & ~np.isnan(share)
            one, two = own & is_liver, own & ~is_liver
            if not one.any() or not two.any():
                alone[[*alone][int(one.any())]] += 1
                continue
            a, b = one & (share >= limits[0]), two & (share > limits[1])
            in_time = True
            if day is not None and a.any() and b.any():
                gaps = np.abs(day[rows][a][:, None] - day[rows][b][None, :])
                in_time = bool((gaps <= self.within).any())
                no_day += int(np.isnan(gaps).all())
            self.people.append(
                _Person(
                    who[s], self.panels[p], self.names[group[one][0]],
                    float(share[one].max()), float(share[two].max()),
                    bool(a.any()), bool(b.any()), in_time,
                )
            )  # fmt: skip
        inside = _read.in_groups(asked)
        here = np.zeros(asked.people.count, bool)
        here[subject] = True
        none = {"with no row in the data": int((inside & ~here).sum())}
        self.draft.note(_read.not_shown(int(inside.sum()), none | alone))
        if no_day:
            what = f"{_read.people_text(no_day)} with both values high"
            self.draft.note(
                f"Not classified as {self.possible}: {what} but missing days."
            )

    def name(self, said: Any) -> None:
        drawn = {p.name for p in self.people}
        self.named = _points.named_subjects(self.asked, said, drawn, self.draft.note)

    def count(self, place: str, among: Sequence[_Person] | None = None) -> int:
        return sum(p.place == place for p in (self.people if among is None else among))

    # ---- the figure

    def spec(self) -> Spec:
        x = self._axis("liver", f"Highest {self.liver} {UPPER}", self.limits[0])
        y = self._axis("bilirubin", f"Highest total bilirubin {UPPER}", self.limits[1])
        panels = []
        for name in self.panels:
            here = [p for p in self.people if p.panel == name]
            marks = [*self._corners(here), *self._symbols(here), *self._who(here)]
            panels.append(Panel(name, tuple(marks) if here else (no_values(x, y),),
                                x, y))  # fmt: skip
        self._say()
        found = self.count("possible")
        how = "with both high" if self.possible == BOTH else "in the range of Hy's law"
        many = _read.people_text(len({p.name for p in self.people}))
        title = _points.by_label(self.asked)
        return Spec(
            "hys_law", parts_of("hys_law"), tuple(panels), groups=tuple(self.names),
            entries=tuple(self._entries()), results=self._results(),
            notes=tuple(self.draft.notes),
            alt=f"Highest {self.liver} against highest bilirubin, {many}, "
                f"{found} {how}",
            numbers=self._numbers(), statistics=self._statistics(),
            data=self.asked.data,
            refs=(Ref("x", (self.limits[0],)), Ref("y", (self.limits[1],))),
            part_notes=tuple(self._part_notes()),
            labels=Labels(of="the subjects with both tests in the "
                          + ("panel" if len(self.panels) > 1 else "plot")),
            legend_title="" if title == " and ".join(self.asked.people.by) else title,
        )  # fmt: skip

    def _axis(self, which: str, label: str, limit: float) -> Axis:
        """A log axis. There is room for the texts in the corners."""
        values = [getattr(p, which) for p in self.people]
        least = min([1 / 3, *(v for v in values if v > 0)])
        high = max([1.2 * limit, *values])
        if which == "bilirubin":
            room = (high / least) ** 0.08
            least, high = least / room, high * room
        else:
            high = max(high, limit * (limit / least) ** 0.4)
        low = 0.0 if 0 in values else least
        return Axis(label, low=low, high=high, log=True, least=least)

    # ---- what is drawn

    def _own(self, p: _Person) -> dict[str, Any]:
        look, many = self.look[p.group], len(self.people)
        size, solid = next((s, a) for n, s, a in LOOKS if many <= n)
        marker = "x" if p.place == "apart" else look.marker
        return {"color": look.line, "marker": marker, "markersize": size,
                "alpha": 1.0 if marker == "x" else solid}  # fmt: skip

    def _symbols(self, here: Sequence[_Person]) -> list[Mark]:
        """A mark for each subject, in the order of the data: no group hides another."""
        few = len(self.people) <= _points.CLOSE
        if few:
            parts = [[p] for p in here]
        else:
            kinds = dict.fromkeys((p.group, p.place == "apart") for p in here)
            parts = [
                [p for p in here if (p.group, p.place == "apart") == k] for k in kinds
            ]
        return [
            Mark("points", "points", np.array([p.liver for p in some]),
                 np.array([p.bilirubin for p in some]), group=some[0].group,
                 own=self._own(some[0]),
                 texts=[f"{p.name}: {p.liver:.3g}, {p.bilirubin:.3g}" for p in some])
            for some in parts
        ]  # fmt: skip

    def _corners(self, here: Sequence[_Person]) -> list[Mark]:
        """How many subjects are in each quadrant, at the four corners of the plot."""
        late, one = self.count("apart", here), len(self.panels) == 1
        corners = {
            (0, 1): ("High bilirubin only", "bilirubin only"),
            (1, 1): (self.possible, "possible"),
            (0, 0): ("Neither high", "neither"),
            (1, 0): (f"High {self.liver} only", "liver only"),
        }
        out = []
        for (right, top), (name, place) in corners.items():
            n = self.count(place, here)
            head = f"{name}: " if one else ""
            tail = f" (+{late})" if late and place == "possible" else ""
            out.append(
                Mark("data_labels", "text", np.array([np.inf if right else -np.inf]),
                     np.array([np.inf if top else -np.inf]),
                     texts=(f"{head}{n}{tail}",),
                     raw=((n, len(here)),), around=(head, tail),
                     own={"bold": True} if right and top else {})
            )  # fmt: skip
        return out

    def _who(self, here: Sequence[_Person]) -> list[Mark]:
        """The names of those who need a review, or of those that were asked for."""
        return _points.name_marks(
            _points.Named(p.liver, p.bilirubin, p.group, p.name)
            for p in here
            if (p.place == "possible" if self.named is None else p.name in self.named)
        )

    def _entries(self) -> list[Entry]:
        size = LOOKS[0][1]
        out = [
            Entry(name, "points", name, {"color": self.look[name].line,
                  "marker": self.look[name].marker, "markersize": size})
            for name in self.names
        ]  # fmt: skip
        if late := self.count("apart"):
            text = f"More than {self.days} days apart ({late})"
            own = {"color": INK, "marker": "x", "markersize": size}
            out.append(Entry(text, "points", own=own))
        return out

    # ---- texts and numbers

    @property
    def days(self) -> str:
        return _points.short(self.within or 0)

    def _say(self) -> None:
        a, b = (_points.short(v) for v in self.limits)
        when = "at any time"
        if self.within is not None:
            when = f"within {self.days} days of each other"
        self.draft.note(
            f"{self.possible} = {self.liver} at least {a} times and total bilirubin "
            f"more than {b} times the upper limit of normal, {when}."
        )

    def _part_notes(self) -> list[PartNote]:
        out = [
            PartNote("points", "Each point = highest values of a subject, which may be "
                     "from different days.")
        ]  # fmt: skip
        say = []
        if len(self.panels) > 1:
            say.append("Numbers in the corners = subjects in each quadrant.")
        if late := self.count("apart"):
            say.append(
                f"With a plus sign: {late} with both values high, but not within "
                f"{self.days} days of each other."
            )
        return out + [PartNote("data_labels", text) for text in say]

    def _results(self) -> Results:
        texts = {}
        for panel in self.panels:
            for name in self.names:
                own = self._of(panel, name)
                if not own and len(self.panels) > 1:
                    continue  # a group that is not in this panel
                texts[panel, name] = {
                    "n": str(len(own)), "possible": str(self.count("possible", own)),
                }  # fmt: skip
        return Results(
            {"n": "n", "possible": self.possible}, texts,
            ("n", "possible") if self.asked.people.by and self.people else (),
        )  # fmt: skip

    def _of(self, panel: str, group: str) -> list[_Person]:
        return [p for p in self.people if (p.panel, p.group) == (panel, group)]

    def _statistics(self) -> list[dict[str, Any]]:
        """The rows of ``.results``: the subjects in each quadrant."""
        out = []
        places = ["possible", "liver only", "bilirubin only", "neither"]
        if self.within is not None:
            places.insert(1, "apart")
        every = [""] * (len(self.names) > 1)
        for panel in self.panels:
            for name in (*self.names, *every):
                own = self._of(panel, name)
                if not name:  # all groups, as the corners count them
                    own = [p for p in self.people if p.panel == panel]
                found = {"n": len(own)} | {k: self.count(k, own) for k in places}
                out += [
                    {"panel": panel, "group": name, "statistic": k, "value": float(n),
                     "text": str(n), "versus": None, "method": None}
                    for k, n in found.items()
                ]  # fmt: skip
                out += [
                    {"panel": panel, "group": name, "statistic": f"{k} (%)",
                     "value": 100 * found[k] / len(own),
                     "text": percent(found[k], len(own), ".1f"), "versus": None,
                     "method": None}
                    for k in places if own
                ]  # fmt: skip
        return out

    def _numbers(self) -> list[dict[str, Any]]:
        return [
            {
                "panel": p.panel, "group": p.group, "subject": p.name,
                "liver": p.liver, "bilirubin": p.bilirubin, "high_liver": p.high_liver,
                "high_bilirubin": p.high_bilirubin, "possible": p.place == "possible",
            }
            for p in self.people
        ]  # fmt: skip
