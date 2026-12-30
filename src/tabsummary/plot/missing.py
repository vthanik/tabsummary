"""Which values are missing, and which of them are missing together."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Data, Mask
from .._errors import InputError
from .._groups import SINGLE
from . import _points, _read
from ._base import SIZE, STEP, Draft, Entry, Figure, figure, wide, wrapped
from ._colors import EDGE

THERE, GONE = "#DDE5F2", "#1B3F7A"
"""Pale and dark, so that they differ in grey too."""
PAGE = 7.2 * 72
ROW = 15.0
CELL = (9.0, 64.0)
"""The smallest and the largest width of a cell, in points."""
GAP = 12.0


@figure("panels", "marks", "numbers_below", "x_lines", "y_lines", "colors", "per_page")
def missing(
    data: IntoDataFrame | None = None,
    value: str | Sequence[str] | None = None,
    *,
    time: str | None = None,
    most: int = 15,
    **words: Any,
) -> Figure:
    """Draw the patterns of missing values.

    Each row is a combination of present and missing values, with the number of subjects
    of each group at the right. The percent missing of each column is printed below. A
    subject without a row in the data counts as missing.

    Args:
        data: Data frame with one row for each subject or, with ``time``, one row for
            each subject and visit. After ``ts.subject_data``, a subject without any row
            counts as missing.
        value: Columns to check. Only empty cells are missing, not codes such as 999 or
            "Unknown". For example ``value=["cholesterol", "triglycerides"]``.
        time: Column with the visit, for example ``time="AVISIT"``. The figure then
            shows at which visits the value is missing; a visit without a row counts as
            missing. Requires a single column in ``value``. Select the visits with
            ``levels``. A note counts the subjects without any value from some visit on,
            who usually left the study.
        most: Number of patterns with a row of their own, the most common first, for
            example ``most=3``. The others share the last row, which gives their number.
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
        >>> visits = pd.DataFrame(
        ...     {"id": [1, 1, 2, 2], "week": [2, 4, 2, 4], "pain": [5, 3, 4, None]}
        ... )
        >>> plot = ts.plot.missing(visits, "pain", time="week", id="id")
        >>> plot.numbers["n"].to_list()
        [1, 1, 0, 1]
    """
    if isinstance(data, list | tuple) and value is None:
        data, value = None, data
    data, value = _read.split_first(data, value)
    if isinstance(most, bool) or not isinstance(most, int) or most < 1:
        raise InputError("most=: write how many patterns get a row, 15.")
    asked = _read.question("missing", data, words)
    draft = Draft("missing", words, asked.data, notes=asked.people.notes)
    if time is None:
        found = _of_columns(asked, value, draft)
    else:
        found = _of_visits(asked, value, time, draft)
    if not found.columns:
        raise InputError("missing(): no value is missing, so there is nothing to draw.")
    found.count(asked, most)
    _Chart(draft, found, words.get("size") is None).draw()
    _say(draft, found, time is not None)
    what = f"{len(found.columns)} {'visits' if time else 'columns'}"
    alt = f"Patterns of missing values in {what}, {found.kinds} patterns"
    return draft.finish(found.numbers, alt)


# ---- the numbers


@dataclass
class _Found:
    """Who lacks what."""

    columns: list[str]
    gone: Mask
    """For each subject and column: is there no value?"""
    top: str = ""
    groups: list[tuple[str, Mask]] = field(default_factory=list)
    rows: list[tuple[Mask | None, list[int]]] = field(default_factory=list)
    """A pattern, ``None`` for all the rare ones, and its subjects in each group."""
    kinds: int = 0
    rare: int = 0

    def count(self, asked: Ask, most: int) -> None:
        inside = _read.in_groups(asked)
        for group in asked.groups:
            name = _points.name_of(group) if asked.people.by else _points.EVERYBODY
            self.groups.append((name, group.members & inside))
        self.inside, self.kept = inside, asked.groups
        kinds, which, sizes = np.unique(
            self.gone[inside], axis=0, return_inverse=True, return_counts=True
        )
        self.kinds = len(kinds)
        # The most frequent first. Of two equal ones, the one with fewer gaps.
        order = np.lexsort((kinds.sum(axis=1), -sizes))
        pattern = np.full(len(inside), -1)
        pattern[inside] = np.asarray(which).reshape(-1)
        shown = order if len(order) <= most + 1 else order[:most]
        for i in shown:
            here = pattern == i
            self.rows.append(
                (kinds[i], [int((here & g).sum()) for _, g in self.groups])
            )
        if len(shown) < len(order):
            here = np.isin(pattern, order[most:])
            self.rare = len(order) - most
            self.rows.append((None, [int((here & g).sum()) for _, g in self.groups]))

    def without(self, column: int) -> list[int]:
        return [int((self.gone[:, column] & g).sum()) for _, g in self.groups]

    @property
    def numbers(self) -> list[dict[str, Any]]:
        out = []
        for kind, counts in self.rows:
            names = [c for c, no in zip(self.columns, kind, strict=True) if no] if (
                kind is not None) else ["other patterns"]  # fmt: skip
            out += self._lines("pattern", ", ".join(names) or "none", counts)
        for i, name in enumerate(self.columns):
            out += self._lines("column", name, self.without(i))
        return out

    def _lines(self, kind: str, name: str, counts: list[int]) -> list[dict[str, Any]]:
        return [
            {"kind": kind, "missing": name, "group": group, "n": n,
             "percent": 100 * n / g.sum() if g.any() else np.nan}
            for (group, g), n in zip(self.groups, counts, strict=True)
        ]  # fmt: skip


def _of_columns(asked: Ask, value: Any, draft: Draft) -> _Found:
    data, subject = asked.data, asked.rows.subject
    if value is None:
        own = {asked.people.id, *asked.people.by}
        names = [n for n in data.names if n not in own]
    else:
        names = [value] if isinstance(value, str) else [*value]
        names = [_read.column(asked, n, "the columns.") for n in names]
        if len(set(names)) < len(names) or not names:
            raise InputError("missing(): write each column once.")
    use = (subject >= 0) & _read.in_groups(asked)[subject]
    if (np.bincount(subject[use], minlength=1) > 1).any():
        who = _read.subject_names(asked)[int(np.argmax(np.bincount(subject[use])))]
        raise InputError(
            f"missing(): subject {who} has several rows. Write the column with the "
            'visits, time="visit", or choose one row for each subject with where=.'
        )
    gone = np.ones((asked.people.count, len(names)), bool)
    for i, name in enumerate(names):
        gone[subject[use], i] = _empty(data, name)[use]
    if value is None:
        some = gone[_read.in_groups(asked)].any(axis=0)
        if full := int((~some).sum()):
            text = "1 column" if full == 1 else f"{full} columns"
            draft.note(f"Not shown: {text} with no missing values.")
        names = [n for n, yes in zip(names, some, strict=True) if yes]
        gone = gone[:, some]
    return _Found([data.label(n) for n in names], gone)


def _of_visits(asked: Ask, value: Any, time: str, draft: Draft) -> _Found:
    data, subject = asked.data, asked.rows.subject
    if value is not None and not isinstance(value, str):
        raise InputError('missing(): with time=, write one column, such as "weight".')
    value = _read.column(asked, value, 'the values, such as "weight".')
    time = _read.column(asked, time, "time=.")
    names, visit = _points.row_panels(asked, time, draft)
    gone = np.ones((asked.people.count, len(names)), bool)
    there = (subject >= 0) & (visit >= 0) & ~_empty(data, value)
    gone[subject[there], visit[there]] = False
    draft.note(f"Value: {data.label(value)}.")
    return _Found(names, gone, data.label(time))


def _empty(data: Data, name: str) -> Mask:
    return np.array([v is None for v in data.values(name)], bool)


def _say(draft: Draft, found: _Found, visits: bool) -> None:
    gone = found.gone[found.inside]
    many = len(gone)
    if not many:
        return
    full = int((~gone.any(axis=1)).sum())
    share = draft.number(100 * full / many, 1)
    draft.note(f"{full} of {many} subjects ({share}%) have no missing values.")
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
class _Chart:
    draft: Draft
    found: _Found
    free: bool
    """May the figure choose its size?"""

    def draw(self) -> None:
        draft, found = self.draft, self.found
        for which in "xy":
            draft.only_label(which)
        shares = [
            ["" if not g.any() else draft.number(100 * n / g.sum(), 1)
             for (_, g), n in zip(found.groups, found.without(i), strict=True)]
            for i in range(len(found.columns))
        ]  # fmt: skip
        self.side = [_points.broken(name, 130) for name, _ in found.groups]
        if len(self.side) == 1:
            self.side = ["Missing (%)"]
        left = max([wide(t) for t in (*self.side, "Missing (%)")]) + 10
        page = PAGE if self.free else 72 * draft.size[0]
        names = [w for c in found.columns for w in c.split()]
        parts = names + [t for column in shares for t in column]
        need = max(wide(t) + 7 for t in parts)
        whole = [w for c in found.columns if (w := wide(c) + 7) <= CELL[1]]
        columns = len(found.columns)
        # The counts take the most detailed form that leaves room for the cells.
        for form in ("n (%)", "n", "all"):
            texts, heads = self._counts(form)
            self.sizes = [
                max(map(wide, [*column, *head.split("\n")])) + GAP
                for column, head in zip(texts, heads, strict=True)
            ]
            free = page - left - sum(self.sizes) - 16
            if free / columns >= min(need, 24):
                break
        if form == "all" and len(found.groups) > 1:
            draft.note("Patterns are shown for all groups combined.")
        self.cell = min(max(need, *whole), CELL[1], free / columns)
        if self.cell < CELL[0]:
            raise InputError(
                f"missing(): {columns} columns do not fit on the page. "
                f"Name up to {max(int(free // CELL[0]), 1)}."
            )
        self.turned = max(wide(w) + 3 for w in names) > self.cell
        room = 120 if self.turned else self.cell - 2
        self.tops = ["\n".join(wrapped(c, room, SIZE)) for c in found.columns]
        if self.turned:  # As many lines as stand side by side in a narrow column.
            lines = max(int(self.cell // (1.2 * SIZE)), 1)
            self.tops = [_cut(t, lines) for t in self.tops]
        if self.free:
            width = left + columns * self.cell + sum(self.sizes) + 16
            draft.size = max(width / 72, 2.6), self._height(heads)
            draft.grows = True
            draft.closer = 1.0  # the columns are just as wide as their texts
        self._draw(texts, heads, shares)
        entries = [
            Entry(
                text, "bar", {"facecolor": color, "edgecolor": EDGE, "linewidth": 0.4}
            )
            for text, color in (("Value", THERE), ("No value", GONE))
        ]
        draft.legend(entries)

    def _counts(self, form: str) -> tuple[list[list[str]], list[str]]:
        """The numbers at the right, a list for each column, and their headings."""
        found, texts, heads = self.found, [], []
        columns = [
            (name or "Subjects", int(g.sum()), [counts[j] for _, counts in found.rows])
            for j, (name, g) in enumerate(found.groups)
        ]
        if form == "all" and len(columns) > 1:
            single = [g.kind == SINGLE for g in found.kept]
            many = [
                sum(n for n, one in zip(counts, single, strict=True) if one)
                for _, counts in found.rows
            ]
            columns = [("Subjects", int(found.inside.sum()), many)]
        for name, size, many in columns:
            share = [
                f" ({self.draft.number(100 * n / size, 1)}%)" if n else "" for n in many
            ]
            if form == "n":
                share = [""] * len(many)
            texts.append([f"{n}{more}" for n, more in zip(many, share, strict=True)])
            lines = wrapped(name, 50 if form == "n" else 80, SIZE)
            heads.append("\n".join([*lines, f"(n = {size})"]))
        return texts, heads

    def _height(self, heads: Sequence[str]) -> float:
        top = max(h.count("\n") + 1 for h in heads) * SIZE * 1.25
        high = max(wide(line) for t in self.tops for line in t.split("\n")) + 4
        lines = max(t.count("\n") + 1 for t in self.tops) * SIZE * 1.25
        top = max(top, high if self.turned else lines)
        below = sum(self._line(s) for s in self.side) + STEP
        rows = max(len(self.found.rows), 1) * ROW
        return float((top + rows + below + STEP * bool(self.found.top) + 24) / 72)

    def _line(self, text: str) -> float:
        return max(ROW, 5 + 1.2 * SIZE * (text.count("\n") + 1))

    def _draw(
        self, texts: list[list[str]], heads: list[str], shares: list[list[str]]
    ) -> None:
        """One unit of the axes is one point, if the page has the size it asks for."""
        from matplotlib.patches import Rectangle

        found, draft, cell = self.found, self.draft, self.cell
        (ax,) = draft.page()
        grid = len(found.columns) * cell
        for y, (kind, _) in enumerate(found.rows):
            if kind is None:
                what = f"{found.rare} rarer patterns"
                box = Rectangle((0, y * ROW), grid, ROW, fc="none", ec="none")
                ax.add_patch(box)
                ax.text(
                    grid / 2, (y + 0.5) * ROW, what, ha="center", va="center_baseline"
                )
                continue
            for i, no in enumerate(kind):
                box = Rectangle(
                    (i * cell, y * ROW), cell, ROW, fc=GONE if no else THERE,
                    ec="white", lw=1.2 if cell > 14 else 0.6,
                )  # fmt: skip
                ax.add_patch(box)
                draft.tag(box, "missing" if no else "there", found.columns[i])
                draft.count("missing" if no else "there", 1)
        middles, x = [], grid
        for column, size in zip(texts, self.sizes, strict=True):
            middles.append(x + (size + GAP / 2) / 2)
            for y, text in enumerate(column):
                ax.text(middles[-1], (y + 0.5) * ROW, text, ha="center",
                        va="center_baseline", parse_math=False)  # fmt: skip
            x += size
        down = max(len(found.rows), 1) * ROW
        names, places = [], []
        if len(found.groups) > 1:
            names, places = ["Missing (%)"], [down + 0.6 * STEP]
            down += STEP
        else:
            down += 4
        narrow = max([wide(t) + 2 for c in shares for t in c], default=0) > cell
        for j, side in enumerate(self.side):
            high = self._line(side)
            for i, column in enumerate(shares):
                ax.text((i + 0.5) * cell, down + high / 2, column[j], ha="center",
                        va="center" if narrow else "center_baseline",
                        rotation=90 if narrow else 0)  # fmt: skip
            names.append(side)
            places.append(down + high / 2)
            down += high
        ax.set_xlim(0, x)
        ax.set_ylim(down, 0)
        ax.xaxis.tick_top()
        ax.xaxis.set_label_position("top")
        at = [(i + 0.5) * cell for i in range(len(found.columns))] + middles
        ax.set_xticks(at, [*self.tops, *heads], parse_math=False, va="bottom")
        for tick in ax.get_xticklabels()[: len(found.columns)]:
            tick.set_rotation(90 if self.turned else 0)
        ax.set_yticks(places, names, parse_math=False)
        if len(found.groups) > 1:
            ax.get_yticklabels()[0].set_fontweight("bold")
        ax.tick_params(length=0, pad=4)
        for spine in ax.spines.values():
            spine.set_visible(False)
        said = draft.only_label("x")
        top = draft.heading(found.top) if said is None else said
        if top:
            ax.set_xlabel(top, parse_math=False, labelpad=5, x=grid / 2 / x)
        ax.set_ylabel(draft.only_label("y") or "", parse_math=False)


def _cut(text: str, lines: int) -> str:
    """The first lines of a long name."""
    parts = text.split("\n")
    return (
        text
        if len(parts) <= lines
        else "\n".join(parts[:lines]) + " \N{HORIZONTAL ELLIPSIS}"
    )
