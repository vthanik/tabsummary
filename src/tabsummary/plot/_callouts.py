"""The names around a figure: each in a box, with a line and a dot to its part."""

from __future__ import annotations

import html
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from .._data import Floats
from ._layout import Page, Plot, Text, path_of
from ._measure import plain
from ._paint import part_name
from ._parts import PARTS
from ._spec import Mark

HIGH, GAP, FAR = 17.0, 5.0, 16.0
"""Of a box in points: how high, the gap to the next, the way to the figure."""
SIDES = ("left", "right", "top", "bottom")
Rect = tuple[float, float, float, float]


@dataclass(frozen=True)
class Name:
    """What is written, and all the places where its dot may stand."""

    key: str
    text: str
    places: Floats
    against: Floats
    """For each place, how near something else is."""
    area: bool = False

    @property
    def wide(self) -> float:
        return len(self.text) * 5.42 + 12


def with_callouts(
    svg: str, page: Page, names: Sequence[tuple[str, str]],
    areas: Mapping[str, Sequence[Rect]], group: str,
) -> str:  # fmt: skip
    """The drawing with room around it, and there the names."""
    known = [
        Name(key, text, *_places(page, key, areas, group), key in areas)
        for key, text in names
    ]
    known = [name for name in known if len(name.places)]
    if not known:
        return svg
    rows = _arranged(page, known)
    boxes = [r[1] for r in rows]
    a = min(0.0, *(b[0] for b in boxes)) - 2
    b = min(0.0, *(b[1] for b in boxes)) - 2
    c = max(page.width, *(b[0] + b[2] for b in boxes)) + 2
    d = max(page.height, *(b[1] + b[3] for b in boxes)) + 2
    out = [
        f'<rect class="ts-page" width="{page.width:g}" height="{page.height:g}"/>',
        *(_drawn(*row) for row in rows),
    ]
    size = f'width="{c - a:.1f}pt" height="{d - b:.1f}pt"'
    svg = re.sub(r'\bwidth="[^"]*pt" height="[^"]*pt"', size, svg, count=1)
    view = f'viewBox="{a:.1f} {b:.1f} {c - a:.1f} {d - b:.1f}"'
    svg = re.sub(r'\bviewBox="[^"]*"', view, svg, count=1)
    end = svg.rindex("</svg>")
    return f'{svg[:end]}<g class="ts-names">{"".join(out)}</g>{svg[end:]}'


def _drawn(name: Name, box: Rect, start: tuple[float, float], dot: Floats) -> str:
    x, y, w, h = box
    kind = " ts-place" if name.area else ""
    return (
        f'<g class="ts-name{kind}" data-key="{name.key}">'
        f'<path d="M{start[0]:.1f} {start[1]:.1f}L{dot[0]:.1f} {dot[1]:.1f}"/>'
        f'<circle cx="{dot[0]:.1f}" cy="{dot[1]:.1f}" r="2.6"/>'
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2"/>'
        f'<text x="{x + w / 2:.1f}" y="{y + h / 2 + 3.1:.1f}">'
        f"{html.escape(name.text)}</text></g>"
    )


# ---- where a dot may stand. All in points from the upper left of the page.


@dataclass(frozen=True, eq=False)
class _Thing:
    """Something that is seen: its corners, its way, or the middle of its symbols."""

    part: str
    kind: str
    """``"text"``, ``"fill"``, ``"line"``, ``"symbol"`` or ``"key"``."""
    at: Floats
    group: str = ""
    axis: str = ""


