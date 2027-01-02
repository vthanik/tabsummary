"""Which values are missing, and which of them are missing together."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Data, Mask
from .._errors import InputError
from .._groups import SINGLE
from .._order import turned
from . import _points, _read, _rows
from ._base import Draft
from ._layout import EVERYBODY
from ._measure import Font, width
from ._parts import Looks, parts_of
from ._spec import Axis, Below, Entry, Mark, Panel, Spec, TextColumn, no_values
from .figure import Figure, of_study

CELLS = {"Value": "#DDE5F2", "No value": "#1B3F7A"}
"""Pale and dark, so that they differ in grey too."""
ROW, CELL = 15.0, (1.6, 8.0)
"""The height of a row in points. The smallest and the largest width of a cell, for
letters of 1 point."""
PAGE = 7.2 * 72


@of_study
def missing(
    data: IntoDataFrame | None = None,
    columns: str | Sequence[str] | None = None,
    *,
    x: str | None = None,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    pages: str | Sequence[str] | None = None,
    top: int = 15,
    sort: str | Sequence[str] | None = None,
    ascending: bool | Sequence[bool] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw the patterns of missing values.

    Each row is a combination of present and missing values, with the number of subjects
    of each group at the right. The percent missing of each variable is printed below.
    To change a part, call the method with its name: ``.cells(group="No value",
    color="black")``, ``.axis_table("n")``, ``.text_columns(visible=False)``.

    Args:
        data: Data frame with one row for each subject or, with ``x``, one row for each
            subject and visit. After ``ts.subject_data``, a subject without any row
            counts as missing.
        columns: Variables to check, for example ``["cholesterol", "triglycerides"]``.
            Only empty cells are missing. Name codes such as 999 in ``na_values``.
            Default: all variables with missing values.
        x: Variable with the visit, for example ``"AVISIT"``. The figure then shows at
            which visits the value is missing. A visit without a row counts as missing.
            Needs a single variable in ``columns``.
        by: Variable with the groups, for example ``"TRT01A"``. Each has its own counts.
        id: Variable that identifies the subject, for example ``"USUBJID"``.
        where: Selects rows, for example ``where={"SAFFL": "Y"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        top: Number of patterns with a row of their own, the most common first. The
            others share the last row.
        sort: Order of the patterns from top to bottom: ``"frequency"``, the most common
            first, or ``"missing"``, by the number of missing values, the pattern with
            the fewest first. A list such as ``["missing", "frequency"]`` has both.
            Default: ``"frequency"``.
        ascending: Direction of ``sort``. ``True``: smallest number first. It does not
            change which patterns ``top`` chooses.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups or of the visits.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: ``True`` adds a group with all subjects.
        labels: Labels for your variables, for example ``{"AVISIT": "Visit"}``.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable or a group does not exist, no value is missing, or a
            subject has several rows.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> visits = pd.DataFrame(
        ...     {"id": [1, 1, 2, 2], "week": [2, 4, 2, 4], "pain": [5, 3, 4, None]}
        ... )
        >>> plot = ts.plot.missing(visits, "pain", x="week", id="id")
        >>> plot.numbers["n"].to_list()
        [1, 1, 0, 1]
    """
    if isinstance(data, list | tuple) and columns is None:
        data, columns = None, data
    data, columns = _read.split_first(data, columns)
    if isinstance(top, bool) or not isinstance(top, int) or top < 1:
        raise InputError("top=: write how many patterns get a row, 15.")
    order = _rows.rules(sort, ascending, "frequency", ("frequency", "missing"))
    words = {
        "by": by, "id": id, "where": where, "subject_data": subject_data,
        "levels": levels, "total": total, "labels": labels,
    }  # fmt: skip
    asked = _read.question("missing", data, words)
    draft = Draft(asked.people.notes)
    if x is None:
        found = _of_columns(asked, columns, draft)
    else:
        found = _of_visits(asked, columns, x, draft)
    if not found.columns:
        raise InputError("missing(): no value is missing, so there is nothing to draw.")
    found.count(asked, top, order)
    return Figure._of(_Picture(found, draft, asked, x is not None).spec())


