"""Do two methods of measurement agree? Their difference against their mean."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
from typing import TYPE_CHECKING, Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Codes
from .._errors import InputError
from ..stat._input import confidence_level
from . import _points, _read
from ._base import Draft
from ._colors import INK, SOFT, styles
from ._layout import EVERYBODY
from ._parts import parts_of
from ._spec import Axis, Entry, Mark, Panel, PartNote, Ref, Results, Spec, no_values
from .figure import Figure, of_study
from .scatter import LOOKS, larger_symbols, most_at_one_place, symbols

if TYPE_CHECKING:
    from ..stat._answer import Answer

LINES = ("lower limit", "mean difference", "upper limit")
"""From low to high, as they stand in the plot."""
FEWEST = 3
"""The limits need so many points."""


@of_study
def bland_altman(
    data: IntoDataFrame | None = None,
    first: str | None = None,
    second: str | None = None,
    *,
    percent: bool = False,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    confidence: float = 0.95,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a Bland-Altman plot of the agreement between two methods.

    Each point is a pair of measurements: the difference against the mean of the two.
    The lines show the mean difference and the limits of agreement, which contain
    about 95% of the differences. The bands are their confidence intervals. To change a
    part, call the method with its name: ``.lines(color="black")``,
    ``.bands(visible=False)``, ``.points(marker="open circle")``.

    Args:
        data: Data frame with one row for each subject and one variable for each method.
            If your data have one row for each method, reshape them first, for example
            with ``data.pivot(...)`` in pandas.
        first: Variable of the first method, usually the new one. The figure shows
            ``first`` minus ``second``, so a point above 0 means that the first method
            measured more.
        second: Variable of the second method, usually the reference, in the same unit.
        percent: If ``True``, shows each difference as a percent of the mean of the
            pair. Use it if the differences grow with the size of the values. The values
            must be positive.
        by: Variable with the groups, for example ``"SEX"``. Each has its color and its
            symbol. The lines still refer to all subjects. ``panels`` gives separate
            lines.
        id: Variable that identifies the subject. If a subject has several rows, a note
            says that the intervals are too narrow.
        where: Selects rows, for example ``where={"AVISIT": "Week 8"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot with its own lines for each
            value.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        confidence: Confidence level of the bands, between 0 and 1. It does not affect
            the limits of agreement, which are always the mean difference plus and
            minus 1.96 SD.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels.
        labels: Labels for your variables, for example ``{"new": "New device (mmHg)"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or a variable holds
            text.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> two = pd.DataFrame({"new": [10, 12, 15, 21], "old": [9, 13, 13, 20]})
        >>> plot = ts.plot.bland_altman(two, "new", "old")
        >>> rows = plot.results.set_index("statistic")
        >>> [round(float(rows.loc[k, "value"]), 2) for k in ("mean difference", "sd")]
        [0.75, 1.26]
    """
    level = confidence_level(confidence)
    data, first, second = _points.split_two(data, first, second)
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels,
    }  # fmt: skip
    asked = _read.question("bland_altman", data, words)
    first = _read.column(asked, first, 'first, such as "new_device".')
    second = _read.column(asked, second, 'second, such as "old_device".')
    return Figure._of(_Pairs(asked, first, second, panels, percent, level).spec())


