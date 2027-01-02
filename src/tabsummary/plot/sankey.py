"""How subjects move from one category to another, visit by visit."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Codes, Floats, Mask, text_of
from .._errors import InputError
from .._groups import Level, levels_of, many, natural, unnamed
from . import _levels, _read
from ._base import spread
from ._colors import EDGE
from ._layout import Layout, NoRoom, Page, TooSmall
from ._measure import Font, Line, width
from ._parts import parts_of
from ._sets import groups_of
from ._sheet import Sheet, empty
from ._spec import Entry, Labels, Panel, Spec
from .figure import Figure, of_study

MISSING = "Missing"
GRAY = "#E9EBEE"
HIGH = {1: 26.0, 2: 19.0, 3: 12.5}
"""Height of all bars of a visit in letters: for one plot, for several beside each
other, and for more than one line of them. So a figure fits into a report."""


@of_study
def sankey(
    data: IntoDataFrame | None = None,
    value: str | Sequence[str] | None = None,
    *,
    x: str | None = None,
    id: str | None = None,
    one_row_per_subject: bool = False,
    by: str | Sequence[str] | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    pages: str | Sequence[str] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a Sankey diagram: how subjects move between categories over visits.

    A bar is a category at a visit. A band is the subjects who go from this category to
    the same or another one at the next visit. Subjects without a value are shown as
    "Missing", so every visit has the same total.

    To change a part, call the method with its name: ``.group("CR", color="green")``,
    ``.bands(alpha=0.3)``, ``.legend("right")``.

    Args:
        data: Data frame with one row for each subject and visit, or one row for each
            subject with a variable for each visit.
        value: Variable with the category, for example ``"response"``, or a list with a
            variable for each visit, for example ``["before", "after"]``. At most 10
            categories; combine some with ``levels`` if there are more.
        x: Variable with the visit, for example ``x="month"``. Required if ``value`` is
            one variable. The figure shows 2 to 8 visits; select them in ``levels``.
        id: Variable that identifies the subject, for example ``id="patient"``.
        one_row_per_subject: ``True`` in place of ``id``, if each row of the data is one
            subject and no variable identifies the subject.
        by: Variable with the groups, for example ``by="arm"``. Each group has its own
            plot.
        where: Selects rows, for example ``where={"country": "France"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``. Those
            without any row are then shown as "Missing".
        levels: Selection, order and names of the visits, categories and groups, for
            example ``levels={"month": {"Month 2": 2, "Month 6": 6}}``.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a plot for all subjects, for example ``"All patients"``.
        labels: Labels for your variables, for example
            ``{"response": "Best response"}``.

    Returns:
        A `Figure`. ``.numbers`` has a row for each bar and each band.

    Raises:
        InputError: A variable, a group or a value does not exist, or a subject has two
            categories at one visit.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> grades = pd.DataFrame({
        ...     "start": ["Low", "Low", "High", "High"],
        ...     "end": ["Low", "High", "Low", None],
        ... })
        >>> plot = ts.plot.sankey(grades, ["start", "end"], one_row_per_subject=True)
        >>> plot.numbers.query("part == 'band' and subjects > 0")["to"].tolist()
        ['Low', 'Missing', 'High', 'Low']
    """
    data, value = _read.split_first(data, value)
    words = {
        "id": id, "by": by, "where": where, "subject_data": subject_data,
        "levels": levels, "total": total, "labels": labels,
        "one_row_per_subject": one_row_per_subject,
    }  # fmt: skip
    asked = _read.question("sankey", data, words, counts=True)
    notes = [*asked.people.notes]
    steps = _steps(asked, value, x, notes)
    groups = groups_of(asked)
    if not groups:
        raise InputError("sankey(): there is no group in by=.")
    everybody = np.any([who for _, who in groups], axis=0)
    columns = [value] if isinstance(value, str) else value
    if not any(c in asked.levels for c in columns or ()):
        steps = _that_occur(steps, everybody)
    if len(groups) > 1:
        notes.append("Full height = 100% of each group.")
    if (steps.code[everybody] < 0).any() and steps.names:
        steps = replace(steps, names=[*steps.names, MISSING])
        notes.append(f"{MISSING} = no value at this visit.")
    title = asked.data.labels.get(value, "") if isinstance(value, str) else ""
    rows = _numbers(steps, groups)
    picture = _Picture(steps, groups, rows, title)
    return Figure._of(
        Spec(
            "sankey", parts_of("sankey"),
            tuple(Panel(name, size=f"(N = {int(who.sum())})") for name, who in groups),
            groups=tuple(steps.names), notes=tuple(notes), alt=_alt(rows),
            entries=tuple(
                Entry(n, "bars", n, picture.look[n], said=True) for n in steps.names
            ),
            numbers=tuple(rows), statistics=tuple(_statistics(rows)), data=asked.data,
            legend_title=title, named="bars", sheet=picture.page,
            labels=Labels(of=_whole(groups)),
        )
    )  # fmt: skip


