"""Drug in the blood over time: means, and what happens to values below the limit."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Floats
from .._errors import InputError, one_of
from .._groups import many
from ._cells import read_cells
from ._spec import Axis, Ref
from ._visits import read_show
from .figure import Figure, of_study
from .means import _Means

RULES = {
    "zero": "set to 0", "half": "set to half of the limit",
    "limit": "set to the limit", "exclude": "excluded",
}  # fmt: skip


@of_study
def concentration(
    data: IntoDataFrame | None = None,
    y: str | None = None,
    *,
    x: str | None = None,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    stats: str = "mean (sd)",
    lloq: float | None = None,
    below_lloq: Literal["zero", "half", "limit", "exclude"] | None = None,
    below_lloq_where: Mapping[str, Any] | None = None,
    error_bars: Literal["both", "upper"] = "both",
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw the mean drug concentration of each group over time.

    ``.y_axis(scale="log")`` shows the same on a log axis, with a line at the limit of
    quantification. For one line for each subject, use `lines`.

    Args:
        data: Data frame with one row for each subject and time. If it holds several
            analytes, choose one with ``where``.
        y: Variable with the concentration, for example ``"AVAL"``. It holds numbers.
            Leave the cell of a text such as ``<BLQ`` empty, and name the text in
            ``below_lloq_where``.
        x: Variable with the planned time after the dose, for example 0.5, 1 and 2
            hours. The actual time of a sample differs between the subjects, so it gives
            no means.
        by: Variable with the groups, for example ``"TRT01A"``.
        id: Variable that identifies the subject, for example ``"USUBJID"``. It is then
            checked that a subject has one value at each time. Without it, each row
            counts as one.
        where: Selects rows, for example ``where={"PARAMCD": "XAN"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        stats: Estimate and error bar: ``"mean (sd)"``, ``"mean (se)"``,
            ``"mean (ci)"``, ``"geometric mean (ci)"``, ``"median (q1, q3)"``, or
            without a bar ``"mean"``, ``"median"`` or ``"geometric mean"``.
        lloq: Lower limit of quantification, in the unit of the data, for example
            ``lloq=0.5``. A value equal to the limit is not below it.
        below_lloq: What a value below the limit counts: ``"zero"``, ``"half"`` of the
            limit, the ``"limit"``, or ``"exclude"``. Required if there are such values,
            because it changes the means. A note says how many there are.
        below_lloq_where: Rows that are below the limit, if a text says so, for example
            ``below_lloq_where={"AVALC": "<BLQ"}``. It can be combined with ``lloq``.
        error_bars: ``"upper"`` draws only the upper half of each error bar.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels, for example
            ``{"TRT01A": ["Low Dose", "High Dose"]}``.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a group of all subjects, for example ``"All patients"``.
        labels: Labels for your variables, for example ``{"AVAL": "Drug (ng/mL)"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, a subject has two
            values at one time, or values lie below the limit and ``below_lloq`` is not
            given.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> drug = pd.DataFrame(
        ...     {"id": [1, 1, 2, 2], "hour": [1, 8, 1, 8], "level": [9, 0.0, 7, 0.4]}
        ... )
        >>> plot = ts.plot.concentration(
        ...     drug, "level", x="hour", id="id", lloq=0.1, below_lloq="half"
        ... ).y_axis(scale="log")
        >>> plot.numbers["value"].round(3).tolist()
        [8.0, 0.225]
    """
    if x is None:
        raise InputError(
            "concentration(): name the variable with the time after the dose, x=."
        )
    upper = one_of(error_bars, ("both", "upper"), "error_bars") == "upper"
    show = replace(read_show(stats), up=upper)
    rule = _Rule(lloq, below_lloq, below_lloq_where)
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "total": total, "labels": labels,
    }  # fmt: skip
    seen, notes = read_cells(
        "concentration", data, y, x, panels, words, change=rule,
        confidence=show.pattern.level or 0.95,
    )  # fmt: skip
    out = _Concentration(seen, notes, x, show, None)
    out.limit = lloq
    out.note(rule.note())
    return out.figure()


class _Rule:
    """What a value below the limit counts. The user decides, never we."""

    def __init__(
        self, limit: float | None, below: str | None, where: Mapping[str, Any] | None
    ) -> None:
        good = isinstance(limit, int | float) and not isinstance(limit, bool)
        if limit is not None and not (good and np.isfinite(limit) and limit > 0):
            raise InputError(f"lloq=: write a number above 0, not {limit!r}.")
        if below is not None:
            one_of(below, tuple(RULES), "below_lloq")
            if limit is None and where is None:
                raise InputError(
                    "below_lloq= needs lloq=, the lower limit, such as 0.01."
                )
            if limit is None and below in ("half", "limit"):
                raise InputError(f"below_lloq={below!r} needs lloq=, the lower limit.")
        self.limit, self.below, self.where = limit, below, where
        self.count = 0

    def __call__(self, asked: Ask, y: Floats) -> Floats:
        low = np.zeros(len(y), bool)
        if self.limit is not None:
            low |= y < self.limit
        if self.where is not None:
            low |= asked.data.where(self.where, "below_lloq_where=")
        low &= np.logical_or.reduce([*asked.rows.groups, np.zeros(len(y), bool)])
        self.count = int(low.sum())
        if self.count and self.below is None:
            values = "1 value lies" if self.count == 1 else f"{self.count} values lie"
            raise InputError(
                f"below_lloq=: {values} below the limit. Say what they count: "
                'below_lloq="zero", "half", "limit" or "exclude".'
            )
        half = (self.limit or 0.0) / 2
        value = {"zero": 0.0, "half": half, "limit": 2 * half}
        return np.where(low, value.get(str(self.below), np.nan), y)

    def note(self) -> str:
        if not self.count:
            return ""
        limit = "" if self.limit is None else f" ({self.limit:g})"
        return (
            f"{many(self.count, 'value')} below the limit of quantification{limit}: "
            f"{RULES[str(self.below)]}."
        )


class _Concentration(_Means):
    name, compares = "concentration", False
    limit: float | None = None

    def _y_axis(self, panels: Sequence[str]) -> Axis:
        """It starts at 0, and on a log scale at the lowest mean above 0.

        A bar that ends near 0 does not make a log axis endless.
        """
        axis = super()._y_axis(panels)
        middles = [p.value for p in self.points if p.cell.panel in panels]
        if not middles or min(middles) < 0:
            return axis
        least = min((v for v in middles if v > 0), default=0.0)
        lows = [
            p.low for p in self.points
            if p.cell.panel in panels and p.low >= least / 2 and not self.show.up
        ]  # fmt: skip
        least = min([least, *lows]) or self.limit or 1.0
        return replace(axis, low=0.0, high=max(axis.high, least), least=least)

    def _refs(self) -> tuple[Ref, ...]:
        if self.limit is None or not self.points:
            return super()._refs()
        line = Ref("y", (self.limit,), "Limit", key="reflines-limit", log=True)
        return (*super()._refs(), line)