class _Pairs:
    """The pairs that can be drawn, and the lines of each panel."""

    def __init__(
        self, asked: Ask, first: str, second: str, panels: Any, percent: bool,
        level: float,
    ) -> None:  # fmt: skip
        self.asked, self.percent, self.level = asked, percent, level
        self.draft = Draft(asked.people.notes)
        data = asked.data
        self.labels = data.label(first), data.label(second)
        self.pair = data.finite(first, "first"), data.finite(second, "second")
        self.names, self.group = _points.single_groups(asked)
        if not asked.people.by:
            self.names = [EVERYBODY]
        self.panels, self.panel = _points.row_panels(asked, panels, self.draft)
        self.look = styles(self.names, places=asked.people.places)
        a, b = self.pair
        self.middle, self.apart = (a + b) / 2, a - b
        if percent:
            with np.errstate(divide="ignore", invalid="ignore"):
                part = 100 * self.apart / self.middle
            self.apart = np.where(self.middle == 0, np.nan, part)
        use = (asked.rows.subject >= 0) & (self.group >= 0) & (self.panel >= 0)
        lost = {
            f"with missing {_read.in_text(name)}": np.isnan(v)
            for name, v in zip(self.labels, self.pair, strict=True)
        }
        lost["with a mean of 0"] = np.isnan(self.apart)
        _points.say_missing(asked, self.draft, use, lost)
        self.shown = np.flatnonzero(use & ~np.isnan(self.apart))
        below = int((self.middle[self.shown] < 0).sum())
        if percent and below:
            raise InputError(
                "bland_altman(): percent=True needs values above 0. The mean of both "
                f"is below 0 in {_points.rows_text(below)}. Leave percent= out."
            )
        self.lines = {name: self._agree(i) for i, name in enumerate(self.panels)}

    def _agree(self, panel: int) -> Answer | None:
        from ..stat.agreement import bland_altman

        rows = self.shown[self.panel[self.shown] == panel]
        if len(rows) < FEWEST:
            return None
        # A percent is compared with 0, so that both kinds use the same code.
        return bland_altman(self.apart[rows], np.zeros(len(rows)), self.level)

    def _rows(self, panel: str, group: str) -> Codes:
        at, g = self.panels.index(panel), self.names.index(group)
        here = (self.panel[self.shown] == at) & (self.group[self.shown] == g)
        return self.shown[here]

    # ---- the figure

    def spec(self) -> Spec:
        clouds = {(p, g): self._rows(p, g) for p in self.panels for g in self.names}
        most = most_at_one_place(
            [(self.middle[r], self.apart[r]) for r in clouds.values()]
        )
        x, y = self._axes()
        panels: list[Panel] = []
        refs: list[Ref] = []
        for panel in self.panels:
            some = [(g, clouds[panel, g]) for g in self.names if len(clouds[panel, g])]
            marks = symbols(
                [(g, self.look[g], self.middle[r], self.apart[r], self._tip(r))
                 for g, r in some],
                len(self.shown), most,
            )  # fmt: skip
            bands = [
                Mark("bands", "area", np.array([-np.inf, np.inf]), np.full(2, low),
                     y2=np.full(2, high), own={"color": SOFT})
                for _, _, low, high in _three(self.lines[panel]) if np.isfinite(low)
            ]  # fmt: skip
            size = f"(n = {sum(len(r) for _, r in some)})"
            all_marks = (*bands, *marks) if some else (no_values(x, y),)
            panels.append(
                Panel(panel, all_marks, x, y, size=size if panel and self.alone else "")
            )
            refs += self._refs(panel) if some else []
        self._say()
        first, second = self.labels
        title = _points.by_label(self.asked)
        n = len(self.shown)
        return Spec(
            "bland_altman", parts_of("bland_altman"), tuple(panels),
            groups=tuple(self.names),
            entries=tuple(
                Entry(g, "points", g, {"color": self.look[g].line,
                      "marker": self.look[g].marker, "markersize": LOOKS[0][1]})
                for g in self.names
            ),
            results=self._results(clouds), notes=tuple(self.draft.notes),
            alt=f"Difference of {first} and {second} against their mean, "
            f"{n} point{'s' * (n != 1)}",
            numbers=self._numbers(), statistics=self._statistics(clouds),
            data=self.asked.data, refs=tuple(refs),
            part_notes=(
                *([PartNote("points", f"n = {n}.")]
                  if self.alone and self.panels == [""] else []),
                PartNote("lines", "Lines = mean difference and limits of agreement "
                         f"(mean \N{PLUS-MINUS SIGN} {self.draft.number(1.96, 2)} SD), "
                         f"with {self.ci}."),
                PartNote("reflines", "Thin line = no difference."),
                *larger_symbols(most),
            ),
            legend_title="" if title == " and ".join(self.asked.people.by) else title,
        )  # fmt: skip

    @property
    def alone(self) -> bool:
        """Is there one group? Then its number stands in a note or in the headings."""
        return self.names == [EVERYBODY]

    @property
    def ci(self) -> str:
        return f"{100 * self.level:.10g}% CI"

    def _axes(self) -> tuple[Axis, Axis]:
        first, second = self.labels
        units = [_points._IN_BRACKETS.search(v.strip()) for v in self.labels]
        unit = ""
        if units[0] and units[1] and units[0][1] == units[1][1]:
            unit = f" {units[0][0]}"
            first, second = (v.strip()[: -len(unit)].strip() for v in self.labels)
        x = Axis(f"Mean of {first} and {second}{unit}", grid=True)
        y = Axis(
            f"{first} minus {second}{' (% of the mean)' if self.percent else unit}",
            low=-1.0, grid=True,
            no_log="a difference can be 0 or below, which has no logarithm.",
        )  # fmt: skip
        if not len(self.shown):
            return x, y
        middle, apart = self.middle[self.shown], self.apart[self.shown]
        ends = [v for a in self.lines.values() for _, *three in _three(a)
                for v in three if np.isfinite(v)]  # fmt: skip
        above = middle[middle > 0]
        x = Axis(x.label, low=float(middle.min()), high=float(middle.max()), grid=True,
                 least=float(above.min()) if len(above) else 0.0)  # fmt: skip
        y = Axis(y.label, low=min(0.0, float(apart.min())),
                 high=max(0.0, float(apart.max())), grid=True, no_log=y.no_log,
                 reach={"bands": (min(ends), max(ends))} if ends else {})  # fmt: skip
        return x, y

    def _refs(self, panel: str) -> Iterator[Ref]:
        """The three lines with their numbers, and a thin one at no difference."""
        thin = {"color": SOFT, "linestyle": "solid", "linewidth": 0.6}
        yield Ref("y", (0.0,), panel=panel, key="reflines-zero", own=thin)
        texts = self._texts(panel)
        for name, value, *_ in _three(self.lines[panel]):
            style = "solid" if name == "mean difference" else "dashed"
            own = {"color": INK, "linewidth": 1.1, "linestyle": style}
            text = f"{name.capitalize()} {texts[name]}".replace(" (", "\n(", 1)
            yield Ref("y", (value,), text, panel, f"lines-{name}", own, part="lines")

    def _tip(self, rows: Codes) -> Callable[[int, int], str]:
        """Who it is, if the figure knows, and both measurements."""
        who = _read.subject_names(self.asked) if self.asked.people.id else []
        a, b = self.pair

        def tip(i: int, n: int) -> str:
            row = rows[i]
            at = f"{a[row]:.10g} and {b[row]:.10g}"
            if n > 1:
                return f"{at} ({n} points)"
            return f"{who[self.asked.rows.subject[row]]}: {at}" if who else at

        return tip

    # ---- texts and numbers

    def _say(self) -> None:
        few = [name for name, a in self.lines.items() if a is None]
        if few and len(self.shown):
            who = f" for {', '.join(few)}" if any(few) else ""
            self.draft.note(
                f"Limits of agreement not calculated{who}: fewer than {FEWEST} points."
            )
        subject = self.asked.rows.subject[self.shown]
        if len(np.unique(subject)) < len(subject):
            self.draft.note(
                "Some subjects have more than one point. All points are treated as "
                "independent, so the intervals are too narrow."
            )

    def _texts(self, panel: str) -> dict[str, str]:
        """As they are printed, all with the same number of decimals."""
        lines = _three(self.lines[panel])
        if not lines:
            return dict.fromkeys((*LINES, "sd"), "NE")
        places = _points.digits(*(v for _, *three in lines for v in three))
        sign = "%" if self.percent else ""
        out = {}
        for name, value, low, high in lines:
            ends = self.draft.interval(low, high, places) if np.isfinite(low) else "NE"
            out[name] = f"{self.draft.number(value, places)}{sign} ({ends})"
        answer = self.lines[panel]
        assert answer is not None
        return out | {"sd": self.draft.number(answer.more["sd"], places + 1) + sign}

    def _results(self, clouds: Mapping[tuple[str, str], Codes]) -> Results:
        heads = {"n": "n"}
        heads |= {k: f"{k.capitalize()} ({self.ci})" for k in LINES}
        heads["sd"] = "SD of the differences"
        printed = {p: self._texts(p) for p in self.panels}
        return Results(
            heads,
            {k: {"n": str(len(rows))} for k, rows in clouds.items()
             if len(rows) or len(self.panels) == 1},
            () if self.alone or not len(self.shown) else ("n",),
            whole={k: {p: printed[p][k] for p in self.panels} for k in (*LINES, "sd")},
        )  # fmt: skip

    def _statistics(
        self, clouds: Mapping[tuple[str, str], Codes]
    ) -> list[dict[str, Any]]:
        """The rows of ``.results``. The lines belong to all points of a panel."""
        out: list[dict[str, Any]] = []

        def add(panel: str, group: str, name: str, value: float, text: str) -> None:
            how = None if name == "n" else "Bland-Altman"
            out.append(
                {"panel": panel, "group": group, "statistic": name,
                 "value": float(value) if np.isfinite(value) else None, "text": text,
                 "versus": None, "method": how}
            )  # fmt: skip

        for panel in self.panels:
            many = {g: len(clouds[panel, g]) for g in self.names}
            if not self.alone:
                many[EVERYBODY] = sum(many.values())
            for group, n in many.items():
                add(panel, group, "n", n, str(n))
            texts, answer = self._texts(panel), self.lines[panel]
            known = {name: three for name, *three in _three(answer)}
            for name in LINES:
                three = known.get(name, [np.nan] * 3)
                ends = [name, f"{name} ci low", f"{name} ci high"]
                for word, v in zip(ends, three, strict=True):
                    text = self._short(v, panel) if word != name else texts[name]
                    add(panel, EVERYBODY, word, v, text)
            sd = answer.more["sd"] if answer else np.nan
            add(panel, EVERYBODY, "sd", sd, texts["sd"])
        return out

    def _short(self, value: float, panel: str) -> str:
        if not np.isfinite(value):
            return "NE"
        seen = [v for _, *three in _three(self.lines[panel]) for v in three]
        return self.draft.number(value, _points.digits(*seen))

    def _numbers(self) -> list[dict[str, Any]]:
        """A row for each point, in the order of the data."""
        who = _read.subject_names(self.asked) if self.asked.people.id else []
        a, b = self.pair
        order = self.shown[np.argsort(self.panel[self.shown], kind="stable")]
        return [
            {
                "panel": self.panels[self.panel[r]], "group": self.names[self.group[r]],
                **({"subject": who[self.asked.rows.subject[r]]} if who else {}),
                "first": float(a[r]), "second": float(b[r]),
                "mean": float(self.middle[r]), "difference": float(self.apart[r]),
            }
            for r in order.tolist()
        ]  # fmt: skip


def _three(answer: Answer | None) -> list[tuple[str, float, float, float]]:
    """Name, value and interval of each line, from low to high.

    Without a spread, no line has an interval.
    """
    if answer is None:
        return []
    bias, low, high = answer.estimate, answer.conf_low, answer.conf_high
    ends: list[Any] = [answer.more["lower"], (bias, low, high), answer.more["upper"]]
    if low is None or high is None or not np.isfinite([low, high]).all():
        ends = [(value, np.nan, np.nan) for value, *_ in ends]
    return [
        (name, float(value), float(low), float(high))
        for name, (value, low, high) in zip(LINES, ends, strict=True)
    ]
