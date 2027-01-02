"""Two groups back to back: how many subjects of each have which event."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._errors import InputError, one_of
from .._groups import SINGLE, Group, many
from .._package_words import SortNames, SortRules
from .._print import rounded
from ._colors import styles
from ._levels import part_styles
from ._parts import parts_of
from ._read import people_text
from ._spec import Axis, Entry, Labels, Mark, Panel, Spec, TextColumn, no_values
from ._terms import Count, Term, Terms, read_terms
from ._visits import group_name
from .figure import Figure, of_study

ON_A_PAGE = 20
THICK = 0.68
"""Of a bar, where a row has the height 1."""


@of_study
def butterfly(
    data: IntoDataFrame | None = None,
    column: str | None = None,
    *,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    one_row_per_subject: bool = False,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    pages: str | Sequence[str] | None = None,
    stack: str | None = None,
    stats: Literal["percent", "n"] = "percent",
    at_least: int | str | None = None,
    top: int | None = None,
    sort: SortRules | None = None,
    sort_by: SortNames | None = None,
    ascending: bool | Sequence[bool] | None = None,
    at_risk: Mapping[str, Mapping[str, Any]] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
    per_page: int | None = None,
) -> Figure:
    """Draw mirrored bars that compare the events of two groups.

    The bars of one group extend to the left, those of the other to the right, on the
    same scale. The names of the events are between them.

    To change a part, call the method with its name: ``.group("Placebo",
    color="gray")`` colors a side, ``.data_labels(visible=False)`` removes the numbers,
    and ``.x_axis(limits=(0, 40))`` changes the axes of both sides.

    Args:
        data: Data frame with one row for each event. Subjects without an event are not
            in it, so the figure also needs all subjects, from ``ts.subject_data`` or
            with ``id`` and ``subject_data``.
        column: Variable to count, for example ``"AEDECOD"``, or a variable of the
            subjects such as ``"AGEGR1"``. A subject with the same event several times
            is counted once.
        by: Variable with the two groups, for example ``"TRT01A"``.
        id: Variable that identifies the subject, for example ``"USUBJID"``.
        one_row_per_subject: ``True`` in place of ``id``, if each row of the data is one
            subject and no variable identifies the subject.
        where: Selects rows, for example ``where={"TRTEMFL": "Y"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        stack: Variable with the severity, for example ``"AESEV"``. Each bar is divided
            from mild, in the middle, to severe, at the end. A subject counts at its
            highest severity.
        stats: Length of the bars: ``"percent"`` or ``"n"``, the number of subjects.
        at_least: Shows only events that reach this frequency in at least one group:
            ``at_least="5%"``, or a number of subjects, ``at_least=10``.
        top: Shows only the most frequent events over all groups, ``top=8`` for eight
            of them. Those as frequent as the last one are shown too.
        sort: Order of the events:
            ``"frequency"``, most subjects first, ``"events"``, most events first, or
            ``"alphabetical"``. Default: the order of ``levels``, or most subjects
            first.
        sort_by: In place of ``sort``: the name of a group, whose largest number stands
            first, a variable with numbers, or a list of these.
        ascending: Direction of ``sort``. ``True``: smallest number first, or A to Z.
        at_risk: For events that only some subjects can have, for example
            ``{"Prostate cancer": {"SEX": "M"}}``.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and events, for example
            ``{"TRT01A": ["Placebo", "High Dose"]}``. The first group stands at the
            left.
        labels: Labels for your variables, for example ``{"AEDECOD": "Adverse event"}``.
        per_page: Number of rows in one picture. Default: up to 20, divided evenly.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, there are not two
            groups, or the data do not have the required rows.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"id": range(8), "arm": ["A", "B"] * 4})
        >>> events = pd.DataFrame({"id": [1, 3, 5, 0], "term": ["Rash"] * 4})
        >>> plot = ts.plot.butterfly(
        ...     events, "term", id="id", by="arm", subject_data=people
        ... )
        >>> plot.numbers["percent"].tolist()
        [25.0, 75.0]
    """
    one_of(stats, ("percent", "n"), "stats")
    if stack is not None and not isinstance(stack, str):
        raise InputError('stack=: write one variable such as "severity".')
    if per_page is not None and (not isinstance(per_page, int) or per_page < 1):
        raise InputError(f"per_page=: write a number of rows, 15, not {per_page!r}.")
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels,
        "one_row_per_subject": one_row_per_subject,
    }  # fmt: skip
    terms, draft = read_terms(
        "butterfly", data, column, words, stack=stack, at_least=at_least, top=top,
        sort=sort, sort_by=sort_by, ascending=ascending, at_risk=at_risk,
        line="row",
    )  # fmt: skip
    _two_sides(terms)
    chart = _Butterfly(terms, [*draft.notes], stack, stats)
    return Figure._of(chart.pages(per_page))


def _two_sides(terms: Terms) -> None:
    names = [group_name(g) for g in terms.groups]
    by = terms.asked.people.by
    if not by:
        raise InputError("butterfly(): write by=, the variable with the two groups.")
    if len(names) == 2:
        return
    text = (
        f"butterfly(): there are two sides, but {by[0]} has "
        f"{many(len(names), 'group')}."
    )
    alone = [group_name(g) for g in terms.groups if g.kind == SINGLE]
    if len(alone) < len(names):
        text += " Leave out the groups that combine others."
    if len(alone) > 2:
        said = terms.asked.levels.get(by[0])
        known = said if isinstance(said, Mapping) else {}
        data = {n: known.get(n, n) for n in alone}
        first, *rest = alone
        ends = [first, rest[-1]]
        two = {n: data[n] for n in ends} if known else ends
        others = [v for n in rest for v in _listed(data[n])]
        joined = {first: data[first], "Others": others}
        text += (
            f" Choose two, levels={ {by[0]: two} }, or combine some, "
            f"levels={ {by[0]: joined} }."
        )
    raise InputError(text)


def _listed(value: Any) -> list[Any]:
    return [*value] if isinstance(value, list | tuple) else [value]


class _Butterfly:
    """The events with the bars of both sides."""

    def __init__(
        self, terms: Terms, notes: list[str], stack: str | None, stats: str
    ) -> None:
        self.terms, self.notes, self.stack, self.stats = terms, notes, stack, stats
        self.names = [group_name(g) for g in terms.groups]
        if stack is None:
            self.look = styles(self.names, places=terms.asked.people.places)
        else:
            self.look = part_styles(terms.levels, ordered=True)
        self.rows = terms.lines

    def _size(self, n: int, of: int) -> float:
        return float(n) if self.stats == "n" else 100 * n / of if of else 0.0

    def _parts(self, term: Term, g: Group) -> list[tuple[str, int]]:
        """The parts of one bar: whose color, and how many subjects."""
        if self.stack is None:
            return [(group_name(g), term.counts[g.key].n)]
        return [(k, term.parts.get(k, {}).get(g.key, 0)) for k in self.terms.levels]

    # ---- the figure

    def pages(self, per_page: int | None) -> Spec:
        """One picture, or several with the same axes, legend and notes."""
        every = self.rows
        count = max(len(every), 1)
        each = per_page or -(-count // -(-count // ON_A_PAGE))
        whole = self.spec()
        parts = [every[i : i + each] for i in range(0, count, each)]
        if len(parts) < 2:
            return whole
        out = []
        for i, self.rows in enumerate(parts):
            one = self.spec()
            panels = tuple(
                replace(p, x=q.x) for p, q in zip(one.panels, whole.panels, strict=True)
            )
            out.append(replace(
                whole, panels=panels, numbers=one.numbers, statistics=one.statistics,
                file={"page": str(i + 1)},
                alt=f"{whole.alt}, picture {i + 1} of {len(parts)}",
            ))  # fmt: skip
        self.rows = every
        return replace(out[0], others=tuple(out[1:]))

    def spec(self) -> Spec:
        count = max(len(self.rows), 1)
        x = self._x_axis()
        y = Axis(kind="none", low=-0.5, high=count - 0.5, exact=True, reverse=True,
                 names=tuple(t.name for t in self.rows))  # fmt: skip
        names = TextColumn(self.terms.title, y.names, range(len(self.rows)), first=True)
        panels = []
        for i, g in enumerate(self.terms.groups):
            axis = replace(x, reverse=i == 0)
            marks = self._marks(g) if self.rows else [no_values(axis, y)]
            panels.append(
                Panel(self.names[i], tuple(marks), axis, y, (names,) * i, count,
                      size=f"(N = {g.count})")
            )  # fmt: skip
        stacked = self.stack is not None
        title = self.terms.asked.data.label(self.stack) if self.stack else ""
        numbers = self._numbers()
        return Spec(
            "butterfly", parts_of("butterfly"), tuple(panels),
            groups=tuple(self.terms.levels if stacked else self.names),
            entries=tuple(Entry(v, "bars", v, self._own(v))
                          for v in (self.terms.levels if stacked else ())),
            notes=tuple(self.notes), alt=self._alt(), numbers=numbers,
            statistics=self._statistics(numbers), data=self.terms.asked.data,
            legend_title=title, paired=True,
            labels=Labels("n" if self.stats == "n" else "percent"),
        )  # fmt: skip

    def _x_axis(self) -> Axis:
        percent = self.stats == "percent"
        most = max((self._size(c.n, c.denominator) for t in self.rows
                    for c in t.counts.values()), default=0.0)  # fmt: skip
        return Axis(
            "Subjects (%)" if percent else "Number of subjects", high=most or 10.0,
            flat=True, grid=True, percent=percent, most=6,
        )  # fmt: skip

    def _own(self, name: str) -> dict[str, Any]:
        look = self.look[name]
        return {"color": look.fill, "hatch": look.hatch}

    def _marks(self, g: Group) -> list[Mark]:
        """The bars of one side, with the numbers at their ends."""
        name = group_name(g)
        out: list[Mark] = []
        start = np.zeros(len(self.rows))
        each = [(t.counts[g.key], self._parts(t, g)) for t in self.rows]
        for k, part in enumerate(self.terms.levels if self.stack else [name]):
            n = np.array([parts[k][1] for _, parts in each])
            size = np.array([self._size(int(v), c.denominator)
                             for v, (c, _) in zip(n, each, strict=True)])  # fmt: skip
            end, some = start + size, np.flatnonzero(n)
            if len(some):
                tips = [self._tip(self.rows[i], name, part, int(n[i]), each[i][0])
                        for i in some]  # fmt: skip
                out.append(
                    Mark("bars", "bars", start[some], some - THICK / 2, end[some],
                         some + THICK / 2, group=part, own=self._own(part), texts=tips)
                )  # fmt: skip
            start = end
        known = np.array([i for i, (c, _) in enumerate(each) if c.denominator], int)
        texts = [self._text(each[i][0]) for i in known]
        out.append(
            Mark("data_labels", "text", 0 * start[known], known - THICK / 2,
                 start[known], known + THICK / 2, texts=texts, at_bar="end",
                 raw=[(each[i][0].n, each[i][0].denominator) for i in known],
                 group="" if self.stack else name)
        )  # fmt: skip
        return out

    # ---- texts and numbers

    def _text(self, c: Count) -> str:
        return str(c.n) if self.stats == "n" else rounded(c.percent, 1)

    def _tip(self, term: Term, name: str, part: str, n: int, c: Count) -> str:
        more = f"{part}, " if self.stack else ""
        percent = rounded(100 * n / c.denominator, 1)
        return f"{term.name}, {name}: {more}{n} of {c.denominator} ({percent}%)"

    def _alt(self) -> str:
        what = "Number" if self.stats == "n" else "Percent"
        left, right = self.names
        out = (
            f"{what} of subjects by {self.terms.label}, "
            f"{many(len(self.terms.lines), 'row')}, {left} at the left and {right} at "
            "the right"
        )
        if self.terms.levels:
            out += ", in parts: " + ", ".join(self.terms.levels)
        return f"{out}, {people_text(self.terms.people)}"

    def _numbers(self) -> list[dict[str, Any]]:
        return [
            {
                "name": t.name, "group": group_name(g),
                "part": part if self.stack else "", "n": n, "N": c.denominator,
                "percent": Count(n, c.denominator).percent,
            }
            for t in self.rows for g in self.terms.groups
            for c in (t.counts[g.key],) for part, n in self._parts(t, g)
        ]  # fmt: skip

    def _statistics(self, numbers: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {
                **{k: row[k] for k in ("name", "group", "part")}, "statistic": word,
                "value": float(row[word]),
                "text": rounded(row[word], 1) if word == "percent" else str(row[word]),
                "versus": None, "method": None,
            }
            for row in numbers for word in ("n", "N", "percent")
            if row[word] == row[word]
        ]  # fmt: skip
