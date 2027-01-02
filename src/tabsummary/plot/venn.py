"""How two or three sets of subjects overlap: a circle for each set."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from itertools import product
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._data import Floats, Mask
from .._errors import InputError
from . import _read
from ._colors import styles
from ._layout import Layout, Page, TooSmall, readable
from ._measure import Font, Line, width
from ._parts import parts_of
from ._sets import Sets, groups_of, read_sets
from ._sheet import Sheet, empty
from ._spec import Labels, Panel, Spec
from .figure import Figure, of_study

APART = {2: 1.1, 3: 1.15}
"""From one middle to the next, for circles with a radius of 1."""
GOOD, LEAST, MOST = 7.5, 5.0, 40.0
"""Radius in letters: the usual one, the smallest one, and where the search ends."""
NONE = "None of them"
ROUND = np.linspace(0, 2 * np.pi, 121)
Kind = tuple[bool, ...]


@of_study
def venn(
    data: IntoDataFrame | None = None,
    sets: str | Sequence[str] | Mapping[str, Any] | None = None,
    *,
    id: str | None = None,
    one_row_per_subject: bool = False,
    by: str | Sequence[str] | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    pages: str | Sequence[str] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a Venn diagram of two or three sets of subjects.

    Each subject is counted once: in the area of its combination, or below the circles
    if it is in none of the sets. For more than three sets, use `upset`.

    To change a part, call the method with its name: ``.group("Rash", color="red")``,
    ``.areas(alpha=0.3)``, ``.data_labels(fontsize=11)``.

    Args:
        data: Data frame with one row for each subject, or several, such as one for each
            adverse event. With several rows, ``id`` is required.
        sets: The two or three sets: a variable whose values are the sets, for example
            ``sets="symptom"``, a list of variables with yes and no, or a condition for
            each set, for example ``sets={"Smokers": {"smoker": "yes"}}``.
        id: Variable that identifies the subject, for example ``id="patient"``.
        one_row_per_subject: ``True`` in place of ``id``, if each row of the data is one
            subject and no variable identifies the subject.
        by: Variable with the groups, for example ``by="arm"``. Each group has its own
            circles.
        where: Selects rows, for example ``where={"country": "France"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``. Those
            in none of the sets are then counted too.
        levels: Selection, order and names of the sets and groups, for example
            ``levels={"symptom": ["Rash", "Cough"]}``.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds circles for all subjects, for example ``"All patients"``.
        labels: Labels for your variables, for example ``labels={"smoker": "Smokes"}``.

    Returns:
        A `Figure`. ``.numbers`` has a row for each combination.

    Raises:
        InputError: A variable, a group or a value does not exist, the values of
            ``sets`` cannot overlap, or there are more than three sets.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> effects = pd.DataFrame(
        ...     {"id": [1, 1, 2, 3], "what": ["Rash", "Cough", "Rash", "Cough"]}
        ... )
        >>> plot = ts.plot.venn(effects, "what", id="id")
        >>> plot.numbers["subjects"].tolist()
        [1, 1, 1, 0]
    """
    data, sets = _read.split_first(data, sets)
    words = {
        "id": id, "by": by, "where": where, "subject_data": subject_data,
        "levels": levels, "total": total, "labels": labels,
        "one_row_per_subject": one_row_per_subject,
    }  # fmt: skip
    asked = _read.question("venn", data, words, counts=True)
    notes = [*asked.people.notes]
    found = read_sets(asked, sets, notes)
    if len(found.names) > 3:
        raise InputError(
            f"venn(): {len(found.names)} sets are too many for circles. Choose two or "
            "three with levels=, or write ts.plot.upset(...)."
        )
    groups = groups_of(asked)
    if not groups:
        raise InputError("venn(): there is no group in by=.")
    notes.append(
        "The size of the circles is not proportional to the number of subjects."
    )
    circles = _Circles(found, groups)
    rows = circles.rows
    return Figure._of(
        Spec(
            "venn", parts_of("venn"),
            tuple(Panel(name, size=f"(N = {int(who.sum())})") for name, who in groups),
            groups=tuple(found.names), notes=tuple(notes), numbers=tuple(rows),
            statistics=tuple(
                {"sets": r["sets"], "group": r["group"], "statistic": name,
                 "value": None if r[key] is None else float(r[key])}
                for r in rows
                for name, key in (("n", "subjects"), ("percent", "percent"))
            ),
            alt="Venn diagram. " + "; ".join(
                f"{r['group'] and r['group'] + ', '}{r['sets']}: {r['subjects']}"
                for r in rows
            ),
            data=asked.data, named="", sheet=circles.page,
            labels=Labels(of=_read.people_text(int(groups[0][1].sum()))
                          if len(groups) == 1 else "the subjects in each group"),
        )
    )  # fmt: skip