# ---- the numbers


@dataclass
class _Found:
    """Who lacks what."""

    columns: list[str]
    gone: Mask
    """For each subject and variable: is there no value?"""
    top: str = ""
    groups: list[tuple[str, Mask]] = field(default_factory=list)
    rows: list[tuple[Mask | None, Mask]] = field(default_factory=list)
    """A pattern, ``None`` for all the rare ones, and its subjects."""
    rare: int = 0

    def count(self, asked: Ask, most: int, rules: _rows.Rules) -> None:
        self.inside = inside = _read.in_groups(asked)
        for group in asked.groups:
            name = _points.name_of(group) if asked.people.by else EVERYBODY
            self.groups.append((name, group.members & inside))
        single = [g.members for g in asked.groups if g.kind == SINGLE]
        self.everybody = np.logical_or.reduce(single) & inside if single else inside
        kinds, which, sizes = np.unique(
            self.gone[inside], axis=0, return_inverse=True, return_counts=True
        )
        # The most frequent first. Of two equal ones, the one with fewer gaps.
        order = np.lexsort((kinds.sum(axis=1), -sizes))
        pattern = np.full(len(inside), -1)
        pattern[inside] = np.asarray(which).reshape(-1)
        shown = order if len(order) <= most + 1 else order[:most]

        def place(i: int) -> list[Any]:
            return [
                turned(sizes[i], up is True) if word == "frequency"
                else turned(kinds[i].sum(), up is not False) for word, up in rules
            ]  # fmt: skip

        self.rows = [(kinds[i], pattern == i) for i in sorted(shown, key=place)]
        if len(shown) < len(order):
            self.rare = len(order) - most
            self.rows.append((None, np.isin(pattern, order[most:])))

    def numbers(self) -> list[dict[str, Any]]:
        out = []
        for kind, here in self.rows:
            names = [c for c, no in zip(self.columns, kind, strict=True) if no] if (
                kind is not None) else ["other patterns"]  # fmt: skip
            out += self._lines("pattern", ", ".join(names) or "none", here)
        for i, name in enumerate(self.columns):
            out += self._lines("column", name, self.gone[:, i])
        return out

    def _lines(self, kind: str, name: str, here: Mask) -> list[dict[str, Any]]:
        return [
            {"kind": kind, "missing": name, "group": group, "n": int((here & g).sum()),
             "percent": 100 * (here & g).sum() / g.sum() if g.any() else np.nan}
            for group, g in self.groups
        ]  # fmt: skip


def _of_columns(asked: Ask, value: Any, draft: Draft) -> _Found:
    data, subject = asked.data, asked.rows.subject
    if value is None:
        own = {asked.people.id, *asked.people.by}
        names = [n for n in data.names if n not in own]
    else:
        names = [value] if isinstance(value, str) else [*value]
        names = [_read.column(asked, n, "the variables.") for n in names]
        if len(set(names)) < len(names) or not names:
            raise InputError("missing(): write each variable once.")
    use = (subject >= 0) & _read.in_groups(asked)[subject]
    if (np.bincount(subject[use], minlength=1) > 1).any():
        who = _read.subject_names(asked)[int(np.argmax(np.bincount(subject[use])))]
        raise InputError(
            f"missing(): subject {who} has several rows. Write the variable with the "
            'visits, x="visit", or choose one row for each subject with where=.'
        )
    gone = np.ones((asked.people.count, len(names)), bool)
    for i, name in enumerate(names):
        gone[subject[use], i] = _empty(data, name)[use]
    if value is None:
        some = gone[_read.in_groups(asked)].any(axis=0)
        if full := int((~some).sum()):
            text = "1 variable" if full == 1 else f"{full} variables"
            draft.note(f"Not shown: {text} with no missing values.")
        names = [n for n, yes in zip(names, some, strict=True) if yes]
        gone = gone[:, some]
    return _Found([data.label(n) for n in names], gone)


