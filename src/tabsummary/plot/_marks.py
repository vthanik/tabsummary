"""``marks=``: events of the subjects, each with its own symbol."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from .._ask import Ask
from .._data import Codes, Data, Floats, Mask, text_of
from .._errors import InputError, nearest, one_of
from .._groups import unnamed
from . import _colors
from ._base import SMALL, Draft, Entry, point_look, put, wide
from ._read import other_table, subject_text, values_in_order

KEYS = (
    "data", "day", "where", "keep", "symbol", "color", "fill", "split", "id", "text",
)  # fmt: skip
LINES_ONLY = ("|", "_", "+", "x", ".", ",", "1", "2", "3", "4")
"""Signs that look the same with and without a filling."""


_Found = tuple[str, Mapping[str, Any], Codes, Floats, tuple[str, ...]]
"""A mark as it was read: name, words, and for each symbol subject, day and text."""


@dataclass(frozen=True)
class Mark:
    """One entry of the legend, and where it stands."""

    name: str
    marker: str
    color: str
    fill: bool
    subject: Codes
    day: Floats
    """In the unit of the data."""
    texts: tuple[str, ...]
    """What stands beside each symbol, empty for nothing."""
    around: bool = False
    """Does it stand around a point, and not in its place?"""

    @property
    def look(self) -> dict[str, Any]:
        return point_look(self.marker, self.color, self.fill)

    @property
    def people(self) -> int:
        return len(np.unique(self.subject))

    @property
    def entry(self) -> Entry:
        """The legend counts subjects, not events."""
        return Entry(f"{self.name} ({self.people})", "point", self.look)


def read_marks(
    asked: Ask, said: Any, draft: Draft, shown: Mask, end: Floats | None,
    possible: Mask | None = None,
) -> list[Mark]:  # fmt: skip
    """All marks, no two of them alike.

    ``shown``: the subjects in the figure. ``end``: where a mark without ``"day"``
    stands for each subject. ``None``: the figure has no axis of time. ``possible``:
    the subjects of ``{"possible": True}``, an open circle around their point.
    """
    if said is None:
        return []
    if not isinstance(said, Mapping) or not all(
        isinstance(v, Mapping) for v in said.values()
    ):
        raise InputError(
            'marks=: write a name, then what it is: {"Death": {"day": "day_of_death", '
            '"symbol": "square"}}.'
        )
    found: list[_Found] = []
    for name, one in said.items():
        word = f"marks=, {name!r}"
        keys = KEYS if possible is None else ("possible", *KEYS)
        for key in one:
            if key not in keys:
                raise InputError(
                    f"{word}: {key!r} is not known. {nearest(key, keys, 'Words are')}"
                )
        if possible is not None and one.get("possible"):
            if more := sorted({*one} & {"data", "where", "split", "id"}):
                raise InputError(
                    f'{word}: "possible" says already which subjects are meant. Leave '
                    f"out {more[0]!r}."
                )
            who = np.flatnonzero(possible & shown)
            ring = {"symbol": "circle", "fill": False, **one}
            says = [""] * asked.people.count
            if one.get("text") is not None:
                says = subject_text(asked, one["text"], f"{word}: text")
            texts = tuple(says[int(s)] for s in who)
            found.append((str(name), ring, who, np.zeros(len(who)), texts))
            continue
        found += [*_parts(asked, str(name), one, draft, shown, end, word)]
    return _looks(found)


OF_ROWS = ("where", "symbol", "color", "fill", "text")
"""What a mark of single values can say."""


def marks_of_rows(asked: Ask, said: Any, shown: Mask) -> list[Mark]:
    """Marks at values: ``{"High": {"where": {"AVAL": ">8.6"}}}``.

    ``day`` holds the row of the data for each symbol. ``shown``: the rows drawn.
    """
    if said is None:
        return []
    if not isinstance(said, Mapping) or not all(
        isinstance(v, Mapping) and v.get("where") for v in said.values()
    ):
        raise InputError(
            'marks=: write a name, then which values it marks: {"High": {"where": '
            '{"value": ">8.6"}, "color": "red"}}.'
        )
    found: list[_Found] = []
    for name, one in said.items():
        word = f"marks=, {name!r}"
        for key in one:
            if key not in OF_ROWS:
                raise InputError(
                    f"{word}: {key!r} is not known here. "
                    f"{nearest(key, OF_ROWS, 'Words are')}"
                )
        rows = np.flatnonzero(asked.data.where(one["where"], word) & shown)
        texts = [""] * len(rows)
        if one.get("text") is not None:
            values = asked.data.values(asked.data.need(one["text"], f"{word}: text"))
            texts = ["" if values[r] is None else text_of(values[r]) for r in rows]
        who = asked.rows.subject[rows]
        found.append((str(name), one, who, rows.astype(float), tuple(texts)))
    return _looks(found)


def _parts(
    asked: Ask, name: str, said: Mapping[str, Any], draft: Draft, shown: Mask,
    end: Floats | None, word: str,
) -> Iterator[_Found]:  # fmt: skip
    """The mark, or one for each value of ``"split"``."""
    own = said.get("data") is not None
    if own:
        table, subject = other_table(asked, said["data"], said.get("id"), said, word)
    else:
        table, subject = _own_table(asked, said, word)
    day = _days(table, subject, said, end, draft, word)
    use = (subject >= 0) & shown[subject]
    lost = use & np.isnan(day)
    if own and lost.any():
        many = int(lost.sum())
        rows = "1 row" if many == 1 else f"{many} rows"
        draft.note(f"{name}: {rows} with a missing day not shown.")
    # An empty day among the subjects means that it did not happen.
    use &= ~np.isnan(day)
    texts = np.full(table.count, "", object)
    if said.get("text") is not None:
        texts[:] = [
            "" if v is None else text_of(v)
            for v in table.values(table.need(said["text"], f"{word}: text"))
        ]
    if said.get("split") is None:
        yield (name, said, *_kept(subject[use], day[use], texts[use], said, word))
        return
    split = table.need(said["split"], f"{word}: split")
    levels = values_in_order(asked, table, split)
    other = int((unnamed(table, split, levels) & use).sum()) if levels else 0
    if other:
        what = f"{other} with another value of {table.label(split)}"
        draft.note(f"{name}: {what} not shown.")
    empty = int(((table.codes(split)[0] < 0) & use).sum()) if own else 0
    if empty:
        draft.note(f"{name}: {empty} with missing {table.label(split)} not shown.")
    for level in levels:
        here = use & level.mask
        if here.any() or split in asked.levels:
            place = _kept(subject[here], day[here], texts[here], said, word)
            yield (f"{name}: {level.label}", said, *place)


def _own_table(asked: Ask, said: Mapping[str, Any], word: str) -> tuple[Data, Codes]:
    """Without ``"data"``: the subjects, or the data of the figure."""
    people = asked.people
    names = [*(said.get("where") or {})]
    names += [said[k] for k in ("day", "split", "text") if said.get(k) is not None]
    first = all(n in people.table.names for n in names)
    table, subject = people.table, people.subject
    if not first and all(n in asked.data.names for n in names):
        table, subject = asked.data, asked.rows.subject
    keep = table.where(said.get("where"), word)
    return table.keep(keep), subject[keep]


def _days(
    table: Data, subject: Codes, said: Mapping[str, Any],
    end: Floats | None, draft: Draft, word: str,
) -> Floats:  # fmt: skip
    name = said.get("day")
    if end is None:
        if name is not None or said.get("keep") is not None:
            raise InputError(
                f'{word}: this figure has no axis of time, so leave out "day" and '
                '"keep".'
            )
        return np.zeros(table.count)
    if name is not None:
        return draft.column("x", table, name, f"{word}: day")
    return np.where(subject >= 0, end[subject], np.nan)


def _kept(
    subject: Codes, day: Floats, texts: Any, said: Mapping[str, Any], word: str
) -> tuple[Codes, Floats, tuple[str, ...]]:
    """Each day of a subject once. ``"keep"``: only the first or the last."""
    keep = said.get("keep")
    if keep is not None:
        one_of(keep, ("first", "last"), f"{word}: keep")
    if not len(subject):
        return subject, day, ()
    pairs = np.unique(np.column_stack([subject.astype(float), day]), axis=0)
    who, when = pairs[:, 0].astype(np.int64), pairs[:, 1]
    if keep is not None:
        change = who[1:] != who[:-1]
        one = np.r_[True, change] if keep == "first" else np.r_[change, True]
        who, when = who[one], when[one]
    here = [(subject == s) & (day == d) for s, d in zip(who, when, strict=True)]
    return who, when, tuple(", ".join(sorted({*texts[v]} - {""})) for v in here)


# ---- no two look the same


def _looks(found: Sequence[_Found]) -> list[Mark]:
    """Give a symbol and a color to each mark that has none."""
    used: list[tuple[str, str, bool]] = []
    out: list[Mark | None] = [None] * len(found)
    # First those that the user wrote completely, so that nothing takes their place.
    order = sorted(range(len(found)), key=lambda i: _open(found[i][1]))
    for i in order:
        name, said, subject, day, texts = found[i]
        look = _free(name, said, used)
        used.append(look)
        out[i] = Mark(name, *look, subject, day, texts, bool(said.get("possible")))
    return [m for m in out if m is not None]


def _open(said: Mapping[str, Any]) -> int:
    return sum(said.get(k) is None for k in ("symbol", "color"))


def _free(
    name: str, said: Mapping[str, Any], used: Sequence[tuple[str, str, bool]]
) -> tuple[str, str, bool]:
    word = f"marks=, {name!r}"
    fill = said.get("fill")
    if fill is not None and not isinstance(fill, bool):
        raise InputError(f'{word}: "fill" is True or False. A color is "color".')
    symbols = [_colors.SYMBOLS[s] for s in _colors.CHOICE]
    symbols.sort(key=[u[0] for u in used].count)
    if said.get("symbol") is not None:
        symbols = [_colors.symbol(said["symbol"], word)]
    colors = sorted(_colors.MARKS, key=[u[1] for u in used].count)
    if said.get("color") is not None:
        colors = [_colors.check_color(said["color"], word)]
    for full in (True, False) if fill is None else (fill,):
        for symbol in symbols:
            for color in colors:
                look = (symbol, color, full)
                same = [
                    u
                    for u in used
                    if u[:2] == look[:2] and (u[2] == full or symbol in LINES_ONLY)
                ]
                if not same:
                    return look
    raise InputError(
        f"{word}: another mark looks the same. Give it another symbol or color."
    )


# ---- drawing


@dataclass
class Drawn:
    """A symbol in a lane, that can be moved up and down in it, never sideways."""

    artist: Any
    lane: float
    x: float
    marker: str
    text: Any = None
    """Beside the symbol. It moves with it."""

    @property
    def right(self) -> float:
        """How far it reaches to the right, in points."""
        size = 13.0 if self.marker == "arrow" else 3.6
        return size if self.text is None else size + 4 + _width(self.text)


def write(ax: Any, text: str, x: float, y: float, marker: str = "") -> Any:
    """The text of ``"text"``, right of its symbol. ``None`` if there is none."""
    if not text:
        return None
    gap = 14 if marker == "arrow" else 5.5
    return put(ax, text, x, y, gap, 0, ha="left", size=SMALL, zorder=4.5)


def _width(text: Any) -> float:
    return wide(text.get_text(), size=SMALL)


def stack(draft: Draft, ax: Any, drawn: Sequence[Drawn], height: float = 0.9) -> None:
    """Symbols that would cover each other stand above each other in their lane."""
    lanes: dict[float, list[Drawn]] = {}
    for one in drawn:
        lanes.setdefault(one.lane, []).append(one)
    crowded = [v for v in lanes.values() if len(v) > 1]
    full = [d.artist.get_markersize() for v in crowded for d in v]
    sizes = dict(zip((id(d.artist) for v in crowded for d in v), full, strict=True))

    def arrange() -> None:
        dots = 72 / ax.figure.dpi
        lane = abs(ax.transData.transform((0, 1)) - ax.transData.transform((0, 0)))[1]
        room = lane * dots * height
        for many in crowded:
            for group in _touching(many, ax, dots):
                _above(group, room, height, sizes)

    if crowded:
        draft.hook(arrange)


def _touching(many: Sequence[Drawn], ax: Any, dots: float) -> list[list[Drawn]]:
    places = []
    for one in many:
        x = float(ax.transData.transform((one.x, 0))[0]) * dots
        left = 1.0 if one.marker == "arrow" else 3.6
        places.append((x - left, x + one.right, one))
    places.sort(key=lambda p: p[0])
    out: list[list[Drawn]] = []
    reach = -np.inf
    for low, high, one in places:
        if low < reach:
            out[-1].append(one)
        else:
            out.append([one])
        reach = max(reach, high) if low < reach else high
    order = {id(one): i for i, one in enumerate(many)}
    return [sorted(g, key=lambda d: order[id(d)]) for g in out]


def _levels(group: Sequence[Drawn]) -> list[int]:
    """The first level with room for each symbol and its text, from left to right."""
    ends: list[float] = []
    out = [0] * len(group)
    dots = 72 / group[0].artist.figure.dpi
    ax = group[0].artist.axes
    places = [float(ax.transData.transform((d.x, 0))[0]) * dots for d in group]
    for i in sorted(range(len(group)), key=lambda i: places[i]):
        free = [k for k, end in enumerate(ends) if end <= places[i] - 3.6]
        level = free[0] if free else len(ends)
        ends[level:level + 1] = [places[i] + group[i].right]
        out[i] = level
    return out


def _above(
    group: Sequence[Drawn], room: float, height: float, sizes: Mapping[int, float]
) -> None:
    # A text is long. Symbols that do not meet can share a level then.
    levels = _levels(group) if any(d.text for d in group) else [*range(len(group))]
    count = max(levels) + 1
    each = room / count
    for j, one in zip(levels, group, strict=True):
        up = ((count - 1) / 2 - j) / count * height
        one.artist.set_ydata([one.lane + up])
        if one.text is not None:
            one.text.xy = (one.x, one.lane + up)
        size = sizes[id(one.artist)]
        if one.marker != "arrow":
            size = min(size, max(each * 1.05, 2.5))
        one.artist.set_markersize(size)
