"""Numbers of each group, visit by visit, for the figures over time.

They are read as `ts.over_time` reads them, and calculated by the same functions as in
the tables. Here is also the axis of the visits, with the numbers below it.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cached_property
from itertools import pairwise
from typing import Any

import numpy as np

from .._ask import Ask, Block
from .._board import Board, Have
from .._data import Codes, Data, Floats, Mask, text_of
from .._errors import InputError, nearest
from .._groups import Group, Level, levels_of, many, unnamed
from .._print import Places, places
from .._steps import Look
from .._summary import METHODS, describe, no_logarithm
from .._words import MEASURED, Pattern, kind_of, read_all
from ..stat._input import confidence_level
from . import _axes, _dates, _read
from ._base import HIGH, SIZE, STEP, WIDE, Draft, lines_of, rows_below, wide, wrapped

# ---- what to show: "mean (ci)"


@dataclass(frozen=True)
class Show:
    """A number in the middle, and what its bar means."""

    pattern: Pattern
    centre: str
    spread: tuple[str, ...]
    """``("mean ci",)``, ``("sd",)``, ``("q1", "q3")`` or nothing."""
    up: bool = False
    """Only the upper half of the bar."""

    @property
    def names(self) -> tuple[str, ...]:
        return (self.centre, *self.spread)

    def of(self, found: Mapping[str, Any]) -> tuple[float, float, float]:
        """The middle and both ends, ``nan`` for what cannot be calculated."""
        nan = float("nan")
        middle = _number(found.get(self.centre))
        if not self.spread:
            return middle, nan, nan
        if len(self.spread) == 2:
            low, high = (_number(found.get(s)) for s in self.spread)
        elif self.spread[0].endswith(" ci"):
            low, high = map(_number, found.get(self.spread[0]) or (nan, nan))
        elif self.spread[0] == "geometric sd":
            factor = _number(found.get("geometric sd"))
            low, high = middle / factor, middle * factor
        else:
            wide_by = _number(found.get(self.spread[0]))
            low, high = middle - wide_by, middle + wide_by
        if not (np.isfinite(low) and np.isfinite(high)):
            return middle, nan, nan
        return middle, low, high

    def note(self, confidence: float) -> str:
        """What the bars are."""
        if not self.spread:
            return ""
        first, *more = self.spread
        middle = self.centre
        if self.up:
            return self._up(first, more, confidence)
        if first.endswith(" ci"):
            how = METHODS.get(first, "")
            return f"Error bars = {confidence * 100:.10g}% CI for the {middle} ({how})."
        if first == "geometric sd":
            return (
                "Error bars = geometric mean divided and multiplied by the geometric "
                "SD."
            )
        if not more:
            what = {"sd": "SD", "se": "SE"}[first]
            return f"Error bars = {middle} \N{PLUS-MINUS SIGN} {what}."
        rule = "" if first == "min" else f" ({METHODS['median']})"
        texts = [_NAMES.get(s, f"P{s[1:]}") for s in self.spread]
        return f"Error bars = {texts[0]} to {texts[1]}{rule}."

    def _up(self, first: str, more: Sequence[str], confidence: float) -> str:
        middle = self.centre
        if first.endswith(" ci"):
            end = f"upper limit of the {confidence * 100:.10g}% CI"
            return f"Error bars = {middle} to {end} ({METHODS.get(first, '')})."
        if first == "geometric sd":
            return "Error bars = geometric mean multiplied by the geometric SD."
        if not more:
            return f"Error bars = {middle} + { {'sd': 'SD', 'se': 'SE'}[first]}."
        rule = "" if first == "min" else f" ({METHODS['median']})"
        end = _NAMES.get(more[0], f"P{more[0][1:]}")
        return f"Error bars = {middle} to {end}{rule}."


_NAMES = {
    "q1": "first quartile", "q3": "third quartile", "min": "minimum", "max": "maximum",
}  # fmt: skip
CENTRES = ("mean", "median", "geometric mean")
ALONE = {"mean": ("sd", "se", "mean ci"), "median": ("median ci",),
         "geometric mean": ("geometric sd", "geometric mean ci")}  # fmt: skip


def read_show(said: Any, word: str = "stats=") -> Show:
    """Read ``"mean (ci)"``, ``"mean (se)"`` or ``"median (q1, q3)"``."""
    help_ = 'Write for example "mean (ci)", "mean (se)" or "median (q1, q3)".'
    patterns: Sequence[Pattern] = ()
    if said is not None:
        patterns = read_all(said, "mean", word)
    if len(patterns) != 1 or not patterns[0].names:
        raise InputError(f"{word}: one middle and its bar. {help_}")
    if re.search(r"\d\s*\*?\s*\b(?:sd|se)\b", str(said), re.IGNORECASE):
        raise InputError(
            f"{word}: {said!r} asks for a multiple, but the bar is one SE or one SD "
            'long. Write "mean (se)" or "mean (sd)", or "mean (ci)" for a confidence '
            "interval."
        )
    centre, *spread = patterns[0].names
    pair = len(spread) == 2 and all(
        s in _NAMES or re.fullmatch(r"p\d.*", s) for s in spread
    )
    if centre not in CENTRES:
        raise InputError(
            f"{word}: {said!r} must begin with 'mean', 'median' or 'geometric mean'. "
            + help_
        )
    if spread and not pair and (len(spread) > 1 or spread[0] not in ALONE[centre]):
        raise InputError(f"{word}: {said!r} gives no bar for the {centre}. {help_}")
    return Show(patterns[0], centre, tuple(spread))


def _number(value: Any) -> float:
    return float("nan") if value is None else float(value)


# ---- the values


@dataclass(frozen=True)
class Visit:
    """One place on the axis of time."""

    label: str
    x: float
    apart: bool = False


@dataclass
class Cell:
    """The values of one group at one visit in one small figure."""

    panel: str
    group: Group
    visit: Visit
    values: Floats
    subject: Any
    whole: int
    """Subjects of the group, also without a value."""
    behind: Any = field(repr=False)
    rows: Codes = field(default_factory=lambda: np.zeros(0, np.int64), repr=False)
    """The rows of the data with these values."""

    def find(self, names: Sequence[str], confidence: float) -> dict[str, Any]:
        """The statistics, from the code of the tables."""
        out = describe(self.values, names, confidence)
        n = len(self.values)
        return {**out, "n": n, "N": self.whole, "missing": self.whole - n}


@dataclass
class Visits:
    """Everything that a figure over time needs."""

    asked: Ask
    value: str
    time: str | None
    true_scale: bool
    """Is the time known, so that distances mean something?"""
    panels: list[str]
    visits: list[Visit]
    groups: list[Group]
    cells: dict[tuple[str, str, str], Cell]
    """By panel, group and label of the visit."""
    places: dict[str, Places]
    """Decimals for the texts, for each panel."""
    unit: str = ""
    """``weeks``, if the names of the visits say so: ``Baseline``, ``Week 4``."""
    calendar: bool = False
    """Are the visits dates without names? Then the axis has the marks of a calendar."""

    @property
    def names(self) -> list[str]:
        return [group_name(g) for g in self.groups]

    @property
    def numbered(self) -> bool:
        """Are the visits bare numbers? Then many of them need no mark each."""
        return self.calendar or (
            self.true_scale and self.asked.data.is_number(str(self.time))
        )

    def cell(self, panel: str, group: Group, visit: Visit) -> Cell:
        return self.cells[panel, group.key, visit.label]

    def of(self, panel: str) -> Iterator[Cell]:
        return (c for c in self.cells.values() if c.panel == panel)

    def here(self, panel: str) -> list[Group]:
        """The groups with subjects in this small figure. All, if there are none."""
        some = {c.group.key for c in self.of(panel) if c.whole}
        return [g for g in self.groups if g.key in some] or self.groups

    @property
    def crowd(self) -> int:
        """How many groups stand beside each other at a visit."""
        return max(len(self.here(p)) for p in self.panels)

    @property
    def label(self) -> str:
        return self.asked.data.label(self.value)

    @property
    def time_label(self) -> str:
        return "" if self.time is None else self.asked.data.label(self.time)

    def shown(self) -> int:
        """Subjects with a value in the figure."""
        found = [c.subject for c in self.cells.values()]
        return len(np.unique(np.concatenate(found))) if found else 0


def check_visits(seen: Visits, instead: str) -> None:
    """A mean at each day of a study would be one of two or three subjects."""
    if len(seen.visits) > 60:
        raise InputError(
            f"time=: {seen.time} has {len(seen.visits)} different values, too many for "
            f"{instead}. Name the column with the planned visit or week."
        )


def check_logarithms(seen: Visits, show: Show, draft: Draft, drawn: bool) -> None:
    """A group with a value of 0 or below has no geometric mean, as in the tables."""
    if not show.centre.startswith("geometric"):
        return
    why = no_logarithm(
        np.concatenate([np.zeros(0), *(c.values for c in seen.cells.values())])
    )
    if why and not drawn:
        raise InputError(
            f"stats=: a geometric mean needs values above 0. {seen.label}: {why} "
            'Write stats="mean (ci)", or choose the rows with where=.'
        )
    if why:
        draft.note(f"{seen.label}: {why} No geometric mean is shown there.")


def group_name(group: Group) -> str:
    return ", ".join(group.names)


def read_visits(
    name: str,
    data: Any,
    value: Any,
    time: Any,
    words: Mapping[str, Any],
    *,
    confidence: float = 0.95,
    apart: Any = None,
    change: Callable[[Ask, Floats], Floats] | None = None,
    on_x: bool = False,
) -> tuple[Visits, Draft]:
    """Read the table of the user. ``time=None``: one value for each subject.

    ``change``: the values as the figure needs them, for example below a limit.
    ``on_x``: the values stand on the horizontal axis, so they can be dates.
    """
    data, value = _read.split_first(data, value)
    asked = _read.question(name, data, words)
    asked.confidence = confidence_level(confidence)
    value = _read.column(asked, value, 'value, such as "weight".')
    if time is not None:
        time = asked.data.need(time, "time=")
        if asked.people.id is None:
            raise InputError(
                f"{name}(): id=: name the column with the subject. The data have "
                "several rows for each subject, and without it nobody can count them."
            )
    if (panels := words.get("panels")) is not None:
        if not isinstance(panels, str):
            raise InputError("panels=: write one column.")
        if panels not in asked.people.table.names:
            asked.data.need(panels, "panels=")
        asked.within = [panels]
    draft = Draft(name, words, asked.data, notes=asked.people.notes)
    if on_x:
        y = draft.column("x", asked.data, value, "value")
    else:
        y = asked.data.floats(value, "value")
    y = y if change is None else change(asked, y)
    levels = _time_levels(asked, time)
    out = _gather(asked, value, time, y, levels, apart, draft)
    for text in asked.lost:
        draft.note(text)
    return out, draft


def _time_levels(asked: Ask, time: str | None) -> list[Level]:
    if time is None:
        everything = np.zeros(asked.data.count, np.int64)
        return [Level("", np.array([True]), everything)]
    levels = levels_of(asked.data, time, asked.levels)
    said = asked.levels.get(time)
    if isinstance(said, Mapping):
        _check_names(asked.data, time, said, levels)
    return levels


def _check_names(
    data: Data, time: str, said: Mapping[Any, Any], levels: Sequence[Level]
) -> None:
    """``{"Week 1": "1"}`` in place of ``{"1": "Week 1"}`` would lose this visit.

    A visit that these data do not have is no error: one dictionary can serve several
    tables. But its name must not be a value that is in the data.
    """
    lost = unnamed(data, time, levels)
    codes, values = data.codes(time)
    left = {text_of(values[c]) for c in np.unique(codes[lost])}
    for (name, value), level in zip(said.items(), levels, strict=True):
        if not level.hits.any() and str(name) in left:
            raise InputError(
                f"levels=: {str(name)!r} holds {value!r}, which is not in {time}. Your "
                "name stands first, then the value of the data: "
                f"{{{time!r}: {{{text_of(value)!r}: {str(name)!r}}}}}."
            )


def _gather(
    asked: Ask, value: str, time: str | None, y: Floats, levels: list[Level],
    apart: Any, draft: Draft,
) -> Visits:  # fmt: skip
    data, subject = asked.data, asked.rows.subject
    inside = np.logical_or.reduce([subject < -1, *asked.rows.groups])
    known = inside & np.isfinite(y)
    blocks = asked.blocks()
    in_block = np.logical_or.reduce(
        [np.zeros(data.count, bool), *(b.mask for b in blocks)]
    )
    _note_rows(asked, time, levels, inside, known, in_block, draft)
    kept = [v for v in levels if (v.mask & known & in_block).any()]
    kept = kept or levels[:1]
    if not kept:  # an empty table
        kept = [Level("", np.array([True]), np.zeros(data.count, np.int64))]
    empty = [v.label for v in levels if v not in kept and (v.mask & inside).any()]
    if empty and time is not None and known.any():
        when = f"{data.label(time)} " if data.is_number(time) else ""
        where_ = ", ".join(empty) if len(empty) < 9 else f"{len(empty)} other times"
        draft.note(
            f"No values of {_read.in_text(data.label(value))} at "
            f"{when * (len(empty) < 9)}{where_}."
        )
    names = _apart(apart, [v.label for v in kept])
    kept.sort(key=lambda v: v.label in names)  # these stand at the right
    visits, true_scale, unit = _places_of(asked, time, kept, names, draft)
    panels = [", ".join(b.labels) for b in blocks] or [""]
    cells: dict[tuple[str, str, str], Cell] = {}
    decimals = {}
    for panel, block in zip(panels, blocks, strict=False):
        decimals[panel] = places(y[block.mask & known])
        groups = zip(asked.groups, asked.rows.groups, block.people.groups, strict=True)
        for g, rows, own in groups:
            for level, visit in zip(kept, visits, strict=True):
                here = block.mask & known & rows & level.mask
                _one_row_each(asked, value, time, here, visit)
                cells[panel, g.key, visit.label] = Cell(
                    panel, g, visit, y[here], subject[here], own.count,
                    asked.behind(block, level.mask), np.flatnonzero(here),
                )  # fmt: skip
    calendar = False
    if time is not None and true_scale and draft.dated["x"]:
        dates = {text_of(v) for v in data.codes(time)[1]}
        calendar = all(v.label in dates for v in visits)
        if calendar and names:
            raise InputError(
                "apart=: give this visit a name, because a date has its own place on "
                f'the axis: apart={{"End of study": "{next(iter(names))}"}}.'
            )
    out = Visits(
        asked, value, time, true_scale, panels, visits, asked.groups, cells, decimals,
        unit, calendar,
    )  # fmt: skip
    for panel in out.panels if not blocks else ():
        for g in out.groups:
            for visit in visits:
                nobody = np.zeros(0)
                cells[panel, g.key, visit.label] = Cell(
                    panel, g, visit, nobody, nobody.astype(int), g.count,
                    asked.behind(Block((), (), known, asked.people)),
                )  # fmt: skip
        decimals[panel] = Places(0, 1)
    return out


def _note_rows(
    asked: Ask, time: str | None, levels: list[Level], inside: Mask,
    known: Mask, in_block: Mask, draft: Draft,
) -> None:  # fmt: skip
    """Count everything that is not in the figure."""
    data, subject = asked.data, asked.rows.subject
    in_groups = _read.in_groups(asked)
    has_row = np.zeros(asked.people.count, bool)
    has_row[subject[inside]] = True
    has_value = np.zeros(asked.people.count, bool)
    has_value[subject[known]] = True
    reasons = {
        "with no row in the data": int((in_groups & ~has_row).sum()),
        "with no value": int((has_row & ~has_value).sum()),
    }
    draft.note(_read.not_shown(int(in_groups.sum()), reasons))
    if time is None:
        return
    empty = int((known & (data.codes(time)[0] < 0)).sum())
    if empty:
        name = _read.in_text(data.label(time))
        draft.note(f"Not shown: {many(empty, 'value')} with missing {name}.")


def _one_row_each(
    asked: Ask, value: str, time: str | None, rows: Mask, visit: Visit
) -> None:
    subject, count = np.unique(asked.rows.subject[rows], return_counts=True)
    if not len(count) or count.max() < 2:
        return
    who = _read.subject_names(asked)[int(subject[count.argmax()])]
    start = f"Subject {who} has {int(count.max())} values of {value}"
    if time is None:
        raise InputError(
            f"{start}. Choose one row with where=, or name the visits with time=."
        )
    raise InputError(
        f"{start} at {asked.data.label(time)} {visit.label}. Choose one row for each "
        "subject and visit with where=, or name the column that tells them apart "
        "with panels=."
    )


def _places_of(
    asked: Ask, time: str | None, levels: Sequence[Level], names: Mapping[str, str],
    draft: Draft,
) -> tuple[list[Visit], bool, str]:  # fmt: skip
    """Numbers stand true to scale, and so do names with a time, such as ``Week 4``.

    Other names stand at equal distances.

    ``names``: the visits apart with their new names. They come last in ``levels``.
    """
    main = [v for v in levels if v.label not in names]
    if not main:
        raise InputError("apart=: at least one visit must stay on the axis.")
    even = draft.x.scale == "steps" and time is not None
    if even:
        draft.x = replace(draft.x, scale="linear")
        _to_steps(asked, time or "", main, draft)
    xs, unit = (None, "")
    if time is not None and not even:
        xs, unit = _times(asked, time, main, draft)
    true_scale = xs is not None
    xs = [float(i) for i in range(len(main))] if xs is None else xs
    out = [Visit(v.label, x) for v, x in zip(main, xs, strict=True)]
    gap = max(0.11 * (max(xs) - min(xs)), 1.35 if not true_scale else 1e-9)
    gap = gap if gap > 1e-6 else 1.0
    beside = [v for v in levels if v.label in names]
    out += [
        Visit(names[v.label], max(xs) + (i + 1) * gap, True)
        for i, v in enumerate(beside)
    ]
    return out, true_scale, unit


def _to_steps(asked: Ask, time: str, levels: Sequence[Level], draft: Draft) -> None:
    """At equal distances, 14 is still day 14, and not the place of the 15th visit.

    So the marks, the limits and the lines of the user move to the visit with this
    time, or between two visits. Names without a time have only places.
    """
    data, says, lines = asked.data, draft.x, draft.lines["x"]
    if says.ticks is says.min is says.max is None and not lines:
        return
    if data.is_date(time):
        return
    if data.is_number(time):
        x = data.floats(time, "time=")
        xs = [float(np.nanmin(x[v.mask])) for v in levels if v.mask.any()]
    else:
        found = times_in([v.label for v in levels])[0]
        xs = [] if found is None else _with_ends(found)
    if len(xs) < 2:
        return
    if any(a >= b for a, b in pairwise(xs)):
        raise InputError(
            'x_axis=: with the scale "steps", "ticks", "min", "max" and x_lines= need '
            "visits in the order of their time."
        )

    def place(v: float) -> float:
        i = min(max(int(np.searchsorted(xs, v)) - 1, 0), len(xs) - 2)
        return i + (v - xs[i]) / (xs[i + 1] - xs[i])

    low = xs[0] if says.min is None else says.min
    high = xs[-1] if says.max is None else says.max
    ticks = says.ticks
    if ticks is not None and not _names_of_visits(ticks):
        at, texts = _axes.ticks_of(ticks, low, high, "x_axis: ticks")
        texts = texts or _axes.tick_texts(at, says.show, draft.mark)
        for v in at:
            below = says.min is not None and v < low
            if below or (says.max is not None and v > high):
                raise InputError(f"x_axis=: the mark {v:g} lies beyond min or max.")
        ticks = {text: place(v) for text, v in zip(texts, at, strict=True)}
    draft.x = replace(
        says, ticks=ticks, min=None if says.min is None else place(low),
        max=None if says.max is None else place(high),
    )  # fmt: skip
    draft.lines["x"] = {place(v): text for v, text in lines.items()}


def _times(
    asked: Ask, time: str, levels: Sequence[Level], draft: Draft
) -> tuple[list[float] | None, str]:
    """When each visit was. ``None`` if that is not known. And the unit in the names."""
    data = asked.data
    if data.is_number(time) or data.is_date(time):
        x = draft.column("x", data, time, "time=")
        if not all(v.mask.any() for v in levels):
            return None, ""
        xs = [float(np.nanmin(x[v.mask])) for v in levels]
        return None if any(v != v for v in xs) else xs, ""
    values = data.codes(time)[1]
    if time not in asked.levels and values and all(map(_dates.is_text, values)):
        more = ' For equal distances write x_axis={"scale": "steps"}.'
        _dates.refuse_text(time, values, "time=", more)
    found, unit = times_in([v.label for v in levels])
    if found is None:  # The user gave new names. The time stands in the old ones.
        old = [_values_of(v, values) for v in levels]
        found, _ = times_in([v[0] if len(v) == 1 else "" for v in old])
    if found is None:
        return None, ""
    if free := [v.label for v, x in zip(levels, found, strict=True) if x is None]:
        draft.note(f"Not drawn to scale (no time in the name): {', '.join(free)}.")
    return _with_ends(found), unit


def _values_of(level: Level, values: Sequence[Any]) -> list[str]:
    """The values of the data that have this name."""
    return [text_of(v) for v, hit in zip(values, level.hits, strict=False) if hit]


UNITS = {
    "minute": 1 / 1440, "hour": 1 / 24, "day": 1.0, "week": 7.0, "month": 30.4375,
    "year": 365.25,
}  # fmt: skip
"""In days."""
_UNIT = (
    r"(minutes?|mins?|hours?|hrs?|h|days?|d|weeks?|wks?|w|months?|mos?|m|years?|yrs?|y)"
)
_NAMED = re.compile(rf"{_UNIT}[ .]*(-?\d+(?:\.\d+)?)|(-?\d+(?:\.\d+)?) *{_UNIT}")
_START = ("baseline", "start", "pre-dose", "predose", "before dose")


def times_in(labels: Sequence[str]) -> tuple[list[float | None] | None, str]:
    """The time in ``Baseline``, ``Week 4``, ``D15`` or ``0.5 h``.

    Several units become the smallest of them. ``None`` for the whole list:
    the names say too little, or the times do not go up. A first or last name without a
    time, such as ``End of study``, gives ``None`` in the list. The text is the unit, if
    all names have the same.
    """
    read = [_time_in(v) for v in labels]
    units = {unit for _, unit in filter(None, read) if unit}
    least = min((UNITS[u] for u in units), default=1.0)
    out = [
        None if v is None else round(v[0] * UNITS.get(v[1], 0) / least, 9) for v in read
    ]
    known = [i for i, v in enumerate(out) if v is not None]
    if not units or len(known) < 2 or len(known) <= known[-1] - known[0]:
        return None, ""
    xs = [v for v in out if v is not None]
    if any(a >= b for a, b in pairwise(xs)):
        return None, ""
    return out, f"{units.pop()}s" if len(units) == 1 else ""


def _time_in(label: str) -> tuple[float, str] | None:
    text = label.strip().lower()
    if text in _START:
        return 0.0, ""
    if not (found := _NAMED.fullmatch(text)) or found[4] == "m":  # minutes or months
        return None
    unit = found[1] or found[4]
    first = "minute" if unit.startswith("mi") else ""
    first = first or next(u for u in reversed(UNITS) if u[0] == unit[0])
    return float(found[2] or found[3]), first


def _with_ends(found: Sequence[float | None]) -> list[float]:
    """The names without a time stand one step before or after the others."""
    known = [i for i, v in enumerate(found) if v is not None]
    xs = [v for v in found if v is not None]
    middle = (xs[-1] - xs[0]) / (len(xs) - 1)
    first, last = min(middle, xs[1] - xs[0]), min(middle, xs[-1] - xs[-2])
    return [
        xs[0] - first * (known[0] - i) if i < known[0]
        else xs[-1] + last * (i - known[-1]) if i > known[-1]
        else xs[i - known[0]]
        for i in range(len(found))
    ]  # fmt: skip


def _apart(said: Any, labels: Sequence[str]) -> dict[str, str]:
    """``apart="End of treatment"``, or ``{"End of treatment": 99}`` with a name."""
    if said is None:
        return {}
    if isinstance(said, Mapping):
        out = {text_of(v): str(k) for k, v in said.items()}
    else:
        many_ = said if isinstance(said, list | tuple) else [said]
        out = {text_of(v): text_of(v) for v in many_}
    for one in out:
        if one not in labels:
            raise InputError(
                f"apart=: there is no visit {one!r} with values. "
                + nearest(one, labels, "There are")
            )
    for one, name in out.items():
        if name != one and name in labels:
            raise InputError(
                f"apart=: there is already a visit {name!r}. Write another name."
            )
    return out


# ---- the size, and the axis of the visits


def lines_below(said: Any, names: Sequence[str]) -> int:
    """How many lines of text ``numbers_below=`` needs. ``names``: of the groups."""
    if said is False:
        return 0
    blocks = 1 if said is None or said is True or isinstance(said, str) else len(said)
    return blocks * (max(lines_of(names), 1) + 1)


def set_size(draft: Draft, words: Mapping[str, Any], panels: int, below: int) -> None:
    """Room for small figures and for many lines below, if the user gave no size."""
    draft.under = below * 1.4 * SIZE
    down = draft.grid(panels)[1]
    more = max(0, below - 4) * 1.4 * SIZE / 72
    high = (HIGH if down == 1 else 2.5 * down + 1.0) + down * more
    if words.get("size") is None:
        draft.size = (WIDE, high)
    elif 72 * draft.size[1] < down * (draft.under + 60):
        raise InputError(
            f"size=: a height of {draft.size[1]:g} inches has no room for the rows of "
            f"numbers_below=. Write size=({draft.size[0]:g}, {high:.1f}) or fewer rows."
        )


def width_of(
    draft: Draft, panels: int, below: Below, legend: Sequence[str], *lines: str
) -> float:
    """About how wide a plot will be, in points. Rather too small.

    ``legend``: the texts in it. ``lines``: names of more lines, right of the plot.
    """
    rows = below.names
    across = draft.grid(panels)[0]
    left = max([54.0, *(1.06 * wide(r) + 16 for r in rows)])
    right = 12.0
    if draft.legend_beside:
        right += max(map(wide, legend), default=0) + 46
    beside = max(
        [0.0, *(wide(t) + 4 for t in (*draft.lines["y"].values(), *lines) if t)]
    )
    over = 2 * max(below.widest / 2 - 8, 0) + beside
    return max((72 * draft.size[0] - left - right) / across - 16 - over, 40)


def headings(panels: Sequence[str], width: float) -> list[str]:
    """Names of small figures, in several lines if they are long."""
    return ["\n".join(wrapped(p, 0.9 * width, SIZE)) for p in panels]


def legend_text(group: Group) -> str:
    return f"{group_name(group)} (N = {group.count})"


def legend_texts(seen: Visits, draft: Draft) -> list[str]:
    return [legend_text(g) for g in seen.groups] if draft.tells(seen.names) else []


def shifts(
    count: int, width: float, span: float, closest: float, true_scale: bool,
    points: float = 7.0,
) -> list[float]:  # fmt: skip
    """How far each group is moved sideways, in the unit of the axis.

    On a true scale, a point far from its time would tell a wrong time. All groups
    together then take at most 30% of the smallest distance of two times.
    """
    if count < 2:
        return [0.0] * count
    step = min(points * span / width, _share(true_scale) * closest / (count - 1))
    return [(i - (count - 1) / 2) * step for i in range(count)]


def _share(true_scale: bool) -> float:
    """The part of the smallest distance of two times that all groups may take."""
    return 0.3 if true_scale else 0.62


@dataclass
class TimeAxis:
    """The axis of the visits, the same in every small figure."""

    draft: Draft
    data: Visits
    width: float
    """Of one plot, in points."""
    step: float = 7.0
    """Between two groups at one visit, in points, if there is room."""
    pad: float = 6.0
    """Free room at both ends, in points."""
    beside: float | None = None
    """How far the last group stands from its visit, in points. ``None``: `shifts`."""
    short: bool = False
    """Had the names no room, so that ``Week 4`` is only ``4``?"""

    named: Sequence[int] = ()
    """The visits with a name on the axis."""

    def __post_init__(self) -> None:
        xs = [v.x for v in self.data.visits]
        says = self.draft.x
        self.log = says.log
        self.span = (max(xs) - min(xs)) or 1.0
        self.closest = min(np.diff(sorted(set(xs))), default=1.0)
        beside = self.beside
        if beside is None:  # never farther than `shifts` moves a group
            most = _share(self.data.true_scale) * self.closest / 2
            beside = min(
                self.step * (self.data.crowd - 1) / 2, most * self.width / self.span
            )
        points = self.pad + beside
        pad = self.span * points / max(self.width - 2 * points, 20)
        if not self.data.true_scale:
            pad = max(pad, 0.35 * self.closest)
        pad = max(pad, 0.5) if len(xs) == 1 else pad
        self.low, self.high = min(xs) - pad, max(xs) + pad
        if self.log:
            self.low, self.high = min(xs), max(xs)
        self.low = self.low if says.min is None else says.min
        self.high = self.high if says.max is None else says.max
        self.seen = [v for v in self.data.visits if self.low <= v.x <= self.high]
        if self.seen and not self.log:
            # Groups stand beside the visit, also beside the first and the last one.
            low = min(v.x for v in self.seen) - pad
            high = max(v.x for v in self.seen) + pad
            self.low, self.high = min(self.low, low), max(self.high, high)
            self.draft.x = replace(
                says, min=None if says.min is None else self.low,
                max=None if says.max is None else self.high,
            )  # fmt: skip
        self._ticks()

    @property
    def offsets(self) -> list[float]:
        """The place of each group beside the visit."""
        if self.log or self.data.crowd < 2:
            return [0.0] * len(self.data.groups)
        whole = self.high - self.low
        return shifts(
            len(self.data.groups), self.width, whole, self.closest,
            self.data.true_scale, self.step,
        )  # fmt: skip

    def point(self, x: float) -> float:
        """A place in points from the left end."""
        a, b = self.low, self.high
        if self.log:
            x, a, b = (float(np.log(v)) for v in (x, a, b))
        share = (x - a) / (b - a or 1.0)
        return self.width * (1 - share if self.draft.x.reverse else share)

    def with_room(
        self, sizes: Sequence[float], gap: float, among: Sequence[int] | None = None
    ) -> list[int]:
        """Which visits have room for a text of this width. The ends come first."""
        order = [*range(len(self.seen))] if among is None else [*among]
        order.sort(key=lambda i: self.point(self.seen[i].x))
        out: list[int] = []

        def fits(a: int, b: int) -> bool:
            far = self.point(self.seen[b].x) - self.point(self.seen[a].x)
            return far >= (sizes[a] + sizes[b]) / 2 + gap

        for i in order:
            if not out or fits(out[-1], i):
                out.append(i)
        if order and out[-1] != order[-1]:
            while len(out) > 1 and not fits(out[-1], order[-1]):
                out.pop()
            if fits(out[-1], order[-1]):
                out.append(order[-1])
        return sorted(out)

    def _ticks(self) -> None:
        """A mark at each visit that has room for its name."""
        says = self.draft.x
        if self.data.calendar:
            return
        many_ = self.data.numbered and len(self.seen) > 25
        places = _axes.enough_decimals([v.x for v in self.seen])
        if self.data.time is None or not self.seen or many_:
            return
        if says.ticks is not None and not _names_of_visits(says.ticks):
            return
        seen = self.seen
        if says.ticks is not None:
            labels = [v.label for v in seen]
            for one in says.ticks:
                if one not in labels:
                    raise InputError(
                        f"x_axis=: ticks: there is no visit {one!r}. "
                        + nearest(one, labels, "There are")
                    )
            seen = [v for v in seen if v.label in says.ticks]
        near = self.width * self.closest / ((self.high - self.low) or 1.0)
        texts = {
            v.label: _in_lines(v.label, max(near - 4, 22))
            if v.apart or not self.data.numbered
            else _axes.signed(_axes.rounded(v.label, places), self.draft.mark)
            for v in seen
        }
        room = self._room(seen, texts)
        if len(room) < len(seen) and self.data.unit and says.label is None:
            self.short = True
            for v in seen:
                if _time_in(v.label) is not None and not v.apart:
                    texts[v.label] = _axes.plain_text(v.x, self.draft.mark)
            room = self._room(seen, texts)
        self.named = room
        ticks = {}
        for i in room:
            text = texts[self.seen[i].label]
            ticks[text if text not in ticks else f"{text} "] = self.seen[i].x
        self.draft.x = replace(says, ticks=ticks)

    def _room(self, seen: Sequence[Visit], texts: Mapping[str, str]) -> list[int]:
        sizes = [wide(texts.get(v.label, "")) for v in self.seen]
        return [i for i in self.with_room(sizes, 4) if self.seen[i] in seen]

    def draw(self, ax: Any, label: str) -> list[float]:
        draft = self.draft
        if self.short:
            label = _read.time_label(label, str(self.data.time), self.data.unit)
        ticks = draft.axis(ax, "x", self.low, self.high, label, ends="data", grid=False)
        beside = [v.x for v in self.data.visits if v.apart]
        if beside:
            main = [v.x for v in self.data.visits if not v.apart]
            at = (max(main) + min(beside)) / 2
            ax.axvline(at, color="#5A5F66", lw=0.8, ls=(0, (1, 2)), zorder=1.4)
        return ticks


def _in_lines(text: str, room: float) -> str:
    """At most three lines, even if the text gets wider than its room."""
    while len(lines := wrapped(text, room, SIZE)) > 3:
        room *= 1.25
    return "\n".join(lines)


def _names_of_visits(ticks: Any) -> bool:
    return isinstance(ticks, list | tuple) and all(isinstance(t, str) for t in ticks)


# ---- numbers under the axis


class Below:
    """``numbers_below=["n", "mean (sd)"]``: the texts, made as in a table."""

    axis: TimeAxis

    def __init__(
        self, said: Any, data: Visits, draft: Draft, beside: bool = False
    ) -> None:
        self.data, self.draft, self.beside = data, draft, beside
        self.board = Board(Look(), data.asked.confidence)
        self.patterns: list[Pattern] = []
        if said is False:
            return
        if said is None or said is True:
            said = "n"
        if isinstance(said, Mapping):
            said = [f"{head}: {one}" for one, head in said.items()]
        self.patterns = list(read_all(said, "mean", "numbers_below="))
        for p in self.patterns:
            for s in p.slots:
                if (
                    s.name not in ("n", "N", "missing")
                    and kind_of(s.name) not in MEASURED
                ):
                    raise InputError(
                        f"numbers_below=: {p.text!r} does not fit here. Write for "
                        'example "n" or "mean (sd)".'
                    )

    @property
    def names(self) -> list[str]:
        """What stands left of the numbers, to know how much room it needs."""
        if not self.patterns:
            return []
        rows = self.data.names if self.data.crowd > 1 and not self.beside else []
        return [*map(self._head, self.patterns), *rows]

    def _head(self, p: Pattern) -> str:
        if p.text.strip() == "n":
            return "Number of subjects"
        return p.label(self.board.confidence)

    @property
    def widest(self) -> float:
        """Of the texts under the first and the last visit, which stand out."""
        ends = [*self.data.visits[:1], *self.data.visits[-1:]]
        return max(
            (
                wide(self._one(p, panel, g, visit))
                for p in self.patterns
                for panel in self.data.panels
                for g in self.data.here(panel)
                for visit in ends
            ),
            default=0.0,
        )

    def texts(self, panel: str) -> dict[str, dict[str, list[str]]]:
        """By heading and group, one text for each visit that is on the axis."""
        out: dict[str, dict[str, list[str]]] = {}
        for p in self.patterns:
            rows = out.setdefault(self._head(p), {})
            alone = self.data.crowd < 2
            for g in self.data.here(panel) if alone else self.data.groups:
                rows[group_name(g)] = [
                    self._one(p, panel, g, v) for v in self.axis.seen
                ]
        return out

    def _one(self, p: Pattern, panel: str, g: Group, visit: Visit) -> str:
        cell = self.data.cell(panel, g, visit)
        names = tuple(sorted({s.name for s in p.slots}))
        have = Have(
            cell.find(names, self.board.confidence), places=self.data.places[panel],
            methods=METHODS, confidence=self.board.confidence,
        )  # fmt: skip
        text = self.board.write(
            p, have, cell.behind, table="figure", column=self.data.value,
            within=panel, group=g.key, rows=lambda: cell.values,
        )  # fmt: skip
        return self.draft.local(re.sub(r"-(?=\d)", "\N{MINUS SIGN}", text))

    @cached_property
    def _all(self) -> dict[str, dict[str, dict[str, list[str]]]]:
        """The texts by panel, empty where a visit has no room in any of them."""
        out = {panel: self.texts(panel) for panel in self.data.panels}
        seen = self.axis.seen
        for head in map(self._head, self.patterns):
            rows = [row for texts in out.values() for row in texts[head].values()]
            sizes = [max(wide(row[i]) for row in rows) for i in range(len(seen))]
            room = self.axis.with_room(sizes, 5)
            # As many under the visits with a name? Then the reader need not guess.
            named = self.axis.with_room(sizes, 5, self.axis.named)
            room = named if len(named) >= len(room) else room
            gone = [v.label for i, v in enumerate(seen) if i not in room]
            if gone:
                what = ", ".join(gone) if len(gone) < 9 else f"{len(gone)} visits"
                self.draft.note(
                    f"Not shown because of limited space: {head} at {what}."
                )
            for row in rows:
                row[:] = [t if i in room else "" for i, t in enumerate(row)]
        return out

    def draw(self, ax: Any, panel: str) -> None:
        if not self.patterns or not self.axis.seen:
            return
        texts = self._all[panel]
        blocks: dict[str, dict[str, list[str]]] = texts
        if self.data.crowd < 2:
            heads = list(texts)
            blocks = {"": {h: r for h in heads for r in texts[h].values()}}
        if self.draft._place[ax][1] > 0:  # the names stand only at the left
            blocks = {
                " " * i: {
                    " " * (j + 1) + "\n" * (lines_of([name]) - 1): row
                    for j, (name, row) in enumerate(rows.items())
                }
                for i, rows in enumerate(blocks.values())
            }
        rows_below(ax, blocks, [v.x for v in self.axis.seen])


# ---- the axis of the values


@dataclass
class ValueAxis:
    """One scale for all small figures, or one for each if they differ much."""

    draft: Draft
    data: Visits
    ends: Mapping[str, Sequence[float]]
    """Everything that is drawn, by panel."""

    def __post_init__(self) -> None:
        self.own = False
        ranges = [(min(v), max(v)) for v in self.ends.values() if len(v)]
        if len(ranges) > 1 and self.draft.y.min is None and self.draft.y.max is None:
            low, high = min(a for a, _ in ranges), max(b for _, b in ranges)
            smallest = min(b - a for a, b in ranges)
            asked = self.data.asked
            # Small figures of groups are there to be compared. Tests have other units.
            tests = not asked.of_subject(asked.within[0])
            if tests and smallest < 0.5 * (high - low):
                self.own = True
                self.draft.note(
                    "The scale of the value axis differs between the panels."
                )

    def draw(self, ax: Any, panel: str, label: str) -> None:
        values = (
            self.ends[panel] if self.own else [v for e in self.ends.values() for v in e]
        )
        log = self.draft.y.log
        nothing = (1.0, 10.0) if log else (0.0, 1.0)
        low, high = (min(values), max(values)) if len(values) else nothing
        if log and low > 0:
            # A symbol at the very end of the axis would stick out.
            low, high = _around(0.95 * low, 1.05 * high) if len(values) else nothing
        elif len(values):
            room = 0.02 * (high - low) if high > low else 0.1 * abs(low) or 0.5
            # No room below 0, if nothing can be there.
            low, high = low - room if low < 0 else max(low - room, 0.0), high + room
        # The label may be as high as the plot: without the texts below and the legend.
        height = (72 * self.draft.size[1] - 30) / self.draft.grid(len(self.ends))[1]
        height -= 60 + self.draft.under
        label = "\n".join(wrapped(label, max(height, 80), SIZE))
        ends = "data" if log else "ticks"
        self.draft.axis(ax, "y", low, high, label, most=6, ends=ends)
        if self.own:
            ax.tick_params(axis="y", labelleft=True)
        bottom, top = sorted(ax.get_ylim())
        if not log and bottom < 0 < top:
            ax.axhline(0, color="#1A1A1A", lw=0.6, zorder=1.4)


def _around(low: float, high: float) -> tuple[float, float]:
    """The next of 1, 2, 5, 10, 20... below and above, for a log axis."""
    first, last = int(np.floor(np.log10(low))), int(np.ceil(np.log10(high)))
    steps = [m * 10.0**k for k in range(first, last + 1) for m in (1, 2, 5)]
    near = 1 + 1e-9
    return (
        max(s for s in steps if s <= low * near),
        min(s for s in steps if s * near >= high),
    )


def joined_label(label: str, text: str) -> str:
    """``"Weight (kg), mean (95% CI)"``."""
    return f"{label}, {text[:1].lower()}{text[1:]}" if label else text


__all__ = [
    "STEP",
    "Below",
    "Cell",
    "Show",
    "TimeAxis",
    "ValueAxis",
    "Visit",
    "Visits",
    "check_visits",
    "group_name",
    "headings",
    "joined_label",
    "legend_text",
    "legend_texts",
    "lines_below",
    "read_show",
    "read_visits",
    "set_size",
    "shifts",
    "width_of",
]  # fmt: skip