def _of_visits(asked: Ask, value: Any, x: str, draft: Draft) -> _Found:
    data, subject = asked.data, asked.rows.subject
    if value is not None and not isinstance(value, str):
        raise InputError('missing(): with x=, write one variable, such as "weight".')
    value = _read.column(asked, value, 'the values, such as "weight".')
    x = _read.column(asked, x, "x=.")
    names, visit = _points.row_panels(asked, x, draft)
    gone = np.ones((asked.people.count, len(names)), bool)
    there = (subject >= 0) & (visit >= 0) & ~_empty(data, value)
    gone[subject[there], visit[there]] = False
    draft.note(f"Value: {data.label(value)}.")
    label = data.label(x)
    return _Found(names, gone, "" if label == x else label)


def _empty(data: Data, name: str) -> Mask:
    return np.array([v is None for v in data.values(name)], bool)


def _say(draft: Draft, found: _Found, visits: bool) -> None:
    gone = found.gone[found.inside]
    many = len(gone)
    if not many:
        return
    full = int((~gone.any(axis=1)).sum())
    percent = draft.number(100 * full / many, 1)
    draft.note(f"{full} of {many} subjects ({percent}%) have no missing values.")
    if visits and full < many:
        # From the first gap on nothing comes any more: the subject has left.
        left = (np.diff(gone.astype(int), axis=1) >= 0).all(axis=1) & gone.any(axis=1)
        some = int(left.sum())
        back = many - full - some
        draft.note(
            f"Missing from one visit onward: {_read.people_text(some)}. Missing "
            f"intermittently: {_read.people_text(back)}."
        )


# ---- the drawing


