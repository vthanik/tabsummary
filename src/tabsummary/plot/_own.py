"""Figures from the user's own numbers: ``Figure(data, x="week").add_line(...)``."""

from __future__ import annotations

import warnings
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from importlib.util import find_spec
from itertools import count
from typing import Any

import narwhals.stable.v2 as nw
import numpy as np
from numpy.typing import NDArray

from .._data import Data, Floats, Mask, is_frame, text_of
from .._errors import InputError, warn
from .._groups import Group, Level, People, levels_of, natural
from . import _dates
from ._colors import places_of, styles
from ._parts import parts_of
from ._spec import Axis, Below, Entry, Mark, Missed, Panel, Spec


@dataclass(frozen=True)
class Source:
    """Where the numbers come from, if an ``add_...`` names no others."""

    data: Data | None
    x: str | None
    by: str | None
    panels: str | None
    levels: Mapping[str, Sequence[str]] = field(default_factory=dict)
    labels: Mapping[str, str] = field(default_factory=dict)
    inside: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    """By panel the variables that split the figure, each with its value there. Only if
    ``panels`` alone does not say it."""
    named: Mapping[str, Any] = field(default_factory=dict)
    """``levels=`` of the figure: a panel "Women" can hold the rows with F."""
    total: Mapping[str, str] = field(default_factory=dict)
    """``total=`` of the figure: by the variable of the groups, the name of them all."""
    y: str | None = None
    """The values, if the figure shows them as they are in the data."""
    groups: tuple[str, ...] = ()
    """The variables of the groups of the figure. Of two, `joined` makes one."""
    id: str | None = None
    """The variable that identifies the subject."""
    pages: tuple[Source, ...] = ()
    """With ``pages=``: the same for the rows of each page."""

    def completed(
        self, table: Data, used: Sequence[str | None], own: bool
    ) -> tuple[Data, list[str], Mask]:
        """The rows with the variables that only the table of their subjects has.

        ``own``: the rows are those of the figure. Their group and their panel are those
        of the subject then, as in the figure itself. Also returns the names of these
        variables, and which rows are of a subject of the figure.
        """
        everybody: Mask = np.ones(table.count, bool)
        if self.data is None or self.data.whose is None:
            return table, [], everybody
        rows, id = self.data.whose
        people = rows.people
        mine = [*self.groups, *self._split_columns()]
        new = [
            c for c in dict.fromkeys(filter(None, [*mine, *used]))
            if c in people.table.names
            and (c not in table.names or (own and c in mine and people.have_one(c)))
        ]  # fmt: skip
        if not own and (not new or id not in table.names):
            return table, [], everybody
        subject = rows.subject if own else people.find(table, id)
        backend = nw.get_native_namespace(table.frame)
        frame = table.frame
        for c in new:
            if not people.have_one(c):
                raise InputError(
                    f"Some subjects have more than one {c}, so every row must say "
                    f"which one. Add the variable {c} to the data."
                )
            values = people.values_for(subject, c)
            frame = frame.with_columns(nw.new_series(c, values, backend=backend))
        whole = Data(frame.to_native(), table.labels) if new else table
        return whole, new, subject >= 0

    def joined(self, table: Data) -> Data:
        """With the groups of two variables as one: ``"Placebo, F"``."""
        if len(self.groups) < 2 or not all(c in table.names for c in self.groups):
            return table
        each = zip(*(table.values(c) for c in self.groups), strict=True)
        texts = [None if None in v else ", ".join(map(text_of, v)) for v in each]
        own = nw.get_native_namespace(table.frame)
        one = nw.new_series(both_names(self.groups), texts, nw.String(), backend=own)
        return Data(table.frame.with_columns(one).to_native(), table.labels)

    def _split_columns(self) -> list[str]:
        """The variables that say in which panel a row belongs."""
        every = {c: None for said in self.inside.values() for c in said}
        every |= {self.panels: None} if self.panels and not self.inside else {}
        return [*every]

    def _apart(self) -> set[str]:
        """The variables whose groups have a panel each, with one for them all."""
        return {c for said in self.inside.values() for c in said}

    def holds_subjects(self, table: Data) -> bool:
        """Has each row of these data the id of a subject, as the rows of the figure?"""
        return self.id in table.names

    def rooms(self, table: Data, panels: Sequence[str]) -> dict[str, Mask]:
        """By panel, which rows belong there. Without the variable, all of them do."""
        return {panel: self._room(table, panel) for panel in panels}

    def _room(self, table: Data, panel: str) -> Mask:
        alone = {self.panels: panel} if self.panels else {}
        out = np.ones(table.count, bool)
        for column, value in self.inside.get(panel, alone).items():
            if column in table.names:
                out &= _rows_with(table, column, value, self.named)
        return out

    def as_shown(
        self, table: Data, columns: Sequence[str | None], every: bool
    ) -> tuple[Data, NDArray[np.intp], dict[str, Mask]]:
        """The rows that the figure shows, with its names, and which rows they were.

        ``every``: a row stands once in each group that holds it, such as its treatment
        and all together. Otherwise only in the smallest one. The last says by variable
        which rows are there again, beyond the one in their smallest group.
        """
        of, again = np.arange(table.count), dict[str, Mask]()
        beside = {*self.groups} - self._apart() if every else {*()}
        total = {c: name for c, name in self.total.items() if c in beside}
        for column in columns:
            if column not in {*self.named, *total} or column not in table.names:
                continue
            codes = table.codes(column)[0]
            names = [*self._names_of(table, column, total.get(column)), []]
            names = names if every else [own[:1] for own in names]
            rows = np.repeat(np.arange(len(codes)), [len(names[i]) for i in codes])
            new = [name for i in codes for name in names[i]]
            own = nw.get_native_namespace(table.frame)
            texts = nw.new_series(column, new, nw.String(), backend=own)
            named = table.frame[rows].with_columns(texts).to_native()
            table, of = Data(named, table.labels), of[rows]
            again = {c: mask[rows] for c, mask in again.items()}
            again[column] = np.diff(rows, prepend=-1) == 0
        return table, of, again

    def _names_of(
        self, table: Data, column: str, total: str | None
    ) -> list[list[str]]:  # fmt: skip
        """By value of this variable, the groups that hold it, the smallest first."""
        codes, values = table.codes(column)
        known = _levels_here(table, column, self.named)
        shown = {*map(str, self.named.get(column) or ()), total}
        out = []
        for i, name in enumerate(map(text_of, values)):
            row = int(np.argmax(codes == i))
            found = [one for one in known if one.mask[row]]
            found.sort(key=lambda one: (one.label != name, one.hits.sum()))
            labels = [one.label for one in found]
            if not labels and name in shown:  # the data have the name of the figure
                labels = [name]
            more = labels and total and total not in labels
            out.append([*labels, str(total)] if more else labels)
        return out

    def rooms_of_shown(
        self, plain: Data, table: Data, of: NDArray[np.intp], again: Mapping[str, Mask],
        panels: Sequence[str],
    ) -> dict[str, Mask]:  # fmt: skip
        """By panel, which rows of ``as_shown`` belong there. ``plain``: as they were.

        A panel holds all groups of its rows, such as Placebo and Total. If each group
        has a panel of its own, it holds this one, and the panel of all each row once.
        """
        out = {p: room[of] for p, room in self.rooms(plain, panels).items()}
        for column in {*self.groups} & self._apart() & {*again}:
            codes, values = table.codes(column)
            for panel, room in out.items():
                name = self.inside.get(panel, {}).get(column)
                same = np.array([*(text_of(v) == name for v in values), False])[codes]
                room &= ~again[column] if name is None else same
        return out

    def splits(self, table: Data) -> list[str]:
        """The variables of this table that say where a row belongs."""
        return [c for c in self._split_columns() if c in table.names]

    def spec(self) -> Spec:
        groups = self.names(self.data, self.by)
        panels = self.names(self.data, self.panels) or ("",)
        axis = Axis(label=self.label(self.x))
        if self.data is not None and self.x is not None:
            axis = self.axis(axis, self.data, self.x)
        return Spec(
            "figure", {k: v for k, v in parts_of("figure").items() if k not in DATA},
            tuple(Panel(p, x=axis, y=Axis(grid=True)) for p in panels),
            groups=groups, data=self.data,
            legend_title=self.title(self.by),
        )  # fmt: skip

    def title(self, by: str | None) -> str:
        """Of the legend: a label. The name of a variable alone is none."""
        label = self.label(by)
        return "" if label == by else label

    def label(self, name: str | None) -> str:
        if name is None:
            return ""
        own = self.data.labels if self.data is not None else {}
        return self.labels.get(name) or own.get(name) or name

    def names(self, data: Data | None, column: str | None) -> tuple[str, ...]:
        """The values of a variable: as in ``levels=``, or in their natural order."""
        if data is None or column is None:
            return ()
        data.need(column, "by=")
        found = [text_of(v) for v in data.codes(column)[1]]
        if (order := self.levels.get(column)) is not None:
            known = [str(v) for v in order]
            if lost := [v for v in found if v not in known]:
                raise InputError(
                    f"levels=: {column} also holds {', '.join(map(repr, lost[:5]))}."
                )
            return tuple(known)
        return tuple(sorted(found, key=natural))

    def axis(self, axis: Axis, data: Data, name: str) -> Axis:
        """Numbers, dates or names."""
        data.need(name, "x=")
        if data.is_date(name):
            return replace(axis, kind="date", low=np.inf, high=-np.inf)
        if data.is_number(name) and name not in self.levels:
            return replace(axis, low=np.inf, high=-np.inf)
        return replace(axis, kind="names", names=self.names(data, name))


