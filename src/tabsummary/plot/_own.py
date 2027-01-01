"""Figures from the user's own numbers: ``Figure(data, x="week").add_line(...)``."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from importlib.util import find_spec
from itertools import count
from typing import Any

import numpy as np

from .._data import Data, Floats, is_frame, text_of
from .._errors import InputError
from .._groups import natural
from . import _dates
from ._colors import places_of, styles
from ._parts import parts_of
from ._spec import Axis, Below, Entry, Mark, Panel, Spec


@dataclass(frozen=True)
class Source:
    """Where the numbers come from, if an ``add_...`` names no others."""

    data: Data | None
    x: str | None
    by: str | None
    panels: str | None
    levels: Mapping[str, Sequence[str]] = field(default_factory=dict)
    labels: Mapping[str, str] = field(default_factory=dict)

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
        """Of the legend: a label. The name of a column alone is none."""
        label = self.label(by)
        return "" if label == by else label

    def label(self, name: str | None) -> str:
        if name is None:
            return ""
        own = self.data.labels if self.data is not None else {}
        return self.labels.get(name) or own.get(name) or name

    def names(self, data: Data | None, column: str | None) -> tuple[str, ...]:
        """The values of a column: as in ``levels=``, or in their natural order."""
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


DATA = ("lines", "points", "bars", "bands", "intervals", "axis_table")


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


def add(figure: Any, part: str, words: Mapping[str, Any]) -> Any:
    """Lines, points or bars through the user's numbers."""
    name = {"lines": "add_line", "points": "add_points", "bars": "add_bars"}[part]
    spec: Spec = figure._spec
    _one_picture(name, spec)
    _upright(name, spec)
    source: Source = figure._own or Source(spec.data, None, None, None)
    panel, label = words.get("panel"), words.get("label")
    if panel is not None:
        figure._checked_panel(f"{name}()", panel)
    else:
        figure._one_panel(f"{name}()")
        panel = spec.panels[0].name if spec.stacked else None
    given = words.get("data")
    if given is not None and not is_frame(given):
        raise InputError(f"{name}(): the first is a data frame, then y=, a column.")
    table = Data(given, source.labels) if given is not None else source.data
    y, x = words["y"], words.get("x") or source.x
    listed = not isinstance(y, str)
    if listed:  # numbers without a name
        table, by = _of_lists(name, x, y), None
        x, y = "x", "y"
    else:
        by = words.get("by") or (source.by if _holds(table, source.by) else None)
    if table is None:
        raise InputError(f"{name}(): give a data frame, or start with Figure(data).")
    first = spec.panels[0]
    axis = first.x
    only = axis.names == ("",)  # one box for all, so there is only one place
    if x is None and not only:
        raise InputError(f"{name}(): name the column with the places, x=.")
    if x is not None:
        table.need(x, "x=")
    table.need(y, "y=")
    if not any(p.marks for p in spec.panels) and axis.kind == "number" and not (
        axis.high < axis.low
    ):  # fmt: skip
        axis = source.axis(axis, table, str(x))
        named = "" if listed else source.label(x)
        axis = replace(axis, label=axis.label or named)
    xs = np.zeros(table.count) if only else _numbers(table, str(x), axis, "x=")
    ys = table.finite(y, "y=")
    low, high = (
        table.floats(words[w], f"{w}=") if words.get(w) else None
        for w in ("low", "high")
    )
    if (low is None) != (high is None):
        raise InputError(f"{name}(): low= and high= belong together.")
    names = source.names(table, by) if by else ()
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
    split = source.panels if _holds(table, source.panels) else None
    where, heads = table.codes(split) if split else (np.zeros(len(ys), int), [""])
    heads = [text_of(v) for v in heads]
    key = f"{part}-{sum(len(p.marks) for p in spec.panels)}"
    entries, rows, new = list(spec.entries), [dict(r) for r in spec.numbers], []
    shared = part == "points" and bool(label) and bool(by)
    """Have the points of all groups one symbol, and one name in the legend?"""
    if shared:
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
        if spec.stacked and p.name != panel:
            new.append(p)
            continue
        marks = list(p.marks)
        for i, g in enumerate(names or ("",)):
            here = np.isfinite(xs)
            if split:
                here &= where == (heads.index(p.name) if p.name in heads else -2)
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
                        f"{x}. Name the column with the groups in by=, or panels= in "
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
                        Mark("intervals", "segments", a + aside, limits[0], a + aside,
                             limits[1], group=g, own=own_i, caps=5.0, key=key,
                             aside=beside)
                    )  # fmt: skip
                if part == "points":
                    marks.append(
                        Mark("points", "points", a, b, group=g, key=key, aside=beside,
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
            if axis.kind == "number" and (axis.ticks or not _has(spec, "bars")):
                at = sorted({*(axis.ticks or ()), *map(float, xs[np.isfinite(xs)])})
                wide = replace(wide, ticks=at if len(at) <= axis.most else None)
        tall = _grown(
            p.y if p.y.high != 1.0 or p.y.low != 0.0 or p.marks
            else replace(p.y, low=np.inf, high=-np.inf),
            *ends, *([np.zeros(1)] if part == "bars" else []),
        )  # fmt: skip
        shown = tall.label or (source.label(y) if isinstance(words["y"], str) else "")
        tall = replace(tall, flat=tall.flat or part == "bars", label=shown)
        new.append(replace(p, marks=tuple(marks), x=wide, y=tall))
    parts = {part: True, **spec.parts}  # a part that was hidden stays so
    if low is not None:
        parts.setdefault("bands" if part == "lines" else "intervals", True)
    if words.get("marker") and part == "lines":
        parts.setdefault("points", True)
    out = figure._with(
        _spec=replace(
            spec, parts=parts, panels=tuple(new), groups=groups,
            entries=tuple(entries), numbers=tuple(rows), data=spec.data or table,
            dates=frozenset({"x"}) if axis.kind == "date" else frozenset(),
            legend_title=spec.legend_title or source.title(by),
        ),
        _own=source,
    )  # fmt: skip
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
    if spec.others:
        raise InputError(
            f"{name}(): this figure has {1 + len(spec.others)} pictures. Draw one of "
            "them alone, for example one subject, then add to it."
        )


def _of_lists(name: str, x: Any, y: Any) -> Data:
    import narwhals.stable.v2 as nw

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
        raise InputError("add_table(): name the column with the places, x=.")
    table.need(text, "text=")
    by = by or (source.by if _holds(table, source.by) else None)
    names = source.names(table, by) if by else ("",)
    axis = spec.panels[0].x
    xs = _numbers(table, x, axis, "x=")
    groups = [""] * table.count
    if by:
        groups = [text_of(v) if v is not None else "" for v in table.values(by)]
    places = sorted({float(v) for v in xs if v == v})
    split = source.panels if _holds(table, source.panels) else None
    where = [text_of(v) for v in table.values(split)] if split else [""] * table.count
    cells: dict[tuple[str, str, float], str] = {}
    names_of_x = [text_of(v) for v in table.values(x)]
    for i, (p, g, v, t) in enumerate(
        zip(where, groups, xs, table.values(text), strict=True)
    ):
        if v != v:
            continue
        if (cell := (p, g, round(float(v), 9))) in cells:
            who = " in ".join(filter(None, [g, p]))
            what = "Which rows belong to which group? Name that column with by=."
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

    order = tuple(
        dict.fromkeys([*old.groups, *(names if by or not spec.below else ())])
    )
    below = replace(
        old, heads={**old.heads, word: word}, count=count, groups=order,
        shown=(*(w for w in old.shown if w != word), word),
        at=() if axis.kind == "names" or spec.below else tuple(places),
        single=frozenset({*old.single} - {word} | ({*()} if by else {word})),
        only={**old.only, word: names} if by else old.only,
        needs={k: v for k, v in old.needs.items() if k != word},
        notes={k: v for k, v in old.notes.items() if k != word},
    )  # fmt: skip
    panels = tuple(
        replace(p, x=replace(p.x, ticks=p.x.ticks or places))
        if p.x.kind == "number" else p for p in spec.panels
    )  # fmt: skip
    new = replace(
        spec, panels=panels, below=below, parts={**spec.parts, "axis_table": True}
    )
    out = figure._with(_spec=new, _own=source)
    # The rows that the user chose before stay, and these are added to them.
    said = figure._looks().words("axis_table").get("rows")
    return out._say("axis_table", {"rows": {**said, word: word}}) if said else out