def _things(page: Page) -> list[_Thing]:
    out = [_Thing(t.part, "text", t.corners, _name_of(t), t.axis) for t in page.texts]
    for box in page.boxes:
        out.append(_Thing(box.part, "fill", _corners_of(box.x, box.y, box.w, box.h)))
    for s in page.strokes:
        t = np.linspace(0, 1, 60)
        way = np.column_stack([s.x + t * (s.x2 - s.x), s.y + t * (s.y2 - s.y)])
        out.append(_Thing(s.part, "line", way, axis=s.axis))
    for key in page.keys:
        # A symbol alone stands in the middle of the room for a sample.
        part = 0.35 if PARTS[key.entry.part].kind == "point" else 0.0
        x = np.linspace(key.x + part * key.size, key.x + (1 - part) * key.size, 6)
        at = np.column_stack([x, np.full(6, key.y)])
        out.append(_Thing(key.part, "key", at, key.entry.group))
    for mark in page.marks:
        at, ends = np.column_stack([mark.x, mark.y]), np.zeros((0, 2))
        kind = {"polygon": "fill", "points": "symbol"}.get(mark.shape, "line")
        if kind == "line":
            ends = at[1:]
        if len(ends):  # not where it begins and ends, there stands a box
            at = np.concatenate(
                [
                    at[: len(ends)] + t * (ends - at[: len(ends)])
                    for t in np.linspace(0.3, 0.7, 9)
                ]
            )
        out.append(_Thing(part_name(mark), kind, at, mark.group))
    for plot in page.plots:
        low = np.array([plot.left, plot.bottom])
        high = low + np.array([plot.wide, plot.high])
        for mark in plot.marks:
            if not len(mark.x) or mark.shape == "text":
                continue
            kind = {"points": "symbol", "area": "fill", "bars": "fill",
                    "polygon": "fill"}.get(mark.shape, "line")  # fmt: skip
            for at in _ways(plot, mark):
                if kind == "fill":  # it ends where the plot ends
                    at = np.clip(at, low, high)
                else:
                    at = at[((at >= low - 1) & (at <= high + 1)).all(axis=1)]
                if len(at):
                    out.append(_Thing(part_name(mark), kind, at, mark.group))
    return [
        replace(t, at=np.abs([0, page.height] - t.at)) for t in out
        if np.isfinite(t.at).all()
    ]  # fmt: skip


def _ways(plot: Plot, mark: Mark) -> Iterable[Floats]:
    x2 = mark.x if mark.x2 is None else mark.x2
    y2 = mark.y if mark.y2 is None else mark.y2
    if mark.shape == "area":
        x, y, end = mark.x, mark.y, y2
        if mark.steps:
            x = np.repeat(x, 2)[1:]
            y, end = np.repeat(y, 2)[:-1], np.repeat(end, 2)[:-1]
        good = np.isfinite(x + y + end)
        x, y, end = x[good], y[good], end[good]
        yield _on(plot, np.append(x, x[::-1]), np.append(y, end[::-1]))
    elif mark.shape == "bars":
        for a, b, c, d in zip(mark.x, mark.y, x2, y2, strict=True):
            yield _on(plot, np.array([a, c, c, a]), np.array([b, b, d, d]))
    elif mark.shape == "polygon":
        yield _on(plot, mark.x, mark.y)
    else:
        at = path_of(plot, mark)
        at = at[np.isfinite(at).all(axis=1)]
        yield at


def _on(plot: Plot, x: Floats, y: Floats) -> Floats:
    """On the page. What goes on without an end stops at the edge of the plot."""
    a, b = plot.at(np.nan_to_num(x, posinf=np.nan, neginf=np.nan), y)
    right = plot.left + plot.wide
    a = np.where(np.isposinf(x), right, np.where(np.isneginf(x), plot.left, a))
    top = plot.bottom + plot.high
    b = np.where(np.isposinf(y), top, np.where(np.isneginf(y), plot.bottom, b))
    return np.column_stack([a, b])


def _name_of(text: Text) -> str:
    return plain(text.line) if text.part in ("legend", "tick_labels") else ""


def _corners_of(x: float, y: float, w: float, h: float) -> Floats:
    return np.array([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])


def _long(things: Sequence[_Thing]) -> list[_Thing]:
    """The lines of the axes without the ticks: beside a tick stands its number."""
    lines = [t for t in things if t.part == "axis_lines"]
    long = [t for t in lines if np.ptp(t.at, axis=0).max() > 12]
    return long or lines


def _own(things: Sequence[_Thing], key: str, group: str) -> list[_Thing]:
    """What a name means. Where something is drawn, that and not its text."""
    if key.endswith("_axis"):
        mine = [t for t in things if t.axis == key.removesuffix("_axis")]
        # An axis without a line: its texts.
        return [t for t in _long(things) if t in mine] or mine
    if key == "axis_lines":
        return _long(things)
    if key == "group":
        mine = [t for t in things if t.group == group and group]
        for kind in ("text", "symbol"):
            if any(t.kind == kind for t in mine):
                return [t for t in mine if t.kind == kind]
        return mine
    mine = [t for t in things if t.part == key]
    return [t for t in mine if t.kind != "text"] or mine