DATA = ("lines", "points", "bars", "bands", "error_bars", "axis_table")


def _rows_with(table: Data, column: str, value: str, levels: Mapping[str, Any]) -> Mask:
    """The rows with this value, as the data write it or as the figure shows it."""
    codes, values = table.codes(column)
    texts = [text_of(v) for v in values]
    shown: Mask = np.array([*(text == value for text in texts), False])[codes]
    if isinstance(levels.get(column), str | None):  # an order, and no names
        return shown
    found = {one.label: one.mask for one in _levels_here(table, column, levels)}
    return found.get(value, shown)


def _levels_here(table: Data, column: str, levels: Mapping[str, Any]) -> list[Level]:
    """The groups of this variable. None, if the rows have the names of the figure."""
    try:
        return levels_of(table, column, levels)
    except InputError:
        texts = {*map(text_of, table.codes(column)[1])}
        if not texts <= {*map(str, levels.get(column) or ())}:
            raise
        return []


def both_names(groups: Sequence[str]) -> str:
    """``"arm"``, or for two variables the name of what `Source.joined` makes."""
    return ", ".join(groups)


def inside(people: People, group: Group) -> dict[str, str]:
    """By variable of ``by=``, the value of a group. All subjects together have none."""
    levels = people.by_levels if people.by else ()
    return {
        column: name
        for column, known, name in zip(people.by, levels, group.names, strict=False)
        if name in {one.label for one in known}
    }


