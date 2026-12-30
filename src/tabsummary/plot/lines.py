"""One line for each subject over the visits."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._data import Floats
from .._errors import InputError, one_of
from .._groups import Group
from ._base import STROKES, Draft, Entry, Figure, figure, point_look, put
from ._colors import SOFT, Style, styled
from ._read import people_text
from ._visits import (
    Below,
    Show,
    TimeAxis,
    ValueAxis,
    Visits,
    check_logarithms,
    check_visits,
    group_name,
    headings,
    legend_text,
    legend_texts,
    lines_below,
    read_show,
    read_visits,
    set_size,
    width_of,
)  # fmt: skip
from .spider import QUIET, End, _strong, _Web

FEW = 12
"""Up to so many lines in a small figure, each value has its symbol."""


@figure("marks", "per_page", "total", "pool", also=("line_types", "symbols"))
def lines(
    data: IntoDataFrame | None = None,
    value: str | None = None,
    *,
    time: str | None = None,
    highlight: str | int | Sequence[str | int] | None = None,
    stats: str | None = None,
    apart: str | Sequence[str] | Mapping[str, str] | None = None,
    scale: Literal["linear", "log", "both"] = "linear",
    **words: Any,
) -> Figure:
    """Draw a line for each subject over time (spaghetti plot).

    If there are too many lines, use ``panels`` for one panel for each group, or
    ``highlight`` to emphasize some subjects.

    Args:
        data: Data frame with one row for each subject and visit. Two values of a
            subject at the same visit raise an error. Select one with ``where``, or use
            ``panels`` for one panel for each measurement.
        value: Numeric column to draw. A change from baseline is not calculated.
        time: Column with the visit.
            - Names with a time, such as ``"Week 8"``: drawn to scale, in the order of
              ``levels``. Other names: equally spaced.
            - Numbers, such as the day or the week, or dates: drawn to scale. The
              actual day of each subject is possible, unless you use ``stats``.
        highlight: Subjects to emphasize, with their ids as in the data, for example
            ``highlight=[24, 35]``, or a single id. Their lines are bold and labeled,
            all others are gray.
        stats: Summary of each group, drawn as a thick line over the individual lines.
            Default: none. One of ``"mean"``, ``"median"`` or ``"geometric mean"``.
        apart: Visits that are not a point in time, such as the last value of each
            subject. They are placed at the right, separated by a line, and not
            connected to the other visits. At least one visit must remain on the axis.
            For example ``apart="Highest"``.
        scale: Scale of the value axis: ``"linear"``, ``"log"``, or ``"both"`` for two
            plots side by side. ``"both"`` has no ``panels``.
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
        >>> lab = pd.DataFrame(
        ...     {"id": ["a", "a", "b"], "week": [0, 4, 0], "result": [5, 7, 6]}
        ... )
        >>> plot = ts.plot.lines(lab, "result", time="week", id="id")
        >>> plot.numbers["subject"].tolist()
        ['a', 'a', 'b']
    """
    if time is None:
        raise InputError('lines(): name the column with the visit, time="visit".')
    show = None if stats is None else read_show(stats)
    if show is not None and show.spread:
        raise InputError(
            f"stats=: here only a line is drawn, so write {show.centre!r}. For bars "
            "use ts.plot.means."
        )
    seen, draft = read_visits("lines", data, value, time, words, apart=apart)
    names = _scales(scale, seen, draft, words)
    if show is not None:
        check_visits(seen, f"a {show.centre} at each")
    said = words.get("numbers_below")
    said = False if said is None else said
    set_size(draft, words, len(names), lines_below(said, seen.names))
    under = Below(said, seen, draft)
    width = width_of(draft, len(names), under, legend_texts(seen, draft))
    axis = under.axis = TimeAxis(draft, seen, width)
    chart = _Chart(seen, draft, axis, show, highlight, words)
    plots = draft.page(headings(names, width))
    both = scale == "both"
    normal, up = draft.y, ValueAxis(draft, seen, chart.ends())
    if both:
        draft.y = normal.linear
    for i, ax in enumerate(plots):
        name = seen.panels[0 if both else i]
        if both and i:
            draft.y = replace(normal, scale="log")
            if normal.min is not None and normal.min <= 0:
                draft.y = replace(draft.y, min=None)
            up = ValueAxis(draft, seen, chart.ends())
        up.draw(ax, name, seen.label)
        axis.draw(ax, seen.time_label)
        before, notes = len(chart.rows), (chart.single, chart.beyond)
        if both:
            chart.single = chart.beyond = 0
        chart.draw(ax, name)
        if both:
            ax.tick_params(axis="y", labelleft=True)
            for row in chart.rows[before:]:
                row["axis"] = "log" if i else "linear"
            # The same lines twice: the axis where more of them are concerned
            chart.single = max(chart.single, notes[0])
            chart.beyond = max(chart.beyond, notes[1])
        under.draw(ax, name)
    draft.y = normal
    chart.finish()
    alt = f"{seen.label} over {seen.time_label}, a line for each of "
    alt += people_text(seen.shown())
    if len(seen.groups) > 1:
        alt += ", by group: " + ", ".join(seen.names)
    return draft.finish(chart.rows, alt, x=("x",))


def _scales(
    scale: str, seen: Visits, draft: Draft, words: Mapping[str, Any]
) -> list[str]:
    """Read ``scale=``. Gives the names of the small figures."""
    one_of(scale, ("linear", "log", "both"), "scale")
    if scale == "linear":
        return seen.panels
    if draft.y.said & {"scale", "base"}:
        raise InputError(
            f"lines(): scale={scale!r} sets the scale. Leave it out of y_axis=."
        )
    if scale == "log":
        draft.y = replace(draft.y, scale="log")
        return seen.panels
    if words.get("panels") is not None:
        raise InputError(
            'panels=: two axes for each would be too small. Write scale="log" or '
            'scale="linear" too.'
        )
    return ["Linear axis", "Log axis"]


class _Chart:
    def __init__(
        self, seen: Visits, draft: Draft, axis: TimeAxis, show: Show | None,
        highlight: Any, words: Mapping[str, Any],
    ) -> None:  # fmt: skip
        self.seen, self.draft, self.axis, self.show = seen, draft, axis, show
        self.look = styled(seen.names, words, places=seen.asked.people.places)
        self.said = {w for w in ("line_types", "symbols") if words.get(w) is not None}
        """Thin lines have no symbols, if the user does not ask."""
        self.rows: list[dict[str, Any]] = []
        self.single = self.low = self.beyond = 0
        shown = np.zeros(seen.asked.people.count, bool)
        for cell in seen.cells.values():
            shown[cell.subject] = True
        self.strong = _strong(seen.asked, highlight, shown)
        self.others = self.strong is not None and int(shown.sum()) > len(self.strong)
        # One look for all small figures. Under a mean the lines are always thin.
        most = max(
            (len({int(i) for c in seen.of(p) for i in c.subject}) for p in seen.panels),
            default=0,
        )
        self.crowd = most if show is None else max(most, FEW + 1)
        self.web = _Web(seen.asked, draft, {}, None, {}, [], 1.0, self.strong)
        self.own: dict[str, Style] = {}
        """Without groups each strong line has its own color."""
        if self.strong and len(seen.groups) < 2:
            whole = {w: words[w] for w in self.said if isinstance(words[w], str)}
            self.own = styled([self.web.names[s] for s in self.strong], whole)

    def ends(self) -> dict[str, list[float]]:
        log = self.draft.y.log
        return {
            p: [v for c in self.seen.of(p) for v in c.values if v > 0 or not log]
            for p in self.seen.panels
        }

    def _of(self, panel: str, g: Group) -> dict[int, tuple[Floats, Floats, list[str]]]:
        """By subject: places on the axis, values and names of the visits."""
        found: dict[int, list[tuple[float, float, str]]] = {}
        for visit in self.axis.seen:
            cell = self.seen.cell(panel, g, visit)
            for s, v in zip(cell.subject, cell.values, strict=True):
                if self.draft.y.log and v <= 0:
                    self.low += 1
                    continue
                found.setdefault(int(s), []).append((visit.x, float(v), visit.label))
        return {
            s: (np.array([a for a, _, _ in v]), np.array([b for _, b, _ in v]),
                [c for _, _, c in v])
            for s, v in found.items()
        }  # fmt: skip

    def draw(self, ax: Any, panel: str) -> None:
        found = {g.key: self._of(panel, g) for g in self.seen.groups}
        many = self.crowd
        if not any(found.values()):
            put(ax, "No values", 0.5, 0.5, across="axes", up="axes", color=SOFT)
        ends: list[End] = []
        low, high = sorted(ax.get_ylim())
        away = {v.label for v in self.axis.seen if v.apart}
        for g in self.seen.groups:
            name = group_name(g)
            for s, (x, y, visits) in found[g.key].items():
                strong = self.strong is not None and s in self.strong
                quiet = self.strong is not None and not strong
                subject = self.web.names[s]
                style = self.own.get(subject, self.look[name])
                tip = subject + (f", {name}" if len(self.seen.groups) > 1 else "")
                out = (y < low) | (y > high)
                # As the thick line: it stops before the visits that stand apart.
                near = sum(v not in away for v in visits)
                alone = [slice(i, i + 1) for i in range(near, len(x))]
                for part in (slice(near), *alone):
                    if not (length := len(x[part])):
                        continue
                    look = self._line(style, quiet, strong, many, length)
                    line = self.draft.points(ax, "lines", x[part], y[part], look, tip)
                    line.set_clip_on(bool(out[part].any()))
                self.beyond += int(out.sum())
                self.draft.count("lines", len(x))
                self.single += len(x) == 1
                if strong and not out[-1]:
                    ends.append((float(x[-1]), float(y[-1]), subject, style.line))
                self.rows += [
                    {
                        "part": "subject", "panel": panel, "group": name,
                        "subject": subject, "time": v, "x": float(a), "value": float(b),
                    }
                    for a, b, v in zip(x, y, visits, strict=True)
                ]  # fmt: skip
        self.web._names(ax, ends)
        if self.show is not None:
            for g in self.seen.groups:
                self._middle(ax, panel, g)

    def _line(
        self, look: Style, quiet: bool, strong: bool, many: int, length: int
    ) -> dict[str, Any]:
        """A subject with one value is a point, because no line can be seen."""
        color = QUIET if quiet else look.line
        out: dict[str, Any] = {
            "color": color, "ls": look.dash, "lw": 1.9 if strong else 0.9,
            "zorder": 3.2 if strong else 2.0 if quiet else 2.4,
            "solid_joinstyle": "round",
        }  # fmt: skip
        if quiet or many > FEW:
            typed = strong or len(self.look) > 1 or "line_types" in self.said
            out |= {"lw": 1.9 if strong else 0.7, "ls": look.dash if typed else "-"}
        if not strong and not quiet:
            out["alpha"] = 1.0 if many <= FEW else 0.35 if self.show else 0.6
        marked = many <= FEW or ("symbols" in self.said and self.show is None)
        if strong or length == 1 or (marked and not quiet):
            size = 4.8 if strong or many <= FEW else 2.4
            out |= {
                "marker": look.marker, "markersize": size,
                "markeredgecolor": color if look.marker in STROKES else "white",
                "markeredgewidth": 0.9 if look.marker in STROKES else 0.4,
            }  # fmt: skip
        return out

    def _middle(self, ax: Any, panel: str, g: Group) -> None:
        """The mean of the group, on a white edge so that it can be told apart."""
        assert self.show is not None
        name, centre = group_name(g), self.show.centre
        near = [v for v in self.axis.seen if not v.apart]
        for visits in (near, *([v] for v in self.axis.seen if v.apart)):
            x, y = [], []
            for visit in visits:
                cell = self.seen.cell(panel, g, visit)
                if not len(cell.values):
                    continue
                middle = cell.find([centre], self.seen.asked.confidence)[centre]
                if middle is None or middle != middle:
                    continue
                x.append(visit.x)
                y.append(float(middle))
                self.rows.append(
                    {
                        "part": centre, "panel": panel, "group": name, "subject": None,
                        "time": visit.label, "x": visit.x, "value": float(middle),
                    }
                )  # fmt: skip
            if not x:
                continue
            ax.plot(x, y, color="white", lw=4.4, zorder=3.5, clip_on=False)
            self.draft.points(ax, centre, x, y, self._thick(name), name)
            self.draft.count(centre, len(x))

    def _thick(self, name: str) -> dict[str, Any]:
        look = self.look[name]
        symbol = point_look(look.marker, look.line)
        more = {"linestyle": look.dash, "lw": 2.4, "markersize": 6.2, "zorder": 3.6}
        return symbol | more

    def finish(self) -> None:
        note, seen = self.draft.note, self.seen
        if self.show is not None:
            thick = any(r["part"] == self.show.centre for r in self.rows)
            check_logarithms(seen, self.show, self.draft, thick)
            note(f"Thick line = {self.show.centre} at each visit.")
        if self.single:
            what = "1 line has" if self.single == 1 else f"{self.single} lines have"
            note(f"{what} only one value, shown as a point.")
        if self.low:
            what = "1 value" if self.low == 1 else f"{self.low} values"
            note(f"Not shown: {what} of 0 or below (log axis).")
        if self.beyond:
            what = "1 value" if self.beyond == 1 else f"{self.beyond} values"
            note(f"Not shown: {what} outside the axis range.")
        entries = []
        if self.draft.tells(seen.names):
            bare = self.show is None and self.strong is None and self.crowd > FEW
            for g in seen.groups:
                look = self.look[group_name(g)]
                key = point_look(look.marker, look.line)
                key |= {"linestyle": look.dash, "linewidth": 1.6, "markersize": 5.4}
                if bare and "symbols" not in self.said:
                    key["marker"] = "None"
                entries.append(Entry(legend_text(g), "line", key))
        if self.others:
            entries.append(Entry("Others", "line", {"color": QUIET, "linewidth": 1}))
        self.draft.legend(entries)
