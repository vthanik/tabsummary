"""Liver safety: the highest ALT or AST against the highest bilirubin."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Floats, Mask, text_of
from .._errors import InputError, nearest, one_of
from . import _own_texts, _points, _read
from ._base import HIGH, WIDE, Draft, Entry, Figure, figure, put
from ._colors import INK, SOFT
from ._legend_numbers import beside_names, counts

STRIP = 15.0
"""Room for the counts at the lower and the upper edge, in points."""
BILE = re.compile(r"\b(?:ALP|AP|ALKPH?|GGTP?|\w*alkaline\w*|\w*gamma\w*)\b", re.I)
"""Tests of the bile ducts. Hy's law is about ALT and AST only."""


@dataclass(frozen=True)
class Person:
    """The highest values of one subject, as multiples of the upper limit."""

    subject: int
    panel: int
    group: int
    liver: float
    bilirubin: float
    high_liver: bool
    high_bilirubin: bool
    in_time: bool
    """Were both high within the time limit? ``True`` if there is none."""

    @property
    def possible(self) -> bool:
        """Is this a possible case of Hy's law?"""
        return self.high_liver and self.high_bilirubin and self.in_time


@figure("total", "pool", "numbers_below", "per_page", also=("symbols",))
def hys_law(
    data: IntoDataFrame | None = None,
    value: str | None = None,
    *,
    test: str | None = None,
    liver: str | Sequence[str] | None = None,
    bilirubin: str | None = None,
    upper: str | float | None = None,
    time: str | None = None,
    within_days: float | None = None,
    limits: tuple[float, float] = (3, 2),
    numbers: Literal["n", "n (%)"] = "n",
    legend_numbers: bool | str | Sequence[str] | Mapping[str, str] = True,
    **words: Any,
) -> Figure:
    """Draw a Hy's law plot (eDISH) to screen for severe drug-induced liver injury.

    Each point is a subject: the highest ALT or AST against the highest total bilirubin,
    both as multiples of the upper limit of normal, on log axes. The numbers in the
    corners count the subjects in each quadrant.

    Subjects in the upper right quadrant need a medical review. The plot is not a
    diagnosis: rule out other causes, such as cholestasis or viral hepatitis.

    Args:
        data: Data frame with one row for each subject, test and visit. It may contain
            other tests. Exclude visits before treatment with ``where``, for example
            ``where={"AVISITN": ">1"}``.
        value: Numeric column with the measured values, for example ``value="AVAL"``.
            The highest value of each subject is used.
        test: Column with the name of the test, for example ``test="PARAMCD"``.
            ``liver`` and ``bilirubin`` refer to its values.
        liver: Liver enzyme, as named in the column of ``test``. For alkaline
            phosphatase, ``liver="ALP"``, the upper right quadrant is called "Both
            high", because Hy's law is about ALT and AST.
        bilirubin: Name of total bilirubin in the column of ``test``, for example
            ``bilirubin="BILI"``. Do not use direct bilirubin.
        upper: Upper limit of normal, by which all values are divided. For example
            ``upper="ANRHI"``.
        time: Numeric column with the day, for example ``time="ADY"``. The two
            elevations must then occur within ``within_days``. A subject with both, but
            further apart, is marked with a cross and counted in parentheses, such as
            "(+1)". Default: at any time.
        within_days: Maximum number of days between the two elevations. Requires
            ``time``. Default: 30. A note gives the number.
        limits: Thresholds as multiples of the upper limit of normal, for the liver
            enzyme (greater than or equal) and for bilirubin (greater than). The
            default, ``(3, 2)``, is the usual definition of Hy's law.
        numbers: What the corners show: ``"n"``, the number of subjects in each
            quadrant, or ``"n (%)"``, also their percent of all subjects in the plot.
        legend_numbers: Results in the legend, beside the name of each group.
            - ``True``: all available results.
            - ``["n", "possible"]``: a list, or a single name. ``"n"`` is the number of
              subjects, ``"possible"`` the number in the upper right quadrant.
            - ``"{possible}/{n}"``: a Python format.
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
        ...     {
        ...         "id": [1, 1, 2, 2], "test": ["ALT", "BILI"] * 2,
        ...         "day": [8, 20, 8, 8], "value": [200, 50, 30, 10],
        ...         "uln": [40, 20, 40, 20],
        ...     }
        ... )
        >>> plot = ts.plot.hys_law(
        ...     labs, "value", id="id", test="test", liver="ALT", bilirubin="BILI",
        ...     upper="uln", time="day",
        ... )
        >>> plot.numbers["possible"].to_list()
        [True, False]
    """
    data, value = _read.split_first(data, value)
    asked = _read.question("hys_law", data, words)
    value = _read.column(asked, value, 'value, such as "result".')
    if asked.people.id is None:
        raise InputError("hys_law(): id=: name the column with the subject.")
    if test is None or liver is None or bilirubin is None or upper is None:
        raise InputError(
            'hys_law(): write test="test", liver=["ALT", "AST"], bilirubin="BILI" '
            'and upper="upper_limit": the column that names the test, the names in it, '
            "and the column with the upper limit (1 if the values are multiples "
            "already)."
        )
    if time is None and within_days is not None:
        raise InputError(
            'within_days= needs time=, the column with the day, such as time="day".'
        )
    within = 30.0 if within_days is None else within_days
    names = [liver] if isinstance(liver, str) else [text_of(v) for v in liver]
    draft = Draft("hys_law", words, asked.data, notes=asked.people.notes)
    groups, group = _points.single_groups(asked)
    panels, panel = _points.row_panels(asked, words.get("panels"), draft)
    test = asked.data.need(test, "test=")
    for word, said in (("liver=", names), ("bilirubin=", [text_of(bilirubin)])):
        _known(asked, test, said, word)
    is_liver = asked.data.where({test: names}, "liver=")
    is_bilirubin = asked.data.where({test: bilirubin}, "bilirubin=")
    if (is_liver & is_bilirubin).any():
        raise InputError("hys_law(): bilirubin= names a test that is in liver= too.")
    share = _multiples(asked, value, upper, is_liver | is_bilirubin)
    day = None if time is None else asked.data.floats(asked.data.need(time, "time="))
    keep = (asked.rows.subject >= 0) & (group >= 0) & (panel >= 0)
    people = _people(
        asked, share, day, (is_liver & keep, is_bilirubin & keep), panel, group,
        within, _checked(limits), _possible(names), draft,
    )  # fmt: skip
    _points.log_unless_said(draft, "x", "y")
    if words.get("size") is None:
        down = draft.grid(len(panels))[1]
        draft.size = (WIDE, HIGH + 0.3 + (down - 1) * 2.5)
        draft.grows = True
    chart = _Chart(
        asked, draft, people, groups, panels, words, limits, " or ".join(names),
        _possible(names),
    )
    chart.day = within if time is not None else None
    chart.beside = legend_numbers
    chart.percent = one_of(numbers, ("n", "n (%)"), "numbers") == "n (%)"
    chart.draw()
    found = sum(p.possible for p in people)
    how = "with both high" if _possible(names) == BOTH else "in the range of Hy's law"
    alt = (
        f"Highest {chart.liver} against highest bilirubin, "
        f"{_read.people_text(len({p.subject for p in people}))}, {found} {how}"
    )
    return draft.finish(chart.rows, alt)