def start(
    data: Any, *, x: Any, by: Any, panels: Any, levels: Any, labels: Any
) -> Source:
    table = None if data is None else Data(data, labels)
    return Source(table, x, by, panels, levels or {}, labels or {})


def text_mark(label: str, at: Sequence[float], **more: Any) -> Mark:
    """``at``: nothing for a text in a corner."""
    x, y = np.array(at[:1], float), np.array(at[1:], float)
    return Mark("data_labels", "text", x, y, texts=(label,), **more)


def _numbers(data: Data, name: str, axis: Axis, word: str) -> Floats:
    if axis.kind == "names":
        codes, values = data.codes(name)
        known = [text_of(v) for v in values]
        if lost := [v for v in known if v not in axis.names]:
            raise InputError(
                f"{word}: {lost[0]!r} is not on the axis. There are: "
                f"{', '.join(axis.names)}."
            )
        return np.array([*(float(axis.names.index(v)) for v in known), np.nan])[codes]
    if axis.places:  # visits have names and stand at numbers
        codes, values = data.codes(name)
        known = [text_of(v) for v in values]
        if known and all(v in axis.places for v in known):
            return np.array([*(float(axis.places[v]) for v in known), np.nan])[codes]
    return _dates.read(data, name, word)[0]


def _grown(axis: Axis, *values: Floats) -> Axis:
    """The axis holds these values too."""
    found = np.concatenate([np.asarray(v, float).ravel() for v in values])
    found = found[np.isfinite(found)]
    if axis.kind == "names" or not len(found):
        return axis
    return replace(
        axis,
        low=min(axis.low, float(found.min())),
        high=max(axis.high, float(found.max())),
    )


NAMES = {"lines": "add_line", "points": "add_points", "bars": "add_bars"}


class _NowhereError(InputError):
    """No row belongs to a panel. On one page of several that is no mistake."""


def add(figure: Any, part: str, words: Mapping[str, Any]) -> Any:
    """Lines, points or bars through the user's numbers, or those of the figure."""
    own = words.get("data") is None and isinstance(words["y"], str | None)
    if own and figure._spec.others and figure._own and figure._own.pages:
        return _on_every_page(figure, part, words)
    return _add(figure, part, words)


