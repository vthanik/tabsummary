"""Two or three levels of categories as rings, for example body system and term."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import partial
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Floats, Mask
from .._errors import InputError
from .._groups import many, unnamed
from .._names import in_text
from . import _levels, _read
from ._base import spread
from ._colors import EDGE, SOFT
from ._layout import Layout, Page, TooSmall
from ._measure import Font, Line, width
from ._parts import parts_of
from ._sets import groups_of
from ._sheet import Sheet, empty
from ._spec import Entry, Labels, Spec
from .figure import Figure, of_study

OTHER, UNKNOWN = "Other", "Not recorded"
GRAYS = ("#C9CED6", "#F4F5F6")
"""Of these two."""
MOST = 8
"""So many categories in the first ring can be told apart."""
RINGS = {2: (32.0, 62.0, 90.0), 3: (30.0, 58.0, 128.0, 152.0)}
"""The radius of the middle, and where each ring ends. In points, for letters of 8."""
AWAY = (17.0, 42.0)
"""From the outer ring to the names beside it: usually, and if many names crowd at one
side. Their lines are then easier to follow."""
NAMES = 104.0
"""So much room have the names at each side, if the rings need not be small for it."""
LIGHTER = 0.36
"""Each ring is so much lighter than the one inside of it."""
TURNS = 24
"""So many places where the first segment can begin."""


@of_study
def sunburst(
    data: IntoDataFrame | None = None,
    rings: Sequence[str] | None = None,
    *,
    combine_below: float | None = None,
    unit: str | None = None,
    id: str | None = None,
    by: str | Sequence[str] | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    pages: str | Sequence[str] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a sunburst chart: nested categories as rings.

    Each row of the data counts once, so the segments add up to the whole. For adverse
    events, these are events, not subjects.

    To change a part, call the method with its name: ``.group("Skin", color="red")``,
    ``.legend("right")``, ``.data_labels(fontsize=6)``.

    Args:
        data: Data frame to divide. **Every row counts once**, so a subject with several
            rows counts several times.
        rings: Two or three variables, from the innermost to the outermost ring, for
            example ``rings=["system", "symptom"]``. The inner ring shows up to 8
            categories; the others are combined into "Other". Empty cells are shown as
            "Not recorded".
        combine_below: Proportion of the whole below which segments are combined into
            "Other", from 0 to 0.5. For example, ``combine_below=0.02`` is 2%. Default:
            1% for two rings, 2% for three. ``0`` combines nothing in the outer rings.
        unit: What a row represents, for example ``unit="events"``. The word is shown in
            the center and in the notes. Default: "subjects" if each subject has one
            row, otherwise "rows".
        id: Variable that identifies the subject, for example ``id="patient"``.
        by: Variable with the groups, for example ``by="arm"``. Each group has its own
            picture, with the same colors.
        where: Selects rows, for example ``where={"country": "France"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Selection, order and names of the categories and groups, for example
            ``levels={"system": ["Heart", "Skin"]}``. Without it, the largest is first.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a picture for all subjects, for example ``"All patients"``.
        labels: Labels for your variables, for example ``{"system": "Organ"}``. That of
            the first ring is the title of the legend.

    Returns:
        A `Figure`. ``.numbers`` has a row for each segment.

    Raises:
        InputError: A variable, a group or a value does not exist, or a variable is
            listed twice.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> events = pd.DataFrame({
        ...     "system": ["Skin", "Skin", "Skin", "Heart"],
        ...     "term": ["Rash", "Rash", "Itching", "Palpitations"],
        ... })
        >>> plot = ts.plot.sunburst(events, ["system", "term"], unit="events")
        >>> plot.numbers["percent"].tolist()
        [75.0, 25.0, 50.0, 25.0, 25.0]
    """
    data, rings = _read.split_first(data, rings)
    words = {
        "id": id, "by": by, "where": where, "subject_data": subject_data,
        "levels": levels, "total": total, "labels": labels,
    }  # fmt: skip
    asked = _read.question("sunburst", data, words)
    if not isinstance(rings, list | tuple) or not 2 <= len(rings) <= 3:
        raise InputError('sunburst(): write two or three variables, ["class", "term"].')
    if len(set(rings)) < len(rings):
        raise InputError("sunburst(): a variable is listed twice.")
    if combine_below is None:
        combine_below = 0.01 if len(rings) == 2 else 0.02
    known = isinstance(combine_below, int | float) and not isinstance(
        combine_below, bool
    )
    if not known or not 0 <= combine_below <= 0.5:
        raise InputError(
            f"combine_below=: write a proportion from 0 to 0.5, not {combine_below!r}."
        )
    if unit is not None and not isinstance(unit, str):
        raise InputError(f'unit=: write a word, unit="events", not {unit!r}.')
    rows = not asked.same_table or asked.people.twice
    tree = _Tree(asked, rings, combine_below, unit or ("rows" if rows else "subjects"))
    groups = groups_of(asked)
    if not groups:
        raise InputError("sunburst(): there is no group in by=.")
    wholes = [tree.whole(name, who) for name, who in groups]
    look = _looks(tree, wholes)
    picture = _Picture(wholes, look, tree)
    specs = [
        Spec(
            "sunburst", parts_of("sunburst"), (), groups=tuple(look),
            entries=tuple(Entry(n, "areas", n, own, said=True)
                          for n, own in look.items()),
            legend_title=asked.data.labels.get(rings[0], ""), named="",
            notes=(*asked.people.notes, *tree.notes, *whole.notes(tree)),
            alt=whole.alt(tree.unit), numbers=tuple(whole.rows),
            statistics=tuple(
                {k: v for k, v in row.items() if k not in ("count", "percent")}
                | {"statistic": name, "value": float(row[key])}
                for row in whole.rows
                for name, key in (("n", "count"), ("percent", "percent"))
            ),
            labels=Labels(of=f"{whole.total} {tree.unit}"),
            data=asked.data, heading=whole.group, sheet=partial(picture.page, whole),
            file=dict(zip(asked.people.by, names, strict=False)),
        )
        for whole, names in zip(
            wholes, [g.names for g in asked.groups] or [()], strict=False
        )
    ]  # fmt: skip
    return Figure._of(replace(specs[0], others=tuple(specs[1:])))