def _whole(groups: Sequence[tuple[str, Mask]]) -> str:
    """What 100% of the labels is."""
    every = "all subjects of the group"
    if len(groups) == 1:
        every = _read.people_text(int(groups[0][1].sum()))
    return f"{every}. In a band: of the bar at its left"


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

    def at(self, visit: int, name: str) -> Mask:
        """Who is in this category at this visit?"""
        place = -1 if name == MISSING else self.names.index(name)
        out: Mask = self.code[:, visit] == place
        return out


def _steps(asked: Ask, value: Any, x: str | None, notes: list[str]) -> _Steps:
    if value is None:
        raise InputError(
            "sankey(): name the variable with the category and x=, or a list of "
            'variables, ["before", "after"].'
        )
    if isinstance(value, str):
        asked.data.need(value, "value")
        if x is None:
            raise InputError(
                f"sankey(): when was {value} measured? Name the variable with x=, or "
                "write a list of variables, one for each visit."
            )
        return _long(asked, value, x, notes)
    if x is not None:
        raise InputError("x=: has no meaning with a list of variables.")
    if not isinstance(value, list | tuple) or not 2 <= len(value) <= 8:
        raise InputError("sankey(): write 2 to 8 variables, one for each visit.")
    for name in value:
        asked.data.need(name, "value")
    if len(set(value)) < len(value):
        raise InputError("sankey(): a variable is listed twice.")
    return _wide(asked, [*value])


def _that_occur(steps: _Steps, everybody: Mask) -> _Steps:
    """Without the categories that nobody has, for example at the chosen visits."""
    codes = steps.code[everybody]
    keep = [i for i in range(len(steps.names)) if (codes == i).any()]
    place = np.full(len(steps.names) + 1, -1, np.int64)  # the last one is for -1
    place[keep] = range(len(keep))
    names = [steps.names[i] for i in keep]
    return replace(steps, names=names, code=place[steps.code])


def _long(asked: Ask, value: str, x: str, notes: list[str]) -> _Steps:
    data = asked.data
    if asked.people.id is None:
        raise InputError("sankey(): name the variable with the subject, id=.")
    visits = _read.values_in_order(asked, data, data.need(x, "x="))
    if not 2 <= len(visits) <= 8:
        raise InputError(
            f"x=: {x} has {many(len(visits), 'value')}. A figure with 2 to 8 visits "
            f'can be read. Choose them: levels={{"{x}": [...]}}.'
        )
    levels = _levels.in_order(asked, data, value)
    _check(asked, value, levels, np.any([v.mask for v in visits], axis=0))
    known = asked.rows.subject >= 0
    if (gone := (data.codes(x)[0] < 0) & known).any():
        what = f"{asked.who(gone, True)} with missing {_read.in_text(data.label(x))}"
        notes.append(f"Not shown: {what}.")
    code = np.full((asked.people.count, len(visits)), -1, np.int64)
    for i, visit in enumerate(visits):
        code[:, i] = _place(asked, levels, visit.mask, f"at {visit.label}")
    names = [v.label for v in levels]
    return _Steps(names, [v.label for v in visits], data.is_number(value), code)


def _wide(asked: Ask, columns: Sequence[str]) -> _Steps:
    """The same names in the same order for all variables."""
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
            f'read. Combine some: levels={{"{name}": {{"Any": ["A", "B"]}}}}.'
        )
    more = unnamed(asked.data, name, levels) & seen & (asked.rows.subject >= 0)
    if levels and more.any():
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


# ---- the numbers


def _numbers(steps: _Steps, groups: Sequence[tuple[str, Mask]]) -> list[dict[str, Any]]:
    """A row for each bar, and for each band the percent of its category."""
    out = []
    for group, who in groups:
        bands = []
        for i, visit in enumerate(steps.visits):
            after = [*steps.visits, None][i + 1]
            for name in steps.names:
                here = steps.at(i, name) & who
                row = {"part": "bar", "group": group, "visit": visit, "from": name,
                       "next_visit": None, "to": None}  # fmt: skip
                out.append(row | _count(here, who))
                for to in steps.names if after is not None else ():
                    both = here & steps.at(i + 1, to)
                    own = {"part": "band", "next_visit": after, "to": to}
                    bands.append(row | own | _count(both, here))
        out += bands
    return out


