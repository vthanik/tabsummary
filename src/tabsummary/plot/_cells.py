"""What the box plot and the means share: values of each group at each place of an axis.

They are read as the tables read them, and the rows below the axis are written by them.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from itertools import pairwise
from typing import TYPE_CHECKING, Any, Literal

import numpy as np

from .._ask import Ask
from .._data import Data, Floats, text_of
from .._errors import InputError
from .._groups import SINGLE, Group
from .._statistics import METHODS
from .._words import MEASURED, kind_of, read
from .._words import read_cells as read_words
from ..stat._input import confidence_level
from . import _dates, _read, _visits
from ._base import Draft
from ._colors import INK
from ._comparison import (
    NEEDS_COMPARISON,
    NO_ROWS,
    NOT_ESTIMABLE,
    PAIRS,
    Comparison,
    P,
    comparable,
    not_tested,
    p_notes,
)
from ._limits import Limits
from ._own import Source, both_names
from ._p_value import p_printed
from ._spec import Axis, Below, Ref
from ._times import NE
from ._visits import Cell, Visits, group_name

if TYPE_CHECKING:
    from .figure import Figure

STATISTICS = ("n", "missing", "mean", "sd", "median", "q1", "q3", "min", "max")
ROWS = (
    "n", "missing", "mean", "sd", "mean (sd)", "median", "q1, q3", "median (q1, q3)",
    "min", "max", "min, max",
)  # fmt: skip
"""What can stand below the axis."""
WIDTH = 440.0
"""About how wide all plots beside each other are, in points."""


def read_cells(
    name: str, data: Any, y: Any, x: Any, panels: Any, words: Mapping[str, Any],
    *, steps: bool = False, apart: Any = None, confidence: float = 0.95,
    most: int | None = 60, on_x: bool = False,
    change: Callable[[Ask, Floats], Floats] | None = None,
) -> tuple[Visits, list[str]]:  # fmt: skip
    """The values of each group at each place, read as the tables read them.

    ``steps``: names stand at equal distances, also ``"Week 8"``. ``most``: so many
    places can be shown. ``on_x``: the values stand on the x axis, so they can be dates,
    and the panels tell visits apart. ``change``: gives the values as the figure needs
    them, for example those below a limit.
    """
    data, y = _read.split_first(data, y)
    asked = _read.question(name, data, words)
    asked.confidence = confidence_level(confidence)
    word = "x=" if on_x else "y="
    if y is None:
        raise InputError(
            f'{name}(): name the variable with the values, {word}"weight".'
        )
    y = asked.data.need(y, word)
    if x is not None:
        asked.data.need(x, "x=")
    _read.split(asked, panels)
    known = asked.data
    named = (
        steps
        and x is not None
        and (x in asked.levels or not (known.is_number(x) or known.is_date(x)))
    )
    draft = Draft(asked.people.notes, named)
    try:
        levels = _visits._time_levels(asked, x)
        values = _dates.read(known, y, word)[0] if on_x else known.finite(y, word)
        values = values if change is None else change(asked, values)
        seen = _visits._gather(asked, y, x, values, levels, apart, draft)
    except InputError as error:  # the tables say time=
        says = str(error)
        if on_x:
            panels = "draw a panel for each visit with panels="
            says = says.replace("name the visits with time=", panels)
        raise InputError(says.replace("time=", "x=")) from None
    if most and len(seen.visits) > most:
        raise InputError(
            f"x=: {x} has {len(seen.visits)} different values, too many to show "
            "each of them. Name a variable with fewer, such as the planned visit."
        )
    notes = [*draft.notes, *asked.lost]
    if x is not None and asked.people.id is None:
        notes.append("Each row of the data counts as one value of its own.")
    return seen, notes


class Cells:
    """All groups at all places, and what is known about them."""

    compares = False
    """Has the figure ``.add_comparison()``?"""
    place: Mapping[str, float]
    """By the name of a visit."""
    scaled: bool
    """Do numbers and dates stand to scale?"""
    grouped: bool
    """Are there several groups at a place?"""
    normal = Limits()
    """The lines of ``low=`` and ``high=``."""
    horizontal = False
    """Do the values go from left to right?"""

    def __init__(self, seen: Visits, notes: list[str], x: str | None) -> None:
        self.seen, self.notes, self.x = seen, notes, x
        self.names = seen.names
        self.writer = _visits.Below(seen)
        self.tested: dict[tuple[str, str, float], str] = {}
        """The p-values as they are printed below the axis, by their place."""
        self.versus = ""
        """The group that the others are compared with."""
        self.asked_p = False
        """Did ``.add_comparison()`` ask for them?"""
        self.methods: list[str] = []
        """The notes on the p-values."""
        self.no_p = NEEDS_COMPARISON if self.compares else (
            'is not calculated here. Print your own with .add_table(data, text="p").'
        )  # fmt: skip
        """Why there are none."""
        if self.compares and len(self.names) < 2 and seen.true_scale:
            self.no_p = "needs groups, by=."

    def note(self, text: str) -> None:
        if text and text not in self.notes:
            self.notes.append(text)

    def cells(self, panel: str) -> list[tuple[Cell, str, float]]:
        """Those with values: the name of the group, and the middle of its place."""
        return [
            (c, group_name(c.group), self.at(c))
            for c in self.seen.of(panel) if len(c.values)
        ]  # fmt: skip

    def at(self, cell: Cell) -> float:
        if self.x is None:
            return float(self.names.index(group_name(cell.group)))
        return self.place[cell.visit.label]

    def _source(self, known: Data) -> Source:
        """Where ``add_points`` finds the place and the group of a row."""
        groups = tuple(self.seen.asked.people.by)
        by = both_names(groups) or None
        by, x = (by, self.x) if self.x else (None, by)
        return Source(known, x, by, self.seen.asked.panels, y=self.seen.value,
                      groups=groups)  # fmt: skip

    def _kind(self) -> Literal["number", "date", "names"]:
        if not self.scaled:
            return "names"
        return "date" if self.seen.asked.data.is_date(str(self.x)) else "number"

    def _y_axis(self, panels: Sequence[str]) -> Axis:
        raise NotImplementedError

    def _zero(self) -> tuple[Ref, ...]:
        """A line at 0 where values lie on both sides of it, as for a change."""
        both = [[c.values for c, _, _ in self.cells(p)] for p in self.seen.panels]
        all_ = [np.concatenate(v) for v in both if v]
        if not any(v.min() < 0 < v.max() for v in all_):
            return ()
        look = {"color": INK, "linestyle": "solid"}
        return (Ref("y", (0.0,), key="reflines-zero", own=look, quiet=True),)

    def _own_scales(self) -> bool:
        """Panels of groups are there to be compared. Panels of tests have units."""
        ends = [self._y_axis([p]) for p in self.seen.panels if self.cells(p)]
        asked = self.seen.asked
        if len(ends) < 2 or asked.of_subject(str(asked.panels)):
            return False
        whole = max(a.high for a in ends) - min(a.low for a in ends)
        return min(a.high - a.low for a in ends) < 0.5 * whole

    def _text(self, cell: Cell, word: str) -> str:
        (pattern,) = read_words(word, "axis_table()")
        return self.writer._one(pattern, cell.panel, cell.group, cell.visit)

    def _below(self) -> Below:
        subjects = self.seen.asked.people.id is not None or self.x is None
        heads = {w: self.writer._head(p) for w in ROWS for p in [read(w, "mean", "")]}
        many = "Number of subjects" if subjects else "Number of values"
        heads["n"] = many if self.grouped and not self.horizontal else "n"
        cells = {self._key(c): c for c in self.seen.cells.values()}
        tested = {g for _, g, _ in self.tested}
        if tested:
            heads[P] = f"p-value vs {self.versus}"
        few = any(len(c.values) < 2 for c in cells.values())
        if few or "NE" in self.tested.values():
            self.note(NE)  # printed only if "NE" is

        def count(word: str, panel: str, group: str, at: Sequence[float]) -> list[str]:
            if word == P:
                return [self.tested.get((panel, group, round(v, 9)), "") for v in at]
            found = [cells.get((panel, group, round(v, 9))) for v in at]
            return [self._text(c, word) if c and c.whole else "" for c in found]

        groups = tuple(self.names) if self.x is not None else ("",)
        return Below(
            _Heads(heads, self.writer._head), count, groups,
            ("n", P) if tested and self.asked_p else ("n",),
            many.removeprefix("Number of "),
            only={P: [g for g in groups if g in tested]},
            needs={} if tested else {P: self.no_p}, notes={P: self.methods},
        )  # fmt: skip

    def _key(self, cell: Cell) -> tuple[str, str, float]:
        """The place of a number below the axis: panel, row and place."""
        group = group_name(cell.group) if self.x is not None else ""
        return cell.panel, group, round(self.at(cell), 9)

    # ---- comparisons

    def _tests(self, how: Comparison, test: str) -> list[dict[str, Any]]:
        """A p-value for two groups at each place, or for two places."""
        across, self.asked_p = len(self.names) < 2, True
        out = []
        for panel in self.seen.panels:
            for place in ("",) if across else self.place:
                here = {
                    c.visit.label if across else group_name(c.group): c
                    for c in self.seen.of(panel) if across or c.visit.label == place
                }  # fmt: skip
                for first, second in how.pairs:
                    a, b = here[first], here[second]
                    if self._common(a, b, first, second):
                        continue
                    if not b.whole:
                        continue
                    found = p_of(test, b.values, a.values) or NOT_ESTIMABLE
                    if how.to != PAIRS:
                        self.tested[self._key(b)] = found["text"]
                    where = self._where(b) | {"group": second, "versus": first}
                    out.append({**where, **found})
        self._say_tests(out, how.to)
        self.no_p = f"is not there: nothing could be compared with {how.to!r}."
        if how.to == PAIRS:
            self.no_p = NO_ROWS
        if not across and (note := not_tested(self.seen.groups)):
            self.methods.append(note)
        return out

    def _common(self, a: Cell, b: Cell, first: str, second: str) -> bool:
        """Do they have subjects in common? The tests are for different subjects."""
        if not np.intersect1d(a.subject, b.subject).size:
            return False
        by_place = not self.grouped and self.x is not None
        if by_place and self.seen.asked.people.id is not None:
            raise InputError(
                f"add_comparison(): the same subjects are at {first} and at {second}. "
                "This test is for different subjects. Name the groups with by=."
            )
        self.note(f"Not compared, because of common subjects: {first} and {second}.")
        return True

    def _say_tests(self, tests: Sequence[Mapping[str, Any]], versus: str) -> None:
        self.versus = versus
        self.methods = p_notes(tests)

    def _where(self, cell: Cell) -> dict[str, Any]:
        out: dict[str, Any] = {"panel": cell.panel, "group": group_name(cell.group)}
        if self.x is None:
            return out
        return {**out, "x": self.at(cell) if self.scaled else cell.visit.label}

    def _statistics(self) -> list[dict[str, Any]]:
        out = []
        for cell in self.seen.cells.values():
            names = STATISTICS if len(cell.values) else ("n", "missing")
            found = cell.find(names, 0.95)
            for word in names:
                if found.get(word) is not None:
                    rule = METHODS["median"] if word in ("median", "q1", "q3") else None
                    out.append(
                        {**self._where(cell), "statistic": word, "value": found[word],
                         "text": self._text(cell, word), "versus": None,
                         "method": rule}
                    )  # fmt: skip
        return out


def p_of(test: str, a: Floats, b: Floats) -> dict[str, Any]:
    """The p-value for two groups, as the tables print it, or nothing."""
    if min(len(a), len(b)) < 2:
        return {}
    from ..stat import numbers, ranks  # loads scipy, which is slow

    how: dict[str, Callable[..., Any]] = {
        "wilcoxon": ranks.wilcoxon,
        "t test": numbers.t_test,
        "t test of logarithms": numbers.geometric_mean_ratio,
    }
    answer = how[test](a, b)
    if answer.p_value is None or answer.p_value != answer.p_value:
        return {}
    return {
        "statistic": P, "value": float(answer.p_value),
        "text": p_printed(answer.p_value), "method": answer.method,
    }  # fmt: skip


def comparable_cells(
    draw: Callable[[Comparison | None], Figure], seen: Visits, x: str | None,
    tests: tuple[str, ...], no: str = "",
) -> Figure:  # fmt: skip
    """The figure with ``.add_comparison()``, for its groups or for its places."""
    groups: Sequence[Group] = seen.groups
    if not no and len(groups) < 2 and x is not None and not seen.true_scale:
        everybody = groups[0].members
        groups = [Group((v.label,), SINGLE, everybody) for v in seen.visits]
    return comparable(draw, groups, statistics=(P,), tests=tests, pairs=True, no=no)


class Visited(Cells):
    """The same over time: places to scale, visits that stand apart, gaps."""

    def __init__(self, seen: Visits, notes: list[str], x: str | None) -> None:
        super().__init__(seen, notes, x)
        self.scaled = x is not None and seen.true_scale
        self.apart = {v.label for v in seen.visits if v.apart}
        self.place = {v.label: v.x for v in seen.visits}
        self.bare = self.scaled and not self.apart and self._unnamed()
        """Are the places numbers or dates without other names?"""

    def _unnamed(self) -> bool:
        data = self.seen.asked.data
        values = {text_of(v) for v in data.codes(str(self.x))[1]}
        known = data.is_number(str(self.x)) or data.is_date(str(self.x))
        return known and values >= {*self.place}

    def _ordered(self) -> bool:
        """Does something lie between two places, so that a line can join them?"""
        data, x = self.seen.asked.data, str(self.x)
        return (
            self.scaled
            or x in self.seen.asked.levels
            or data.declared(x) is not None
            or data.partner(x) is not None
        )

    def _x_axis(self) -> Axis:
        if self.x is None:
            names = ("",) if self.names == ["All"] else tuple(self.names)
            return Axis(kind="names", names=names)
        label, at = self.seen.time_label, [*self.place.values()]
        # "Week 8" needs no "AVISIT" below it, but 8 needs a name.
        label = "" if label == self.x and not self.bare else label
        if not self.scaled and not self.apart:
            return Axis(label, "names", names=tuple(self.place))
        kind: Literal["number", "date"] = "date" if self._kind() == "date" else "number"
        if not self.scaled:
            return Axis(label, kind, -0.5, max(at) + 0.5, exact=True, ticks=self.place,
                        places=self.place)  # fmt: skip
        room = WIDTH / min(len(self.seen.panels), 3) / ((max(at) - min(at)) or 1.0)
        if self.bare:
            gap = (45 if kind == "date" else 20) / room
            some = _far_enough(sorted(at), gap) if len(at) <= 25 else None
            places = {f"{v:.10g}" if kind == "number" else k: v
                      for k, v in self.place.items()}  # fmt: skip
            places = places if len(at) <= 60 else {}
            return Axis(label, kind, min(at), max(at), ticks=some, places=places)
        near = min((b - a for a, b in pairwise(sorted(at))), default=np.inf)
        return Axis(label, kind, min(at), max(at), ticks=self.place, places=self.place,
                    equal=near * room < 16)  # fmt: skip

    def _empty(self, panel: str) -> list[tuple[int, str]]:
        """Rows of the data without a value: the subject and its place."""
        asked = self.seen.asked
        codes, values = asked.data.codes(str(self.x))
        names = [*map(text_of, values), ""]
        missing = ~np.isfinite(asked.data.finite(self.seen.value, "y="))
        rows = np.logical_or.reduce(asked.rows.groups) & missing & (codes >= 0)
        for block in asked.blocks():
            if block.label == panel:
                rows = rows & block.mask
        return [(int(asked.rows.subject[i]), names[codes[i]])
                for i in np.flatnonzero(rows)]  # fmt: skip

    def _x_of(self, at: float, label: str) -> float | str:
        """What ``.numbers`` holds for a place."""
        return float(at) if self.bare else label

    def _before_apart(self) -> tuple[Ref, ...]:
        if not self.apart:
            return ()
        last = max(v for k, v in self.place.items() if k not in self.apart)
        first = min(self.place[k] for k in self.apart)
        own, at = {"linestyle": "dotted"}, ((last + first) / 2,)
        return (Ref("x", at, key="reflines-apart", own=own, quiet=True),)

    def _where(self, cell: Cell) -> dict[str, Any]:
        out = super()._where(cell)
        if self.x is not None:
            out["x"] = self._x_of(self.at(cell), cell.visit.label)
        return out


def _far_enough(places: Sequence[float], gap: float) -> list[float]:
    """The first and the last, and between them those with room for their numbers."""
    out = [places[0]]
    for v in places[1:-1]:
        if v - out[-1] >= gap and places[-1] - v >= gap:
            out.append(v)
    return [*out, places[-1]] if len(places) > 1 else out


class _Heads(dict[str, str]):
    """The heading of each row, also of every other statistic that a table can print."""

    def __init__(self, known: Mapping[str, str], head: Callable[..., str]) -> None:
        super().__init__(known)
        self.head = head

    def __contains__(self, word: object) -> bool:
        try:
            return super().__contains__(word) or bool(self[str(word)])
        except InputError:
            return False

    def __missing__(self, word: str) -> str:
        (pattern,) = read_words(word, "axis_table()")
        for one in pattern.slots:
            if one.name not in ("n", "missing") and kind_of(one.name) not in MEASURED:
                raise InputError(f"axis_table(): {word!r} is no statistic of values.")
        return self.head(pattern)
