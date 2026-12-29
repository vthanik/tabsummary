"""How two or three sets of subjects overlap, as circles."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import product
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._errors import InputError
from . import _read
from ._base import SIZE, Draft, Figure, figure
from ._canvas import Line, fit_height, room, sheet, write
from ._colors import Style, styles
from ._sets import Sets, groups_of, read_sets

APART = {2: 1.1, 3: 1.15}
"""From one middle to the next, for circles with a radius of 1."""
LARGE = 64.0
"""Largest radius, in points."""
ROW = 1.3 * SIZE
Place = tuple[float, float]


@figure(
    "x_axis", "y_axis", "x_lines", "y_lines", "panels", "marks", "numbers_below",
    "legend", "per_page",
)  # fmt: skip
def venn(
    data: IntoDataFrame | None = None,
    sets: str | Sequence[str] | Mapping[str, Any] | None = None,
    **words: Any,
) -> Figure:
    """Draw a Venn diagram of two or three sets of subjects.

    Each subject is counted once, in the area of its combination, or outside of all
    sets. With ``by``, each group has its own diagram. For more sets, use `upset`.

    Args:
        data: Data frame with one row for each subject, or several, such as one for each
            adverse event. With several rows, ``id`` is required. Subjects in none of
            the sets are counted too, if the data or ``ts.subject_data`` contain them.
        sets: Two or three sets. For more, use ``ts.plot.upset``.
        **words: Parameters that all figures share, such as ``id``, ``by``, ``where``
            and ``colors``. ``help()`` lists those that this figure accepts.

    Returns:
        A `Figure`. Use ``.save()`` to write a file and ``.numbers`` to get the values
        drawn.

    Raises:
        InputError: A column, a group or a value does not exist, a parameter does not
            apply to this figure, or the data do not have the required rows.

    Examples:
        >>> import pandas as pd, tabular_summary as ts
        >>> effects = pd.DataFrame(
        ...     {"id": [1, 1, 2, 3], "what": ["Rash", "Cough", "Rash", "Cough"]}
        ... )
        >>> plot = ts.plot.venn(effects, "what", id="id")
        >>> plot.frame["subjects"].tolist()
        [1, 1, 1, 0]
    """
    data, sets = _read.split_first(data, sets)
    asked = _read.question("venn", data, words)
    draft = Draft("venn", words, asked.data)
    found = read_sets(asked, sets, draft)
    many = len(found.names)
    if many > 3:
        raise InputError(
            f"venn(): {many} sets are too many for circles. Choose two or three with "
            "levels=, or write ts.plot.upset(...)."
        )
    look = styles(found.names, words.get("colors"))
    groups = groups_of(asked)
    if not groups:
        raise InputError("venn(): there is no group in by=.")
    picture = _Picture(draft, found, look, groups, words.get("size"))
    draft.note(
        "All circles have the same size. Only the numbers say how many subjects there "
        "are."
    )
    return draft.finish(picture.rows, picture.alt())


class _Picture:
    """One set of circles for each group, side by side, on a sheet in points."""

    def __init__(
        self, draft: Draft, sets: Sets, look: dict[str, Style],
        groups: list[tuple[str, Any]], size: Any,
    ) -> None:  # fmt: skip
        self.draft, self.sets, self.look = draft, sets, look
        self.rows: list[dict[str, Any]] = []
        self.many = len(sets.names)
        across = min(len(groups), 3)
        self.width = room(draft) / across
        self.radius = min(LARGE, (self.width - 14) / (2 + APART[self.many]))
        self.reach = self.width / 2 - 5 if across > 1 else 120.0
        self.name_rows = {
            name: len(Line(name, bold=True).rows(self._room_for(i)))
            for i, name in enumerate(sets.names)
        }
        self.headed = any(name for name, _ in groups)
        down = -(-len(groups) // across)
        high = self._height() + 16
        whole = fit_height(draft, down * high - 16, size)
        ax = sheet(draft, whole)
        top = whole - (whole - down * high + 16) / 2
        for i, (name, who) in enumerate(groups):
            row, column = divmod(i, across)
            last = len(groups) - row * across  # the last row stands in the middle
            shift = max(across - last, 0) * self.width / 2
            x = shift + (column + 0.5) * self.width
            self._one(ax, name, who, x, top - row * high)

    def _room_for(self, i: int) -> float:
        """The third name stands alone below its circle."""
        return 2 * self.reach if i == 2 else self.reach

    def _names_above(self) -> float:
        above = [self.name_rows[n] for n in self.sets.names[:2]]
        return (max(above) + 1) * ROW + 5

    def _height(self) -> float:
        head = 1.7 * ROW if self.headed else 0
        circles = 2 * self.radius
        below = 0.0
        if self.many == 3:
            circles += APART[3] * np.sqrt(0.75) * self.radius
            below = (self.name_rows[self.sets.names[2]] + 1) * ROW + 3
        return float(head + self._names_above() + circles + below + ROW + 6)

    def _middles(self, x: float, top: float) -> list[Place]:
        r, d = self.radius, APART[self.many] * self.radius
        y = top - r
        out = [(x - d / 2, y), (x + d / 2, y)]
        return out if self.many == 2 else [*out, (x, y - d * np.sqrt(0.75))]

    def _one(self, ax: Any, group: str, who: Any, x: float, top: float) -> None:
        from matplotlib.patches import Circle

        total = int(who.sum())
        if self.headed:
            line = Line(group, bold=True).rows(self.width - 60)[0][1]
            text = f"{line} (N = {total})"
            write(ax, text, x, top - ROW / 2, weight="bold")
            top -= 1.7 * ROW
        top -= self._names_above()
        middles = self._middles(x, top)
        for name, place in zip(self.sets.names, middles, strict=True):
            style = self.look[name]
            for face, edge, z in ((style.fill, "none", 1), ("none", style.line, 2)):
                circle = Circle(
                    place, self.radius, facecolor=face, edgecolor=edge, lw=1.3,
                    alpha=0.55 if z == 1 else 1, zorder=z,
                )  # fmt: skip
                ax.add_patch(circle)
            self.draft.tag(circle, "circles", name)
            self.draft.count("circles", 1)
        self._names(ax, who, x, middles)
        self._numbers(ax, group, who, total, middles)
        bottom = min(y for _, y in middles) - self.radius
        if self.many == 3:
            bottom -= (self.name_rows[self.sets.names[2]] + 1) * ROW + 3
        none = self.sets.combinations(who).get((False,) * self.many, 0)
        write(ax, f"None of them: {none}", x, bottom - 6 - ROW / 2)

    def _names(self, ax: Any, who: Any, x: float, middles: list[Place]) -> None:
        """The name of a set and its size, outside of its circle."""
        for i, (name, size) in enumerate(
            zip(self.sets.names, self.sets.sizes(who), strict=True)
        ):
            lines = [t for _, t in Line(name, bold=True).rows(self._room_for(i))]
            _, y = middles[i]
            if i < 2:
                side = -1 if i == 0 else 1
                at = x + side * max(self.reach / 2 + 2.5, self.radius * 0.75)
                first = y + self.radius + 5 + (len(lines) + 0.5) * ROW
            else:
                at, first = x, y - self.radius - 3 - ROW / 2
            for j, text in enumerate([*lines, f"n = {size}"]):
                bold = "bold" if j < len(lines) else "normal"
                write(ax, text, at, first - j * ROW, weight=bold)

    def _numbers(
        self, ax: Any, group: str, who: Any, total: int, middles: list[Place]
    ) -> None:
        found = self.sets.combinations(who)
        for kind in sorted(product((True, False), repeat=self.many), reverse=True):
            count = found.get(kind, 0)
            share = 100 * count / total if total else None
            self.rows.append(
                {"group": group, "sets": self.sets.text(kind), "subjects": count,
                 "percent": share, "of": total}
            )  # fmt: skip
            if any(kind):
                x, y = self._place(kind, middles)
                self.draft.tag(write(ax, str(count), x, y), "numbers")
                self.draft.count("numbers", 1)

    def _place(self, kind: tuple[bool, ...], middles: list[Place]) -> Place:
        """The middle of the part that belongs to exactly these sets."""
        middle = np.mean(middles, axis=0)
        inside = np.mean(
            [m for m, yes in zip(middles, kind, strict=True) if yes], axis=0
        )
        away = inside - middle
        long = float(np.hypot(*away))
        if long < 1e-6:
            return float(middle[0]), float(middle[1])
        far = 1.05 if sum(kind) == 1 else 0.68
        at = middle + away / long * far * self.radius
        return float(at[0]), float(at[1])

    def alt(self) -> str:
        parts = []
        for row in self.rows:
            head = f"{row['group']}, " if row["group"] else ""
            parts.append(f"{head}{row['sets']}: {row['subjects']}")
        return "Venn diagram. " + "; ".join(parts)
