"""What the figures with one point for each row share: groups, panels, symbols, axes."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

import numpy as np

from .. import _print
from .._ask import Ask
from .._data import Codes, Floats, Mask, is_frame
from .._errors import InputError
from .._groups import SINGLE, Group, unnamed
from . import _axes, _read
from ._base import SIZE, Draft, Entry, point_look, wide, wrapped
from ._colors import INK, SOFT, Style, styled
from ._labels import Label, place_labels
from ._marks import read_marks

EVERYBODY = "All subjects"
SIGNS = {
    "at or below": "\N{LESS-THAN OR EQUAL TO}",
    "at or above": "\N{GREATER-THAN OR EQUAL TO}",
}
CLOSE = 600
"""Up to so many points, each one says its name when the mouse is on it."""


def name_of(group: Group) -> str:
    return ", ".join(group.names)


def by_label(asked: Ask) -> str:
    """What the groups are. ``labels=`` of the call wins over the subject data."""
    known = {**asked.people.table.labels, **asked.data.labels}
    return " and ".join(known.get(b) or b for b in asked.people.by)


def single_groups(asked: Ask) -> tuple[list[str], Codes]:
    """The groups that are not joined, and for each row its group, -1 for none."""
    if not asked.people.by:
        return [EVERYBODY], np.where(asked.rows.subject >= 0, 0, -1)
    code = np.full(asked.data.count, -1, np.int64)
    names: list[str] = []
    for group, rows in zip(asked.groups, asked.rows.groups, strict=True):
        if group.kind == SINGLE:
            code[rows] = len(names)
            names.append(name_of(group))
    return names, code


def all_groups(asked: Ask) -> list[tuple[str, Group, Mask]]:
    """Every group with its rows. Joined groups and the total are there too."""
    if not asked.people.by:
        return [(EVERYBODY, asked.groups[0], asked.rows.subject >= 0)]
    return [
        (name_of(g), g, rows)
        for g, rows in zip(asked.groups, asked.rows.groups, strict=True)
    ]


def row_panels(asked: Ask, said: Any, draft: Draft) -> tuple[list[str], Codes]:
    """``panels=``: the headings, and for each row its panel, -1 for none.

    The rows of one subject can lie in several panels, for example in two visits.
    """
    if said is None:
        return [""], np.zeros(asked.data.count, np.int64)
    if not isinstance(said, str):
        raise InputError("panels=: write one column.")
    if said not in asked.data.names:
        split = _read.split_by(asked, said, "panels=")
        code = np.append(split.code, -1)[asked.rows.subject]
        names, label = split.levels, split.label
    else:
        levels = _read.values_in_order(asked, asked.data, said)
        code = np.full(asked.data.count, -1, np.int64)
        for i, level in enumerate(levels):
            code[level.mask] = i
        names, label = [v.label for v in levels], asked.data.label(said)
        other = unnamed(asked.data, said, levels) & (asked.rows.subject >= 0)
        if levels and other.any():
            draft.note(
                f"Not shown: {asked.who(other, records=True)} with another value of "
                f"{_read.in_text(label)}."
            )
    empty = (code < 0) & (asked.rows.subject >= 0)
    if empty.any() and said not in asked.levels:
        what = f"{asked.who(empty, records=True)} with missing {_read.in_text(label)}"
        draft.note(f"Not shown: {what}.")
    return names or [""], code


def rows_text(count: int) -> str:
    return "1 row" if count == 1 else f"{count} rows"


def split_two(data: Any, one: Any, two: Any) -> tuple[Any, Any, Any]:
    """``safety.plot.scatter("AGE", "WEIGHT")`` has no table before its columns."""
    if data is None or is_frame(data):
        return data, one, two
    if is_frame(one):
        raise InputError(f"Write the table first, then the column {data!r}.")
    if two is not None:
        raise InputError("Write the table first, then two columns.")
    return None, data, one


def say_missing(
    asked: Ask, draft: Draft, use: Mask, gone: Mapping[str, Mask], none: str = ""
) -> None:
    """The note on what cannot be shown. ``use``: the rows that count.

    ``gone``: the reason, and its rows. Subjects are counted if each has one row,
    otherwise rows.
    """
    subject = asked.rows.subject
    inside = _read.in_groups(asked)
    here = np.zeros(asked.people.count, bool)
    here[subject[use]] = True
    without = {none or "with no row in the data": int((inside & ~here).sum())}
    lost, left = {}, use.copy()
    for reason, rows in gone.items():
        lost[reason] = int((rows & left).sum())
        left &= ~rows
    if use.sum() == here.sum():
        draft.note(_read.not_shown(int(inside.sum()), without | lost))
        return
    draft.note(_read.not_shown(int(inside.sum()), without))
    if lost := {k: n for k, n in lost.items() if n}:
        count = sum(lost.values())
        why = ", ".join(f"{n} {reason}" for reason, n in lost.items())
        is_are = "is" if count == 1 else "are"
        draft.note(f"{count} of {int(use.sum())} records {is_are} not shown: {why}.")


# ---- numbers in legends and notes


def p_text(draft: Draft, value: float) -> str:
    p = draft.local(_print.p_value(value, ".3f"))
    return f"p {p}" if p[0] in "<>" else f"p = {p}"


def digits(*values: float) -> int:
    """So many decimals that the largest number has three digits."""
    size = max((abs(v) for v in values if np.isfinite(v)), default=0.0)
    return int(np.clip(2 - np.floor(np.log10(size)), 0, 8)) if size else 2


def with_interval(
    draft: Draft, value: float | None, low: Any, high: Any, decimals: int
) -> str:
    """``"0.42 (0.10, 0.74)"``, and NE for what cannot be estimated."""
    if value is None or not np.isfinite(value):
        return "NE"
    ends = "NE" if low is None or not np.isfinite([low, high]).all() else ""
    ends = ends or draft.interval(low, high, decimals)
    return f"{draft.number(value, decimals)} ({ends})"


# ---- how points look


def symbol_size(count: int) -> float:
    """Many points are drawn small."""
    return 5.4 if count <= 150 else 4.6 if count <= 400 else 3.4


def cloud_look(style: Style, count: int, alone: bool = False) -> Any:
    """Full and empty symbols in turn, so that groups differ without color."""
    full = style.own or (style.place % 2 == 1 and not alone)
    look = point_look(style.marker, style.line, full)
    size = symbol_size(count)
    if not full:
        look |= {"markerfacecolor": "none", "markeredgewidth": 0.9}
        size *= 0.92
    return look | {"markersize": size}


def group_looks(
    asked: Ask, names: Sequence[str], words: Mapping[str, Any]
) -> dict[str, Style]:
    return styled(names, words, places=asked.people.places)


def draw_cloud(
    draft: Draft, ax: Any, name: str, x: Floats, y: Floats, group: Codes,
    looks: Sequence[Mapping[str, Any]], tips: Sequence[str], many: int,
) -> int:  # fmt: skip
    """The points in the order of the data, so that no group hides another.

    A point beyond an axis that the user made shorter stands as a triangle at the edge.
    Gives how many they are. ``many``: points in the whole figure.
    """
    x0, x1 = sorted(ax.get_xlim())
    y0, y1 = sorted(ax.get_ylim())
    at_x, at_y = np.clip(x, x0, x1), np.clip(y, y0, y1)
    signs = np.full(len(x), "", dtype=object)
    for sign, out in (("<", x < x0), (">", x > x1), ("v", y < y0), ("^", y > y1)):
        signs[out] = sign
    turned = {"<": ">", ">": "<"} if ax.xaxis_inverted() else {}
    turned |= {"^": "v", "v": "^"} if ax.yaxis_inverted() else {}
    single = many <= CLOSE
    for i in np.flatnonzero((signs != "") | single).tolist():
        look = dict(looks[int(group[i])])
        if signs[i]:
            full = {"markerfacecolor": look["color"], "markeredgecolor": INK}
            look |= {
                "marker": turned.get(signs[i], signs[i]),
                "markersize": 5.5,
                **full,
            }
        draft.points(ax, name, [at_x[i]], [at_y[i]], look, tips[i] if single else None)
    if not single:
        for g, one in enumerate(looks):
            rows = (group == g) & (signs == "")
            if rows.any():
                draft.points(ax, name, x[rows], y[rows], one)
    draft.count(name, len(x))
    return int((signs != "").sum())


def covered_text(count: int) -> str:
    if count == 1:
        return "1 point coincides with another point."
    return f"{count} points coincide with another point." if count else ""


def beyond_text(count: int) -> str:
    if count == 1:
        return "Triangle at the edge = 1 point outside the axis range."
    return (
        f"Triangles at the edge = {count} points outside the axis range."
        if count
        else ""
    )


def draw_marks(
    asked: Ask, draft: Draft, said: Any,
    points: Mapping[int, tuple[Any, float, float]], possible: Mask | None = None,
) -> list[Any]:  # fmt: skip
    """``marks=``: a symbol on the point of a subject. ``points``: where it stands.

    ``possible``: the subjects that ``{"possible": True}`` means.
    """
    if said is None:
        return []
    shown = np.zeros(asked.people.count, bool)
    shown[list(points)] = True
    found = read_marks(asked, said, draft, shown, None, possible)
    for mark in found:
        for subject in np.unique(mark.subject):
            ax, x, y = points[int(subject)]
            look = {**mark.look, "zorder": 4}
            if mark.around:
                look |= {"markersize": 9.5, "markerfacecolor": "none"}
            draft.points(ax, mark.name, [x], [y], look)
        draft.count(mark.name, mark.people)
    if any(any(mark.texts) for mark in found):
        draft.later.append(lambda: _name_points(draft, found, points))
    return found


def _name_points(
    draft: Draft, found: Sequence[Any], points: Mapping[int, tuple[Any, float, float]]
) -> None:
    """``"text"`` of the marks, where no text covers another one or a point."""
    says: dict[int, list[str]] = {}
    for mark in found:
        for subject, text in zip(mark.subject.tolist(), mark.texts, strict=True):
            if text and text not in says.setdefault(subject, []):
                says[subject].append(text)
    lost = 0
    for ax in dict.fromkeys(p[0] for p in points.values()):
        x0, x1 = sorted(ax.get_xlim())
        y0, y1 = sorted(ax.get_ylim())
        inside = {
            s: (x, y) for s, (own, x, y) in points.items()
            if own is ax and x0 <= x <= x1 and y0 <= y <= y1
        }  # fmt: skip
        labels = [
            Label(", ".join(says[s]), *at) for s, at in inside.items() if says.get(s)
        ]
        lost += place_labels(draft, ax, labels, [*inside.values()])
    if lost:
        draft.note(f"{lost} marked points not labeled because of limited space.")


def one_point_each(subject: Codes, word: str) -> None:
    """``marks=`` belongs to subjects, so each may have only one point."""
    if len(np.unique(subject)) < len(subject):
        raise InputError(
            f"{word}: a subject has several points, so it is not clear which one is "
            "meant. Choose one row for each subject with where=, or leave it out."
        )


def one_row_each(asked: Ask, shown: Codes, panel: Codes) -> None:
    """A percent of subjects needs one value of each subject, in each panel."""
    subject = asked.rows.subject[shown]
    order = np.lexsort((panel[shown], subject))
    same = (np.diff(subject[order]) == 0) & (np.diff(panel[shown][order]) == 0)
    if same.any():
        who = _read.subject_names(asked)[subject[order][int(np.argmax(same))]]
        raise InputError(
            f"{asked.name}(): subject {who} has several rows. Choose one row for each "
            'subject, where={"visit": "Week 24"}, or a small figure for each visit, '
            'panels="visit".'
        )


def group_entries(
    names: Sequence[str], looks: Sequence[Any], counts: Any
) -> list[Entry]:
    return [
        Entry(f"{name} (n = {n})", "point", look)
        for name, look, n in zip(names, looks, counts, strict=True)
    ]


# ---- axes


def same_axes(draft: Draft) -> None:
    """What the user says about one axis holds for the other too, if both must agree."""
    x, y = draft.x, draft.y
    shared = ("ticks", "min", "max", "scale", "base", "show", "reverse")
    for one, other, name in ((x, y, "x"), (y, x, "y")):
        copied = {
            k: getattr(other, k)
            for k in shared
            if k in other.said and k not in one.said
        }
        if copied:
            changed = replace(one, **copied, said=one.said | copied.keys())
            setattr(draft, name, changed)


def log_unless_said(draft: Draft, *which: str) -> None:
    for name in which:
        says = getattr(draft, name)
        if "scale" not in says.said:
            setattr(draft, name, replace(says, scale="log"))


def set_axis(
    draft: Draft, ax: Any, which: str, values: Floats, label: str, most: int = 8
) -> None:
    """The axis for these values.

    A log axis from power to power is half empty, so it ends near the last value.
    """
    low, high = (float(values.min()), float(values.max())) if len(values) else (1, 10)
    log = getattr(draft, which).log
    if log:
        low, high = low / 1.15, high * 1.15
    ends = "data" if log else "ticks"
    draft.axis(ax, which, low, high, label, ends=ends, most=most)


_IN_BRACKETS = re.compile(r"[(\[]([^()\[\]]+)[)\]]$")


def one_scale(draft: Draft, label_x: str, label_y: str, x: Floats, y: Floats) -> bool:
    """Do both axes measure the same, so that they need the same limits?

    Not if the user made them different, and not if the values of one axis would fill
    less than a third of it.
    """
    if draft.dated["x"] or draft.dated["y"]:
        return False
    labels = (draft.x.label or label_x, draft.y.label or label_y)
    units = [_IN_BRACKETS.search(v.strip()) for v in labels]
    if None in units or len({u[1] for u in units if u}) > 1 or not len(x):
        return False
    said = ("ticks", "min", "max", "scale", "base", "reverse")
    if any(getattr(draft.x, k) != getattr(draft.y, k) for k in said):
        return False
    if draft.x.log:
        x, y = np.log(x), np.log(y)
    whole = np.ptp(np.concatenate([x, y]))
    return bool(min(np.ptp(x), np.ptp(y)) >= whole / 3)


def check_log(draft: Draft, which: str, values: Floats) -> None:
    if getattr(draft, which).log and (values <= 0).any():
        raise InputError(
            f"{which}_axis=: a log axis has no place for a value of 0 or less. Leave "
            "these rows out with where=."
        )


def diagonal(ax: Any) -> None:
    """The line where both values are equal."""
    low = max(ax.get_xlim()[0], ax.get_ylim()[0])
    high = min(ax.get_xlim()[1], ax.get_ylim()[1])
    ax.plot([low, high], [low, high], color=SOFT, lw=0.8, zorder=1.5)


def broken(text: str, room: float) -> str:
    """A long label in lines, so that it fits along its axis of ``room`` points."""
    return "\n".join(wrapped(text, room, SIZE))


def short(draft: Draft, value: float) -> str:
    """A limit in a note: three digits are enough."""
    value = float(f"{value:.3g}") if abs(value) >= 1 else round(value, 2)
    return _axes.plain_text(value, draft.mark)


def table_width(heads: Sequence[str], entries: Sequence[Entry]) -> float:
    """How wide a legend with columns gets, in points."""
    rows = [[e.label, *e.cells] for e in entries]
    columns = zip(heads, *rows, strict=True)
    return 14 + sum(
        16 + max([wide(head, True), *map(wide, texts)]) for head, *texts in columns
    )


def small_table(
    draft: Draft, entries: Sequence[Entry], heads: Sequence[str], label: str
) -> float:
    """The groups in the legend with numbers beside them, or only their names.

    ``label``: what they are. Gives the width that the page needs, in inches.
    """
    if not heads:
        draft.legend(entries, label)
        return (max(wide(e.label) for e in entries) + 90) / 72
    heads = [label, *heads]
    draft.legend(entries, "", heads)
    return table_width(draft.sections[-1].heads, entries) / 72 + 0.6


def how_many(
    asked: Ask, group: Codes, shown: Codes, groups: int, panels: int
) -> list[int]:
    """The n in the legend: the points of each group.

    With small figures it is the number of subjects, because the same subject can stand
    in each of them.
    """
    own = [asked.rows.subject[shown[group[shown] == i]] for i in range(groups)]
    return [len(np.unique(s)) if panels > 1 else len(s) for s in own]


def no_table(said: Any) -> None:
    """``legend_numbers=`` was written, but no legend has a place for it."""
    if not isinstance(said, bool):
        raise InputError(
            "legend_numbers=: this figure has no legend with several groups. Its "
            "numbers stand in the plot and the notes. texts= changes the words there."
        )


def square_size(draft: Draft, panels: int, width: float = 7.2) -> tuple[float, float]:
    """The page for square plots, up to three in a row."""
    if panels == 1:
        return 4.7, 4.5
    across, down = draft.grid(panels)
    one = (width - 0.6) / across if across > 1 else 3.2
    width = width if across > 1 else 4.0
    return width, 0.65 + down * (one + 0.28)
