"""Events of the subjects as symbols on an axis of time, or of dates: ``marks=``."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np

from .._ask import Ask
from .._data import Data, Floats, Mask
from .._errors import InputError, nearest
from .._old_plot import _dates, _marks, _read
from ._spec import Entry, Mark

KEYS = ("data", "day", "where", "keep", "split", "text", "id")


@dataclass
class Clock:
    """What the axis of time holds: numbers or dates. And what was left out."""

    notes: list[str] = field(default_factory=list)
    dated: dict[str, bool | None] = field(default_factory=lambda: {"x": None})

    def note(self, text: str) -> None:
        if text and text not in self.notes:
            self.notes.append(text)

    def column(self, which: str, data: Data, name: str, word: str) -> Floats:
        """Times as numbers. A date is the number of days since 1970."""
        values, dates = _dates.read(data, name, word)
        if dates is not None:
            self.holds(which, dates, f"{word}: {name}")
        return values

    def holds(self, which: str, dates: bool, what: str) -> None:
        """All columns must hold dates, or none of them."""
        if self.dated[which] is (not dates):
            kinds = ("numbers", "dates")
            raise InputError(
                f"{what} holds {kinds[dates]}, but the rest of this axis holds "
                f"{kinds[not dates]}. Use dates everywhere, or days everywhere: "
                'df["day"] = df["date"] - df["start"].'
            )
        self.dated[which] = dates

    def through(self, end: Floats) -> Floats:
        """The ends of bars. A bar that ends at a date holds this whole day."""
        return np.where(end % 1 == 0, end + 1, end)

    def last(self, end: float) -> float:
        """The end of a bar as it is in the data: the reverse of `through`."""
        return end - 1 if self.dated["x"] and end % 1 == 0 else end

    def plain_place(self, which: str, value: float) -> str:
        """``2024-06-01``, or a number as short as possible."""
        return _dates.text_of(value) if self.dated[which] else f"{value:.4g}"


def read(
    asked: Ask, said: Any, clock: Clock, shown: Mask, end: Floats | None,
    time: _read.Time,
) -> list[_marks.Mark]:  # fmt: skip
    """The events, each with a look of its own, in the unit of the axis.

    ``shown``: the subjects in the figure. ``end``: where a mark without ``"day"``
    stands for each of them, in the unit of the data. ``None``: no axis of time.
    """
    if said is None:
        return []
    if isinstance(said, Mapping):
        said = {
            str(k): {"day": v} if isinstance(v, str) else v for k, v in said.items()
        }
    if not isinstance(said, Mapping) or not all(
        isinstance(v, Mapping) for v in said.values()
    ):
        raise InputError(
            'marks=: write a name, then the column with its day: {"Death": '
            '"day_of_death"}, or {"Response": {"data": scans, "day": "day"}}.'
        )
    for name, one in said.items():
        for key in one:
            if key in ("symbol", "color", "fill", "marker"):
                raise InputError(
                    f"marks=, {name!r}: {key!r} is a method: .marks(group={name!r}, "
                    'marker="square", color="black").'
                )
            if key not in KEYS:
                raise InputError(
                    f"marks=, {name!r}: {key!r} is not known. "
                    + nearest(key, KEYS, "Words are")
                )
    draft: Any = clock
    found = _marks.read_marks(asked, said, draft, shown, end)
    return [replace(m, day=m.day * time.factor) for m in found]


def look(mark: _marks.Mark) -> dict[str, Any]:
    """With a white edge, so that a dark symbol is seen on a dark bar."""
    sign = mark.marker if mark.fill else f"open {mark.marker}"
    return {"color": mark.color, "marker": sign, "edge": "white", "edgewidth": 0.7}


def entry(mark: _marks.Mark, count: bool = True) -> Entry:
    """In the legend, with the number of subjects."""
    label = f"{mark.name} ({mark.people})" if count else mark.name
    return Entry(label, "marks", mark.name, look(mark), title="Events")


def unlike(marks: Sequence[_marks.Mark], groups: Sequence[str], of: str) -> None:
    """A method finds what it changes by its name, so no event is called as a group."""
    if same := [m.name for m in marks if m.name in groups]:
        raise InputError(
            f"marks=: {same[0]!r} is also a value of {of}. Give the event another name."
        )


def symbols(
    marks: Sequence[_marks.Mark], row: Mapping[int, float], tip: Any
) -> list[Mark]:
    """The symbols of the subjects that have a row, and the texts beside them.

    ``tip(subject, name, day)`` is what the mouse shows.
    """
    signs, texts = [], []
    for m in marks:
        here = [i for i, s in enumerate(m.subject) if int(s) in row]
        if not here:
            continue
        x, y = m.day[here], np.array([row[int(m.subject[i])] for i in here], float)
        tips = [tip(int(m.subject[i]), m.name, float(m.day[i])) for i in here]
        signs.append(Mark("marks", "points", x, y, group=m.name, own=look(m),
                          texts=tips, lane=True))  # fmt: skip
        if any(said := [m.texts[i] for i in here]):
            texts.append(Mark("data_labels", "text", x, y, group=m.name, texts=said,
                              free=True, lane=True))  # fmt: skip
    return [*signs, *texts]