def _on_every_page(figure: Any, part: str, words: Mapping[str, Any]) -> Any:
    """Each page gets those of its own rows. A page without any stays as it is."""
    pictures = [replace(figure._spec, others=()), *figure._spec.others]
    if (panel := words.get("panel")) is not None and not any(
        panel == p.name for s in pictures for p in s.panels
    ):
        figure._checked_panel(f"{NAMES[part]}()", panel)
    key = f"{part}-{sum(len(p.marks) for s in pictures for p in s.panels)}"
    made, groups = [], tuple[str, ...]()
    for _ in range(2):  # again, if a page does not know a group of another one
        made = _each_page(figure, pictures, part, words, key)
        every = dict.fromkeys(g for one in made for g in one._spec.groups)
        if groups or all({*every} == {*one._spec.groups} for one in made):
            break
        groups = tuple(every)
        pictures = [replace(s, groups=groups) if s.parts else s for s in pictures]
    new = next((one for one in made if one._says != figure._says), None)
    parts = {k: v for one in made for k, v in one._spec.parts.items()}
    specs = [replace(one._spec, parts={**parts, **one._spec.parts}) for one in made]
    return figure._with(
        _spec=replace(specs[0], others=tuple(specs[1:])),
        _says=(new or figure)._says,
    )


def _each_page(
    figure: Any, pictures: Sequence[Spec], part: str, words: Mapping[str, Any], key: str
) -> list[Any]:
    out, lost, none = [], list[_NowhereError](), list[list[str]]()
    for spec, source in zip(pictures, figure._own.pages, strict=True):
        page = figure._with(_spec=spec, _own=source)
        out.append(page)
        if spec.data is None or words.get("panel") not in (
            None, *(p.name for p in spec.panels)
        ):  # fmt: skip
            continue
        with warnings.catch_warnings(record=True) as seen:
            warnings.simplefilter("always")
            try:
                out[-1] = _add(page, part, words, key)
            except _NowhereError as error:
                lost.append(error)
        none.append([str(one.message) for one in seen])
    if lost and len(lost) == len(none):
        raise lost[0]
    for text in dict.fromkeys(text for texts in none for text in texts):
        # That where= fits no row is news only if it fits none on all pages.
        if "where=" not in text or all(text in texts for texts in none):
            warn(text)
    return out