def _places(
    page: Page, key: str, areas: Mapping[str, Sequence[Rect]], group: str
) -> tuple[Floats, Floats]:
    """The places for a dot, and how much is against each."""
    things = _things(page)
    if key in areas:
        at, others = _free(key, areas), things
    else:
        mine = _own(things, key, group)
        others = [t for t in things if t not in mine and t.part != key]
        if key == "legend":  # its names, which a dot must not cover
            others += [t for t in things if t.part == key and t.kind == "text"]
        at = np.concatenate([np.zeros((0, 2)), *(_dots(key, t) for t in mine)])
    size = np.array([page.width, page.height])
    at = at[((at >= -1) & (at <= size + 1)).all(axis=1)]
    if len(at) > 300:
        at = at[np.linspace(0, len(at) - 1, 300).astype(int)]
    against = np.zeros(len(at))
    if key == "graph_area":  # its edge is drawn, so it says most
        edge = np.minimum(at, size - at).min(axis=1)
        against += np.where(edge < 1, 0, 25)
    for t in others:
        near = _distance(at, t) - (3 if t.kind in ("symbol", "key") else 0)
        if key not in areas and t.kind == "fill":
            continue  # it lies behind
        # Near 4 it is as near as the part that is meant: then the dot says nothing.
        light = 0.4 if t.part in ("grid", "minor_grid") else 1.0
        against += light * np.select([near < 2.6, near < 4.5, near < 6], [300, 250, 50])
    return at, against


def _dots(key: str, thing: _Thing) -> Floats:
    at = thing.at
    if thing.kind == "text":
        return _around(at, 3.0)
    if thing.kind == "fill":
        return _inside(at)
    if thing.kind == "key":
        return at[:1] - np.array([4.0, 0.0])  # on its right stands the name
    if thing.kind == "symbol":  # beside it, never on it
        steps = [(-6, 0), (6, 0), (0, 7), (0, -7)]
        return np.concatenate([at + np.array(step) for step in steps])
    if thing.part == "axis_lines":
        if np.ptp(at, axis=0).max() <= 12:  # a tick: where it meets the plot
            return at[:1]
        # An axis is shown at its end, its line and ticks in the middle.
        part = at[int(len(at) * 0.2) : int(len(at) * 0.8)]
        if key != "axis_lines":
            part = np.concatenate([at[:4], at[-4:]])
        return part
    return at


def _inside(corners: Floats, step: float = 5.0) -> Floats:
    """Places in a shape. In a small one its middle."""
    low, high = corners.min(axis=0), corners.max(axis=0)
    xs, ys = (
        np.arange(a + 3, b - 2.9, max(step, (b - a) / 40)) if b - a > 7
        else np.array([(a + b) / 2])
        for a, b in zip(low, high, strict=True)
    )  # fmt: skip
    at = np.stack(np.meshgrid(xs, ys), axis=-1).reshape(-1, 2)
    return np.asarray(at[_holds(corners, at)], float)


def _holds(corners: Floats, at: Floats) -> Any:
    """Which of the places lie in this shape: a ray crosses its edge an odd time."""
    a, b = corners, np.roll(corners, -1, axis=0)
    x, y = at[:, 0, None], at[:, 1, None]
    over = (a[:, 1] > y) != (b[:, 1] > y)
    with np.errstate(all="ignore"):
        cut = a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
    return (over & (x < cut)).sum(axis=1) % 2 == 1


def _distance(at: Floats, thing: _Thing) -> Floats:
    if thing.kind in ("text", "fill"):
        low, high = thing.at.min(axis=0), thing.at.max(axis=0)
        off = np.maximum(0, np.maximum(low - at, at - high))
        return np.asarray(np.hypot(*off.T), float)
    if not len(at):
        return np.zeros(0)
    return np.asarray(np.hypot(*np.moveaxis(at[:, None] - thing.at, -1, 0)).min(axis=1))


WITHIN = {
    "graph_area": ("layout_area",), "layout_area": ("cell", "plot_area", "gutter"),
    "cell": ("plot_area",), "plot_area": ("data_area",),
}  # fmt: skip