# ---- counting


@dataclass
class _Part:
    """A category, and those inside of it."""

    name: str
    count: int
    inside: list[_Part] = field(default_factory=list)


@dataclass(frozen=True)
class _Segment:
    """Angles are clockwise from the top."""

    ring: int
    start: float
    end: float
    name: str
    count: int
    first: str
    """The category of the first ring to which it belongs."""

    @property
    def middle(self) -> float:
        return (self.start + self.end) / 2


@dataclass
class _Whole:
    """The rows of one group."""

    group: str
    total: int = 0
    small: list[int] = field(default_factory=list)
    """The rows in each segment that is combined with others."""
    undivided: int = 0
    top: list[_Part] = field(default_factory=list)
    segments: list[_Segment] = field(default_factory=list)
    rows: list[dict[str, Any]] = field(default_factory=list)

    def arrange(self, rings: int) -> None:
        """Where each segment begins and ends, ring by ring."""
        now = [(p, p.name, "", 0.0) for p in self.top]
        for ring in range(rings):
            following, ends = [], dict[str, float]()
            for part, first, parent, begin in now:
                start = ends.get(parent, begin)
                end = ends[parent] = start + 2 * np.pi * part.count / self.total
                self.segments.append(
                    _Segment(ring, start, end, part.name, part.count, first)
                )
                self.rows.append(
                    {"group": self.group, "ring": ring + 1,
                     "inside": parent.lstrip("\0").replace("\0", ", "),
                     "name": part.name, "count": part.count,
                     "percent": 100 * part.count / self.total}
                )  # fmt: skip
                path = f"{parent}\0{part.name}"
                following += [(p, first, path, start) for p in part.inside]
            now = following

    def notes(self, tree: _Tree) -> list[str]:
        out = []
        if self.small:
            out.append(
                f"{tree.other} = {len(self.small)} small segments with "
                f"{sum(self.small)} {tree.unit}."
            )
        if self.undivided:
            verb = "is" if self.undivided == 1 else "are"
            out.append(
                f"{many(self.undivided, 'segment')} {verb} not subdivided because all "
                f"parts are below {100 * tree.smallest:g}% of the total."
            )
        return out

    def alt(self, unit: str) -> str:
        first = [r for r in self.rows if r["ring"] == 1][:12]
        parts = ", ".join(f"{r['name']} {r['percent']:.0f}%" for r in first)
        head = f"{self.group}: " if self.group else ""
        what = f"First ring: {parts}" if first else "No values"
        return f"Rings of parts. {head}{self.total} {unit}. {what}"