# ---- the numbers


HY, BOTH = "Possible Hy's law", "Both high"


def _possible(liver: Sequence[str]) -> str:
    """The name of the upper right corner."""
    return BOTH if any(map(BILE.search, liver)) else HY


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


def _multiples(asked: Ask, value: str, upper: Any, rows: Mask) -> Floats:
    """The values as multiples of the upper limit, ``nan`` where one is missing.

    Only for the ``rows`` of the liver tests; other tests may have odd limits.
    """
    y = asked.data.floats(value, "value")
    if isinstance(upper, str):
        top = asked.data.floats(asked.data.need(upper, "upper="), "upper=")
    elif isinstance(upper, int | float) and not isinstance(upper, bool) and upper > 0:
        top = np.full(len(y), float(upper))
    else:
        raise InputError(f"upper=: write a column or a number above 0, not {upper!r}.")
    y, top = np.where(rows, y, np.nan), np.where(rows, top, np.nan)
    if (top <= 0).any():
        raise InputError("upper=: an upper limit is 0 or less.")
    if (y < 0).any():
        raise InputError("hys_law(): a value is below 0.")
    return np.asarray(y / top)


def _people(
    asked: Ask, share: Floats, day: Floats | None, tests: tuple[Mask, Mask], panel: Any,
    group: Any, within: float, limits: tuple[float, float], possible: str, draft: Draft,
) -> list[Person]:  # fmt: skip
    subject = asked.rows.subject
    either = tests[0] | tests[1]
    seen = np.unique(np.column_stack([panel[either], subject[either]]), axis=0)
    out: list[Person] = []
    alone = dict.fromkeys(("with no liver value", "with no bilirubin value"), 0)
    no_day = 0
    # Rounded, so that 120 / 40 is 3 and 3 x the limit counts as 3.
    high = (np.round(share, 9) >= limits[0], np.round(share, 9) > limits[1])
    for p, s in seen.tolist():
        own = (panel == p) & (subject == s) & ~np.isnan(share)
        one, two = (own & t for t in tests)
        if not one.any() or not two.any():
            alone[[*alone][int(one.any())]] += 1
            continue
        a, b = one & high[0], two & high[1]
        in_time = True
        if day is not None and a.any() and b.any():
            gaps = np.abs(day[a][:, None] - day[b][None, :])
            in_time = bool((gaps <= within).any())
            no_day += int(np.isnan(gaps).all())
        out.append(
            Person(
                s, p, int(group[one][0]), float(share[one].max()),
                float(share[two].max()), bool(a.any()), bool(b.any()), in_time,
            )
        )  # fmt: skip
    inside = _read.in_groups(asked)
    here = np.zeros(asked.people.count, bool)
    here[subject[either]] = True
    none = {"with no row in the data": int((inside & ~here).sum())}
    draft.note(_read.not_shown(int(inside.sum()), none | alone))
    if no_day:
        what = f"{_read.people_text(no_day)} with both values high"
        draft.note(f"Not classified as {possible}: {what} but missing days.")
    return out


