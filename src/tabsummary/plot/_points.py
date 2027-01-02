"""What the figures with one point for each row share: groups, panels, symbols, axes."""

from __future__ import annotations

import re
from collections.abc import Callable, Container, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from .._ask import Ask
from .._data import Codes, Floats, Mask, is_frame, text_of
from .._errors import InputError, nearest
from .._groups import SINGLE, Group, unnamed
from . import _axes, _read
from ._base import Draft
from ._spec import Mark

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
        raise InputError("panels=: write one variable.")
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
    """``safety.plot.scatter("AGE", "WEIGHT")`` has no table before its variables."""
    if data is None or is_frame(data):
        return data, one, two
    if is_frame(one):
        raise InputError(f"Write the table first, then the variable {data!r}.")
    if two is not None:
        raise InputError("Write the table first, then two variables.")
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


# ---- names beside some points


NO_NAMES = 'no point has a name. Write the ids in {}(): label_points=["1015", "1022"].'


def named_subjects(
    asked: Ask, said: Any, drawn: Container[str], note: Callable[[str], None],
    also: Sequence[str] = (),
) -> list[str] | None:  # fmt: skip
    """The subjects of ``label_points=`` that have a point. ``None``: not asked.

    ``drawn``: all that have one. A note says who has none. ``also``: a word that
    ``label_points=`` knows beside the ids, for the errors.
    """
    if said is None:
        return None
    if isinstance(said, int | float | np.number) and not isinstance(said, bool):
        raise InputError(
            "label_points=: a number is only for volcano(), where it means the "
            f'smallest p-values. Here write a list of ids: label_points=["{said}"].'
        )
    if isinstance(said, Mapping) or not hasattr(said, "__iter__"):
        raise InputError(f'label_points=: write a list of ids, ["1015"], not {said!r}.')
    if asked.people.id is None:
        raise InputError(
            "label_points=: the figure needs to know who is who. Write id=, the "
            "variable that identifies the subject."
        )
    names = _read.subject_names(asked)
    out: list[str] = []
    without: list[str] = []
    for one in dict.fromkeys(map(text_of, [said] if isinstance(said, str) else said)):
        if one not in names:
            raise InputError(
                f"label_points=: there is no {asked.people.id} {one!r}. "
                + nearest(one, [*also, *names], "There are")
            )
        (out if one in drawn else without).append(one)
    if without:
        has = "has" if len(without) == 1 else "have"
        note(f"Not named: {', '.join(without)}, who {has} no point in this figure.")
    return out


@dataclass(frozen=True)
class Named:
    """A point with its name."""

    x: float
    y: float
    group: str
    name: str
    about: float | None = None
    """See ``Mark.about``."""


def name_marks(points: Iterable[Named], must: bool = True, **more: Any) -> list[Mark]:
    """The names beside their points. The first has the first choice of a place.

    Points at one place have one text.
    """
    places: dict[tuple[float, float], list[Named]] = {}
    for one in points:
        places.setdefault((one.x, one.y), []).append(one)
    out = []
    for (x, y), same in places.items():
        groups = {one.group for one in same}
        text = "; ".join(dict.fromkeys(one.name for one in same))
        about = None if same[0].about is None else np.array([same[0].about])
        out.append(
            Mark("data_labels", "text", np.array([x]), np.array([y]), texts=(text,),
                 group=groups.pop() if len(groups) == 1 else "", free=True, lead=True,
                 must=must, about=about, **more)
        )  # fmt: skip
    return out


# ---- axes


_IN_BRACKETS = re.compile(r"[(\[]([^()\[\]]+)[)\]]$")


def one_scale(label_x: str, label_y: str, x: Floats, y: Floats, log: str = "") -> bool:
    """Do both axes measure the same, so that they need the same limits?

    Not if the values of one axis would fill less than a third of it.
    """
    units = [_IN_BRACKETS.search(v.strip()) for v in (label_x, label_y)]
    if None in units or len({u[1] for u in units if u}) > 1 or not len(x):
        return False
    if len(log) == 1:
        return False
    if log:
        x, y = np.log(x), np.log(y)
    whole = np.ptp(np.concatenate([x, y]))
    return bool(min(np.ptp(x), np.ptp(y)) >= whole / 3)


def short(value: float) -> str:
    """A limit in a note: three digits are enough."""
    value = float(f"{value:.3g}") if abs(value) >= 1 else round(value, 2)
    return _axes.plain_text(value)
