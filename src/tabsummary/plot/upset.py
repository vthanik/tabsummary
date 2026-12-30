"""How many sets of subjects overlap: a bar for each combination, dots below it."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._data import Mask
from .._errors import InputError
from .._groups import many
from . import _read
from ._base import (
    SIZE,
    WIDE,
    Draft,
    Entry,
    Figure,
    TextColumn,
    bar_look,
    columns_beside,
    figure,
    put,
    wide,
)  # fmt: skip
from ._canvas import shorter
from ._colors import EDGE, HAIR, INK, STRIPE, Style, styles
from ._sets import Sets, groups_of, read_sets

LANE = 0.2
"""Height of the line of a set, in inches."""
BARS = 1.7
"""Height of the bars of the combinations, in inches."""
NAMES = 190.0
"""Longest name of a set, in points."""
BESIDE = 64.0
"""Width of the bars that show the size of the sets, in points."""
BROAD = 30.0
"""Most room for one combination, in points."""
PLAIN = Style(EDGE, "#7F92AD", "-", "circle")
Kind = tuple[bool, ...]


@figure(
    "x_axis", "x_lines", "y_lines", "panels", "marks", "numbers_below", "per_page",
    "pool", "total",
)  # fmt: skip
def upset(
    data: IntoDataFrame | None = None,
    sets: str | Sequence[str] | Mapping[str, Any] | None = None,
    *,
    most: int = 20,
    **words: Any,
) -> Figure:
    """Draw an UpSet plot of the combinations of several sets of subjects.

    Each subject is counted in one column, the one with a dot for each of its sets. The
    largest combination comes first. With ``by``, the bars are divided by group. For two
    or three sets, `venn` is easier to read.

    Args:
        data: Data frame with one row for each subject, or several, such as one for each
            adverse event. With several rows, ``id`` is required.
        sets: The sets, from 2 to 40. For example ``sets="AEDECOD"``.
        most: Number of combinations to show, from 1 to 60, the largest first, for
            example ``most=6``. A note counts the others and their subjects.
        **words: Parameters that all figures share, such as ``id``, ``by``, ``where``
            and ``colors``. ``help()`` lists those that this figure accepts.

    Returns:
        A `Figure`. Use ``.save()`` to write a file and ``.numbers`` to get the values
        drawn.

    Raises:
        InputError: A column, a group or a value does not exist, a parameter does not
            apply to this figure, or the data do not have the required rows.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> effects = pd.DataFrame({
        ...     "id": [1, 1, 2, 3, 4], "what": ["Rash", "Cough", "Rash", "Rash", "Pain"]
        ... })
        >>> plot = ts.plot.upset(effects, "what", id="id")
        >>> plot.frame.query("part == 'combination'")["subjects"].tolist()
        [2, 1, 1]
    """
    data, sets = _read.split_first(data, sets)
    asked = _read.question("upset", data, words)
    if isinstance(most, bool) or not isinstance(most, int) or not 1 <= most <= 60:
        raise InputError(f"most=: write a number from 1 to 60, not {most!r}.")
    draft = Draft("upset", words, asked.data)
    found = read_sets(asked, sets, draft)
    if len(found.names) > 40:
        raise InputError(
            f"upset(): {len(found.names)} sets are too many for one figure. Choose "
            "some with where= or levels=."
        )
    groups = groups_of(asked)
    if not groups:
        raise InputError("upset(): there is no group in by=.")
    split = _read.group_split(asked)
    look = {"": PLAIN}
    if split is None:
        if words.get("colors") is not None:
            raise InputError("colors=: the bars get colors only with by=.")
    else:
        names = [g for g, _ in groups]
        look = styles(names, words.get("colors"), places=asked.people.places)
        entries = [
            Entry(f"{g} (N = {int(who.sum())})", "bar", bar_look(look[g]))
            for g, who in groups
        ]
        draft.legend(entries, split.label)
        draft.grows = words.get("size") is None
    chart = _Chart(draft, _by_size(found, groups), groups, look)
    chart.draw(most, words.get("size"))
    first = "; ".join(
        f"{r['sets']}: {r['subjects']}"
        for r in chart.totals[:5]
    )  # fmt: skip
    alt = f"Combinations of {len(found.names)} sets, the largest first. {first}"
    return draft.finish(chart.rows, alt)


def _by_size(sets: Sets, groups: Sequence[tuple[str, Mask]]) -> Sets:
    """The largest set first, if the user has not chosen an order."""
    if sets.ordered:
        return sets
    who = np.any([w for _, w in groups], axis=0)
    order = np.argsort([-n for n in sets.sizes(who)], kind="stable")
    return Sets([sets.names[i] for i in order], sets.inside[:, order], False)


@dataclass
class _Chart:
    draft: Draft
    sets: Sets
    groups: Sequence[tuple[str, Mask]]
    look: Mapping[str, Style]

    def __post_init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.totals: list[dict[str, Any]] = []

    def draw(self, most: int, size: Any) -> None:
        shown = self._shown(most)
        lanes = len(self.sets.names)
        if size is None:
            self.draft.size = (WIDE, BARS + LANE * lanes + 0.35)
        corner, top, beside, dots = self.draft.page(("", "", "", ""), columns=2)
        names = [shorter(n, NAMES) for n in self.sets.names]
        width = max([wide(n) for n in names])
        rest = 72 * self.draft.size[0] - width - BESIDE - 60
        if rest < 4 * len(shown) + 20:
            raise InputError(
                f"size=: the figure is too narrow for {len(shown)} combinations. Make "
                "it wider, or write a smaller most=."
            )
        grid = top.get_gridspec()
        grid.set_width_ratios([BESIDE, rest])
        grid.set_height_ratios([BARS, LANE * lanes])
        corner.remove()
        slots = max(len(shown), rest / BROAD)
        self._combinations(top, shown, rest / slots)
        self._sizes(beside)
        self._dots(dots, shown, names)
        for ax in (top, dots):
            ax.set_xlim(-0.6, slots - 0.4)

    def _shown(self, most: int) -> list[Kind]:
        """The combinations that get a bar, the largest first."""
        everybody = np.any([who for _, who in self.groups], axis=0)
        found = self.sets.combinations(everybody)
        none = found.pop((False,) * len(self.sets.names), 0)
        if none:
            verb = "is" if none == 1 else "are"
            self.draft.note(f"{_read.people_text(none)} {verb} in none of these sets.")
        order = sorted(found, key=lambda k: (-found[k], sum(k), [not v for v in k]))
        rest = order[most:]
        if rest:
            people = sum(found[k] for k in rest)
            self.draft.note(
                f"Not shown: {many(len(rest), 'more combination')} with "
                f"{_read.people_text(people)}."
            )
        self.totals = [
            {"sets": self.sets.text(k), "subjects": found[k]} for k in order[:most]
        ]
        return order[:most]

    # ---- the three parts

    def _combinations(self, ax: Any, shown: Sequence[Kind], slot: float) -> None:
        base = np.zeros(len(shown))
        for name, who in self.groups:
            found = self.sets.combinations(who)
            count = np.array([found.get(k, 0) for k in shown], float)
            for i, kind in enumerate(shown):
                self._row("combination", self.sets.text(kind), name, int(count[i]))
                if not count[i]:
                    continue
                (bar,) = ax.bar(i, count[i], 0.68, base[i], **bar_look(self.look[name]))
                self.draft.tag(bar, "combinations", self._tip(name, count[i]))
                self.draft.count("combinations", 1)
            base += count
        ticks = self.draft.axis(ax, "y", 0, max([1.0, *base]) * 1.02, most=5)
        whole = [t for t in ticks if t == int(t)]
        if len(whole) < len(ticks):
            ax.set_yticks(whole, [f"{t:g}" for t in whole])
        label = "Subjects" if self.draft.y.label is None else self.draft.y.label
        ax.set_ylabel(label, parse_math=False)
        ax.tick_params(axis="y", labelleft=True)
        ax.set_xticks([])
        texts = [str(int(n)) for n in base]
        limit = max(ax.get_ylim())
        if cut := int((base > limit * (1 + 1e-9)).sum()):
            what = "1 bar extends" if cut == 1 else f"{cut} bars extend"
            self.draft.note(f"{what} beyond the axis range.")
        turned = max([wide(t) for t in texts], default=0) > slot - 1
        for i, text in enumerate(texts):
            put(
                ax,
                text,
                float(i),
                float(min(base[i], limit)),
                0,
                3,
                va="bottom",
                rotation=90 if turned else 0,
            )

    def _sizes(self, ax: Any) -> None:
        lanes = len(self.sets.names)
        base = np.zeros(lanes)
        height = np.arange(lanes)[::-1]
        for name, who in self.groups:
            sizes = np.array(self.sets.sizes(who), float)
            for i, set_name in enumerate(self.sets.names):
                self._row("set", set_name, name, int(sizes[i]))
                if sizes[i]:
                    (bar,) = ax.barh(
                        height[i], sizes[i], 0.68, base[i],
                        **bar_look(self.look[name]),
                    )  # fmt: skip
                    self.draft.tag(bar, "sets", self._tip(name, sizes[i]))
                    self.draft.count("sets", 1)
            base += sizes
        texts = [str(int(n)) for n in base]
        ax.set(
            xlim=(max(1.0, *base), 0), ylim=(-0.5, lanes - 0.5), xticks=[], yticks=[]
        )
        ax.spines[["left", "bottom"]].set_visible(False)
        ax.spines["right"].set_visible(True)
        for y, n, text in zip(height, base, texts, strict=True):
            put(ax, text, float(n), float(y), -3, 0, ha="right")
        put(ax, "Subjects in the set", 0, 1, 0, 4, up="axes", ha="right", va="bottom")

    def _dots(self, ax: Any, shown: Sequence[Kind], names: Sequence[str]) -> None:
        lanes = len(names)
        ax.set(
            ylim=(-0.5, lanes - 0.5),
            xticks=[], yticks=[],
        )  # fmt: skip
        ax.spines[["left", "bottom"]].set_visible(False)
        height = [float(lanes - 1 - i) for i in range(lanes)]
        columns_beside(ax, "left", [TextColumn("", names, "left")], height, 8)
        for y in height[1::2]:
            ax.axhspan(y - 0.5, y + 0.5, color=STRIPE, lw=0, zorder=0)
        size = 0.8 * SIZE
        for i, kind in enumerate(shown):
            full = [y for y, yes in zip(height, kind, strict=True) if yes]
            empty = [y for y, yes in zip(height, kind, strict=True) if not yes]
            dot = {"marker": "o", "markersize": size, "markeredgewidth": 0}
            ax.plot([i] * len(empty), empty, ls="none", color=HAIR, **dot, zorder=2)
            ax.plot([i, i], [min(full), max(full)], color=INK, lw=1.3, zorder=2.5)
            look = {"linestyle": "none", "color": INK, **dot}
            self.draft.points(ax, "dots", [i] * len(full), full, look)
            self.draft.count("dots", len(full))

    def _tip(self, group: str, count: float) -> str:
        text = _read.people_text(int(count))
        return f"{group}: {text}" if group else text

    def _row(self, part: str, sets: str, group: str, count: int) -> None:
        self.rows.append(
            {"part": part, "sets": sets, "group": group, "subjects": count}
        )
