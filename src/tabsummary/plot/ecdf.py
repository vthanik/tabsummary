"""The cumulative distribution: how many subjects reach each value."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from numbers import Real
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .. import _print
from .._errors import InputError, one_of
from . import _axes, _dates, _read
from ._cells import Cells, read_cells
from ._colors import styles
from ._own import Source
from ._parts import parts_of
from ._spec import Axis, Entry, Mark, Panel, Ref, Results, Spec, no_values
from ._visits import Cell, Visits, group_name
from .figure import Figure, of_study

SIGNS = {"at or below": "\N{LESS-THAN OR EQUAL TO}",
         "at or above": "\N{GREATER-THAN OR EQUAL TO}"}  # fmt: skip


@of_study
def ecdf(
    data: IntoDataFrame | None = None,
    x: str | None = None,
    *,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    at: Any = None,
    count: Literal["at or below", "at or above"] = "at or below",
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw the cumulative distribution of a variable (ECDF), one curve for each group.

    The height of the curve is the percent of subjects at or below each value, so every
    possible cutoff can be read from it. ``at`` marks a value and prints how many reach
    it. To change a part, call the method with its name: ``.legend("right")``,
    ``.group("Placebo", linestyle="dashed")``, ``.add_stats("n")``.

    Args:
        data: Data frame with one row for each subject. If a subject has several rows,
            choose one with ``where``, or draw a plot for each visit with ``panels``.
        x: Variable of numbers or dates, for example ``"CHG"``. The percents are based
            on the subjects with a value. A note counts the others.
        by: Variable with the groups, for example ``"TRT01P"``. Each gets a curve.
        id: Variable that identifies the subject, for example ``"USUBJID"``. It is then
            checked that a subject has one value. Without it, each row counts as one.
        where: Selects rows, for example ``where={"AVISIT": "Week 24"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value, for example
            ``"AVISIT"``.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        at: A value that matters, for example ``-4``. A line marks it, and beside the
            names stands how many subjects of each group reach it. With a text at the
            line: ``{"4 points better": -4}``. Several: ``[-7, -4]``.
        count: Which subjects are counted at a value: ``"at or below"``, the curve
            rises, or ``"at or above"``, the curve falls.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a curve for all subjects, for example ``"All patients"``.
        labels: Labels for your variables, for example ``{"CHG": "Change in score"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or a subject has two
            values in a plot.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> change = pd.DataFrame({"CHG": [-6, -4, -1, 2]})
        >>> plot = ts.plot.ecdf(change, "CHG", at={"Responder": -4})
        >>> plot.numbers["percent"].to_list()
        [25.0, 50.0, 75.0, 100.0]
    """
    one_of(count, tuple(SIGNS), "count")
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "total": total, "labels": labels,
    }  # fmt: skip
    seen, notes = read_cells("ecdf", data, x, None, panels, words, on_x=True)
    return _Curves(seen, notes, count, at).figure()


