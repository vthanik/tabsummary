"""How many sets of subjects overlap: a bar for each combination, dots below it."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._data import Mask
from .._errors import InputError
from .._groups import many
from .._order import turned
from . import _read, _rows
from ._colors import EDGE, INK, styles
from ._layout import Layout, Page, TooSmall
from ._measure import Font, Line, width
from ._parts import parts_of
from ._sets import Sets, groups_of, read_sets
from ._sheet import Sheet, empty
from ._spec import Entry, Labels, Spec
from .figure import Figure, of_study

HIGH = 15.0
"""Height of the bars of the combinations, in letters."""
ABOVE = "Subjects in exactly these sets"
BESIDE = "Subjects in the set"
BLUE = "#7F92AD"
"""All bars, if there are no groups."""
Kind = tuple[bool, ...]


@of_study
def upset(
    data: IntoDataFrame | None = None,
    sets: str | Sequence[str] | Mapping[str, Any] | None = None,
    *,
    top: int = 20,
    sort: str | Sequence[str] | None = None,
    ascending: bool | Sequence[bool] | None = None,
    id: str | None = None,
    one_row_per_subject: bool = False,
    by: str | Sequence[str] | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    pages: str | Sequence[str] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw an UpSet plot of the combinations of several sets of subjects.

    Each subject is counted in one column, the one with a dot for each of its sets. The
    largest combination comes first. With ``by``, the bars are divided by group. For two
    or three sets, `venn` is easier to read.

    To change a part, call the method with its name: ``.bars(color="gray")``,
    ``.group("Placebo", color="gray")``, ``.stripes(visible=False)``.

    Args:
        data: Data frame with one row for each subject, or several, such as one for each
            adverse event. With several rows, ``id`` is required.
        sets: The sets, from 2 to 40: a variable whose values are the sets, for example
            ``sets="symptom"``, a list of variables with yes and no, or a condition for
            each set, for example ``sets={"Smokers": {"smoker": "yes"}}``.
        top: Number of combinations to show, from 1 to 60, the largest first, for
            example ``top=6``. A note counts the others and their subjects.
        sort: Order of the combinations from left to right: ``"frequency"``, the largest
            first, or ``"sets"``, by the number of their sets, those with one set first.
            A list such as ``["sets", "frequency"]`` has both. Default: ``"frequency"``.
        ascending: Direction of ``sort``. ``True``: smallest number first. It does not
            change which combinations ``top`` chooses.
        id: Variable that identifies the subject, for example ``id="patient"``.
        one_row_per_subject: ``True`` in place of ``id``, if each row of the data is one
            subject and no variable identifies the subject.
        by: Variable with the groups, for example ``by="arm"``.
        where: Selects rows, for example ``where={"country": "France"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Selection, order and names of the sets and groups, for example
            ``levels={"symptom": ["Rash", "Cough"]}``.
        labels: Labels for your variables, for example ``labels={"arm": "Treatment"}``.

    Returns:
        A `Figure`. ``.numbers`` has a row for each part of each bar.

    Raises:
        InputError: A variable, a group or a value does not exist, or the values of
            ``sets`` cannot overlap.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> effects = pd.DataFrame({
        ...     "id": [1, 1, 2, 3, 4], "what": ["Rash", "Cough", "Rash", "Rash", "Pain"]
        ... })
        >>> plot = ts.plot.upset(effects, "what", id="id")
        >>> plot.numbers.query("part == 'combination'")["subjects"].tolist()
        [2, 1, 1]
    """
    data, sets = _read.split_first(data, sets)
    if isinstance(top, bool) or not isinstance(top, int) or not 1 <= top <= 60:
        raise InputError(f"top=: write a number from 1 to 60, not {top!r}.")
    order = _rows.rules(sort, ascending, "frequency", ("frequency", "sets"))
    words = {
        "id": id, "by": by, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels,
        "one_row_per_subject": one_row_per_subject,
    }  # fmt: skip
    asked = _read.question("upset", data, words, counts=True)
    notes = [*asked.people.notes]
    found = read_sets(asked, sets, notes)
    if len(found.names) > 40:
        raise InputError(
            f"upset(): {len(found.names)} sets are too many for one figure. Choose "
            "some with where= or levels=."
        )
    groups = groups_of(asked)
    if not groups:
        raise InputError("upset(): there is no group in by=.")
    chart = _Chart(_by_size(found, groups), groups, order)
    chart.count(top, notes)
    names = [name for name, _ in groups if name]
    split = _read.group_split(asked)
    title = split.label if split else ""
    chart.look = {
        name: {"color": s.fill, "hatch": s.hatch, "edgecolor": EDGE}
        for name, s in styles(names, places=asked.people.places).items()
    } or {"": {"color": BLUE, "edgecolor": EDGE}}
    return Figure._of(
        Spec(
            "upset", parts_of("upset"), (), groups=tuple(names), notes=tuple(notes),
            entries=tuple(
                Entry(f"{g} (N = {who.sum()})", "bars", g, chart.look[g], said=True)
                for g, who in groups if g
            ),
            legend_title="" if title == " and ".join(asked.people.by) else title,
            alt=chart.alt(), numbers=tuple(chart.rows), data=asked.data,
            statistics=tuple(chart.statistics()),
            named="", sheet=chart.page, labels=Labels(of=chart.whole()),
        )
    )  # fmt: skip