def _count(who: Mask, of: Mask) -> dict[str, Any]:
    n, whole = int(who.sum()), int(of.sum())
    return {"subjects": n, "percent": 100 * n / whole if whole else None}


def _statistics(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [
        {k: v for k, v in row.items() if k not in ("subjects", "percent")}
        | {"statistic": name, "value": None if row[key] is None else float(row[key])}
        for row in rows for name, key in (("n", "subjects"), ("percent", "percent"))
    ]  # fmt: skip


def _alt(rows: Sequence[Mapping[str, Any]]) -> str:
    """The bars of each visit."""
    parts: dict[str, list[str]] = {}
    for row in rows:
        if row["part"] == "bar" and row["subjects"]:
            head = ", ".join(t for t in (row["group"], row["visit"]) if t)
            parts.setdefault(head, []).append(f"{row['from']} {row['subjects']}")
    text = "; ".join(f"{k}: {', '.join(v)}" for k, v in parts.items())
    return f"Categories from visit to visit. {text or 'No values'}"


# ---- the picture


class _Picture:
    """A plot for each group."""

    def __init__(
        self, steps: _Steps, groups: Sequence[tuple[str, Mask]],
        rows: Sequence[Mapping[str, Any]], title: str,
    ) -> None:  # fmt: skip
        self.steps, self.title = steps, title
        self.groups = [(name, int(who.sum())) for name, who in groups]
        self.people = dict(self.groups)
        self.count = {
            (r["group"], r["visit"], r["from"], r["to"]): r["subjects"] for r in rows
        }
        known = [n for n in steps.names if n != MISSING]
        split = _read.Split("", "", known, steps.code[:, 0], steps.number)
        look = _levels.styles_of(_levels.kind_of(split), known)
        edge = {"edgecolor": EDGE, "linewidth": 0.6}
        self.look: dict[str, dict[str, Any]] = {
            n: {"color": s.fill, "hatch": s.hatch, **edge} for n, s in look.items()
        }
        if MISSING in steps.names:
            self.look[MISSING] = {"color": GRAY, "hatch": "", **edge}

    def page(self, layout: Layout, wide: float, room: float | None) -> Page:
        names, visits = self.steps.names, self.steps.visits
        if not names or not any(n for _, n in self.groups):
            return empty(layout, wide, room)
        self.layout, self.looks = layout, layout.looks
        self.sheet = Sheet(layout, wide)
        self.thin = 0  # bands without a number
        self.shown = [n for n in names if self.looks.visible("bars", n)
                      or self.looks.visible("bands", n)]  # fmt: skip
        f = self.looks.base().size
        self.font = self.looks.font("data_labels")
        self.gap = max(1.25 * f, 1.1 * self.font.size)
        self.texts = {
            (group, visit, name, to): layout.label(
                n, self.people[group] if to is None else
                self.count[group, visit, name, None], name, group)
            for (group, visit, name, to), n in self.count.items()
        }  # fmt: skip
        bars, bands = (
            max((width(t, self.font) for k, t in self.texts.items()
                 if self.count[k] and (k[3] is None) is bar), default=0.0)
            for bar in (True, False)
        )  # fmt: skip
        self.node = max(2.9 * f, bars + 4)

        # From left to right.
        beside, after = self._names(wide) if layout.lines_named else ({}, 0.0)
        gaps, between = len(visits) - 1, 3.2 * f
        short = max(4 * f, bands + 8)  # of a band with its number
        long = max(8.8 * f, self.node + short)
        fit = int((wide + between) // (self.node + after + long * gaps + between))
        across = layout.across or max(1, min(3, fit))
        across = min(across, len(self.groups))
        self.wide = (wide - between * (across - 1)) / across
        self.apart = (self.wide - 1 - after - self.node) / gaps
        if (free := self.apart - self.node - short) < 0:
            raise TooSmall("the bands have no room between the visits",
                           -free * gaps * across)  # fmt: skip

        # From top to bottom.
        top = self.looks.font("tick_labels")
        space = self.apart / 1.5 if gaps > 1 else 0.48 * self.wide
        shown = self.looks.visible("tick_labels")
        heads = [layout.lines(v, top, space) if shown else [] for v in visits]
        self.deep = deep = max(map(len, heads)) * top.line
        self.above = deep + 0.6 * f + 0.95 * self.font.size
        title = self.looks.font("panel_labels")
        named = self.looks.visible("panel_labels") and self.groups[0][0]
        panels = [Panel(n, size=f"(N = {many})") for n, many in self.groups]
        said = [
            layout.lines(layout._heading_of(p), title, self.wide) if named else []
            for p in panels
        ]
        titles = max(map(len, said)) * title.line + (3 if named else 0)
        down = -(-len(self.groups) // across)
        full = max(sum(1 for n in self.shown if self.count[g, v, n, None]) - 1
                   for g, _ in self.groups for v in visits)  # fmt: skip
        air = 1.75 * f * (down - 1)
        fixed = down * (titles + self.above + self.gap * max(full, 0)) + air + 1
        if beside:  # below the middle of a low bar stands half a name
            fixed += self.name.line / 2
        good = HIGH[3 if down > 1 else min(across, 2)] * f
        high = good if room is None else (room - fixed) / down
        if high < 7.5 * f - 0.01:
            raise TooSmall("the bars have no room below each other",
                           more_height=(7.5 * f - high) * down)  # fmt: skip
        self.sheet.out.height = room or fixed + down * high
        step = titles + self.above + self.gap * max(full, 0) + high + 1.75 * f
        for i, (group, total) in enumerate(self.groups):
            row, column = divmod(i, across)
            left = 0.5 + column * (self.wide + between)
            y = self.sheet.out.height - row * step
            for j, line in enumerate(said[i]):
                x = left + layout._shift(self.wide - width(line, title))
                self.sheet.write(line, title, x, y - (j + 0.5) * title.line,
                                 "panel_labels", panel=group)  # fmt: skip
            y -= titles
            self._heads(heads, top, left, y - deep, group)
            y -= self.above
            edges = self._group(group, high / total if total else 0.0, left, y)
            if beside:
                self._write_names(beside, left + self.wide - after + 4, edges)
        if self.thin:
            verb = "is" if self.thin == 1 else "are"
            text = f"{many(self.thin, 'band')} {verb} too thin to be labeled."
            self.sheet.out.notes = (text,)
        return self.sheet.out

    def _heads(
        self, heads: Sequence[Sequence[Line]], font: Font, left: float, low: float,
        group: str,
    ) -> None:  # fmt: skip
        """Over the middle of its bars, and not beyond the plot."""
        for i, lines in enumerate(heads):
            for j, line in enumerate(lines):
                half = width(line, font) / 2
                x = left + i * self.apart + self.node / 2
                x = min(max(x, left + half), left + self.wide - 1 - half)
                y = low + (len(lines) - j - 0.5) * font.line
                self.sheet.write(line, font, x, y, "tick_labels", "center",
                                 panel=group)  # fmt: skip

    # ---- the names beside the last bars

    def _names(self, wide: float) -> tuple[dict[str, list[Line]], float]:
        """The lines of each name, and their width. The title of the legend is above.

        A category without a bar at the last visit has no place for its name.
        """
        self.name = self.looks.font("legend", own={"bold": True})
        self.head = self.layout.lines(self.title, replace(self.name, bold=False))
        last = self.steps.visits[-1]
        if len(self.groups) > 1 or not all(
            self.count[self.groups[0][0], last, n, None] for n in self.shown
        ):
            raise NoRoom
        out = {n: self.layout.lines(n, self.name, 0.2 * wide) for n in self.shown}
        every = [*self.head, *(line for lines in out.values() for line in lines)]
        return out, 5 + max(width(line, self.name) for line in every)

    def _write_names(
        self, beside: Mapping[str, Sequence[Line]], x: float,
        bars: Mapping[str, tuple[float, float]],
    ) -> None:  # fmt: skip
        names = [*beside]
        wants = [(bars[n][0] + bars[n][1]) / 2 for n in names]
        sizes = [len(beside[n]) * self.name.line for n in names]
        places = spread(wants, sizes)
        for name, want, place, size in zip(names, wants, places, sizes, strict=True):
            high = bars[name][0] - bars[name][1]
            low, top = place - size / 2, place + size / 2
            if abs(place - want) > max(high, self.gap) / 2 or low < 0 or (
                top > self.sheet.out.height
            ):  # fmt: skip
                raise NoRoom
            for i, line in enumerate(beside[name]):
                y = top - (i + 0.5) * self.name.line
                self.sheet.write(line, self.name, x, y, "legend")
        first = places[0] + sizes[0] / 2 + self.name.line * len(self.head)
        if self.head and first > bars[names[0]][0] + self.above - self.deep:
            raise NoRoom
        for i, line in enumerate(self.head):
            y = first - (i + 0.5) * self.name.line
            self.sheet.write(line, replace(self.name, bold=False), x, y, "legend")

    # ---- one plot

    def _group(
        self, group: str, scale: float, left: float, top: float
    ) -> dict[str, tuple[float, float]]:
        """Gives the upper and the lower edge of each bar at the last visit."""
        visits = self.steps.visits
        edges: list[dict[str, tuple[float, float]]] = []
        for visit in visits:
            y, own = top, {}
            for name in self.shown:
                if count := self.count[group, visit, name, None]:
                    own[name] = (y, y - count * scale)
                    y -= count * scale + self.gap
            edges.append(own)
        for i, visit in enumerate(visits[:-1]):
            x = left + i * self.apart + self.node
            self._bands(group, visit, x, edges[i], edges[i + 1], scale)
        for i, visit in enumerate(visits):
            self._bars(group, visit, left + i * self.apart, edges[i])
        return edges[-1]

    def _number(
        self, font: Font, group: str, visit: str, name: str, to: str | None = None
    ) -> Line:
        return self.layout.lines(self.texts[group, visit, name, to], font)[0]

    def _bars(
        self, group: str, visit: str, x: float, edges: Mapping[str, tuple[float, float]]
    ) -> None:
        for name, (top, low) in edges.items():
            count = self.count[group, visit, name, None]
            at = np.array([(x, low), (x + self.node, low), (x + self.node, top),
                           (x, top)])  # fmt: skip
            tip = f"{visit}, {name}: {_read.people_text(count)}"
            own = self.look[name]
            self.sheet.shape("bars", at, name, own, tip, group)
            if not self.looks.visible("data_labels", name, group):
                continue
            font = self.looks.font("data_labels", name, group)
            line = self._number(font, group, visit, name)
            half, middle = x + self.node / 2, (top + low) / 2
            if top - low >= 1.05 * font.size and self.looks.visible("bars", name):
                look = self.looks.look("bars", name, group, own=own)
                self.sheet.write_on(look, line, font, half, middle, group)
            else:  # above it, where the gap is
                y = top + 0.55 * font.size
                self.sheet.write(line, font, half, y, "data_labels", "center",
                                 panel=group)  # fmt: skip

    def _bands(
        self, group: str, visit: str, x: float,
        starts: Mapping[str, tuple[float, float]],
        ends: Mapping[str, tuple[float, float]], scale: float,
    ) -> None:  # fmt: skip
        """To the bars of the next visit, in the same order at both ends."""
        far = x + self.apart - self.node
        into = {name: top for name, (top, _) in ends.items()}
        for name, (start, _) in starts.items():
            own = {**self.look[name], "hatch": "", "alpha": 0.55, "linewidth": 0.25}
            for to in into:
                if not (count := self.count[group, visit, name, to]):
                    continue
                high = count * scale
                at = _band((x, start), (far, into[to]), high)
                tip = f"{name} to {to}: {_read.people_text(count)}"
                self.sheet.shape("bands", at, name, own, tip, group)
                font = self.looks.font("data_labels", name, group)
                if self.looks.visible("bands", name, group) and self.looks.visible(
                    "data_labels", name, group
                ):
                    if high >= 1.05 * font.size:
                        line = self._number(font, group, visit, name, to)
                        look = self.looks.look("bands", name, group, own=own)
                        self.sheet.write(line, self.sheet.on(font, look), x + 4,
                                         start - high / 2, "data_labels",
                                         panel=group)  # fmt: skip
                    else:
                        self.thin += 1
                start -= high
                into[to] -= high


def _band(start: tuple[float, float], end: tuple[float, float], high: float) -> Floats:
    """A band with soft bends. ``start``, ``end``: its upper corners."""
    t = np.linspace(0, 1, 33)
    x = start[0] + (end[0] - start[0]) * (1.5 * t * (1 - t) + t**3)
    y = start[1] + (end[1] - start[1]) * (3 * t**2 - 2 * t**3)
    upper = np.column_stack([x, y])
    return np.concatenate([upper, upper[::-1] - np.array([0.0, high])])
