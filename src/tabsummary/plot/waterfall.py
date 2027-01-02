"""One bar for each subject, sorted: how much each one changed."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._errors import InputError
from .._order import sort_of
from .._package_words import SortNames, Word
from .._print import rounded
from . import _events, _read, _rows
from ._colors import EDGE, HATCHES, INK, UNKNOWN, Style, styles
from ._marks import Mark as Event
from ._parts import parts_of
from ._spec import Axis, Entry, Labels, Mark, Panel, Ref, Spec, no_values
from .figure import Figure, of_study

FEWEST = 14
"""Places on the axis, also with fewer subjects, so that a bar is never a block."""
MANY = 60
"""From so many bars on, their edges would hide their colors."""
JOINED = 250
"""From so many bars on, a gap is thinner than a dot of a screen, and gives stripes."""
PLAIN = "#8FB1DC"
"""A bar that belongs to no group."""
LOST = "Not recorded"


@of_study
def waterfall(
    data: IntoDataFrame | None = None,
    y: str | None = None,
    *,
    color: str | Mapping[str, Any] | None = None,
    pair: str | None = None,
    marks: Mapping[str, Mapping[str, Any]] | None = None,
    id: str | None = None,
    by: str | Sequence[str] | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    sort: Literal["alphabetical"] | None = None,
    sort_by: SortNames | None = None,
    ascending: bool | Sequence[bool] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a waterfall plot: one bar for each subject, sorted from high to low.

    It usually shows the best percent change in tumor size. To change a part, call the
    method with its name: ``.add_refline(y=-30, label="-30%")`` adds a line,
    ``.y_axis(limits=(None, 100))`` cuts long bars and prints their values, and
    ``.group("PR", color="green")`` changes a group.

    Args:
        data: Data frame with one row for each subject. After ``ts.subject_data`` you
            can leave it out if the variable belongs to the subjects:
            ``patients.plot.waterfall("BESTCHG")``.
        y: Variable with the height of the bars, for example ``"BESTCHG"``. Subjects
            without a value have no bar, and a note counts them.
        color: What the color of the bars shows, for example ``color="BOR"``, the
            recorded response. It never follows from the height of a bar. For a variable
            of another data frame, write
            ``color={"data": adrs, "value": "AVALC", "where": {"PARAMCD": "BOR"}}``.
            Default: the groups in ``by``.
        pair: Variable that tells the bars of a subject apart, for example
            ``pair="AVISIT"``. They stand side by side, and the higher one decides the
            place of the subject.
        marks: Symbols at the end of the bars: a name for the legend, then the subjects,
            for example ``marks={"Died": {"where": {"DTHFL": "Y"}}}``. ``"split"`` is a
            variable whose values have a symbol each. ``"data"`` and ``"id"`` name
            another data frame and its variable with the subject.
        id: Variable that identifies the subject, for example ``"USUBJID"``.
        by: Variable with the groups, for example ``"TRT01A"``. Each has its own color.
        where: Selects rows, for example ``where={"PARAMCD": "SUMDIAM"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        sort: ``"alphabetical"``: the bars in the order of the ids. Default: the highest
            bar first, and this also decides between equal values of ``sort_by``.
        sort_by: In place of ``sort``: a variable of the subjects, for example
            ``sort_by="BOR"``, or a list such as ``sort_by=["BOR", "BESTCHG"]``.
        ascending: The direction. ``True``: smallest value first, or the first level. A
            list has a value for each variable. Without ``sort`` and ``sort_by``,
            ``ascending=True`` puts the lowest bar first.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups, colors and panels, for example
            ``{"BOR": ["CR", "PR", "SD", "PD"]}``. A list for the variable in ``id``
            chooses the subjects and their order.
        labels: Labels for your variables, for example ``{"BOR": "Best response"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable or a group does not exist, or a subject has two values.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> scans = pd.DataFrame({"id": ["a", "b", "c"], "change": [-40, 12, None]})
        >>> plot = ts.plot.waterfall(scans, "change", id="id")
        >>> plot.numbers["subject"].tolist()
        ['b', 'a']
    """
    data, y = _read.split_first(data, y)
    words = {
        "id": id, "by": by, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels, "marks": marks,
    }  # fmt: skip
    asked = _read.question("waterfall", data, words, color)
    if y is None:
        raise InputError(
            'waterfall(): name the variable with the height of the bars, y="change".'
        )
    y = asked.data.need(y, "y=")
    split = _read.group_split(asked)
    split = split if color is None else _read.split_by(asked, color, "color=")
    order = sort_of(sort, sort_by, (Word.ALPHABETICAL,))
    return _Waterfall(asked, y, pair, split, panels, marks, order, ascending).figure()