def _free(key: str, areas: Mapping[str, Sequence[Rect]]) -> Floats:
    """In an area, and in none of the areas that lie in it."""
    boxes = [_corners_of(*box) for box in areas[key]]
    if key == "graph_area":
        boxes_at = [_around(boxes[0], 0), _inside(boxes[0])]
    else:
        boxes_at = [_inside(box) for box in boxes]
    at = np.concatenate(boxes_at)
    for name in WITHIN.get(key, ()):
        for inner in areas.get(name, ()):
            grown = _corners_of(inner[0] - 2, inner[1] - 2, inner[2] + 4, inner[3] + 4)
            if key != "graph_area" or name != "layout_area":
                at = at[~_holds(grown, at)]
    # Another area can fill it. Then its edge says where it is.
    return at if len(at) else np.concatenate([_around(box, 0) for box in boxes])


def _around(corners: Floats, away: float) -> Floats:
    """In the middle of each side of a box or near it, at a corner it says little."""
    (a, b), (c, d) = corners.min(axis=0) - away, corners.max(axis=0) + away
    t = np.array([0.5, 0.35, 0.65])  # of two that are equal the first is taken
    xs, ys = a + t * (c - a), b + t * (d - b)
    full = np.full(len(t), 1.0)
    sides = [(xs, full * b), (xs, full * d), (full * a, ys), (full * c, ys)]
    return np.concatenate([np.column_stack(s) for s in sides])


# ---- which side, and which of the places


Row = tuple[Name, Rect, tuple[float, float], Floats]
Choice = tuple[int, Floats, float, float]
"""The side, the place of the dot, what it costs, and how near something else is."""