def _add(figure: Any, part: str, words: Mapping[str, Any], key: str = "") -> Any:
    """In one picture. ``key``: the name of the new marks, if it is given."""
    name = NAMES[part]
    spec: Spec = figure._spec
    _one_picture(name, spec)
    _upright(name, spec)
    source: Source = figure._own or Source(spec.data, None, None, None)
    panel, label = words.get("panel"), words.get("label")
    if panel is not None:
        figure._checked_panel(f"{name}()", panel)
    else:
        figure._one_panel(f"{name}()")
        if spec.own:
            figure._one_x_axis(f"{name}()")
        panel = spec.panels[0].name if spec.stacked else None
    given = words.get("data")
    if given is not None and not is_frame(given):
        raise InputError(f"{name}(): the first is a data frame, then y=, a variable.")
    table = Data(given, source.labels) if given is not None else source.data
    y, x, by = words["y"], words.get("x") or source.x, words.get("by")
    y = source.y if y is None else y
    if y is None:
        raise InputError(f"{name}(): name the variable with the values, y=.")
    listed = not isinstance(y, str)
    if listed:  # numbers without a name
        table, by = _of_lists(name, x, y), None
        x, y = "x", "y"
    if table is None:
        raise InputError(f"{name}(): give a data frame, or start with Figure(data).")
    beyond, where = 0, words.get("where")
    if listed:
        chosen, twice = table.where(where), np.zeros(table.count, bool)
        rooms = {p.name: np.ones(table.count, bool) for p in spec.panels}
    else:
        asked = [*where] if isinstance(where, Mapping) else []
        table, lacked, theirs = source.completed(table, (x, by, *asked), given is None)
        chosen = table.where(where)
        if given is None:  # a subject that is not in the figure has no value there
            chosen = chosen & theirs
        columns = [*dict.fromkeys((x, by, source.by, *source.groups))]
        if given is not None:  # numbers of whole groups have the names of the figure
            mine = source.groups if source.holds_subjects(table) else ()
            columns = [c for c in columns if c in (*lacked, *mine)]
        every, wanted = part == "points", chosen
        plain = table
        table, of, again = source.as_shown(table, columns, every)
        chosen = (wanted & theirs)[of]
        beyond = int(wanted.sum()) - len(np.unique(of[chosen]))
        panels = [p.name for p in spec.panels]
        rooms = source.rooms_of_shown(plain, table, of, again, panels)
        twice = np.logical_or.reduce([np.zeros(table.count, bool), *again.values()])
        table = source.joined(table)
        by = by or (source.by if _holds(table, source.by) else None)
    if not chosen.any() and table.count:
        warn(f"{name}(): where= fits no row of the figure, so it adds nothing.")
        return figure
    table, twice = table.keep(chosen), twice[chosen]
    rooms = {p: room[chosen] for p, room in rooms.items()}
    first = next(p for p in spec.panels if not spec.own or p.name == panel)
    axis = first.x
    only = axis.names == ("",)  # one box for all, so there is only one place
    if x is None and not only:
        raise InputError(f"{name}(): name the variable with the places, x=.")
    if x is not None:
        table.need(x, "x=")
    table.need(y, "y=")
    if not any(p.marks for p in spec.panels) and axis.kind == "number" and not (
        axis.high < axis.low
    ):  # fmt: skip
        axis = source.axis(axis, table, str(x))
        named = "" if listed else source.label(x)
        axis = replace(axis, label=axis.label or named)
    if not listed and x in source.groups and axis.kind == "number":
        # A dose that is the group too stays a number.
        xs = _numbers(plain, x, axis, "x=")[of[chosen]]
    else:
        xs = np.zeros(table.count) if only else _numbers(table, str(x), axis, "x=")
    ys = table.finite(y, "y=")
    low, high = (
        table.floats(words[w], f"{w}=") if words.get(w) else None
        for w in ("low", "high")
    )
    if (low is None) != (high is None):
        raise InputError(f"{name}(): low= and high= belong together.")
    found = source.names(table, by) if by else ()
    names = tuple(g for g in spec.groups if g in found)  # as in the figure
    names += tuple(g for g in found if g not in names)
    if by and spec.beside and (lost := [n for n in names if n not in spec.beside]):
        raise InputError(
            f"{name}(): {by} holds {lost[0]!r}, which is no group of this figure. The "
            f"groups are: {', '.join(spec.beside)}."
        )
    groups = tuple(dict.fromkeys([*spec.groups, *names]))
    if label and not names:
        names = (str(label),)
        groups = tuple(dict.fromkeys([*groups, *names]))
    taken = places_of({e.group: e.own for e in spec.entries if e.group})
    free = (i for i in count() if i not in taken.values())
    look = styles(groups, places={g: taken[g] if g in taken else next(free)
                                  for g in groups})  # fmt: skip
    codes, values = table.codes(by) if by else (np.zeros(len(ys), int), [""])
    texts = [text_of(v) for v in values] if by else [label or ""]
    alone = _not_placed(f"{name}()", source, table, rooms, panel)
    missed = Missed(PIECES[part], alone, True), Missed(PIECES[part], beyond)
    key = key or f"{part}-{sum(len(p.marks) for p in spec.panels)}"
    entries, rows, new = list(spec.entries), [dict(r) for r in spec.numbers], []
    shared = part == "points" and bool(label) and bool(by)
    """Have the points of all groups one symbol, and one name in the legend?"""
    look_words = {
        k: words.get(k)
        for k in (
            "color",
            "linewidth",
            "linestyle",
            "marker",
            "markersize",
            "hatch",
            "edgecolor",
            "alpha",
        )
        if words.get(k) is not None
    }
    said = {say.key: say.words for say in figure._says if say.key}
    if shared and not any(
        e.label == label and e.part == part and not e.group
        and said.get(e.key, {}) == look_words for e in entries
    ):  # fmt: skip
        dot = {"color": "#1A1A1A", "marker": "o"}
        entries.append(Entry(str(label), part, own=dot, key=key))
    crowd = max(len(names), 1)
    step = 1.0
    if part == "bars":
        apart = np.diff(np.unique(xs[np.isfinite(xs)]))
        step = float(apart.min()) if len(apart) else 1.0
    size = 0.8 * step / crowd
    ends = [ys, *((low, high) if low is not None and high is not None else ())]
    for p in spec.panels:
        if (spec.stacked or spec.own) and p.name != panel:
            new.append(p)
            continue
        marks = list(p.marks)
        for i, g in enumerate(names or ("",)):
            here = np.isfinite(xs) & rooms[p.name]
            if panel not in (None, p.name):
                here &= False
            if by:
                here &= codes == (texts.index(g) if g in texts else -2)
            if not here.any():
                continue
            order = np.flatnonzero(here)[np.argsort(xs[here], kind="stable")]
            a, b = xs[order], ys[order]
            style = look.get(g)
            color = style.line if style else "#1D4E9E"
            dash = style.linestyle if style else "solid"
            own = {"color": color}
            limits = None if low is None or high is None else (low[order], high[order])
            if part == "lines":
                if len(np.unique(a)) < len(a):
                    raise InputError(
                        f"{name}(): {g or 'the data'} has two rows at one place of "
                        f"{x}. Name the variable with the groups in by=, or panels= in "
                        "Figure()."
                    )
                marks.append(
                    Mark("lines", "line", a, b, group=g, key=key,
                         own={**own, "linestyle": dash, "linewidth": 1.6})
                )  # fmt: skip
                if limits:
                    marks.insert(
                        0, Mark("bands", "area", a, limits[0], y2=limits[1], group=g,
                                own=own, key=key)
                    )  # fmt: skip
                if words.get("marker"):
                    marks.append(
                        Mark(
                            "points",
                            "points",
                            a,
                            b,
                            group=g,
                            key=key,
                            own={**own, "marker": style.marker if style else "o"},
                        )
                    )
            else:
                # Intervals of several groups stand beside each other, not on one line.
                beside = (
                    6.0 * (i - (crowd - 1) / 2)
                    if limits and part == "points" and g not in spec.beside
                    else 0
                )
                beside = spec.aside.get(g, beside)
                aside = (i - (crowd - 1) / 2) * size if part == "bars" else 0.0
                if part == "bars":
                    fill = {"color": style.fill if style else "#CFE0F3",
                            "hatch": style.hatch if style else ""}  # fmt: skip
                    marks.append(
                        Mark("bars", "bars", a + aside - size / 2, np.zeros(len(a)),
                             a + aside + size / 2, b, group=g, own=fill, key=key)
                    )  # fmt: skip
                if limits:
                    own_i = own if part == "points" else {"color": "#1A1A1A"}
                    marks.append(
                        Mark("error_bars", "segments", a + aside, limits[0], a + aside,
                             limits[1], group=g, own=own_i, caps=5.0, key=key,
                             aside=beside, again=twice[order])
                    )  # fmt: skip
                if part == "points":
                    marks.append(
                        Mark("points", "points", a, b, group=g, key=key, aside=beside,
                             again=twice[order],
                             own={**own, "marker": style.marker
                                  if style and not shared else "o"})
                    )  # fmt: skip
            if g in spec.beside and part != "bars":  # at the box of its group
                far = spec.beside[g]
                marks = [
                    replace(m, x=m.x + far, about=m.x,
                            x2=None if m.x2 is None else m.x2 + far)
                    if m.key == key and m.group == g else m for m in marks
                ]  # fmt: skip
            for n, k in enumerate(order):
                row = {
                    "panel": p.name,
                    "group": g,
                    "x": axis.names[int(xs[k])] if axis.names else float(xs[k]),
                    "y": float(ys[k]),
                }
                if limits:
                    row |= {"low": float(limits[0][n]), "high": float(limits[1][n])}
                rows.append(row)
            before = next((n for n, e in enumerate(entries) if e.group == g), None)
            if style and before is not None:  # one name, with the line and its symbol
                e = entries[before]
                if part == "points" and e.part == "lines" and not (e.sign or shared):
                    more = {**e.own, "marker": style.marker}
                    entries[before] = replace(e, sign=part, sign_key=key, own=more)
            elif style:
                samples: dict[str, dict[str, Any]] = {
                    "lines": {
                        **own,
                        "linewidth": 1.6,
                        "linestyle": dash,
                        "marker": style.marker,
                    },
                    "points": {**own, "marker": style.marker},
                    "bars": {"color": style.fill, "hatch": style.hatch},
                }
                sign = "points" if part == "lines" and words.get("marker") else ""
                entries.append(
                    Entry(
                        g,
                        part,
                        g,
                        samples[part],
                        sign,
                        key=key,
                        sign_key=key,
                        said=not by,
                    )
                )
        # Points that stand beside each other take their line with them.
        moved = {m.group: m.aside for m in marks if m.key and m.aside}
        marks = [
            replace(m, aside=moved[m.group])
            if m.key and m.group in moved and m.shape in ("line", "points", "area")
            else m for m in marks
        ]  # fmt: skip
        wide = _grown(axis, xs)
        if part == "bars" and axis.kind != "names":
            wide = _grown(wide, xs - 0.5 * step, xs + 0.5 * step)
            if (
                axis.kind == "number"
                and not isinstance(axis.ticks, Mapping)  # names, as those of visits
                and (axis.ticks or not _has(spec, "bars"))
            ):
                at = sorted({*(axis.ticks or ()), *map(float, xs[np.isfinite(xs)])})
                wide = replace(wide, ticks=at if len(at) <= axis.most else None)
        there = rooms[p.name] & np.isfinite(xs)
        seen = there if p.marks else np.ones(len(xs), bool)
        tall = _grown(
            p.y if p.y.high != 1.0 or p.y.low != 0.0 or p.marks
            else replace(p.y, low=np.inf, high=-np.inf),
            *(v[seen] for v in ends), *([np.zeros(1)] if part == "bars" else []),
        )  # fmt: skip
        shown = tall.label or ("" if listed or spec.own else source.label(y))
        tall = replace(tall, flat=tall.flat or part == "bars", label=shown)
        new.append(replace(p, marks=tuple(marks), x=wide, y=tall))
    parts = {part: True, **spec.parts}  # a part that was hidden stays so
    if low is not None:
        parts.setdefault("bands" if part == "lines" else "error_bars", True)
    if words.get("marker") and part == "lines":
        parts.setdefault("points", True)
    out = figure._with(
        _spec=replace(
            spec, parts=parts, panels=tuple(new), groups=groups,
            entries=tuple(entries), numbers=tuple(rows), data=spec.data or table,
            dates=frozenset({"x"}) if axis.kind == "date" else frozenset(),
            legend_title=spec.legend_title or source.title(by),
            **_with_missed(spec, missed),
        ),
        _own=source,
    )  # fmt: skip
    if part == "lines" and isinstance(look_words.get("marker"), bool):
        del look_words["marker"]  # none, or each group has its own
    if part == "lines" and "marker" in look_words:
        dots = {k: v for k, v in look_words.items() if k in ("marker", "color")}
        dots |= {k: look_words.pop(k) for k in ("markersize",) if k in look_words}
        out = out._say("points", dots, key=key)
        del look_words["marker"]
    if look_words:
        out = out._say(part, look_words, key=key)
        if part == "lines" and "color" in look_words and low is not None:
            out = out._say("bands", {"color": look_words["color"]}, key=key)
    return out


