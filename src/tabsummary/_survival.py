"""The time to an event: its columns, its unit, and the curves of a figure."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, replace
from itertools import product
from typing import TYPE_CHECKING, Any

import numpy as np

from . import _print
from ._ask import Ask, Block, event_of, group_masks
from ._data import Codes, Data, Floats, Mask, text_of
from ._errors import InputError, one_of
from ._groups import Group
from ._words import read_times

if TYPE_CHECKING:
    from .stat.survival import Curve

DAYS = {"days": 1.0, "weeks": 7.0, "months": 30.4375, "years": 365.25}


# ---- what was asked


@dataclass(frozen=True)
class Times:
    """The two columns, read and checked."""

    column: str
    label: str
    time: Floats
    """In the unit that prints, ``nan`` where there is none."""
    happened: Mask
    known: Mask
    """Rows with a time, and with an answer to: did it happen?"""
    at: tuple[float, ...]
    unit: str
    places: _print.Places
    """Decimals of the times, as the data have them."""


def times_of(ask: Ask) -> Times:
    """What the question means. Read once."""
    out: Times = ask.once("times", lambda: _read(ask))
    return out


def _read(ask: Ask) -> Times:
    from .stat.survival import CONF_TYPES

    data, said = ask.data, ask.options
    one_of(said["method"], CONF_TYPES, "method")
    column, label = _column(said["time"], data)
    time = data.times(column)
    unit, factor = _units(said["time_unit"], said["show_in"])
    happened, known, _ = event_of(data, said["event"], said["empty"])
    known &= ~np.isnan(time)
    time = np.where(known, time / factor, np.nan)
    if unit and unit.casefold() not in label.casefold():
        label = f"{label}, {unit}"
    last = float(np.nanmax(time)) if known.any() else 0.0
    own = _print.places(time[known])
    moments = _moments(said["at"], last)
    if factor != 1 and known.any() and moments and min(moments) > last:
        raise InputError(
            f"at=: the last time is {last:.3g} {unit}, before {min(moments):g}. "
            f"at= counts in {unit}, because show_in={unit!r}."
        )
    return Times(
        column, label, time, happened & known, known, moments,
        unit, _print.Places(own.same, own.same, own.same),
    )  # fmt: skip


def _column(said: Any, data: Data) -> tuple[str, str]:
    """The column of ``time=`` and its label: ``"days"``, ``{"days": "Days"}``."""
    if isinstance(said, str):
        return data.need(said, "time="), data.label(said)
    if isinstance(said, Mapping) and len(said) == 1:
        [(name, label)] = said.items()
        return data.need(name, "time="), str(label)
    raise InputError(
        f'time=: write the name of one column, time="months", not {said!r}.'
    )


def _units(have: str | None, want: str | None) -> tuple[str, float]:
    if f"{have}s" in DAYS:  # "cycles" is a unit of the user, "day" a mistake
        one_of(have, DAYS, "time_unit")
    if want is None:
        return have or "", 1.0
    if have is None:
        raise InputError('show_in= needs the unit of the data: time_unit="days".')
    one_of(have, DAYS, "time_unit")
    one_of(want, DAYS, "show_in")
    return want, DAYS[want] / DAYS[have]


def _moments(at: Any, last: float) -> tuple[float, ...]:
    out = () if at is None else read_times(at, last)
    if any(not t >= 0 for t in out):
        raise InputError("at=: a time is negative. Times start at 0.")
    return tuple(dict.fromkeys(out))


# ---- the curves


@dataclass(frozen=True)
class GroupCurve:
    """One line of a figure, and all that belongs to it."""

    within: str
    group: Group
    curve: Curve
    """``.time``, ``.survival``, ``.conf_low``, ``.conf_high``, ``.steps()``,
    ``.at_risk_at([0, 6, 12])``."""


def curves(ask: Ask) -> list[GroupCurve]:
    """All curves of a figure, plot by plot, in the order of the groups."""
    return [
        GroupCurve(block.text, g, curve_of(ask, block, g))
        for block in ask.blocks()
        for g in ask.groups
    ]


def _pair(ask: Ask, block: Block, g: Group) -> tuple[Floats, Floats]:
    """Times and events of one group."""
    t = times_of(ask)
    rows = group_masks(ask, block)[g.key] & t.known
    return t.time[rows], t.happened[rows].astype(np.float64)


def curve_of(ask: Ask, block: Block, g: Group) -> Curve:
    from .stat.survival import kaplan_meier

    out: Curve = ask.once(
        ("curve", block.text, g.key),
        lambda: kaplan_meier(
            *_pair(ask, block, g),
            conf_type=ask.options["method"],
            confidence=ask.confidence,
        ),
    )
    return out


def _middle(ask: Ask, places: _print.Places) -> _print.Places:
    """The decimals of a median."""
    more = replace(places, centre=places.data + 1)
    return more if _needs_more(ask, places) else places


def _needs_more(ask: Ask, places: _print.Places) -> bool:
    """A median between two days, 33.5, needs one decimal more than the days.

    All plots have the same decimals.
    """

    def look() -> bool:
        step = 10.0**-places.data
        for block, g in product(ask.blocks(), ask.groups):
            curve = curve_of(ask, block, g)
            for share in (0.25, 0.5, 0.75):
                a = curve.quantile(share)
                for v in (a.estimate, a.conf_low, a.conf_high):
                    if v is None or v != v or np.isclose(curve.time, v).any():
                        continue
                    if abs(v / step - round(v / step)) > 1e-6:
                        return True
        return False

    out: bool = ask.once("half", look)
    return out


def _percent(share: float | None) -> float | None:
    return None if share is None else 100 * share


# ---- what the reader must know


def _repeated(ask: Ask, times: Times) -> str:
    """The note about rows that look like several for each subject, without ``id=``.

    A column that names the subject has many values. It is unique for each value of
    another column, and nearly every subject has nearly all of those.
    """
    data = ask.data
    known = {times.column, *ask.options["event"], *ask.people.by, ask.panels}
    if ask.people.id is not None:
        return ""
    for block in ask.blocks():
        rows = np.flatnonzero(block.mask & np.any(ask.rows.groups, axis=0))
        for name in (n for n in data.names if n not in known):
            codes, values = data.codes(name)
            own = codes[rows]
            kinds = len(np.unique(own))
            number = data.is_number(name)
            if kinds < (20 if number else 10) or len(rows) < 1.5 * kinds:
                continue
            whole = not number or all(float(v).is_integer() for v in values)
            if own.min() < 0 or not whole:
                continue
            found = _visit_of(ask, rows, own, {name, *known})
            if found is None:
                continue
            visit, best = found
            each = len(np.unique(data.codes(visit)[0][rows]))
            if len(rows) >= 0.75 * kinds * each:
                return (
                    f"Each row of the data is counted as one subject, but {name} "
                    f"repeats for each {visit}. Write id={name!r}, or choose one "
                    f"with where={{{visit!r}: {best!r}}}."
                )
    return ""


def _visit_of(
    ask: Ask, rows: Codes, subject: Codes, known: Collection[str | None]
) -> tuple[str, str | None] | None:
    """A column that makes the rows of a subject different, and its best value.

    With this value nobody has two rows, and at least half of the subjects have one. So
    a date, a result or a number of the row is never the advice.
    """
    data = ask.data
    _, key = np.unique(subject, return_inverse=True)
    every = int(key.max(initial=-1)) + 1
    found = []
    for name in data.names:
        if name in known or name == ask.options.get("id"):
            continue
        codes, values = data.codes(name)
        own = codes[rows]
        kinds, sizes = np.unique(own, return_counts=True)
        kept = [
            (-int(size), -int(c)) for c, size in zip(kinds, sizes, strict=True)
            if 2 * size >= every and len(np.unique(key[own == c])) == size
        ]  # fmt: skip
        if not kept or len(kinds) < 2:
            continue
        if len(np.unique(np.c_[key, own], axis=0)) < len(rows):
            continue
        texts = {int(c): text_of(values[c]) if c >= 0 else "empty" for c in kinds}
        best = -min(kept)[1]
        number = data.is_number(name) or data.is_date(name)
        long = max(map(len, texts.values()))  # of a code and its long name, the code
        rank = (min(kept)[0], number, len(kinds), long, name)
        found.append((rank, (name, texts[best] if best >= 0 else None)))
    return min(found, key=lambda one: one[0])[1] if found else None