class _Curves(Cells):
    """The curves of all groups."""

    def __init__(self, seen: Visits, notes: list[str], count: str, at: Any) -> None:
        super().__init__(seen, notes, None)
        from ..stat.relation import cumulative

        self.count = count
        self.look = styles(self.names, places=seen.asked.people.places)
        self.dates = seen.asked.data.is_date(seen.value)
        self.places = _places(at, self.dates)
        self.found = {
            (c.panel, group_name(c.group)): cumulative(c.values)
            for c in seen.cells.values() if len(c.values)
        }  # fmt: skip

    def reach(self, found: Any, value: float) -> int:
        """How many subjects reach this value."""
        below = self.count == "at or below"
        return int(found.up_to(value) if below else found.from_(value))

    # ---- the figure

    def figure(self) -> Figure:
        seen, several = self.seen, len(self.names) > 1
        values = np.concatenate([np.zeros(0), *(c.values for c in seen.cells.values())])
        ends = (float(values.min()), float(values.max())) if len(values) else (0.0, 1.0)
        x = Axis(seen.label, "date" if self.dates else "number", *ends)
        y = Axis(f"Subjects {self.count} the value (%)", high=100.0, exact=True,
                 most=5, grid=True, percent=True)  # fmt: skip
        split = len(seen.panels) > 1
        out = []
        for panel in seen.panels:
            here = [c.values for c in seen.of(panel) if len(c.values)]
            marks = [self._curve(panel, g) for g in self.names
                     if (panel, g) in self.found]  # fmt: skip
            out.append(
                Panel(panel, tuple(marks) or (no_values(x, y),), x, y,
                      values=np.concatenate(here) if here else None,
                      size=f"(n = {sum(map(len, here))})" if split and not several
                      else "")
            )  # fmt: skip
        if not (several or split):
            self.note(f"n = {len(values)}.")
        alt = f"Cumulative distribution of {seen.label}, "
        alt += _read.people_text(seen.shown())
        if several:
            alt += ", by group: " + ", ".join(self.names)
        entries = [Entry(g, "lines", g, self._own_look(g)) for g in self.names]
        spec = Spec(
            "ecdf", parts_of("ecdf"), tuple(out), groups=tuple(self.names),
            entries=tuple(entries) if several else (), results=self._results(several),
            notes=tuple(self.notes), alt=alt, numbers=tuple(self._numbers()),
            statistics=tuple(self._statistics()), data=seen.asked.data,
            dates=frozenset(["value"] if self.dates else []),
            refs=tuple(
                Ref("x", (_dates.text_of(v) if self.dates else v,), name,
                    key=f"reflines-at-{i}")
                for i, (v, name) in enumerate(self.places.items())
            ),
        )  # fmt: skip
        return Figure._of(spec)._with(_own=self._rows())

    def _rows(self) -> Source:
        """Where ``add_points`` finds the plot of a row."""
        asked = self.seen.asked
        return Source(asked.data, None, None, asked.panels)

    def _own_look(self, group: str) -> dict[str, Any]:
        look = self.look[group]
        return {"color": look.line, "linestyle": look.linestyle, "linewidth": 1.6}

    def _curve(self, panel: str, group: str) -> Mark:
        """From edge to edge, because there nobody and everybody is counted."""
        found = self.found[panel, group]
        share = 100 * np.array([self.reach(found, v) for v in found.value]) / found.n
        up = [0.0, *share] if self.count == "at or below" else [*share, 0.0]
        x = np.concatenate([[-np.inf], found.value, [np.inf]])
        return Mark("lines", "line", x, np.array([*up, up[-1]]), group=group,
                    steps=True, tip=group, own=self._own_look(group))  # fmt: skip

    # ---- numbers

    def _word(self, value: float) -> str:
        """How ``.add_stats()`` calls it: ``"at or below -4"``."""
        return f"{self.count} {self._place(value)}"

    def _place(self, value: float) -> str:
        return _dates.text_of(value) if self.dates else f"{value:.10g}"

    def _reached(self, cell: Cell, value: float) -> tuple[float, str]:
        found = self.found[cell.panel, group_name(cell.group)]
        n = self.reach(found, value)
        return 100 * n / found.n, f"{n} ({_print.percent(n, found.n, '.1f')}%)"

    def _results(self, several: bool) -> Results | None:
        sign = SIGNS[self.count]
        heads = {"n": "n"}
        alone = len(self.seen.panels) == 1
        for v in self.places:
            text = self._place(v) if self.dates else _axes.plain_text(v)
            heads[self._word(v)] = f"{sign} {text}"
        texts = {
            (c.panel, group_name(c.group) if several else ""): {
                "n": str(len(c.values)),
                **{self._word(v): self._reached(c, v)[1] for v in self.places
                   if len(c.values)},
            }
            for c in self.seen.cells.values() if len(c.values) or alone
        }  # fmt: skip
        shown = tuple(heads) if several else tuple(heads)[1:]
        missing = {self.count: f"a value, such as at=5 in the call: {self.count!r} "
                   "then stands with it"}  # fmt: skip
        return Results(heads, texts, shown, missing)

    def _numbers(self) -> list[dict[str, Any]]:
        out = []
        for (panel, group), found in self.found.items():
            for v in found.value:
                n = self.reach(found, v)
                out.append(
                    {"panel": panel, "group": group, "value": float(v), "count": n,
                     "n": found.n, "percent": 100 * n / found.n}
                )  # fmt: skip
        return out

    def _statistics(self) -> list[dict[str, Any]]:
        out = super()._statistics()
        if self.dates:  # a mean of days is no date
            out = [row for row in out if row["statistic"] in ("n", "missing")]
        for c in self.seen.cells.values():
            for v in self.places if len(c.values) else ():
                share, text = self._reached(c, v)
                out.append(
                    {**self._where(c), "statistic": self._word(v), "value": share,
                     "text": text, "versus": None, "method": None}
                )  # fmt: skip
        return out


def _places(said: Any, dates: bool) -> dict[float, str]:
    """``at=``: the places in their order, each with the text at its line."""
    if said is None:
        return {}
    help_ = (
        'a date such as "2024-06-30"' if dates else "a number such as -4"
    ) + ", several in a list, or with a text: "
    help_ += '{"Cutoff": "2024-06-30"}.' if dates else '{"Responder": -4}.'
    if isinstance(said, Mapping):
        named = [(v, str(name)) for name, v in said.items()]
    else:
        several = isinstance(said, Sequence | np.ndarray) and not isinstance(said, str)
        named = [(v, "") for v in (said if several else [said])]
    out = {}
    for value, name in named:
        place = _dates.written(value) if dates else None
        if not dates and isinstance(value, Real) and not isinstance(value, bool):
            place = float(value)
        if place is None or not np.isfinite(place):
            turned = isinstance(said, Mapping) and isinstance(value, str)
            hint = f'the text stands first: {{"{value}": {name}}}.' if turned else (
                f"write {help_}")  # fmt: skip
            raise InputError(f"at=: {hint}")
        out[place] = name
    if not out:
        raise InputError(f"at=: write {help_}")
    return dict(sorted(out.items()))