def _arranged(page: Page, names: Sequence[Name]) -> list[Row]:
    """Short lines that cross neither each other nor a text.

    Each name in turn takes the best of its places while the others stay, until none
    moves. That is not always the best of all, but near it.
    """
    size = np.array([page.width, page.height])
    texts = np.array(
        [[*c.min(axis=0), *c.max(axis=0)] for c in _corners(page)] or [[-9.0] * 4]
    )
    choices: list[list[Choice]] = []
    for name in names:
        some = []
        for side in range(4):
            far = _far(side, name.places, size)
            across = name.places.copy()
            across[:, side // 2] = (0, size[0], 0, size[1])[side]
            price = far + name.against + 130 * _hits(name.places, across, texts)
            best = np.argsort(price, kind="stable")
            kept: list[int] = []
            for i in best:  # places that differ, not five in a row
                if all(np.abs(name.places[i] - name.places[k]).max() > 9 for k in kept):
                    kept.append(int(i))
                if len(kept) == 6:
                    break
            some += [
                (side, name.places[i], float(price[i]), float(name.against[i]))
                for i in kept
            ]
        choices.append(sorted(some, key=lambda c: c[2]))
    now = [c[0] for c in choices]
    least = _cost(names, now, size, texts)
    for _ in range(6):
        before = least
        for i, some in enumerate(choices):
            for one in some[:14]:
                new = [*now[:i], one, *now[i + 1 :]]
                cost = _cost(names, new, size, texts)
                if cost < least - 1e-6:
                    now, least = new, cost
        if least == before:
            break
    boxes, starts = _boxes(names, now, size)
    return [
        (n, (b[0], b[1], b[2], b[3]), (float(s[0]), float(s[1])), c[1])
        for n, b, s, c in zip(names, boxes, starts, now, strict=True)
    ]


def _corners(page: Page) -> list[Floats]:
    return [np.abs(np.array([0, page.height]) - t.corners) for t in page.texts]


def _far(side: int, at: Floats, size: Floats) -> Floats:
    way = at[:, side // 2]
    return np.asarray(size[side // 2] - way if side % 2 else way, float)


def _boxes(
    names: Sequence[Name],
    chosen: Sequence[Choice],
    size: Floats,
) -> tuple[Floats, Floats]:
    """Beside its dot as far as the neighbors leave room."""
    boxes, starts = np.zeros((len(names), 4)), np.zeros((len(names), 2))
    for side in range(4):
        mine = [i for i, c in enumerate(chosen) if c[0] == side]
        if not mine:
            continue
        level = side < 2
        want = np.array([chosen[i][1][1 if level else 0] for i in mine])
        long = np.array([HIGH if level else names[i].wide for i in mine]) + GAP
        at = _spread(want, long)
        for i, middle in zip(mine, at, strict=True):
            w = names[i].wide
            if level:
                x = -FAR - w if side == 0 else size[0] + FAR
                boxes[i] = x, middle - HIGH / 2, w, HIGH
                starts[i] = (x + w if side == 0 else x), middle
            else:
                y = -FAR - HIGH if side == 2 else size[1] + FAR
                boxes[i] = middle - w / 2, y, w, HIGH
                starts[i] = middle, (y + HIGH if side == 2 else y)
    return boxes, starts


def _spread(want: Floats, long: Floats) -> Floats:
    """The middles of boxes in a row, none over another, each near where it wants."""
    order = np.argsort(want, kind="stable")
    groups: list[tuple[float, float, list[int]]] = []  # its start, its length, who
    for i in order:
        start, size, who = float(want[i] - long[i] / 2), float(long[i]), [int(i)]
        while groups and groups[-1][0] + groups[-1][1] > start:
            first, more, others = groups.pop()
            both = len(others) + len(who)
            # The second lies behind the first: its wish counts from there.
            start = (first * len(others) + (start - more) * len(who)) / both
            size, who = size + more, others + who
        groups.append((start, size, who))
    out = np.zeros(len(want))
    for start, _, who in groups:
        for i in who:
            out[i] = start + long[i] / 2
            start += long[i]
    return out


def _cost(
    names: Sequence[Name], chosen: Sequence[Choice], size: Floats,
    texts: Floats,
) -> float:  # fmt: skip
    boxes, a = _boxes(names, chosen, size)
    b = np.array([c[1] for c in chosen])
    way = b - a
    slant = np.where([c[0] < 2 for c in chosen], np.abs(way[:, 1]), np.abs(way[:, 0]))
    cost = float(np.hypot(*way.T).sum() + 0.8 * slant.sum())
    cost += 130 * float(_hits(b, a, texts).sum()) + sum(c[3] for c in chosen)
    # Two lines that cross, and two dots on one spot.
    d1 = way[:, None], way[None]
    gap = a[None] - a[:, None]
    turn = d1[0][..., 0] * d1[1][..., 1] - d1[0][..., 1] * d1[1][..., 0]
    turn = np.where(np.abs(turn) < 1e-9, np.nan, turn)
    with np.errstate(invalid="ignore"):
        t = (gap[..., 0] * d1[1][..., 1] - gap[..., 1] * d1[1][..., 0]) / turn
        u = (gap[..., 0] * d1[0][..., 1] - gap[..., 1] * d1[0][..., 0]) / turn
        cross = (t > 0) & (t < 1) & (u > 0) & (u < 1)
    near = np.hypot(*np.moveaxis(b[None] - b[:, None], -1, 0)) < 12
    cost += 100 * float(cross.sum()) / 2 + 60 * float(near.sum() - len(b)) / 2
    # A line over the dot of another name belongs to both.
    t = np.clip(((b[None] - a[:, None]) * way[:, None]).sum(axis=2)
                / (way**2).sum(axis=1)[:, None], 0, 1)  # fmt: skip
    off = a[:, None] + t[..., None] * way[:, None] - b[None]
    cost += 60 * float((np.hypot(off[..., 0], off[..., 1]) < 5).sum() - len(b))
    # A name far beyond the corner of the figure needs room that a page does not have.
    out = np.maximum(0, -boxes[:, 0] - 150) + np.maximum(
        0, boxes[:, 0] + boxes[:, 2] - size[0] - 150
    )
    return cost + 4 * float(out.sum())


def _hits(dots: Floats, starts: Floats, boxes: Floats) -> Floats:
    """How many boxes each line runs through."""
    t = np.linspace(0.02, 1, 40)[:, None, None]
    at = dots + t * (starts - dots)
    x, y = at[..., 0, None], at[..., 1, None]
    inside = (
        (x > boxes[:, 0]) & (y > boxes[:, 1]) & (x < boxes[:, 2]) & (y < boxes[:, 3])
    )
    return np.asarray(inside.any(axis=0).sum(axis=1), float)