class _Tree:
    """Divides the rows level by level."""

    def __init__(
        self, asked: Ask, rings: Sequence[str], smallest: float, unit: str
    ) -> None:
        data = asked.data
        self.smallest, self.unit, self.notes = smallest, unit, list[str]()
        self.subject = asked.rows.subject
        self.use = self.subject >= 0
        self.levels: list[list[tuple[str, Mask]]] = []
        self.fixed = [name in asked.levels for name in rings]
        for name in rings:
            levels = _levels.in_order(asked, data, data.need(name, "rings"))
            more = unnamed(data, name, levels) & self.use if levels else ~self.use
            if levels and more.any():
                who = (  # Without a subject, it counts rows.
                    asked.who(more, records=True)
                    if asked.people.id
                    else many(int(more.sum()), "record")
                )
                self.notes.append(
                    f"Excluded: {who} with another value of "
                    f"{in_text(data.label(name))}."
                )
                self.use = self.use & ~more
            found = [(v.label, v.mask) for v in levels]
            self.levels.append([*found, (UNKNOWN, data.codes(name)[0] < 0)])
        self.number = data.is_number(rings[0])
        named = {name for level in self.levels for name, _ in level}
        self.other = "All others" if OTHER in named else OTHER
        """The name of what is combined. "Other" can be a category of the data."""

    def whole(self, group: str, who: Mask) -> _Whole:
        """The segments of the rows of these subjects."""
        rows = self.use & who[self.subject]
        out = _Whole(group, int(rows.sum()))
        out.top = self._divide(rows, 0, out)
        out.arrange(len(self.levels))
        return out

    def _divide(self, rows: Mask, ring: int, whole: _Whole) -> list[_Part]:
        if ring == len(self.levels):
            return []
        found = [(name, rows & mask) for name, mask in self.levels[ring]]
        sizes = {name: int(mask.sum()) for name, mask in found if mask.any()}
        names = [*sizes]
        if not self.fixed[ring]:
            names.sort(key=lambda n: (n == UNKNOWN, -sizes[n]))
        small = [n for n in names if sizes[n] < self.smallest * whole.total]
        if ring == 0 and len(names) - len(small) > MOST:
            large = sorted(
                (n for n in names if n not in small), key=lambda n: -sizes[n]
            )
            small += large[MOST:]
        if ring and len(small) == len(names):  # "Other" alone would say nothing
            whole.undivided += 1
            return []
        if len(small) < 2:  # one alone keeps its name
            small = []
        out = [
            _Part(name, sizes[name], self._divide(mask, ring + 1, whole))
            for name, mask in sorted(
                ((n, m) for n, m in found if n in sizes and n not in small),
                key=lambda f: names.index(f[0]),
            )
        ]
        if small:
            whole.small += [sizes[n] for n in small]
            out.append(_Part(self.other, sum(sizes[n] for n in small)))
        return out