# ---- the drawing


@dataclass
class _Chart:
    asked: Ask
    draft: Draft
    people: list[Person]
    names: list[str]
    panels: list[str]
    words: Mapping[str, Any]
    limits: tuple[float, float]
    liver: str
    possible: str
    day: float | None = None
    beside: Any = True
    """``legend_numbers=``."""
    percent: bool = False
    """Do the corners show percents?"""

    def __post_init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        styles = _points.group_looks(self.asked, self.names, self.words)
        self.looks = [
            _points.cloud_look(styles[n], len(self.people), len(self.names) == 1)
            for n in self.names
        ]

    def draw(self) -> None:
        across = self.draft.grid(len(self.panels))[0]
        room = 0.75 * 72 * self.draft.size[0] / across
        axes = self.draft.page([_points.broken(p, room) for p in self.panels])
        beyond = 0
        for i, ax in enumerate(axes):
            self._axes(ax, room)
            here = [p for p in self.people if p.panel == i]
            beyond += self._cloud(ax, i, here)
            self._corners(ax, here)
        self.draft.note(_points.beyond_text(beyond))
        self._say()
        found = self._marks(axes)
        self._legend(found)

    def _axes(self, ax: Any, room: float) -> None:
        values = {
            "x": [p.liver for p in self.people] or [0.5],
            "y": [p.bilirubin for p in self.people] or [0.5],
        }
        texts = {"x": f"Highest {self.liver}", "y": "Highest total bilirubin"}
        for which, limit in zip("xy", self.limits, strict=True):
            low = min([1 / 3, *values[which]])
            high = max([1.2 * limit, *values[which]])
            if low <= 0 and getattr(self.draft, which).log:
                raise InputError(
                    f"{which}_axis=: a log axis has no place for a value of 0. Leave "
                    f'it out with where=, or write {which}_axis="linear".'
                )
            text = f"{texts[which]} (times the upper limit of normal)"
            text = _points.broken(text, room if which == "x" else 210)
            self.draft.axis(ax, which, low, high, text)
        self._strips(ax)
        dashed: Any = (0, (4, 3))
        look = {"color": SOFT, "lw": 0.8, "ls": dashed, "zorder": 1.5}
        ax.axvline(self.limits[0], **look)
        ax.axhline(self.limits[1], **look)

    def _strips(self, ax: Any) -> None:
        """Room for the counts below and above the points."""
        ends = np.array(ax.get_ylim())
        ax.spines["left"].set_bounds(*sorted(ends))
        log = self.draft.y.log
        place = np.log(ends) if log else ends
        rows = self.draft.grid(len(self.panels))[1]
        more = STRIP / (0.62 * 72 * self.draft.size[1] / rows) * (place[1] - place[0])
        place = place + np.array([-more, more])
        self.inside = tuple(ends)
        ax.set_ylim(*(np.exp(place) if log else place))

    def _cloud(self, ax: Any, panel: int, here: list[Person]) -> int:
        who = _read.subject_names(self.asked)
        limits = ax.get_ylim()
        ax.set_ylim(*self.inside)  # so that a point beyond stands at the true edge
        beyond = 0
        for late, name in ((False, "points"), (True, "late")):
            part = [p for p in here if _late(p) == late]
            x, y = (np.array([getattr(p, k) for p in part], np.float64)
                    for k in ("liver", "bilirubin"))  # fmt: skip
            looks = [self._late_look(v) if late else v for v in self.looks]
            tips = [f"{who[p.subject]}: {p.liver:.3g}, {p.bilirubin:.3g}" for p in part]
            group = np.array([p.group for p in part], np.int64)
            beyond += _points.draw_cloud(
                self.draft, ax, name, x, y, group, looks, tips, len(self.people)
            )
        ax.set_ylim(*limits)
        self.rows += [
            {
                "panel": self.panels[panel], "group": self.names[p.group],
                "subject": who[p.subject], "liver": p.liver, "bilirubin": p.bilirubin,
                "high_liver": p.high_liver, "high_bilirubin": p.high_bilirubin,
                "possible": p.possible,
            }
            for p in here
        ]  # fmt: skip
        return beyond

    @staticmethod
    def _late_look(look: Mapping[str, Any]) -> dict[str, Any]:
        return {**look, "marker": "x", "markeredgecolor": look["color"],
                "markeredgewidth": 1.5}  # fmt: skip

    def _corners(self, ax: Any, here: list[Person]) -> None:
        both = sum(p.possible for p in here)
        late = sum(map(_late, here))
        one = sum(p.high_liver and not p.high_bilirubin for p in here)
        two = sum(p.high_bilirubin and not p.high_liver for p in here)
        rest = len(here) - both - late - one - two
        turned = [ax.xaxis_inverted(), ax.yaxis_inverted()]

        def counted(count: int) -> str:
            if not self.percent or not count:
                return str(count)
            return f"{count} ({self.draft.number(100 * count / len(here), 1)})"

        names = {
            (0, 1): ("High bilirubin only", counted(two)),
            (1, 1): (self.possible, counted(both) + (f" (+{late})" if late else "")),
            (0, 0): ("Neither high", counted(rest)),
            (1, 0): (f"High {self.liver} only", counted(one)),
        }
        for (x, y), (name, count) in names.items():
            right, top = x != turned[0], y != turned[1]
            text = count
            if len(self.panels) == 1:
                text = _own_texts.joined(name, f": {count}")
            put(
                ax, text, right, top, -3 if right else 4, (0.5 - top) * STRIP,
                across="axes", up="axes", ha="right" if right else "left",
                weight="bold" if (x, y) == (1, 1) else "normal",
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1}, zorder=2,
            )  # fmt: skip

    def _say(self) -> None:
        a, b = (_points.short(self.draft, v) for v in self.limits)
        text = (
            f" = {self.liver} at least {a} times and total bilirubin "
            f"more than {b} times the upper limit of normal"
        )
        if self.day is None:
            text += ", at any time"
        else:
            text += f", within {_points.short(self.draft, self.day)} days of each other"
        name = self.possible
        self.draft.note(_own_texts.joined(name, f"{text}.") or f"{name}{text}.")
        self.draft.note(
            "Each point = highest values of a subject, which may be from different "
            "days."
        )
        if len(self.panels) > 1:
            self.draft.note("Numbers in the corners = subjects in each quadrant.")
        if self.percent:
            all_of = "panel" if len(self.panels) > 1 else "plot"
            self.draft.note(
                "Percentages are based on the subjects with both tests in the "
                f"{all_of}."
            )
        if many := sum(map(_late, self.people)):
            days = _points.short(self.draft, self.day or 0)
            where = "With a plus sign" if self.percent else "In parentheses"
            self.draft.note(f"{where}: {many} with both values high, but not "
                            f"within {days} days of each other.")  # fmt: skip

    def _marks(self, axes: list[Any]) -> list[Any]:
        said = self.words.get("marks")
        if said is None:
            return []
        subjects = np.array([p.subject for p in self.people], np.int64)
        _points.one_point_each(subjects, "marks=")
        points = {p.subject: (axes[p.panel], p.liver, p.bilirubin) for p in self.people}
        possible = np.zeros(self.asked.people.count, bool)
        possible[[p.subject for p in self.people if p.possible]] = True
        return _points.draw_marks(self.asked, self.draft, said, points, possible)

    def _legend(self, marks: list[Any]) -> None:
        if self.draft.tells(self.names):
            own = [
                [p.possible for p in self.people if p.group == i]
                for i in range(len(self.names))
            ]
            known = {
                "n": [counts("n", map(len, own))],
                "possible": [counts("possible", map(sum, own), self.possible)],
            }
            heads, cells = beside_names(self.draft, self.beside, known)
            entries = [
                Entry(name, "point", look, one)
                for name, look, one in zip(self.names, self.looks, cells, strict=True)
            ]
            label = _points.by_label(self.asked)
            _points.small_table(self.draft, entries, heads, label)
        else:
            _points.no_table(self.beside)
        more = [m.entry for m in marks]
        if late := sum(map(_late, self.people)):
            look = self._late_look(self.looks[0] | {"color": INK})
            days = _points.short(self.draft, self.day or 0)
            more.append(Entry(f"More than {days} days apart ({late})", "point", look))
        self.draft.legend(more, "Marks")


def _late(p: Person) -> bool:
    """Both were high, but too far apart."""
    return p.high_liver and p.high_bilirubin and not p.in_time
