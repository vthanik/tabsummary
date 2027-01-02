"""The percent of subjects in each category, on spokes around a center."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._errors import InputError
from .._groups import many
from .._package_words import FigureDenominator, SortNames, SortRules
from . import _axes
from ._colors import styles
from ._layout import EVERYBODY
from ._parts import parts_of
from ._read import people_text
from ._spec import Axis, Entry, Mark, Panel, Spec
from ._terms import Count, Terms, read_panels
from ._visits import group_name
from .figure import Figure, of_study

WIDE = 5.6
"""The width of one plot with its names, in inches."""


@of_study
def radar(
    data: IntoDataFrame | None = None,
    column: str | None = None,
    *,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    one_row_per_subject: bool = False,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    at_least: int | str | None = None,
    top: int | None = None,
    sort: SortRules | Mapping[str, SortRules] | None = None,
    sort_by: SortNames | Mapping[str, SortNames] | None = None,
    ascending: bool
    | Sequence[bool]
    | Mapping[str, bool | Sequence[bool]]
    | None = None,
    at_risk: Mapping[str, Mapping[str, Any]] | None = None,
    denominator: FigureDenominator | None = None,
    denominator_by: str | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a radar plot: the percent of subjects in each category, on spokes.

    Each category has a spoke, and each group a line around the center. The further out
    the line, the higher the percent. The subjects are counted as in `bars`. A radar
    plot shows the profile of a group. To compare single percents, `bars` or `dots` are
    easier to read.

    To change a part, call the method with its name: ``.y_axis(limits=(0, 40))`` sets
    the outer ring, ``.bands(visible=False)`` leaves only the lines.

    Args:
        data: Data frame with one row for each event, or with one row for each subject.
            For events, the figure also needs all subjects, from ``ts.subject_data`` or
            with ``id`` and ``subject_data``.
        column: Variable to count, for example ``"AEDECOD"``. Each value has a spoke,
            clockwise from the top. At least 3 are needed.
        by: Variable with the groups, for example ``"TRT01A"``. Each has its line.
        id: Variable that identifies the subject, for example ``"USUBJID"``. A subject
            with the same event several times is counted once.
        one_row_per_subject: ``True`` in place of ``id``, if each row of the data is one
            subject and no variable identifies the subject.
        where: Selects rows, for example ``where={"TRTEMFL": "Y"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value, for example
            ``"SEX"``.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        at_least: Shows only events that reach this frequency in at least one group: a
            percent, ``at_least="5%"``, or a number of subjects, ``at_least=10``.
        top: Shows only the most frequent events over all groups, ``top=8`` for eight
            of them. Those as frequent as the last one are shown too.
        sort: Order of the spokes:
            ``"frequency"``, most subjects first, ``"events"``, most events first, or
            ``"alphabetical"``. Default: the order of ``levels``, or most subjects
            first.
        sort_by: In place of ``sort``: the name of a group, whose largest number stands
            first, a variable with numbers, or a list of these.
        ascending: Direction of ``sort``. ``True``: smallest number first, or A to Z.
        at_risk: For events that only some subjects can have, for example
            ``{"Prostate cancer": {"SEX": "M"}}``.
        denominator: What 100% is: ``"column_n"``, all subjects of the group, which is
            the default, or ``"with_record"``, those with a row in the data.
        denominator_by: A variable of the subjects in its place, such as ``"STAGE"``:
            100% is the subjects with the same value of it.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the spokes, groups and panels.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a group with all subjects, for example ``"All patients"``.
        labels: Labels for your variables, for example ``{"AEDECOD": "Adverse event"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or there are fewer
            than 3 spokes.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"id": [1, 2, 3, 4]})
        >>> events = pd.DataFrame(
        ...     {"id": [1, 1, 2, 3], "term": ["Pain", "Fever", "Pain", "Chills"]}
        ... )
        >>> plot = ts.plot.radar(events, "term", id="id", subject_data=people)
        >>> plot.numbers["percent"].tolist()
        [50.0, 25.0, 25.0]
    """
    words = {
        "by": by, "id": id, "where": where, "panels": panels,
        "subject_data": subject_data, "levels": levels, "total": total,
        "labels": labels,
        "one_row_per_subject": one_row_per_subject,
    }  # fmt: skip
    said: dict[str, Any] = {
        "line": "spoke", "sort": sort, "sort_by": sort_by, "ascending": ascending,
        "at_risk": at_risk, "denominator": denominator,
        "denominator_by": denominator_by,
    }  # fmt: skip
    terms, draft, names = read_panels(
        "radar", data, column, words, at_least=at_least, top=top, **said
    )
    if len(names) < 3:
        why = f" because of top={top}" if top is not None and top < 3 else ""
        raise InputError(
            f"radar(): {terms.label} has {many(len(names), 'value')} to show{why}, and "
            "a radar plot needs at least 3. Write ts.plot.bars(...) instead."
        )
    return Figure._of(_Web(terms, draft, names).spec())


