"""How subjects move from one category to another, visit by visit."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Codes, Mask, text_of
from .._errors import InputError
from .._groups import Level, levels_of, many, natural, unnamed
from .._names import in_text
from . import _levels, _read
from ._base import SIZE, SMALL, Draft, Entry, Figure, bar_look, figure, wide
from ._canvas import (
    Line,
    fit_height,
    ink_on,
    room,
    sheet,
    shorter,
    write,
)  # fmt: skip
from ._colors import EDGE, Style, check_colors
from ._sets import groups_of

MISSING = "Missing"
GAP = 10.0
"""Between two categories, in points. The number of a small one fits into it."""
NODE = 23.0
"""Width of a bar."""
HIGHER, HIGH, LOW = 210.0, 150.0, 100.0
"""Height of all bars of a visit, without the gaps: for one group, for several side by
side, and for two rows of them. So the figure fits into a report with its notes."""
BETWEEN, BELOW = 26.0, 14.0
"""From one small figure to the next."""
ROW = 1.3 * SIZE
FEW = 1.05 * SIZE
"""A bar or a band that is lower than this has no room for its number."""


@figure(
    "x_axis", "y_axis", "x_lines", "y_lines", "panels", "marks", "numbers_below",
    "per_page",
)  # fmt: skip
def sankey(
    data: IntoDataFrame | None = None,
    value: str | Sequence[str] | None = None,
    *,
    time: str | None = None,
    **words: Any,
) -> Figure:
    """Draw a Sankey diagram of how subjects move between categories over visits.

    Each bar is a category at a visit, and each band the subjects who go from this
    category to the same or another one at the next visit. Subjects without a
    value are shown as "Missing", so every visit has the same total.

    Args:
        data: Data frame with the categories: one row for each subject and visit, or one
            row for each subject with a column for each visit.
        value: Category of the subject, which can change between visits. At most 10
            categories are possible; combine some with ``levels`` if there are more. A
            subject without a category is shown as "Missing".
        time: Column with the visit, if ``value`` is one column, for example
            ``time="MONTH"``. The figure shows 2 to 8 visits. Set the selection,
            order and names in ``levels``, for example ``levels={"MONTH": {"Month 2": 2,
            "Month 6": 6}}``.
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
        >>> grades = pd.DataFrame({
        ...     "start": ["Low", "Low", "High", "High"],
        ...     "end": ["Low", "High", "Low", None],
        ... })
        >>> plot = ts.plot.sankey(grades, ["start", "end"])
        >>> plot.frame.query("part == 'band' and subjects > 0")["to"].tolist()
        ['Low', 'Missing', 'High', 'Low']
    """
    data, value = _read.split_first(data, value)
    asked = _read.question("sankey", data, words)
    draft = Draft("sankey", words, asked.data)
    draft.grows = words.get("size") is None
    found = _read_steps(asked, value, time, draft)
    groups = groups_of(asked)
    if not groups:
        raise InputError("sankey(): there is no group in by=.")
    everybody = np.any([who for _, who in groups], axis=0)
    check_colors(words.get("colors"), [*found.names, MISSING])
    columns = [value] if isinstance(value, str) else value
    if not any(c in asked.levels for c in columns):
        found = _that_occur(found, everybody)
    names = found.names
    if (found.code[everybody] < 0).any():
        names = [*names, MISSING]
        draft.note(f"{MISSING} = no value at this visit.")
    said = words.get("colors") or {}
    split = _read.Split("", "", found.names, found.code[:, 0], found.number)
    look = _levels.styles_of(_levels.kind_of(split), found.names, said)
    if MISSING in names:
        look[MISSING] = Style(EDGE, said.get(MISSING, "#E9EBEE"), "-", "circle")
    title = asked.data.labels.get(value, "") if isinstance(value, str) else ""
    entries = [Entry(n, "bar", bar_look(look[n])) for n in names]
    draft.legend(entries, title, named=bool(title))
    picture = _Picture(draft, found, names, look, groups, words.get("size"))
    if len(groups) > 1:
        draft.note("Full height = 100% of each group.")
    if picture.thin:
        verb = "is" if picture.thin == 1 else "are"
        draft.note(f"{many(picture.thin, 'band')} {verb} too thin to be labeled.")
    return draft.finish(picture.rows, picture.alt())


# ---- who is where


@dataclass(frozen=True)
class _Steps:
    names: list[str]
    """The categories."""
    visits: list[str]
    number: bool
    """Are the categories amounts?"""
    code: Codes
    """The category of each subject (row) at each visit (column), -1 for none."""


def _read_steps(asked: Ask, value: Any, time: str | None, draft: Draft) -> _Steps:
    if value is None:
        raise InputError(
            "sankey(): name the column with the category and time=, or a list of "
            'columns, ["before", "after"].'
        )
    if isinstance(value, str):
        if time is None:
            raise InputError(
                f"sankey(): when was {value} measured? Name the column with time=, or "
                "write a list of columns, one for each visit."
            )
        return _long(asked, asked.data.need(value, "value"), time, draft)
    if time is not None:
        raise InputError("time=: has no meaning with a list of columns.")
    if not isinstance(value, list | tuple) or not 2 <= len(value) <= 8:
        raise InputError("sankey(): write 2 to 8 columns, one for each visit.")
    for name in value:
        asked.data.need(name, "value")
    if len(set(value)) < len(value):
        raise InputError("sankey(): a column stands twice in the list.")
    return _wide(asked, [*value])


def _that_occur(steps: _Steps, everybody: Mask) -> _Steps:
    """Without the categories that nobody has, for example at the chosen visits."""
    codes = steps.code[everybody]
    keep = [i for i in range(len(steps.names)) if (codes == i).any()]
    if not keep:
        return steps
    place = np.full(len(steps.names) + 1, -1, np.int64)  # the last one is for -1
    place[keep] = range(len(keep))
    names = [steps.names[i] for i in keep]
    return replace(steps, names=names, code=place[steps.code])


def _long(asked: Ask, value: str, time: str, draft: Draft) -> _Steps:
    data = asked.data
    if asked.people.id is None:
        raise InputError("sankey(): name the column with the subject, id=.")
    visits = _read.values_in_order(asked, data, data.need(time, "time="))
    if not 2 <= len(visits) <= 8:
        raise InputError(
            f"time=: {time} has {many(len(visits), 'value')}. A figure with 2 to 8 "
            f'visits can be read. Choose them: levels={{"{time}": [...]}}.'
        )
    levels = _levels.in_order(asked, data, value)
    _check(asked, value, levels, np.any([v.mask for v in visits], axis=0))
    known = asked.rows.subject >= 0
    if (empty := (data.codes(time)[0] < 0) & known).any():
        what = f"{asked.who(empty, True)} with missing {in_text(data.label(time))}"
        draft.note(f"Not shown: {what}.")
    code = np.full((asked.people.count, len(visits)), -1, np.int64)
    for i, visit in enumerate(visits):
        code[:, i] = _place(asked, levels, visit.mask, f"at {visit.label}")
    names = [v.label for v in levels]
    return _Steps(names, [v.label for v in visits], data.is_number(value), code)


def _wide(asked: Ask, columns: Sequence[str]) -> _Steps:
    """The same names in the same order for all columns."""
    data = asked.data
    said = next((asked.levels[c] for c in columns if c in asked.levels), None)
    if said is None:
        found = [_levels.in_order(asked, data, c) for c in columns]
        # The longest list decides, because another visit can lack a category.
        names = [v.label for v in max(found, key=len)]
        every = list(dict.fromkeys(v.label for levels in found for v in levels))
        if len(every) > len(names):
            names = sorted(every, key=lambda n: (_levels.severity(n) or 0, natural(n)))
    else:
        found = [levels_of(data, c, {c: said}) for c in columns]
        names = [v.label for v in found[0]]
    code = np.full((asked.people.count, len(columns)), -1, np.int64)
    rows = np.ones(data.count, bool)
    for i, (column, levels) in enumerate(zip(columns, found, strict=True)):
        _check(asked, column, levels, rows)
        at = np.array([names.index(v.label) for v in levels] + [-1], np.int64)
        code[:, i] = at[_place(asked, levels, rows, f"of {column}")]
    number = all(data.is_number(c) for c in columns)
    return _Steps(names, [data.label(c) for c in columns], number, code)


def _check(asked: Ask, name: str, levels: Sequence[Level], seen: Mask) -> None:
    if len(levels) > 10:
        raise InputError(
            f"sankey(): {name} has {len(levels)} values. At most 10 categories can be "
            f'read. Join some: levels={{"{name}": {{"Any": ["A", "B"]}}}}.'
        )
    if not levels:
        raise InputError(f"sankey(): {name} has no value.")
    more = unnamed(asked.data, name, levels) & seen & (asked.rows.subject >= 0)
    if more.any():
        lost = [text_of(v) for v in asked.data.keep(more).codes(name)[1]]
        raise InputError(
            f"levels=: {name} also holds {', '.join(map(repr, lost[:5]))}. Name all "
            "values, because the numbers must add up."
        )


def _place(asked: Ask, levels: Sequence[Level], rows: Mask, at: str) -> Codes:
    """The category of each subject. Two different ones are an error."""
    out = np.full(asked.people.count, -1, np.int64)
    subject = asked.rows.subject
    for i, level in enumerate(levels):
        who = np.unique(subject[rows & level.mask & (subject >= 0)])
        taken = who[out[who] >= 0]
        if len(taken):
            name = _read.subject_names(asked)[int(taken[0])]
            raise InputError(
                f"sankey(): subject {name} has two values {at}, "
                f"{levels[int(out[taken[0]])].label!r} and {level.label!r}. Keep one "
                "with where=."
            )
        out[who] = i
    return out


# ---- drawing


class _Picture:
    """A small figure for each group, on a sheet in points."""

    def __init__(
        self, draft: Draft, steps: _Steps, names: Sequence[str],
        look: Mapping[str, Style], groups: Sequence[tuple[str, Mask]], size: Any,
    ) -> None:  # fmt: skip
        self.draft, self.steps, self.names, self.look = draft, steps, names, look
        self.rows: list[dict[str, Any]] = []
        self.thin = 0
        """Bands without a number."""
        gaps = len(steps.visits) - 1
        whole_width = room(draft) - 2  # a point on each side for the frames
        # So many small figures stand side by side that a band stays long enough.
        fit = int(whole_width // (NODE + 70 * gaps))
        across = max(1, min(len(groups), 3, fit))
        self.width = (whole_width - BETWEEN * (across - 1)) / across
        self.apart = (self.width - NODE) / gaps
        # The first heading begins at its bar, the last one ends there, the others
        # stand over the middle.
        broad = (self.apart + 8) / 1.5 if gaps > 1 else 0.48 * self.width
        self.heads = [
            [t for _, t in Line(v, bold=True).rows(broad)] for v in steps.visits
        ]
        self.deep = max(len(h) for h in self.heads)
        self.over = self.deep * ROW + 5 + SIZE
        """From the top of a small figure to its first bar."""
        if groups[0][0]:
            self.over += 1.6 * ROW
        self.gaps = GAP * (len(names) - 1)
        down = min(-(-len(groups) // across), 2)
        fixed = down * (self.over + self.gaps + BELOW) - BELOW + 2
        good = HIGHER if len(groups) == 1 else HIGH if down == 1 else LOW
        least = fixed + down * (60 if size else good)
        whole = fit_height(draft, least, size)
        self.high = (whole - fixed) / down
        for i, (name, who) in enumerate(groups):
            row, column = divmod(i % (across * down), across)
            if row == column == 0:
                ax = sheet(draft, whole)
            left = 1 + column * (self.width + BETWEEN)
            top = whole - 1 - row * (self.over + self.high + self.gaps + BELOW)
            self._one(ax, name, who, left, top)

    def _one(self, ax: Any, group: str, who: Mask, left: float, top: float) -> None:
        total = int(who.sum())
        if group:
            text = shorter(group, self.width - 60, bold=True) + f" (N = {total})"
            write(ax, text, left, top - ROW / 2, ha="left", weight="bold")
        top -= self.over
        last = len(self.heads) - 1
        for i, lines in enumerate(self.heads):
            align, dx = {0: ("left", 0.0), last: ("right", NODE)}.get(
                i, ("center", NODE / 2)
            )
            first = top + 5 + SIZE + (len(lines) - 0.5) * ROW
            for j, line in enumerate(lines):
                x = left + i * self.apart + dx
                write(ax, line, x, first - j * ROW, ha=align, weight="bold")
        scale = self.high / total if total else 0.0
        edges = [
            self._bars(ax, group, who, i, left + i * self.apart, top, scale)
            for i in range(last + 1)
        ]
        for i in range(last):
            x = left + i * self.apart + NODE
            self._bands(ax, group, who, i, x, edges[i], edges[i + 1], scale)

    def _at(self, visit: int, name: str) -> Mask:
        """Who is in this category at this visit?"""
        names = self.steps.names
        out: Mask = self.steps.code[:, visit] == (
            names.index(name) if name in names else -1
        )
        return out

    def _bars(
        self, ax: Any, group: str, who: Mask, visit: int, x: float, top: float,
        scale: float,
    ) -> dict[str, float]:  # fmt: skip
        """The bars of one visit, from the top. Gives the upper edge of each."""
        from matplotlib.patches import Rectangle

        out = {}
        total = int(who.sum())
        for name in self.names:
            count = int((self._at(visit, name) & who).sum())
            self._row("bar", group, visit, name, count, total)
            out[name] = top
            if not count:
                continue
            high = count * scale
            style = self.look[name]
            bar = Rectangle((x, top - high), NODE, high, **bar_look(style), zorder=3)
            tip = f"{self.steps.visits[visit]}, {name}: {_read.people_text(count)}"
            self.draft.tag(ax.add_patch(bar), "bars", tip)
            self.draft.count("bars", 1)
            look: dict[str, Any] = {"zorder": 5}
            middle = top + 0.55 * SIZE
            if high >= FEW:
                look["color"] = ink_on(style.fill)
                middle = top - high / 2
                if style.hatch:
                    look["bbox"] = {"facecolor": style.fill, "lw": 0, "pad": 0.8}
            size = SIZE if wide(str(count)) < NODE - 2 else SMALL
            write(ax, str(count), x + NODE / 2, middle, size=size, **look)
            top -= high + GAP
        return out

    def _bands(
        self, ax: Any, group: str, who: Mask, visit: int, x: float,
        start: Mapping[str, float], end: Mapping[str, float], scale: float,
    ) -> None:  # fmt: skip
        """From each bar to those of the next visit, in the same order at both ends."""
        start, end = dict(start), dict(end)
        far = x + self.apart - NODE
        for name in self.names:
            here = self._at(visit, name) & who
            for to in self.names:
                count = int((here & self._at(visit + 1, to)).sum())
                self._row("band", group, visit, name, count, int(here.sum()), to)
                if not count:
                    continue
                high = count * scale
                band = _band((x, start[name]), (far, end[to]), high)
                band.set(facecolor=self.look[name].fill, edgecolor=EDGE)
                tip = f"{name} to {to}: {_read.people_text(count)}"
                self.draft.tag(ax.add_patch(band), "bands", tip)
                self.draft.count("bands", 1)
                if high >= FEW:
                    y = start[name] - high / 2
                    write(ax, str(count), x + 4, y, ha="left", zorder=4)
                else:
                    self.thin += 1
                start[name] -= high
                end[to] -= high

    def _row(
        self, part: str, group: str, visit: int, name: str, count: int, of: int,
        to: str | None = None,
    ) -> None:  # fmt: skip
        visits = self.steps.visits
        self.rows.append(
            {
                "part": part, "group": group, "visit": visits[visit], "from": name,
                "next_visit": None if to is None else visits[visit + 1], "to": to,
                "subjects": count, "percent": 100 * count / of if of else None,
            }
        )  # fmt: skip

    def alt(self) -> str:
        """The bars of each visit."""
        parts: dict[str, list[str]] = {}
        for row in self.rows:
            if row["part"] == "bar" and row["subjects"]:
                head = ", ".join(t for t in (row["group"], row["visit"]) if t)
                parts.setdefault(head, []).append(f"{row['from']} {row['subjects']}")
        text = "; ".join(f"{k}: {', '.join(v)}" for k, v in parts.items())
        return f"Categories from visit to visit. {text}"


def _band(start: tuple[float, float], end: tuple[float, float], high: float) -> Any:
    """A band with soft bends. ``start``, ``end``: its upper corners."""
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path

    (x0, y0), (x1, y1) = start, end
    middle = (x0 + x1) / 2
    corners = [
        (x0, y0), (middle, y0), (middle, y1), (x1, y1), (x1, y1 - high),
        (middle, y1 - high), (middle, y0 - high), (x0, y0 - high), (x0, y0),
    ]  # fmt: skip
    bend = [Path.CURVE4] * 3
    steps = [Path.MOVETO, *bend, Path.LINETO, *bend, Path.CLOSEPOLY]
    return PathPatch(Path(corners, steps), lw=0.25, alpha=0.55, zorder=2)