def _looks(tree: _Tree, wholes: Sequence[_Whole]) -> dict[str, dict[str, Any]]:
    """A color for each category of the first ring, the same in all pictures."""
    size: dict[str, int] = {}
    for part in (p for whole in wholes for p in whole.top):
        size[part.name] = size.get(part.name, 0) + part.count
    names = [n for n, _ in tree.levels[0] if n in size and n != UNKNOWN]
    if not tree.fixed[0] and any(_levels.severity(n) is None for n in names):
        names.sort(key=lambda n: -size[n])
    split = _read.Split("", "", names, np.empty(0, np.int64), tree.number)
    out = _levels.styles_of(_levels.kind_of(split), names) if names else {}
    look = {n: (s.fill, s.hatch) for n, s in out.items()}
    for name, gray in zip((tree.other, UNKNOWN), GRAYS, strict=True):
        if name in size:
            look[name] = (gray, "")
    edge = {"edgecolor": EDGE, "linewidth": 0.5}
    return {n: {"color": c, "hatch": h, **edge} for n, (c, h) in look.items()}


# ---- the picture


@dataclass
class _Label:
    """A name beside the outer ring."""

    angle: float
    lines: list[Line]
    high: float
    y: float = 0.0


class _Picture:
    """All groups have rings of one size that begin at one place."""

    def __init__(
        self, wholes: Sequence[_Whole], look: Mapping[str, dict[str, Any]], tree: _Tree
    ) -> None:
        self.wholes, self.look, self.unit = wholes, look, tree.unit
        self.rings = len(tree.levels)

    def page(
        self, whole: _Whole, layout: Layout, wide: float, room: float | None
    ) -> Page:
        if not whole.total:
            return empty(layout, wide, room)
        self.layout, self.looks, self.total = layout, layout.looks, whole.total
        self.sheet = Sheet(layout, wide)
        self.font = self.looks.font("data_labels")
        size = max(self.looks.base().size, self.font.size / 0.875) / 8
        names = self._size(size, wide, room)
        turn = self._turn(names, wide, room)
        sides, high = self._sides(names[id(whole)], turn, room)
        if room is not None and high > room + 0.01:
            raise TooSmall(
                "the names at one side have no room below each other; combine_below= "
                "combines more segments", more_height=high - room,
            )  # fmt: skip
        self.sheet.out.height = room or high
        middle = np.array([wide / 2, self.sheet.out.height / 2])
        for one in sides:
            self._beside(middle, one)
        silent = [s for s in whole.segments if not self._segment(middle, s, turn)]
        self._center(middle, whole.total)
        if silent and self.looks.visible("data_labels"):
            verb = "is" if len(silent) == 1 else "are"
            self.sheet.out.notes = (
                f"{many(len(silent), 'inner segment')} {verb} too thin to be labeled.",
            )
        return self.sheet.out

    # ---- how large, and where the first segment begins

    def _size(
        self, size: float, wide: float, room: float | None
    ) -> dict[int, list[_Label]]:
        """The rings get smaller until the names beside them have room."""
        near = self.away = AWAY[0] * size
        shown = self.looks.visible("data_labels")
        for part in np.arange(1.0, 0.54, -0.05):
            self.radius = [r * size * float(part) for r in RINGS[self.rings]]
            outer = self.radius[-1]
            have = wide / 2 - outer - (near + 1 if shown else 1)
            if not shown:
                if have >= 0 and (room is None or 2 * outer + 6 <= room):
                    return {id(w): [] for w in self.wholes}
                continue
            out = {id(w): self._names(w, have) for w in self.wholes}
            self.broad = max(
                (width(v, self.font) for names in out.values()
                 for one in names for v in one.lines), default=0.0,
            )  # fmt: skip
            last = part < 0.56
            if self.broad <= have and (last or have >= NAMES * size) and (
                room is None or 2 * outer + 6 <= room
            ):  # fmt: skip
                return out
        raise TooSmall(
            "the names have no room beside the rings" if shown and self.broad > have
            else "the rings have no room",
            2 * max(0.0, (self.broad if shown else 0.0) - have),
            max(0.0, 2 * outer + 6 - (room or np.inf)),
        )  # fmt: skip

    def _names(self, whole: _Whole, have: float) -> list[_Label]:
        out = []
        for s in whole.segments:
            seen = self.looks.visible("data_labels", s.first)
            if s.ring == self.rings - 1 and seen and self._seen(s):
                lines = self._text(s, self.font, have, whole.total)
                high = len(lines) * self.font.line + 0.2 * self.font.size
                out.append(_Label(s.middle, lines, high))
        return out

    def _seen(self, s: _Segment) -> bool:
        return self.looks.visible("areas", s.first)

    def _text(self, s: _Segment, font: Font, room: float, total: int) -> list[Line]:
        """The name can be changed with ``replace_text()``. The number stays."""
        number = self.layout.label(s.count, total, s.first)
        text = f"{self.layout.own(s.name)} ({number})"
        if number.endswith(")"):  # n (%) has its own
            text = f"{self.layout.own(s.name)}, {number}"
        return self.layout.lines(text, font, room)

    def _turn(
        self, names: Mapping[int, Sequence[_Label]], wide: float, room: float | None
    ) -> float:
        """The first segment begins at the top.

        If then a line to a name would run over the rings, all of them begin a little
        further on.
        """

        def lines(turn: float) -> tuple[float, float]:
            """How far they run over the rings, and how long they are."""
            ways = [self._line(v) for one in names.values()
                    for v in self._sides(one, turn, room)[0]]  # fmt: skip
            over = round(sum(map(self._over, ways)), 3)
            return over, sum(float(np.hypot(*(w[2] - w[1]))) for w in ways)

        if not lines(0.0)[0]:
            return 0.0
        free = wide / 2 - self.radius[-1] - self.broad - 1
        k = self.away / AWAY[0]
        self.away = float(np.clip(free, self.away, AWAY[1] * k))
        return float(min(2 * np.pi * np.arange(TURNS) / TURNS, key=lines))

    def _sides(
        self, names: Sequence[_Label], turn: float, room: float | None
    ) -> tuple[list[_Label], float]:
        """The names with their places, and the height of the sheet."""
        turned = [replace(v, angle=(v.angle + turn) % (2 * np.pi)) for v in names]
        right = [v for v in turned if np.sin(v.angle) >= 0]
        left = [v for v in turned if np.sin(v.angle) < 0]
        both = [sum(v.high for v in side) for side in (left, right)]
        high = max(2 * self.radius[-1], *both) + 6
        half = max(high, room or 0.0) / 2 - 1
        for side in (left, right):
            side.sort(key=lambda v: -np.cos(v.angle))
            wants = [(self.radius[-1] + 7) * -float(np.cos(v.angle)) for v in side]
            places = spread(wants, [v.high for v in side])
            edge = -half  # downwards, and then back from the lower edge
            for i, one in enumerate(side):
                places[i] = max(places[i], edge + one.high / 2)
                edge = places[i] + one.high / 2
            edge = half
            for i, one in reversed([*enumerate(side)]):
                places[i] = min(places[i], edge - one.high / 2)
                edge = places[i] - one.high / 2
                one.y = -places[i]
        return [*left, *right], high

    def _line(self, one: _Label) -> Floats:
        """From the segment to its name, seen from the middle of the rings."""
        outer = self.radius[-1]
        way = np.array([np.sin(one.angle), np.cos(one.angle)])
        side = 1 if way[0] >= 0 else -1
        end = (side * (outer + self.away - 3), one.y)
        return np.array([outer * way, (outer + 5) * way, end])

    def _over(self, line: Floats) -> float:
        """How deep this line cuts into the rings."""
        _, start, end = line
        way = end - start
        near = start + float(np.clip(-start @ way / (way @ way), 0, 1)) * way
        return max(self.radius[-1] + 1 - float(np.hypot(*near)), 0.0)

    # ---- the segments and their names

    def _beside(self, middle: Floats, one: _Label) -> None:
        """A name left or right of the rings, with a thin line to its segment."""
        line = self._line(one) + middle
        self.sheet.line("lines", line, {"color": SOFT, "linewidth": 0.5})
        side = 1 if np.sin(one.angle) >= 0 else -1
        for i, text in enumerate(one.lines):
            y = line[-1][1] + ((len(one.lines) - 1) / 2 - i) * self.font.line
            self.sheet.write(text, self.font, line[-1][0] + 3 * side, y, "data_labels",
                             "left" if side > 0 else "right")  # fmt: skip

    def _segment(self, middle: Floats, s: _Segment, turn: float) -> bool:
        """Is its name or number shown, here or beside the rings?"""
        if not self._seen(s):
            return True
        inner, outer = self.radius[s.ring], self.radius[s.ring + 1]
        own = {**self.look[s.first], "tint": LIGHTER * s.ring}
        if s.ring:
            own["hatch"] = ""
        steps = 2 + int((s.end - s.start) * 40)
        angles = np.linspace(s.start, s.end, steps) + turn
        way = np.column_stack([np.sin(angles), np.cos(angles)])
        at = np.concatenate([outer * way, inner * way[::-1]]) + middle
        tip = f"{s.name}: {s.count} {self.unit}"
        self.sheet.shape("areas", at, s.first, own, tip)
        if s.ring == self.rings - 1 or not self.looks.visible("data_labels", s.first):
            return True
        font = self.looks.font("data_labels", s.first)
        look = self.looks.look("areas", s.first, own=own)
        far, arc = (inner + outer) / 2, s.end - s.start
        angle = s.middle + turn
        x, y = middle + far * np.array([np.sin(angle), np.cos(angle)])
        if s.ring == 0:
            text = self.layout.label(s.count, self.total, s.first)
            number = self.layout.lines(text, font)[0]
            place = self._place(s, turn, width(number, font) + 3, 1.15 * font.size)
            if place is not None:
                self.sheet.write_on(look, number, font, *(middle + place))
            return place is not None
        # Along the radius, and never upside down.
        lines = self._text(s, font, outer - inner - 6, self.total)
        tall = len(lines) * font.line
        if (arc < np.pi and tall > 2 * (inner + 3) * np.tan(arc / 2)) or (
            max(width(v, font) for v in lines) > outer - inner - 6
        ):  # fmt: skip
            return False
        flat = np.pi / 2 - angle + (0 if np.sin(angle) >= 0 else np.pi)
        for i, line in enumerate(lines):
            up = ((len(lines) - 1) / 2 - i) * font.line
            self.sheet.write(
                line, self.sheet.on(font, look), x - up * np.sin(flat),
                y + up * np.cos(flat), "data_labels", "center", float(np.degrees(flat)),
            )  # fmt: skip
        return True

    def _place(
        self, s: _Segment, turn: float, wide: float, high: float
    ) -> Floats | None:
        """Where a number lies whole in its segment, as near to the middle as it can."""
        inner, outer = self.radius[s.ring], self.radius[s.ring + 1]
        edge = np.array([(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)]) / 2
        for part in sorted(np.linspace(0, 1, 81), key=lambda v: abs(v - 0.5)):
            angle = s.start + part * (s.end - s.start) + turn
            at: Floats = (inner + outer) / 2 * np.array([np.sin(angle), np.cos(angle)])
            x, y = (at + edge * (wide, high)).T
            far, around = np.hypot(x, y), np.arctan2(x, y) - s.start - turn
            if (inner <= far.min() and far.max() <= outer
                    and (around % (2 * np.pi)).max() <= s.end - s.start):  # fmt: skip
                return at
        return None

    def _center(self, middle: Floats, total: int) -> None:
        """How many rows there are, and what they are."""
        if not self.looks.visible("data_labels"):
            return
        unit = self.unit
        if total == 1 and " " not in unit:
            unit = unit.removesuffix("s")
        room = 1.7 * self.radius[0]
        bold = replace(self.font, bold=True)
        lines = [(self.sheet.number(total, bold), bold)]
        lines += [(v, self.font) for v in self.layout.lines(unit, self.font, room)]
        for i, (line, font) in enumerate(lines):
            y = middle[1] + ((len(lines) - 1) / 2 - i) * font.line
            self.sheet.write(line, font, middle[0], y, "data_labels", "center")