@dataclass
class _Picture:
    found: _Found
    draft: Draft
    asked: Ask
    visits: bool

    def spec(self) -> Spec:
        found = self.found
        many, rows = len(found.columns), len(found.rows)
        self.columns = self._counts()
        _say(self.draft, found, self.visits)
        x = Axis(found.top, "names", -0.5, many - 0.5, exact=True, top=True,
                 names=tuple(found.columns))  # fmt: skip
        y = Axis(kind="none", low=-0.5, high=max(rows, 2) - 0.5, exact=True,
                 reverse=True)  # fmt: skip
        what = f"{many} {'visits' if self.visits else 'variables'}"
        panel = Panel("", self._marks() if rows else (no_values(x, y),), x, y,
                      tuple(self.columns) if rows else (), rows=max(rows, 2) if rows
                      else 0, height=ROW * max(rows, 4 if not rows else 1))  # fmt: skip
        one = len(found.groups) < 2
        return Spec(
            "missing", parts_of("missing"), (panel,), groups=(*CELLS,),
            entries=tuple(
                Entry(name, "cells", name, {"color": color, "edgecolor": "white"})
                for name, color in CELLS.items()
            ) if rows else (),
            below=Below({"percent": "Missing (%)", "n": "Missing (n)"}, self._below,
                        ("",) if one else tuple(n for n, _ in found.groups),
                        ("percent",) if rows else ()),
            notes=tuple(self.draft.notes), numbers=found.numbers(),
            alt=f"Patterns of missing values in {what}, {rows} patterns",
            data=self.asked.data, wide_with=self._wide,
        )  # fmt: skip

    def _marks(self) -> tuple[Mark, ...]:
        found, out = self.found, []
        kinds = [(at, k) for at, (k, _) in enumerate(found.rows) if k is not None]
        for name, color in CELLS.items():
            cells = np.array(
                [(i, at) for at, kind in kinds for i, no in enumerate(kind)
                 if no == (name == "No value")], float,
            ).reshape(-1, 2)  # fmt: skip
            a, b = cells.T
            tips = [f"{found.columns[int(i)]}: {name.lower()}" for i in a]
            out.append(Mark("cells", "bars", a - 0.5, b - 0.5, a + 0.5, b + 0.5, name,
                            {"color": color, "edgecolor": "white"},
                            texts=tips))  # fmt: skip
        if found.rare:
            middle = np.array([(len(found.columns) - 1) / 2])
            last = np.array([float(len(found.rows) - 1)])
            out.append(Mark("data_labels", "text", middle, last,
                            texts=(f"{found.rare} rarer patterns",)))  # fmt: skip
        return tuple(m for m in out if len(m.x))

    # ---- the counts

    def _below(self, word: str, _: str, group: str, at: Sequence[float]) -> list[str]:
        """How many have no value there."""
        members = dict(self.found.groups)[group or self.found.groups[0][0]]
        many, out = int(members.sum()), []
        for i in at:
            n = int((self.found.gone[:, round(i)] & members).sum())
            out.append(str(n) if word == "n" else self._percent(n, many))
        return out

    def _percent(self, n: int, many: int) -> str:
        if not many:
            return ""
        return self.draft.number(100 * n / many, 1)

    def _counts(self) -> list[TextColumn]:
        """The numbers at the right, in the most detailed form that has room."""
        font = Font(8.0)
        every = [("Subjects", self.found.everybody)]
        groups = self.found.groups if len(self.found.groups) > 1 else every
        many = len(self.found.columns)
        need = many * min(self._least(font), max(CELL[0] * 8, 288 / many))
        for form in ("n (%)", "n"):
            out = [self._column(name, g, form) for name, g in groups]
            if need + 60 + sum(_size(c, font) for c in out) <= PAGE:
                break
        else:
            if groups is not every:
                self.draft.note("Patterns are shown for all groups combined.")
                one = self._column(*every[0], "n (%)")
                out = [one, *(self._column(n, g, "n", hidden=True) for n, g in groups)]
        return out

    def _column(
        self, name: str, group: Mask, form: str, *, hidden: bool = False
    ) -> TextColumn:
        many, texts = int(group.sum()), []
        for _, here in self.found.rows:
            n = int((here & group).sum())
            more = f" ({self.draft.number(100 * n / many, 1)}%)" if n else ""
            texts.append(f"{n}{more if form == 'n (%)' else ''}")
        return TextColumn(f"{name}\n(n = {many})", texts, range(len(texts)), "right",
                          key=name, hidden=hidden)  # fmt: skip

    # ---- the size

    def _least(self, font: Font) -> float:
        """What the percents below a cell need."""
        at = range(len(self.found.columns))
        groups = [name for name, _ in self.found.groups]
        texts = [t for g in groups for t in self._below("percent", "", g, at)]
        return max((width(t, font) for t in texts), default=0.0) + 4

    def _wide(self, looks: Looks) -> float:
        """As wide as the names and the numbers need, in inches."""
        top, below = looks.font("tick_labels", axis="x"), looks.font("axis_table")
        names = self.found.columns
        words = [width(w, top) + 6 for c in names for w in c.split()]
        whole = [w for c in names if (w := width(c, top) + 6) < 7 * top.size]
        need = max(self._least(below), *words, *whole)
        cell = float(np.clip(need, CELL[0] * top.size, CELL[1] * top.size))
        left = 0.0
        if looks.visible("axis_table"):
            heads = [n for n, _ in self.found.groups]
            heads = heads if len(heads) > 1 else ["Missing (%)"]
            left = min(max(width(n, below) for n in heads), 0.3 * PAGE) + 12
        right = 0.0
        if looks.visible("text_columns"):
            font = looks.font("text_columns")
            right = sum(_size(c, font) for c in self.columns if not c.hidden)
        return max(left + len(names) * cell + right + 14, 190.0) / 72


def _size(column: TextColumn, font: Font) -> float:
    """So wide is it with its gap, when a long name takes several lines."""
    words = [*column.texts, *column.head.split("\n")[-1:], *column.head.split()]
    return max(width(t, font) for t in words) + 15