@dataclass(frozen=True)
class _Bar:
    subject: int
    value: float
    part: int
    """Which one of ``pair=``."""


class _Waterfall:
    def __init__(
        self, asked: Ask, y: str, pair: str | None, split: _read.Split | None,
        panels: Any, marks: Any, sort: Any, ascending: Any,
    ) -> None:  # fmt: skip
        self.asked, self.y, self.split = asked, y, split
        self.notes = [*asked.people.notes]
        self.names = _rows.names_of(asked)
        self.parts, part = self._parts(pair)
        self.bars = self._bars(part)
        self.panels, panel = _read.panels_of(asked, panels, [split])
        # The highest first. Of a pair, the higher bar counts.
        top = {s: max(b.value for b in bars) for s, bars in self.bars.items()}
        order = np.array(
            _rows.subjects_in_order(asked, top, sort, ascending, self.notes.append),
            np.int64,
        )
        self.bars = {s: self.bars[s] for s in order.tolist()}
        where = np.zeros(len(order), np.int64) if panel is None else panel.code[order]
        self.order = {p: order[where == i] for i, p in enumerate(self.panels)}
        if panel is not None and (lost := int((where < 0).sum())):
            who = _read.people_text(lost)
            self.notes.append(f"Not shown: {who} with missing {panel.label}.")
        self.shown = np.zeros(asked.people.count, bool)
        self.shown[order[where >= 0]] = True
        self.groups = self._groups()
        self.events = self._events(marks)
        self.most = max(map(len, self.order.values()), default=0)
        self.slots = max(FEWEST, self.most)
        values = [b.value for v in self.bars.values() for b in v]
        self.ends = min([0.0, *values]), max([0.0, *values])
        self.decimals = 0 if max(map(abs, self.ends)) >= 10 else 1

    # ---- the data

    def _parts(self, pair: str | None) -> tuple[list[str], Any]:
        """The names of the bars of a subject, and which one each row is."""
        data = self.asked.data
        if pair is None:
            return [""], np.zeros(data.count, np.int64)
        levels = _read.values_in_order(self.asked, data, data.need(pair, "pair="))
        part = np.full(data.count, -1, np.int64)
        for i, level in enumerate(levels):
            part[level.mask] = i
        subject = self.asked.rows.subject
        known = (subject >= 0) & ~np.isnan(data.finite(self.y, "y="))
        if (known & (part < 0)).any():
            raise InputError(
                f"pair=: {pair} is empty in some rows. Choose the others with where=."
            )
        return [v.label for v in levels], part

    def _bars(self, part: Any) -> dict[int, list[_Bar]]:
        """By subject: its bars. A note counts the subjects without one."""
        subject, y = self.asked.rows.subject, self.asked.data.finite(self.y, "y=")
        inside = _read.in_groups(self.asked)
        use = (subject >= 0) & inside[subject]
        out: dict[int, list[_Bar]] = {}
        for i in map(int, np.flatnonzero(use & ~np.isnan(y))):
            own = out.setdefault(int(subject[i]), [])
            if any(b.part == part[i] for b in own):
                raise InputError(
                    f"Subject {self.names[int(subject[i])]} has more than one "
                    f"{self.y}. Choose one row with where=, or name the variable that "
                    "tells them apart with pair=."
                )
            own.append(_Bar(int(subject[i]), float(y[i]), int(part[i])))
        has_row, has_bar = np.zeros((2, self.asked.people.count), bool)
        has_row[subject[use]] = has_bar[list(out)] = True
        reasons = {
            "with no row in the data": int((inside & ~has_row).sum()),
            "with no value": int((has_row & ~has_bar).sum()),
        }
        if lost := _read.not_shown(int(inside.sum()), reasons):
            self.notes.append(lost)
        return out

    def _groups(self) -> dict[str, tuple[Style, int]]:
        """What the colors mean: the look of each, and how many subjects have it."""
        if self.split is None:
            return {}
        split = self.split
        look = styles(split.levels, number=split.number, places=split.places)
        counts = dict(zip(split.levels, split.counts(self.shown), strict=True))
        seen = split.in_legend({k for k, n in counts.items() if n})
        out = {k: (look[k], counts[k]) for k in seen}
        if lost := int(self.shown.sum()) - sum(counts.values()):
            out[LOST] = Style(EDGE, UNKNOWN, "circle"), lost
        return out

    def _group(self, subject: int) -> str:
        return "" if self.split is None else self.split.of(subject) or LOST

    def _events(self, marks: Any) -> list[Event]:
        of = "" if self.split is None else self.split.name
        clock, time = _events.Clock(), _read.time_of(None, None)
        out = _events.read(self.asked, marks, clock, self.shown, None, time)
        self.notes += [n for n in clock.notes if n not in self.notes]
        _events.unlike(out, [*self.groups], of)
        if any(any(e.texts) for e in out):
            raise InputError('marks=: "text" has no room between the bars.')
        return out

    # ---- the figure

    def figure(self) -> Figure:
        several = self.panels != [""]
        low, high = self.ends
        y = Axis(self.asked.data.label(self.y), low=low, high=high, flat=True,
                 grid=True, most=6)  # fmt: skip
        panels = []
        for name, subjects in self.order.items():
            many = f"(n = {len(subjects)})"
            label = "Subjects" if several else f"Subjects {many}"
            x = Axis(label, "none", 0.2, self.slots + 0.8, exact=True)
            found = self._marks(subjects) if len(subjects) else [no_values(x, y)]
            panels.append(Panel(name, tuple(found), x, y, size=many if several else ""))
        shown = _read.people_text(int(self.shown.sum()))
        own = {"color": INK, "linestyle": "solid"}
        spec = Spec(
            "waterfall", parts_of("waterfall"), tuple(panels),
            groups=(*self.groups, *(e.name for e in self.events)),
            entries=tuple(self._entries()), notes=tuple(self.notes),
            alt=f"Waterfall plot of {self.asked.data.label(self.y)}, {shown}",
            numbers=tuple(self._numbers()), data=self.asked.data,
            refs=tuple(
                Ref("y", (0.0,), panel=p, key="reflines-zero", own=own, quiet=True)
                for p, subjects in self.order.items() if len(subjects)
            ),
            legend_title=self._legend_title(), labels=Labels(""),
        )  # fmt: skip
        return Figure._of(spec)

    def _legend_title(self) -> str:
        """The names of groups need no "TRT01A" above them."""
        title = self.split.label if self.split else ""
        return "" if title == " and ".join(self.asked.people.by) else title

    def _fill(self, group: str, part: int = 0) -> dict[str, Any]:
        style = self.groups[group][0] if group else None
        return {
            "color": style.fill if style else PLAIN,
            "hatch": HATCHES[part % len(HATCHES)] or (style.hatch if style else ""),
            "edgecolor": EDGE,
            "linewidth": 0.5 if self.most * len(self.parts) < MANY else 0,
        }  # fmt: skip

    def _entries(self) -> list[Entry]:
        out = [
            Entry(f"{g} ({n})", "bars", g, {**self._fill(g), "linewidth": 0.5})
            for g, (_, n) in self.groups.items()
        ]
        if len(self.parts) > 1:
            plain = UNKNOWN if self.groups else PLAIN
            out += [
                Entry(name, "bars", own={**self._fill("", i), "color": plain,
                      "linewidth": 0.5},
                      title="Bars" if self.groups or self.events else "")
                for i, name in enumerate(self.parts)
            ]  # fmt: skip
        title = "Symbols" if out else ""
        return out + [
            replace(_events.entry(e), title=title, said=True) for e in self.events
        ]

    def _places(self, subjects: Any) -> dict[int, float]:
        """The middle of each subject on the axis. A few stand in its middle."""
        left = 1 + (self.slots - len(subjects)) / 2 * (self.most <= FEWEST)
        return {int(s): left + i for i, s in enumerate(subjects)}

    def _marks(self, subjects: Any) -> list[Mark]:
        at = self._places(subjects)
        count = self.most * len(self.parts)
        wide = (0.84 if count < JOINED else 1.0) / len(self.parts)
        found: dict[tuple[str, int], list[_Bar]] = {}
        for s in at:
            for b in self.bars[s]:
                found.setdefault((self._group(s), b.part), []).append(b)
        out, numbers = [], []
        for (group, part), bars in found.items():
            x = np.array([at[b.subject] for b in bars])
            x = x + (part - len(self.parts) / 2) * wide
            y = np.array([b.value for b in bars])
            ends: dict[str, Any] = {"x": x, "y": 0 * y, "x2": x + wide, "y2": y,
                                    "group": group}  # fmt: skip
            texts = [self._tip(b) for b in bars]
            own = self._fill(group, part)
            out.append(Mark("bars", "bars", **ends, own=own, texts=texts))
            texts = [rounded(b.value, self.decimals) for b in bars]
            numbers.append(
                Mark(
                    "data_labels",
                    "text",
                    **ends,
                    texts=texts,
                    at_bar="end",
                    raw=[b.value for b in bars],
                )
            )
        return [*out, *numbers, *(m for e in self.events for m in self._signs(e, at))]

    def _signs(self, event: Event, at: Mapping[int, float]) -> list[Mark]:
        """The symbols of an event, beyond the longest bar of each subject."""
        here = [int(s) for s in event.subject if int(s) in at]
        if not here:
            return []
        y = [max((b.value for b in self.bars[s]), key=abs) for s in here]
        return [
            Mark("marks", "points", np.array([at[s] for s in here]), np.zeros(len(y)),
                 y2=np.array(y), group=event.name, own=_events.look(event),
                 texts=[f"{self.names[s]}: {event.name}" for s in here], at_bar="end")
        ]  # fmt: skip

    def _tip(self, bar: _Bar) -> str:
        value = rounded(bar.value, self.decimals)
        words = value, self.parts[bar.part], self._group(bar.subject)
        return f"{self.names[bar.subject]}: {', '.join(filter(None, words))}"

    def _numbers(self) -> list[dict[str, Any]]:
        """A row for each bar from left to right, then one for each symbol."""
        bars, signs = [], []
        for panel, subjects in self.order.items():
            places = {int(s): i for i, s in enumerate(subjects, 1)}
            for s, place in places.items():
                for b in sorted(self.bars[s], key=lambda b: b.part):
                    row = {"panel": panel, "place": place, "subject": self.names[s],
                           "group": self._group(s), "value": b.value}  # fmt: skip
                    if len(self.parts) > 1:
                        row["pair"] = self.parts[b.part]
                    if self.events:
                        row["mark"] = None
                    bars.append(row)
            for e in self.events:
                signs += [
                    {"panel": panel, "place": places[int(s)],
                     "subject": self.names[int(s)], "group": self._group(int(s)),
                     "value": None, "mark": e.name}
                    for s in e.subject if int(s) in places
                ]  # fmt: skip
        return [*bars, *signs]