def _by_size(sets: Sets, groups: Sequence[tuple[str, Mask]]) -> Sets:
    """The largest set first, if the user has not chosen an order."""
    if sets.ordered:
        return sets
    who = np.any([w for _, w in groups], axis=0)
    order = np.argsort([-n for n in sets.sizes(who)], kind="stable")
    return Sets([sets.names[i] for i in order], sets.inside[:, order], False)


@dataclass
class _Chart:
    sets: Sets
    groups: Sequence[tuple[str, Mask]]
    order: _rows.Rules
    kinds: list[Kind] = field(default_factory=list)
    """The combinations that get a bar, from left to right."""
    counts: dict[str, list[int]] = field(default_factory=dict)
    """By group: the subjects in each of them."""
    sizes: dict[str, list[int]] = field(default_factory=dict)
    """By group: the subjects in each set."""
    rows: list[dict[str, Any]] = field(default_factory=list)
    look: dict[str, dict[str, Any]] = field(default_factory=dict)

    def count(self, most: int, notes: list[str]) -> None:
        everybody = np.any([who for _, who in self.groups], axis=0)
        found = self.sets.combinations(everybody)
        if none := found.pop((False,) * len(self.sets.names), 0):
            verb = "is" if none == 1 else "are"
            notes.append(f"{_read.people_text(none)} {verb} in none of these sets.")
        order = sorted(found, key=lambda k: (-found[k], sum(k), [not v for v in k]))

        def place(kind: Kind) -> list[Any]:
            return [
                turned(found[kind], up is True) if word == "frequency"
                else turned(sum(kind), up is not False) for word, up in self.order
            ]  # fmt: skip

        self.kinds = sorted(order[:most], key=place)
        if rest := order[most:]:
            people = _read.people_text(sum(found[k] for k in rest))
            more = many(len(rest), "more combination")
            notes.append(f"Not shown: {more} with {people}.")
        for name, who in self.groups:
            own = self.sets.combinations(who)
            self.counts[name] = [own.get(k, 0) for k in self.kinds]
            self.sizes[name] = self.sets.sizes(who)
        kinds = [self.sets.text(k) for k in self.kinds]
        for part, names, counts in (
            ("combination", kinds, self.counts), ("set", self.sets.names, self.sizes),
        ):  # fmt: skip
            self.rows += [
                {"part": part, "sets": text, "group": group, "subjects": n}
                for group, _ in self.groups
                for text, n in zip(names, counts[group], strict=True)
            ]

    def statistics(self) -> list[dict[str, Any]]:
        """The rows of ``.results``. ``group=""``: all groups, as the figure prints."""
        whole = {g: int(who.sum()) for g, who in self.groups}
        rows, every = list(self.rows), dict[tuple[str, str], int]()
        for r in self.rows:
            key = r["part"], r["sets"]
            every[key] = every.get(key, 0) + r["subjects"]
        if len(whole) > 1:
            whole[""] = sum(whole.values())
            rows += [{"part": p, "sets": s, "group": "", "subjects": n}
                     for (p, s), n in every.items()]  # fmt: skip
        return [
            {k: r[k] for k in ("part", "sets", "group")} | {"statistic": k, "value": v}
            for r in rows
            for k, v in (("n", float(r["subjects"])),
                         ("percent", 100 * r["subjects"] / whole[r["group"]]
                          if whole[r["group"]] else None))
        ]  # fmt: skip

    def whole(self) -> str:
        """What 100% of a label is."""
        if len(self.groups) > 1:
            return "the subjects of all groups shown"
        return _read.people_text(int(self.groups[0][1].sum()))

    def alt(self) -> str:
        whole = np.sum([*self.counts.values()], axis=0)
        pairs = zip(self.kinds[:5], whole, strict=False)
        first = "; ".join(f"{self.sets.text(k)}: {int(n)}" for k, n in pairs)
        rule, up = self.order[0]
        usual = ", the largest first" * (rule == "frequency" and up is not True)
        what = f"Combinations of {len(self.sets.names)} sets{usual}. "
        return what + (first or "No values")

    # ---- the picture

    def page(self, layout: Layout, wide: float, room: float | None) -> Page:
        if not self.kinds:
            return empty(layout, wide, room)
        self.layout, looks = layout, layout.looks
        self.sheet = Sheet(layout, wide)
        f, self.font = looks.base().size, looks.font("data_labels")
        self.seen = [g for g, _ in self.groups if looks.visible("bars", g)]
        heads, names = looks.font("axis_labels"), looks.font("tick_labels")

        # From left to right: the sizes, the names, the combinations.
        shown = looks.visible("axis_labels")
        side = max(min(8 * f, 0.16 * wide), 4.5 * f)
        beside = layout.lines(BESIDE, heads, side) if shown else []
        side = max(side, 0.0, *(width(v, heads) for v in beside))
        labels = looks.visible("tick_labels")
        rows = [
            layout.lines(n, names, min(24 * f, 0.36 * wide)) if labels else []
            for n in self.sets.names
        ]
        most = max((width(v, names) for lines in rows for v in lines), default=0.0)
        left = side + 0.9 * f + most + 1.2 * f
        slot = min((wide - left) / len(self.kinds), 3.75 * f)
        least = max(1.15 * self.font.size, 0.7 * f)
        if slot < least:
            raise TooSmall(
                f"{many(len(self.kinds), 'combination')} have no room beside each "
                "other; top= shows fewer", (least - slot) * len(self.kinds) * 1.2,
            )  # fmt: skip

        # From top to bottom.
        above = layout.lines(ABOVE, heads, wide - left) if shown else []
        total = np.sum([self.counts[g] for g in self.seen or self.counts], axis=0)
        self.people = sum(int(who.sum()) for g, who in self.groups
                          if g in (self.seen or self.counts))  # fmt: skip
        texts = [self._text(int(n)) for n in total]
        broad = max(width(t, self.font) for t in texts)
        turned = broad > slot - 1
        over = 0.4 * f + (broad if turned else self.font.size)
        over += heads.line * len(above) + (0.3 * f if above else 0)
        lanes = [max(1.8 * f, names.line * len(v) + 0.5 * f) for v in rows]
        fixed = over + 0.8 * f + sum(lanes)
        high = HIGH * f if room is None else room - fixed
        if high < max(4 * f, heads.line * len(beside)):
            raise TooSmall("the bars have no room", more_height=5 * f - high)
        self.sheet.out.height = top = fixed + high
        for i, line in enumerate(above):
            self.sheet.write(line, heads, left, top - (i + 0.5) * heads.line,
                             "axis_labels")  # fmt: skip
        base = top - over - high
        self.columns(left, slot, base, high, turned, texts, total)
        y, places = base - 0.8 * f, []
        for i, line in enumerate(beside):
            up = y + 0.3 * f + (len(beside) - i - 0.5) * heads.line
            self.sheet.write(line, heads, side, up, "axis_labels", "right")
        for i, lane in enumerate(lanes):
            self.lane(i, rows[i], names, side, 0.9 * f, y - lane, lane)
            places.append(y - lane / 2)
            y -= lane
        self.dots(left, slot, places, min(0.8 * f, 0.8 * slot))
        return self.sheet.out

    def columns(
        self, left: float, slot: float, base: float, high: float, turned: bool,
        texts: Sequence[Line], total: Any,
    ) -> None:  # fmt: skip
        """The bar of each combination, and its number."""
        scale = high / max(1, *total)
        for i, kind in enumerate(self.kinds):
            y, x = base, left + (i + 0.5) * slot
            for group in self.seen:
                n = self.counts[group][i]
                self.bar(group, n, self.sets.text(kind), x - 0.34 * slot, y,
                         0.68 * slot, n * scale)  # fmt: skip
                y += n * scale
            if turned:
                self.number(texts[i], x, y + 3, "left", 90)
            else:
                self.number(texts[i], x, y + 0.3 * self.font.size + 2, "center")

    def lane(
        self, i: int, lines: Sequence[Line], font: Font, side: float, air: float,
        low: float, high: float,
    ) -> None:  # fmt: skip
        """The row of a set: a bar for its size, and its name."""
        if i % 2:
            wide = self.sheet.out.width
            at = np.array([(0, low), (wide, low), (wide, low + high), (0, low + high)])
            self.sheet.shape("stripes", at, "", {})
        whole = [sum(self.sizes[g][k] for g in self.seen or self.sizes)
                 for k in range(len(self.sets.names))]  # fmt: skip
        texts = [self._text(n) for n in whole]
        room = side - 3 - max(width(t, self.font) for t in texts)
        scale, x, y = room / max(1, *whole), side, low + high / 2
        thick = 1.2 * self.font.size
        for group in self.seen:
            n = self.sizes[group][i]
            x -= n * scale
            self.bar(group, n, self.sets.names[i], x, y - thick / 2, n * scale, thick)
        self.number(texts[i], x - 3, y, "right")
        for k, line in enumerate(lines):
            up = y + ((len(lines) - 1) / 2 - k) * font.line
            self.sheet.write(line, font, side + air, up, "tick_labels")

    def bar(
        self, group: str, n: int, sets: str, x: float, y: float, wide: float,
        high: float,
    ) -> None:  # fmt: skip
        if n:
            at = np.array([(x, y), (x + wide, y), (x + wide, y + high), (x, y + high)])
            tip = f"{sets}: {_read.people_text(n)}"
            tip = f"{group}, {tip}" if group else tip
            self.sheet.shape("bars", at, group, self.look[group], tip)

    def _text(self, n: int) -> Line:
        return self.layout.lines(self.layout.label(n, self.people), self.font)[0]

    def number(
        self, line: Line, x: float, y: float, align: str, turn: float = 0.0
    ) -> None:
        if self.sheet.looks.visible("data_labels"):
            self.sheet.write(line, self.font, x, y, "data_labels", align, turn)

    def dots(
        self, left: float, slot: float, places: Sequence[float], size: float
    ) -> None:
        """A dot for each set of a combination, and a line that connects them."""
        full, not_in = [], []
        for i, kind in enumerate(self.kinds):
            x = left + (i + 0.5) * slot
            inside = [y for y, yes in zip(places, kind, strict=True) if yes]
            full += [(x, y) for y in inside]
            not_in += [(x, y) for y in places if y not in inside]
            self.sheet.line("lines", [(x, inside[0]), (x, inside[-1])],
                            {"color": INK, "linewidth": 1.3})  # fmt: skip
        own = {"color": INK, "marker": "o", "markersize": size}
        self.sheet.points("points", not_in, {**own, "tint": 0.82})
        self.sheet.points("points", full, own)
