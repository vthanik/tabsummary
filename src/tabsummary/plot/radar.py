"""The percent of subjects in each category, on spokes around a center."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._errors import InputError
from .._groups import Group
from . import _axes
from ._base import (
    SIZE,
    SMALL,
    Draft,
    Entry,
    Figure,
    figure,
    point_look,
    put,
    wide,
    wrapped,
)
from ._colors import GRID, SOFT, styled
from ._read import people_text
from ._terms import Count, Terms, read_terms
from ._visits import group_name

NAMES = 82.0
"""The widest name of a spoke, in points."""


@figure(
    "marks", "per_page", "x_axis", "x_lines", "y_lines", "numbers_below",
    also=("line_types", "symbols"),
)  # fmt: skip
def radar(
    data: IntoDataFrame | None = None,
    column: str | None = None,
    *,
    at_least: int | str | None = None,
    sort: str | Sequence[str] | Mapping[str, str | Sequence[str]] | None = None,
    ascending: bool
    | Sequence[bool]
    | Mapping[str, bool | Sequence[bool]]
    | None = None,
    at_risk: Mapping[str, Mapping[str, Any]] | None = None,
    percent_of: str = "group",
    fill: Literal[True, False] = True,
    **words: Any,
) -> Figure:
    """Draw a radar plot: the percent of subjects in each category, on spokes.

    Each category has a spoke, and each group a line around the center. The further out
    the line, the higher the percent. The subjects are counted as in `bars`. A radar
    plot shows the profile of a group. To compare single percents, `bars` or `dots` are
    easier to read.

    Args:
        data: Data frame with one row for each event, or with one row for each subject.
            A subject with the same event several times is counted once.
        column: Column to count. Each value has a spoke, clockwise from the top. At
            least 3 are needed. ``levels`` sets the order and the names.
        at_least: Shows only events that reach this frequency in at least one group: a
            percent, ``at_least="5%"``, or a number of subjects, ``at_least=10``.
        sort: Order of the spokes, as in ``bars``: ``"subjects"``, ``"events"``,
            ``"alphabet"``, or the name of a group. If you list the values of the column
            in ``levels``, that order is used.
        ascending: Direction of ``sort``, as in `ts.counts`: ``True`` for the smallest
            number first or A to Z, ``False`` for the opposite. Default: the direction
            that ``sort`` describes.
        at_risk: For events that only some subjects can have: the name of the event,
            then the condition for the subjects who can have it, for example
            ``at_risk={"Prostate cancer": {"SEX": "M"}}``. Only these subjects count in
            its percent. If another subject has the event, a warning says so.
        percent_of: Denominator of the percentages: ``"group"``, ``"any event"``, or a
            column of the subjects.
        fill: If ``True``, the area inside the line has a light color.
        **words: Parameters that all figures share, such as ``id``, ``by``, ``where``
            and ``colors``. ``help()`` lists those that this figure accepts.

    Returns:
        A `Figure`. Use ``.save()`` to write a file and ``.numbers`` to get the values
        drawn.

    Raises:
        InputError: A column, a group or a value does not exist, a parameter does not
            apply to this figure, or there are fewer than 3 spokes.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"id": [1, 2, 3, 4]})
        >>> events = pd.DataFrame(
        ...     {"id": [1, 1, 2, 3], "term": ["Pain", "Fever", "Pain", "Chills"]}
        ... )
        >>> plot = ts.plot.radar(events, "term", id="id", out_of=people)
        >>> plot.numbers["percent"].tolist()
        [50.0, 25.0, 25.0]
    """
    said: dict[str, Any] = {
        "line": "spoke", "sort": sort, "ascending": ascending, "at_risk": at_risk,
        "percent_of": percent_of,
    }  # fmt: skip
    terms, draft = read_terms("radar", data, column, words, at_least=at_least, **said)
    names = list(dict.fromkeys(t.name for t in terms.lines))
    if at_least is not None and len(terms.panels) > 1:
        # What is frequent in one panel has its percent in all of them.
        terms, _ = read_terms("radar", data, column, words, **said)
    if len(names) < 3:
        raise InputError(
            f"radar(): {terms.label} has {len(names)} values to show, and a radar plot "
            "needs at least 3. Write ts.plot.bars(...) instead."
        )
    if more := sorted(draft.y.said - {"max", "ticks", "show"}):
        raise InputError(
            f"y_axis=: {more[0]!r} has no meaning here. The percents start at 0 in the "
            'center. Write "max" or "ticks".'
        )
    chart = _Chart(terms, draft, names, words, fill)
    chart.draw()
    alt = f"Percent of subjects by {terms.label}, {len(names)} spokes"
    if len(terms.groups) > 1:
        alt += ", by group: " + ", ".join(chart.look)
    return draft.finish(chart.rows, f"{alt}, {people_text(terms.people)}")


class _Chart:
    def __init__(
        self, terms: Terms, draft: Draft, names: list[str], words: Mapping[str, Any],
        fill: bool,
    ) -> None:  # fmt: skip
        self.terms, self.draft, self.names, self.fill = terms, draft, names, fill
        self.own_size = words.get("size") is not None
        self.texts: list[str] = []
        groups = [group_name(g) for g in terms.groups]
        self.look = styled(groups, words, places=terms.asked.people.places)
        found = {(t.panel, t.name): t for t in terms.lines}
        self.rows: list[dict[str, Any]] = []
        self.counts: dict[tuple[str, str], list[Count]] = {}
        for panel in terms.panels:
            for g, group in zip(terms.groups, groups, strict=True):
                own = []
                for name in names:
                    term = found.get((panel, name))
                    count = (
                        Count(0, terms.out_of(panel, g, name))
                        if term is None
                        else term.counts[g.key]
                    )
                    own.append(count)
                    self.rows.append(
                        {
                            "panel": panel, "name": name, "group": group, "n": count.n,
                            "N": count.out_of, "percent": count.percent,
                        }
                    )  # fmt: skip
                self.counts[panel, group] = own
        most = max((c.percent for v in self.counts.values() for c in v
                    if c.out_of), default=0.0)  # fmt: skip
        self.ticks, self.end = self._axis(most or 100.0)
        # Clockwise from the top.
        turn = 2 * np.pi * np.arange(len(names)) / len(names)
        self.across, self.up = np.sin(turn), np.cos(turn)

    def _axis(self, most: float) -> tuple[list[float], float]:
        said = self.draft.y
        said.check_log()
        if said.ticks is not None:
            ticks, _ = _axes.ticks_of(said.ticks, 0, said.max or most, "y_axis: ticks")
            ticks = [t for t in ticks if t > 0]
        else:
            ticks = _axes.good_ticks(0, said.max or most, 4)
            step = ticks[1] - ticks[0]
            if said.max is None and ticks[-1] < most:
                ticks.append(ticks[-1] + step)
            ticks = [t for t in ticks if t > 0]
        end = said.max or max([most, *ticks])
        if most > end * (1 + 1e-9):
            raise InputError(
                f"y_axis=: the highest percent is {most:.1f}, above max ({end:g}). A "
                "line cannot leave the plot. Write a larger max."
            )
        return ticks, end

    # ---- drawing

    def draw(self) -> None:
        draft, panels = self.draft, self.terms.panels
        across, down = draft.grid(len(panels), 2)
        if not self.own_size:
            high = 4.6 if down == 1 and across == 1 else 0.3 + 3.5 * down
            draft.size = 5.6 if across == 1 else 7.2, high
            draft.grows = True
        self._place(72 * draft.size[0] / across, 72 * draft.size[1] / down)
        heads = []
        for p in panels:
            whole = [self.terms.whole(p, g) for g in self.terms.groups]
            more = "" if None in whole else f"\nN = {', '.join(map(str, whole))}"
            heads.append(p + more if p else "")
        above = 1.2 * SIZE * max(t.count("\n") + 1 for t in self.texts[:1])
        for head, panel, ax in zip(heads, panels, draft.page(heads, 2), strict=True):
            if head:
                ax.set_title(head, pad=above + 14, parse_math=False)
            self._web(ax)
            for name, look in self.look.items():
                share = np.array([c.percent for c in self.counts[panel, name]])
                x, y = self.across * share, self.up * share
                # A category without a subject at risk has no percent, and no point.
                ax.plot(
                    [*x, x[0]], [*y, y[0]], color=look.line, ls=look.dash, lw=1.5,
                    zorder=3, solid_joinstyle="round",
                )  # fmt: skip
                if self.fill and not np.isnan(share).any():
                    ax.fill(x, y, color=look.line, alpha=0.10, lw=0, zorder=1.5)
                symbol = point_look(look.marker, look.line) | {"markersize": 5.0}
                for i, spoke in enumerate(self.names):
                    if share[i] != share[i]:
                        continue
                    c = self.counts[panel, name][i]
                    percent = draft.number(share[i], 1)
                    tip = f"{spoke}, {name}: {c.n} of {c.out_of} ({percent}%)"
                    draft.points(ax, name, [x[i]], [y[i]], symbol, tip)
                draft.count(name, int((~np.isnan(share)).sum()))
        self._legend(len(panels) == 1)

    def _place(self, width: float, height: float) -> None:
        """The names around the plot, in lines. An error if they have no room.

        ``width``, ``height``: of one plot with its names, in points.
        """
        room = min(NAMES, 0.24 * width)
        self.texts = [
            "\n".join(wrapped(n, max(room, *map(wide, n.split())), SIZE))
            for n in self.names
        ]
        # The names at the left and the right leave this radius, rather too small.
        high = 1.2 * SIZE * max(t.count("\n") + 1 for t in self.texts)
        size = min(width - 2 * max(map(wide, self.texts)), height - 2 * high - 70) / 2
        boxes = []
        for i, text in enumerate(self.texts):
            side, _ = self._side(i)
            w, h = wide(text), 1.1 * SIZE * (text.count("\n") + 1)
            x, y = (size + 5) * self.across[i], (size + 5) * self.up[i]
            left = {"left": x, "right": x - w, "center": x - w / 2}[side]
            low = y - h / 2 if abs(self.up[i]) < 0.7 else y if y > 0 else y - h
            boxes.append((left, left + w, low, low + h))
        crossing = any(
            a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]
            for a, b in zip(boxes, [*boxes[1:], boxes[0]], strict=True)
        )
        if crossing or size < 30:
            raise InputError(
                f"radar(): {len(self.names)} names have no room around the plot. Show "
                "fewer with at_least= or levels=, write shorter names in levels=, or "
                "make the figure larger with size=."
            )

    def _side(self, i: int) -> tuple[str, str]:
        """Where a name begins at the end of its spoke: ``ha`` and ``va``."""
        x, y = self.across[i], self.up[i]
        across = "center" if abs(x) <= 0.25 else "left" if x > 0 else "right"
        return across, "center" if abs(y) < 0.7 else "bottom" if y > 0 else "top"

    def _web(self, ax: Any) -> None:
        """The spokes with their names, and a ring for each mark."""
        from matplotlib.patches import Circle

        end = self.end
        ax.set_axis_off()
        ax.set_aspect("equal")
        ax.set(xlim=(-end, end), ylim=(-end, end))
        for at in self.ticks:
            ax.add_patch(
                Circle((0, 0), at, fill=False, ec=GRID, lw=0.8, zorder=1, clip_on=False)
            )
        show = self.draft.y.show
        values = [t / 100 for t in self.ticks] if show == "percent" else self.ticks
        texts = _axes.tick_texts(values, show, self.draft.mark)
        # Between the first two spokes, where no line has a corner.
        turn = np.pi / len(self.names)
        for at, text in zip(self.ticks, texts, strict=True):
            text += "" if text.endswith("%") else "%"
            box = {"facecolor": "white", "edgecolor": "none", "pad": 0.6, "alpha": 0.8}
            put(ax, text, at * np.sin(turn), at * np.cos(turn), size=SMALL, color=SOFT,
                bbox=box, zorder=3.6)  # fmt: skip
        for i, (x, y) in enumerate(zip(self.across, self.up, strict=True)):
            ax.plot([0, end * x], [0, end * y], color=GRID, lw=0.8, zorder=1)
            ha, va = self._side(i)
            put(ax, self.texts[i], end * x, end * y, 5 * x, 5 * y, ha=ha, va=va)

    def _legend(self, one: bool) -> None:
        if not self.draft.tells([*self.look]):
            return
        entries = []
        for g, (name, look) in zip(self.terms.groups, self.look.items(), strict=True):
            key = point_look(look.marker, look.line) | {"markersize": 5.0}
            key |= {"linestyle": look.dash, "linewidth": 1.5}
            entries.append(Entry(self._name(g, name, one), "line", key))
        self.draft.legend(entries)

    def _name(self, g: Group, name: str, one: bool) -> str:
        whole = self.terms.whole(self.terms.panels[0], g) if one else None
        return name if whole is None else f"{name} (N = {whole})"
