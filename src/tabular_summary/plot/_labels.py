"""Names beside points, that cover neither each other nor a point."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from .._data import Floats
from . import _own_texts
from ._base import SMALL, Draft, wide
from ._colors import INK, SOFT

AWAY = (2.0, 6.0, 12.0, 20.0, 30.0, 42.0, 56.0, 72.0)
"""Between the symbol and its name, in points. Near places are tried first."""
AROUND = 16
"""So many directions."""
RADIUS = 3.6
"""Of a symbol."""
FORBIDDEN = 1000.0
LINE = 150.0
"""A line of the plot goes through the name."""
DOUBT = 25.0
"""Another symbol is as near to the name."""
TRIES = 6
CROWDED = 12
"""More names without room than this: another order does not help."""


@dataclass
class Label:
    text: str
    x: float
    y: float
    """The place of its point, in units of the axes."""
    count: int = 1
    """So many names stand in the text."""

    @property
    def size(self) -> tuple[float, float]:
        """In points."""
        lines = self.text.count("\n") + 1
        return wide(self.text, size=SMALL) + 1, 1.2 * SMALL * lines


def place_labels(
    draft: Draft,
    ax: Any,
    labels: Sequence[Label],
    points: Sequence[tuple[float, float]],
) -> int:
    """Write the names beside their points. Gives how many have no room.

    The best place is searched again at each drawing, because only then the size of
    the plot is known. The first label has the first choice.
    """
    page = ax.figure
    page.arrange()
    # The figure is finished, so nobody else puts in the words of the user.
    labels = [replace(one, text=_own_texts.new(one.text)) for one in labels]
    first, found = _places(ax, labels, points)
    # In the same order, because that is the one for which they had room.
    kept = [labels[i] for i in first if found[i] is not None]
    artists = []
    for label in kept:
        text = ax.text(
            0, 0, label.text, size=SMALL, color=INK, ha="center", va="center",
            transform=page.dpi_scale_trans, parse_math=False, zorder=4,
            linespacing=1.2, clip_on=False,
        )  # fmt: skip
        (line,) = ax.plot(
            [0, 0], [0, 0], color=SOFT, lw=0.6, transform=page.dpi_scale_trans,
            zorder=2.5, clip_on=False, gid="leader",
        )  # fmt: skip
        text.set_in_layout(False)
        line.set_in_layout(False)
        artists.append((text, line))

    def arrange() -> None:
        for (text, line), at in zip(artists, _places(ax, kept, points)[1], strict=True):
            text.set_visible(at is not None)
            line.set_visible(at is not None and at.leader is not None)
            if at is None:
                continue
            text.set_position((at.x / 72, at.y / 72))
            if at.leader is not None:
                line.set_data(*(at.leader.T / 72))

    if kept:
        page.hooks = [*page.hooks, arrange]
    return sum(v.count for v in labels) - sum(v.count for v in kept)


@dataclass
class _Place:
    x: float
    y: float
    """The middle of the text, in points from the lower left of the page."""
    leader: Floats | None
    """From the symbol to the text, if it does not stand close."""


def _places(
    ax: Any, labels: Sequence[Label], points: Sequence[tuple[float, float]]
) -> tuple[list[int], list[_Place | None]]:
    """The order of the choice, and the place of each name.

    A name without room gets the first choice in the next try.
    """
    order = list(range(len(labels)))
    best: tuple[list[int], list[_Place | None]] = order, []
    for _ in range(TRIES if labels else 0):
        found = _in_order(ax, [labels[i] for i in order], points)
        now = [found[order.index(i)] for i in range(len(labels))]
        if not best[1] or now.count(None) < best[1].count(None):
            best = order, now
        lost = [i for i in order if now[i] is None]
        if not lost or len(lost) > CROWDED:
            break
        order = lost + [i for i in order if i not in lost]
    return best


def _in_order(
    ax: Any, labels: Sequence[Label], points: Sequence[tuple[float, float]]
) -> list[_Place | None]:
    dots = 72 / ax.figure.dpi
    spots = ax.transData.transform(np.asarray(points, float).reshape(-1, 2)) * dots
    frame = ax.get_window_extent().get_points() * dots
    # Straight lines across the plot, such as the one of no effect.
    uprights, levels = [], []
    for line in ax.lines:
        x, y = (np.asarray(v, float) for v in line.get_data())
        if len(x) == 2 and line.get_gid() is None:
            if x[0] == x[1] and (y == (0, 1)).all():
                uprights.append(ax.transData.transform((x[0], ax.get_ylim()[0]))[0])
            elif y[0] == y[1] and (x == (0, 1)).all():
                levels.append(ax.transData.transform((ax.get_xlim()[0], y[0]))[1])
    boxes: list[Floats] = []
    leaders: list[Floats] = []
    out: list[_Place | None] = []
    for label in labels:
        at = ax.transData.transform((label.x, label.y)) * dots
        best: tuple[float, _Place, Floats] | None = None
        half = np.array(label.size) / 2
        for away in AWAY:
            for k in range(AROUND):
                turn = 2 * np.pi * k / AROUND
                side = np.array([np.cos(turn), np.sin(turn)])
                middle = at + side * (half + RADIUS + away)
                box = np.array([middle - half, middle + half])
                cost = away + 2.5 * abs(side[1]) + (1.0 if side[0] < -0.01 else 0.0)
                leader = _leader(at, box) if away > 4 else None
                cost += _in_the_way(box, frame, spots, boxes, leaders)
                if best is not None and cost >= best[0]:
                    continue  # the rest only adds to it
                cost += LINE * sum(box[0, 0] < x * dots < box[1, 0] for x in uprights)
                cost += LINE * sum(box[0, 1] < y * dots < box[1, 1] for y in levels)
                if _nearer(spots, at, box, away + 4):
                    cost += DOUBT
                if leader is not None:
                    cost += FORBIDDEN * sum(_meets(leader, b) for b in boxes)
                    cost += 60 * sum(_cross(leader, other) for other in leaders)
                    near = _distance(spots, leader) < RADIUS
                    near &= np.hypot(*(spots - at).T) > 0.5
                    cost += FORBIDDEN * bool(near.any())
                if best is None or cost < best[0]:
                    best = cost, _Place(float(middle[0]), float(middle[1]), leader), box
            if best is not None and best[0] < away + 6:
                break
        assert best is not None
        if best[0] >= FORBIDDEN:
            out.append(None)
            continue
        out.append(best[1])
        boxes.append(best[2])
        if best[1].leader is not None:
            leaders.append(best[1].leader)
    return out


def _in_the_way(
    box: Floats,
    frame: Floats,
    spots: Floats,
    boxes: list[Floats],
    leaders: list[Floats],
) -> float:
    if (box[0] < frame[0] + 1).any() or (box[1] > frame[1] - 1).any():
        return FORBIDDEN
    inside = (spots > box[0] - RADIUS) & (spots < box[1] + RADIUS)
    if inside.all(axis=1).any():
        return FORBIDDEN
    for other in boxes:
        if (box[0] < other[1] + 2).all() and (box[1] > other[0] - 2).all():
            return FORBIDDEN
    return FORBIDDEN if any(_meets(line, box) for line in leaders) else 0.0


def _nearer(spots: Floats, at: Floats, box: Floats, reach: float) -> bool:
    gap = np.hypot(*(spots - np.clip(spots, box[0], box[1])).T) - RADIUS
    other = np.hypot(*(spots - at).T) > 0.5
    return bool((gap[other] < reach).any())


def _leader(at: Floats, box: Floats) -> Floats:
    """From the edge of the symbol to the nearest place of the box."""
    end = np.clip(at, box[0], box[1])
    way = end - at
    return np.array([at + way * RADIUS / max(np.hypot(*way), 1e-9), end])


def _meets(line: Floats, box: Floats) -> bool:
    """Does the line touch the box? Looked at in 25 places."""
    along = line[0] + np.linspace(0, 1, 25)[:, None] * (line[1] - line[0])
    return bool(((along > box[0] - 0.5) & (along < box[1] + 0.5)).all(axis=1).any())


def _cross(a: Floats, b: Floats) -> bool:
    """Do two lines cross?"""

    def turn(line: Floats, r: Floats) -> float:
        (px, py), (qx, qy) = line
        return float((qx - px) * (r[1] - py) - (qy - py) * (r[0] - px))

    return turn(a, b[0]) * turn(a, b[1]) < 0 and turn(b, a[0]) * turn(b, a[1]) < 0


def _distance(spots: Floats, line: Floats) -> Floats:
    """Of each point from the line, in points."""
    way = line[1] - line[0]
    share = np.clip((spots - line[0]) @ way / max(float(way @ way), 1e-9), 0, 1)
    gap = spots - line[0] - share[:, None] * way
    return np.asarray(np.hypot(gap[:, 0], gap[:, 1]))