class _Web:
    def __init__(self, terms: Terms, draft: Any, names: list[str]) -> None:
        self.terms, self.draft, self.names = terms, draft, names
        grouped = bool(terms.asked.people.by)
        self.groups = [group_name(g) if grouped else EVERYBODY for g in terms.groups]
        self.look = styles(self.groups, places=terms.asked.people.places)
        found = {(t.panel, t.name): t for t in terms.lines}
        self.rows: list[dict[str, Any]] = []
        self.counts: dict[tuple[str, str], list[Count]] = {}
        for panel in terms.panels:
            for g, group in zip(terms.groups, self.groups, strict=True):
                own = []
                for name in names:
                    term = found.get((panel, name))
                    count = (
                        Count(0, terms.denominator(panel, g, name))
                        if term is None
                        else term.counts[g.key]
                    )
                    own.append(count)
                    self.rows.append(
                        {
                            "panel": panel, "name": name, "group": group, "n": count.n,
                            "N": count.denominator, "percent": count.percent,
                        }
                    )  # fmt: skip
                self.counts[panel, group] = own

    def spec(self) -> Spec:
        terms, one = self.terms, len(self.terms.panels) == 1
        alt = f"Percent of subjects by {terms.label}, {len(self.names)} spokes"
        if len(self.groups) > 1:
            alt += ", by group: " + ", ".join(self.groups)
        y = Axis("Subjects (%)", high=self._end(), exact=True, percent=True, grid=True)
        x = Axis(kind="names", names=tuple(self.names))
        panels = [
            Panel(p, tuple(self._marks(p)), x, y, more=self._sizes(p), round=True)
            for p in terms.panels
        ]
        return Spec(
            "radar", parts_of("radar"), tuple(panels), groups=tuple(self.groups),
            entries=tuple(self._entries(one)), notes=tuple(self._notes()),
            alt=f"{alt}, {people_text(terms.people)}", numbers=self.rows,
            data=terms.asked.data, wide=WIDE if one else 0.0, across=0 if one else 2,
            panel_wide=200.0, named="",
        )  # fmt: skip

    def _notes(self) -> list[str]:
        """A table has rows, and this figure has spokes."""
        row = "in each row and can be in more than one row"
        spoke = "on each spoke and can be on more than one spoke"
        return [
            n.replace(row, spoke).replace(": rows with", ": spokes with")
            for n in self.draft.notes
        ]

    def _end(self) -> float:
        """The outer ring is a round number."""
        every = (c for v in self.counts.values() for c in v if c.denominator)
        most = max((c.percent for c in every), default=0.0) or 100.0
        ticks = _axes.good_ticks(0, most, 4)
        more = ticks[-1] < most
        return float(ticks[-1] + (ticks[1] - ticks[0]) * more)

    def _marks(self, panel: str) -> list[Mark]:
        out, around = [], np.arange(len(self.names), dtype=float)
        for name in self.groups:
            counts, look = self.counts[panel, name], self.look[name]
            # A category without a subject at risk has no percent, and no point.
            share = np.array([c.percent for c in counts], float)
            tips = [
                f"{spoke}, {name}: {c.n} of {c.denominator} "
                f"({self.draft.number(c.percent, 1)}%)"
                if c.denominator
                else ""
                for spoke, c in zip(self.names, counts, strict=True)
            ]
            own = {"color": look.line, "linestyle": look.linestyle,
                   "marker": look.marker}  # fmt: skip
            if not np.isnan(share).any():
                area = {"color": look.line, "alpha": 0.1, "linewidth": 0.0}
                out.append(
                    Mark("bands", "polygon", around, share, group=name, own=area)
                )
            here = ~np.isnan(share)
            closed = np.append(around, 0.0), np.append(share, share[0])
            out += [
                Mark("lines", "line", *closed, group=name, own=own),
                Mark("points", "points", around[here], share[here], group=name, own=own,
                     texts=[t for t, k in zip(tips, here, strict=True) if k]),
            ]  # fmt: skip
        return out

    def _whole(self, panel: str) -> list[int]:
        found = [self.terms.whole(panel, g) for g in self.terms.groups]
        return [] if None in found else [n for n in found if n is not None]

    def _sizes(self, panel: str) -> str:
        whole = self._whole(panel) if panel else []
        return f"N = {', '.join(map(str, whole))}" if whole else ""

    def _entries(self, one: bool) -> list[Entry]:
        if len(self.groups) < 2:
            return []
        whole = self._whole(self.terms.panels[0]) if one else []
        out = []
        for i, name in enumerate(self.groups):
            look = self.look[name]
            own = {"color": look.line, "linestyle": look.linestyle,
                   "marker": look.marker}  # fmt: skip
            text = f"{name} (N = {whole[i]})" if whole else name
            out.append(Entry(text, "lines", name, own, sign="points"))
        return out