def _holding(table: Data, column: str) -> str:
    texts = [text_of(v) for v in table.codes(column)[1][:5]]
    return f"{column} holds {', '.join(texts)}." if texts else f"{column} is empty."


def _not_placed(
    where: str, source: Source, table: Data, rooms: Mapping[str, Mask],
    panel: str | None,
) -> int:  # fmt: skip
    """How many rows belong to no panel. If all do, it is a mistake."""
    some = rooms if panel is None else {panel: rooms[panel]}
    placed = np.any([*some.values()], axis=0)
    if not table.count or placed.all():
        return 0
    if not placed.any():
        split = source.splits(table)
        which = "a panel" if panel is None else f"the panel {panel!r}"
        raise _NowhereError(
            f"{where}: no row belongs to {which}. "
            f"{' '.join(_holding(table, c) for c in split)} The panels are: "
            f"{', '.join(rooms)}. For rows that belong to every panel, leave out the "
            f"variable {' and the variable '.join(split)}."
        )
    return int((~placed).sum()) if panel is None else 0


def _with_missed(spec: Spec, lost: Sequence[Missed]) -> dict[str, Any]:
    """The notes of the figure. Of each kind one note, with the sum of all steps."""
    known = {(one.piece, one.of_panel): one for one in spec.missed}
    notes = [*spec.notes]
    for one in lost:
        if not one.count:
            continue
        kind = one.piece, one.of_panel
        if (old := known.get(kind)) is not None:
            notes = [note for note in notes if note != str(old)]
            one = replace(one, count=one.count + old.count)
        known[kind] = one
        notes.append(str(one))
    return {"notes": tuple(notes), "missed": tuple(known.values())}