@dataclass
class _Circles:
    """The circles of each group, side by side."""

    sets: Sets
    groups: Sequence[tuple[str, Mask]]
    rows: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.many = len(self.sets.names)
        every = product((True, False), repeat=self.many)
        self.kinds: list[Kind] = sorted(every, reverse=True)
        self.people = {name: int(who.sum()) for name, who in self.groups}
        self.counts = {}
        for group, who in self.groups:
            found, total = self.sets.combinations(who), int(who.sum())
            self.counts[group] = [found.get(kind, 0) for kind in self.kinds]
            self.rows += [
                {"group": group, "sets": self.sets.text(kind), "subjects": n,
                 "percent": 100 * n / total if total else None, "of": total}
                for kind, n in zip(self.kinds, self.counts[group], strict=True)
            ]  # fmt: skip
        style = styles(self.sets.names)
        self.look = {
            n: {"color": s.fill, "hatch": s.hatch, "alpha": 0.55, "edgecolor": s.line,
                "linewidth": 1.3}
            for n, s in style.items()
        }  # fmt: skip

    def page(self, layout: Layout, wide: float, room: float | None) -> Page:
        if not any(who.any() for _, who in self.groups):
            return empty(layout, wide, room)
        looks = layout.looks
        hidden = [n for n in self.sets.names if not looks.visible("areas", n)]
        if 0 < len(hidden) < self.many:
            raise InputError(
                f"{hidden[0]!r} cannot be hidden, because the numbers belong to all "
                "circles. Choose the sets with levels= or sets=."
            )
        self.layout, self.sheet = layout, Sheet(layout, wide)
        f, self.font = looks.base().size, looks.font("data_labels")
        self.shown = looks.visible("data_labels")

        # From left to right. A circle is large enough for its numbers.
        least = max(LEAST * f, self._least(f))
        between, apart = 1.5 * f, APART[self.many]
        cell = (2 + apart) * least + 2
        count = len(self.groups)
        fit = int((wide + between) // (cell + between))
        across = layout.across or max(1, min(2 if count == 4 else 3, fit))
        across = min(across, count)
        self.wide = (wide - between * (across - 1)) / across
        if self.wide < cell:
            raise TooSmall("the circles have no room for their numbers",
                           (cell - self.wide) * across)  # fmt: skip
        radius = max(least, min(GOOD * f, (self.wide - 2) / (2 + apart)))

        # From top to bottom.
        title, names = looks.font("panel_labels"), looks.font("tick_labels")
        said = [self._heading(name, int(who.sum()), title) for name, who in self.groups]
        heads = max(map(len, said)) * title.line + (4 if any(said) else 0)
        half = min((self.wide - between) / 2, max(2 * radius, 12 * f))
        rooms = [half, half, min(self.wide, 4 * radius)]
        lines = [
            layout.lines(n, names, room_) if looks.visible("tick_labels") else []
            for n, room_ in zip(self.sets.names, rooms, strict=False)
        ]
        size = self.font.line if self.shown else 0.0
        above = max(map(len, lines[:2])) * names.line + size + 0.4 * f
        below = (
            len(lines[2]) * names.line + size + 0.4 * f if self.many == 3 else 0.0
        ) + (1.4 * size)
        tall = 2 + (apart * np.sqrt(0.75) if self.many == 3 else 0)
        down, air = -(-count // across), 2.2 * f
        fixed = (heads + above + below) * down + air * (down - 1) + 2
        if room is not None:
            radius = min(radius, (room - fixed) / down / tall)
            if radius < least - 0.01:
                raise TooSmall("the circles have no room for their numbers",
                               more_height=(least - radius) * down * tall)  # fmt: skip
        step = heads + above + tall * radius + below + air
        self.sheet.out.height = room or down * step - air + 2
        spare = self.sheet.out.height - (down * step - air + 2)
        for i, (group, who) in enumerate(self.groups):
            row, column = divmod(i, across)
            last = min(across, count - row * across)  # the last row is in the middle
            shift = (across - last) * (self.wide + between) / 2
            x = shift + column * (self.wide + between) + self.wide / 2
            y = self.sheet.out.height - 1 - spare / 2 - row * step
            for j, line in enumerate(said[i]):
                free = self.wide - width(line, title)
                at = x - self.wide / 2 + self.layout._shift(free, "center")
                self.sheet.write(line, title, at, y - (j + 0.5) * title.line,
                                 "panel_labels", panel=group)  # fmt: skip
            self._one(group, who, x, y - heads - above, radius, lines, names)
        return self.sheet.out

    def _text(self, count: int, group: str) -> str:
        return self.layout.label(count, self.people[group], panel=group)

    def _number(self, count: int, group: str) -> Line:
        return self.layout.lines(self._text(count, group), self.font)[0]

    def _size(self, count: int, group: str) -> str:
        """``n = 30``, or ``n (%) = 30 (50.0)``."""
        said = self.layout.looks.words("data_labels", panel=group).get("stats", "n")
        return f"{said.replace('percent', '%')} = {self._text(count, group)}"

    def _heading(self, name: str, total: int, font: Font) -> list[Line]:
        if not name or not self.layout.looks.visible("panel_labels"):
            return []
        panel = Panel(name, size=f"(N = {total})")
        return self.layout.lines(self.layout._heading_of(panel), font, self.wide)

    # ---- one group

    def _one(
        self, group: str, who: Mask, x: float, top: float, radius: float,
        lines: Sequence[Sequence[Line]], names: Font,
    ) -> None:  # fmt: skip
        middles = _middles(self.many) * radius + [x, top - radius]
        sizes = self.sets.sizes(who)
        ring = np.column_stack([np.cos(ROUND), np.sin(ROUND)]) * radius
        for name, middle, size in zip(self.sets.names, middles, sizes, strict=True):
            tip = f"{name}: {_read.people_text(size)}"
            look = {**self.look[name], "outlined": True}
            self.sheet.shape("areas", ring + middle, name, look, tip, group)
        for name, middle in zip(self.sets.names, middles, strict=True):
            edge = self.look[name]
            color = self.layout.looks.look("areas", name, group, own=edge)["color"]
            if color != edge["color"]:  # the line has the new color of its circle
                edge = {**edge, "edgecolor": color}
            self.sheet.line("areas", ring + middle, edge, name, group)

        gap = 0.4 * names.size
        for i, (own, size) in enumerate(zip(lines, sizes, strict=True)):
            number = self.layout.lines(self._size(size, group), self.font)
            every = [*((v, names) for v in own),
                     *((v, self.font) for v in number if self.shown)]  # fmt: skip
            broad = max((width(v, font) for v, font in every), default=0.0)
            side = (-1, 1, 0)[i]
            at = x + side * max(broad / 2 + 0.75 * names.size, 0.75 * radius)
            y = middles[i][1] + (radius + gap if side else -radius - gap)
            y += sum(font.line for _, font in every) if side else 0.0
            for line, font in every:
                part = "tick_labels" if font is names else "data_labels"
                self.sheet.write(line, font, at, y - font.line / 2, part, "center",
                                 panel=group)  # fmt: skip
                y -= font.line
        if not self.shown:
            return
        for kind, count in zip(self.kinds, self.counts[group], strict=True):
            if any(kind):
                spot = np.array([x, top - radius]) + _place(kind) * radius
                line = self._number(count, group)
                font = readable(self.font, self._ground(kind, group))
                self.sheet.write(line, font, spot[0], spot[1], "data_labels", "center",
                                 panel=group)  # fmt: skip
        nobody = self._text(self.counts[group][-1], group)
        none = f"{self.layout.own(NONE)}: {nobody}"
        low = middles[:, 1].min() - radius - 0.9 * self.font.line
        if self.many == 3:
            low -= gap + len(lines[2]) * names.line + self.font.line
        self.sheet.write(self.layout.lines(none, self.font)[0], self.font, x, low,
                         "data_labels", "center", panel=group)  # fmt: skip

    def _ground(self, kind: Kind, group: str) -> str:
        """The color where these circles overlap, the last one on top."""
        from matplotlib.colors import to_hex, to_rgb

        color = np.ones(3)
        for name, inside in zip(self.sets.names, kind, strict=True):
            if inside:
                look = self.layout.looks.look("areas", name, group, own=self.look[name])
                color += (look["alpha"] or 1) * (to_rgb(look["color"]) - color)
        r, g, b = color
        return to_hex((r, g, b))

    def _least(self, f: float) -> float:
        """The smallest radius with which each number lies in its own area."""
        if not self.shown:
            return 0.0
        high = 0.4 * self.font.size + 1
        middles = _middles(self.many)
        for radius in np.arange(LEAST * f, MOST * f, 0.25 * f):
            if all(
                self._fits(kind, i, radius, middles, high)
                for i, kind in enumerate(self.kinds) if any(kind)
            ):  # fmt: skip
                return float(radius)
        return MOST * f

    def _fits(
        self, kind: Kind, i: int, radius: float, middles: Floats, high: float
    ) -> bool:
        half = 1 + max(
            width(self._number(counts[i], group), self.font) / 2
            for group, counts in self.counts.items()
        )
        corners = _place(kind) * radius + [
            (a * half, b * high) for a in (-1, 1) for b in (-1, 1)
        ]
        for inside, middle in zip(kind, middles, strict=True):
            away = np.hypot(*(corners - middle * radius).T)
            if (away > radius).any() if inside else (away < radius).any():
                return False
        return True


def _middles(sets: int) -> Floats:
    """Of circles with a radius of 1, around the middle of the first two."""
    d = APART[sets]
    out = [(-d / 2, 0.0), (d / 2, 0.0), (0.0, -d * np.sqrt(0.75))]
    return np.array(out[:sets])


def _place(kind: Kind) -> Floats:
    """The middle of the area that belongs to exactly these sets."""
    middles = _middles(len(kind))
    middle: Floats = middles.mean(axis=0)
    away = middles[np.array(kind)].mean(axis=0) - middle
    long = float(np.hypot(*away))
    if long < 1e-6:
        return middle
    out: Floats = middle + away / long * (1.05 if sum(kind) == 1 else 0.68)
    return out