PIECES = {"lines": "value", "points": "point", "bars": "bar"}


def _has(spec: Spec, part: str) -> bool:
    return any(m.part == part for p in spec.panels for m in p.marks)


def _upright(name: str, spec: Spec) -> None:
    if spec.horizontal or (
        spec.panels and all(p.y.kind == "names" for p in spec.panels)
    ):
        raise InputError(
            f"{name}(): this needs the groups or names on the x axis. Write "
            "horizontal=False."
        )


def _one_picture(name: str, spec: Spec) -> None:
    if spec.page and spec.others:
        raise InputError(
            f"{name}(): with pages= it takes no data of its own. Add a part of the "
            'values of the figure, .add_points(where={"variable": "value"}), or make '
            f"each page alone with where= in place of pages=."
        )
    if spec.others:
        raise InputError(
            f"{name}(): this figure has {1 + len(spec.others)} pictures. Draw one of "
            "them alone, for example one subject, then add to it."
        )


def _of_lists(name: str, x: Any, y: Any) -> Data:
    x, y = [*x] if x is not None else [], [*y]
    if len(x) != len(y):
        raise InputError(
            f"{name}(): x= has {len(x)} values and y= has {len(y)}. Each y needs its x."
        )
    have: Any = "pandas" if find_spec("pandas") else "polars"
    return Data(nw.from_dict({"x": x, "y": y}, backend=have).to_native(), None)


def _holds(table: Data | None, name: str | None) -> bool:
    return table is not None and name is not None and name in table.names


def add_table(
    figure: Any, data: Any, text: str, x: str | None, by: str | None, label: str | None
) -> Any:
    spec: Spec = figure._spec
    _one_picture("add_table", spec)
    _upright("add_table", spec)
    source: Source = figure._own or Source(spec.data, None, None, None)
    table = Data(data, source.labels) if data is not None else source.data
    if table is None:
        raise InputError("add_table(): give a data frame with the numbers.")
    x = x or source.x
    if x is None:
        raise InputError("add_table(): name the variable with the places, x=.")
    table.need(text, "text=")
    by = by or (source.by if _holds(table, source.by) else None)
    names = source.names(table, by) if by else ("",)
    axis = spec.panels[0].x
    xs = _numbers(table, x, axis, "x=")
    groups = [""] * table.count
    if by:
        groups = [text_of(v) if v is not None else "" for v in table.values(by)]
    places = sorted({float(v) for v in xs if v == v})
    split = bool(source.splits(table))
    every = [p.name for p in spec.panels] if split else [""]
    rooms = source.rooms(table, every)
    alone = _not_placed("add_table()", source, table, rooms, None)
    missed = [Missed(PIECES["lines"], alone, True)]
    cells: dict[tuple[str, str, float], str] = {}
    names_of_x = [text_of(v) for v in table.values(x)]
    shown = table.values(text)
    for p, i in [(room, n) for room in every for n in np.flatnonzero(rooms[room])]:
        g, v, t = groups[i], xs[i], shown[i]
        if v != v:
            continue
        if (cell := (p, g, round(float(v), 9))) in cells:
            who = " in ".join(filter(None, [g, p]))
            what = "Which rows belong to which group? Name that variable with by=."
            raise InputError(
                f"add_table(): the data have two rows for {x} {names_of_x[i]}"
                + (f" and {who}. Keep one of them." if who else f". {what}")
            )
        cells[cell] = "" if t is None else text_of(t)
    word = label or source.label(text)
    old = spec.below or Below({}, lambda *_: [], ())

    def count(kind: str, panel: str, group: str, at: Sequence[float]) -> list[str]:
        if kind != word:
            return old.count(kind, panel, group, at)
        panel = panel if split else ""
        return [cells.get((panel, group, round(float(v), 9)), "") for v in at]

    there = [g for g in old.groups if g in names]
    rows = tuple(dict.fromkeys([*there, *names]))  # the other kinds keep their rows
    below = replace(
        old, heads={**old.heads, word: word}, count=count,
        groups=old.groups if spec.below else rows,
        shown=(*(w for w in old.shown if w != word), word),
        at=() if axis.kind == "names" or spec.below else tuple(places),
        single=frozenset({*old.single} - {word} | ({*()} if by else {word})),
        only={**old.only, word: rows} if by else old.only,
        needs={k: v for k, v in old.needs.items() if k != word},
        notes={k: v for k, v in old.notes.items() if k != word},
    )  # fmt: skip
    panels = tuple(
        replace(p, x=replace(p.x, ticks=p.x.ticks or places))
        if p.x.kind == "number" else p for p in spec.panels
    )  # fmt: skip
    new = replace(
        spec, panels=panels, below=below, parts={**spec.parts, "axis_table": True},
        **_with_missed(spec, missed),
    )  # fmt: skip
    out = figure._with(_spec=new, _own=source)
    # The rows that the user chose before stay, and these are added to them.
    said = figure._looks().words("axis_table").get("rows")
    return out._say("axis_table", {"rows": {**said, word: word}}) if said else out
